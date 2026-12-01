"""Source adapters. Each adapter is a function(ctx) -> list[Item].

An Item is a dict with:
  id        stable native identifier (dedupe key), e.g. "FERC:20261001-5390"
  jur       jurisdiction code (watchlist vocabulary)
  source    adapter id
  docket    docket / control / case number or None
  title     description as published
  filed     YYYY-MM-DD or None
  url       human-readable landing URL (cited in the tracker)
  fetch     list of document URLs to download and extract (optional)
  entity    filer / company as published (optional)
  kind      filing | order | notice | disclosure | news | agenda | minutes | deck | rule | keyword_hit
  meta      dict of extra fields (optional)

ctx provides: http (common.Http), cfg (watchlist), since (YYYY-MM-DD), today,
state (per-source dict), browser() (lazy Playwright), log(msg).
Adapters NEVER evade a block: a common.Blocked propagates and is recorded.
"""
from __future__ import annotations

import datetime as dt
import json
import time
import re
from urllib.parse import urljoin, quote

import os
from common import Blocked, ROOT, html_text, pdf_page1_text, slug

FMT = "%Y-%m-%d"


def _d(s):
    """Normalise many date shapes to YYYY-MM-DD (or None)."""
    if not s:
        return None
    s = str(s).strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return m.group(0)
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.match(r"/Date\((\d+)\)/", s)
    if m:
        return dt.datetime.utcfromtimestamp(int(m.group(1)) / 1000).strftime(FMT)
    for f in ("%B %d, %Y", "%b %d, %Y", "%A, %B %d, %Y", "%d %B %Y"):
        try:
            return dt.datetime.strptime(s, f).strftime(FMT)
        except ValueError:
            pass
    return None


def _after(d, since):
    return d is None or d >= since


# =========================================================================== FERC
FERC_API = "https://elibrary.ferc.gov/eLibraryWebAPI/api/"


_FERC_HYDRO = re.compile(r"^(P|DI|UL)-?\d", re.I)            # hydropower licences and jurisdiction rulings
_FERC_GAS = re.compile(r"^(CP|PF|RP|IS|OR|GT|ST|TA|CI|PR)\d", re.I)  # pipeline certificates, rates and oil


def _ferc_off_beat(dockets, query):
    """A keyword hit is dropped when every docket it carries is off the electric beat. Hydropower filings use
    "large loads" for structural loading (half of all keyword hits in Oct-Nov 2026). Gas dockets are kept
    when the hit was on "data center" (a pipeline built to serve one is on the beat) and dropped otherwise.
    Watched dockets are never filtered."""
    if not dockets:
        return False
    if all(_FERC_HYDRO.match(d or "") for d in dockets):
        return True
    return "data center" not in query and all(_FERC_HYDRO.match(d or "") or _FERC_GAS.match(d or "") for d in dockets)


def ferc(ctx):
    """Watched dockets via the eLibrary search API (filings with file IDs), plus
    a keyword search across all dockets for new large-load matters."""
    http, items, since = ctx.http, [], ctx.since
    end = ctx.today

    def search_page(docket=None, text="*", page=0):
        body = {"searchText": text, "searchFullText": True, "searchDescription": True,
                "dateSearches": [{"dateType": "filed_date", "startDate": since, "endDate": end}],
                "availability": None, "affiliations": [], "categories": [], "libraries": [],
                "accessionNumber": None, "eFiling": False,
                "docketSearches": [{"docketNumber": docket, "subDocketNumbers": []}] if docket else [],
                "resultsPerPage": 100, "curPage": page, "classTypes": [], "sortBy": "", "groupBy": "NONE",
                "idolResultID": "", "allDates": False}
        r = http.post(FERC_API + "Search/AdvancedSearch", json=body,
                      headers={"Content-Type": "application/json", "Accept": "application/json"})
        return r.json().get("searchHits", [])

    def search(docket=None, text="*"):
        # the API returns 100 hits a page; a catch-up over several weeks (after a refusal lifts) needs more than
        # one. Stops on a short page, on a page that repeats the one before, or after five pages.
        hits, known = [], set()
        for page in range(5):
            got = search_page(docket, text, page)
            fresh = [h for h in got if (h.get("acesssionNumber") or h.get("accessionNumber")) not in known]
            hits += fresh
            known |= {h.get("acesssionNumber") or h.get("accessionNumber") for h in fresh}
            if len(got) < 100 or not fresh:
                break
        else:
            ctx.log(f"ferc search {docket or text}: more than 500 hits since {since}; later pages not read")
        return hits

    def to_item(h, why):
        acc = h.get("acesssionNumber") or h.get("accessionNumber")
        files = [t for t in (h.get("transmittals") or []) if (t.get("fileType") or "").upper() in ("PDF", "DOCX", "XLSX", "TXT", "HTML", "ZIP")]
        return {"id": f"FERC:{acc}", "jur": "FERC", "source": "ferc", "kind": "filing",
                "docket": ",".join(sorted({d.split("-0")[0] if re.match(r".*-\d{3}$", d) else d for d in h.get("docketNumbers", [])}))[:400],
                "title": h.get("description"), "filed": _d(h.get("filedDate")),
                "url": f"https://elibrary.ferc.gov/eLibrary/filelist?accession_num={acc}",
                "entity": "; ".join(a.get("affiliation", "") for a in (h.get("affiliations") or []) if a.get("afType") == "AUTHOR")[:300],
                "fetch": [{"ferc_file": f["fileId"], "name": f.get("fileName"), "type": f.get("fileType")} for f in files[:4]],
                "meta": {"category": h.get("category"), "class": h.get("classTypes"), "why": why,
                         "issued": _d(h.get("issuedDate")),
                         **({"docs_capped": {"listed": len(files), "read": 4}} if len(files) > 4 else {})}}

    seen = set()
    for d in ctx.cfg["dockets"].get("FERC", []):
        for h in search(docket=d):
            it = to_item(h, f"watched docket {d}")
            if it["id"] not in seen:
                seen.add(it["id"])
                items.append(it)
    for q in ['"large load"', '"data center"', '"co-location" OR "co-located load"', '"large loads"']:
        for h in search(text=q):
            if _ferc_off_beat(h.get("docketNumbers") or [], q):
                continue
            it = to_item(h, f"keyword {q}")
            it["kind"] = "keyword_hit"
            if it["id"] not in seen:
                seen.add(it["id"])
                items.append(it)
    return items


def ferc_download(http, file_id):
    """eLibrary file download (route observed 2026-10-02): POST File/DownloadP8File."""
    body = {"FileType": "", "accession": "", "fileid": 0, "FileIDAll": "", "fileidLst": [str(file_id).lower()],
            "Islegacy": False}
    r = http.post(FERC_API + "File/DownloadP8File", json=body,
                  headers={"Content-Type": "application/json", "Accept": "application/octet-stream, application/pdf, */*"})
    if not r.content or (r.content[:4] != b"%PDF" and r.content[:2] != b"PK" and b"<html" in r.content[:200].lower()):
        raise RuntimeError(f"FERC DownloadP8File returned {r.headers.get('content-type')} ({len(r.content)} bytes)")
    return r


# =========================================================================== Federal Register
def federal_register(ctx):
    http, items, fr = ctx.http, [], ctx.cfg.get("federal_register", {})
    base = "https://www.federalregister.gov/api/v1/documents.json"
    for term in fr.get("terms", []):
        params = [("per_page", "100"), ("order", "newest"),
                  ("conditions[publication_date][gte]", ctx.since), ("conditions[term]", f'"{term}"')]
        params += [("conditions[agencies][]", a) for a in fr.get("agencies", [])]
        for f in ("document_number", "title", "type", "abstract", "html_url", "pdf_url", "raw_text_url",
                  "publication_date", "agencies", "docket_ids", "action", "comments_close_on", "effective_on"):
            params.append(("fields[]", f))
        r = http.get(base, params=params)
        for d in r.json().get("results", []):
            ags = [a.get("slug") or a.get("name") for a in d.get("agencies", [])]
            jur = "FERC" if any("energy-regulatory" in (a or "") for a in ags) else "US-Federal"
            items.append({"id": f"FR:{d['document_number']}", "jur": jur, "source": "federal_register",
                          "kind": "rule" if d.get("type") in ("Rule", "Proposed Rule") else "notice",
                          "docket": ",".join(d.get("docket_ids") or [])[:300], "title": d.get("title"),
                          "filed": d.get("publication_date"), "url": d.get("html_url"),
                          "entity": ", ".join(filter(None, ags)),
                          "fetch": [{"url": d["raw_text_url"]}] if d.get("raw_text_url") else [],
                          "meta": {"type": d.get("type"), "action": d.get("action"), "abstract": d.get("abstract"),
                                   "comments_close_on": d.get("comments_close_on"), "effective_on": d.get("effective_on"),
                                   "term": term}})
    try:
        items += ferc_combined_notices(ctx, fr)
    except Blocked:
        raise
    except Exception as e:  # noqa  (never fails the Federal Register read)
        ctx.record("ferc_combined_notices", "error", repr(e)[:200])
    return items


