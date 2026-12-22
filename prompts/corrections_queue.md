# Corrections queue

Read by the Sweep (Step 8.6). Each item is a finding from an earlier session. **None of it is to be
written as fact on this page's say-so**: verify each claim at source, then write the rows / overlays /
state changes it calls for, or record it REFUTED with the reason. Add the item id to
`state.corrections_done` either way. Up to 6 items per run, in order (one-off items only; C-07 and C-08 have their
own per-run quotas, sweep.md 8.7–8.8, and never use up the six).

**Deadlines live in `/GridDocket/obligations.json`** (sweep.md Step 1.6), not in this file: the Sweep does anything
due or overdue BEFORE new candidates, and `tracker/check_run.py` fails a run that leaves one open. A new deadline
added here must be added to obligations.json by the next Sweep (Step 1.6a).

One-off items C-01 to C-06 are all in `state.corrections_done` (closed between 5 Oct and 14 Nov 2026) and were
removed from this file on 2026-11-30; their text is in the repository history (`git log -- prompts/corrections_queue.md`)
and what they produced is in the row store. C-09 is done; C-10 is open.

---

## C-10 — Tariff terms read by the 19 Dec manual pass and never recorded (added 2026-12-22; due the first Sweep on or after 2026-12-28)

The 21 Dec Sweep ingested manual runs 2026-12-19-0008 and 2026-12-19-0046 and wrote no row and no tariff_terms entry
for the documents below, although each states large-load tariff or contract terms (sweep.md 8.2a, added the same
day; `check_run.py --manual-dir` lists them as TARIFF_DOCS from the 28 Dec run). Their text is in the manual files
in /GridDocket/manual/ (manual_<run_id>_<STATE>.json); read it there — nothing below is a term to copy.

