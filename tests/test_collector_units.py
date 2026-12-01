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


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
