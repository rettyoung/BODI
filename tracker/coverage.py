"""Which refused sources the manual pass (or the Sweep's own reader) is already collecting (added 2026-12-22).

Why. The collector's document-yield health (2026-11-30) counts Arizona every night as "no document read", because
the ACC's PDF host has refused the cloud since October. Arizona's documents were routed to the Friday manual pass
on 3 Oct and that pass reads them, yet the Sweep listed "AZ documents" as an ACCESS_REGRESSION and the Brief went
RED for it on 14 and 21 Dec. Rett (22 Dec): health must not flag what the manual pass is successfully collecting.

The routes are data: config/accepted_degradations.yaml "manual_routes". A refusal that matches a route is

  covered  the newest complete manual pass that read the route's state (result ok or partial, and at least one
           document where its per-state file is at hand) finished at most max_age_days before --asof; or, for a
           run_count route, that counter in the Sweep's run record is 1 or more. Not a regression; not RED/AMBER.
  lapsed   a route exists but its cover is older than max_age_days or never happened. Normal rules (RED).
  pending  a run_count route asked for before the run record exists (sweep_prepare): decided after Step 6.
  flagged  no route matches. Normal rules.

usage (from bodi_run/, or the repo root):
    python tracker/coverage.py --asof 2026-12-21 [--run store_live/runs/<newest>.json] [--health <latest.json>]
                               [--manual-dir store_live/manual ...] [--config <accepted_degradations.yaml>]
                               [--json] [--out work/coverage.json]
Prints one COVERAGE line and one line per refusal. Exit 0 always when its inputs load; 2 when the config cannot.
"""
import argparse
import glob
import json
import os
import re
import sys
from datetime import date, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OK_RESULTS = ("ok", "partial")


def _d(s):
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except Exception:  # noqa
        return None


def norm(name):
    """'ferc (eLibrary API 403, 17 runs)' -> 'ferc'; case and surrounding space ignored."""
    return re.split(r"\s+\(|:\s", str(name or "").strip(), maxsplit=1)[0].strip().lower() \
        if not str(name or "").lower().startswith("doc_yield:") else str(name).strip().lower()


def default_config():
    for p in (os.path.join(os.getcwd(), "..", "BODI", "config", "accepted_degradations.yaml"),
              os.path.join(HERE, "..", "config", "accepted_degradations.yaml")):
        if os.path.exists(p):
            return os.path.abspath(p)
    return None


def load_routes(path):
    import yaml
    cfg = yaml.safe_load(open(path, encoding="utf-8")) or {}
    mr = cfg.get("manual_routes") or {}
    return int(mr.get("max_age_days") or 14), list(mr.get("routes") or []), list(cfg.get("accepted") or [])


def manual_reads(dirs):
    """{STATE: [{run_id, date, result, documents}], newest first} from complete manual-pass manifests
    (manual_<run_id>.json, "complete": true) found in `dirs` (searched recursively). Per-state files
    manual_<run_id>_<STATE>.json, where present, give the document count."""
    per_state_docs, manifests = {}, {}
    for base in [x for x in dirs or [] if x and os.path.isdir(x)]:
        for f in glob.glob(os.path.join(base, "**", "manual_*.json"), recursive=True):
            name = os.path.basename(f)
            m = re.match(r"^manual_([0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{4})(?:_([A-Z]+)(?:_\d+)?)?\.json$", name)
            if not m:
                continue
            try:
                j = json.load(open(f, encoding="utf-8"))
            except Exception:  # noqa
                continue
            rid, st = m.group(1), m.group(2)
            if st:
                n = len(j.get("documents") or [])
                per_state_docs[(rid, st)] = per_state_docs.get((rid, st), 0) + n
            elif j.get("complete"):
                manifests[rid] = j
    out = {}
    for rid, j in manifests.items():
        day = _d(j.get("finished")) or _d(rid)
        for st, res in (j.get("states") or {}).items():
            out.setdefault(st, []).append({"run_id": rid, "date": str(day), "result": res,
                                           "documents": per_state_docs.get((rid, st))})
    for v in out.values():
        v.sort(key=lambda r: (r["date"], r["run_id"]), reverse=True)
    return out


def _count(run, path):
    cur = (run or {}).get("steps") or {}
    parts = path.split(".")
    # "6.ferc_news.listed" -> steps["6"]["counts"]["ferc_news"]["listed"]
    cur = (cur.get(parts[0]) or {}).get("counts") or {}
    for p in parts[1:]:
        cur = cur.get(p) if isinstance(cur, dict) else None
    return cur if isinstance(cur, (int, float)) else None


def route_for(source, routes):
    n = norm(source)
    for r in routes:
        if n in {str(m).strip().lower() for m in r.get("match") or []}:
            return r
    return None


