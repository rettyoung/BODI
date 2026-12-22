"""Nightly Grid Docket collection run (GitHub Actions).

Writes, all under data/:
  filings/<jur>/<source>/<id>.json   item metadata + extracted full text of each document
  candidates/<date>.jsonl            one line per NEW item this night (no text; points at the filing file)
  health/<date>.json                 per-source status, counts, errors, circuit breakers
  state/collector_state.json         seen ids, per-source watermarks and failure counts

The Monday Sweep reads candidates since its last run, opens the filing files and
classifies them into tracker rows. The collector never classifies and never
writes the row store.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import signal
import sys
import time
import traceback

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import Http, Blocked, DATA, ROOT, extract, load_json, save_json, scrub, sha256, slug, now_utc, today  # noqa
import adapters as A  # noqa

STATE = os.path.join(DATA, "state", "collector_state.json")
DEFAULT_SINCE = "2026-09-15"          # first run overlaps the 2026-09-18 baseline by three days
OVERLAP_DAYS = 3
MAX_DOCS = int(os.environ.get("MAX_DOCS", "160"))
MAX_BYTES = 60 * 1024 * 1024
ADAPTER_BUDGET_S = int(os.environ.get("ADAPTER_BUDGET_S", "420"))
BUDGETS = {"ir_decks": 1200, "watch_pages": 1500, "queues": 900, "openstates": 600, "courtlistener": 600, "legistar": 600, "edgar": 900, "ferc": 600, "la_lpsc": 600, "mo_efis": 600,
           "agendas": 1200, "courts_state": 900, "ercot_large_load": 900, "ferc_forms": 600, "ferc_eqr": 900, "nyiso_icap": 300,
           "nm_prc": 900, "nrc_adams": 300, "studies": 300}
RUN_DEADLINE_S = int(os.environ.get("RUN_DEADLINE_S", str(70 * 60)))   # the job is killed at 90 min; stop well before
BACKFILL_SINCE = os.environ.get("BACKFILL_SINCE") or None   # one-off history pull: candidates go to data/backfill/
if BACKFILL_SINCE:
    BUDGETS.update(openstates=1500, courtlistener=900)      # history pulls page deeper at the APIs' per-minute limits
PRIORITY = re.compile(r"order|tariff|rate schedule|settlement|stipulation|brief|testimony|compliance|agreement|contract|"
                      r"application|petition|complaint|protest|comments|report|notice of hearing|rule|directive|"
                      r"large load|data cent", re.I)
BASELINE_SOURCES = {"watch_pages", "ir_decks", "mirrors"}   # undated lists: first sight = baseline (RSS is dated)
LIST_PREFIXES = ("PAGE:", "RSS:", "IR:", "MIRROR:", "AGENDA:")


class Timeout(Exception):
    pass


def _alarm(signum, frame):
    raise Timeout()


class Ctx:
    def __init__(self, cfg, state, http):
        self.cfg, self.http, self.root_state = cfg, http, state
        self.today = today()
        self.state = {}
        self.since = DEFAULT_SINCE
        self.notes, self.sub = [], {}
        self._pw = self._browser = None
        self.last_status = None   # HTTP status of the last rendered page (None when unknown)

    def log(self, msg):
        msg = scrub(str(msg))
        self.notes.append(msg[:400])
        print("  .", msg, flush=True)

    def record(self, sub_id, status, note=""):
        self.sub[sub_id] = {"status": status, "note": note[:300]}

    def render(self, url, wait_ms=4000):
        if not self.http.allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        if self._browser is None:
            from playwright.sync_api import sync_playwright
            self._pw = sync_playwright().start()
            self._browser = self._pw.chromium.launch()
        hs = self.http._host(url)
        self.http._wait(hs)
        page = self._browser.new_context(user_agent=self.http.session.headers["User-Agent"]).new_page()
        try:
            # a rendered error page still has markup (menus, footers), so the status is kept for the adapter:
            # three investor pages answered 404 for 60 nights and were recorded "ok" (2026-11-30)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            self.last_status = resp.status if resp is not None else None
            try:
                page.wait_for_load_state("networkidle", timeout=20000)
            except Exception:
                pass
            page.wait_for_timeout(wait_ms)
            html = page.content()
        finally:
            page.context.close()
        from common import looks_blocked
        m = looks_blocked(html[:30000])
        if m and len(html) < 80000:
            raise Blocked(f"block page ({m}) at {url}")
        return html

    def close(self):
        try:
            if self._browser:
                self._browser.close()
                self._pw.stop()
        except Exception:
            pass


SUB_OK = {"ok", "refused_known", "no_key", "demo_key"}


def dedupe_batch(items):
    """One item per id within a night's batch. The same link is often listed twice (a watch page that repeats a
    release, an EDGAR full-text hit on a filing the submissions feed also returned); the copy that can be fetched
    wins, so a text-less repeat never displaces the filing itself. Returns (items, repeats dropped)."""
    out, at = [], {}
    for it in items:
        i = at.get(it["id"])
        if i is None:
            at[it["id"]] = len(out)
            out.append(it)
        elif it.get("fetch") and not out[i].get("fetch"):
            out[i] = it
    return out, len(items) - len(out)


def tally_yield(yld, item, docs, by_jur):
    """Count what a filing's documents came to: read with text, blocked, failed. Kept per adapter (rec.doc_yield)
    and per jurisdiction (health.doc_yield), because an adapter whose listing works reports "ok" even when every
    document behind it is refused (Georgia from 2026-11-14)."""
    j = by_jur.setdefault(item.get("jur") or "NA", {"docs": 0, "text": 0, "blocked": 0, "error": 0})
    yld["with_fetch"] += 1
    if (item.get("meta") or {}).get("docs_capped"):
        yld["capped"] += 1
    for d in docs:
        err = str(d.get("error") or "")
        kind = "blocked" if err.startswith("blocked") else "error" if err else "text" if (d.get("text") or "").strip() else None
        yld["docs"] += 1
        j["docs"] += 1
        if kind:
            yld[kind] += 1
            j[kind] += 1


def note_subsources(state, health, name, rec):
    """Sub-sources (one watch page, one investor page, one feed) that failed tonight, with how many nights
    running. Adapter status alone hides them: watch_pages is "ok" while one of its pages is refused."""
    track = state.setdefault("sub_failures", {})
    seen = set()
    for sid, v in (rec.get("subsources") or {}).items():
        key = f"{name}/{sid}"
        seen.add(key)
        if v.get("status") in SUB_OK:
            track.pop(key, None)
            continue
        track[key] = track.get(key, 0) + 1
        health.setdefault("subsource_problems", []).append(
            {"id": key, "status": v.get("status"), "note": (v.get("note") or "")[:200], "nights": track[key]})
    if rec.get("status") == "ok":
        for key in [k for k in track if k.startswith(name + "/") and k not in seen]:
            track.pop(key, None)


def note_doc_yield(state, health, routed=None):
    """Jurisdictions where no document could be read tonight: at least one was refused, or two or more failed,
    and none yielded text. "nights" counts the nights on which documents were tried and none was read (a quiet
    jurisdiction has no documents on most nights, so it is not a count of calendar nights). A jurisdiction in
    `routed` (watchlist.yaml "documents: manual", 2026-12-22) is still counted but tagged "routed": "manual": its
    documents are the manual pass's job, so it is not a collector failure; the Sweep checks the pass read them."""
    track = state.setdefault("yield_failures", {})
    routed = set(routed or ())
    for jur, y in (health.get("doc_yield") or {}).items():
        if y["text"] == 0 and (y["blocked"] >= 1 or y["error"] >= 2):
            track[jur] = track.get(jur, 0) + 1
            p = {"jur": jur, **y, "nights": track[jur]}
            if jur in routed:
                p["routed"] = "manual"
            health.setdefault("doc_yield_problems", []).append(p)
        elif y["text"]:
            track.pop(jur, None)



