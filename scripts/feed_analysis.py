"""Exact IPv4 interval algebra, bounded exceptions and redundancy observation."""
from __future__ import annotations
from datetime import datetime, timedelta
import ipaddress
import json
from pathlib import Path

from feed_policy import SPECIAL, address_count, intervals, public_intervals


SPECIAL_INTERVALS = intervals(SPECIAL)


def subtract(base, exclusions):
    result = []
    j = 0
    for start, end in base:
        while j < len(exclusions) and exclusions[j][1] < start:
            j += 1
        k = j
        while k < len(exclusions) and exclusions[k][0] <= end:
            lo, hi = exclusions[k]
            if lo > start:
                result.append((start, lo - 1))
            start = max(start, hi + 1)
            if start > end:
                break
            k += 1
        if start <= end:
            result.append((start, end))
    return result


def to_networks(ranges):
    return {n for start, end in ranges for n in ipaddress.summarize_address_range(
        ipaddress.IPv4Address(start), ipaddress.IPv4Address(end))}


def turnover(current, previous, feed):
    old = public_intervals(previous, feed)
    new = public_intervals(current, feed)
    added, removed = address_count(subtract(new, old)), address_count(subtract(old, new))
    return {'added_addresses': added, 'removed_addresses': removed,
            'added_ratio': added / max(1, address_count(new)),
            'removed_ratio': removed / max(1, address_count(old))}


def load_allowlist(root: Path, now: datetime, read=None):
    if read is None:
        path = root / 'allowlist.json'
        body = path.read_text(encoding='utf-8') if path.exists() else '[]'
    else:
        body = read('allowlist.json')
    records = json.loads(body)
    if not isinstance(records, list):
        raise ValueError('allowlist.json must be a list')
    active, expired, seen = [], [], set()
    for item in records:
        network = ipaddress.ip_network(item['cidr'], strict=True)
        expires = datetime.fromisoformat(item['expires_at'])
        if network.version != 4 or network.prefixlen < 24:
            raise ValueError('Exceptions must be targeted IPv4 networks (/24 or narrower)')
        if not item.get('reason', '').strip() or expires.tzinfo is None or str(network) in seen:
            raise ValueError('Exceptions require a reason, timezone-aware expiry and unique CIDR')
        seen.add(str(network))
        (active if expires > now else expired).append(item)
    return active, expired


def combine(network_sets, exceptions, protected=(), *, omitted=()):
    """Published union: never contains special-use space, even if a source may
    (e.g. FireHOL level1 fullbogons via allowed_special). Routers would otherwise
    receive RFC1918, CGNAT, loopback or multicast ranges as block rules.
    Protected infrastructure (protected.json, GitHub meta) is removed as well."""
    union = intervals(n for networks in network_sets for n in networks)
    excluded = intervals([*(ipaddress.ip_network(item['cidr']) for item in exceptions), *SPECIAL, *protected])
    published = subtract(union, excluded)
    # The full union equals the selected union iff each omitted contribution is
    # already covered. Compare exact ranges before the single CIDR conversion.
    for networks in omitted:
        if subtract(subtract(intervals(networks), excluded), published):
            raise ValueError('Redundancy suppression would lose coverage')
    return to_networks(published)


def verified_combination(networks, records, exceptions, protected):
    selected, omitted = [], []
    for name, nets in networks.items():
        (selected if records[name]['included'] else omitted).append(nets)
    return combine(selected, exceptions, protected, omitted=omitted)


def protection_effect(networks, exceptions, protected, included):
    """Addresses that protection removes from the union, overall and per source.
    Only addresses that would otherwise be published count (after exceptions and
    special-use removal), so the numbers explain the published difference."""
    base_excluded = intervals([*(ipaddress.ip_network(item['cidr']) for item in exceptions), *SPECIAL])
    shield = intervals(protected)

    def removed(nets):
        base = subtract(intervals(nets), base_excluded)
        return address_count(base) - address_count(subtract(base, shield))

    union = [n for name, nets in networks.items() if included[name] for n in nets]
    per_source = {name: count for name, nets in sorted(networks.items())
                  if (count := removed(nets))}
    return {'removed_addresses': removed(union), 'removed_by_source': per_source}


def overlaps(networks, protected) -> bool:
    ranges = intervals(networks)
    return subtract(ranges, intervals(protected)) != ranges


def overlaps_special(networks) -> bool:
    ranges = intervals(networks)
    return subtract(ranges, SPECIAL_INTERVALS) != ranges


def select_sources(feeds, records, networks, previous, now):
    """Candidates cannot use one another as coverage evidence (no circular removal)."""
    healthy_core = intervals(n for f in feeds if not f.get('redundancy_candidate')
                             and records[f['name']]['status'] == 'ok'
                             for n in networks.get(f['name'], set()))
    evidence = {}
    for feed in feeds:
        name = feed['name']
        record = records[name]
        record['included'] = record['status'] in ('ok', 'stale')
        if not feed.get('redundancy_candidate'):
            continue
        old = previous.get(name, {})
        unique = address_count(subtract(intervals(networks.get(name, set())), healthy_core))
        same_policy = old.get('policy') == feed
        valid = record['status'] == 'ok' and unique == 0
        since, days = now, 0
        if valid:
            days = 1
            if same_policy and old.get('since'):
                last = datetime.fromisoformat(old['last_observed'])
                if timedelta(0) <= now - last <= timedelta(hours=48):
                    since = datetime.fromisoformat(old['since'])
                    days = old['days'] + int(now.date() != last.date())
            suppressed = days >= 14 and now - since >= timedelta(days=14)
        else:
            suppressed = False
        evidence[name] = {'policy': feed, 'since': since.isoformat(timespec='seconds') if valid else None,
                          'last_observed': now.isoformat(timespec='seconds'), 'days': days,
                          'unique_addresses': unique, 'suppressed': suppressed}
        record['included'] = record['included'] and not suppressed
    return evidence
