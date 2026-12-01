"""The watch list as the tracker scripts read it (2026-11-30).

Which file. The watch list is data, not code, so a scheduled run may read the copy in its clone of the repo.
Until now shortlist.py, ir_ledger.py and build_console.py read only the copy packaged with the plugin, so a
docket added to the repo reached the nightly collector at once and the Sweep's scoring only after the plugin was
rebuilt and uploaded. The order is now:
    1. the BODI_WATCHLIST environment variable, when set;
    2. <data>/../config/watchlist.yaml, when the script was given --data <clone>/data and that file exists;
    3. ../BODI/config/watchlist.yaml, when the scripts run from a scheduled run's bodi_run/ folder;
    4. the copy beside these scripts (the plugin's, or the repo's own when run from the repo).
Files in the same folder's additions/ directory are merged in (dockets and parties; see collector/watchcfg.py).
"""
import glob
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def path(data=None):
    env = os.environ.get("BODI_WATCHLIST")
    if env and os.path.exists(env):
        return env
    if data:
        p = os.path.join(os.path.dirname(os.path.abspath(data)), "config", "watchlist.yaml")
        if os.path.exists(p):
            return p
    sib = os.path.join(os.path.dirname(ROOT), "BODI", "config", "watchlist.yaml")
    if os.path.basename(ROOT) == "bodi_run" and os.path.exists(sib):
        return sib   # a scheduled run: bodi_run/ (packaged scripts) beside its clone BODI/
    return os.path.join(ROOT, "config", "watchlist.yaml")


def load(data=None):
    import yaml
    p = path(data)
    cfg = yaml.safe_load(open(p, encoding="utf-8")) or {}
    for f in sorted(glob.glob(os.path.join(os.path.dirname(p), "additions", "*.y*ml"))):
        try:
            add = yaml.safe_load(open(f, encoding="utf-8")) or {}
        except Exception:  # noqa
            continue
        if not isinstance(add, dict):
            continue
        dockets = cfg.setdefault("dockets", {})
        for jur, nums in (add.get("dockets") or {}).items():
            have = dockets.setdefault(str(jur), [])
            for n in nums if isinstance(nums, list) else [nums]:
                if str(n) not in {str(x) for x in have}:
                    have.append(str(n))
        parties = cfg.setdefault("parties", [])
        for name in add.get("parties") or []:
            if str(name) not in parties:
                parties.append(str(name))
    # dockets the collector put on watch itself (collector/run.py auto_watch): <clone>/data/state/auto_watch.json
    try:
        import json
        aw = json.load(open(os.path.join(os.path.dirname(os.path.dirname(p)), "data", "state", "auto_watch.json"),
                            encoding="utf-8"))
    except Exception:  # noqa
        aw = {}
    for jur, entries in (aw or {}).items():
        have = cfg.setdefault("dockets", {}).setdefault(str(jur), [])
        for e in entries or []:
            n = str((e or {}).get("docket") or "")
            if n and n not in {str(x) for x in have}:
                have.append(n)
                cfg.setdefault("_auto_watched", {}).setdefault(str(jur), []).append(n)
    cfg["_path"] = p
    return cfg
