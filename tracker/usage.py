"""Where a run's context went (Sweep run records and Brief records, field "usage"). Added 2026-11-02.

The model cannot read its own token meter, so each run records, per step, what it can count:
  ctx_chars   characters that entered the MAIN session's context in that step (tool results and files it
              read itself - not what subagents read; add the sizes the tools report, rounded)
  sub_chars   characters handed to or read by subagents in that step (excerpt sizes, files they were told to read)
  calls       tool calls the main session made in that step
  agents      subagents started, as {"haiku": n, "sonnet": n, "opus": n}
Tokens are estimated as characters / 4. The point is comparison between runs and between steps, not billing.

usage
  python tracker/usage.py RECORD.json [RECORD.json ...]      per-step table for each record, then totals
  python tracker/usage.py --check RECORD.json                exit 1 if the usage block is missing or malformed

Measured, not estimated (2026-11-30). The 30 Nov Sweep logged 2.4 million characters for step 3, which was the
shortlist's full-text total, not what was handed over (222,169). Sizes of files are counted by this script:
  python tracker/usage.py measure --ledger work/usage.json --step 3 [--main FILE ...] [--sub FILE ...]
                                  [--calls N] [--agents opus=2,sonnet=1] [--full-text N]
      adds the character counts of the named files to the step: --main = files the main session read itself,
      --sub = files handed to subagents (excerpt files, lists). --full-text N = documents a subagent opened in
      full after its excerpt (each needs a recorded reason; see sweep.md 3.3). Steps so written carry
      "measured": true. Run it once per step, or several times (it adds).
  python tracker/usage.py apply --ledger work/usage.json RECORD.json
      writes the ledger into RECORD.json as its "usage" block (steps already in the record and absent from the
      ledger are kept).
"""
import json
import sys

FIELDS = ("ctx_chars", "sub_chars", "calls")


def problems(rec):
    u = rec.get("usage")
    if not isinstance(u, dict) or not u:
        return ["no \"usage\" block (sweep.md Step 11 / brief.md Step 8)"]
    out = []
    for step, v in u.items():
        if not isinstance(v, dict):
            out.append(f"usage[{step}] is not an object")
            continue
        for f in FIELDS:
            if f in v and not isinstance(v[f], (int, float)):
                out.append(f"usage[{step}].{f} is not a number")
    return out


def table(rec):
    u = rec.get("usage") or {}
    rid = rec.get("run_id") or rec.get("date") or "?"
    lines = [f"{rid}  {'step':<6} {'main ktok':>9} {'sub ktok':>9} {'calls':>6}  agents"]
    tot = [0, 0, 0]
    for step in sorted(u, key=lambda s: [float(x) if x.replace('.', '', 1).isdigit() else 99 for x in s.split(".")]):
        v = u[step] if isinstance(u[step], dict) else {}
        c, s, n = (v.get("ctx_chars") or 0), (v.get("sub_chars") or 0), (v.get("calls") or 0)
        tot = [tot[0] + c, tot[1] + s, tot[2] + n]
        ag = ",".join(f"{k}{x}" for k, x in (v.get("agents") or {}).items() if x)
        lines.append(f"{'':<{len(rid)}}  {step:<6} {c / 4000:>9.1f} {s / 4000:>9.1f} {n:>6}  {ag}")
    lines.append(f"{'':<{len(rid)}}  {'total':<6} {tot[0] / 4000:>9.1f} {tot[1] / 4000:>9.1f} {tot[2]:>6}")
    return "\n".join(lines), tot


def _chars(paths):
    n = 0
    for p in paths or []:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                n += len(f.read())
        except OSError as e:
            print(f"usage: cannot read {p}: {e}", file=sys.stderr)
    return n


def measure(argv):
    import argparse
    import os
    ap = argparse.ArgumentParser(prog="usage.py measure")
    ap.add_argument("--ledger", default="work/usage.json")
    ap.add_argument("--step", required=True)
    ap.add_argument("--main", nargs="*", default=[])
    ap.add_argument("--sub", nargs="*", default=[])
    ap.add_argument("--calls", type=int, default=0)
    ap.add_argument("--agents", default="")
    ap.add_argument("--full-text", type=int, default=0)
    a = ap.parse_args(argv)
    led = {}
    if os.path.exists(a.ledger):
        led = json.load(open(a.ledger, encoding="utf-8"))
    st = led.setdefault(a.step, {"ctx_chars": 0, "sub_chars": 0, "calls": 0, "agents": {}})
    st["ctx_chars"] = st.get("ctx_chars", 0) + _chars(a.main)
    st["sub_chars"] = st.get("sub_chars", 0) + _chars(a.sub)
    st["calls"] = st.get("calls", 0) + a.calls
    for part in filter(None, a.agents.split(",")):
        k, _, v = part.partition("=")
        st.setdefault("agents", {})[k.strip()] = st.get("agents", {}).get(k.strip(), 0) + int(v or 1)
    if a.full_text:
        st["full_text_reads"] = st.get("full_text_reads", 0) + a.full_text
    st["measured"] = True
    os.makedirs(os.path.dirname(os.path.abspath(a.ledger)) or ".", exist_ok=True)
    json.dump(led, open(a.ledger, "w", encoding="utf-8"), indent=1)
    print(f"USAGE step {a.step}: main {st['ctx_chars']:,} chars, subagents {st['sub_chars']:,} chars, "
          f"{st['calls']} calls, agents {st.get('agents') or {}}" + (f", full-text reads {st['full_text_reads']}" if st.get("full_text_reads") else ""))
    return 0


def apply(argv):
    led_path = argv[argv.index("--ledger") + 1] if "--ledger" in argv else "work/usage.json"
    files = [x for i, x in enumerate(argv) if x != "--ledger" and (i == 0 or argv[i - 1] != "--ledger")]
    led = json.load(open(led_path, encoding="utf-8"))
    for f in files:
        rec = json.load(open(f, encoding="utf-8"))
        u = rec.get("usage") if isinstance(rec.get("usage"), dict) else {}
        u.update(led)
        rec["usage"] = u
        json.dump(rec, open(f, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        print(f"USAGE written to {f}: {len(led)} measured steps, {len(u)} steps in all")
    return 0


def main():
    args = sys.argv[1:]
    if args[:1] == ["measure"]:
        sys.exit(measure(args[1:]))
    if args[:1] == ["apply"]:
        sys.exit(apply(args[1:]))
    check = "--check" in args
    files = [a for a in args if a != "--check"]
    if not files:
        print(__doc__)
        sys.exit(2)
    bad = 0
    for f in files:
        rec = json.load(open(f, encoding="utf-8"))
        if check:
            p = problems(rec)
            for x in p:
                print(f"{f}: {x}")
            bad += bool(p)
        else:
            print(table(rec)[0])
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
