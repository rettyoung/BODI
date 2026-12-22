"""Everything the Brief's synthesis needs, in one small file (brief.md Steps 1-4). Added 2026-11-02.

Why. The Brief used to read the store, metrics, tariff terms, state and run records into its own context and
then hand much of it to the writing subagent. This script computes the parts that are mechanical -
which events are new since the last brief (after overlays and supersessions), what changed on older events,
the 30-day milestone list with URGENT and "outcome needed", the counts that must reconcile (events vs rows),
the Sweep's headline numbers - and writes them to one JSON file. The writing subagent reads only that file
(plus the brief rules); the Brief's own session reads only the printed summary line.

It is a read-only view of a store already loaded byte-exact into store_live/. It writes no store file.

usage
  python tracker/brief_input.py --store store_live --asof 2026-11-09 [--since 2026-11-02]
        [--run store_live/runs/<newest>.json] [--out work/brief_input.json]
    --since defaults to state.last_brief_date (or 2026-09-18). Prints one summary line, e.g.
    "BRIEF_INPUT 9 new events (14 rows; 4 high) · 3 changes on older events · 12 milestones (2 URGENT,
     1 outcome needed) · quiet=False -> work/brief_input.json".
  exit 0 always when the store loads; 2 when it cannot.

  (2026-12-22) Two additions, both for Rett's 22 Dec review of the 21 Dec brief:
  "must_include"  events the email may not leave out (brief.md Step 7 items 3-4): a rate case filed, settled,
                  recommended or decided, and a commission (or ALJ / Staff) approval of large-load terms - a
                  tariff, rate schedule, rider, ESA or special contract - or of a large-load project of 300 MW or
                  more. Each new event carries "must_include": <reason> or null; brief_check.py fails an email that
                  leaves one out. The rule is must_include_reason() below; the Sweep classifies these High (8.3).
  "access"        tracker/coverage.py's verdict on every refusal in the newest run record and health file:
                  covered (the manual pass or the Sweep's reader collects it: not RED, not AMBER), lapsed,
                  flagged. The Brief's status level uses it (STATUS LEVELS).
"""
import argparse
import re
import glob
import json
import os
import sys
from datetime import date, datetime, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rowstore  # noqa
import statefile  # noqa
import subtables  # noqa
from vocab import COLUMNS  # noqa

IX = {c: i for i, c in enumerate(COLUMNS)}
HIGH = "High / near-term"


def d(s):
    try:
        return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except Exception:  # noqa
        return None


def event_date_from_id(eid):
    return f"{eid[2:6]}-{eid[6:8]}-{eid[8:10]}"


def compact(e, rows):
    """One event as the writer needs it: every field it may cite, no column noise."""
    return {"id": e["id"], "date": e["date"], "subject": e["subject"], "venue": e["venue"], "instrument": e["instrument"],
            "document": e["document"], "headline": e["headline"], "takeaway": e["takeaway"], "status": e["status"],
            "next": e["nm"], "next_date": e["nd"], "materiality": e["mat"], "confidence": e["conf"],
            "appeal": e["appeal"], "levers": e["levers"], "url": e["url"],
            "entities": [f"{u} ({j})" for u, j in e["ents"]], "rows": len(e["ents"]),
            "must_include": e.get("must_include")}


RATE_CASE = re.compile(r"\brate[- ]case\b|\bgeneral rate\b|\bbase[- ]rate (case|increase|proceeding|review|filing)\b|"
                       r"\brate review\b|\brevenue requirement\b|\bGRC\b", re.I)
PARTY_POSITION = re.compile(r"\b(testimony|brief|sur-?reply|comments?|motion|protests?|exceptions|asks?|seeks?|urges?|"
                            r"challenges?|opposes?|contests?|intervenes?|intervention)\b", re.I)
APPROVAL = re.compile(r"\b(approv\w*|adopt\w*|accept\w*|recommend\w*|grant\w*|authori[sz]\w*|certif\w*|"
                      r"creates?|establish\w*)\b", re.I)
DECISION_INSTRUMENTS = {"Final Order", "Rule", "Tariff", "Contract", "Settlement / Stipulation", "Directive",
                        "Procedural Order"}
