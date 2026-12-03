# Collector status

Generated 2026-12-03 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-03-0707`: started 2026-12-03T07:07:03Z, finished 2026-12-03T07:38:14Z (31 min), trigger schedule 17 6 * * *
- 32 new items kept, 26 documents fetched, 15.3 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | CIRCUIT_OPEN | 11 |  | 2026-12-28 |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 8 | HTTP 403 for https://www.ferc.gov/news-events/news |
| watch_pages/gov_tx | blocked | 1 | robots.txt disallows https://gov.texas.gov/news (ConnectionError(MaxRetryError('HTTPSConnectionPool(host=\'gov.texas.gov\', port=443): Max r |
| rss/nrc_news | error | 1 | Blocked('HTTP 403 for https://www.nrc.gov/public-involve/rss?feed=news') |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); nyiso_icap/nyiso:library (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

- AZ: none of 3 read (3 refused, 0 failed), 4 such night(s)

Documents read last run: AL 2/2, AZ 0/3, CORP 1/1, MO 1/1, NA 2/2, NC 1/1, TX 15/16.

## Dockets the collector put on watch itself

- FERC ER27-528 (since 2026-12-01; subject: large load): LS Power Grid California, LLC: 205(d) Rate Filing: Revisions to TO Tariff to Provide for Large Load Interconnection
- FERC ER27-529 (since 2026-12-01; subject: large load): New York Independent System Operator, Inc., Central Hudson Gas & Electric Corporation, New York State Electric & Gas Cor
- FERC ER27-531 (since 2026-12-01; subject: large load): PJM Interconnection, L.L.C: 205(d) Rate Filing: Proposed Tariff Revisions for Large Loads and Compliance with EL26-67 to
- FERC ER27-532 (since 2026-12-01; subject: large load): California Independent System Operator Corporation: 205(d) Rate Filing: 2026-11-16 Large Load Tariff Amendment: Resubmis
- FERC ER27-534 (since 2026-12-01; subject: large load): DesertLink, LLC: 205(d) Rate Filing: Revisions to TO Tariff to Provide for Large Load Interconnection
- FERC ER27-506 (since 2026-12-01; subject: large load): California Independent System Operator Corporation: Compliance filing: 2026-11-16 Large Loads Tariff Amendment to be eff
- FERC ER27-508 (since 2026-12-01; subject: large load): Southern California Edison Company: Sec. 205(d) Rate Filing: SCE OSC--Large Load, TOT Revisions to be effective 2/16/202
- FERC ER27-513 (since 2026-12-01; subject: large load): Pacific Gas and Electric Company: Sec. 205(d) Rate Filing: TO: Response to Large Load Order to Show Cause in EL26-71-000
- FERC ER27-517 (since 2026-12-01; subject: large load): New York Independent System Operator, Inc: Sec. 205(d) Rate Filing: NYISO 205: Proposed Revisions re: Integration of Lar
- FERC ER27-518 (since 2026-12-01; subject: large load): LS Power Grid New York Corporation I, New York Independent System Operator, Inc: Sec. 205(d) Rate Filing: New York Indep
- FERC ER27-520 (since 2026-12-01; subject: co-locat): PECO Energy Company. [[Page 74552]]: Sec. 205(d) Rate Filing: PJM TOs Tariff Revisions for Service to Co-Located Loads a

## Last seven nights

| Date | Started (UTC) | New items | Documents | Sub-source problems | Adapters not ok |
|---|---|---|---|---|---|
| 2026-11-27 | 14:18 | 4 | 4 | 0 | eia, ferc, ok_occ |
| 2026-11-28 | 13:34 | 8 | 9 | 0 | ferc, ok_occ |
| 2026-11-29 | 13:45 | 1 | 2 | 0 | ferc, la_lpsc |
| 2026-11-30 | 16:09 | 13 | 17 | 0 | ferc |
| 2026-12-01 | 21:34 | 2 | 3 | 2 | ferc |
| 2026-12-02 | 15:19 | 23 | 20 | 1 | ferc |
| 2026-12-03 | 07:07 | 32 | 26 | 3 | ferc |

Retention last ran 2026-12-03: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