FERC_NOTICE_CATCHUP_FROM = "2026-11-09"


def today_iso():
    return dt.date.today().isoformat()


FERC_NOTICE_RX = re.compile(r"data ?cent(?:er|re)|large[- ]load|co-?locat|hyperscal|behind[- ]the[- ]meter|"
                            r"load interconnection|interconnection of (?:new |large )?loads?|"
                            r"network (?:integration )?service agreement.{0,60}\bload\b", re.I)
_FERC_ROUTINE = re.compile(r"change in status|market[- ]based rate|triennial|category [12] seller|notice of succession|"
                           r"cancellation of (?:mbr|market)|baseline e?tariff", re.I)
_FERC_ENTRY = re.compile(r"Docket Numbers?:\s*(?P<dockets>.*?)\s*Applicants?:\s*(?P<applicants>.*?)\s*Description:\s*(?P<desc>.*?)\s*"
                         r"Filed Date:\s*(?P<filed>[\d/]+)\.?\s*Accession Numbers?:\s*(?P<acc>\d{8}-\d{4})\.?"
                         r"(?:\s*Comments? (?:Date|Due):\s*(?P<comment>.*?\d{1,2}/\d{1,2}/\d{2,4}))?", re.S | re.I)


def parse_combined_notice(text):
    """Entries of a FERC "Combined Notice of Filings" as the Federal Register prints it: one block per filing with
    Docket Numbers, Applicants, Description, Filed Date, Accession Number and Comment Date."""
    out = []
    text = re.sub(r"\[\[Page \d+\]\]", " ", text or "")     # the Federal Register's page markers fall mid-entry
    for m in _FERC_ENTRY.finditer(re.sub(r"[ \t]*\n[ \t]*", " ", text)):
        g = {k: re.sub(r"\s+", " ", v or "").strip(" .") for k, v in m.groupdict().items()}
        dockets = sorted({re.sub(r"-\d{3}$", "", d) for d in re.findall(r"[A-Z]{2,3}\d{2}-\d+(?:-\d{3})?", g["dockets"])})
        try:
            mm, dd, yy = g["filed"].split("/")
            filed = f"{2000 + int(yy) if int(yy) < 100 else int(yy):04d}-{int(mm):02d}-{int(dd):02d}"
        except Exception:  # noqa
            filed = None
        out.append({"dockets": dockets, "applicants": g["applicants"], "description": g["desc"], "filed": filed,
                    "accession": g["acc"], "comment": g.get("comment") or None})
    return out


def ferc_combined_notices(ctx, fr):
    """FERC filings without eLibrary (2026-12-01). eLibrary and www.ferc.gov have refused the collector since
    12 Nov 2026 and no change is expected. FERC publishes every electric filing it receives in its daily
    "Combined Notice of Filings", and the Federal Register carries those notices in full a few days later, with
    each filing's dockets, applicants, description, date and accession number. An entry is kept when it is in a
    watched docket, names a watched party, or is about large loads on its face. The filing's own text is not
    here: the item carries the notice entry, and the Sweep asks the manual pass for the document by accession
    number. Ids are the ferc adapter's (FERC:<accession>), so nothing is doubled if eLibrary opens again."""
    http, items = ctx.http, []
    watched = {str(d).upper() for d in ctx.cfg["dockets"].get("FERC", [])}
    parties = [p for p in (ctx.cfg.get("parties") or []) if isinstance(p, str) and len(p) > 3]
    party_rx = re.compile(r"\b(" + "|".join(re.escape(p) for p in parties) + r")\b", re.I) if parties else None
    # One catch-up (2026-12-01): eLibrary has refused since 12 Nov 2026, so the first run of this route reads the
    # notices back to 9 Nov; after that the usual window applies. The flag lives in the adapter's own state.
    st = ctx.state if isinstance(getattr(ctx, "state", None), dict) else {}
    caught_up = bool(st.get("combined_notices_caught_up"))
    since = ctx.since if caught_up else min(ctx.since, FERC_NOTICE_CATCHUP_FROM)
    r = http.get("https://www.federalregister.gov/api/v1/documents.json", params=[
        ("per_page", "100"), ("order", "newest"), ("conditions[publication_date][gte]", since),
        ("conditions[term]", '"Combined Notice of Filings"'),
        ("conditions[agencies][]", "federal-energy-regulatory-commission"),
        ("fields[]", "document_number"), ("fields[]", "title"), ("fields[]", "html_url"),
        ("fields[]", "raw_text_url"), ("fields[]", "publication_date")])
    notices = [d for d in r.json().get("results", []) if "combined notice" in (d.get("title") or "").lower()]
    seen, entries, kept = set(), 0, 0
    failed = 0
    for d in notices[:(40 if caught_up else 80)]:
        if not d.get("raw_text_url"):
            continue
        try:
            text = http.get(d["raw_text_url"]).text
        except Blocked:
            raise
        except Exception as e:  # noqa
            failed += 1
            ctx.log(f"combined notice {d.get('document_number')}: {e!r}"[:200])
            continue
        for e in parse_combined_notice(text):
            entries += 1
            hay = f"{e['applicants']} {e['description']}"
            in_watched = [x for x in e["dockets"] if x.upper() in watched]
            party = party_rx.search(hay) if party_rx else None
            subject = FERC_NOTICE_RX.search(hay)
            electric = any(re.match(r"(ER|EL|EC|ES|RM|AD|TX|RR|QM|EG)\d", x) for x in e["dockets"])
            if e["accession"] in seen or not (in_watched or ((party or subject) and electric)):
                continue
            if party and not in_watched and not subject and _FERC_ROUTINE.search(e["description"]):
                continue   # a watched company's power-marketing affiliate keeping its market-rate authority current
            seen.add(e["accession"])
            kept += 1
            why = (f"watched docket {in_watched[0]}" if in_watched else
                   f"party {party.group(1)}" if party else f"subject {subject.group(0).lower()}")
            items.append({"id": f"FERC:{e['accession']}", "jur": "FERC", "source": "federal_register",
                          "kind": "filing" if in_watched else "keyword_hit", "docket": ",".join(e["dockets"])[:400],
                          "title": f"{e['applicants']}: {e['description']}"[:500], "filed": e["filed"],
                          "url": f"https://elibrary.ferc.gov/eLibrary/filelist?accession_num={e['accession']}",
                          "entity": e["applicants"][:300], "fetch": [],
                          "meta": {"why": why, "via": "combined notice of filings", "notice": d.get("document_number"),
                                   "notice_url": d.get("html_url"), "notice_published": d.get("publication_date"),
                                   "comment_date": e["comment"], "accession": e["accession"],
                                   "summary": f"{e['applicants']}. {e['description']}"[:900],
                                   **({} if in_watched else {"new_docket": True})}})
    if not caught_up and notices and entries and not failed:
        st["combined_notices_caught_up"] = today_iso()
    ctx.record("ferc_combined_notices", "ok" if notices and entries else "suspect_zero",
               f"{len(notices)} notices since {since}, {entries} filings listed, {kept} kept"
               + ("" if caught_up else " (catch-up run)"))
    return items


