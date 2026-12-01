"""Load, validate and merge the Grid Docket row store.

The system of record is OneDrive /GridDocket/ (rows.json manifest + immutable
rows_pN.json parts). Scheduled runs download the live store into store_live/
and run every tool against it (`--store store_live`). `store/` in this repo is a
frozen copy of the 2026-09-18 baseline (rows_p1..p4), kept for tests and CI.
"""
import hashlib
import json
import os
import re

from vocab import COLUMNS, LEVERS, SUBJECTS, VENUES, INSTRUMENTS, MATERIALITY, CONFIDENCE, YESNO, JURISDICTIONS

HERE = os.path.dirname(os.path.abspath(__file__))
STORE = os.path.join(os.path.dirname(HERE), "store")
EID = re.compile(r"^E-\d{8}-\d{3}$")


def part_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# Parts are immutable. A later part changes an earlier event only through overlays, applied
# at load in manifest order, so history stays auditable and no part is ever rewritten:
#   "supersedes": [{"old_event_id", "new_event_id", "reason"}]   -> Superseded = "Yes" on every old row
#   "overlays":   [{"event_id", "column", "value", "reason"}]    -> only the columns below
OVERLAY_COLUMNS = ("Status", "Next Milestone", "Next Date", "Appeal", "Superseded")


def apply_overlays(rows, part):
    ix = {c: i for i, c in enumerate(COLUMNS)}
    probs = []
    ids = {r[1] for r in rows}
    for s in part.get("supersedes") or []:
        if s.get("old_event_id") not in ids:
            probs.append(f"supersedes unknown event {s.get('old_event_id')}")
        for r in rows:
            if r[1] == s.get("old_event_id"):
                r[ix["Superseded"]] = "Yes"
    for o in part.get("overlays") or []:
        if o.get("column") not in OVERLAY_COLUMNS:
            probs.append(f"overlay on non-overlayable column {o.get('column')!r}")
            continue
        if o.get("event_id") not in ids:
            probs.append(f"overlay on unknown event {o.get('event_id')}")
        for r in rows:
            if r[1] == o.get("event_id"):
                r[ix[o["column"]]] = o.get("value") or ""
    return probs


def load(store=STORE, extra_part=None, problems=None):
    """Return (columns, rows) concatenated in manifest order, overlays applied.
    extra_part: a part dict not yet in the manifest (to validate before committing)."""
    man = json.load(open(os.path.join(store, "rows.json")))
    rows, columns = [], None
    parts = [json.load(open(os.path.join(store, p["file"]))) for p in man["parts"]]
    if extra_part:
        parts.append(extra_part)
    for d in parts:
        if d.get("columns"):
            if columns and d["columns"] != columns:
                raise ValueError("column order differs between parts")
            columns = d["columns"]
        rows.extend([list(r) for r in d["data"]])
        pr = apply_overlays(rows, d)
        if problems is not None:
            problems.extend(pr)
    columns = columns or man.get("columns") or COLUMNS
    if columns != COLUMNS:
        raise ValueError(f"column order differs from schema: {columns}")
    return columns, rows


def validate(rows):
    """Return a list of problems. Empty list = clean."""
    probs = []
    ix = {c: i for i, c in enumerate(COLUMNS)}
    checks = {"Subject": SUBJECTS, "Venue": VENUES, "Instrument": INSTRUMENTS, "Materiality": MATERIALITY,
              "Confidence": CONFIDENCE, "Appeal": YESNO, "Superseded": YESNO, "Jurisdiction": JURISDICTIONS}
    for n, r in enumerate(rows, start=2):
        if len(r) != 26:
            probs.append(f"row {n}: {len(r)} cells, expected 26")
            continue
        if not EID.match(str(r[ix["Event ID"]])):
            probs.append(f"row {n}: bad Event ID {r[ix['Event ID']]!r}")
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(r[ix["Date"]])):
            probs.append(f"row {n}: bad Date {r[ix['Date']]!r}")
        for col, vocab in checks.items():
            if r[ix[col]] not in vocab:
                probs.append(f"row {n}: {col} {r[ix[col]]!r} outside vocabulary")
        for lv in LEVERS:
            if r[ix[lv]] not in (1, None, ""):
                probs.append(f"row {n}: lever {lv} = {r[ix[lv]]!r} (must be 1 or blank)")
    # one Event ID = one date (otherwise its rows would not stay adjacent after sorting)
    dates = {}
    for r in rows:
        if len(r) == 26:
            dates.setdefault(r[1], set()).add(r[0])
    for eid, ds in dates.items():
        if len(ds) > 1:
            probs.append(f"{eid}: rows carry different dates {sorted(ds)} — exploded rows must share one date")
    return probs


