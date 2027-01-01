"""Shared, deterministic validation for upstream and published IPv4 feeds."""
from __future__ import annotations

import csv
from dataclasses import dataclass
import hashlib
import http.client
import io
import ipaddress
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RAW_PREFIX = "https://raw.githubusercontent.com/Ubimo/skynet-filter-list/main/"
MAX_SOURCE_BYTES = 64 * 1024 * 1024
MAX_STALE_HOURS = 72
# Sources without a provider timestamp: content unchanged for longer than this
# is treated like expired provider data. Overridable per source.
MAX_UNCHANGED_HOURS = 168
# A source disabled for this long gets a GitHub issue instead of a red run every day.
DISABLED_ISSUE_DAYS = 7
# Pauses between download attempts: transient 5xx answers and cut-off responses
# (IncompleteRead) usually clear within seconds.
RETRY_DELAYS = (2, 10, 30)
# No size, growth, shrink or turnover limits (owner's decision, 2026-10-01): any
# change in a source's size is accepted immediately, as long as the file passes
# the content checks and contains at least one valid IPv4 entry.
REMOVED_KEYS = ('minimum_entries', 'max_churn_ratio')
# Secrets come only from the environment (GitHub Actions secrets), never from
# sources.json, and each one is only ever sent to its own API.
AUTH_SOURCES = {'THREATFOX_AUTH_KEY': 'https://threatfox-api.abuse.ch/'}
# Conservative special-use policy; exceptions must be exact, reviewed prefixes.
SPECIAL = tuple(ipaddress.IPv4Network(n) for n in (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24",
    "192.168.0.0/16", "198.18.0.0/15", "198.51.100.0/24",
    "203.0.113.0/24", "224.0.0.0/3",
))
SPECIAL_BOUNDS = tuple((int(n.network_address), int(n.broadcast_address)) for n in SPECIAL)


@dataclass
class Parsed:
    networks: set[ipaddress.IPv4Network]
    ipv6: int = 0
    invalid: int = 0
    excluded_special: int = 0


def load_feeds(root: Path = ROOT) -> list[dict]:
    feeds = json.loads((root / "sources.json").read_text(encoding="utf-8"))
    if not isinstance(feeds, list) or not feeds:
        raise ValueError("sources.json must contain at least one source")
    names, urls = set(), set()
    for feed in feeds:
        name, url = feed["name"], feed["url"]
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name) or name in ('combined', 'protected-github'):
            raise ValueError(f"Invalid source name: {name}")
        if name in names or url in urls or not url.startswith("https://"):
            raise ValueError(f"Duplicate name/URL or non-HTTPS source: {name}")
        if feed.get("parser", "first_field") not in ("first_field", "csv", "spamhaus_json", "threatfox_csv",
                                                       "threatfox_api"):
            raise ValueError(f"Unknown parser: {name}")
        if "credit" in feed:
            credit = feed["credit"]
            if not isinstance(credit, str) or not credit.strip() or not credit.isprintable():
                raise ValueError(f"Invalid single-line credit: {name}")
        confidence = feed.get("min_confidence", 75)
        if isinstance(confidence, bool) or not isinstance(confidence, int) or not 0 <= confidence <= 100:
            raise ValueError(f"Invalid min_confidence: {name}")
        tolerated = feed.get("max_invalid_rows", 0)
        if isinstance(tolerated, bool) or not isinstance(tolerated, int) or not 0 <= tolerated <= 100:
            raise ValueError(f"Invalid max_invalid_rows: {name}")
        retention = feed.get("retention")
        if retention is not None:
            if (feed.get("parser") != "threatfox_api" or not isinstance(retention, dict)
                    or set(retention) != {"days", "min_confidence"}
                    or any(type(value) is not int for value in retention.values())
                    or not 1 <= retention["days"] <= 90 or not 0 <= retention["min_confidence"] <= 100):
                raise ValueError(f"Invalid retention: {name}")
        auth = feed.get("auth")
        if auth is not None and (not isinstance(auth, dict) or set(auth) != {"header", "env"}
                                 or not isinstance(auth["header"], str)
                                 or not re.fullmatch(r"[A-Za-z0-9-]+", auth["header"])
                                 or auth["env"] not in AUTH_SOURCES
                                 or not url.startswith(AUTH_SOURCES[auth["env"]])):
            raise ValueError(f"Invalid auth (secret not allowed for this URL): {name}")
        if "post_json" in feed and not isinstance(feed["post_json"], dict):
            raise ValueError(f"Invalid post_json: {name}")
        removed = [key for key in REMOVED_KEYS if key in feed]
        if removed:
            raise ValueError(f"Size limits were removed; delete {removed} from source: {name}")
        allowed = set(feed.get("allowed_special", []))
        if not allowed.issubset({str(n) for n in SPECIAL}):
            raise ValueError(f"Exception is not an exact special-use prefix: {name}")
        limit = feed.get('max_unchanged_hours')
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, (int, float)) or limit <= 0):
            raise ValueError(f"Invalid max_unchanged_hours: {name}")
        if feed.get('freshness'):
            policy = feed['freshness']
            if policy['type'] not in ('iso_comment', 'firehol', 'spamhaus_json') or policy['max_age_hours'] <= 0:
                raise ValueError(f"Invalid freshness policy: {name}")
        names.add(name)
        urls.add(url)
    return feeds