def salvage(tb, adapter_file_names=("adapters.py", "adapters2.py", "adapters3.py")):
    """What an adapter had gathered when its time budget cut it off: the `items` list of the outermost adapter
    frame in the traceback. Adapters build one list and return it at the end, so before 2026-11-30 a timeout on
    the last docket threw away every docket already read."""
    while tb is not None:
        f = tb.tb_frame
        if os.path.basename(f.f_code.co_filename) in adapter_file_names:
            got = f.f_locals.get("items")
            if isinstance(got, list):
                return [x for x in got if isinstance(x, dict) and x.get("id")]
        tb = tb.tb_next
    return []


AUTO_WATCH = os.path.join(DATA, "state", "auto_watch.json")
AUTO_WATCH_RX = re.compile(r"data ?cent(er|re)|datacenter|large[- ]load|hyperscal|co-?locat", re.I)
AUTO_WATCH_MAX = 40   # per jurisdiction; the oldest drops off (12 until 2026-12-01: one day's FERC large-load
#                       compliance filings filled it and pushed a CAISO docket off the list)


def auto_watch(cfg, item, phits):
    """A docket the collector found by itself (meta.new_docket) that names a watched party, or is about large
    loads on its face, goes on watch from the next run without waiting for a person: data/state/auto_watch.json,
    merged into the watch list by watchcfg. The Sweep still proposes it for the permanent list. Returns the
    reason, or None."""
    meta = item.get("meta") or {}
    jur, num = item.get("jur"), str(item.get("docket") or "")
    if not (meta.get("new_docket") and jur and num) or num in {str(x) for x in (cfg.get("dockets") or {}).get(jur, [])}:
        return None
    m = AUTO_WATCH_RX.search(f"{item.get('title') or ''}")
    why = ("party: " + ", ".join(phits[:3])) if phits else (("subject: " + m.group(0).lower()) if m else None)
    if not why:
        return None
    aw = load_json(AUTO_WATCH, {})
    cur = aw.setdefault(jur, [])
    if not any(str(e.get("docket")) == num for e in cur):
        cur.append({"docket": num, "since": today(), "why": why, "title": (item.get("title") or "")[:200], "id": item.get("id")})
        aw[jur] = cur[-AUTO_WATCH_MAX:]
        save_json(AUTO_WATCH, aw)
    return why


