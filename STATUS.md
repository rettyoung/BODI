# Collector status

Generated 2026-12-22 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-22-1720`: started 2026-12-22T17:20:43Z, finished 2026-12-22T18:05:49Z (45 min), trigger push
- 10 new items kept, 12 documents fetched, 13.3 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | ACCESS_REGRESSION | 18 | HTTP 403 for https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch | 2026-12-28 |
| ferc_forms | ACCESS_REGRESSION | 8 | HTTP 403 for https://ecollection.ferc.gov/api/rssfeed |  |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 33 | HTTP 403 for https://www.ferc.gov/news-events/news |
| legistar/pwcgov | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/pwcgov/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc&$to |
| legistar/maricopa | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/maricopa/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc&$ |
| legistar/phoenix | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/phoenix/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc&$t |
| legistar/mesa | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/mesa/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc&$top= |
| legistar/columbus | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/columbus/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc&$ |
| legistar/sanantonio | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/sanantonio/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc |
| legistar/fortworthgov | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/fortworthgov/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate de |
| legistar/kansascity | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/kansascity/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc |
| legistar/washoe-nv | blocked | 21 | HTTP 403 for https://webapi.legistar.com/v1/washoe-nv/matters?$filter=MatterIntroDate ge datetime'2026-12-19'&$orderby=MatterIntroDate desc& |
| watch_pages/nyiso_press | error | 1 | HTTP 404 (an error page rendered) |
| watch_pages/gov_tx | blocked | 1 | robots.txt disallows https://gov.texas.gov/news (ConnectionError(MaxRetryError('HTTPSConnectionPool(host=\'gov.texas.gov\', port=443): Max r |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

- US-Federal: none of 1 read (1 refused, 0 failed), 1 such night(s)

Documents read last run: FERC 2/2, GA 1/1, NA 1/1, NC 3/3, TX 4/4, US-Federal 0/1.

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
| 2026-12-16 | 08:50 | 62 | 61 | 10 | ferc, ferc_forms |
| 2026-12-17 | 15:22 | 17 | 9 | 12 | al_psc, ferc, ferc_forms |
| 2026-12-18 | 10:47 | 68 | 56 | 10 | ferc, ferc_forms, ok_occ |
| 2026-12-19 | 21:40 | 12 | 13 | 10 | ferc, ferc_forms |
| 2026-12-20 | 14:48 | 3 | 2 | 13 | ferc, ferc_forms |
| 2026-12-21 | 12:19 | 5 | 5 | 10 | ferc, ferc_forms |
| 2026-12-22 | 17:20 | 10 | 12 | 12 | ferc, ferc_forms |

Retention last ran 2026-12-22: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
