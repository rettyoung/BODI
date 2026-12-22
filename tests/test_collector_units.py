"""Unit tests for the collector's pure helpers (2026-11-30). No network: nothing here fetches.

Run: python tests/test_collector_units.py   (needs the collector's requirements installed)
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "collector"))

import adapters as A  # noqa: E402
import common  # noqa: E402
import run  # noqa: E402
import watchcfg  # noqa: E402


def test_dedupe_keeps_one_per_id_and_prefers_the_fetchable_copy():
    items = [{"id": "SEC:1", "fetch": []}, {"id": "PAGE:a", "fetch": [{"url": "u"}]},
             {"id": "SEC:1", "fetch": [{"url": "doc"}]}, {"id": "PAGE:a", "fetch": [{"url": "u"}]}]
    out, repeats = run.dedupe_batch(items)
    assert repeats == 2 and [i["id"] for i in out] == ["SEC:1", "PAGE:a"]
    assert out[0]["fetch"] == [{"url": "doc"}], "the text-less full-text hit must not displace the filing"


def test_yield_counts_text_blocked_and_failed_documents():
    yld = {"with_fetch": 0, "docs": 0, "text": 0, "blocked": 0, "error": 0, "capped": 0}
    by = {}
    run.tally_yield(yld, {"jur": "GA"}, [{"error": "blocked: block page (captcha)"}, {"error": "blocked: HTTP 403"}], by)
    run.tally_yield(yld, {"jur": "TX", "meta": {"docs_capped": {"listed": 9, "read": 6}}}, [{"text": "abc"}, {"error": "timeout"}], by)
    assert yld == {"with_fetch": 2, "docs": 4, "text": 1, "blocked": 2, "error": 1, "capped": 1}
    assert by["GA"] == {"docs": 2, "text": 0, "blocked": 2, "error": 0}


def test_all_documents_refused_is_a_problem_and_counts_nights():
    state, health = {}, {"doc_yield": {"GA": {"docs": 4, "text": 0, "blocked": 4, "error": 0},
                                       "TX": {"docs": 9, "text": 8, "blocked": 0, "error": 1}}}
    run.note_doc_yield(state, health)
    health2 = {"doc_yield": dict(health["doc_yield"])}
    run.note_doc_yield(state, health2)
    assert [p["jur"] for p in health2["doc_yield_problems"]] == ["GA"] and health2["doc_yield_problems"][0]["nights"] == 2
    one = {"doc_yield": {"NC": {"docs": 1, "text": 0, "blocked": 1, "error": 0}, "LA": {"docs": 1, "text": 0, "blocked": 0, "error": 1}}}
    run.note_doc_yield(state, one)
    assert [p["jur"] for p in one["doc_yield_problems"]] == ["NC"], "one refused document counts; one failed fetch does not"
    health3 = {"doc_yield": {"GA": {"docs": 2, "text": 2, "blocked": 0, "error": 0}}}
    run.note_doc_yield(state, health3)
    assert "doc_yield_problems" not in health3 and "GA" not in state["yield_failures"]


def test_subsource_failures_are_counted_across_nights_and_cleared_on_ok():
    state, h1 = {}, {}
    rec = {"status": "ok", "subsources": {"ir:Duke": {"status": "suspect_zero", "note": "0 links"},
                                           "ir:AEP": {"status": "ok", "note": "5"},
                                           "ir:Southern": {"status": "refused_known", "note": "Incapsula"}}}
    run.note_subsources(state, h1, "ir_decks", rec)
    h2 = {}
    run.note_subsources(state, h2, "ir_decks", rec)
    assert [(p["id"], p["nights"]) for p in h2["subsource_problems"]] == [("ir_decks/ir:Duke", 2)]
    rec["subsources"]["ir:Duke"] = {"status": "ok", "note": "12 document links"}
    h3 = {}
    run.note_subsources(state, h3, "ir_decks", rec)
    assert "subsource_problems" not in h3 and not state["sub_failures"]


def test_ferc_keyword_hits_off_the_electric_beat_are_dropped():
    assert A._ferc_off_beat(["P-2082-062"], '"large loads"')            # hydropower: structural loads
    assert A._ferc_off_beat(["CP26-80-000"], '"large load"')            # gas certificate, not on "data center"
    assert not A._ferc_off_beat(["CP26-80-000"], '"data center"')       # a pipeline built for a data centre stays
    assert not A._ferc_off_beat(["ER27-526-000"], '"large load"')
    assert not A._ferc_off_beat(["P-1", "ER26-1"], '"large loads"')     # any electric docket keeps the hit
    assert not A._ferc_off_beat([], '"large load"')


def test_investor_page_links_cover_pdf_static_files_and_script_data():
    html = ('<a href="/static-files/0a1b2c3d-1111-2222-3333-444455556666">Slides</a> <a href="x/y.pdf?v=1">a</a> '
            '<a href="/about">no</a> <script>var d={"Url":"https:\\/\\/s201.q4cdn.com\\/583395453\\/files\\/content_files\\/Q3.pdf"}</script>'
            '<img src="https://s2.q4cdn.com/510812146/files/design/logo.png">')
    got = A.ir_links(html, "https://investors.example.com/events/")
    assert got == {"https://investors.example.com/static-files/0a1b2c3d-1111-2222-3333-444455556666",
                   "https://investors.example.com/events/x/y.pdf?v=1",
                   "https://s201.q4cdn.com/583395453/files/content_files/Q3.pdf"}, got


def test_long_text_keeps_head_and_tail():
    t = "A" * 400_000 + "IT IS ORDERED"
    c = common.clip(t)
    assert c.startswith("A") and c.endswith("IT IS ORDERED") and "characters omitted" in c
    assert len(c) < common.MAX_TEXT + 100
    assert common.clip("short") == "short"


def test_additions_are_merged_into_the_watch_list():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "config", "additions"))
        open(os.path.join(d, "config", "watchlist.yaml"), "w").write("dockets: {LA: [U-1]}\nparties: [Google]\n")
        open(os.path.join(d, "config", "additions", "a.yaml"), "w").write("dockets: {LA: [U-2, U-1], MO: [EA-1]}\nparties: [EdgeConneX]\nwatch_pages: [x]\n")
        open(os.path.join(d, "config", "additions", "bad.yaml"), "w").write(": : :\n- [")
        cfg = watchcfg.load(d)
        assert cfg["dockets"] == {"LA": ["U-1", "U-2"], "MO": ["EA-1"]} and cfg["parties"] == ["Google", "EdgeConneX"]
        assert "watch_pages" not in cfg, "only dockets and parties are merged"


def test_the_live_watch_list_loads_with_additions():
    cfg = watchcfg.load(ROOT)
    assert "ER27-526" in cfg["dockets"]["FERC"] and len(cfg["ir_pages"]) >= 16
    for p in cfg["ir_pages"]:
        assert p["url"].startswith("https://") and all(u.startswith("https://") for u in p.get("more") or [])


class _Resp:
    def __init__(self, text="", data=None):
        self.text, self._data = text, data

    def json(self):
        return self._data


class _Http:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    def get(self, url, **kw):
        self.calls.append((url, kw.get("params")))
        return self.resp(url, kw.get("params")) if callable(self.resp) else self.resp


class _Ctx:
    def __init__(self, cfg, http, since="2026-11-20"):
        self.cfg, self.http, self.since, self.sub, self.notes, self.state = cfg, http, since, {}, [], {}

    def record(self, sid, status, note=""):
        self.sub[sid] = {"status": status, "note": note}

    def log(self, msg):
        self.notes.append(msg)


TX_PAGE = """<table><tr><th>Control</th><th>Filings</th><th>Utility</th><th>Description</th></tr>
<tr><td><strong><a href="/search/filings/?ControlNumber=60513&amp;UtilityType=E">60513</a></strong></td><td> 1 </td>
 <td> LUPINUS SOLAR, LLC </td><td> APPLICATION OF LUPINUS SOLAR, LLC FOR A POWER GENERATION COMPANY REGISTRATION </td></tr>
