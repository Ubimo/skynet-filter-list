"""Report shared Cloudflare addresses. Nothing here changes the published union."""
from __future__ import annotations

from datetime import datetime
import ipaddress

from feed_analysis import overlaps_special, subtract, to_networks
from feed_policy import address_count, digest, intervals, serialize

CLOUDFLARE_URL = "https://www.cloudflare.com/ips-v4/"


def parse_ranges(lines):
    # Reject incomplete or implausible provider responses before replacing a good reference.
    if not isinstance(lines, list) or not 4 <= len(lines) <= 256:
        raise ValueError("Unexpected Cloudflare IPv4 range count")
    networks = {ipaddress.IPv4Network(line) for line in lines}
    if (len(networks) != len(lines) or any(n.prefixlen < 12 for n in networks)
            or overlaps_special(networks) or address_count(intervals(networks)) > 2**23):
        raise ValueError("Invalid Cloudflare IPv4 coverage")
    return networks


def validated_ranges(reference, checked):
    status = reference["status"]
    if reference["url"] != CLOUDFLARE_URL or status not in ("ok", "stale", "missing"):
        raise ValueError("Invalid CDN reference")
    if (status == "ok") == bool(reference["error"]):
        raise ValueError("Inconsistent CDN error state")
    if status == "missing":
        if reference["last_success"] is not None or reference["ranges"] or reference["sha256"] is not None:
            raise ValueError("Unexpected data for missing CDN reference")
        return set()
    last = datetime.fromisoformat(reference["last_success"])
    if last.tzinfo is None or last > checked or (status == "ok" and last != checked):
        raise ValueError("Invalid CDN reference time")
    networks = parse_ranges(reference["ranges"])
    if digest(serialize(networks)) != reference["sha256"]:
        raise ValueError("CDN reference hash mismatch")
    return networks


def refresh_reference(fetch, previous, now):
    """Keep the last validated reference on failure. Monitoring is advisory."""
    try:
        nets = parse_ranges(fetch(CLOUDFLARE_URL).splitlines())
        body = serialize(nets)
        return {"url": CLOUDFLARE_URL, "status": "ok", "last_success": now.isoformat(timespec="seconds"),
                "ranges": body.splitlines(), "sha256": digest(body), "error": None}
    except Exception as error:
        reason = f"{type(error).__name__}: {error}"
        if previous:
            try:
                fallback = dict(previous["reference"], status="stale", error=reason)
                validated_ranges(fallback, now)
                return fallback
            except (KeyError, ValueError, TypeError):
                pass
        return {"url": CLOUDFLARE_URL, "status": "missing", "last_success": None,
                "ranges": [], "sha256": None, "error": reason}


def intersection(reference, networks):
    # A intersect B = A minus (A minus B). Work with intervals even for large CIDRs.
    return subtract(reference, subtract(reference, intervals(networks)))


def monitor_record(reference, previous_matches, state, networks, combined):
    """Reproducible from the stored reference, prior overlap and current source snapshots."""
    cloudflare = validated_ranges(reference, datetime.fromisoformat(state["checked_at"]))
    if not cloudflare:
        return {"reference": reference, "matches": None, "addresses": None}
    hits = intersection(intervals(cloudflare), combined)
    previous = intervals(ipaddress.IPv4Network(s) for s in previous_matches) if previous_matches is not None else None
    added = subtract(hits, previous) if previous is not None else []
    by_source = {}
    if hits:
        for name, nets in sorted(networks.items()):
            if state["sources"][name]["included"] and (part := intersection(hits, nets)):
                by_source[name] = {"addresses": address_count(part),
                                   "new": address_count(added) - address_count(subtract(added, part))}
    return {"reference": reference, "previous_matches": previous_matches,
            "matches": serialize(to_networks(hits)).splitlines(), "addresses": address_count(hits),
            "new_matches": serialize(to_networks(added)).splitlines(), "new_addresses": address_count(added),
            "removed_addresses": address_count(subtract(previous, hits)) if previous is not None else 0,
            "by_source": by_source}


def report_lines(monitor):
    if not monitor:
        return []
    ref = monitor["reference"]
    lines = ["", "## Cloudflare overlap monitoring", "",
             f"[IPv4 reference]({CLOUDFLARE_URL}) · {ref['status']} · last success {ref['last_success'] or 'never'}",
             "", "Shared addresses are review candidates. Monitoring never exempts or blocks an address."]
    if ref["status"] == "missing":
        return lines + ["", "No reference available. Overlap is unknown."]
    change = ("first observation" if monitor["previous_matches"] is None else
              f"{monitor['new_addresses']} new, {monitor['removed_addresses']} removed")
    lines += ["", f"Published addresses in Cloudflare ranges — {monitor['addresses']} ({change}).",
              "An address can appear under multiple sources. New counts refer to the published union.",
              "", "| Included source | Addresses | New |", "|---|---:|---:|"]
    for name, counts in monitor["by_source"].items():
        lines.append(f"| {name} | {counts['addresses']} | {counts['new']} |")
    return lines + ["", "See `cdn_monitor.new_matches` in [status.json](generated/status.json) for new IPs and CIDRs."]