- **AZ, APS rate case, Docket E-01345A-25-0105.** (a) The Hearing Division's Recommended Opinion and Order of
  2026-11-27 (ACC image E000056014, manual run 0008; OCR text layer, so figures are Reported unless re-read from a
  clean copy): the ordering paragraphs on Rate Schedule XHLF and the pro forma Load Commitment Agreement / ESA.
  (b) The large-load amendments filed 14-18 Dec (images E000056424, E000056416, E000056461, E000056480,
  E000056611, E000056582; manual run 0046): ALJ Amendment 3, Marquez Peterson Amendment 4, Myers Amendment 3,
  Lopez Amendment 7, Thompson Amendment 2 — record which the filings say were adopted (only Thompson 2 is
  memorialized as adopted) and "outcome not stated" for the rest. Write one Verified event for the recommended
  order's XHLF terms and one for the amendments, and a tariff_terms upsert for APS / AZ / Rate Schedule XHLF with
  status "recommended" and the terms the documents state. Then overlay E-20261221-011 (the 8-K row): its Takeaway
  cannot change, so add the new Event IDs to its Status ("terms recorded in E-…; decision text unread since
  2026-12-18"). Its priority_documents request for the final Decision stays.
- **NC, DEC rate case, Docket E-7 Sub 1329 / 1355.** The 2026-11-16 Order Accepting Stipulations in Part
  (starw1 ViewFile fcdece3e-d1ad-430a-b37d-93a1fedca3c9) and its Appendix B, the Interim Standard Form ESA. If
  E-20261221-016 already holds these terms from another copy of the same order, list the document under
  steps["8.5"].no_terms_docs naming that Event ID; otherwise record them.
- **NM, EPE rate case, Case 25-00082-UT.** The Comprehensive Stipulation (Advice Notice 317, e360
  DOC-000594102-26), including its large-load provisions.
- **WV, Case 24-0854-E-42T.** The compliance tariff sheets effective 2026-12-01 (WebDocket 675245, 675968,
  674646): record the large-load schedule's terms, or name the entry that already holds them.

Also: E-20261221-020 (DENC's rate-case stipulation creating Schedule 6LX) was classified Medium; under 8.3 (a)-(b)
it is High. Materiality cannot be overlaid (7.2), so say so in the report; brief_input.py's must_include list
carries it into the email regardless.

## C-09 — Third-quarter 2026 pipeline figures for Duke, Dominion and Entergy (added 2026-11-30; due the first Sweep on or after 2026-12-07)

The pipeline table (`metrics.json`) stops at 2026Q2 for Duke and Dominion although both reported Q3 a month
ago; the IR ledger shows them as FIGURE and the Brief lists them under `stale_pipeline`. An interactive session
on 30 Nov located the three decks but could not read the slides to the standard the table needs (a web reader's
summary, and for Dominion a slide whose text came through out of order). Read each deck's PDF text at the
address given and record what the slide states, as sweep.md 3.6 FIGURES describes. Nothing below is a figure
to copy: each is what to look for and where.

- **Duke** (deck dated 5 Nov 2026): `https://s201.q4cdn.com/583395453/files/content_files/Q3-2026-Earnings-Presentation_vF-_w-Reg-G_.pdf`.
  A second reading on 1 Dec found, on slides 9 and 10: "~7.8 GW" labelled data-center / signed ESAs; "~15.4 GW"
  labelled the high-confidence, late-stage pipeline (slide 9 speaks of signing "the rest of" it by 1H 2027, slide
  10 says it "includes" the signed ESAs: record which the slide means in the note); "~5.2 GW ... of data centers
  are under construction" (the table has no measure for it; put it in the point's note, not a new measure).
  Neither slide prints an as-of date. Period 2026Q3, measures `esa_gw` and `late_stage_gw`.
- **Dominion** (deck dated 30 Oct 2026): `https://s2.q4cdn.com/510812146/files/content_files/2026-10-30-DE-IR-3Q-2026-earnings-call-slides-vTC.pdf`,
  slide 5, "Data center contracted capacity (updated)". A second reading on 1 Dec found the values printed with
  their labels: for September 2026 "ELOA: 32.8 GW", "CLOA: 9.8 GW", "ESA: 12.2 GW", total "~54.9 GW", and
  "~6.3GW/13%" against December 2025 ("ELOA: 27.4", "CLOA: 11.0", "ESA: 10.2", "~48.5 GW"). The text gives the
  three date columns in an order that had to be matched by their sums, so confirm the September column against
  the slide before recording `seloa_gw` / `cloa_gw` / `esa_gw` for 2026Q3 with `as_of` September 2026. The
  30 Nov narrative quoted about 48.5 GW as the current total; that is the December 2025 sum. If the brief repeats
  a total, it is the one the slide prints ("~54.9 GW"), or none.
- **Entergy** (deck dated 2 Nov 2026): `https://s201.q4cdn.com/714390239/files/content_files/3Q26-Presentation.pdf`.
  The reader found no aggregate signed figure, which matches `known_absent`. Confirm, and record the issuer in
  the IR-2026Q3 obligation's `metric_not_stated` map with one sentence on what the deck does give (the range
  above the base case, if it restates it), or add the point if the deck now states one.

If a deck does not open to WebFetch, queue it as a `priority_documents` request for the manual pass and record
this item BLOCKED with the error.

## C-07 — Docket-activity backfill (ongoing until empty)
- data/backfill/enriched.jsonl: the docket-history backfill (filings since 2025-11-07 in the collector states) with
  document text, added a few hundred documents per night by the collector (collector/backfill_text.py). Each line
  carries a tier: 1 = issued by the commission/agency, 2 = filed by a watched party (matched on the cover page — a
  party's brief is often filed under its attorney's name), 3 = briefs/testimony/applications/tariffs, 4 = other.
  The batch is chosen by `python tracker/shortlist.py backfill` (sweep.md 8.7; added 2026-11-02, STRICT since
  2026-11-07): it screens out items filed before 2026-01-01, procedural paper, landowner/individual filers, items the
  store already cites and items with no beat signal (any tier), collapses each docket-month to its instruments plus a
  few party and other filings, and writes an excerpt per item for the extraction subagents. Screened items are not
  recorded (deterministic screen, sweep.md I14) and never count toward the quota. Dry run of 2026-11-07: 1,886 unprocessed → 355 passing
  (93 instruments or hyperscaler/DCC filings); 1,531 screened (420 landowner/individual,
  310 docket collapse, 256 procedural, 178 no document text, 175 watched docket without beat
  signal, 159 before 2026, 31 no beat signal, 2 already in store). At 25 a run that is about 15 Sweeps.
  Each run, after this week's candidates, take at least 25 enriched items (all that remain, if fewer) not yet done (state.backfill_cursor.done in the merged state = legacy ids + backfill_done_p*.json),
  in the order the script gives (refetched, instruments, watched-party filings, the rest by score). Treat
  each exactly like a candidate (discovery-date Event IDs). Most will already be in the store — dedupe first; a
  confirmed duplicate is simply marked done. Record processed ids in this run's backfill_done_pN.json (tracker/statefile.py done-part).
- A line with `"refetched": true` (from 2026-10-05) is a filing whose documents failed earlier (an HTML page served
  instead of the file) and have now been read. Take it even if its id is already in backfill_cursor.done, read only
  the documents that now have text, and record it in backfill_cursor.refetched_done so it is taken once.
- data/backfill/baseline_links_<date>.jsonl lists links that were already on watched pages (RTO notices,
  governors, agencies, IR decks, mirrors) when the collector first saw them — metadata only. Triage by title; for
  any that could postdate 2026-09-18 and look on-beat, WebFetch the link and treat it as a candidate (the ERCOT
  Batch Zero RFIs of 9 and 14 September are likely among them). Finish this file in the first two runs.
  **OVERDUE since 2026-10-12** (obligation C-07-baseline-links).
- Mark C-07 done when data/health/latest.json shows backfill_text status "complete" and every enriched item is
  processed or skipped.

## C-08 — New-source history backfill (ongoing until empty)
- On 2026-10-04 the collector pulled history from 2025-11-07 for the sources added after the 2026-09-18 baseline:
  Open States (state bills), CourtListener (state appellate and federal opinions), congress.gov (federal bills; the
  most recently updated ~1,000 only), Regulations.gov (DOE/EPA/NRC documents and watched-party comments), Legistar
  (9 county/city clients, data-center items), ERCOT large-load materials (meeting decks and monthly operational
  overviews) and LBNL studies (OSTI). The lines are in data/backfill/<date>.jsonl with those `source` values and a
  run_id beginning 2026-10-0; most are metadata-only, and C-07's enrichment does not pick them up.
- **Triage OVERDUE since 2026-10-12** (obligation C-08-triage); the per-run reads are obligation C-08-reads.
  `python tracker/shortlist.py c08` (sweep.md 8.8; added 2026-11-02) triages every unprocessed line by title in one
  call — the first run that uses it closes C-08-triage — and returns the next 20 in the order below.
- Volume (pull of 2026-10-04): ~336 state bills, ~75 court decisions, ~27 Regulations.gov items, ~18 ERCOT documents,
  ~10 county/city items, ~4 studies. Triage EVERY line by title and metadata in the first two runs (cheap — most bills
  and opinions are dismissed on their title); then read or WebFetch at most 20 per run, in this order: county/city actions on data centers (legistar), state bills that became law or passed a chamber
  (openstates; latest_action shows it), appellate decisions on commission orders (courtlistener), Regulations.gov
  watched-party comments, then the rest. Triage exactly like Step 3.2; read the filing file or WebFetch the url only
  for items that pass. Dedupe against the store first — the baseline already covers much of
  this. Record processed ids in this run's backfill_done_pN.json.
- ERCOT large-load items carry meta.table_metrics (MW approved to energize; observed peak consumption) with the
  sentence each came from: use them to build the ERCOT large-load series in metrics.json back to late 2025 — one
  point per Monthly Operational Overview — rather than as event rows.
- Mark C-08 done when every such line is processed or skipped.