TERMS_INSTRUMENTS = {"Tariff", "Contract", "Settlement / Stipulation"}
LARGE_LOAD = re.compile(r"\blarge[- ]loads?\b|\bdata[- ]cent(?:er|re)s?\b|\bhyperscale\w*|\bcampus\b|\bco-?located\b", re.I)
NEGATIVE = re.compile(r"\b(deny|denying|denied|denial|reject\w*|dismiss\w*|withdr[ae]w\w*)\b", re.I)
LATER_RATE_CASE = re.compile(r"\b(next|future|upcoming|subsequent)\s+(general\s+)?rate[- ]case", re.I)
MW = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s?(GW|MW)\b")


def biggest_mw(text):
    vals = []
    for n, u in MW.findall(text or ""):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        vals.append(v * 1000 if u.upper() == "GW" else v)
    return max(vals) if vals else 0


def must_include_reason(e):
    """Why the email may not leave this event out, or None (Rett, 2026-12-22: "a new rate case and a major large
    load project tariff approval are high impact and should rise to the level of email summary inclusion").
    A party's own position (testimony, a motion, a request), a denial and a rate case only promised for later
    are never a reason on their own."""
    head = e.get("headline") or ""
    hay = f"{head} {e.get('document') or ''}"
    inst = e.get("instrument") or ""
    if PARTY_POSITION.search(head) and not re.search(r"\b(stipulation|settlement)\b", head, re.I):
        return None
    approves = bool(APPROVAL.search(head)) and not NEGATIVE.search(head)
    why = []
    if approves and inst in DECISION_INSTRUMENTS and \
            not (inst == "Procedural Order" and not re.search(r"proposed order|recommend", head, re.I)):
        if e.get("subject") == "Large Load Customer Terms" or inst in TERMS_INSTRUMENTS:
            why.append("large-load terms approved or recommended")
        elif biggest_mw(head) >= 300 and LARGE_LOAD.search(f"{head} {e.get('takeaway') or ''}"):
            why.append("large-load project of 300 MW or more approved")
        elif LARGE_LOAD.search(head) and inst in ("Rule", "Final Order"):
            why.append("large-load rule or order adopted")
    if RATE_CASE.search(hay) and not LATER_RATE_CASE.search(hay) and inst != "Disclosure":
        why.append("rate case " + ("decided or recommended" if approves or inst == "Final Order"
                                   else "settled" if inst == "Settlement / Stipulation" else "filed or moving"))
    return "; ".join(why) or None


def last_delivered(bdir, asof):
    """Date of the newest brief record before `asof` that says the edition reached its reader: email.sent true,
    or delivery.status delivered / sent / uploaded (the outbox route). None when there is none."""
    import glob
    best = None
    for p in glob.glob(os.path.join(bdir, "2???-??-??.json")):
        day = os.path.basename(p)[:10]
        if day >= asof:
            continue
        try:
            r = json.load(open(p, encoding="utf-8-sig"))
        except Exception:  # noqa
            continue
        dl = r.get("delivery") if isinstance(r.get("delivery"), dict) else {}
        em = r.get("email") if isinstance(r.get("email"), dict) else {}
        ok = (em.get("sent") is True or str(em.get("delivered_to_outbox") or "").lower() in ("true", "yes")
              or str(dl.get("status") or "").lower() in ("delivered", "sent", "uploaded"))
        if ok and (best is None or day > best):
            best = day
    return best


def expected_quarter(asof, lag_days=45):
    """The newest calendar quarter an issuer should have reported by `asof`: the last quarter that ended at
    least lag_days earlier (large utilities report 30 to 45 days after quarter end)."""
    x = asof - timedelta(days=lag_days)
    q = (x.month - 1) // 3          # completed quarters in x's year
    return f"{x.year - 1}Q4" if q == 0 else f"{x.year}Q{q}"


def stale_pipeline(metrics, asof):
    """Issuers whose newest pipeline figure is older than the quarter they have since reported (2026-11-30: the
    30 Nov narrative quoted Dominion's December 2025 total as current, four weeks after the Q3 deck). ERCOT is
    monthly and judged by month. An issuer whose missing quarter is covered by known_absent is not stale."""
    if not metrics:
        return []
    want = expected_quarter(asof)
    latest = {}
    for r in metrics.get("data") or []:
        if r.get("value") is None or not re.fullmatch(r"\d{4}Q[1-4]", str(r.get("period") or "")):
            continue
        cur = latest.get(r["issuer"])
        if not cur or r["period"] > cur["period"]:
            latest[r["issuer"]] = {"period": r["period"], "measures": {}}
        if r["period"] == latest[r["issuer"]]["period"]:
            latest[r["issuer"]]["measures"][r["measure"]] = r["value"]
    absent = {(k.get("issuer"), k.get("period")) for k in metrics.get("known_absent") or []}
    out = []
    for issuer, v in sorted(latest.items()):
        if v["period"] < want and (issuer, want) not in absent and (issuer, "any") not in absent:
            out.append({"issuer": issuer, "latest_period": v["period"], "expected_period": want, "figures": v["measures"],
                        "rule": f"quote only with its period ({v['period']}); the {want} figure has not been recorded"})
    return out


