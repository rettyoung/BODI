# Collector status

Generated 2026-12-07 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-07-1613`: started 2026-12-07T16:13:58Z, finished 2026-12-07T16:47:44Z (34 min), trigger schedule 43 4 * * *
- 7 new items kept, 7 documents fetched, 25.7 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | ACCESS_REGRESSION | 13 | HTTP 403 for https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch | 2026-12-28 |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 13 | HTTP 403 for https://www.ferc.gov/news-events/news |
| legistar/pwcgov | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/maricopa | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/phoenix | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/mesa | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/columbus | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/sanantonio | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/fortworthgov | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/kansascity | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |
| legistar/washoe-nv | error | 1 | unexpected response {'Message': 'An error has occurred.', 'ExceptionMessage': 'A network-related or instance-specific error occurred while e |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); nyiso_icap/nyiso:library (refused_known); watch_pages/gov_oh (refused_known).

## Jurisdictions where no document could be read

- AZ: none of 2 read (2 refused, 0 failed), 8 such night(s)

Documents read last run: AZ 0/2, LA 1/1, NA 1/1, PA 1/1, TX 2/2.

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
| 2026-12-01 | 21:34 | 2 | 3 | 2 | ferc |
| 2026-12-02 | 15:19 | 23 | 20 | 1 | ferc |
| 2026-12-03 | 21:48 | 26 | 29 | 4 | ferc |
| 2026-12-04 | 14:46 | 19 | 19 | 4 | federal_register, ferc |
| 2026-12-05 | 13:43 | 95 | 160 | 1 | ferc |
| 2026-12-06 | 13:55 | 0 | 0 | 2 | ferc |
| 2026-12-07 | 16:13 | 7 | 7 | 10 | ferc |

Retention last ran 2026-12-07: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
