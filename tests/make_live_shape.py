"""A store shaped like the live one, for the workbook parity job (2026-11-30).

The parity job compared the two workbook builders on the frozen 229-row baseline only. Live rows differ in the
ways that have broken a builder before: headlines over 230 characters, takeaways of a thousand, line breaks inside
cells, typographic punctuation and characters outside the basic plane (string length differs between Python and
JavaScript there), empty dates, long addresses, and events found after the last brief.
This script copies store/ and adds one synthetic part with rows of those shapes. The text is invented; nothing
here comes from the live store.

usage: python tests/make_live_shape.py OUTDIR
"""
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(out):
    src = os.path.join(ROOT, "store")
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(src, out)
    man = json.load(open(os.path.join(out, "rows.json"), encoding="utf-8"))
    base = json.load(open(os.path.join(out, man["parts"][0]["file"]), encoding="utf-8"))["data"]
    sentence = ("The commission approved the large-load tariff with an 80% minimum bill, a 15-year term and "
                "collateral of two years’ revenue — subject to rehearing. ")
    rows = []
    for i in range(48):
        r = list(base[i % len(base)])
        day = 1 + i % 27
        r[0] = f"2026-12-{day:02d}"
        r[1] = f"E-202612{(7 if i % 2 else 14):02d}-{i + 1:03d}"
        r[8] = (sentence * (1 + i % 3))[:120 + 40 * (i % 9)].strip()                       # headline up to ~440 chars
        r[9] = (sentence * (2 + i % 9)).strip() + ("\n\nSecond paragraph: “quoted” text, naïve café, §4.2 · 1,250 MW."
                                                   if i % 4 == 0 else "")
        if i % 6 == 0:
            r[9] += "\nLine three with a character outside the basic plane: 𝛑 and an emoji ⚡."
        r[11] = "Order due; rehearing requests within 30 days" if i % 3 else ""
        r[12] = f"2027-01-{1 + i % 28:02d}" if i % 3 else ""
        r[10] = ["Approved 2026-12-01", "Pending — hearing set", "Filed", "Settlement reached; order pending"][i % 4]
        for k in range(17, 25):
            r[k] = 1 if (i + k) % 3 == 0 else ""
        r[25] = ("https://example.org/dockets/" + "long-path-segment/" * (1 + i % 5) + f"document-{i}.pdf") if i % 7 else ""
        rows.append(r)
    part = {"schema": "grid-docket-rows-v3.5", "part": len(man["parts"]) + 1, "generated": "2026-12-07",
            "note": "synthetic live-shaped rows for the parity job", "rows": len(rows), "data": rows}
    name = f"rows_p{len(man['parts']) + 1}.json"
    json.dump(part, open(os.path.join(out, name), "w", encoding="utf-8"), ensure_ascii=False)
    man["parts"].append({"file": name, "rows": len(rows)})
    json.dump(man, open(os.path.join(out, "rows.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"wrote {out}: {sum(p.get('rows', 0) for p in man['parts'])} rows, {len(rows)} synthetic")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "out/store_live_shape")