# =========================================================================== EDGAR
def edgar(ctx):
    http, items, ecfg = ctx.http, [], ctx.cfg["edgar"]
    st = ctx.state
    if "ciks" not in st or st.get("ciks_date", "") < ctx.today[:7]:
        tick = http.get("https://www.sec.gov/files/company_tickers.json").json()
        st["ciks"] = {v["ticker"].upper(): str(v["cik_str"]).zfill(10) for v in tick.values()}
        st["ciks_date"] = ctx.today[:7]
    names = {**ecfg.get("utilities", {}), **ecfg.get("market_participants", {})}
    forms = set(ecfg["forms"])
    want_items = set(ecfg.get("eight_k_items", []))
    # Self-heal (2026-11-09): a tracked filing from the last REFETCH_DAYS whose stored copy has no text (wiped by a
    # text-less full-text hit with the same id before run.py refused such overwrites) is collected again.
    refetch_from = (dt.date.fromisoformat(ctx.today[:10]) - dt.timedelta(days=75)).isoformat()

    def textless(acc):
        p = os.path.join(ROOT, "data", "filings", "CORP", "edgar", slug(f"SEC:{acc}", 120) + ".json")
        if not os.path.exists(p):
            return False
        try:
            with open(p, encoding="utf-8") as fh:
                return not json.load(fh).get("documents")
        except Exception:
            return False
    for name, tk in names.items():
        cik = tk if str(tk).isdigit() else st["ciks"].get(str(tk).upper())
        if not cik:
            ctx.log(f"edgar: no CIK for {name} ({tk})")
            continue
        cik = str(cik).zfill(10)
        sub = http.get(f"https://data.sec.gov/submissions/CIK{cik}.json").json()
        rec = sub.get("filings", {}).get("recent", {})
        is_mp = name in ecfg.get("market_participants", {})
        for i, form in enumerate(rec.get("form", [])):
            fdate = rec["filingDate"][i]
            if form not in forms:
                continue
            refetch = fdate < ctx.since
            if refetch and (fdate < refetch_from or not textless(rec["accessionNumber"][i])):
                continue
            itm = set((rec.get("items", [""] * 999)[i] or "").split(","))
            if form in ("8-K", "6-K") and want_items and not (itm & want_items) and form == "8-K":
                continue
            if is_mp and form in ("10-Q", "10-K"):
                continue  # market participants: 8-K only (earnings, deals); periodic reports are too broad
            acc = rec["accessionNumber"][i]
            nodash = acc.replace("-", "")
            idx_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{nodash}/"
            fetch = [{"url": idx_url + rec["primaryDocument"][i]}]
            try:
                idx = http.get(idx_url + "index.json").json()
                for f in idx.get("directory", {}).get("item", []):
                    n = f.get("name", "")
                    if re.search(r"(ex-?99|ex99|exhibit99|press|presentation|slides).*\.(htm|html|pdf|txt)$", n, re.I):
                        fetch.append({"url": idx_url + n})
            except Exception as e:
                ctx.log(f"edgar index {acc}: {e!r}")
            items.append({"id": f"SEC:{acc}", "jur": "CORP", "source": "edgar", "kind": "disclosure",
                          "docket": None, "title": f"{name} {form} {rec.get('primaryDocDescription', [''] * 999)[i] or ''} items {','.join(sorted(itm - {''}))}".strip(),
                          "filed": fdate, "url": idx_url, "entity": name, "fetch": fetch[:5],
                          "meta": {"form": form, "items": sorted(itm - {""}), "cik": cik, "market_participant": is_mp,
                                   **({"refetch": True} if refetch else {})}})
    # full-text search across all filers for the beat (hits on filings already collected above are skipped: they
    # carry the same SEC:<accession> id and no documents)
    have = {x["id"] for x in items}
    for q in ecfg.get("full_text_queries", []):
        try:
            r = http.get("https://efts.sec.gov/LATEST/search-index", params={"q": q, "dateRange": "custom",
                         "startdt": ctx.since, "enddt": ctx.today, "forms": "8-K,10-Q,10-K"})
            all_hits = r.json().get("hits", {}).get("hits", [])
            if len(all_hits) > 40:
                ctx.record("full_text:" + q, "ok", f"{len(all_hits)} hits on the first page; the first 40 were read")
            for h in all_hits[:40]:
                s = h.get("_source", {})
                acc, _, fname = (h.get("_id") or "").partition(":")
                if not acc or f"SEC:{acc}" in have:
                    continue
                have.add(f"SEC:{acc}")
                folder = f"https://www.sec.gov/Archives/edgar/data/{int((s.get('ciks') or ['0'])[0])}/{acc.replace('-', '')}/"
                # the hit names the document that matched (accession:filename), so that document is read; before
                # 2026-11-30 the item pointed at the filing folder and carried no text
                items.append({"id": f"SEC:{acc}", "jur": "CORP", "source": "edgar_fts", "kind": "keyword_hit",
                              "docket": None, "title": f"{', '.join(s.get('display_names', [])[:2])} {s.get('form')} — full-text hit {q}",
                              "filed": s.get("file_date"), "url": folder + fname if fname else folder,
                              "entity": ", ".join(s.get("display_names", [])[:2]),
                              "fetch": [{"url": folder + fname}] if re.search(r"\.(htm|html|txt|pdf)$", fname, re.I) else [],
                              "meta": {"query": q, "form": s.get("form")}})
        except Exception as e:
            ctx.log(f"edgar fts {q}: {e!r}")
    return items


# =========================================================================== Arizona
def az_acc(ctx):
    http, items = ctx.http, []
    api = "https://efiling.azcc.gov/api/edocket/"
    for d in ctx.cfg["dockets"].get("AZ", []):
        body = {"companyID": None, "docketID": None, "yearMatter": None, "docketTypeID": None, "documentID": None,
                "caseTypeID": None, "docketStatusID": None, "docketNumber": d, "searchAsString": None,
                "descriptionContains": None, "docketDateSearchFrom": None, "docketDateSearchTo": None,
                "currentPageIndex": 0, "rowsPerPage": 500, "rowsToSkip": 0}
        res = http.post(api + "searchByDocketDetailRequest", json=body).json().get("searchResult", [])
        if not res:
            ctx.log(f"az: docket {d} not found")
            continue
        did = res[0]["docketID"]
        docs = None
        # docket/{id} is the documented route (returns documents with imageNumber). The others are
        # guesses; an unknown route returns the SPA shell, which can carry a CAPTCHA widget, so a
        # "block page" on a guessed route means "no such route", not a refusal.
        routes = ["docket/{did}", "GetDocketDocuments/{did}", "docketDocuments/{did}", "docket/{did}/documents"]
        j = None
        pref = ctx.state.get("az_docs_route")
        if pref in routes:
            routes.remove(pref); routes.insert(0, pref)
        for route in routes:
            try:
                j = http.get(api + route.format(did=did), retries=0).json()
            except Blocked:
                if route == "docket/{did}":
                    raise
                continue
            except Exception:
                continue
            docs = j if isinstance(j, list) else (j.get("documents") or j.get("docketDocuments")
                                                  or (j.get("data") or {}).get("documents") if isinstance(j, dict) else None)
            if docs:
                ctx.state["az_docs_route"] = route
                break
        if not docs:
            ctx.log(f"az: no document list for {d} (docketID {did}); keys seen: {list(j)[:12] if isinstance(j, dict) else type(j).__name__}")
            ctx.record(f"AZ {d}", "error", "document list route not resolved")
        for doc in docs or []:
            filed = _d(doc.get("docketDate") or doc.get("filedDate") or doc.get("documentDate"))
            if not _after(filed, ctx.since):
                continue
            img = doc.get("imageNumber") or doc.get("barcode")
            ttl = doc.get("description") or doc.get("documentDescription") or ""
            if re.match(r"\s*consumer comment", ttl, re.I):
                continue   # public comment letters: hundreds per rate case, never a tracker event
            items.append({"id": f"AZ:{doc.get('documentID') or img}", "jur": "AZ", "source": "az_acc", "kind": "filing",
                          "docket": d, "title": doc.get("description") or doc.get("documentDescription"),
                          "filed": filed, "url": f"https://edocket.azcc.gov/search/docket-search/item-detail/{did}",
                          "entity": doc.get("filedBy") or doc.get("companyName"),
                          "fetch": [{"url": f"https://images.edocket.azcc.gov/docketpdf/{img}.pdf"}] if img else [],
                          "meta": {"docketID": did}})
    # new AZ dockets opened in the window (electric), for discovery of new matters
    body = {"companyID": None, "docketID": None, "yearMatter": None, "docketTypeID": 1228, "documentID": None,
            "caseTypeID": None, "docketStatusID": None, "docketNumber": None, "searchAsString": None,
            "descriptionContains": None, "docketDateSearchFrom": ctx.since, "docketDateSearchTo": ctx.today,
            "currentPageIndex": 0, "rowsPerPage": 500, "rowsToSkip": 0}
    try:
        for r0 in http.post(api + "searchByDocketDetailRequest", json=body).json().get("searchResult", []):
            items.append({"id": f"AZDKT:{r0.get('docketNumber')}", "jur": "AZ", "source": "az_acc", "kind": "keyword_hit",
                          "docket": r0.get("docketNumber"), "title": r0.get("docketDescription") or r0.get("description"),
                          "filed": _d(r0.get("filedDate") or r0.get("docketDate")), "entity": r0.get("companyName"),
                          "url": f"https://edocket.azcc.gov/search/docket-search/item-detail/{r0.get('docketID')}", "fetch": [],
                          "meta": {"new_docket": True}})
    except Exception as e:
        ctx.log(f"az new-docket search: {e!r}")
    return items


