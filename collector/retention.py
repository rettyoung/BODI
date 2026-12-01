"""Retention for data/filings (2026-11-30). The folder was 293 MB after ten weeks and grows by about 30 MB a week;
every scheduled run clones it. A filing collected more than RETAIN_DAYS ago keeps its record (id, title, dates,
address, document addresses, sizes, hashes, keywords) and the first HEAD_CHARS of each document's text; the rest of
the text is removed and the document is marked `text_trimmed`. By then the Sweep has classified the item or
disposed of it (backlog items are disposed of after three runs), and the document can be fetched again from its
address. Git history keeps the earlier versions.

    python collector/retention.py              trim (the nightly workflow runs this after collecting)
    python collector/retention.py --dry-run    report only
Environment: RETAIN_DAYS (default 120), RETENTION_MAX_FILES per run (default 400, so one night's diff stays small).
"""
import datetime as dt
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RETAIN_DAYS = int(os.environ.get("RETAIN_DAYS", "120"))
MAX_FILES = int(os.environ.get("RETENTION_MAX_FILES", "400"))
HEAD_CHARS = 2000


def trim_file(path, cutoff, dry=False):
    """Returns bytes freed (0 when the file is newer than the cutoff or holds nothing to trim)."""
    try:
        with open(path, encoding="utf-8") as f:
            it = json.load(f)
    except Exception:  # noqa
        return 0
    when = str(it.get("collected_at") or "")[:10]
    if not when or when >= cutoff:
        return 0
    freed = 0
    for d in it.get("documents") or []:
        t = d.get("text") or ""
        if len(t) > HEAD_CHARS and not d.get("text_trimmed"):
            freed += len(t.encode("utf-8")) - len(t[:HEAD_CHARS].encode("utf-8"))
            d["text_trimmed"] = {"chars": len(t), "on": dt.date.today().isoformat()}
            d["text"] = t[:HEAD_CHARS]
    if freed and not dry:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(it, f, ensure_ascii=False, indent=1)
    return freed


def main(dry=False, today=None):
    today = today or dt.date.today()
    cutoff = (today - dt.timedelta(days=RETAIN_DAYS)).isoformat()
    n = freed = 0
    for path in sorted(glob.glob(os.path.join(DATA, "filings", "*", "*", "*.json"))):
        b = trim_file(path, cutoff, dry)
        if b:
            n += 1
            freed += b
            if n >= MAX_FILES:
                break
    rec = {"ran": today.isoformat(), "days": RETAIN_DAYS, "cutoff": cutoff, "trimmed": n, "bytes_freed": freed, "dry_run": dry}
    if not dry:
        os.makedirs(os.path.join(DATA, "state"), exist_ok=True)
        with open(os.path.join(DATA, "state", "retention.json"), "w", encoding="utf-8") as f:
            json.dump(rec, f, indent=1)
    print(json.dumps(rec))
    return rec


if __name__ == "__main__":
    main(dry="--dry-run" in sys.argv)
