# Current feed audit

Automatically generated; historical notes are in `AUDIT-HISTORY.md`.

- Checked at: 2026-12-17T09:43:12+00:00
- Configured sources: 21
- Contributing sources: 20
- Combined IPv4/CIDR entries: 303807
- Active / expired exceptions: 0 / 0
- Maximum fallback age: 72 hours
- Protected networks: 10 static + GitHub meta ok (132 ranges, last success 2026-12-17T09:43:12+00:00)
- Removed by protection: 6 addresses (abuseipdb-s100-30d: 1, firehol-level3: 5)

Counts are unique IPv4/CIDR entries per source, not unique addresses across sources.
Last success means successful retrieval and validation, not an upstream observation date.

| Source | State | Included | Entries | Provider timestamp | Last success |
|---|---|---|---:|---|---|
| [greensnow](https://blocklist.greensnow.co/greensnow.txt) | ok | True | 2836 | unknown | 2026-12-17T09:43:12+00:00 |
| [binarydefense](https://www.binarydefense.com/banlist.txt) | ok | True | 1509 | unknown | 2026-12-17T09:43:12+00:00 |
| [firehol-blocklist-net-ua](https://iplists.firehol.org/files/blocklist_net_ua.ipset) | ok | True | 201884 | unknown | 2026-12-17T09:43:12+00:00 |
| [cins-army](https://cinsscore.com/list/ci-badguys.txt) | ok | True | 15000 | unknown | 2026-12-17T09:43:12+00:00 |
| [firehol-cybercrime](https://iplists.firehol.org/files/cybercrime.ipset) | ok | True | 558 | 2026-12-15T16:58:58+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-dshield-1d](https://iplists.firehol.org/files/dshield_1d.netset) | ok | False | 29 | 2026-12-17T02:14:42+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-et-block](https://iplists.firehol.org/files/et_block.netset) | ok | True | 1640 | 2026-12-16T05:30:01+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-et-compromised](https://iplists.firehol.org/files/et_compromised.ipset) | ok | True | 1785 | 2026-12-16T22:24:10+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-level1](https://iplists.firehol.org/files/firehol_level1.netset) | ok | True | 4615 | 2026-12-17T02:14:42+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-level2](https://iplists.firehol.org/files/firehol_level2.netset) | ok | True | 18178 | 2026-12-17T03:02:50+00:00 | 2026-12-17T09:43:12+00:00 |
| [firehol-level3](https://iplists.firehol.org/files/firehol_level3.netset) | ok | True | 15380 | 2026-12-17T02:59:50+00:00 | 2026-12-17T09:43:12+00:00 |
| [spamhaus-drop](https://www.spamhaus.org/drop/drop_v4.json) | ok | True | 1751 | 2026-12-16T19:26:44+00:00 | 2026-12-17T09:43:12+00:00 |
| [blocklist-de-strongips](https://lists.blocklist.de/lists/strongips.txt) | ok | True | 265 | unknown | 2026-12-17T09:43:12+00:00 |
| [ipsum-level2](https://raw.githubusercontent.com/stamparm/ipsum/master/levels/2.txt) | ok | True | 42105 | unknown | 2026-12-17T09:43:12+00:00 |
| [interserver-iprbl](https://sigs.interserver.net/iprbl.txt) | ok | True | 11972 | unknown | 2026-12-17T09:43:12+00:00 |
| [blocklist-de-export-ips-all](https://www.blocklist.de/downloads/export-ips_all.txt) | ok | True | 26951 | unknown | 2026-12-17T09:43:12+00:00 |
| [abuseipdb-s100-30d](https://raw.githubusercontent.com/borestad/blocklist-abuseipdb/main/abuseipdb-s100-30d.ipv4) | ok | True | 188512 | 2026-12-17T09:33:33+00:00 | 2026-12-17T09:43:12+00:00 |
| [drb-ra-IPC2s-30day](https://raw.githubusercontent.com/drb-ra/C2IntelFeeds/master/feeds/IPC2s-30day.csv) | ok | True | 201 | unknown | 2026-12-17T09:43:12+00:00 |
| [hagezi-tif](https://raw.githubusercontent.com/hagezi/dns-blocklists/main/ips/tif.txt) | ok | True | 37044 | unknown | 2026-12-17T09:43:12+00:00 |
| [threatfox-ipport](https://threatfox-api.abuse.ch/api/v1/) | ok | True | 5787 | unknown | 2026-12-17T09:43:12+00:00 |
| [threatview-high-confidence](https://threatview.io/Downloads/IP-High-Confidence-Feed.txt) | ok | True | 16987 | unknown | 2026-12-17T09:43:12+00:00 |

## Automatic redundancy observation

| Candidate | Zero-contribution days | Additional addresses | Suppressed |
|---|---:|---:|---|
| cins-army | 0 | 1614 | False |
| firehol-dshield-1d | 77 | 0 | True |
| firehol-et-block | 0 | 1007 | False |
| threatview-high-confidence | 0 | 1570 | False |

Suppression requires at least 14 elapsed days and daily observations against healthy non-candidate sources.
A gap over 48 hours or new coverage resets observation; a suppressed source is automatically restored when needed.
Provider timestamps describe the supplied file, not necessarily each underlying threat observation.
Failure details, exclusions, turnover and content SHA-256 hashes are in `generated/status.json`.