<tr><td><strong><a href="/search/filings/?ControlNumber=60524&amp;UtilityType=E">60524</a></strong></td><td> 1 </td>
 <td> PUC OPDM </td><td> COMPLIANCE FILING FOR DOCKET NO. 59399 (JOINT APPLICATION OF COMANCHE PEAK POWER COMPANY LLC AND AMAZON DATA SERVICES, INC.) </td></tr>
<tr><td><strong><a href="/search/filings/?ControlNumber=58481&amp;UtilityType=E">58481</a></strong></td><td> 1 </td>
 <td> ONCOR </td><td> ALREADY WATCHED </td></tr></table>"""


def test_texas_new_dockets_skip_registrations_and_watched_numbers():
    ctx = _Ctx({"dockets": {"TX": ["58481"]}}, _Http(_Resp(text=TX_PAGE)))
    out = A._tx_new_dockets(ctx)
    assert [i["docket"] for i in out] == ["60524"], out
    it = out[0]
    assert it["id"] == "TXDKT:60524" and it["meta"]["new_docket"] and it["fetch"] == [{"tx_item": ["60524", "1"]}]
    assert "AMAZON DATA SERVICES" in it["title"] and it["entity"] == "PUC OPDM"
    assert ctx.sub["new_dockets"]["status"] == "ok" and "3 listed, 1 offered" in ctx.sub["new_dockets"]["note"]
    params = ctx.http.calls[0][1]
    assert params["ItemNumber"] == 1 and params["DateFiledFrom"].startswith("11/20/2026")


def test_texas_new_dockets_empty_page_is_a_suspect_zero_not_ok():
    ctx = _Ctx({"dockets": {"TX": []}}, _Http(_Resp(text="<html>No search criteria specified</html>")))
    assert A._tx_new_dockets(ctx) == [] and ctx.sub["new_dockets"]["status"] == "suspect_zero"


def test_georgia_new_dockets_are_listed_once_and_routine_matters_dropped():
    rows = [{"recordType": "Docket", "id": 57454, "title": "Georgia Power Company's 2027 CARES RFP", "status": "Open",
             "docketDate": "2026-11-25T00:00:00", "companyName": "Georgia Power Company"},
            {"recordType": "Docket", "id": 57436, "title": "Request for Transfer of Retail Electric Service",
             "description": "Sawnee EMC ...", "docketDate": "2026-11-26T00:00:00"},
            {"recordType": "Docket", "id": 55378, "title": "watched", "docketDate": "2026-11-27T00:00:00"},
            {"recordType": "Docket", "id": 50000, "title": "old", "docketDate": "2026-09-01T00:00:00"}]
    ctx = _Ctx({"dockets": {"GA": ["55378"]}}, _Http(_Resp(data={"resultsItems": rows})))
    out = A._ga_new_dockets(ctx)
    assert [i["id"] for i in out] == ["GADKT:57454"], out
    assert len(ctx.http.calls) == len(A.GA_NEW_QUERIES) and out[0]["url"].endswith("docketId=57454")


def test_a_timed_out_adapter_keeps_what_it_gathered():
    def adapter(ctx):
        items = [{"id": "TX:1"}, {"id": "TX:2"}]
        raise run.Timeout()
    adapter.__code__ = adapter.__code__.replace(co_filename="/x/collector/adapters.py")
    try:
        adapter(None)
    except run.Timeout as e:
        assert [i["id"] for i in run.salvage(e.__traceback__)] == ["TX:1", "TX:2"]
    try:
        raise run.Timeout()
    except run.Timeout as e:
        assert run.salvage(e.__traceback__) == []


def test_auto_watch_takes_a_new_docket_that_names_a_party_or_the_subject():
    with tempfile.TemporaryDirectory() as d:
        old = run.AUTO_WATCH
        run.AUTO_WATCH = os.path.join(d, "auto_watch.json")
        try:
            cfg = {"dockets": {"TX": ["58481"]}}
            new = {"id": "TXDKT:60524", "jur": "TX", "docket": "60524", "title": "COMPLIANCE FILING", "meta": {"new_docket": True}}
            assert run.auto_watch(cfg, new, ["Amazon Data Services"]) == "party: Amazon Data Services"
            assert run.auto_watch(cfg, {**new, "docket": "60600", "title": "Tariff for large-load customers"}, []) == "subject: large-load"
            assert run.auto_watch(cfg, {**new, "docket": "60601", "title": "Fuel factor"}, []) is None
            assert run.auto_watch(cfg, {**new, "docket": "58481"}, ["Google"]) is None, "already watched"
            assert run.auto_watch(cfg, {**new, "meta": {}}, ["Google"]) is None, "only dockets the collector discovered"
            merged = watchcfg.merge_auto_watch({"dockets": {"TX": ["58481"]}}, run.AUTO_WATCH)
            assert merged["dockets"]["TX"] == ["58481", "60524", "60600"] and merged["_auto_watched"] == {"TX": ["60524", "60600"]}
        finally:
            run.AUTO_WATCH = old


def test_tracked_states_come_from_the_watch_list():
    import adapters2
    assert adapters2.tracked_states({"jurisdictions": {"FERC": {}, "TX": {}, "IN": {}}}) == ["IN", "TX"]
    assert adapters2.tracked_states({}) == adapters2.TRACKED_STATES


def test_watch_page_takes_a_title_from_the_accessible_name_and_honours_known_refusals():
    class C(_Ctx):
        last_status = None

        def render(self, url, wait_ms=4000):
            self.waited = wait_ms
            if "ohio" in url:
                self.last_status = 404
                return "<html>not found</html>"
            self.last_status = 200
            return ('<a class="btn" href="/news/5217" aria-label="read more from: \'Governor Announces Data Center Site\'"></a>'
                    '<a href="/news/5199"><img src="x.png"></a><a href="/feedback">website feedback</a>')
    cfg = {"watch_pages": [{"id": "gov_la", "jur": "LA", "url": "https://gov.louisiana.gov/news/", "link": "/news/\\d+", "render": True, "wait_ms": 10000},
                           {"id": "gov_oh", "jur": "OH", "url": "https://governor.ohio.gov/media/news-and-media", "render": True,
                            "refused_known": "canary search"}]}
    ctx = C(cfg, _Http(_Resp()))
    out = A.watch_pages(ctx)
    assert [(i["url"], i["title"]) for i in out] == [("https://gov.louisiana.gov/news/5217", "Governor Announces Data Center Site")], out
    assert ctx.sub["gov_la"]["status"] == "ok" and ctx.sub["gov_oh"]["status"] == "refused_known" and "canary search" in ctx.sub["gov_oh"]["note"]


def test_robots_wildcard_rules_are_enforced():
    from common import Robots
    r = Robots()
    r.parse(["User-agent: *", "Disallow: /private/", "Disallow: /*.pdf$", "Disallow: /search/*?q=", "Allow: /search/public/*?q=",
             "", "User-agent: BlueOwl-RegTracker", "Disallow: /only-us/*"])
    other = "SomeBot/1.0"
    assert not r.can_fetch(other, "https://h/a.pdf") and r.can_fetch(other, "https://h/a.pdfx")
    assert not r.can_fetch(other, "https://h/search/x?q=1") and r.can_fetch(other, "https://h/search/public/x?q=1")
    assert not r.can_fetch(other, "https://h/private/x") and r.can_fetch(other, "https://h/ok")
    us = "BlueOwl-RegTracker/4.0 (+contact)"
    assert not r.can_fetch(us, "https://h/only-us/a") and r.can_fetch(us, "https://h/a.pdf"), "our own group replaces the * group"
    plain = Robots()
    plain.parse(["User-agent: *", "Disallow: /x/"])
    assert plain.wild == {} and plain.can_fetch(other, "https://h/y") and not plain.can_fetch(other, "https://h/x/1")


NOTICE = """DEPARTMENT OF ENERGY
Federal Energy Regulatory Commission
Combined Notice of Filings #1

    Take notice that the Commission received the following electric rate
