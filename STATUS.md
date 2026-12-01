# Collector status

Generated 2026-12-01 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-01-0139`: started 2026-12-01T01:39:24Z, finished 2026-12-01T02:11:07Z (32 min), trigger push
- 4 new items kept, 8 documents fetched, 0.6 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | CIRCUIT_OPEN | 10 |  | 2026-12-28 |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| watch_pages/ferc_news | blocked | 2 | HTTP 403 for https://www.ferc.gov/news-events/news |
| watch_pages/gov_oh | error | 2 | HTTP 404 (an error page rendered) |
| watch_pages/gov_la | suspect_zero | 2 | 0 links |
| rss/nrc_news | error | 1 | Blocked('HTTP 403 for https://www.nrc.gov/public-involve/rss?feed=news') |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:PPL (refused_known); ir_decks/ir:Southern (refused_known); nyiso_icap/nyiso:library (refused_known).

## Jurisdictions where no document could be read

None.

Documents read last run: TX 8/8.

## Dockets the collector put on watch itself

None. (A new docket that names a watched party or large loads on its face is added here and read from the next night; the Sweep proposes it for `config/watchlist.yaml`.)

## Last seven nights

| Date | Started (UTC) | New items | Documents | Sub-source problems | Adapters not ok |
|---|---|---|---|---|---|
| 2026-11-25 | 14:55 | 39 | 45 | 0 | ferc |
| 2026-11-26 | 14:24 | 35 | 26 | 0 | ferc, ok_occ |
| 2026-11-27 | 14:18 | 4 | 4 | 0 | eia, ferc, ok_occ |
| 2026-11-28 | 13:34 | 8 | 9 | 0 | ferc, ok_occ |
| 2026-11-29 | 13:45 | 1 | 2 | 0 | ferc, la_lpsc |
| 2026-11-30 | 16:09 | 13 | 17 | 0 | ferc |
| 2026-12-01 | 01:39 | 4 | 8 | 4 | ferc |

Retention last ran 2026-12-01: text trimmed from 0 filing files older than 120 days (0.0 MB).

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