def fetch_docs(http, item, ctx):
    """Download and extract every document an item points at."""
    docs = []
    for spec in item.get("fetch") or []:
        urls = []
        try:
            if "url" in spec:
                urls = [spec["url"]]
            elif "tx_item" in spec:
                urls = A.tx_files(http, *spec["tx_item"])
            elif "ga_document" in spec:
                urls = A.ga_files(http, spec["ga_document"])
            elif "la_document" in spec:
                urls = A.la_files(http, spec["la_document"])
            elif "mo_filing" in spec:
                urls = A.mo_files(http, spec["mo_filing"])
            elif "nm_document" in spec:
                r = A.nm_download(http, spec["nm_document"])
                docs.append(_doc(r.url.split("?")[0] + f"#{spec.get('name') or ''}", r.content, r.headers.get("content-type", ""), spec.get("name")))
                continue
            elif "ercot_api" in spec:
                # ERCOT Public API archive document: needs the signed-in session the adapter opened this run
                hdr = getattr(ctx, "ercot_hdr", None)
                if not hdr:
                    docs.append({"url": spec["ercot_api"], "error": "no ERCOT API session this run"})
                    continue
                r = http.get(spec["ercot_api"], headers=hdr)
                docs.append(_doc(spec["ercot_api"], r.content, r.headers.get("content-type", ""), spec.get("name")))
                continue
            elif "ferc_file" in spec:
                r = A.ferc_download(http, spec["ferc_file"])
                docs.append(_doc(r.url, r.content, r.headers.get("content-type", ""), spec.get("name")))
                continue
        except Blocked as e:
            docs.append({"url": str(spec)[:300], "error": f"blocked: {e}"})
            continue
        except Exception as e:
            docs.append({"url": str(spec)[:300], "error": repr(e)[:300]})
            continue
        if len(urls) > 6:
            # only the first six documents of a filing are read; say so instead of dropping the rest silently
            item.setdefault("meta", {})["docs_capped"] = {"listed": len(urls), "read": 6}
        for u in urls[:6]:
            try:
                r = http.get(u, stream=False)
                if len(r.content) > MAX_BYTES:
                    docs.append({"url": u, "error": f"too large ({len(r.content)} bytes)"})
                    continue
                docs.append(_doc(u, r.content, r.headers.get("content-type", ""), None))
            except Blocked as e:
                docs.append({"url": u, "error": f"blocked: {e}"})
            except Exception as e:
                docs.append({"url": u, "error": repr(e)[:300]})
    return docs


