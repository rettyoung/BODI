"""Mechanical check of the brief's email before it is delivered (brief.md Step 7; added 2026-11-30).

The Brief had no gate: its rules (three links first, 600-word ceiling, no figure that is not in the store) were
stated in the prompt and checked by nobody, and its record was written after the send. This script reads the
HTML the Brief is about to put in the outbox and the writer's input, and fails on what can be checked by rule.

usage:
    python tracker/brief_check.py --email out/email.html --input work/brief_input.json
                                  [--console https://claude.ai/artifact/...] [--max-words 750] [--json]
exit 0 = nothing found; 1 = problems (printed; fix the email, run again); 2 = could not read an input.

What it fails
  LINKS     the Excel, PDF and Console links are missing or not the first three links of the body
            (the PDF link may be absent when the body says no PDF was built).
  SECTIONS  no "Upcoming milestones" heading; "Status check" present but not the last section.
  LENGTH    more than --max-words words after the links block (750 by default).
  FIGURES   a number with a unit (GW, MW, MWh, kW, %, $ ... million/billion) that appears nowhere in
            brief_input.json. A figure the writer derived or recalled is exactly what I5 forbids; the fix is to
            quote the row's own figure or drop the number. Counts of events and rows, dates, docket numbers and
            the footer's fixed counts are not figures and are ignored.
  READER    "you" / "your" addressed to the reader (I3).
  STALE     a pipeline figure for an issuer listed in brief_input.json "stale_pipeline" (its newest recorded
            figure is older than the quarter it has since reported) quoted without its period ("Q2 2026",
            "as of 31 July"). The 30 Nov narrative gave Dominion's December 2025 total as current.
  TITLE     no <title>, or a <title> with an HTML entity in it (the mail flow takes the subject from the title).
  MUST_INCLUDE (2026-12-22) an event listed in brief_input.json "must_include" (a rate case filed, settled,
            recommended or decided; a large-load tariff, ESA, contract or 300 MW+ project approved or
            recommended) that no item of THIS WEEK or ALSO MOVING carries. Each item names its events in a
            data-event="E-... E-..." attribute on its element (brief.md Step 7); an item whose link is the
            event's own Source URL counts too. The 21 Dec email left out both Arizona events this way.
The word ceiling is 750 from 2026-12-22 (was 600), to leave room for ALSO MOVING's one-liners.
"""
import argparse
import html
import json
import re
import sys

FIG = re.compile(r"(\$\s?\d[\d,]*(?:\.\d+)?\s*(?:billion|million|bn|m\b|k\b)?|"
                 r"\b\d[\d,]*(?:\.\d+)?\s?(?:GW|MW|MWh|GWh|kW|MVA|%|percent|gigawatts?|megawatts?)(?![A-Za-z]))", re.I)


def text_of(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h)
    h = re.sub(r"(?i)<br\s*/?>|</p>|</li>|</h\d>|</div>|</tr>", "\n", h)
    return html.unescape(re.sub(r"<[^>]+>", " ", h))


def norm_num(s):
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    return m.group(0).replace(",", "").rstrip("0").rstrip(".") if m and "." in m.group(0) else (m.group(0).replace(",", "") if m else "")


def cited_events(email_html):
    """Event ids named by data-event attributes, and hrefs, in the body before the status check."""
    low = email_html.lower()
    cut = low.rfind("status check")
    part = email_html[:cut] if cut > 0 else email_html
    ids = set()
    for v in re.findall(r'(?i)data-events?\s*=\s*"([^"]*)"', part):
        ids |= set(re.findall(r"E-\d{8}-\d{3}", v))
    hrefs = {html.unescape(u).strip() for u in re.findall(r'(?i)<a[^>]+href="([^"]+)"', part)}
    return ids, hrefs