filings:
    Docket Numbers: ER26-3515-002.
    Applicants: PJM Interconnection, L.L.C.
    Description: Compliance filing: Compliance Filing re Co-Located Load
in Docket No. EL25-49 to be effective 12/31/9998.
    Filed Date: 11/20/26.
    Accession Number: 20261120-5123.
    Comment Date: 5 p.m. ET 12/11/26.
    Docket Numbers: ER27-610-000.
    Applicants: Entergy Arkansas, LLC.
    Description: Sec. 205(d) Rate Filing: Service Agreement with Amazon
Data Services, Inc. to be effective 1/1/2027.
    Filed Date: 11/20/26.
    Accession Number: 20261120-5140.
    Comment Date: 5 p.m. ET 12/11/26.
    Docket Numbers: ER27-611-000; ER27-612-000.
    Applicants: Some Wind Farm, LLC.
    Description: Baseline eTariff Filing: Market-Based Rate Application to be effective 1/20/2027.
    Filed Date: 11/20/26.
    Accession Number: 20261120-5141.
    Comment Date: 5 p.m. ET 12/11/26.
    Docket Numbers: ER10-2835-010.
    Applicants: Google Energy LLC. [[Page 74552]]
    Description: Notice of Change in Status of Google Energy LLC.
    Filed Date: 11/20/26.
    Accession Number: 20261120-5149.
    Comment Date: 5 p.m. ET 12/11/26.
    Docket Numbers: CP27-12-000.
    Applicants: A Pipeline Company serving a data center.
    Description: Application for a certificate.
    Filed Date: 11/20/26.
    Accession Number: 20261120-5150.
    Comment Date: 5 p.m. ET 12/11/26.