def fetch_one(http, url, name=None):
    """Fetch and extract one document URL again (used by the enrichment retry)."""
    try:
        r = http.get(url, stream=False)
        if len(r.content) > MAX_BYTES:
            return {"url": url, "error": f"too large ({len(r.content)} bytes)"}
        return _doc(url, r.content, r.headers.get("content-type", ""), name)
    except Blocked as e:
        return {"url": url, "error": f"blocked: {e}"}
    except Exception as e:
        return {"url": url, "error": repr(e)[:300]}


def _doc(url, content, ctype, name):
    ex = extract(content, ctype, url)
    return {"url": url, "name": name, "bytes": len(content), "sha256": sha256(content), "ctype": ctype,
            "quality": ex.get("quality"), "ocr": ex.get("ocr", False), "pages": ex.get("pages"),
            "truncated": ex.get("truncated", False), "text": ex.get("text", ""),
            **({"error": ex["error"], "sample": ex.get("sample")} if ex.get("error") else {})}


def keyword_hit(item, docs, kws):
    hay = " ".join([item.get("title") or "", json.dumps(item.get("meta") or {})[:3000]] +
                   [d.get("text", "")[:200000] for d in docs]).lower()
    return sorted({k for k in kws if k.lower() in hay})


def main(only=None):
    import watchcfg
    cfg = watchcfg.load(ROOT)   # config/watchlist.yaml merged with config/additions/*.yaml
    state = load_json(STATE, {"seen": {}, "sources": {}, "baselined": [], "runs": 0})
    state["runs"] = state.get("runs", 0) + 1
    if not BACKFILL_SINCE and not state.get("relist_v1"):
        # One-time: the first run treated every link already on a page/feed as baseline and dropped it, so
        # anything posted between the 2026-09-18 tracker baseline and that run was never offered to the
        # Sweep. Forget those list items once; this run re-lists them into data/backfill/ for triage.
        state["seen"] = {k: v for k, v in state["seen"].items() if not k.startswith(LIST_PREFIXES)}
        state["baselined_keys"], state["bkey_migrated"], state["baselined"] = [], [], []
        state.setdefault("sources", {}).get("rss", {}).pop("last_ok", None)
        state["relist_v1"] = today()
    http = Http(delay=float(os.environ.get("DELAY_S", "3")))
    http.session.headers["User-Agent"] = cfg.get("user_agent") or http.session.headers["User-Agent"]
    run_id = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d-%H%M")
    health = {"backfill_since": BACKFILL_SINCE, "run_id": run_id, "started": now_utc(), "sources": {}, "docs_fetched": 0, "new_items": 0,
              "user_agent": http.session.headers["User-Agent"],
              "trigger": {"event": os.environ.get("TRIGGER_EVENT") or "local", "cron": os.environ.get("TRIGGER_CRON") or None}}
    full_run = not only and not BACKFILL_SINCE
    prev_full = state.get("last_full_run") or {}
    if full_run and prev_full.get("finished"):
        # how long since the last complete nightly collection. Over 30 h means a night was missed (GitHub dropped
        # or badly delayed every trigger); nothing is lost — each adapter re-reads from its last success minus
        # three days — but the Sweep reports it as COLLECTOR_GAP.
        gap = (dt.datetime.now(dt.timezone.utc) -
               dt.datetime.fromisoformat(prev_full["finished"].replace("Z", "+00:00"))).total_seconds() / 3600
        health["hours_since_previous_full_run"] = round(gap, 1)
        health["collector_gap"] = gap > 30
    cand_path = os.path.join(DATA, "backfill" if BACKFILL_SINCE else "candidates", f"{today()}.jsonl")
    os.makedirs(os.path.dirname(cand_path), exist_ok=True)
    os.makedirs(os.path.join(DATA, "backfill"), exist_ok=True)
    kws = cfg.get("keywords", [])
    parties = cfg.get("parties", [])
    docs_budget = MAX_DOCS
    signal.signal(signal.SIGALRM, _alarm)
    run_t0 = time.time()
    # rotate the starting adapter each run so a slow source never starves the same ones behind it
    names = [n for n in A.ADAPTERS if (not only or n in only) and not (BACKFILL_SINCE and n in BASELINE_SOURCES)]
    k = state["runs"] % len(names) if names else 0
    order = names[k:] + names[:k]

    last_state_write = [0.0]

    def checkpoint(final=False):
        state["last_run"] = now_utc()
        health["finished"] = now_utc()
        # the state file is over a megabyte: write it at most once a minute between adapters, and always at the end
        if final or time.time() - last_state_write[0] > 60:
            save_json(STATE, state)
            last_state_write[0] = time.time()
        if BACKFILL_SINCE:   # never masquerade as the nightly health record
            save_json(os.path.join(DATA, "backfill", f"health_{run_id}.json"), health)
            return
        save_json(os.path.join(DATA, "health", f"{today()}.json"), health)
        save_json(os.path.join(DATA, "health", "latest.json"), health)

    for name in order:
        fn = A.ADAPTERS[name]
        left = RUN_DEADLINE_S - (time.time() - run_t0)
        if left < 60:
            health["sources"][name] = {"status": "SKIPPED_RUN_DEADLINE", "note": "run deadline reached; first in line next run"}
            print(name, "SKIPPED (run deadline)", flush=True)
            continue
        sst = state["sources"].setdefault(name, {"consecutive_failures": 0})
        cf = sst.get("consecutive_failures", 0)
        if cf >= 6 and state["runs"] % 4 != 0:
            health["sources"][name] = {"status": "CIRCUIT_OPEN", "consecutive_failures": cf,
                                       "last_error": sst.get("last_error")}
            print(name, "CIRCUIT_OPEN", flush=True)
            continue
        ctx = Ctx(cfg, state, http)
        ctx.state = sst.setdefault("data", {})
        last_ok = sst.get("last_ok")
        ctx.since = (dt.date.fromisoformat(last_ok) - dt.timedelta(days=OVERLAP_DAYS)).isoformat() if last_ok else DEFAULT_SINCE
        if BACKFILL_SINCE:
            ctx.since = BACKFILL_SINCE
        t0 = time.time()
        rec = {"since": ctx.since}
        print(f"{name}: since {ctx.since}", flush=True)
        signal.alarm(int(max(30, min(BUDGETS.get(name, ADAPTER_BUDGET_S), left - 30))))
        partial = None
        try:
            try:
                items = fn(ctx) or []
            except Timeout as te:
                # keep what the adapter had gathered; undated lists are left out because a half-read list would
                # be recorded as its baseline
                items = [] if name in BASELINE_SOURCES else salvage(te.__traceback__)
                if not items:
                    raise
                partial = (f"time budget {BUDGETS.get(name, ADAPTER_BUDGET_S)}s exceeded; "
                           f"the {len(items)} items gathered before the cut were kept")
            signal.alarm(0)
            # Undated lists (pages, feeds, decks, mirrors): the first time a list is seen, its existing
            # links are the baseline, not news. Tracked per list, so adding a page later never floods.
            bkeys = set(state.setdefault("baselined_keys", []))
            migrated = state.setdefault("bkey_migrated", [])
            if name in BASELINE_SOURCES and name in state["baselined"] and name not in migrated:
                # source baselined before per-list keys existed: its current lists are already baselined
                bkeys |= {(it.get("meta") or {}).get("bkey") for it in items} - {None}
                migrated.append(name)

            def is_baseline(it):
                return name in BASELINE_SOURCES and (it.get("meta") or {}).get("bkey", name) not in bkeys
            new = [it for it in items if it["id"] not in state["seen"] or (it.get("meta") or {}).get("refetch")]
            new, repeats = dedupe_batch(new)
            nb = sum(1 for it in new if is_baseline(it))
            rec.update(found=len(items), new=len(new), baselined_now=nb, repeats_dropped=repeats)
            yld = {"with_fetch": 0, "docs": 0, "text": 0, "blocked": 0, "error": 0, "capped": 0}
            baseline = False
            kept = 0
            for it in new:
                state["seen"][it["id"]] = today()
                if is_baseline(it):
                    # not news, but keep a metadata-only record so the Sweep can triage what was already there
                    bl = {k: it.get(k) for k in ("id", "jur", "source", "kind", "title", "url", "entity")}
                    bl.update(baseline=True, keywords=keyword_hit(it, [], kws), run_id=run_id)
                    if bl["keywords"] or it.get("kind") == "deck":
                        with open(os.path.join(DATA, "backfill", f"baseline_links_{today()}.jsonl"), "a") as f:
                            f.write(scrub(json.dumps(bl, ensure_ascii=False, default=str)) + "\n")
                    continue
                docs = []
                worth = (not BACKFILL_SINCE or PRIORITY.search(it.get("title") or "")
                         or it.get("kind") in ("deck", "8-K", "10-Q", "10-K", "report")
                         or (it.get("meta") or {}).get("postprocess")          # e.g. ERCOT status tables
                         or re.search(r"\bcomment from\b", it.get("title") or "", re.I))
                if docs_budget > 0 and it.get("fetch") and worth:
                    docs = fetch_docs(http, it, ctx)
                    docs_budget -= len(docs)
                    health["docs_fetched"] += len(docs)
                    tally_yield(yld, it, docs, health.setdefault("doc_yield", {}))
                pp = (it.get("meta") or {}).get("postprocess")
                if pp and docs:
                    try:
                        A.POSTPROCESS[pp](it, docs)
                    except Exception as e:
                        ctx.log(f"postprocess {pp} {it['id']}: {e!r}"[:200])
                if docs and re.fullmatch(r"\W*\d{1,7}\W*", it.get("title") or ""):
                    # a listing that names its filings by item number only (Missouri EFIS: "459"): the document's
                    # own opening lines become the title, so the Sweep can tell an order from an exhibit
                    lead = re.sub(r"\s+", " ", (docs[0].get("text") or "")[:400]).strip()
                    lead = re.sub(r"^FILED .{0,40}?Missouri Public Service Commission\s*", "", lead)
                    if lead:
                        it["title"] = f"{it['title'].strip()} — {lead[:220]}"
                hits = keyword_hit(it, docs, kws)
                # whole-word party match on title, filer and the first document's cover page
                from backfill_text import _hits as _party_hits
                phits = _party_hits(f"{it.get('title') or ''} {it.get('entity') or ''} "
                                    f"{(docs[0].get('text') or '')[:3000] if docs else ''}", parties) if parties else []
                if not BACKFILL_SINCE:
                    why = auto_watch(cfg, it, phits)
                    if why:
                        it.setdefault("meta", {})["auto_watched"] = why
                        health.setdefault("auto_watched", []).append(
                            {"jur": it.get("jur"), "docket": it.get("docket"), "why": why, "title": (it.get("title") or "")[:160]})
                if (it.get("meta") or {}).get("keyword_filter") and not hits:
                    continue  # news/mirror link with nothing on-beat
                tf = (it.get("meta") or {}).get("text_filter")
                if tf:
                    # source-specific beat filter (agendas, court lists, company newsrooms): the general keyword
                    # list is too loose there ("emergency" is on every county agenda), so the item is kept only
                    # if its title, summary or document text matches this source's own pattern
                    hay = " ".join([it.get("title") or "", str((it.get("meta") or {}).get("summary") or "")] +
                                   [d.get("text", "")[:300000] for d in docs])
                    m_tf = re.search(tf, hay, re.I)
                    if not m_tf:
                        continue
                    it.setdefault("meta", {})["text_filter_match"] = hay[max(0, m_tf.start() - 300): m_tf.end() + 300]
                fpath = os.path.join("data", "filings", slug(it.get("jur") or "NA", 12), slug(name, 30),
                                     slug(it["id"], 120) + ".json")
                if not docs and os.path.exists(os.path.join(ROOT, fpath)):
                    # never replace a filing that holds text with a text-less copy of the same id (2026-11-09:
                    # EDGAR full-text hits share the SEC:<accession> id and had wiped the Evergy Q3 8-K and 10-Q
                    # and the Southern Q3 10-Q)
                    try:
                        with open(os.path.join(ROOT, fpath), encoding="utf-8") as fh:
                            if json.load(fh).get("documents"):
                                continue
                    except Exception:
                        pass
                kept += 1
                save_json(os.path.join(ROOT, fpath), {**it, "collected_at": now_utc(), "run_id": run_id,
                                                      "keywords": hits, "party_hits": phits, "documents": docs})
                line = {k: it.get(k) for k in ("id", "jur", "source", "kind", "docket", "title", "filed", "url", "entity")}
                line.update(filing=fpath, keywords=hits, party_hits=phits, run_id=run_id,
                            docs=[{"url": d.get("url"), "quality": d.get("quality"), "ocr": d.get("ocr"),
                                   "chars": len(d.get("text") or ""), "error": d.get("error")} for d in docs],
                            meta={k: v for k, v in (it.get("meta") or {}).items() if k not in ("raw",)})
                with open(cand_path, "a") as f:
                    f.write(scrub(json.dumps(line, ensure_ascii=False, default=str)) + "\n")
            if name in BASELINE_SOURCES:
                seen_keys = {(it.get("meta") or {}).get("bkey", name) for it in items}
                state["baselined_keys"] = sorted(bkeys | seen_keys)
                if name not in state["baselined"]:
                    state["baselined"].append(name)
            rec.update(kept=kept, status="ok", subsources=ctx.sub, notes=ctx.notes[-20:], doc_yield=yld)
            health["new_items"] += kept
            if partial:
                # the read-from date does not advance, so the next run reads the same window again
                rec.update(status="PARTIAL", error=partial, salvaged=len(items))
                sst["consecutive_failures"] = cf + 1
                sst["last_error"] = "timeout"
            else:
                sst.update(consecutive_failures=0, last_error=None, **({} if BACKFILL_SINCE else {"last_ok": today()}))
        except Blocked as e:
            signal.alarm(0)
            rec.update(status="ACCESS_REGRESSION", error=str(e)[:300], subsources=ctx.sub)
            sst["consecutive_failures"] = cf + 1
            sst["last_error"] = str(e)[:300]
        except Timeout:
            rec.update(status="PARTIAL", error=f"time budget {BUDGETS.get(name, ADAPTER_BUDGET_S)}s exceeded", subsources=ctx.sub)
            sst["consecutive_failures"] = cf + 1
            sst["last_error"] = "timeout"
        except Exception as e:
            signal.alarm(0)
            rec.update(status="ERROR", error=repr(e)[:300], trace=traceback.format_exc()[-1200:], subsources=ctx.sub)
            sst["consecutive_failures"] = cf + 1
            sst["last_error"] = repr(e)[:300]
        finally:
            ctx.close()
        rec["seconds"] = round(time.time() - t0, 1)
        rec["consecutive_failures"] = sst.get("consecutive_failures", 0)
        health["sources"][name] = rec
        note_subsources(state, health, name, rec)
        checkpoint()
        print(scrub(f"  -> {rec.get('status')} found={rec.get('found')} new={rec.get('new')} kept={rec.get('kept')} {rec.get('error', '')}"), flush=True)

    # spare time: enrich the docket-history backfill with document text (see backfill_text.py)
    left = RUN_DEADLINE_S - (time.time() - run_t0) - 120
    if not BACKFILL_SINCE and left > 300:
        import backfill_text
        signal.alarm(int(left) + 60)
        try:
            health["backfill_text"] = backfill_text.enrich(http, cfg, state, fetch_docs, keyword_hit,
                                                           lambda: Ctx(cfg, state, http), left,
                                                           int(os.environ.get("BF_DOCS", "400")), fetch_one=fetch_one)
        except Timeout:
            health["backfill_text"] = {"status": "PARTIAL", "error": "time budget exceeded"}
        except Exception as e:
            health["backfill_text"] = {"status": "ERROR", "error": repr(e)[:300]}
        finally:
            signal.alarm(0)
        print("backfill_text", health["backfill_text"], flush=True)
        checkpoint()

    # prune seen ids older than 400 days
    cutoff = (dt.date.today() - dt.timedelta(days=400)).isoformat()
    state["seen"] = {k: v for k, v in state["seen"].items() if v >= cutoff}
    health["http_hosts"] = {h: {"robots": str(s.robots_status), "note": s.robots_note} for h, s in http.hosts.items()}
    health["seconds"] = round(time.time() - run_t0)
    if full_run:
        # read by the workflow's guard step: a later trigger the same night skips when this is recent
        state["last_full_run"] = {"run_id": run_id, "started": health["started"], "finished": now_utc(),
                                  **health["trigger"]}
    checkpoint()
    if full_run:
        note_doc_yield(state, health, routed={j for j, c in (cfg.get("jurisdictions") or {}).items()
                                              if (c or {}).get("documents") == "manual"})
    checkpoint(final=True)
    bad = [k for k, v in health["sources"].items() if v.get("status") not in ("ok",)]
    print("DONE new_items", health["new_items"], "docs", health["docs_fetched"], "problem sources:", bad)


if __name__ == "__main__":
    main(set(sys.argv[1:]) or None)