# =========================================================================== Georgia
def ga_psc(ctx):
    http, items = ctx.http, []
    for d in ctx.cfg["dockets"].get("GA", []):
        r = http.get("https://psc.ga.gov/search/service-facts-docket/", params={
            "docketId": d, "sortDirection": "DESC", "sortColumn": "Filed", "searchText": "", "pageSize": 50, "pageNumber": 1})
        for doc in r.json().get("resultsItems", []):
            filed = _d(doc.get("filedDate"))
            if not _after(filed, ctx.since):
                continue
            did = doc["documentId"]
            items.append({"id": f"GA:{did}", "jur": "GA", "source": "ga_psc", "kind": "filing", "docket": d,
                          "title": (doc.get("description") or "").strip(), "filed": filed,
                          "entity": ", ".join(c.get("companyName", "") for c in doc.get("companyDetailsVm", [])),
                          "url": f"https://psc.ga.gov/search/facts-document/?documentId={did}",
                          "fetch": [{"ga_document": did}] if doc.get("hasAttachment") else []})
    items += _ga_new_dockets(ctx)
    return items


GA_NEW_QUERIES = ("Georgia Power", "data center", "large load")
_GA_ROUTINE = re.compile(r"transfer of retail electric service|territorial|lighting|street ?light|pole attachment", re.I)


def _ga_new_dockets(ctx):
    """Dockets opened since the last run that are not on the watch list (2026-11-30). The commission's own site
    search (psc.ga.gov/search/, the service its search page calls) lists dockets by date for a query; it needs a
    query, so it is asked for the utility and for the two subject phrases. Routine territorial and lighting
    matters are left out. A failure here never fails the adapter: the watched dockets were already read."""
    http, out, seen = ctx.http, [], {str(d) for d in ctx.cfg["dockets"].get("GA", [])}
    for q in GA_NEW_QUERIES:
        try:
            r = http.get("https://psc.ga.gov/search/facts-service/", params={
                "q": q, "limit": 50, "type": "Docket", "industry": "Electric", "status": "Any", "date": "Past Month",
                "fromDate": "", "toDate": "", "isPublic": "true", "sortColumn": "DocketDate", "sortDirection": "DESC",
                "pageNumber": 1, "pageSize": 50})
            rows = r.json().get("resultsItems", [])
        except Exception as e:  # noqa
            ctx.record("new_dockets:" + q, "blocked" if isinstance(e, Blocked) else "error", repr(e)[:200])
            continue
        kept = 0
        for d in rows:
            num, opened = str(d.get("id") or ""), _d(d.get("docketDate") or d.get("createDate"))
            title = " — ".join(x.strip() for x in (d.get("title"), d.get("description")) if x and x.strip())
            if not num or num in seen or d.get("recordType") != "Docket" or not _after(opened, ctx.since) \
                    or _GA_ROUTINE.search(title):
                continue
            seen.add(num)
            kept += 1
            out.append({"id": f"GADKT:{num}", "jur": "GA", "source": "ga_psc", "kind": "keyword_hit", "docket": num,
                        "title": title[:500], "filed": opened, "entity": d.get("companyName"),
                        "url": f"https://psc.ga.gov/search/facts-docket/?docketId={num}", "fetch": [],
                        "meta": {"new_docket": True, "status": d.get("status"), "query": q}})
        ctx.record("new_dockets:" + q, "ok", f"{len(rows)} listed, {kept} new")
    return out


def ga_files(http, document_id):
    """Document page -> services.psc.ga.gov DownloadFile links."""
    html = http.get(f"https://psc.ga.gov/search/facts-document/?documentId={document_id}").text
    links = re.findall(r'https://services\.psc\.ga\.gov/api/v1/External/Public/Get/Document/DownloadFile/\d+/\d+', html)
    return list(dict.fromkeys(links))


