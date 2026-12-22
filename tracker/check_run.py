"""Completeness gate for a Sweep run (sweep.md Step 9.3; brief.md Step 2).

The Sweep runs this BEFORE it writes its run record to OneDrive, on a draft of that record; the Brief
runs it again on the record the Sweep wrote. It replaces the run's own judgement of whether it finished
with a mechanical check. A failing check means the run is INCOMPLETE: the run record status must be
"incomplete" and the report and push notification must open with "Sweep incomplete:".

usage:
    python tracker/check_run.py --run RUN.json --obligations obligations.json
                                [--part rows_pN.json] [--store DIR] [--manual-dir work/manual] [--json]

    --part   this run's rows part (omit only if the run wrote none; then steps 8.5 needs no rows check)
    --store  folder holding tariff_terms_p*.json deltas (store_live in the Sweep and the Brief)
    --manual-dir  folder holding the manual-pass files this run ingested (the Sweep's work/manual, Step 5.2b);
             enables the TARIFF_DOCS check
exit 0 = complete; 1 = record problems (fix the work, or the record); 3 = honest but incomplete (steps
BLOCKED with evidence remain — write status "incomplete"); 2 = could not read an input.
Verdict JSON: ok (record is honest and rule-abiding), complete (ok and no BLOCKED step), status_should_be,
blocked, access_regressions, problems, notes. (2026-11-09: a BLOCKED step now always means "incomplete";
a refused individual source goes in that step's "access_regressions" with evidence and does not block it;
steps 0/1/9/11 may be BLOCKED with evidence but never NOT_APPLICABLE.)

What it fails:
  1. STEPS    the run record has no "steps" block, a required step is missing, or a status is not
              DONE / BLOCKED / NOT_APPLICABLE. Step 3.6 (IR ledger; required from 2026-11-16) DONE must carry
              counts.unread = 0.
  2. REASONS  BLOCKED or NOT_APPLICABLE without evidence. Evidence is an error, an HTTP status, a refused
              or missing URL or file, a robots/certificate/CAPTCHA refusal — or elapsed time, but only when
              the run actually took over 30 minutes. "deferred", "queued", "skipped", "later", "not started"
              or "time" are choices, not evidence.
  3. OBLIGATIONS  an obligation due on or before the run date that is not done (or blocked with
              evidence); a min_per_run item whose progress for this run is below its quota.
  4. TARIFFS  a row in this run's part that carries tariff or settlement terms whose event is neither in
              an upsert of this run's tariff_terms_pN.json delta nor listed in steps["8.5"]["no_terms"]
              with a reason; or an invalid delta.
  4b. TARIFF_DOCS (2026-12-22; runs dated from 2026-12-23, and only when --manual-dir is given) a manual-pass
              document ingested by this run that sets out large-load tariff, rate-schedule or contract terms (an
              order, recommended or proposed order, amendment, stipulation, tariff sheets, form ESA or special
              contract whose text states at least two of: minimum bill/demand, load factor, contract term, exit
              fee or termination charge, collateral, CIAC/AIAC, ramp, curtailment, demand charge) that no row and
              no tariff_terms entry in the store cites by its own document URL or native id, and that has no
              reason in steps["8.5"].no_terms_docs {<url or native id>: <reason>}. The 21 Dec run ingested the
              ALJ's 603-page APS recommended order and the five XHLF amendments and recorded neither; its only
              APS row was the 8-K, which said the terms were unread.
  5. HONESTY  the record says "completed" while anything above fails or any step is BLOCKED; a report that does not open with
              "Sweep incomplete:" when it should.
Notes (never a failure): a missing or malformed "usage" block (tracker/usage.py, added 2026-11-02).
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import subtables  # noqa
import usage  # noqa

# Every step in sweep.md that a run must account for. Keep in step with sweep.md.
REQUIRED_STEPS = {
    "0": "preflight and lock",
    "1": "state and row store",
    "1.6": "obligations due or overdue (before new candidates)",
    "2": "health",
    "3": "collector candidates",
    "3.6": "IR disclosure ledger (tracker/ir_ledger.py)",
    "4": "mail",
    "5": "manual drops and manual_queue.json",
    "6": "web reader routes",
    "7": "grain, identity, supersession, dedupe",
    "8": "classify",
    "8.5": "metrics and tariff terms (delta)",
    "8.6": "corrections queue",
    "8.7": "C-07 docket-history backfill quota",
    "8.8": "C-08 new-source history quota",
    "9": "commit",
    "10": "collector repair proposals",
    "11": "run record and report",
}
# Steps added after runs already on record: required only from this run date, so older runs replay unchanged.
STEP_SINCE = {"3.6": "2026-11-16"}
COUNTS_SINCE = "2026-12-07"   # steps 2 and 3 must carry counts from this run date on
STATUSES = ("DONE", "BLOCKED", "NOT_APPLICABLE")
TARGET_MINUTES = 30

CHOICE_RE = re.compile(r"\b(defer(red|ring)?|queued?|skip(ped|ping)?|postpon\w*|later|next (run|week)|"
                       r"not started|to save|for brevity|optional)\b", re.I)
HARD_RE = re.compile(r"(\b[45]\d\d\b|https?://|\berror\b|exception|refus|denied|\brobots\b|certificate|captcha|"
                     r"not found|no such|missing|does not exist|unreachable|timed? ?out|failed|not reachable|"
                     r"no (file|data|candidates|items|lines)|empty|\b0 (items|lines|candidates|files)\b|"
                     r"degraded|clone failed|not due|first run of (the )?month|none in window|nothing in window)", re.I)
TIME_RE = re.compile(r"\b(time|elapsed|minutes?|budget|deadline|ran long|overrun)\b", re.I)

TERMS_SUBJECTS = {"Large Load Customer Terms"}
TERMS_INSTRUMENTS = {"Tariff", "Settlement / Stipulation"}


def _dur(run):
    if isinstance(run.get("duration_minutes"), (int, float)):
        return float(run["duration_minutes"])
    try:
        f = "%Y-%m-%dT%H:%M:%SZ"
        return (datetime.strptime(run["finished"], f) - datetime.strptime(run["started"], f)).total_seconds() / 60
    except Exception:
        return None


def evidence_problem(text, duration, what):
    """None if `text` is acceptable evidence for BLOCKED / blocked, else the problem."""
    t = (text or "").strip()
    if len(t) < 12:
        return f"{what}: BLOCKED without evidence"
    hard = bool(HARD_RE.search(t))
    timed = bool(TIME_RE.search(t))
    if timed and not hard:
        if duration is None or duration <= TARGET_MINUTES:
            d = "unknown" if duration is None else f"{duration:.0f}"
            return f"{what}: cites time, but the run took {d} of its {TARGET_MINUTES} minutes"
        return None
    if not hard:
        if CHOICE_RE.search(t):
            return f"{what}: the reason is a choice, not evidence ({t[:80]!r})"
        return f"{what}: no evidence (an error, HTTP status, refused or missing URL/file, or time over {TARGET_MINUTES} min)"
    return None


def check_steps(run, duration, probs, run_date=""):
    steps = run.get("steps")
    if not isinstance(steps, dict) or not steps:
        probs.append("STEPS: the run record has no \"steps\" block")
        return {}
    for sid, name in REQUIRED_STEPS.items():
        if sid in STEP_SINCE and (run_date or "") < STEP_SINCE[sid]:
            continue
        s = steps.get(sid)
        if not isinstance(s, dict):
            probs.append(f"STEPS: step {sid} ({name}) has no entry")
            continue
        st = s.get("status")
        if st not in STATUSES:
            probs.append(f"STEPS: step {sid} status {st!r} is not one of {'/'.join(STATUSES)}")
            continue
        ev = s.get("evidence") or ""
        if st == "BLOCKED":
            p = evidence_problem(ev, duration, f"REASONS: step {sid}")
            if p:
                probs.append(p)
        elif st == "NOT_APPLICABLE":
            if len(ev.strip()) < 10:
                probs.append(f"REASONS: step {sid} NOT_APPLICABLE without a reason")
            elif CHOICE_RE.search(ev) and not HARD_RE.search(ev):
                probs.append(f"REASONS: step {sid} NOT_APPLICABLE for a reason that is a choice ({ev[:80]!r})")
        if st == "NOT_APPLICABLE" and sid in ("0", "1", "9", "11"):
            probs.append(f"STEPS: step {sid} ({name}) cannot be NOT_APPLICABLE for a run that writes")
        if sid == "3.6" and st == "DONE":
            unread = ((s.get("counts") or {}).get("unread"))
            if not isinstance(unread, int):
                probs.append("STEPS: step 3.6 DONE without counts.unread (copy the counts from work/ir_ledger.json)")
            elif unread > 0:
                probs.append(f"STEPS: step 3.6 DONE but {unread} IR issuer(s) still TO_READ in the ledger")
        # (2026-11-30) DONE means counted. From the 7 Dec run, the triage step and the health step carry the
        # numbers that show the work: a step marked DONE with only a sentence could not be told from a skipped one.
        if st == "DONE" and (run_date or "") >= COUNTS_SINCE:
            c = s.get("counts") or {}
            need = {"2": ("subsource_problems", "doc_yield_problems"),
                    "3": ("candidates", "kept", "backlog", "milestone_hits", "manual_requests")}.get(sid, ())
            missing = [k for k in need if not isinstance(c.get(k), int)]
            if missing:
                probs.append(f"STEPS: step {sid} DONE without counts.{', counts.'.join(missing)} "
                             f"(copy them from work/shortlist.json and data/health/latest.json; 0 is a count)")
            if sid == "3" and isinstance(c.get("milestone_hits"), int) and c["milestone_hits"] > 0 \
                    and not isinstance(c.get("milestones_resolved"), int):
                probs.append("STEPS: step 3 reports milestone_hits but not counts.milestones_resolved "
                             "(how many of those filings were the outcome and closed their milestone)")
        # Individual sources refused or failing (sweep.md I3: record ACCESS_REGRESSION and move on) do not block
        # a step whose other work is done; each must carry evidence (2026-11-09).
        for i, ar in enumerate(s.get("access_regressions") or []):
            txt = ar if isinstance(ar, str) else " ".join(str(ar.get(k, "")) for k in ("source", "url", "evidence"))
            p = evidence_problem(txt, duration, f"REASONS: step {sid} access_regressions[{i}]")
            if p:
                probs.append(p)
    return steps


def blocked_steps(steps):
    return [sid for sid in REQUIRED_STEPS if isinstance(steps.get(sid), dict) and steps[sid].get("status") == "BLOCKED"]


def access_regressions(steps):
    out = []
    for sid, s in (steps or {}).items():
        for ar in (s.get("access_regressions") or []) if isinstance(s, dict) else []:
            out.append({"step": sid, **(ar if isinstance(ar, dict) else {"evidence": ar})})
    return out


def check_obligations(obl, run_id, run_date, duration, probs):
    for it in obl.get("items") or []:
        iid, st = it.get("id", "?"), (it.get("status") or "open").lower()
        prog = (it.get("progress") or {}).get(run_id)
        if st == "done":
            continue
        if st == "blocked":
            p = evidence_problem(it.get("evidence"), duration, f"OBLIGATIONS: {iid}")
            if p:
                probs.append(p)
            continue
        due = it.get("due_by")
        if due and due <= run_date:
            probs.append(f"OBLIGATIONS: {iid} was due by {due} and is still {st}")
        q = it.get("min_per_run")
        if q:
            n = prog if isinstance(prog, (int, float)) else (prog or {}).get("n") if isinstance(prog, dict) else None
            if n is None:
                probs.append(f"OBLIGATIONS: {iid} has no progress recorded for {run_id} (quota {q})")
            elif n < q:
                probs.append(f"OBLIGATIONS: {iid} did {n} of its {q} this run")


def terms_events(part):
    cols = part.get("columns")
    if not cols:
        cols = ["Date", "Event ID", "Utility", "Jurisdiction", "Subject", "Venue", "Instrument"]
    ci = {c: i for i, c in enumerate(cols)}
    out = {}
    for r in part.get("data") or []:
        subj, inst = r[ci["Subject"]], r[ci["Instrument"]]
        if subj in TERMS_SUBJECTS or inst in TERMS_INSTRUMENTS:
            out.setdefault(r[ci["Event ID"]], f"{r[ci['Utility']]} {r[ci['Jurisdiction']]} — {subj} / {inst}")
    return out


def check_tariffs(part, store, run_id, steps, probs):
    if part is None:
        return
    need = terms_events(part)
    covered = set()
    if store:
        for p in subtables.delta_files(store):
            d = json.load(open(p, encoding="utf-8"))
            if d.get("run_id") != run_id:
                continue
            for x in subtables.check_delta(d):
                probs.append(f"TARIFFS: {os.path.basename(p)}: {x}")
            for u in d.get("upserts") or []:
                for e in [u.get("event")] + list(u.get("events") or []):
                    if e:
                        covered.add(e)
    no_terms = ((steps or {}).get("8.5") or {}).get("no_terms") or {}
    for eid, desc in sorted(need.items()):
        if eid in covered:
            continue
        why = no_terms.get(eid) if isinstance(no_terms, dict) else None
        if why and len(why.strip()) >= 10 and not (CHOICE_RE.search(why) and not HARD_RE.search(why)):
            continue
        probs.append(f"TARIFFS: {eid} ({desc}) carries tariff or settlement terms but is in no tariff_terms delta "
                     f"for {run_id} and has no reason in steps[\"8.5\"].no_terms")


TARIFF_DOCS_SINCE = "2026-12-23"
TERMS_TITLE = re.compile(r"recommended opinion|proposed order|proposal for decision|\border\b|decision|amendment|tariff|"
                         r"rate schedule|\bschedule\b|\brider\b|stipulation|settlement|service agreement|\bESA\b|"
                         r"special contract|form agreement|compliance", re.I)
PARTY_TITLE = re.compile(r"\b(motion|testimony|comments?|brief|letter|notice of appearance|protest|petition to intervene)\b", re.I)
TERM_SIGNALS = {
    "minimum bill/demand": r"minimum (monthly )?(bill|demand|charge|take|contract)",
    "load factor": r"load factor",
    "contract term": r"(initial|minimum|contract|baseline) (contract )?term|\b\d{1,2}[- ]year (contract |initial )?term",
    "exit fee": r"exit fee|early termination|termination (charge|fee|liabilit)",
    "collateral": r"collateral|letter of credit|security (deposit|requirement)",
    "CIAC/AIAC": r"\bCIAC\b|\bAIAC\b|contribution in aid",
    "ramp": r"\bramp\b",
    "curtailment": r"curtail",
    "demand charge": r"demand charges?",
}
LANDING = re.compile(r"item-detail|docket-search|CaseX|tblCaseActivitiesList|#/public|/portal\.aspx|DocketSearch|search\?", re.I)


def terms_doc_signals(doc):
    title = doc.get("title") or ""
    if not TERMS_TITLE.search(title):
        return []
    if PARTY_TITLE.search(title) and not re.search(r"stipulation|settlement|tariff|schedule|\bESA\b", title, re.I):
        return []
    txt = f"{doc.get('text') or ''} {doc.get('excerpt') or ''}"
    sig = [k for k, rx in TERM_SIGNALS.items() if re.search(rx, txt, re.I)]
    return sig if len(sig) >= 2 else []


def doc_keys(doc):
    keys = []
    u = (doc.get("url") or "").strip()
    if u and not LANDING.search(u):
        keys.append(u)
    for t in re.split(r"[;,/\s]+", str(doc.get("native_id") or "")):
        if len(t) >= 6 and re.search(r"\d", t):
            keys.append(t)
    return keys


def check_tariff_docs(run, store, manual_dir, steps, probs):
    """TARIFF_DOCS (see the module docstring)."""
    ingested = set(run.get("manual_runs_ingested") or [])
    files = glob.glob(os.path.join(manual_dir, "**", "manual_*_*.json"), recursive=True)
    if not files:
        return
    cite = ""
    if store:
        try:
            import rowstore
            _, rows = rowstore.load(store)
            # an Unverified row (text not read) does not record the terms, even if it cites the document
            cite = "\n".join(f"{r[7]}\n{r[25]}" for r in rows if r[14] != "Unverified")
        except Exception as e:  # noqa
            probs.append(f"TARIFF_DOCS: could not load the row store from {store} ({e})")
            return
        try:
            cite += "\n" + "\n".join(str(x.get("source_url") or "") for x in (subtables.merge(store).get("data") or []))
        except Exception:  # noqa
            pass
    no_docs = ((steps or {}).get("8.5") or {}).get("no_terms_docs") or {}
    seen = set()
    for f in sorted(files):
        m = re.match(r"^manual_(\d{4}-\d{2}-\d{2}-\d{4})_([A-Z]+)", os.path.basename(f))
        if not m or (ingested and m.group(1) not in ingested) or m.group(2) == "EXTRA":
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:  # noqa
            continue
        for doc in d.get("documents") or []:
            sig = terms_doc_signals(doc)
            keys = doc_keys(doc)
            if not sig or not keys or tuple(keys) in seen:
                continue
            seen.add(tuple(keys))
            if any(re.search(rf"(?<![\w-]){re.escape(k)}(?![\w-])", cite) for k in keys):
                continue
            why = next((no_docs.get(k) for k in keys if isinstance(no_docs, dict) and no_docs.get(k)), None)
            if why and len(why.strip()) >= 10 and not (CHOICE_RE.search(why) and not HARD_RE.search(why)):
                continue
            probs.append(f"TARIFF_DOCS: manual {m.group(1)} {m.group(2)} {doc.get('docket')}: "
                         f"{(doc.get('title') or '')[:90]!r} states tariff terms ({', '.join(sig[:4])}) but no row or "
                         f"tariff_terms entry cites {keys[0]} and steps[\"8.5\"].no_terms_docs gives no reason")


def check(run, obl, part=None, store=None, manual_dir=None):
    probs = []
    run_id = run.get("run_id") or ""
    run_date = run_id[:10] or (run.get("started") or "")[:10]
    duration = _dur(run)
    if duration is None:
        probs.append("STEPS: duration unknown (no duration_minutes, started/finished)")
    steps = check_steps(run, duration, probs, run_date)
    check_obligations(obl, run_id, run_date, duration, probs)
    check_tariffs(part, store, run_id, steps, probs)
    if manual_dir and run_date >= TARIFF_DOCS_SINCE:
        check_tariff_docs(run, store, manual_dir, steps, probs)
    # anything elsewhere in the record that calls a choice a constraint
    # corrections_processed should be {"<id>": count or note} (sweep.md Step 11), but a run that wrote a list
    # (["C-07 x25", ...], 2026-11-02-1157) or a string must still get a verdict, not a crash.
    for k in ("corrections_processed",):
        val = run.get(k) or {}
        if isinstance(val, list):
            val = {str(i): x for i, x in enumerate(val)}
        elif not isinstance(val, dict):
            val = {k: val}
        for cid, txt in val.items():
            if isinstance(txt, str) and TIME_RE.search(txt) and not HARD_RE.search(txt) \
                    and duration is not None and duration <= TARGET_MINUTES and re.search(r"not (started|done)", txt, re.I):
                probs.append(f"REASONS: {k}.{cid} blames time, but the run took {duration:.0f} of {TARGET_MINUTES} minutes")
    # 2026-11-09: one rule for completeness, matching sweep.md I9/I10. A run is COMPLETE only when every step is
    # DONE or NOT_APPLICABLE and nothing above is wrong. A step BLOCKED with evidence is honest but makes the run
    # incomplete (before, the checker said "completed" for a run with a BLOCKED step 6). "problems" are faults
    # in the record or missing work without evidence; "blocked" are steps that genuinely could not finish.
    blocked = blocked_steps(steps or {})
    incomplete = bool(probs) or bool(blocked)
    st = (run.get("status") or "").lower()
    if incomplete and st == "completed":
        probs.append("HONESTY: the run record says \"completed\" but the run is incomplete"
                     + (f" (BLOCKED: {', '.join(blocked)})" if blocked else ""))
    rep = run.get("report")
    if incomplete and isinstance(rep, str) and not rep.lstrip().startswith("Sweep incomplete:"):
        probs.append("HONESTY: the report does not open with \"Sweep incomplete:\"")
    # NOTES never fail a run: they flag what the next interactive session should look at.
    notes = ["USAGE: " + x for x in usage.problems(run)]
    return {"ok": not probs, "complete": not probs and not blocked, "run_id": run_id, "duration_minutes": duration,
            "status_should_be": "completed" if (not probs and not blocked) else "incomplete",
            "blocked": blocked, "access_regressions": access_regressions(steps or {}),
            "problems": probs, "notes": notes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--obligations", required=True)
    ap.add_argument("--part")
    ap.add_argument("--store")
    ap.add_argument("--manual-dir")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        run = json.load(open(a.run, encoding="utf-8"))
        obl = json.load(open(a.obligations, encoding="utf-8"))
        part = json.load(open(a.part, encoding="utf-8")) if a.part else None
    except Exception as e:
        print(f"cannot read input: {e}", file=sys.stderr)
        sys.exit(2)
    res = check(run, obl, part, a.store, a.manual_dir)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        if res["complete"]:
            print(f"COMPLETE: {res['run_id']}")
        else:
            print(f"Sweep incomplete: {res['run_id']} — BLOCKED steps {res['blocked'] or 'none'}; "
                  f"{len(res['problems'])} record problem(s)")
            for p in res["problems"]:
                print(" - " + p)
        for ar in res.get("access_regressions") or []:
            print(" access regression: " + json.dumps(ar, ensure_ascii=False)[:160])
        for n in res.get("notes") or []:
            print(" note: " + n)
    # exit 0 = complete; 1 = the record has problems (fix the work or the record); 3 = honest but incomplete
    # (only BLOCKED steps with evidence remain: write the record as "incomplete").
    sys.exit(0 if res["complete"] else (1 if res["problems"] else 3))


if __name__ == "__main__":
    main()
