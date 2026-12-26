# Current feed audit

Automatically generated; historical notes are in `AUDIT-HISTORY.md`.

- Checked at: 2026-12-26T09:50:58+00:00
- Configured sources: 20
- Contributing sources: 19
- Combined IPv4/CIDR entries: 318692
- Active / expired exceptions: 0 / 0
- Maximum fallback age: 72 hours
- Protected networks: 26 static + GitHub meta ok (134 ranges, last success 2026-12-26T09:50:58+00:00)
- Removed by protection: 17 addresses (abuseipdb-s100-30d: 1, firehol-level3: 15, threatfox-ipport: 1)

Counts are unique IPv4/CIDR entries per source, not unique addresses across sources.
Last success means successful retrieval and validation, not an upstream observation date.

| Source | State | Included | Entries | Provider timestamp | Last success |
|---|---|---|---:|---|---|
| [greensnow](https://blocklist.greensnow.co/greensnow.txt) | ok | True | 2200 | unknown | 2026-12-26T09:50:58+00:00 |
| [binarydefense](https://www.binarydefense.com/banlist.txt) | ok | True | 4362 | unknown | 2026-12-26T09:50:58+00:00 |
| [firehol-blocklist-net-ua](https://iplists.firehol.org/files/blocklist_net_ua.ipset) | ok | True | 206809 | unknown | 2026-12-26T09:50:58+00:00 |
| [cins-army](https://cinsscore.com/list/ci-badguys.txt) | ok | True | 15000 | unknown | 2026-12-26T09:50:58+00:00 |
| [firehol-cybercrime](https://iplists.firehol.org/files/cybercrime.ipset) | ok | True | 589 | 2026-12-25T13:53:38+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-dshield-1d](https://iplists.firehol.org/files/dshield_1d.netset) | ok | False | 23 | 2026-12-26T02:44:48+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-et-block](https://iplists.firehol.org/files/et_block.netset) | ok | True | 1656 | 2026-12-23T05:30:01+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-et-compromised](https://iplists.firehol.org/files/et_compromised.ipset) | ok | True | 1884 | 2026-12-23T18:33:40+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-level1](https://iplists.firehol.org/files/firehol_level1.netset) | ok | True | 4625 | 2026-12-25T07:29:46+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-level2](https://iplists.firehol.org/files/firehol_level2.netset) | ok | True | 18726 | 2026-12-26T03:42:22+00:00 | 2026-12-26T09:50:58+00:00 |
| [firehol-level3](https://iplists.firehol.org/files/firehol_level3.netset) | ok | True | 14752 | 2026-12-26T03:38:23+00:00 | 2026-12-26T09:50:58+00:00 |
| [spamhaus-drop](https://www.spamhaus.org/drop/drop_v4.json) | ok | True | 1767 | 2026-12-26T09:26:44+00:00 | 2026-12-26T09:50:58+00:00 |
| [ipsum-level2](https://raw.githubusercontent.com/stamparm/ipsum/master/levels/2.txt) | ok | True | 44077 | unknown | 2026-12-26T09:50:58+00:00 |
| [interserver-iprbl](https://sigs.interserver.net/iprbl.txt) | ok | True | 53217 | unknown | 2026-12-26T09:50:58+00:00 |
| [blocklist-de-export-ips-all](https://www.blocklist.de/downloads/export-ips_all.txt) | ok | True | 25625 | unknown | 2026-12-26T09:50:58+00:00 |
| [abuseipdb-s100-30d](https://raw.githubusercontent.com/borestad/blocklist-abuseipdb/main/abuseipdb-s100-30d.ipv4) | ok | True | 198057 | 2026-12-26T09:33:56+00:00 | 2026-12-26T09:50:58+00:00 |
| [drb-ra-IPC2s-30day](https://raw.githubusercontent.com/drb-ra/C2IntelFeeds/master/feeds/IPC2s-30day.csv) | ok | True | 198 | unknown | 2026-12-26T09:50:58+00:00 |
| [hagezi-tif](https://raw.githubusercontent.com/hagezi/dns-blocklists/main/ips/tif.txt) | ok | True | 37683 | unknown | 2026-12-26T09:50:58+00:00 |
| [threatfox-ipport](https://threatfox-api.abuse.ch/api/v1/) | ok | True | 8363 | unknown | 2026-12-26T09:50:58+00:00 |
| [threatview-high-confidence](https://threatview.io/Downloads/IP-High-Confidence-Feed.txt) | ok | True | 16268 | unknown | 2026-12-26T09:50:58+00:00 |

## Automatic redundancy observation

| Candidate | Zero-contribution days | Additional addresses | Suppressed |
|---|---:|---:|---|
| cins-army | 0 | 723 | False |
| firehol-dshield-1d | 86 | 0 | True |
| firehol-et-block | 3 | 0 | False |
| threatview-high-confidence | 0 | 1502 | False |

Suppression requires at least 14 elapsed days and daily observations against healthy non-candidate sources.
A gap over 48 hours or new coverage resets observation; a suppressed source is automatically restored when needed.
Provider timestamps describe the supplied file, not necessarily each underlying threat observation.
Failure details, exclusions, turnover and content SHA-256 hashes are in `generated/status.json`.