# =========================================================================== Texas
def tx_puct(ctx):
    http, items = ctx.http, []
    base = "https://interchange.puc.texas.gov/search/filings/"
    for ctrl in ctx.cfg["dockets"].get("TX", []):
        html = http.get(base, params={"UtilityType": "A", "ControlNumber": ctrl, "ItemMatch": 0,
                                      "SortBy": "ItemNumber", "SortOrder": "Descending"}).text
        rows = re.findall(r'(<tr[^>]*>.*?</tr>)', html, re.S)
        found = 0
        for row in rows:
            m = re.search(r'search/documents/\?controlNumber=(\d+)&(?:amp;)?itemNumber=(\d+)', row)
            if not m:
                continue
            cells = [re.sub(r"\s+", " ", html_text(c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            filed = next((_d(c) for c in cells if _d(c)), None)
            if not _after(filed, ctx.since):
                continue
            found += 1
            item_no = m.group(2)
            items.append({"id": f"TX:{ctrl}-{item_no}", "jur": "TX", "source": "tx_puct", "kind": "filing", "docket": ctrl,
                          "title": " | ".join(c for c in cells if c and c != item_no)[:500], "filed": filed,
                          "url": f"https://interchange.puc.texas.gov/search/documents/?controlNumber={ctrl}&itemNumber={item_no}",
                          "fetch": [{"tx_item": [ctrl, item_no]}]})
        if not rows:
            ctx.log(f"tx: no table rows for {ctrl} (page may need JavaScript)")
    items += _tx_new_dockets(ctx)
    return items


_TX_ROUTINE = re.compile(r"POWER GENERATION COMPANY REGISTRATION|RENEWABLE ENERGY CREDIT|RETAIL ELECTRIC PROVIDER|"
                         r"AGGREGATOR|SELF-GENERATOR|POWER MARKETER|BROKER REGISTRATION|NAME CHANGE|"
                         r"INTERIM UPDATE OF WHOLESALE TRANSMISSION RATES|DISTRIBUTION COST RECOVERY FACTOR", re.I)


def _tx_new_dockets(ctx):
    """Electric dockets opened since the last run (2026-11-30): the Interchange docket search for filings numbered
    item 1 (the filing that opens a control number) in the date range. About two a working day; company
    registrations and the other routine classes are left out, the rest are offered with the opening filing to
    read. A failure here never fails the adapter."""
    http, out, seen = ctx.http, [], {str(d) for d in ctx.cfg["dockets"].get("TX", [])}
    try:
        since = dt.date.fromisoformat(ctx.since)
        html = http.get("https://interchange.puc.texas.gov/search/dockets/", params={
            "UtilityType": "E", "ItemMatch": "Equal", "ItemNumber": 1, "DocumentType": "ALL",
            "DateFiledFrom": since.strftime("%m/%d/%Y 00:00:00"),
            "DateFiledTo": dt.date.today().strftime("%m/%d/%Y 00:00:00"), "SortOrder": "Ascending"}).text
    except Exception as e:  # noqa
        ctx.record("new_dockets", "blocked" if isinstance(e, Blocked) else "error", repr(e)[:200])
        return out
    listed = 0
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        m = re.search(r"search/filings/\?ControlNumber=(\d+)", row)
        cells = [re.sub(r"\s+", " ", html_text(c)).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if not m or len(cells) < 4:
            continue
        listed += 1
        ctrl, utility, style = m.group(1), cells[2], cells[3]
        if ctrl in seen or _TX_ROUTINE.search(style):
            continue
        seen.add(ctrl)
        out.append({"id": f"TXDKT:{ctrl}", "jur": "TX", "source": "tx_puct", "kind": "keyword_hit", "docket": ctrl,
                    "title": style[:500], "filed": None, "entity": utility,
                    "url": f"https://interchange.puc.texas.gov/search/filings/?UtilityType=A&ControlNumber={ctrl}&ItemMatch=0",
                    "fetch": [{"tx_item": [ctrl, "1"]}], "meta": {"new_docket": True}})
    ctx.record("new_dockets", "ok" if listed else "suspect_zero", f"{listed} listed, {len(out)} offered")
    return out


def tx_files(http, ctrl, item):
    html = http.get(f"https://interchange.puc.texas.gov/search/documents/?controlNumber={ctrl}&itemNumber={item}").text
    return list(dict.fromkeys(urljoin("https://interchange.puc.texas.gov/", u) for u in
                              re.findall(r'href="((?:https?://interchange\.puc\.texas\.gov)?/Documents/[^"]+\.(?:PDF|pdf|ZIP|zip|DOCX|docx|XLSX|xlsx))"', html)))


# =========================================================================== Kansas
def ks_kcc(ctx):
    http, items = ctx.http, []
    html = http.get("https://www.kcc.ks.gov/minutesIndex.php").text
    for href, ymd in re.findall(r"href='(/commission_meetings_files/minutes_(\d{8})\.pdf)'", html):
        filed = f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
        if filed < ctx.since:
            continue
        items.append({"id": f"KS:minutes:{ymd}", "jur": "KS", "source": "ks_kcc", "kind": "minutes", "docket": None,
                      "title": f"KCC Commission business meeting minutes {filed}", "filed": filed,
                      "url": "https://www.kcc.ks.gov" + href, "fetch": [{"url": "https://www.kcc.ks.gov" + href}]})
    return items


# =========================================================================== Louisiana
def la_lpsc(ctx):
    """LPSC portal: new dockets (DocketSearch, newest first), watched dockets' detail pages,
    and the recent-orders feed. Transportation (T-) matters are discarded."""
    http, items = ctx.http, []
    base = "https://lpscpubvalence.lpsc.louisiana.gov/portal/PSC/"

    def dsearch(number=""):
        return http.post(base + "DocketSearch", data={"sort": "DateFiled-desc", "page": 1, "pageSize": 100, "group": "",
                         "filter": "", "paramSet.DocketNumber": number, "paramSet.StartDate": "",
                         "paramSet.EndDate": "", "paramSet.CompanyName": ""}).json().get("Data", [])

    for dk in dsearch():
        filed = _d(dk.get("DateFiled"))
        num = dk.get("MatterNumber") or ""
        if not _after(filed, ctx.since) or not num.startswith(("U-", "R-")):
            continue
        items.append({"id": f"LADKT:{num}", "jur": "LA", "source": "la_lpsc", "kind": "keyword_hit", "docket": num,
                      "title": dk.get("Description"), "filed": filed,
                      "url": f"{base}DocketDetails?docketId={dk.get('MatterId')}", "fetch": [],
                      "meta": {"new_docket": True}})
    for num in ctx.cfg["dockets"].get("LA", []):
        hits = dsearch(num)
        if not hits:
            ctx.log(f"la: {num} not found")
            continue
        mid = hits[0]["MatterId"]
        docs = http.post(base + "Docket_Documents", data={"sort": "", "page": 1, "pageSize": 100, "group": "",
                         "filter": "", "docketId": mid}).json().get("Data", [])
        for doc in docs:
            filed = _d(doc.get("DateFiled"))
            if not _after(filed, ctx.since):
                continue
            did = doc.get("DocumentId")
            items.append({"id": f"LA:doc:{did}", "jur": "LA", "source": "la_lpsc", "kind": (doc.get("DocumentType") or "filing").lower(),
                          "docket": num, "title": doc.get("Description"), "filed": filed, "entity": doc.get("FiledBy"),
                          "url": f"{base}DocumentDetails?documentId={did}", "fetch": [{"la_document": did}],
                          "meta": {"matterId": mid}})
    r = http.post(base + "RecentOrders", data={"sort": "OrderDate-desc", "page": 1, "pageSize": 100, "group": "", "filter": ""})
    for o in r.json().get("Data", []):
        num = o.get("DocumentNumber") or ""
        filed = _d(o.get("OrderDate"))
        if not _after(filed, ctx.since) or num.startswith("T-"):
            continue
        items.append({"id": f"LA:order:{o.get('OrderId') or num}", "jur": "LA", "source": "la_lpsc", "kind": "order",
                      "docket": num, "title": (o.get("Description") or "") + " — " + (o.get("Synopsis") or ""),
                      "filed": filed, "url": f"{base}DocumentDetails?documentId={o.get('OrderId')}",
                      "fetch": [{"la_document": o.get("OrderId")}] if o.get("OrderId") else []})
    return items


def la_files(http, document_id):
    html = http.get(f"https://lpscpubvalence.lpsc.louisiana.gov/portal/PSC/DocumentDetails?documentId={document_id}").text
    return list(dict.fromkeys(urljoin("https://lpscpubvalence.lpsc.louisiana.gov/", u) for u in
                              re.findall(r'href="([^"]*ViewFile\?fileId=[^"]+)"', html)))


# =========================================================================== Oklahoma
def ok_occ(ctx):
    """OCC WebLink (recovered 2026-10-02): search each watched case number."""
    http, items = ctx.http, []
    base = "https://public.occ.ok.gov/WebLink/"
    hdr = {"Content-Type": "application/json; charset=UTF-8"}
    form = "ImagedCaseDocumentsfiledafter3212022"
    def listing(value):
        q = http.post(base + "CustomSearchService.aspx/GetSearchQuery", headers=hdr, data=json.dumps({
            "repoName": "OCC", "searchFormID": form,
            "queryValues": {f"{form}_Input0": [value]}})).json().get("data")
        if not q:
            return {}
        return http.post(base + "SearchService.aspx/GetSearchListing", headers=hdr, data=json.dumps({
            "repoName": "OCC", "searchSyn": q, "searchUuid": "", "sortColumn": "", "startIdx": 0, "endIdx": 100,
            "getNewListing": True, "sortOrder": 2, "displayInGridView": False})).json().get("data", {}) or {}

    confirm_how, diag_logged = {}, False
    for case in ctx.cfg["dockets"].get("OK", []):
        # the ECF case-number field format is unconfirmed: try the forms the OCC uses, keep the first with hits
        m_ = re.match(r"([A-Z]+)\s*(\d{4})-?0*(\d+)", case)
        variants = [case]
        if m_:
            p_, y_, n_ = m_.groups()
            variants += [f"{p_} {y_}-{int(n_):06d}", f"{p_}{y_}{int(n_):06d}", f"{p_} {y_}{int(n_):06d}", f"{y_}-{int(n_):06d}"]
        lst = {}
        for v in dict.fromkeys(variants):
            lst = listing(v)
            if lst.get("hitCount"):
                ctx.state.setdefault("case_format", v.replace(case, "<case>"))
                break
        ctx.log(f"ok {case}: hitCount {lst.get('hitCount')} after {len(variants)} variants")
        cols = [c.get("name") for c in lst.get("columns", [])]
        # The bare number ("2026-000031") also matches other OCC case types (oil & gas causes), and the
        # listing carries no case metadata. So read page 1's text layer of each hit (cheap) and keep it only
        # if it names this PUD cause. Rejections are remembered so they are checked once.
        rejected = set(ctx.state.setdefault("rejected", []))
        accepted = ctx.state.setdefault("accepted", {})
        pfx, num = re.match(r"([A-Z]+)\s*(\d{4}-?\d+)", case).groups() if re.match(r"([A-Z]+)\s*(\d{4}-?\d+)", case) else (case, case)
        y_, n_ = num.split("-") if "-" in num else (num[:4], num[4:])
        cause_rx = re.compile(rf"{pfx}\s*{y_}\s*-?\s*0*{int(n_)}\b", re.I)
        recs = []
        for res in lst.get("results", []) or lst.get("rows", []) or []:
            rec = res if isinstance(res, dict) else dict(zip(cols, res))
            recs.append(rec)
        recs.sort(key=lambda r: -(r.get("entryId") or 0))
        checked, t_case = 0, time.time()
        for rec in recs[:60]:
            if time.time() - t_case > 150:
                ctx.log(f"ok {case}: confirmation time box reached; rest next night")
                break
            eid = rec.get("entryId") or rec.get("Id") or rec.get("id")
            if not eid or str(eid) in rejected:
                continue
            if str(eid) not in accepted or accepted[str(eid)] == "UNCONFIRMED":   # re-check the unconfirmed
                if checked >= 25:
                    break     # the rest next night
                checked += 1
                accepted.pop(str(eid), None)
                page1, how = None, None
                try:
                    r_ = http.post(base + "DocumentService.aspx/GetTextHtmlForPage", headers=hdr, retries=0, timeout=20,
                                   data=json.dumps({"repoName": "OCC", "documentId": eid, "pageNum": 1,
                                                    "showAnn": True, "searchUuid": ""}))
                    try:
                        page1, how = re.sub(r"<[^>]+>", " ", json.dumps(r_.json())), "page_text"
                    except ValueError:
                        # the page-text service answered with no JSON (empty body / HTML): note what it sent, once
                        if not diag_logged:
                            diag_logged = True
                            ctx.log(f"ok page-text non-JSON: HTTP {r_.status_code} {r_.headers.get('content-type', '')} "
                                    f"{len(r_.content)} bytes {r_.text[:120]!r}"[:300])
                except Blocked:
                    raise
                except Exception as e:
                    ctx.log(f"ok text {eid}: {e!r}"[:200])
                if page1 is None:
                    # fallback: download the document itself and read page 1 (what a visitor's Download button gets)
                    try:
                        r_ = http.get(f"{base}ElectronicFile.aspx?docid={eid}&dbid=0&repo=OCC", timeout=60)
                        p1 = pdf_page1_text(r_.content)
                        if p1["text"].strip():
                            page1, how = p1["text"], "pdf_page1" + ("_ocr" if p1["ocr"] else "")
                    except Blocked:
                        raise
                    except Exception as e:
                        ctx.log(f"ok pdf {eid}: {e!r}"[:200])
                if page1 is None:
                    # neither route gave page 1: keep the newest few unconfirmed for the Sweep, and stop asking
                    # about an entry after three nights rather than retrying it for ever
                    fails = ctx.state.setdefault("text_fail", {})
                    fails[str(eid)] = fails.get(str(eid), 0) + 1
                    if sum(1 for v in accepted.values() if v == "UNCONFIRMED") < 8:
                        accepted[str(eid)] = "UNCONFIRMED"
                    elif fails[str(eid)] >= 3:
                        rejected.add(str(eid))
                        ctx.log(f"ok {eid}: page 1 unreadable on 3 nights; set aside")
                        continue
                    else:
                        continue
                else:
                    confirm_how[how] = confirm_how.get(how, 0) + 1
                if page1 is not None and not cause_rx.search(page1):
                    rejected.add(str(eid))
                    continue
                if page1 is not None:
                    accepted[str(eid)] = re.sub(r"\s+", " ", page1)[:300]
            name = rec.get("name") or rec.get("Name")
            items.append({"id": f"OK:{eid}", "jur": "OK", "source": "ok_occ", "kind": "filing", "docket": case,
                          "title": f"OCC {case} document {name} ({(rec.get('entryProperties') or '').strip()}): {accepted[str(eid)][:160]}",
                          "filed": None,
                          "url": f"{base}DocView.aspx?id={eid}&dbid=0&repo=OCC",
                          "fetch": [{"url": f"{base}ElectronicFile.aspx?docid={eid}&dbid=0&repo=OCC"}],
                          "meta": {"entryId": eid, "pages": rec.get("entryProperties"),
                                   "case_match": "unconfirmed" if accepted[str(eid)] == "UNCONFIRMED" else "page1"}})
        ctx.state["rejected"] = sorted(rejected)[-5000:]
        if not lst:
            ctx.log(f"ok: empty listing for {case}")
    if confirm_how:
        ctx.log(f"ok page-1 confirmations by route: {confirm_how}")
    return items


# =========================================================================== Alabama
def al_psc(ctx):
    http, items = ctx.http, []
    import feedparser
    for feed in ("DocumentSearchRssfeed.aspx", "HearingSearchRssFeed.aspx"):
        url = f"https://www.pscpublicaccess.alabama.gov/pscpublicaccess/RSS/PSC/{feed}"
        r = http.get(url)
        f = feedparser.parse(r.content)
        for e in f.entries:
            filed = _d(e.get("published") or e.get("updated"))
            try:
                if not filed and e.get("published_parsed"):
                    filed = dt.datetime(*e.published_parsed[:3]).strftime(FMT)
            except Exception:
                pass
            if not _after(filed, ctx.since):
                continue
            items.append({"id": f"AL:{e.get('id') or e.get('link')}", "jur": "AL", "source": "al_psc",
                          "kind": "filing" if "Document" in feed else "notice", "docket": None,
                          "title": e.get("title"), "filed": filed, "url": e.get("link"),
                          "fetch": [{"url": e.get("link")}] if e.get("link") and "ViewFile" in e.get("link", "") else [],
                          "meta": {"summary": (e.get("summary") or "")[:500]}})
    return items


# =========================================================================== New Mexico
def nm_prc(ctx):
    """e360 CaseX API (envelope observed 2026-10-02). Watched dockets plus new cases filed in the window."""
    http, items = ctx.http, []
    api = "https://e360.prc.nm.gov/core/api/apiflow/v1/prc/nm/intake/"

    def params(**kw):
        p = {"docketNumber": "", "caseType": [""], "caseCategory": [], "caseCategories": "", "other": "",
             "caseCaption": "", "status": [], "statuses": "", "partyName": "", "primaryPartyCompany": [""],
             "primaryPartyCompanies": "", "caseFiledDateFrom": "", "caseFiledDateTo": "", "confirmationId": "",
             "cancel": False, "reset": False, "submit": True, "searchTerm": ""}
        p.update(kw)
        return {"data": {}, "origin": "", "origin_key": "CaseX", "queryParams": [],
                "gridInput": {"params": {"parameters": p}, "persistPrevParams": False}, "parameters": p,
                "pageNo": 1, "pageSize": 100, "sortBy": {}}

    def cases(**kw):
        return http.post(api + "casedetails/getAll", json=params(**kw),
                         headers={"Content-Type": "application/json"}).json().get("items", [])

    def docs(case):
        """Public documents of a case, newest first (body as the e360 page sends it, observed 2026-10-03:
        the parameters carry searchTerm alongside caseId). Pages until documents fall before the window."""
        out = []
        for page in range(1, 8):
            env = {"data": {}, "origin": "", "origin_key": "CaseX", "queryParams": ["caseId"],
                   "gridInput": {"params": {"parameters": {"caseId": case["id"], "searchTerm": ""}}, "persistPrevParams": False},
                   "parameters": {"caseId": case["id"], "searchTerm": ""}, "pageNo": page, "pageSize": 100, "sortBy": {}}
            try:
                j = http.post(api + "casepublicdocument/getAll", json=env,
                              headers={"Content-Type": "application/json", "Accept": "application/json, text/plain, */*"}).json()
            except Blocked:
                raise
            except Exception as e:
                ctx.log(f"nm documents {case.get('casedocketnumber')}: {e!r}")
                break
            batch = j.get("items", []) or []
            out += batch
            dates = [x for x in (_d(b.get("fileddate") or b.get("filedon")) for b in batch) if x]
            if len(batch) < 100 or (dates and min(dates) < ctx.since):
                break
        if not out:
            ctx.record(f"NM {case.get('casedocketnumber')}", "empty", "document list returned no items")
        return out

    for d in ctx.cfg["dockets"].get("NM", []):
        for c in cases(docketNumber=d)[:2]:
            n = 0
            for doc in docs(c):
                filed = _d(doc.get("fileddate") or doc.get("filedon") or doc.get("filingdate") or doc.get("createddate"))
                if not _after(filed, ctx.since):
                    continue
                if str(doc.get("confidential", "No")).lower().startswith("y") or doc.get("accesstype") not in (None, "PUBLIC"):
                    continue
                if re.match(r"\s*confidentiality ?agreement", doc.get("documentname") or "", re.I):
                    continue   # signed NDAs to view protected material: dozens per case, never a tracker event
                n += 1
                did = doc.get("id")
                items.append({"id": f"NM:{doc.get('documentnumber') or did}", "jur": "NM", "source": "nm_prc", "kind": "filing", "docket": d,
                              "title": f"{doc.get('documentname') or ''} [{doc.get('documenttype') or ''}]".strip(),
                              "filed": filed, "entity": doc.get("company") or doc.get("companyparties") or c.get("caseprimarycompany"),
                              "url": f"https://e360.prc.nm.gov/portal/public/#/public/nm-prc/en/CaseXscreen?screen=external-Case360&caseId={c['id']}",
                              "fetch": [{"nm_document": did, "name": doc.get("documentnumber")}] if did and doc.get("candownload", True) else [],
                              "meta": {"caseId": c["id"], "document_number": doc.get("documentnumber"), "filed_by": doc.get("filedby"),
                                       "document_type": doc.get("documenttype"), "source": doc.get("source")}})
            ctx.log(f"nm {d}: {n} documents in window")
    for c in cases(caseFiledDateFrom=ctx.since, caseFiledDateTo=ctx.today):
        items.append({"id": f"NMDKT:{c.get('casedocketnumber')}", "jur": "NM", "source": "nm_prc", "kind": "keyword_hit",
                      "docket": c.get("casedocketnumber"), "title": c.get("casedatacaption"), "filed": _d(c.get("filingdate")),
                      "entity": c.get("caseprimarycompany"), "url": "https://e360.prc.nm.gov/portal/public/#/public/nm-prc/en/home",
                      "fetch": [], "meta": {"new_docket": True, "category": c.get("docketcategory"), "type": c.get("dockettype")}})
    return items


def nm_download(http, doc_id):
    """e360 public download (observed 2026-10-03): the page asks casex/cms/downloadToken for a short-lived
    anonymous ticket for one public document, then GETs previewDocument?token=... The same two calls a
    visitor's browser makes; no account or credential is involved."""
    base = "https://e360.prc.nm.gov/core/api/"
    t = http.post(base + "apiflow/v1/casex/cms/downloadToken", json={"context": "File", "documentId": doc_id, "isPreview": True},
                  headers={"Content-Type": "application/json", "Accept": "application/json, text/plain, */*"}).json().get("token")
    if not t:
        raise RuntimeError("e360 downloadToken returned no ticket")
    r = http.get(base + "document/v1/previewDocument", params={"token": t})
    if r.content[:4] != b"%PDF" and b"<html" in r.content[:300].lower():
        raise RuntimeError(f"e360 previewDocument returned {r.headers.get('content-type')}")
    return r


# =========================================================================== Missouri
def mo_efis(ctx):
    """EFIS case search (anti-forgery token read from the search page, as a browser does).
    New cases filed in the window, plus filings in watched cases."""
    http, items = ctx.http, []
    base = "https://www.efis.psc.mo.gov/"
    page = http.get(base + "Case/NewSearch").text
    m = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', page)
    if not m:
        raise RuntimeError("EFIS search form token not found")

    def search(date_from):
        form = {"FromDateFiled": date_from, "ToDateFiled": "", "SubmissionNumber": "", "RelatedSubmissionNumber": "",
                "CaseMasterStatusId": "", "IncludeOnlyActiveCases": "false", "CompanyDetailId": "", "CompanyName": "",
                "IncludeInactive": "false", "IsSingleItemSearch": "false", "IsSubjectCompaniesOnly": "false",
                "IncludeOnlySessionOrders": "false", "Description": "", "IsIndividualFilingSearch": "false",
                "GridResultOptions.SelectedResultLimit": "500", "GridResultOptions.SortBy": "DateTimeFiled",
                "GridResultOptions.SortDirection": "DESC", "__RequestVerificationToken": m.group(1)}
        j = http.post(base + "Case", data=form, headers={"X-Requested-With": "XMLHttpRequest"}).json()
        html = j.get("searchGridResultContent", "")
        # pair each case number with the nearest Case/Display link (markup varies; don't rely on one pattern)
        links = [(lm.start(), lm.group(1)) for lm in re.finditer(r"Case/Display/(\d+)", html)]
        out, seen_n = [], set()
        for nm_ in re.finditer(r"\b([A-Z]{2}-\d{4}-\d{4})\b", html):
            if nm_.group(1) in seen_n or not links:
                continue
            pos, cid = min(links, key=lambda L: abs(L[0] - nm_.start()))
            if abs(pos - nm_.start()) < 2500:
                out.append((cid, nm_.group(1)))
                seen_n.add(nm_.group(1))
        return out, html

    watched = set(ctx.cfg["dockets"].get("MO", []))
    ids = ctx.state.setdefault("case_ids", {})
    new, _ = search(ctx.since)
    for cid, num in new:
        if num.startswith(("E", "EA", "EO", "ER", "ET", "EF", "EE", "EC")):
            ids.setdefault(num, cid)
            items.append({"id": f"MODKT:{num}", "jur": "MO", "source": "mo_efis", "kind": "keyword_hit", "docket": num,
                          "title": f"New Missouri PSC case {num}", "filed": None,
                          "url": f"{base}Case/Display/{cid}", "fetch": [{"url": f"{base}Case/Display/{cid}"}],
                          "meta": {"new_docket": True}})
    if watched - set(ids):
        older, _ = search("2025-01-01")
        for cid, num in older:
            ids.setdefault(num, cid)
    for num in sorted(watched):
        cid = ids.get(num)
        if not cid:
            ctx.log(f"mo: case id not resolved for {num}")
            continue
        html = http.get(f"{base}Case/Display/{cid}").text
        for fid, label in re.findall(r'href="/Case/FilingDisplay/(\d+)"[^>]*>(.*?)</a>', html, re.S):
            seg = html[html.find(f"/Case/FilingDisplay/{fid}"):][:1500]
            filed = next((_d(x) for x in re.findall(r"\d{1,2}/\d{1,2}/\d{4}", seg)), None)
            if not _after(filed, ctx.since):
                continue
            items.append({"id": f"MO:{fid}", "jur": "MO", "source": "mo_efis", "kind": "filing", "docket": num,
                          "title": re.sub(r"<[^>]+>|\s+", " ", label).strip()[:300], "filed": filed,
                          "url": f"{base}Case/FilingDisplay/{fid}", "fetch": [{"mo_filing": fid}]})
    return items


def mo_files(http, filing_id):
    html = http.get(f"https://www.efis.psc.mo.gov/Case/FilingDisplay/{filing_id}").text
    return list(dict.fromkeys(urljoin("https://www.efis.psc.mo.gov/", u) for u in
                              re.findall(r'href="([^"]*(?:Document/Display|DownloadDocument|/Document/)[^"]*)"', html)))


# =========================================================================== generic page watcher
def watch_pages(ctx):
    http, items = ctx.http, []
    for p in ctx.cfg.get("watch_pages", []):
        try:
            if p.get("render"):
                html = ctx.render(p["url"], wait_ms=int(p.get("wait_ms") or 4000))   # wait_ms: lists filled by script
            else:
                html = http.get(p["url"]).text
        except Blocked as e:
            ctx.record(p["id"], "refused_known" if p.get("refused_known") else "blocked",
                       str(e)[:160] + (f"; covered by: {p['refused_known']}" if p.get("refused_known") else ""))
            continue
        except Exception as e:
            ctx.record(p["id"], "refused_known" if p.get("refused_known") else "error",
                       repr(e)[:160] + (f"; covered by: {p['refused_known']}" if p.get("refused_known") else ""))
            continue
        st = getattr(ctx, "last_status", None) if p.get("render") else None
        if st and st >= 400:
            # refused_known: a page that answers this client with an error page while a desktop browser gets the
            # list. It is still tried every night, so a page that opens again shows up as ok.
            ctx.record(p["id"], "refused_known" if p.get("refused_known") else "error",
                       f"HTTP {st} (an error page rendered)" + (f"; covered by: {p['refused_known']}" if p.get("refused_known") else ""))
            continue
        rx = re.compile(p.get("link", "."), re.I)
        links = re.findall(r'<a([^>]+href="([^"#]+)"[^>]*)>(.*?)</a>', html, re.S | re.I)
        n = 0
        for attrs, href, label in links:
            u = urljoin(p["url"], href.replace("&amp;", "&"))
            text = re.sub(r"<[^>]+>|\s+", " ", label).strip()
            if len(text) < 3:
                # a link with no text of its own (an icon or "read more" arrow): its accessible name is the title
                m = re.search(r'(?:aria-label|title)="([^"]{3,})"', attrs, re.I)
                text = re.sub(r"^(?:read more (?:from|about)\s*:?\s*)", "", html_text(m.group(1)).strip(), flags=re.I).strip(" '\"\u2018\u2019\u201c\u201d") if m else text
            if not rx.search(u + " " + text) or len(text) < 3:
                continue
            if p.get("title_filter") and not re.search(p["title_filter"], text, re.I):
                continue   # busy pages (court opinions, agency newsrooms): only on-topic link text is fetched
            n += 1
            items.append({"id": f"PAGE:{p['id']}:{u}", "jur": p.get("jur"), "source": f"page:{p['id']}", "kind": "news",
                          "docket": None, "title": text[:300], "filed": None, "url": u,
                          "fetch": [{"url": u}], "meta": {"bkey": "page:" + p["id"], "rto": p.get("rto"), "page": p["url"], "keyword_filter": p.get("jur") not in ("OK", "KS")}})
        # a list page with no matching link at all is the wrong page, a moved page or a list that did not load;
        # pages with a title filter are exempt (no on-topic item is their normal state)
        ctx.record(p["id"], "ok" if n or p.get("title_filter") else "suspect_zero", f"{n} links")
    return items


def rss(ctx):
    import feedparser
    http, items = ctx.http, []
    for f in ctx.cfg.get("rss", []):
        try:
            feed = feedparser.parse(http.get(f["url"]).content)
        except Exception as e:
            ctx.record(f["id"], "error", repr(e)[:200])
            continue
        for e in feed.entries:
            filed = None
            if e.get("published_parsed"):
                filed = dt.datetime(*e.published_parsed[:3]).strftime(FMT)
            if not _after(filed, ctx.since):
                continue
            summary = re.sub(r"<[^>]+>", " ", e.get("summary") or "")[:800]
            if f.get("title_filter") and not re.search(f["title_filter"], f"{e.get('title') or ''} {summary}", re.I):
                continue   # busy feeds (court opinions, company newsrooms): only on-topic entries go further
            if f.get("no_summary"):
                summary = ""   # a subscription publication: its headline and link are kept, its text is not stored
            meta = {"bkey": "rss:" + f["id"], "rto": f.get("rto"), "summary": summary, "feed": f["id"],
                    "keyword_filter": not f.get("text_filter")}
            if f.get("text_filter"):
                meta["text_filter"] = f["text_filter"]
            if f.get("entity"):
                meta["entity"] = f["entity"]
            items.append({"id": f"RSS:{f['id']}:{e.get('id') or e.get('link')}", "jur": f.get("jur"), "source": f"rss:{f['id']}",
                          "kind": f.get("kind", "news"), "docket": None, "title": e.get("title"), "filed": filed, "url": e.get("link"),
                          "entity": f.get("entity"),
                          "fetch": [{"url": e.get("link")}] if f.get("fetch_link") and e.get("link") else [], "meta": meta})
        ctx.record(f["id"], "ok", f"{len(feed.entries)} entries")
    return items


_IR_DOC = re.compile(r'https?:\\?/\\?/[a-z0-9.-]*q4cdn\.com\\?/[^"\'\s<>)]+?\.pdf', re.I)   # document host of Q4 investor sites


def ir_links(html, base):
    """Document links on an investor page. Three shapes are harvested, none guessed: (1) any href ending .pdf;
    (2) hrefs to /static-files/<id>, the document path of Notified-hosted sites (PPL, Evergy, Exelon), which
    carries no extension; (3) q4cdn.com PDF addresses anywhere in the page, because Q4-hosted sites (Duke,
    Dominion, Entergy, Southern, Ameren, Xcel) load their document lists by script and the addresses sit in the
    page's data, not in anchors."""
    out = set()
    for href in re.findall(r'href="([^"]+)"', html, re.I):
        h = href.replace("&amp;", "&")
        if re.search(r"\.pdf(\?|#|$)", h, re.I) or re.search(r"/static-files/[0-9a-f-]{8,}", h, re.I):
            out.add(urljoin(base, h))
    for m in _IR_DOC.findall(html):
        out.add(m.replace("\\/", "/"))
    return out


def ir_decks(ctx):
    items = []
    for p in ctx.cfg.get("ir_pages", []):
        pdfs, errs, statuses = set(), [], []
        # url = the events page; more = further pages of the same issuer (quarterly results, presentations)
        for url in [p["url"]] + list(p.get("more") or []):
            try:
                html = ctx.render(url)
            except Exception as e:
                errs.append(e)
                continue
            st = getattr(ctx, "last_status", None)
            if st and st >= 400:
                # an error page still renders menus and footers; it is not the page
                statuses.append(f"HTTP {st} at {url}")
                continue
            pdfs |= ir_links(html, url)
        if errs and not pdfs:
            e = errs[0]
            # refused_known (2026-11-09): the page is still tried every night, so a site that opens again shows
            # up as "ok"; a refusal it is known to give is not a failure (its disclosure comes another way, see
            # watchlist ir_ledger and tracker/ir_ledger.py)
            if p.get("refused_known"):
                ctx.record("ir:" + p["issuer"], "refused_known", f"{str(e)[:120]}; covered by: {p['refused_known']}")
            else:
                ctx.record("ir:" + p["issuer"], "blocked" if isinstance(e, Blocked) else "error",
                           str(e) if isinstance(e, Blocked) else repr(e)[:200])
            continue
        for u in sorted(pdfs):
            items.append({"id": f"IR:{u.split('?')[0]}", "jur": "CORP", "source": "ir_decks", "kind": "deck",
                          "docket": None, "title": f"{p['issuer']} — {u.rsplit('/', 1)[-1]}", "filed": None, "url": u,
                          "entity": p["issuer"], "fetch": [{"url": u}],
                          "meta": {"bkey": "ir:" + p["issuer"] + (f":r{p['rev']}" if p.get("rev") else ""), "issuer": p["issuer"]}})
        if statuses and not pdfs:
            ctx.record("ir:" + p["issuer"], "error", "; ".join(statuses)[:280])
        elif not pdfs:
            # a page that loads and offers no document is not "ok": it is the wrong page or its list did not load
            ctx.record("ir:" + p["issuer"], "suspect_zero", "page loaded, 0 document links")
        else:
            ctx.record("ir:" + p["issuer"], "ok", f"{len(pdfs)} document links" + (f"; {'; '.join(statuses)}" if statuses else ""))
    return items


def mirrors(ctx):
    items = []
    for m in ctx.cfg.get("mirrors", []) or []:
        try:
            html = ctx.render(m["url"]) if m.get("render") else ctx.http.get(m["url"]).text
        except Exception as e:
            ctx.record("mirror:" + m["id"], "blocked" if isinstance(e, Blocked) else "error", repr(e)[:200])
            continue
        rx = re.compile(m.get("link", r"\.pdf"), re.I)
        n = 0
        for href, label in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
            u = urljoin(m["url"], href.replace("&amp;", "&"))
            if not rx.search(u):
                continue
            n += 1
            items.append({"id": f"MIRROR:{u}", "jur": m["jur"], "source": "mirror:" + m["id"], "kind": "filing",
                          "docket": None, "title": re.sub(r"<[^>]+>|\s+", " ", label).strip()[:300], "filed": None,
                          "url": u, "entity": m.get("owner"), "fetch": [{"url": u}],
                          "meta": {"bkey": "mirror:" + m["id"], "mirror_of": m.get("mirror_of"), "keyword_filter": True}})
        ctx.record("mirror:" + m["id"], "ok", f"{n} links")
    return items


# Order matters only for budgeting: highest-value sources first.
ADAPTERS = {
    "ferc": ferc, "federal_register": federal_register, "edgar": edgar, "tx_puct": tx_puct,
    "az_acc": az_acc, "ga_psc": ga_psc, "la_lpsc": la_lpsc, "ok_occ": ok_occ, "ks_kcc": ks_kcc,
    "nm_prc": nm_prc, "mo_efis": mo_efis, "al_psc": al_psc, "watch_pages": watch_pages, "rss": rss, "ir_decks": ir_decks,
    "mirrors": mirrors,
}

# Second-wave adapters (keyed APIs, queues, courts, local government).
from adapters2 import ADAPTERS2  # noqa: E402
ADAPTERS.update(ADAPTERS2)

# Third wave (3 Oct 2026): state courts, local agendas, ERCOT large-load status, NYISO ICAP, NRC ADAMS,
# FERC Form 1 / EQR, LBNL studies.
from adapters3 import ADAPTERS3, POSTPROCESS  # noqa: E402
ADAPTERS.update(ADAPTERS3)
