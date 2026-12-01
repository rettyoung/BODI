"""Turn the Sweeps' watch-list proposals into one link Rett can click (brief.md Step 7 item 5a; 2026-11-30).

Sweeps proposed about 45 dockets between 12 Oct and 23 Nov 2026 and none reached config/watchlist.yaml, because a
scheduled run cannot push and nothing carried the proposals to someone who can. This script reads run records,
keeps the proposals that are numbered and not yet on the watch list, and prints a GitHub "new issue" address with
the additions prefilled. Opening it and pressing Submit is the whole approval: the watch-additions workflow turns
an issue from the repository owner into config/additions/<date>-<issue>.yaml, which the collector and these
scripts merge into the watch list.

usage:
    python tracker/proposals.py --runs <dir of run records or one run_record.json> [--data <clone>/data]
                                [--repo rettyoung/BODI] [--out work/proposals.json]
Prints "PROPOSALS n new docket(s) ..." and the link (nothing to do when n is 0).
"""
import argparse
import glob
import json
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import watchcfg  # noqa: E402

LINE = re.compile(r"^\s*(FERC|[A-Z]{2})\s+([A-Za-z0-9][A-Za-z0-9 ./-]*?\d[A-Za-z0-9./-]*)\s*(?:\((.*)\))?\s*$")


def parse(entry):
    """{jur, docket, why} from a run record's watchlist_additions entry (a dict, or the older free-text line)."""
    if isinstance(entry, dict):
        jur = str(entry.get("jur") or entry.get("jurisdiction") or entry.get("state") or "").strip().upper()
        dk = str(entry.get("docket") or entry.get("id") or entry.get("number") or "").strip()
        why = str(entry.get("why") or entry.get("reason") or entry.get("what") or "").strip()
    else:
        m = LINE.match(str(entry))
        if not m:
            return None
        jur, dk, why = m.group(1), m.group(2).strip(), (m.group(3) or "").strip()
    if not jur or not dk or not re.search(r"\d", dk) or re.search(r"to confirm|unknown|tbd", dk + " " + why, re.I) and not re.search(r"\d{2}", dk):
        return None
    return {"jur": jur, "docket": dk, "why": why[:120]}


def collect(runs):
    files = sorted(glob.glob(os.path.join(runs, "*.json"))) if os.path.isdir(runs) else [runs]
    out, seen = [], set()
    for f in files:
        try:
            r = json.load(open(f, encoding="utf-8-sig"))
        except Exception:  # noqa
            continue
        for e in r.get("watchlist_additions") or []:
            p = parse(e)
            if p and (p["jur"], p["docket"].upper()) not in seen:
                seen.add((p["jur"], p["docket"].upper()))
                out.append({**p, "run": os.path.basename(f)[:15]})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--runs", required=True)
    ap.add_argument("--data")
    ap.add_argument("--repo", default="rettyoung/BODI")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    wl = watchcfg.load(a.data)
    jurs = set((wl.get("jurisdictions") or {}).keys())
    have = {(j, str(d).upper()) for j, ds in (wl.get("dockets") or {}).items() for d in ds or []}
    new = [p for p in collect(a.runs) if p["jur"] in jurs and (p["jur"], p["docket"].upper()) not in have]
    by = {}
    for p in new:
        by.setdefault(p["jur"], []).append(p["docket"])
    yaml_text = "dockets:\n" + "".join(f"  {j}: [{', '.join(json.dumps(d) for d in ds)}]\n" for j, ds in sorted(by.items()))
    body = ("Watch-list additions proposed by the weekly Sweep. Submitting this issue adds them "
            "(the watch-additions workflow writes config/additions/).\n\n```yaml\n" + yaml_text + "```\n\n"
            + "".join(f"- {p['jur']} {p['docket']}: {p['why'] or 'no note'} (run {p['run']})\n" for p in new))
    link = (f"https://github.com/{a.repo}/issues/new?title=" + urllib.parse.quote(f"watch-additions: {len(new)} docket(s)")
            + "&body=" + urllib.parse.quote(body)) if new else None
    res = {"count": len(new), "proposals": new, "yaml": yaml_text if new else "", "link": link}
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
        json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(f"PROPOSALS {len(new)} new docket(s) not on the watch list" + (f" -> {a.out}" if a.out else ""))
    if link:
        print(link)
    return 0


if __name__ == "__main__":
    sys.exit(main())