def unchanged_limit(feed: dict):
    """Hours a source may serve identical content; None disables the check.
    Sources with a provider timestamp are aged by that timestamp instead.
    An explicit `"max_unchanged_hours": null` is a reviewed opt-out for a source
    that is deliberately kept although it no longer changes."""
    return feed.get('max_unchanged_hours', None if feed.get('freshness') else MAX_UNCHANGED_HOURS)


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    """Reject downgrades before urllib contacts the next hop."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise ValueError("Refusing HTTPS downgrade")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Authenticated requests must not follow redirects."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError(f"Refusing redirect (HTTP {code})")


def retryable(error: Exception) -> bool:
    """Client errors (404, 410, 401, ...) are permanent; retrying only delays the report."""
    if isinstance(error, urllib.error.HTTPError):
        return error.code in (408, 425, 429) or error.code >= 500
    return not isinstance(error, (ValueError, UnicodeDecodeError))


def read_response(response) -> str:
    """Read a complete feed within the byte limit, even without Content-Length."""
    if not response.url.startswith("https://"):
        raise ValueError("Refusing HTTPS downgrade")
    if response.status != 200 or response.headers.get("Content-Range") is not None:
        raise OSError(f"Expected a complete HTTP 200 response, got HTTP {response.status}")
    lengths = response.headers.get_all("Content-Length", [])
    encodings = response.headers.get_all("Transfer-Encoding", [])
    if encodings and (lengths or [v.strip().lower() for v in encodings] != ["chunked"]):
        raise ValueError("Ambiguous or unsupported transfer encoding")
    expected = None
    if lengths:
        if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0].strip()):
            raise ValueError("Invalid Content-Length")
        expected = int(lengths[0])
        if expected > MAX_SOURCE_BYTES:
            raise ValueError("Source exceeds 64 MiB")
    content = response.read(MAX_SOURCE_BYTES + 1)
    if len(content) > MAX_SOURCE_BYTES:
        raise ValueError("Source exceeds 64 MiB")
    # HTTPResponse.read(amt) can return a short body without raising IncompleteRead.
    if expected is not None and len(content) != expected:
        raise http.client.IncompleteRead(content, expected - len(content))
    return content.decode("utf-8-sig", errors="strict")


def download(url: str, timeout: float = 30, retries: int = len(RETRY_DELAYS), headers: dict | None = None,
             data: bytes | None = None, redirects: bool = True) -> str:
    if not url.startswith("https://"):
        raise ValueError("Expected an HTTPS URL")
    open_url = urllib.request.build_opener(HTTPSRedirect if redirects else NoRedirect).open
    for attempt in range(retries + 1):
        try:
            request = urllib.request.Request(url, data=data, headers={"User-Agent": "skynet-filter-list/3.0", **(headers or {})},
                                             method="POST" if data is not None else "GET")
            with open_url(request, timeout=timeout) as response:
                return read_response(response)
        except Exception as error:
            if attempt == retries or not retryable(error):
                raise
            time.sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
    raise AssertionError("unreachable")


def fetch_feed(fetch, feed: dict) -> str:
    """Plain sources: GET. API sources: optional JSON POST body and an Auth header
    whose value is read from the environment. Test fetchers only get the URL."""
    if fetch is not download or not (feed.get('auth') or 'post_json' in feed):
        return fetch(feed['url'])
    headers, data = {}, None
    if feed.get('auth'):
        secret = os.environ.get(feed['auth']['env'], '').strip()
        if not secret:
            raise ValueError(f"Secret {feed['auth']['env']} is not set")
        headers[feed['auth']['header']] = secret
    if 'post_json' in feed:
        data = json.dumps(feed['post_json']).encode('utf-8')
        headers['Content-Type'] = 'application/json'
    return download(feed['url'], timeout=60, headers=headers, data=data, redirects=False)


class InvalidThreatFoxPort(ValueError):
    """Only port errors on otherwise valid indicators may be skipped."""


def threatfox_host(ioc, confidence) -> str:
    """Validate the entire indicator before applying the confidence threshold."""
    if not isinstance(ioc, str) or type(confidence) is not int or not 0 <= confidence <= 100:
        raise ValueError("Invalid ThreatFox indicator or confidence")
    host, sep, port = ioc.rpartition(':')
    if not sep:
        host, port = ioc, ''
    try:
        if host.startswith('[') and host.endswith(']') and '%' not in host:
            address = ipaddress.IPv6Address(host[1:-1])
        else:
            address = ipaddress.IPv4Address(host)
    except ValueError as error:
        raise ValueError("Invalid ThreatFox host") from error
    if not re.fullmatch(r'[0-9]{1,5}', port) or not 1 <= int(port) <= 65535:
        # Bound untrusted text and keep control characters out of Actions logs.
        sample = ascii(port[:24]).replace('#', r'\x23') if sep else '<missing>'
        raise InvalidThreatFoxPort(f"Invalid ThreatFox port: {sample}")
    return str(address)


def threatfox_api_rows(body: str, feed: dict) -> tuple[str, list[str]]:
    """Return confidence-filtered hosts and bounded port errors for this response."""
    reply = json.loads(body)
    status = reply.get('query_status') if isinstance(reply, dict) else None
    if status != 'ok' or not isinstance(reply.get('data'), list):
        raise ValueError(f'ThreatFox API query_status: {status!r}')
    minimum = feed.get('min_confidence', 75)
    limit = feed.get('max_invalid_rows', 0)
    errors = []
    selected = []
    for row in reply['data']:
        if not isinstance(row, dict) or not isinstance(row.get('ioc_type'), str):
            raise ValueError('Invalid ThreatFox API row')
        if row['ioc_type'] != 'ip:port':
            continue
        confidence = row.get('confidence_level')
        try:
            host = threatfox_host(row.get('ioc'), confidence)
        except InvalidThreatFoxPort as error:
            errors.append(str(error))
            if len(errors) > limit:
                raise ValueError(f"{error} ({len(errors)} invalid ports, limit {limit})") from error
            continue
        if confidence >= minimum:
            selected.append(host)
    return '\n'.join(selected), errors


def threatfox_rows(body: str, feed: dict) -> str:
    """ThreatFox ip:port CSV export -> one address per line, filtered by confidence.
    Columns: first_seen_utc, ioc_id, ioc_value, ioc_type, ..., confidence_level (10th)."""
    lines = [line for line in body.splitlines() if line.strip() and not line.lstrip().startswith('#')]
    minimum = feed.get('min_confidence', 75)
    selected = []
    for row in csv.reader(lines, skipinitialspace=True, strict=True):
        if len(row) < 10 or row[3] != 'ip:port' or not re.fullmatch(r'[0-9]{1,3}', row[9]):
            raise ValueError("Invalid ThreatFox CSV row")
        confidence = int(row[9])
        host = threatfox_host(row[2], confidence)
        if confidence >= minimum:
            selected.append(host)
    return '\n'.join(selected)


def parse(body: str, feed: dict, *, published: bool = False) -> Parsed:
    result = Parsed(set())
    if not published and feed.get('parser') == 'threatfox_csv':
        body = threatfox_rows(body, feed)
    if not published and feed.get('parser') == 'threatfox_api':
        body, errors = threatfox_api_rows(body, feed)
        result.invalid = len(errors)
        if errors:
            print(f"{feed['name']}: skipped {len(errors)} rows ({', '.join(errors)})")
    if not published and feed.get('parser') == 'spamhaus_json':
        rows = [json.loads(line) for line in body.splitlines() if line.strip()]
        if any('cidr' not in row and row.get('type') != 'metadata' for row in rows):
            raise ValueError('Invalid Spamhaus row')
        body = '\n'.join(row['cidr'] for row in rows if 'cidr' in row)
    is_csv = not published and feed.get("parser") == "csv"
    rows = csv.reader(io.StringIO(body)) if is_csv else ([s] for s in body.splitlines())
    allowed = {ipaddress.IPv4Network(n) for n in feed.get("allowed_special", [])}
    hosts_only = feed.get('parser') in ('threatfox_api', 'threatfox_csv')
    for index, row in enumerate(rows):
        if not row or not row[0].strip() or row[0].lstrip().startswith(("#", ";", "!")):
            continue
        token = row[0].strip() if is_csv else row[0].split()[0]
        if is_csv and index == 0 and token.lower() in ("ip", "ip_address", "ip address"):
            continue
        try:
            network = ipaddress.ip_network(token, strict=False)
        except ValueError:
            result.invalid += 1
            continue
        if network.version == 6:
            result.ipv6 += 1
            continue
        # Check before filtering special ranges; never silently discard a /0.
        if hosts_only and network.prefixlen != 32:
            raise ValueError("ThreatFox snapshots must contain individual hosts")
        if network.prefixlen < 12 and network not in allowed:
            raise ValueError(f"Dangerously broad network: {network}")
        start, end = int(network.network_address), int(network.broadcast_address)
        if any(start <= hi and end >= lo for lo, hi in SPECIAL_BOUNDS) and network not in allowed:
            result.excluded_special += 1
            continue
        result.networks.add(network)
    # Upstream only, per reviewed source: a few malformed rows (e.g. leading-zero
    # octets) are dropped instead of rejecting the file. Published files: never.
    if result.invalid > (0 if published else feed.get("max_invalid_rows", 0)):
        raise ValueError(f"{result.invalid} invalid non-comment rows")
    if published and (result.ipv6 or result.excluded_special):
        raise ValueError("Published file contains IPv6 or unapproved special-use entries")
    if not published and result.ipv6 and not feed.get("allow_ipv6", False):
        raise ValueError(f"Unexpected IPv6 entries: {result.ipv6}")
    if result.excluded_special > max(1, len(result.networks) * 0.01):
        raise ValueError(f"Too many special-use entries: {result.excluded_special}")
    if not result.networks:
        raise ValueError("No valid IPv4 entries")
    return result


def intervals(networks):
    """Sorted, disjoint inclusive IPv4 ranges. Merge adjacency without expanding CIDRs."""
    result = []
    for start, end in sorted((int(n.network_address), int(n.broadcast_address)) for n in networks):
        if result and start <= result[-1][1] + 1:
            result[-1] = (result[-1][0], max(end, result[-1][1]))
        else:
            result.append((start, end))
    return result


def address_count(ranges):
    return sum(end - start + 1 for start, end in ranges)


def public_intervals(networks, feed):
    allowed = {ipaddress.IPv4Network(n) for n in feed.get("allowed_special", [])}
    return intervals((n for n in networks if n not in allowed) if allowed else networks)


def metrics(networks: set[ipaddress.IPv4Network], feed: dict) -> dict:
    return {"entries": len(networks), "public_addresses": address_count(public_intervals(networks, feed))}


def serialize(networks: set[ipaddress.IPv4Network]) -> str:
    ordered = sorted(networks, key=lambda n: (int(n.network_address), n.prefixlen))
    return "".join(f"{n.network_address if n.prefixlen == 32 else n}\n" for n in ordered)


def snapshot_body(networks, record):
    return ''.join('# ' + line + '\n' for line in record.get('attribution', [])) + serialize(networks)


def digest(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def atomic_write(path: Path, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_text(body, encoding="utf-8", newline="\n")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
