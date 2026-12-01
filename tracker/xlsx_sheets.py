"""The workbook's extra sheets (2026-11-30): This week, Milestones, Tariff terms, Pipeline.

The master workbook had two sheets, the 26-column table and a count summary; the week's changes, the dated
calendar, the tariff comparison and the pipeline series lived only in the console. These sheets are computed
once, here, as plain tables ({name, widths, header, rows}) and drawn the same way by both workbook builders
(tracker/build_tracker.py and console/tracker_xlsx.js, which reads them from the console's data.json), so the
two files stay cell-for-cell alike (tests/xlsx_parity.py compares every sheet). Cells are text, numbers or empty.
The row store's 26 columns are untouched.
"""
import datetime as dt
import re

URL = 25


def _n(v):
    """Numbers as the two builders agree on them: an integral float becomes an int."""
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, float) and v == int(v):
        return int(v)
    if isinstance(v, (int, float)):
        return v
    if v is None:
        return None
    s = str(v).strip()
    return s or None


def _d(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:  # noqa
        return None


def this_week(rows, asof, since):
    """Rows whose event was found after `since` (the Event ID carries the discovery date), newest first."""
    cut = (since or (asof - dt.timedelta(days=7)).isoformat()).replace("-", "")
    out = []
    for r in sorted(rows, key=lambda r: (str(r[0] or ""), str(r[1])), reverse=True):   # newest first
        if str(r[1])[2:10] > cut and r[16] != "Yes":
            out.append([_n(r[i]) for i in (0, 2, 3, 4, 7, 8, 9, 10, 13, 14, 1, URL)])
    out.sort(key=lambda x: x[8] != "High / near-term")   # stable: High first, each group newest first
    return {"name": "This week", "widths": [11, 18, 11, 22, 34, 46, 66, 20, 16, 12, 16, 38],
            "header": ["Date", "Entity", "Jurisdiction", "Subject", "Document", "Headline", "Takeaway", "Status",
                       "Materiality", "Confidence", "Event ID", "Source URL"],
            "rows": out, "note": f"events found after {since or 'the last seven days'}"}


def milestones(rows, asof, state=None, days=60):
    """Dated next steps in the next `days` days, soonest first: open rows' Next Date plus the state file's list."""
    hi = asof + dt.timedelta(days=days)
    seen, out = set(), []
    for r in rows:
        nd = _d(r[12])
        if not nd or not (asof <= nd <= hi) or r[16] == "Yes":
            continue
        key = (str(nd), str(r[7] or "")[:40].lower(), r[2])
        if key in seen:
            continue
        seen.add(key)
        out.append([str(nd), (nd - asof).days, _n(r[2]), _n(r[3]), _n(r[7]), _n(r[11]), _n(r[8]), _n(r[10]), _n(r[1])])
    for m in (state or {}).get("near_term_milestones") or []:
        if not isinstance(m, dict):
            continue
        md = _d(m.get("date"))
        if not md or not (asof <= md <= hi):
            continue
        if re.match(r"\s*(resolved|closed|passed|done|superseded)", str(m.get("status") or ""), re.I):
            continue
        what = m.get("item") or m.get("what") or m.get("milestone") or ""
        key = (str(md), str(m.get("docket") or what)[:40].lower())
        if any(k[:2] == key for k in seen):
            continue
        seen.add(key + ("state",))
        out.append([str(md), (md - asof).days, None, None, _n(m.get("docket")), _n(what), None,
                    _n(m.get("status") or m.get("note")), None])
    out.sort(key=lambda x: (x[0], str(x[4] or "")))
    return {"name": "Milestones", "widths": [11, 8, 18, 11, 34, 40, 46, 22, 16],
            "header": ["Date", "Days", "Entity", "Jurisdiction", "Document", "Next milestone", "Headline", "Status", "Event ID"],
            "rows": out, "note": f"next {days} days from {asof}"}


TARIFF_COLS = ("utility", "jurisdiction", "tariff", "docket", "status", "threshold_mw", "load_factor_pct", "term_years",
               "ramp_years", "min_take_pct", "collateral", "exit_fee", "notice_months", "term_note", "conf", "event")


def tariffs(merged):
    data = (merged or {}).get("data") or []
    out = [[_n(t.get(k)) for k in TARIFF_COLS] for t in sorted(data, key=lambda t: (str(t.get("jurisdiction")), str(t.get("utility"))))]
    return {"name": "Tariff terms", "widths": [16, 11, 34, 24, 28, 12, 12, 10, 10, 12, 40, 24, 12, 50, 12, 16],
            "header": ["Utility", "Jurisdiction", "Tariff", "Docket", "Status", "Threshold MW", "Load factor %", "Term years",
                       "Ramp years", "Minimum take %", "Collateral", "Exit fee", "Notice months", "Term note", "Confidence",
                       "Event ID"],
            "rows": out, "note": "proposed and approved tariffs together; see Status"}


def pipeline(metrics):
    data = [r for r in (metrics or {}).get("data") or [] if r.get("value") is not None]
    data.sort(key=lambda r: (str(r.get("issuer")), str(r.get("measure")), str(r.get("period"))))
    out = [[_n(r.get("issuer")), _n(r.get("period")), _n(r.get("measure")), _n(r.get("value")), _n(r.get("as_of")),
            _n(r.get("conf")), _n(r.get("event") or r.get("source_url")), _n(r.get("note"))] for r in data]
    return {"name": "Pipeline", "widths": [16, 10, 24, 10, 12, 12, 30, 80],
            "header": ["Issuer", "Period", "Measure", "GW", "As of", "Confidence", "Event ID or source", "Note"],
            "rows": out, "note": "definitions differ by issuer and are not like-for-like"}


def extras(rows, asof, since=None, state=None, metrics=None, tariff_terms=None):
    a = _d(asof) or dt.date.today()
    return [this_week(rows, a, since), milestones(rows, a, state), tariffs(tariff_terms), pipeline(metrics)]