HEADLINE_MAX = 230     # what the workbook's fixed 76-point row shows at the Headline column's width
GENERIC_URL = re.compile(r"elibrary\.ferc\.gov/eLibrary/search/?$|^https?://[^/]+/?$", re.I)
STAGES = ["Decided", "In effect", "On appeal", "Pending decision", "In hearing", "Proposed", "Withdrawn or rejected",
          "Disclosure", "Other"]
_STAGE_RULES = [
    ("On appeal", r"\b(appeal|rehearing|reconsideration|petition for review|under review by the court)"),
    ("Withdrawn or rejected", r"\b(withdrawn|rejected|denied|dismissed|vacated|terminated|superseded|stalled|abeyance|paused|dark since)"),
    ("In effect", r"\b(in effect|effective\b|took effect|in force|interim basis|live\b)"),
    ("Decided", r"\b(approved|adopted|final\b|order (issued|entered)|granted|accepted|decided|enacted|signed|published|passed both)"),
    ("Pending decision", r"\b(awaiting|pending|under advisement|under commission review|recommended (opinion|order|decision)|proposal for decision|briefs? (filed|due)|decision due|order to follow)"),
    ("In hearing", r"\b(hearing|testimony|discovery|procedural schedule|comments?\b|evidentiary|responses due|contested|in committee|passed (house|senate)|exhibits admitted|stakeholder)"),
    ("Proposed", r"\b(filed|proposed|application|petition|requested|suspended|notice of|draft|open(ed)?\b|initiated|introduced|proceeding established|active|scheduled|concept|task force|board action)"),
    ("Disclosure", r"\b(disclos|earnings|reported|quarter|deck|10-q|8-k|presentation|announced|commit(ted|ment))"),
]


def stage(status, appeal=None):
    """A controlled stage read off the free-text Status column (267 distinct values in 449 live rows on
    2026-11-30, so the column could not be filtered). The 26 columns are not changed: the stage is derived when
    a view is built. First matching rule wins; the order puts the later procedural state first."""
    if str(appeal or "").strip().lower() == "yes":
        return "On appeal"
    t = str(status or "")
    for name, rx in _STAGE_RULES:
        if re.search(rx, t, re.I):
            return name
    return "Other"


def warnings(rows, since=None):
    """Things worth fixing that never block a write (validate() blocks). since = an Event ID date prefix
    'YYYYMMDD': only rows of events found on or after it are checked, so old rows are not reported every week."""
    ix = {c: i for i, c in enumerate(COLUMNS)}
    out = []
    for n, r in enumerate(rows, start=2):
        if len(r) != 26:
            continue
        eid = str(r[ix["Event ID"]])
        if since and eid[2:10] < since:
            continue
        hl = str(r[ix["Headline"]] or "")
        if len(hl) > HEADLINE_MAX:
            out.append(f"{eid}: Headline is {len(hl)} characters; the workbook row shows about {HEADLINE_MAX}")
        url = str(r[ix["Source URL"]] or "")
        if GENERIC_URL.search(url):
            out.append(f"{eid}: Source URL is a search or home page, not the document ({url})")
        nd = str(r[ix["Next Date"]] or "")
        if nd and not re.match(r"^\d{4}-\d{2}-\d{2}$", nd):
            out.append(f"{eid}: Next Date {nd!r} is not a date")
    return out


