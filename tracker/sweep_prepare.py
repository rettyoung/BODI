"""One call for the Sweep's deterministic preparation (2026-11-30; sweep.md "PREPARE").

After the store is loaded byte-exact (store_io.md LOAD), a Sweep used to run six scripts and tabulate the health
files itself, one tool call and one read-back each. This runs them in order and prints one summary:

  1. statefile.py merge                      -> store_live/_state_merged.json
  2. rowstore.py (validate) and --write-seen -> store_live/seen_index.json
  3. collector freshness and gaps            (sweep.md 0.5)
  4. health over the window                  (2.1, 2.2: adapters failing on consecutive nights, sub-sources,
                                              document yield, dockets the collector put on watch itself)
  4a. manual-route cover (coverage.py)       (2.1, 2026-12-22: refusals the manual pass is collecting are
                                              COVERED, not access regressions)
  5. shortlist.py candidates                 -> work/shortlist.json, work/excerpts/, work/shortlist.txt
  6. ir_ledger.py (first pass)               -> work/ir_ledger.json, work/ir_ledger.txt
  7. obligations due                         (1.6)

Everything it finds is in work/prepare.json; the printed summary is under 40 lines. It writes nothing to OneDrive
and changes no store file except the derived _state_merged.json and seen_index.json. The steps' rules in sweep.md
still govern what is done with each result; this only gathers them.

usage (from bodi_run/):
    python tracker/sweep_prepare.py --data ../BODI/data --store store_live --work work [--today YYYY-MM-DD] [--top 40]
exit 0 = prepared; 1 = a script failed (named in the summary; the step it serves is then done by hand or BLOCKED).
"""
import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def run(args, log):
    """Run one tracker script; full output to `log`, last line returned."""
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True, cwd=os.path.dirname(HERE))
    with open(log, "w", encoding="utf-8") as f:
        f.write(r.stdout + ("\n--- stderr ---\n" + r.stderr if r.stderr.strip() else ""))
    try:    # a script that prints one JSON object: summarise its counts instead of quoting its last brace
        j = json.loads(r.stdout)
        if isinstance(j, dict):
            return r.returncode, ", ".join(
                f"{k} {len(v) if isinstance(v, (list, dict)) else v}" for k, v in j.items()
                if isinstance(v, (int, float, str, bool, list)) and k not in ("warnings",) and len(str(v)) < 200 or k in ("problems", "warnings"))[:300]
    except ValueError:
        pass
    lines = [x for x in r.stdout.strip().splitlines() if x.strip()]
    return r.returncode, (lines[-1] if lines else (r.stderr.strip().splitlines() or [""])[-1])[:300]


def _load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa
        return default


