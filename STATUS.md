# Collector status

Generated 2026-12-27 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-27-0153`: started 2026-12-27T01:53:09Z, finished 2026-12-27T02:25:55Z (33 min), trigger schedule 41 22 * * *
- 1 new items kept, 1 documents fetched, 14.1 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | CIRCUIT_OPEN | 19 |  | 2026-12-28 |
| ferc_forms | CIRCUIT_OPEN | 9 |  |  |
| ks_kcc | ACCESS_REGRESSION | 4 | robots.txt disallows https://www.kcc.ks.gov/minutesIndex.php (ConnectTimeout(MaxRetryError("HTTPSConnectionPool(host='www.kcc.ks.gov', port= |  |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 39 | HTTP 403 for https://www.ferc.gov/news-events/news |
| legistar/pwcgov | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/pwcgov/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc&$to |
| legistar/maricopa | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/maricopa/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc&$ |
| legistar/phoenix | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/phoenix/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc&$t |
| legistar/mesa | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/mesa/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc&$top= |
| legistar/columbus | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/columbus/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc&$ |
| legistar/sanantonio | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/sanantonio/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc |
| legistar/fortworthgov | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/fortworthgov/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate de |
| legistar/kansascity | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/kansascity/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc |
| legistar/washoe-nv | blocked | 27 | HTTP 403 for https://webapi.legistar.com/v1/washoe-nv/matters?$filter=MatterIntroDate ge datetime'2026-12-23'&$orderby=MatterIntroDate desc& |
| tx_puct/new_dockets | suspect_zero | 1 | 0 listed, 0 offered |
| rss/pjm_insidelines | error | 1 | Blocked('block page (captcha) at https://insidelines.pjm.com/feed/') |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); nyiso_icap/nyiso:library (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

None.

Routed to the Friday manual pass (not counted above; the Sweep checks the pass read them): AZ (1 document(s) tonight).

Documents read last run: AZ 0/1.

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
| 2026-12-21 | 12:19 | 5 | 5 | 10 | ferc, ferc_forms |
| 2026-12-22 | 17:20 | 10 | 12 | 12 | ferc, ferc_forms |
| 2026-12-23 | 11:50 | 34 | 34 | 11 | ferc, ferc_forms |
| 2026-12-24 | 23:15 | 7 | 6 | 11 | ferc, ferc_forms, ks_kcc |
| 2026-12-25 | 15:58 | 0 | 0 | 10 | ferc, ferc_forms, ks_kcc |
| 2026-12-26 | 11:15 | 0 | 0 | 10 | congress, ferc, ferc_forms, ks_kcc |
| 2026-12-27 | 01:53 | 1 | 1 | 12 | ferc, ferc_forms, ks_kcc |

Retention last ran 2026-12-27: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
