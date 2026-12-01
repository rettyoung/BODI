# Collector status

Generated 2026-11-30 by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.

## Last run

- Run `2026-12-01-0032`: started 2026-12-01T00:32:56Z, finished 2026-12-01T01:04:38Z (32 min), trigger push
- 25 new items kept, 32 documents fetched, 7.9 h since the previous full run

## Adapters not ok

| Adapter | Status | Runs | Detail | Accepted until |
|---|---|---|---|---|
| ferc | ACCESS_REGRESSION | 10 | HTTP 403 for https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch | 2026-12-28 |

## Pages, feeds and investor sites failing inside a healthy adapter

| Sub-source | Status | Nights | Detail |
|---|---|---|---|
| ir_decks/ir:PPL | blocked | 1 | block page (just a moment) at https://investors.pplweb.com/events-and-presentations |
| watch_pages/ks_minutes | suspect_zero | 1 | 0 links |
| watch_pages/ferc_news | blocked | 1 | HTTP 403 for https://www.ferc.gov/news-events/news |
| watch_pages/gov_oh | error | 1 | HTTP 404 (an error page rendered) |
| watch_pages/gov_la | suspect_zero | 1 | 0 links |

Known and routed around (not counted above): ir_decks/ir:BHE (refused_known); ir_decks/ir:Evergy (refused_known); ir_decks/ir:Exelon (refused_known); ir_decks/ir:OGE Energy (refused_known); ir_decks/ir:Oncor (refused_known); ir_decks/ir:Southern (refused_known); nyiso_icap/nyiso:library (refused_known).

## Jurisdictions where no document could be read

- AZ: none of 2 read (2 refused, 0 failed), 1 such night(s)

Documents read last run: AZ 0/2, CORP 2/2, GA 1/1, LA 1/1, MO 4/4, NC 1/1, NM 2/2, OK 5/5, SC 2/2, TX 11/11, US-Federal 1/1.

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
| 2026-12-01 | 00:32 | 25 | 32 | 5 | ferc |

The Sweep, the Brief and the manual pass report in the store mirror and the console, not here.
