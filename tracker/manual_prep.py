"""Laptop-side arithmetic for the manual pass (manual/SKILL.md steps 0, 1, 2b, 2c, 6, 6a, 7; added 2026-11-30).

The pass used to work these out in the conversation: every run re-read every earlier manifest and its state
files to find each docket's since-date, counted its own documents and carry-forward items from memory of the
files it had saved, and re-saved a state file to OneDrive after every catch-up item. These three commands do the
reading and the counting from files on this computer. They read the synced GridDocket folder and never write
into it; everything they write goes to the working folder. Standard library only.

  worklist  --store <synced GridDocket or a copy> [--out work/worklist.json] [--now ISO]
      What to read this pass, from manual_queue.json, manual/pass_state.json and every earlier complete run:
      per state the watched dockets with the since-date to use (the later of the queue's date and the newest
      filing any complete run saw), new_cases_since, carry-forward items (with how many runs each has been
      carried), named requests; then priority_documents, extra_pages, ir_requests and the watch list; the step 2b
      backlog figures; abandoned runs; whether step 0's Resume conditions hold; and the items that need Rett.

  journal   --dir <working folder> --run <run_id> --state VA --what "..." --outcome read|deferred|carried|retired
            [--docket D] [--reason R] [--note N]
      One line per item worked, appended to journal_<run_id>.jsonl. During the catch-up round the journal is
      the record of progress; the state file is uploaded once when its state is finished and once more at the
      end if the catch-up round changed it, not after every item.

  finish    --dir <working folder> --run <run_id> --stopped-by list_empty|rett_stop|no_answer|session_limit
            [--old-pass-state FILE] [--now ISO]
      From this run's state files and progress file in --dir: writes pass_state.json (step 6: new_cases_since
      advanced only through contiguous coverage, carry-forward with first_queued kept and "escalate" on the
      third consecutive run, the watch list) and the draft manifest manual_<run_id>.json (step 7: every count
      computed from the saved files, minutes_used and finished from the clock). Then run manual_check.py as
      step 6b says; this command does not replace that check.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

DEFAULT_SINCE = "2026-09-15"
FERC_SINCE = "2026-11-12"
NEEDS_RETT = {"captcha"}


def _load(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:  # noqa
        return default


def _now(s=None):
    if s:
        t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    return dt.datetime.now(dt.timezone.utc)


def _key(it):
    return (str(it.get("state", "")).upper(), str(it.get("docket", "")).strip().lower(),
            re.sub(r"\W+", " ", str(it.get("what") or it.get("url") or "")).strip().lower()[:60])


def _mdir(store):
    m = os.path.join(store, "manual")
    return m if os.path.isdir(m) else store


def complete_runs(mdir):
    """[(run_id, manifest, {state: state_file})] for every manifest with complete true, oldest first."""
    out = []
    for p in sorted(glob.glob(os.path.join(mdir, "manual_*.json"))):
        name = os.path.basename(p)
        m = re.fullmatch(r"manual_(\d{4}-\d{2}-\d{2}-\d{4})\.json", name)
        if not m:
            continue
        man = _load(p) or {}
        if not man.get("complete"):
            continue
        files = {}
        for sp in glob.glob(os.path.join(mdir, f"manual_{m.group(1)}_*.json")):
            sf = _load(sp)
            if isinstance(sf, dict):
                files[os.path.basename(sp)] = sf
        out.append((m.group(1), man, files))
    return out


def abandoned_runs(mdir, complete_ids):
    ids = set()
    for p in glob.glob(os.path.join(mdir, "progress_*.json")) + glob.glob(os.path.join(mdir, "manual_*_*.json")):
        m = re.search(r"(\d{4}-\d{2}-\d{2}-\d{4})", os.path.basename(p))
        if m and m.group(1) not in complete_ids:
            ids.add(m.group(1))
    return sorted(ids)


def worklist(store, now):
    mdir = _mdir(store)
    queue = _load(os.path.join(store, "manual_queue.json"), {}) or {}
    ps = _load(os.path.join(mdir, "pass_state.json"), {}) or {}
    runs = complete_runs(mdir)
    newest_seen = {}     # (state, docket) -> newest_filing_seen across complete runs
    for _, _, files in runs:
        for sf in files.values():
            st = str(sf.get("state") or "").upper()
            for d in sf.get("dockets_checked") or []:
                k, v = (st, str(d.get("docket"))), str(d.get("newest_filing_seen") or "")
                if v and v > newest_seen.get(k, ""):
                    newest_seen[k] = v
    qstates = queue.get("states") or {}
    out = {"generated": now.isoformat()[:19] + "Z", "queue_written": queue.get("written") or queue.get("generated"),
           "queue_missing": not queue, "states": {}, "priority_documents": queue.get("priority_documents") or [],
           "extra_pages": queue.get("extra_pages") or [], "ir_requests": queue.get("ir_requests") or [],
           "new_case_terms": queue.get("new_case_terms"), "watching": ps.get("watching") or []}
    cf = ps.get("carry_forward") or []
    order = list(qstates) + sorted({str(i.get("state", "")).upper() for i in cf} - set(qstates))
    for st in order:
        q = qstates.get(st) or {}
        dockets = []
        raw = q.get("dockets") or q.get("watched") or []
        since_map = q.get("since") if isinstance(q.get("since"), dict) else {}
        if isinstance(raw, dict):      # the usual shape: {"<docket>": "<since date>"}
            since_map, raw = {**since_map, **{str(k): v for k, v in raw.items()}}, list(raw)
        for d in raw:
            num = d.get("docket") if isinstance(d, dict) else d
            qd = (d.get("since") or d.get("newest_document_held")) if isinstance(d, dict) else since_map.get(str(d))
            if isinstance(qd, dict):
                qd = qd.get("since") or qd.get("newest_document_held")
            seen = newest_seen.get((st, str(num)))
            use = max([x for x in (str(qd or ""), str(seen or "")) if x] or [DEFAULT_SINCE])
            dockets.append({"docket": num, "since": use, "from": "earlier manual run" if seen and use == seen and seen != str(qd or "") else "queue"})
        ncs = (ps.get("new_cases_since") or {}).get(st) or (q.get("new_cases_since") if st == "FERC" else None) \
            or (FERC_SINCE if st == "FERC" else DEFAULT_SINCE)
        items = []
        for i in cf:
            if str(i.get("state", "")).upper() != st:
                continue
            items.append({**i, "runs": i.get("runs") or (2 if i.get("first_queued") and i.get("first_queued") != ps.get("updated_by_run") else 1)})
        out["states"][st] = {"dockets": dockets, "new_cases_since": ncs,
                             "new_case_terms": q.get("new_case_terms") or ("see top-level new_case_terms" if queue.get("new_case_terms") else None),
                             "requests": q.get("requests") or [],
                             "carry_forward": items}
    newest = runs[-1] if runs else None
    days = None
    if newest:
        fin = newest[1].get("finished")
        try:
            days = round((now - _now(fin)).total_seconds() / 86400, 1)
        except Exception:  # noqa
            days = None
    esc = [i for i in cf if i.get("escalate") or (i.get("runs") or 0) >= 2]
    out["backlog"] = {"newest_complete_run": newest[0] if newest else None, "days_since_newest_complete": days,
                      "carry_forward": len(cf), "escalate": len(esc), "watching": len(out["watching"]),
                      "days_since_new_case_search": {st: (now.date() - dt.date.fromisoformat(str(v["new_cases_since"])[:10])).days
                                                     for st, v in out["states"].items()},
                      "abandoned_runs": abandoned_runs(mdir, {r[0] for r in runs}),
                      "ask_long_pass": bool((days is not None and days > 10) or len(cf) > 15)}
    sb = ((newest[1].get("budget") or {}).get("stopped_by") if newest else None)
    out["resume"] = bool(newest and sb in ("session_limit", "no_answer") and days is not None and days <= 1 and cf)
    out["needs_rett"] = [{k: i.get(k) for k in ("state", "docket", "what", "url", "reason")} for i in cf
                         if i.get("reason") in NEEDS_RETT or "needs rett" in json.dumps(i).lower()]
    return out


def cmd_worklist(a):
    now = _now(a.now)
    w = worklist(a.store, now)
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(w, f, indent=1, ensure_ascii=False)
    b = w["backlog"]
    print(f"WORKLIST {w['generated']}: newest complete run {b['newest_complete_run']} ({b['days_since_newest_complete']} days ago) · "
          f"{b['carry_forward']} carried ({b['escalate']} escalated) · {b['watching']} watched · "
          f"{len(w['priority_documents'])} priority documents" + (" · QUEUE MISSING: use the fallback list" if w["queue_missing"] else ""))
    if w["resume"]:
        print("  RESUME conditions hold: offer Resume first (step 0)")
    if b["ask_long_pass"]:
        print("  BACKLOG: over 10 days or over 15 carried items: ask the step 2b question")
    if b["abandoned_runs"]:
        print(f"  ABANDONED runs (no complete manifest; their work must be redone): {', '.join(b['abandoned_runs'])}")
    for p in w["priority_documents"]:
        print(f"  PRIORITY {p.get('state')} {p.get('docket')}: {str(p.get('document'))[:90]} ({p.get('event')})")
    for st, v in w["states"].items():
        oldest = min([d["since"] for d in v["dockets"]] or ["-"])
        print(f"  {st}: {len(v['dockets'])} dockets (oldest since {oldest}) · new cases since {v['new_cases_since']} "
              f"({b['days_since_new_case_search'].get(st)} days) · {len(v['requests'])} requests · {len(v['carry_forward'])} carried")
    if w["needs_rett"]:
        print(f"  NEEDS RETT ({len(w['needs_rett'])}): " + "; ".join(f"{i['state']} {i['docket']}" for i in w["needs_rett"][:10]))
    print(f"  extra pages {len(w['extra_pages'])} · IR requests {len(w['ir_requests'])}" + (f" · details in {a.out}" if a.out else ""))
    return 0


def cmd_journal(a):
    line = {"at": _now().isoformat()[:19] + "Z", "state": a.state.upper(), "docket": a.docket, "what": a.what,
            "outcome": a.outcome, "reason": a.reason, "note": a.note}
    path = os.path.join(a.dir, f"journal_{a.run}.jsonl")
    os.makedirs(a.dir, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({k: v for k, v in line.items() if v is not None}, ensure_ascii=False) + "\n")
    n = sum(1 for _ in open(path, encoding="utf-8"))
    print(f"JOURNAL {a.run}: {n} lines ({a.state.upper()} {a.outcome})")
    return 0


def finish(d, run, stopped_by, old_ps=None, now=None):
    now = now or _now()
    states = {}
    for p in sorted(glob.glob(os.path.join(d, f"manual_{run}_*.json"))):
        sf = _load(p)
        if isinstance(sf, dict):
            states[os.path.basename(p)] = sf
    prog = _load(os.path.join(d, f"progress_{run}.json"), {}) or {}
    old = old_ps if old_ps is not None else (_load(os.path.join(d, "pass_state.json"), {}) or {})
    touched = {str(sf.get("state") or "").upper() for sf in states.values()}
    old_cf = {_key(i): i for i in old.get("carry_forward") or []}
    carry = [i for i in old.get("carry_forward") or [] if str(i.get("state", "")).upper() not in touched]
    escalated = []
    for sf in states.values():
        for it in sf.get("carry_forward") or []:
            prev = old_cf.get(_key(it))
            runs = ((prev.get("runs") or 1) + 1) if prev else 1
            e = {**it, "first_queued": (prev or {}).get("first_queued") or it.get("first_queued") or run, "runs": runs}
            if runs >= 3 or (prev or {}).get("escalate"):
                e["escalate"] = True
                escalated.append({k: e.get(k) for k in ("state", "docket", "what", "reason")})
            carry.append(e)
    old_w = {_key(i): i for i in old.get("watching") or []}
    watching = [i for i in old.get("watching") or [] if str(i.get("state", "")).upper() not in touched]
    for sf in states.values():
        for it in sf.get("watching") or []:
            watching.append({**it, "first_queued": (old_w.get(_key(it)) or {}).get("first_queued") or it.get("first_queued") or run})
    ncs = dict(old.get("new_cases_since") or {})
    notes = dict(old.get("_new_cases_since_notes") or {})
    for sf in states.values():
        st = str(sf.get("state") or "").upper()
        cov = sf.get("new_cases_covered") or {}
        if not cov.get("to") or st in ("EXTRA", ""):
            continue
        cur = ncs.get(st) or (FERC_SINCE if st == "FERC" else DEFAULT_SINCE)
        if str(cov.get("from") or "9999") <= cur:
            if str(cov["to"]) > cur:
                ncs[st] = str(cov["to"])
            notes.pop(st, None)
        else:
            notes[st] = f"run {run} covered {cov.get('from')} to {cov.get('to')}; the gap from {cur} is not searched, so the date stays"
    ps = {"schema": "grid-docket-pass-state-v1", "updated_by_run": run, "new_cases_since": ncs,
          "_new_cases_since_notes": notes, "carry_forward": carry, "watching": watching}
    by = {}
    for i in carry:
        by[i.get("reason")] = by.get(i.get("reason"), 0) + 1
    started = None
    try:
        started = _now(prog.get("started"))
    except Exception:  # noqa
        pass
    ext = prog.get("extensions") or []
    man = {"schema": "grid-docket-manual-v1", "run_id": run, "complete": True, "finished": now.isoformat()[:19] + "Z",
           "files": sorted(states), "states": {str(sf.get("state")): sf.get("status") for sf in states.values()},
           "state_gaps": {str(sf.get("state")): "; ".join(
               f"{g.get('item')}: {g.get('attempted')} ({g.get('blocker')}{', needs Rett' if g.get('needs_rett') else ''})"
               for g in sf.get("gaps") or [])[:600] for sf in states.values() if sf.get("status") != "ok"},
           "documents": sum(len(sf.get("documents") or []) for sf in states.values()),
           "new_cases": sum(len(sf.get("new_cases") or []) for sf in states.values()),
           "carried_forward": len(carry), "carried_forward_by_reason": by, "escalated": escalated,
           "watching": len(watching),
           "budget": {"minutes_budget": prog.get("minutes_budget"),
                      "minutes_extended": "; ".join(str(e.get("choice") if isinstance(e, dict) else e) for e in ext) or 0,
                      "minutes_used": round((now - started).total_seconds() / 60) if started else None,
                      "deferred_total": (prog.get("deferred_open") or 0) + (prog.get("deferred_resolved_in_catchup") or 0),
                      "deferred_resolved_in_catchup": prog.get("deferred_resolved_in_catchup") or 0,
                      "stopped_by": stopped_by},
           "notes": f"progress file progress_{run}.json; counts computed by manual_prep.py finish"
                    + ("" if started else "; the progress file has no start time, so minutes_used is not known")}
    return ps, man


def cmd_finish(a):
    old = _load(a.old_pass_state) if a.old_pass_state else None
    ps, man = finish(a.dir, a.run, a.stopped_by, old, _now(a.now))
    with open(os.path.join(a.dir, "pass_state.json"), "w", encoding="utf-8") as f:
        json.dump(ps, f, indent=1, ensure_ascii=False)
    with open(os.path.join(a.dir, f"manual_{a.run}.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, indent=1, ensure_ascii=False)
    print(f"FINISH {a.run}: {man['documents']} documents, {man['new_cases']} new cases, {man['carried_forward']} carried "
          f"{man['carried_forward_by_reason']}, {len(man['escalated'])} escalated, {man['watching']} watched, "
          f"{man['budget']['minutes_used']} minutes, stopped by {a.stopped_by}")
    print(f"  wrote {os.path.join(a.dir, 'pass_state.json')} and the draft manifest {os.path.join(a.dir, 'manual_' + a.run + '.json')}")
    print("  next: python tracker/manual_check.py --dir <this folder> --run " + a.run + " --json   (step 6b), then upload both by file reference")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("worklist"); p.add_argument("--store", required=True); p.add_argument("--out"); p.add_argument("--now")
    p.set_defaults(fn=cmd_worklist)
    p = sp.add_parser("journal"); p.add_argument("--dir", required=True); p.add_argument("--run", required=True)
    p.add_argument("--state", required=True); p.add_argument("--what", required=True)
    p.add_argument("--outcome", required=True, choices=["read", "deferred", "carried", "retired"])
    p.add_argument("--docket"); p.add_argument("--reason"); p.add_argument("--note"); p.set_defaults(fn=cmd_journal)
    p = sp.add_parser("finish"); p.add_argument("--dir", required=True); p.add_argument("--run", required=True)
    p.add_argument("--stopped-by", required=True, choices=["list_empty", "rett_stop", "no_answer", "session_limit"])
    p.add_argument("--old-pass-state"); p.add_argument("--now"); p.set_defaults(fn=cmd_finish)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