"""


def test_ferc_combined_notice_entries_are_parsed_and_filtered_to_the_beat():
    es = A.parse_combined_notice(NOTICE)
    assert [e["accession"] for e in es] == ["20261120-5123", "20261120-5140", "20261120-5141", "20261120-5149", "20261120-5150"]
    assert es[3]["applicants"] == "Google Energy LLC", "page markers are dropped"
    assert es[0]["dockets"] == ["ER26-3515"] and es[0]["filed"] == "2026-11-20" and "Co-Located Load in Docket" in es[0]["description"]
    assert es[2]["dockets"] == ["ER27-611", "ER27-612"] and es[0]["comment"].endswith("12/11/26")

    def resp(url, params):
        if "documents.json" in url:
            return _Resp(data={"results": [{"document_number": "2026-25001", "title": "Combined Notice of Filings #1",
                                            "html_url": "https://www.federalregister.gov/d/2026-25001",
                                            "raw_text_url": "https://www.federalregister.gov/documents/full_text/text/2026/11/27/2026-25001.txt",
                                            "publication_date": "2026-11-27"}]})
        return _Resp(text=NOTICE)
    ctx = _Ctx({"dockets": {"FERC": ["ER26-3515", "EL25-49"]}, "parties": ["Amazon Data Services", "Google"]}, _Http(resp))
    out = A.ferc_combined_notices(ctx, {})
    assert [(i["id"], i["meta"]["why"]) for i in out] == [("FERC:20261120-5123", "watched docket ER26-3515"),
                                                         ("FERC:20261120-5140", "party Amazon Data Services")], out
    assert out[0]["kind"] == "filing" and "new_docket" not in out[0]["meta"] and out[1]["meta"]["new_docket"] is True
    assert out[1]["docket"] == "ER27-610" and out[1]["fetch"] == [] and out[1]["url"].endswith("accession_num=20261120-5140")
    note = ctx.sub["ferc_combined_notices"]["note"]
    assert "1 notices since 2026-11-09, 5 filings listed, 2 kept (catch-up run)" in note, note   # a gas docket and a marketing affiliate's status notice are not on the beat
    assert ctx.state.get("combined_notices_caught_up"), "the catch-up is done once"
    assert dict(ctx.http.calls[0][1])["conditions[publication_date][gte]"] == "2026-11-09"
    A.ferc_combined_notices(ctx, {})
    assert dict(ctx.http.calls[-2][1])["conditions[publication_date][gte]"] == "2026-11-20", "then the usual window"
    assert "(catch-up run)" not in ctx.sub["ferc_combined_notices"]["note"]



def test_doc_yield_tags_jurisdictions_routed_to_the_manual_pass():
    # 2026-12-22: Arizona's documents are the manual pass's job (watchlist.yaml documents: manual)
    state, health = {}, {"doc_yield": {"AZ": {"docs": 3, "text": 0, "blocked": 3, "error": 0},
                                       "GA": {"docs": 2, "text": 0, "blocked": 2, "error": 0}}}
    run.note_doc_yield(state, health, routed={"AZ"})
    by = {p["jur"]: p for p in health["doc_yield_problems"]}
    assert by["AZ"].get("routed") == "manual" and "routed" not in by["GA"] and state["yield_failures"]["AZ"] == 1

if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
