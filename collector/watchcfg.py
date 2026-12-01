"""The watch list as the collector reads it: config/watchlist.yaml plus every file in config/additions/.

An addition file is a small YAML document with any of
    dockets: {<jurisdiction>: [<docket>, ...]}
    parties: [<name>, ...]
It exists so a docket the Sweep proposes can be put on watch with one small new file (see
.github/workflows/watch-additions.yml) instead of an edit to the main list. Only those two keys are merged;
anything else in an addition file is ignored, and a file that cannot be parsed is skipped and reported.
tracker/watchcfg.py is the same merge for the tracker scripts."""
import glob
import os

import yaml


def merge_additions(cfg, add_dir, log=print):
    for path in sorted(glob.glob(os.path.join(add_dir, "*.y*ml"))):
        try:
            add = yaml.safe_load(open(path, encoding="utf-8")) or {}
            if not isinstance(add, dict):
                raise ValueError("not a mapping")
        except Exception as e:  # noqa
            log(f"watch-list addition {os.path.basename(path)} skipped: {e!r}"[:200])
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
    return cfg


def merge_auto_watch(cfg, path):
    """Dockets the collector put on watch itself (run.auto_watch): {jurisdiction: [{docket, since, why, ...}]}."""
    try:
        import json
        aw = json.load(open(path, encoding="utf-8"))
    except Exception:  # noqa  (absent on a fresh clone)
        return cfg
    dockets = cfg.setdefault("dockets", {})
    for jur, entries in (aw or {}).items():
        have = dockets.setdefault(str(jur), [])
        for e in entries or []:
            n = str((e or {}).get("docket") or "")
            if n and n not in {str(x) for x in have}:
                have.append(n)
                cfg.setdefault("_auto_watched", {}).setdefault(str(jur), []).append(n)
    return cfg


def load(root):
    cfg = yaml.safe_load(open(os.path.join(root, "config", "watchlist.yaml"), encoding="utf-8"))
    cfg = merge_additions(cfg, os.path.join(root, "config", "additions"))
    return merge_auto_watch(cfg, os.path.join(root, "data", "state", "auto_watch.json"))