def check(email_html, brief_input, console=None, max_words=750):
    problems = []
    body = text_of(email_html)
    links = re.findall(r'(?i)<a[^>]+href="([^"]+)"', email_html)
    first = links[:3]
    want_x = any("#dl.xlsx" in u for u in first)
    want_c = any(re.sub(r"#.*", "", u) == u and "artifact" in u for u in first) or (console and console in first)
    has_pdf = any("#dl.pdf" in u for u in first)
    if not want_x or not want_c:
        problems.append("LINKS: the Excel (#dl.xlsx) and Console links are not among the first three links")
    if not has_pdf and not re.search(r"(?i)no (narrative )?pdf|pdf was not (built|produced)", body):
        problems.append("LINKS: no narrative PDF link (#dl.pdf) and the body does not say the PDF was not built")
    low = body.lower()
    if "upcoming milestones" not in low:
        problems.append('SECTIONS: no "Upcoming milestones" section')
    if "status check" in low:
        tail = low[low.rfind("status check"):]
        if re.search(r"\b(this week|also moving|upcoming milestones)\b", tail):
            problems.append('SECTIONS: "Status check" is not the last section')
    after = body
    m = re.search(r"(?i)links open in claude[^\n]*", body)
    if m:
        after = body[m.end():]
    words = len(re.findall(r"\b[\w'’-]+\b", after))
    if words > max_words:
        problems.append(f"LENGTH: {words} words after the links block (ceiling {max_words})")
    hay = json.dumps(brief_input, ensure_ascii=False)
    hay_nums = set(re.findall(r"\d+(?:\.\d+)?", hay.replace(",", "")))
    hay_nums |= {n.rstrip("0").rstrip(".") for n in hay_nums if "." in n}
    unknown = []
    for f in FIG.findall(after):
        n = norm_num(f)
        if n and n not in hay_nums and f.strip() not in unknown:
            unknown.append(f.strip())
    for f in unknown:
        problems.append(f"FIGURES: {f!r} is not in brief_input.json")
    for st in brief_input.get("stale_pipeline") or []:
        m_ = re.fullmatch(r"(\d{4})Q([1-4])", str(st.get("latest_period") or ""))
        vals = {norm_num(str(v)) for v in (st.get("figures") or {}).values() if v is not None}
        if not m_ or not vals:
            continue
        yr, qn = m_.groups()
        label = re.compile(rf"Q{qn}\s*{yr}|{yr}\s*Q{qn}|\bas (of|at)\b|{('first', 'second', 'third', 'fourth')[int(qn) - 1]} quarter", re.I)
        for para in after.split("\n"):
            if st["issuer"].lower() not in para.lower():
                continue
            quoted = [f for f in FIG.findall(para) if re.search(r"GW|gigawatt", f, re.I) and norm_num(f) in vals]
            if quoted and not label.search(para):
                problems.append(f"STALE: {st['issuer']} {quoted[0].strip()} is its {st['latest_period']} figure and the "
                                f"{st.get('expected_period')} figure is not recorded; give the period with it")
    must = brief_input.get("must_include") or []
    if must:
        ids, hrefs = cited_events(email_html)
        urls = {e.get("id"): (e.get("url") or "").strip() for e in brief_input.get("new_events") or []}
        for m in must:
            if m.get("id") in ids or (urls.get(m.get("id")) and urls[m["id"]] in hrefs):
                continue
            problems.append(f"MUST_INCLUDE: {m.get('id')} ({m.get('why')}) is in no item of THIS WEEK or ALSO MOVING "
                            f"(give it an item, or a one-line entry, with data-event=\"{m.get('id')}\")")
    tm = re.search(r"(?is)<title>(.*?)</title>", email_html)
    if not tm or not tm.group(1).strip():
        problems.append("TITLE: the email file has no <title> (the mail flow reads the subject from it)")
    elif re.search(r"&[#\w]+;", tm.group(1)):
        problems.append("TITLE: the <title> holds an HTML entity; write the character itself (the flow does not decode entities)")
    if re.search(r"(?i)(?<![-\w])(you|your)(?![-\w])", after):   # not "bring-your-own-capacity"
        problems.append('READER: "you"/"your" in the body (the brief is forwarded unedited; name the deal team or no one)')
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--email", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--console")
    ap.add_argument("--max-words", type=int, default=750)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        em = open(a.email, encoding="utf-8").read()
        bi = json.load(open(a.input, encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"could not read input: {e}", file=sys.stderr)
        return 2
    problems = check(em, bi, a.console, a.max_words)
    if a.json:
        print(json.dumps({"ok": not problems, "problems": problems}, indent=1, ensure_ascii=False))
    else:
        print(f"brief check: {'OK' if not problems else 'PROBLEMS'} ({len(problems)})")
        for p in problems:
            print("  PROBLEM " + p)
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
