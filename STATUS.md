# Collector status

Generated 2026-12-31 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-31-1243`: started 2026-12-31T12:43:14Z, finished 2026-12-31T13:19:57Z (37 min), trigger schedule 43 4 * * *
- 53 new items kept, 68 documents fetched, 19.7 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | ACCESS_REGRESSION | 21 | HTTP 403 for https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch | 2026-12-28 |
| ferc_forms | ACCESS_REGRESSION | 11 | HTTP 403 for https://ecollection.ferc.gov/api/rssfeed |  |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 45 | HTTP 403 for https://www.ferc.gov/news-events/news |
| legistar/pwcgov | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/pwcgov/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc&$to |
| legistar/maricopa | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/maricopa/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc&$ |
| legistar/phoenix | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/phoenix/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc&$t |
| legistar/mesa | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/mesa/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc&$top= |
| legistar/columbus | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/columbus/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc&$ |
| legistar/sanantonio | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/sanantonio/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc |
| legistar/fortworthgov | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/fortworthgov/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate de |
| legistar/kansascity | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/kansascity/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc |
| legistar/washoe-nv | blocked | 33 | HTTP 403 for https://webapi.legistar.com/v1/washoe-nv/matters?$filter=MatterIntroDate ge datetime'2026-12-27'&$orderby=MatterIntroDate desc& |
| watch_pages/gov_la | error | 3 | HTTP 403 (an error page rendered) |
| watch_pages/nyiso_press | error | 1 | HTTP 404 (an error page rendered) |
| rss/pjm_insidelines | error | 1 | Blocked('block page (captcha) at https://insidelines.pjm.com/feed/') |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

None.

Documents read last run: CORP 3/3, FERC 1/1, MO 32/47, NA 3/3, NM 1/1, TX 10/10, US-Federal 3/3.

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
- FERC ER26-3650 (since 2026-12-24; subject: large load): Midcontinent Independent System Operator, Inc: Tariff Amendment: 2026-12-18_Deficiency Response to IRR for Large Loads t
- TX 60557 (since 2026-12-04; party: Compass Datacenters): COMPLAINT OF COMPASS DATACENTERS, LLC AGAINST THE ELECTRIC RELIABILITY COUNCIL OF TEXAS, INC.

## Last seven nights

| Date | Started (UTC) | New items | Documents | Sub-source problems | Adapters not ok |
|---|---|---|---|---|---|
| 2026-12-25 | 15:58 | 0 | 0 | 10 | ferc, ferc_forms, ks_kcc |
| 2026-12-26 | 11:15 | 0 | 0 | 10 | congress, ferc, ferc_forms, ks_kcc |
| 2026-12-27 | 22:39 | 0 | 0 | 11 | ferc, ferc_forms |
| 2026-12-28 | 13:40 | 4 | 3 | 11 | ferc, ferc_forms, ks_kcc |
| 2026-12-29 | 23:56 | 1 | 1 | 0 | ferc, ferc_forms |
| 2026-12-30 | 16:29 | 19 | 10 | 11 | ferc, ferc_forms |
| 2026-12-31 | 12:43 | 53 | 68 | 13 | ferc, ferc_forms |

Retention last ran 2026-12-31: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
