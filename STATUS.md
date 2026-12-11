# Collector status

Generated 2026-12-11 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-11-1147`: started 2026-12-11T11:47:01Z, finished 2026-12-11T12:16:48Z (30 min), trigger schedule 41 22 * * *
- 25 new items kept, 28 documents fetched, 14.5 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| federal_register | ACCESS_REGRESSION | 1 | block page (captcha) at https://www.federalregister.gov/documents/full_text/text/2026/12/11/2026-25209.txt |  |
| ferc | CIRCUIT_OPEN | 14 |  | 2026-12-28 |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 18 | HTTP 403 for https://www.ferc.gov/news-events/news |
| legistar/pwcgov | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/pwcgov/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc&$to |
| legistar/maricopa | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/maricopa/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc&$ |
| legistar/phoenix | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/phoenix/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc&$t |
| legistar/mesa | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/mesa/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc&$top= |
| legistar/columbus | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/columbus/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc&$ |
| legistar/sanantonio | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/sanantonio/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc |
| legistar/fortworthgov | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/fortworthgov/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate de |
| legistar/kansascity | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/kansascity/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc |
| legistar/washoe-nv | blocked | 6 | HTTP 403 for https://webapi.legistar.com/v1/washoe-nv/matters?$filter=MatterIntroDate ge datetime'2026-12-07'&$orderby=MatterIntroDate desc& |
| watch_pages/nyiso_press | error | 1 | HTTP 404 (an error page rendered) |
| watch_pages/gov_tx | blocked | 1 | robots.txt disallows https://gov.texas.gov/news (ConnectionError(MaxRetryError('HTTPSConnectionPool(host=\'gov.texas.gov\', port=443): Max r |
| watch_pages/pjm_news | blocked | 1 | HTTP 403 for https://www.pjm.com/m/About-PJM/Newsroom |
| watch_pages/pjm_rpm | blocked | 1 | HTTP 403 for https://www.pjm.com/markets-and-operations/rpm |
| rss/pjm_insidelines | error | 1 | Blocked('block page (captcha) at https://insidelines.pjm.com/feed/') |
| ir_decks/ir:Evergy | suspect_zero | 1 | page loaded, 0 document links |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

- AZ: none of 6 read (6 refused, 0 failed), 12 such night(s)

Documents read last run: AL 2/2, AZ 0/6, GA 1/2, MO 2/2, NC 1/1, TX 14/15.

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
- TX 60557 (since 2026-12-04; party: Compass Datacenters): COMPLAINT OF COMPASS DATACENTERS, LLC AGAINST THE ELECTRIC RELIABILITY COUNCIL OF TEXAS, INC.

## Last seven nights

| Date | Started (UTC) | New items | Documents | Sub-source problems | Adapters not ok |
|---|---|---|---|---|---|
| 2026-12-05 | 13:43 | 95 | 160 | 1 | ferc |
| 2026-12-06 | 13:55 | 0 | 0 | 2 | ferc |
| 2026-12-07 | 16:13 | 7 | 7 | 10 | ferc |
| 2026-12-08 | 07:51 | 50 | 51 | 12 | ferc |
| 2026-12-09 | 20:49 | 27 | 22 | 11 | az_acc, ferc, ok_occ |
| 2026-12-10 | 20:11 | 57 | 58 | 10 | ferc, ok_occ |
| 2026-12-11 | 11:47 | 25 | 28 | 16 | federal_register, ferc |

Retention last ran 2026-12-11: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