def sort_rows(rows):
    """(Date, Event ID) descending; rows sharing an Event ID stay adjacent in
    their stored order."""
    order = {}
    for i, r in enumerate(rows):
        order.setdefault(r[1], i)
    return sorted(rows, key=lambda r: (r[0], r[1], -order[r[1]]), reverse=True)


def events(rows):
    """Group rows into events in display order (console data shape)."""
    out, by = [], {}
    for r in sort_rows(rows):
        eid = r[1]
        if eid not in by:
            e = {"id": eid, "date": r[0], "subject": r[4], "venue": r[5], "instrument": r[6],
                 "document": r[7], "headline": r[8], "takeaway": r[9], "status": r[10],
                 "stage": stage(r[10], r[15]),
                 "nm": r[11], "nd": r[12] or None, "mat": r[13], "conf": r[14], "appeal": r[15],
                 "sup": r[16], "levers": [LEVERS[i] for i in range(8) if r[17 + i] == 1],
                 "url": r[25], "ents": []}
            by[eid] = e
            out.append(e)
        by[eid]["ents"].append([r[2], r[3]])
    return out


def write_seen(store, out, extra_part=None):
    """Dedupe index derived from the row store: event id -> {date, doc, n, urls}, plus every Source URL and
    stamp source_url as top-level strings. It is never uploaded; the rows on OneDrive are the record."""
    _, rows = load(store, extra_part=extra_part)
    idx, urls = {}, set()
    for r in rows:
        e = idx.setdefault(r[1], {"date": r[0], "doc": (r[7] or "")[:110], "n": 0})
        e["n"] += 1
        if r[25]:
            urls.add(r[25])
    man = json.load(open(os.path.join(store, "rows.json")))
    parts = [json.load(open(os.path.join(store, p["file"]))) for p in man["parts"]] + ([extra_part] if extra_part else [])
    for d in parts:
        for s in d.get("stamps") or []:
            if s.get("source_url"):
                urls.add(s["source_url"])
    obj = {"schema": "grid-docket-seen-index-v2", "derived_from": "row store (tracker/rowstore.py --write-seen)",
           "events": len(idx), "index": idx, "source_urls": sorted(urls)}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)
    return len(idx)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Validate the row store, optionally with a new part not yet committed.")
    ap.add_argument("--store", default=STORE)
    ap.add_argument("--part", help="path to a new rows_pN.json to validate together with the store")
    ap.add_argument("--write-seen", metavar="PATH",
                    help="write the dedupe index derived from the rows (+ --part) to PATH and exit 0 "
                         "(replaces the uploaded seen_index.json, 2026-11-09)")
    a = ap.parse_args()
    if a.write_seen:
        extra = json.load(open(a.part)) if a.part else None
        n = write_seen(a.store, a.write_seen, extra)
        print(f"SEEN index derived from the row store: {n} events -> {a.write_seen}")
        raise SystemExit(0)
    extra = json.load(open(a.part)) if a.part else None
    probs = []
    _, rows = load(a.store, extra_part=extra, problems=probs)
    probs += validate(rows)
    if extra:
        old = set()
        for p in json.load(open(os.path.join(a.store, "rows.json")))["parts"]:
            old |= {r[1] for r in json.load(open(os.path.join(a.store, p["file"])))["data"]}
        clash = sorted({r[1] for r in extra["data"]} & old)
        if clash:
            probs.append(f"new part reuses existing Event IDs: {clash[:10]}")
    ev = len({r[1] for r in rows})
    # warnings never change the exit code; with --part they cover only that part's events
    warn = warnings(rows, since=min((str(r[1])[2:10] for r in extra["data"]), default=None) if extra else None)
    print(json.dumps({"rows": len(rows), "events": ev, "problems": probs[:50], "n_problems": len(probs),
                      "warnings": warn[:30], "n_warnings": len(warn)}, indent=1))
    raise SystemExit(1 if probs else 0)