def judge(source, routes, reads, asof, max_age, run=None):
    r = route_for(source, routes)
    base = {"source": source}
    if not r:
        return {**base, "status": "flagged", "why": "no manual route covers it"}
    base["route"] = r.get("what")
    if r.get("run_count"):
        if run is None:
            return {**base, "status": "pending", "why": f"covered when the run record's {r['run_count']} is 1 or more"}
        n = _count(run, r["run_count"])
        if n and n >= 1:
            return {**base, "status": "covered", "by": "sweep_reader", "count": n,
                    "why": f"read by the Sweep's own web reader ({r['run_count']} = {n})"}
        return {**base, "status": "lapsed", "by": "sweep_reader", "count": n,
                "why": f"the Sweep's reader did not open it this run ({r['run_count']} = {n})"}
    st = r.get("manual_state")
    good = [x for x in reads.get(st) or [] if x["result"] in OK_RESULTS and x["documents"] != 0]
    if not good:
        tried = (reads.get(st) or [{}])[0]
        return {**base, "status": "lapsed", "state": st, "why": f"no complete manual pass has read {st}"
                + (f" (last attempt {tried.get('date')}: {tried.get('result')})" if tried else "")}
    g = good[0]
    days = (asof - _d(g["date"])).days if _d(g["date"]) else None
    res = {**base, "state": st, "by": "manual_pass", "last_read": g["date"], "run_id": g["run_id"],
           "result": g["result"], "documents": g["documents"], "days": days}
    if days is not None and days <= max_age:
        return {**res, "status": "covered", "why": f"manual pass {g['run_id']} read {st} ({g['result']}"
                + (f", {g['documents']} documents" if g["documents"] else "") + f"), {days} days before {asof}"}
    return {**res, "status": "lapsed", "why": f"manual pass last read {st} on {g['date']}, {days} days before {asof} "
            f"(over {max_age})"}


def sources_from(run=None, health=None):
    """Every refusal a run record or a health file names, by the name it is recorded under (deduplicated)."""
    names = []
    steps = (run or {}).get("steps") or {}
    for s in steps.values():
        for ar in (s.get("access_regressions") or []) if isinstance(s, dict) else []:
            names.append(ar.get("source") if isinstance(ar, dict) else str(ar))
    for k in ("ACCESS_REGRESSION", "CIRCUIT_OPEN"):
        for x in (run or {}).get(k) or []:
            names.append(x.get("source") if isinstance(x, dict) else str(x))
    h = health or {}
    for p in h.get("doc_yield_problems") or []:
        names.append(f"doc_yield:{p.get('jur')}")
    for p in h.get("subsource_problems") or []:
        if (p.get("nights") or 0) >= 3:
            names.append(p.get("id"))
    for k, v in (h.get("sources") or {}).items():
        if (v or {}).get("status") not in ("ok", "SKIPPED_RUN_DEADLINE", None) and (v.get("consecutive_failures") or 0) >= 2:
            names.append(k)
    out, seen = [], set()
    for n in names:
        if n and norm(n) not in seen:
            seen.add(norm(n))
            out.append(n)
    return out


def classify(sources, routes, reads, asof, max_age, run=None):
    res = {"asof": str(asof), "max_age_days": max_age, "covered": [], "lapsed": [], "pending": [], "flagged": []}
    for s in sources:
        j = judge(s, routes, reads, asof, max_age, run)
        res[j["status"]].append(j)
    return res


def is_covered(source, coverage_result):
    n = norm(source)
    return any(norm(c["source"]) == n for c in (coverage_result or {}).get("covered") or [])


def newest_health(paths):
    for p in paths:
        if p and os.path.isfile(p):
            return p
        if p and os.path.isdir(p):
            fs = sorted(glob.glob(os.path.join(p, "2*.json")))
            if os.path.exists(os.path.join(p, "latest.json")):
                return os.path.join(p, "latest.json")
            if fs:
                return fs[-1]
    return None


def run_cli(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--asof", required=True)
    ap.add_argument("--run")
    ap.add_argument("--health", help="a health file, or a folder of them (newest used); default data/health or ../BODI/data/health")
    ap.add_argument("--manual-dir", action="append", default=[])
    ap.add_argument("--config")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    cfgp = a.config or default_config()
    try:
        max_age, routes, _ = load_routes(cfgp)
    except Exception as e:  # noqa
        print(f"cannot read the routes ({cfgp}): {e}", file=sys.stderr)
        return 2
    run = json.load(open(a.run, encoding="utf-8")) if a.run else None
    hp = newest_health([a.health, os.path.join("data", "health"), os.path.join("..", "BODI", "data", "health")])
    health = json.load(open(hp, encoding="utf-8")) if hp else None
    dirs = a.manual_dir or [os.path.join("store_live", "manual"), os.path.join("work", "manual")]
    res = classify(sources_from(run, health), routes, manual_reads(dirs), _d(a.asof), max_age, run)
    res["inputs"] = {"run": a.run, "health": hp, "manual_dirs": dirs, "config": cfgp}
    if a.out:
        json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    if a.json:
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 0
    print(f"COVERAGE {a.asof}: {len(res['covered'])} refusal(s) covered by the manual pass or the Sweep's reader "
          f"(not regressions) · {len(res['lapsed'])} lapsed · {len(res['flagged'])} with no route"
          + (f" · {len(res['pending'])} pending Step 6" if res["pending"] else ""))
    for k, lbl in (("covered", "COVERED"), ("lapsed", "LAPSED"), ("pending", "PENDING"), ("flagged", "NO ROUTE")):
        for j in res[k]:
            print(f"  {lbl} {j['source']}: {j['why']}")
    return 0


if __name__ == "__main__":
    sys.exit(run_cli())
