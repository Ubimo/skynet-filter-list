# Current feed audit

Automatically generated; historical notes are in `AUDIT-HISTORY.md`.

- Checked at: 2026-12-12T09:56:11+00:00
- Configured sources: 21
- Contributing sources: 20
- Combined IPv4/CIDR entries: 298708
- Active / expired exceptions: 0 / 0
- Maximum fallback age: 72 hours
- Protected networks: 10 static + GitHub meta ok (132 ranges, last success 2026-12-12T09:56:11+00:00)
- Removed by protection: 6 addresses (abuseipdb-s100-30d: 1, firehol-level3: 5)

Counts are unique IPv4/CIDR entries per source, not unique addresses across sources.
Last success means successful retrieval and validation, not an upstream observation date.

| Source | State | Included | Entries | Provider timestamp | Last success |
|---|---|---|---:|---|---|
| [greensnow](https://blocklist.greensnow.co/greensnow.txt) | ok | True | 2364 | unknown | 2026-12-12T09:56:11+00:00 |
| [binarydefense](https://www.binarydefense.com/banlist.txt) | ok | True | 993 | unknown | 2026-12-12T09:56:11+00:00 |
| [firehol-blocklist-net-ua](https://iplists.firehol.org/files/blocklist_net_ua.ipset) | ok | True | 198843 | unknown | 2026-12-12T09:56:11+00:00 |
| [cins-army](https://cinsscore.com/list/ci-badguys.txt) | ok | True | 15000 | unknown | 2026-12-12T09:56:11+00:00 |
| [firehol-cybercrime](https://iplists.firehol.org/files/cybercrime.ipset) | ok | True | 551 | 2026-12-11T03:33:04+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-dshield-1d](https://iplists.firehol.org/files/dshield_1d.netset) | ok | False | 21 | 2026-12-12T01:59:48+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-et-block](https://iplists.firehol.org/files/et_block.netset) | ok | True | 1645 | 2026-12-10T05:30:02+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-et-compromised](https://iplists.firehol.org/files/et_compromised.ipset) | ok | True | 1801 | 2026-12-11T21:30:09+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-level1](https://iplists.firehol.org/files/firehol_level1.netset) | ok | True | 4618 | 2026-12-11T20:55:03+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-level2](https://iplists.firehol.org/files/firehol_level2.netset) | ok | True | 18143 | 2026-12-12T04:41:36+00:00 | 2026-12-12T09:56:11+00:00 |
| [firehol-level3](https://iplists.firehol.org/files/firehol_level3.netset) | ok | True | 14359 | 2026-12-12T04:41:01+00:00 | 2026-12-12T09:56:11+00:00 |
| [spamhaus-drop](https://www.spamhaus.org/drop/drop_v4.json) | ok | True | 1756 | 2026-12-10T15:26:44+00:00 | 2026-12-12T09:56:11+00:00 |
| [blocklist-de-strongips](https://lists.blocklist.de/lists/strongips.txt) | ok | True | 275 | unknown | 2026-12-12T09:56:11+00:00 |
| [ipsum-level2](https://raw.githubusercontent.com/stamparm/ipsum/master/levels/2.txt) | ok | True | 40044 | unknown | 2026-12-12T09:56:11+00:00 |
| [interserver-iprbl](https://sigs.interserver.net/iprbl.txt) | ok | True | 7734 | unknown | 2026-12-12T09:56:11+00:00 |
| [blocklist-de-export-ips-all](https://www.blocklist.de/downloads/export-ips_all.txt) | ok | True | 25149 | unknown | 2026-12-12T09:56:11+00:00 |
| [abuseipdb-s100-30d](https://raw.githubusercontent.com/borestad/blocklist-abuseipdb/main/abuseipdb-s100-30d.ipv4) | ok | True | 181506 | 2026-12-12T09:34:35+00:00 | 2026-12-12T09:56:11+00:00 |
| [drb-ra-IPC2s-30day](https://raw.githubusercontent.com/drb-ra/C2IntelFeeds/master/feeds/IPC2s-30day.csv) | ok | True | 208 | unknown | 2026-12-12T09:56:11+00:00 |
| [hagezi-tif](https://raw.githubusercontent.com/hagezi/dns-blocklists/main/ips/tif.txt) | ok | True | 35645 | unknown | 2026-12-12T09:56:11+00:00 |
| [threatfox-ipport](https://threatfox-api.abuse.ch/api/v1/) | ok | True | 7804 | unknown | 2026-12-12T09:56:11+00:00 |
| [threatview-high-confidence](https://threatview.io/Downloads/IP-High-Confidence-Feed.txt) | ok | True | 14579 | unknown | 2026-12-12T09:56:11+00:00 |

## Cloudflare overlap monitoring

[IPv4 reference](https://www.cloudflare.com/ips-v4/) · ok · last success 2026-12-12T09:56:11+00:00

Shared addresses are review candidates. Monitoring never exempts or blocks an address.

Published addresses in Cloudflare ranges — 585 (first observation).
An address can appear under multiple sources. New counts refer to the published union.

| Included source | Addresses | New |
|---|---:|---:|
| blocklist-de-export-ips-all | 10 | 0 |
| firehol-level2 | 10 | 0 |
| firehol-level3 | 5 | 0 |
| interserver-iprbl | 570 | 0 |

See `cdn_monitor.new_matches` in [status.json](generated/status.json) for new IPs and CIDRs.

## Automatic redundancy observation

| Candidate | Zero-contribution days | Additional addresses | Suppressed |
|---|---:|---:|---|
| cins-army | 0 | 450 | False |
| firehol-dshield-1d | 72 | 0 | True |
| firehol-et-block | 2 | 0 | False |
| threatview-high-confidence | 0 | 1701 | False |

Suppression requires at least 14 elapsed days and daily observations against healthy non-candidate sources.
A gap over 48 hours or new coverage resets observation; a suppressed source is automatically restored when needed.
Provider timestamps describe the supplied file, not necessarily each underlying threat observation.
Failure details, exclusions, turnover and content SHA-256 hashes are in `generated/status.json`.