def compact_metrics(metrics, keep=3):
    """The pipeline table as the writer needs it: per issuer and measure the newest `keep` periods, without the
    table's own documentation. The full table stays in the store and the console."""
    if not metrics:
        return metrics
    by = {}
    for r in metrics.get("data") or []:
        by.setdefault((r.get("issuer"), r.get("measure")), []).append(r)
    data = []
    for key in sorted(by, key=lambda k: (str(k[0]), str(k[1]))):
        for r in sorted(by[key], key=lambda r: str(r.get("period")))[-keep:]:
            r = {k: v for k, v in r.items() if k != "note" or len(str(v)) <= 160}
            data.append(r)
    return {"data": data, "known_absent": metrics.get("known_absent"),
            "WARNING_not_comparable": metrics.get("WARNING_not_comparable"),
            "trimmed": f"newest {keep} periods per issuer and measure ({len(data)} of {len(metrics.get('data') or [])} points)"}


def compact_tariffs(tariffs, texts):
    """Tariff terms the window touches (their docket or tariff name appears in a new event, a change or a
    milestone) in full; the rest as one index line each."""
    if not isinstance(tariffs, dict) or not isinstance(tariffs.get("data"), list):
        return tariffs
    hay = " ".join(texts).lower()
    full, index = [], []
    for t in tariffs["data"]:
        dk = re.split(r"[ (]", str(t.get("docket") or ""))[0].lower()
        if (dk and len(dk) > 4 and dk in hay) or (str(t.get("tariff") or "~").lower()[:30] in hay):
            full.append(t)
        else:
            index.append({k: t.get(k) for k in ("utility", "jurisdiction", "tariff", "docket", "status", "threshold_mw", "term_years")})
    return {"data": full, "others": index,
            "trimmed": f"{len(full)} entries the window touches in full; {len(index)} others as an index"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default="store_live")
    ap.add_argument("--asof", required=True)
    ap.add_argument("--since")
    ap.add_argument("--briefs", help="folder of brief records (briefs/<date>.json). The window then opens at the "
                                     "newest DELIVERED brief when that is later than state.last_brief_date "
                                     "(default: <store>/briefs when it exists)")
    ap.add_argument("--run")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--out", default="work/brief_input.json")
    ap.add_argument("--full", action="store_true",
                    help="hand over the whole pipeline and tariff tables and every overdue milestone (before "
                         "2026-11-30 this was the only behaviour; the file was 167 KB on a four-week window)")
    ap.add_argument("--manual-dir", action="append", default=[],
                    help="folder(s) holding manual-pass manifests (default <store>/manual and work/manual), for 'access'")
    ap.add_argument("--health", help="collector health file or folder for 'access' (default data/health, ../BODI/data/health)")
    ap.add_argument("--ids-out", help="also write the ids the email cites to this file (the window's event ids, "
                                      "High first), so no second pass over the store is needed to collect them")
    a = ap.parse_args()
    try:
        _, rows = rowstore.load(a.store)
        state = statefile.load(a.store)
    except Exception as e:  # noqa
        print(f"cannot load the store in {a.store}: {e}", file=sys.stderr)
        sys.exit(2)
    asof = d(a.asof)
    since = a.since or state.get("last_brief_date") or "2026-09-18"
    since_from = "--since" if a.since else "state.last_brief_date"
    if not a.since:
        # (2026-11-30) state.last_brief_date stayed at 2 Nov through three later editions because the Brief
        # changes it last and failed before that step; a delivered brief record is the better witness.
        bdir = a.briefs or os.path.join(a.store, "briefs")
        got = last_delivered(bdir, a.asof) if os.path.isdir(bdir) else None
        if got and got > since:
            since, since_from = got, f"brief record {got} (delivered)"
    since_c = since.replace("-", "")
    evs = rowstore.events(rows)
    live = [e for e in evs if e["sup"] != "Yes"]
    new = [e for e in live if e["id"][2:10] > since_c]
    for e in new:
        e["must_include"] = must_include_reason({"headline": e["headline"], "document": e["document"],
                                                 "instrument": e["instrument"], "subject": e["subject"],
                                                 "takeaway": e["takeaway"]})
    new_sorted = sorted(new, key=lambda e: (e["mat"] != HIGH and not e["must_include"], not e["must_include"],
                                            e["subject"], e["date"]), reverse=False)

    # changes on older events since the last brief: overlays and supersessions written by parts after `since`
    changes = []
    try:
        import build_console
        _, ch, _ = build_console.history(a.store)
        for c in ch:
            if (c.get("date") or "") > since and c.get("event_id", "")[2:10] <= since_c:
                changes.append({k: c.get(k) for k in ("kind", "event_id", "new_event_id", "column", "before", "after", "reason")})
    except Exception as e:  # noqa
        changes = [{"error": f"history not computed: {e}"}]

    # milestones: open rows with Next Date within --days, plus state.near_term_milestones; dedupe; URGENT <= 7 days
    ms, seen = [], set()
    horizon = asof + timedelta(days=a.days)
    for e in live:
        nd = d(e["nd"])
        if not nd:
            continue
        if asof - timedelta(days=a.days) <= nd < asof and (e["status"] or "").lower() not in ("closed", "decided", "final"):
            kind = "outcome needed"
        elif asof <= nd <= horizon:
            kind = "URGENT" if (nd - asof).days <= 7 else ""
        else:
            continue
        key = (str(nd), (e["document"] or "")[:40].lower())
        if key in seen:
            continue
        seen.add(key)
        ms.append({"date": str(nd), "days": (nd - asof).days, "flag": kind, "what": e["nm"], "event": e["id"],
                   "document": e["document"], "entities": sorted({j for _, j in e["ents"]})})
    for m in state.get("near_term_milestones") or []:
        md = d(m.get("date") if isinstance(m, dict) else None)
        if not md or md > horizon or md < asof - timedelta(days=a.days):
            continue
        what = m.get("item") or m.get("what") or m.get("milestone") or ""
        key = (str(md), (m.get("docket") or what)[:40].lower())
        if key in seen:
            continue
        seen.add(key)
        past = md < asof
        if past and not m.get("outcome_needed") and "outcome needed" not in json.dumps(m).lower():
            continue
        ms.append({"date": str(md), "days": (md - asof).days,
                   "flag": "outcome needed" if past else ("URGENT" if (md - asof).days <= 7 else ""),
                   "what": what, "document": m.get("docket"), "note": m.get("note") or m.get("status"), "from": "state"})
    ms.sort(key=lambda m: (m["flag"] != "URGENT", m["flag"] != "outcome needed", m["date"]))
    # past-dated items older than the window used to vanish from the brief without a word; they are counted
    cut = asof - timedelta(days=a.days)
    stale_rows = sum(1 for e in live if d(e["nd"]) and d(e["nd"]) < cut
                     and (e["status"] or "").lower() not in ("closed", "decided", "final"))
    stale_state = sum(1 for m in state.get("near_term_milestones") or [] if isinstance(m, dict) and d(m.get("date"))
                      and d(m.get("date")) < cut
                      and not re.match(r"\s*(resolved|closed|passed|done|superseded)", str(m.get("status") or ""), re.I))

    run, run_full = None, None
    rp = a.run or (sorted(glob.glob(os.path.join(a.store, "runs", "*.json")))[-1:] or [None])[0]
    if rp and os.path.exists(rp):
        try:
            r = json.load(open(rp, encoding="utf-8"))
            run_full = r
            run = {k: r.get(k) for k in ("run_id", "status", "mode", "events_found", "rows_written", "rows_superseded",
                                          "documents_read", "DEFERRED_NEEDS_MANUAL", "CANARY_MISS", "SUSPECT_ZERO",
                                          "ACCESS_REGRESSION", "CIRCUIT_OPEN", "read_backlog_size", "usage", "models")}
            chk = r.get("check")
            # check should be check_run's JSON verdict or {"method": "hand", ...}; a run that wrote a sentence
            # (2026-11-02-1157) must not cost the writer the whole Sweep summary.
            run["check_ok"] = chk.get("ok") if isinstance(chk, dict) else None
            if isinstance(chk, dict) and chk.get("method"):
                run["check_method"] = chk.get("method")
            elif isinstance(chk, str):
                run["check_note"] = chk[:500]
        except Exception as e:  # noqa
            run = {"error": str(e)}

    try:
        tariffs = subtables.merge(a.store) if hasattr(subtables, "merge") else None
    except Exception:  # noqa
        tariffs = None
    metrics = None
    mp = os.path.join(a.store, "metrics.json")
    if os.path.exists(mp):
        metrics = json.load(open(mp, encoding="utf-8"))

    high = [e for e in new if e["mat"] == HIGH]
    try:
        import coverage as cov
        max_age, routes, _ = cov.load_routes(cov.default_config())
        hp = cov.newest_health([a.health, os.path.join("data", "health"), os.path.join("..", "BODI", "data", "health")])
        health = json.load(open(hp, encoding="utf-8")) if hp else None
        access = cov.classify(cov.sources_from(run_full, health), routes,
                              cov.manual_reads(a.manual_dir or [os.path.join(a.store, "manual"), os.path.join("work", "manual")]),
                              asof, max_age, run_full)
        access["health_file"] = hp
    except Exception as e:  # noqa
        access = {"error": f"coverage not computed: {e}"}
    stale = stale_pipeline(metrics, asof)
    overdue_cut = None
    if not a.full:
        texts = [json.dumps(compact(e, rows), ensure_ascii=False, default=str) for e in new] + \
                [json.dumps(changes, default=str), json.dumps(ms, default=str)]
        metrics = compact_metrics(metrics)
        tariffs = compact_tariffs(tariffs, texts)
        # overdue milestones: the 14 days before asof in full, older ones counted (they are in the console)
        old = [m for m in ms if m["flag"] == "outcome needed" and m["days"] < -14]
        if old:
            overdue_cut = {"older_than_14_days": len(old), "oldest": min(m["date"] for m in old)}
            ms = [m for m in ms if m not in old]
    out = {
        "asof": a.asof, "since": since, "since_from": since_from,
        "counts": {"new_events": len(new), "new_rows": sum(len(e["ents"]) for e in new), "new_high": len(high),
                   "store_events": len({r[1] for r in rows}), "store_rows": len(rows),
                   "changes_on_older_events": len([c for c in changes if "error" not in c])},
        "quiet": not new and not [c for c in changes if "error" not in c],
        "new_events": [compact(e, rows) for e in new_sorted],
        "must_include": [{"id": e["id"], "why": e["must_include"], "materiality": e["mat"]} for e in new_sorted if e["must_include"]],
        "access": access,
        "changes": changes,
        "milestones": ms, "milestones_stale": {"events_past_30d": stale_rows, "state_past_30d": stale_state,
                                                **({"overdue_not_listed": overdue_cut} if overdue_cut else {})},
        "stale_pipeline": stale,
        "standing_facts": state.get("standing_facts_for_the_brief"),
        "pipeline_baselines": state.get("pipeline_baselines_for_delta"),
        "remaining_gaps": state.get("REMAINING_GAPS"),
        "explicit_negatives": state.get("EXPLICIT_NEGATIVES"),
        "metrics": metrics,
        "tariff_terms": tariffs,
        "sweep": run,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False, default=str)
    if a.ids_out:
        ids = {"asof": a.asof, "since": since,
               "high": [e["id"] for e in new_sorted if e["mat"] == HIGH],
               "other": [e["id"] for e in new_sorted if e["mat"] != HIGH],
               "changed": sorted({c.get("event_id") for c in changes if c.get("event_id")}),
               "milestone_events": sorted({m["event"] for m in ms if m.get("event")})}
        json.dump(ids, open(a.ids_out, "w", encoding="utf-8"), indent=1)
    urgent = sum(1 for m in ms if m["flag"] == "URGENT")
    need = sum(1 for m in ms if m["flag"] == "outcome needed")
    print(f"BRIEF_INPUT {len(new)} new events ({out['counts']['new_rows']} rows; {len(high)} high) · "
          f"{out['counts']['changes_on_older_events']} changes on older events · {len(ms)} milestones "
          f"({urgent} URGENT, {need} outcome needed) · {len(out['must_include'])} must-include · "
          f"access {len((access or {}).get('covered') or [])} covered/{len((access or {}).get('lapsed') or [])} lapsed/"
          f"{len((access or {}).get('flagged') or [])} flagged · quiet={out['quiet']} · {os.path.getsize(a.out):,} bytes -> {a.out} · window since {since} ({since_from})"
          + (f" · STALE PIPELINE: {', '.join(x['issuer'] + ' ' + x['latest_period'] for x in stale)}" if stale else ""))


if __name__ == "__main__":
    main()
