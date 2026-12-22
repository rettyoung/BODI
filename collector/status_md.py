"""STATUS.md: the collector's state, written by the nightly workflow from the files it already produces
(2026-11-30). It replaces the hand-kept "current status" paragraphs in the docs, which went stale between edits.
Nothing here is typed by a person; do not edit STATUS.md.

    python collector/status_md.py            write STATUS.md at the repo root
    python collector/status_md.py --print    print it instead
"""
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def _load(path, default=None):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa
        return default


def _accepted():
    try:
        import yaml
        reg = yaml.safe_load(open(os.path.join(ROOT, "config", "accepted_degradations.yaml"), encoding="utf-8")) or {}
        return reg.get("accepted") or []
    except Exception:  # noqa
        return []


def build(today=None):
    today = today or dt.date.today().isoformat()
    h = _load(os.path.join(DATA, "health", "latest.json"), {}) or {}
    src = h.get("sources") or {}
    nights = []
    for f in sorted(glob.glob(os.path.join(DATA, "health", "20*.json")))[-7:]:
        d = _load(f, {}) or {}
        s = d.get("sources") or {}
        bad = sorted(k for k, v in s.items() if v.get("status") not in ("ok", "SKIPPED_RUN_DEADLINE"))
        nights.append((os.path.basename(f)[:-5], d.get("started", "")[11:16], d.get("new_items", 0), d.get("docs_fetched", 0),
                       len(d.get("subsource_problems") or []), ", ".join(bad) or "none"))
    out = ["# Collector status", "",
           f"Generated {today} by `collector/status_md.py` from `data/health/`. Do not edit; it is rewritten each night.",
           "", "## Last run", ""]
    if not h:
        out.append("No health record found.")
        return "\n".join(out) + "\n"
    trig = h.get("trigger") or {}
    out += [f"- Run `{h.get('run_id')}`: started {h.get('started')}, finished {h.get('finished')} "
            f"({round((h.get('seconds') or 0) / 60)} min), trigger {trig.get('event')} {trig.get('cron') or ''}".rstrip(),
            f"- {h.get('new_items', 0)} new items kept, {h.get('docs_fetched', 0)} documents fetched, "
            f"{h.get('hours_since_previous_full_run', '?')} h since the previous full run"
            + (" (**a night was missed**)" if h.get("collector_gap") else ""), ""]
    acc = {a.get("source"): a for a in _accepted()}
    bad = {k: v for k, v in src.items() if v.get("status") not in ("ok", "SKIPPED_RUN_DEADLINE")}
    out += ["## Adapters not ok", ""]
    if bad:
        out += ["| Adapter | Status | Runs | Detail | Accepted until |", "|---|---|---|---|---|"]
        for k, v in sorted(bad.items()):
            a = acc.get(k) or {}
            out.append(f"| {k} | {v.get('status')} | {v.get('consecutive_failures', '')} | "
                       f"{str(v.get('error') or v.get('note') or '')[:140].replace('|', '/')} | {a.get('until', '')} |")
    else:
        out.append("None.")
    subs = h.get("subsource_problems") or []
    out += ["", "## Pages, feeds and investor sites failing inside a healthy adapter", ""]
    if subs:
        out += ["| Sub-source | Status | Nights | Detail |", "|---|---|---|---|"]
        out += [f"| {p.get('id')} | {p.get('status')} | {p.get('nights')} | {str(p.get('note') or '')[:140].replace('|', '/')} |"
                for p in sorted(subs, key=lambda p: -int(p.get("nights") or 0))]
    else:
        out.append("None.")
    known = [(n, sid, v) for n, r in src.items() for sid, v in (r.get("subsources") or {}).items()
             if v.get("status") in ("refused_known", "no_key", "demo_key")]
    if known:
        out += ["", "Known and routed around (not counted above): " +
                "; ".join(f"{n}/{sid} ({v.get('status')})" for n, sid, v in sorted(known)) + "."]
    docs = h.get("doc_yield_problems") or []
    out += ["", "## Jurisdictions where no document could be read", ""]
    out += ([f"- {p['jur']}: none of {p.get('docs')} read ({p.get('blocked')} refused, {p.get('error')} failed), "
             f"{p.get('nights')} such night(s)" for p in docs if p.get("routed") != "manual"] or ["None."])
    routed = [p for p in docs if p.get("routed") == "manual"]
    if routed:
        out += ["", "Routed to the Friday manual pass (not counted above; the Sweep checks the pass read them): " +
                "; ".join(f"{p['jur']} ({p.get('docs')} document(s) tonight)" for p in routed) + "."]
    yl = h.get("doc_yield") or {}
    if yl:
        out += ["", "Documents read last run: " + ", ".join(
            f"{j} {y.get('text')}/{y.get('docs')}" for j, y in sorted(yl.items())) + "."]
    aw = _load(os.path.join(DATA, "state", "auto_watch.json"), {}) or {}
    out += ["", "## Dockets the collector put on watch itself", ""]
    rows = [(j, e) for j, es in sorted(aw.items()) for e in es or []]
    out += ([f"- {j} {e.get('docket')} (since {e.get('since')}; {e.get('why')}): {str(e.get('title') or '')[:120]}"
             for j, e in rows] or ["None. (A new docket that names a watched party or large loads on its face is added here "
                                   "and read from the next night; the Sweep proposes it for `config/watchlist.yaml`.)"])
    out += ["", "## Last seven nights", "", "| Date | Started (UTC) | New items | Documents | Sub-source problems | Adapters not ok |",
            "|---|---|---|---|---|---|"]
    out += [f"| {d} | {t} | {n} | {dc} | {sp} | {b} |" for d, t, n, dc, sp, b in nights]
    ret = _load(os.path.join(DATA, "state", "retention.json"), None)
    if ret:
        out += ["", f"Retention last ran {ret.get('ran')}: text trimmed from {ret.get('trimmed', 0)} filing files older than "
                    f"{ret.get('days')} days ({round((ret.get('bytes_freed') or 0) / 1e6, 1)} MB)."]
    out += ["", "The Sweep, the Brief and the manual pass report in the store mirror and the console, not here."]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    text = build()
    if "--print" in sys.argv:
        print(text)
    else:
        with open(os.path.join(ROOT, "STATUS.md"), "w", encoding="utf-8") as f:
            f.write(text)
        print("wrote STATUS.md", len(text), "chars")
