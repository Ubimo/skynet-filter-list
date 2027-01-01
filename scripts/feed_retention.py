"""Keep high-confidence hosts of a short-window API source for a limited time.

The ThreatFox API returns at most the IOCs first seen in the last 7 days. With
`"retention": {"days": 23, "min_confidence": 75}` an address stays published for
23 days after it was last returned with at least that confidence, i.e. about 30
days after it was first seen. Everything in the current response is still governed
by the source's own `min_confidence`.

The history (`generated/<source>.history`) has one `address YYYY-MM-DD` line per
qualifying host: the UTC date of the last response that contained it. Its hash is
part of the source's record in status.json, so the audit can verify it offline.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import ipaddress

from feed_policy import digest, threatfox_api_rows


def history_path(name: str) -> str:
    return f'generated/{name}.history'


def serialize_history(history: dict) -> str:
    return ''.join(f'{address} {day.isoformat()}\n' for address, day in sorted(history.items()))


def parse_history(body: str) -> dict:
    history = {}
    for line in body.splitlines():
        address, day = line.split(' ')
        history[ipaddress.IPv4Address(address)] = date.fromisoformat(day)
    if serialize_history(history) != body:
        raise ValueError('Retention history is not canonical')
    return history


def read_history(read, name: str, record: dict) -> dict:
    """The recorded history, verified by hash and count."""
    body = read(history_path(name))
    if digest(body) != record['sha256']:
        raise ValueError(f'Retention history hash mismatch: {name}')
    history = parse_history(body)
    if len(history) != record['entries']:
        raise ValueError(f'Retention history count mismatch: {name}')
    return history


def retain(upstream: str, feed: dict, current: set, previous: dict, now: datetime):
    """Returns (current plus retained networks, new history, number of retained hosts).

    Only validated public hosts of the current response enter the history. A host
    that is returned again below the threshold loses its earlier retention."""
    policy = feed['retention']
    today = now.astimezone(timezone.utc).date()
    rows, _ = threatfox_api_rows(upstream, dict(feed, min_confidence=policy['min_confidence']))
    confident = set(rows.splitlines())
    hosts = {network.network_address for network in current}
    oldest = today - timedelta(days=policy['days'])
    history = {address: day for address, day in previous.items()
               if address not in hosts and oldest <= day <= today}
    retained = {ipaddress.IPv4Network(address) for address in history}
    history.update((address, today) for address in hosts if str(address) in confident)
    return current | retained, history, len(retained)


def verify_history(read, feed: dict, record: dict, networks: set) -> None:
    """Audit: the history is intact, within its age limit and fully published."""
    recorded = record.get('retention')
    if recorded is None or not feed.get('retention'):
        return  # snapshot from before retention was configured or after it was removed
    history = read_history(read, feed['name'], recorded)
    observed = datetime.fromisoformat(record['last_success']).astimezone(timezone.utc).date()
    oldest = observed - timedelta(days=recorded['days'])
    if any(not oldest <= day <= observed for day in history.values()):
        raise ValueError(f"Retention history outside its age limit: {feed['name']}")
    if sum(day < observed for day in history.values()) > recorded['retained']:
        raise ValueError(f"Retention count mismatch: {feed['name']}")
    if not {ipaddress.IPv4Network(address) for address in history} <= networks:
        raise ValueError(f"Retained host missing from snapshot: {feed['name']}")