def health_digest(data, since, now):
    """What Steps 0.5, 2.1 and 2.2 ask for, from the nightly health files dated after `since`."""
    out = {"nights": [], "consecutive_failures": [], "collector_gaps": [], "subsource_problems": [],
           "doc_yield_problems": [], "auto_watched": [], "doc_retry": {}}
    st = _load(os.path.join(data, "state", "collector_state.json"), {}) or {}
    fin = (st.get("last_full_run") or {}).get("finished")
    out["last_full_run_finished"] = fin
    try:
        age = (now - dt.datetime.fromisoformat(fin.replace("Z", "+00:00"))).total_seconds() / 3600
        out["hours_since_full_run"] = round(age, 1)
        out["collector_stale"] = age > 20
    except Exception:  # noqa
        out["hours_since_full_run"], out["collector_stale"] = None, True
    files = [f for f in sorted(glob.glob(os.path.join(data, "health", "20*.json"))) if os.path.basename(f)[:10] > (since or "")]
    last = {}
    for f in files:
        h = _load(f, {}) or {}
        day = os.path.basename(f)[:10]
        src = h.get("sources") or {}
        bad = sorted(k for k, v in src.items() if v.get("status") not in ("ok", "SKIPPED_RUN_DEADLINE"))
        out["nights"].append({"date": day, "new_items": h.get("new_items"), "docs": h.get("docs_fetched"), "not_ok": bad})
        if h.get("collector_gap"):
            out["collector_gaps"].append({"date": day, "hours_since_previous_full_run": h.get("hours_since_previous_full_run")})
        last = h
    for k, v in sorted((last.get("sources") or {}).items()):
        if v.get("status") not in ("ok", "SKIPPED_RUN_DEADLINE") and (v.get("consecutive_failures") or 0) >= 2:
            out["consecutive_failures"].append({"source": k, "status": v.get("status"), "runs": v.get("consecutive_failures"),
                                                "error": str(v.get("error") or v.get("last_error") or "")[:200]})
    out["subsource_problems"] = [p for p in last.get("subsource_problems") or [] if (p.get("nights") or 0) >= 3]
    out["subsource_problems_under_3_nights"] = len([p for p in last.get("subsource_problems") or [] if (p.get("nights") or 0) < 3])
    out["doc_yield_problems"] = last.get("doc_yield_problems") or []
    bt = last.get("backfill_text") or {}
    out["doc_retry"] = {k: bt.get(k) for k in ("doc_retry_fixed", "doc_retry_still_failing", "not_document") if k in bt}
    aw = _load(os.path.join(data, "state", "auto_watch.json"), {}) or {}
    out["auto_watched"] = [{"jur": j, **{k: e.get(k) for k in ("docket", "since", "why", "title")}}
                           for j, es in sorted(aw.items()) for e in es or []]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True)
    ap.add_argument("--store", default="store_live")
    ap.add_argument("--work", default="work")
    ap.add_argument("--today")
    ap.add_argument("--top", type=int, default=40)
    a = ap.parse_args(argv)
    now = dt.datetime.now(dt.timezone.utc)
    today = a.today or now.date().isoformat()
    os.makedirs(a.work, exist_ok=True)
    T = lambda name: os.path.join(HERE, name)           # noqa: E731
    W = lambda name: os.path.join(a.work, name)         # noqa: E731
    S = lambda name: os.path.join(a.store, name)        # noqa: E731
    res, failed = {"today": today, "steps": {}}, []

    def step(name, args, log):
        rc, line = run(args, W(log))
        res["steps"][name] = {"exit": rc, "summary": line, "log": W(log)}
        if rc not in (0,):
            failed.append(name)
        return rc

    step("state_merge", [T("statefile.py"), "merge", a.store], "prepare_merge.txt")
    rc = step("rows_validate", [T("rowstore.py"), "--store", a.store], "prepare_rows.txt")
    step("seen_index", [T("rowstore.py"), "--store", a.store, "--write-seen", S("seen_index.json")], "prepare_seen.txt")
    state = _load(S("_state_merged.json"), {}) or {}
    collector_from = state.get("collector_cursor") or "2026-09-18"
    window_start = state.get("last_successful_sweep") or collector_from
    res.update(collector_from=collector_from, window_start=window_start,
               read_backlog=len(state.get("read_backlog") or []),
               manual_ingested=len(state.get("manual_ingested") or []))
    res["health"] = health_digest(a.data, str(window_start)[:10], now)
    # (2026-12-22) which of those refusals the manual pass (or the Sweep's own reader) already collects
    try:
        import coverage as cov
        max_age, routes, _ = cov.load_routes(cov.default_config())
        hp = cov.newest_health([os.path.join(a.data, "health")])
        last_h = _load(hp, {}) if hp else {}
        res["coverage"] = cov.classify(cov.sources_from(None, last_h), routes,
                                       cov.manual_reads([S("manual"), W("manual")]),
                                       dt.date.fromisoformat(today), max_age, run=None)
    except Exception as e:  # noqa
        res["coverage"] = {"error": str(e)}
    # the newest candidates file there is, so the caller can see what the cursor will move to
    cands = sorted(os.path.basename(f)[:10] for f in glob.glob(os.path.join(a.data, "candidates", "20*.jsonl")))
    res["candidate_files_after_cursor"] = [c for c in cands if c > collector_from]
    step("shortlist", [T("shortlist.py"), "candidates", "--data", a.data, "--since", collector_from,
                       "--state", S("state.json"), "--seen", S("seen_index.json"), "--top", str(a.top),
                       "--out", W("shortlist.json"), "--excerpts", W("excerpts"), "--today", today], "shortlist.txt")
    sl = _load(W("shortlist.json"), {}) or {}
    res["shortlist"] = {k: (len(sl[k]) if isinstance(sl.get(k), list) else sl.get(k))
                        for k in ("kept", "earnings", "backlog", "dropped", "milestone_hits", "manual_requests") if k in sl}
    step("ir_ledger", [T("ir_ledger.py"), "--data", a.data, "--obligations", S("obligations.json"),
                       "--seen", S("seen_index.json"), "--store", a.store, "--shortlist", W("shortlist.json"),
                       "--excerpts", W("excerpts"), "--metrics", S("metrics.json"), "--today", today,
                       "--out", W("ir_ledger.json")], "ir_ledger.txt")
    led = _load(W("ir_ledger.json"), {}) or {}
    res["ir_ledger"] = led.get("counts")
    ob = _load(S("obligations.json"), {}) or {}
    due = [{"id": i.get("id"), "due_by": i.get("due_by"), "what": str(i.get("what") or "")[:140]}
           for i in ob.get("items") or [] if i.get("status") == "open" and str(i.get("due_by") or "9999") <= today]
    res["obligations_due"] = due
    res["obligations_blocked"] = [i.get("id") for i in ob.get("items") or [] if i.get("status") == "blocked"]
    res["failed"] = failed
    with open(W("prepare.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False, default=str)

    h = res["health"]
    print(f"PREPARE {today}: window since {window_start} · collector cursor {collector_from} "
          f"({len(res['candidate_files_after_cursor'])} candidate files after it) · read_backlog {res['read_backlog']}")
    print(f"  COLLECTOR last full run finished {h.get('last_full_run_finished')} ({h.get('hours_since_full_run')} h ago)"
          + (" — COLLECTOR_STALE (over 20 h)" if h.get("collector_stale") else " — fresh")
          + (f" · COLLECTOR_GAP on {', '.join(g['date'] for g in h['collector_gaps'])}" if h["collector_gaps"] else ""))
    for c in h["consecutive_failures"]:
        print(f"  FAILING {c['source']}: {c['status']} for {c['runs']} runs — {c['error'][:120]}")
    for p in h["subsource_problems"]:
        print(f"  SUB-SOURCE {p.get('id')}: {p.get('status')} for {p.get('nights')} nights — {str(p.get('note') or '')[:110]}")
    if h.get("subsource_problems_under_3_nights"):
        print(f"  ({h['subsource_problems_under_3_nights']} sub-source problems under three nights: not yet reported)")
    cv = res.get("coverage") or {}
    for p in h["doc_yield_problems"]:
        c = next((x for x in cv.get("covered") or [] if x["source"] == f"doc_yield:{p.get('jur')}"), None)
        print(f"  NO DOCUMENTS READ {p.get('jur')}: {p.get('blocked')} refused, {p.get('error')} failed, {p.get('nights')} night(s) -> manual queue (5.5)"
              + (f"; COVERED by the manual pass ({c['why']}): not an access regression" if c else ""))
    if cv.get("error"):
        print(f"  COVERAGE not computed ({cv['error'][:120]}): apply config/accepted_degradations.yaml manual_routes by hand (2.1)")
    for k, lbl in (("covered", "MANUAL-COVERED"), ("lapsed", "COVER LAPSED"), ("pending", "COVER PENDING")):
        for c in cv.get(k) or []:
            if not str(c["source"]).startswith("doc_yield:"):
                print(f"  {lbl} {c['source']}: {c['why']}")
    for e in h["auto_watched"]:
        print(f"  AUTO-WATCHED {e['jur']} {e['docket']} since {e['since']} ({e['why']}) -> propose in watchlist_additions")
    if h["doc_retry"]:
        print(f"  DOCUMENT RETRIES {h['doc_retry']}")
    for name in ("rows_validate", "shortlist", "ir_ledger"):
        s_ = res["steps"][name]
        print(f"  {name.upper()} (exit {s_['exit']}): {s_['summary'][:230]}   [{s_['log']}]")
    print(f"  OBLIGATIONS due today or earlier: {len(due)}" + (": " + ", ".join(str(d['id']) for d in due[:12]) if due else "")
          + (f" · blocked to re-check: {len(res['obligations_blocked'])}" if res["obligations_blocked"] else ""))
    if failed:
        print(f"  FAILED: {', '.join(failed)} — read the log named above; do that step by hand or record it BLOCKED")
    print(f"  details: {W('prepare.json')}; the read list is {W('shortlist.txt')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
