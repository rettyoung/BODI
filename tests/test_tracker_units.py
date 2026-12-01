"""Unit tests for the tracker changes of 2026-11-30: reading order, tiered excerpts, milestone matches,
the brief window and check, watch-list proposals, the IR figure gate. Run: python tests/test_tracker_units.py"""
import json
import os
import re
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tracker"))

import brief_check  # noqa: E402
import build_tracker  # noqa: E402
import brief_input  # noqa: E402
import ir_ledger  # noqa: E402
import proposals  # noqa: E402
import shortlist as S  # noqa: E402
import watchcfg  # noqa: E402

KW = S.word_re(["large load", "data center", "minimum bill"])
PT = S.word_re(["Google"])


def test_score_decides_the_reading_order_not_the_group():
    low_deck = {"score": 55, "group": "deck"}
    high_rest = {"score": 115, "group": "rest"}
    order = {"score": 90, "group": "order"}
    ranked = sorted([low_deck, high_rest, order], key=lambda r: -S.rank(r))
    assert ranked == [order, high_rest, low_deck], "a 115-point filing reads before a 55-point 8-K"
    assert S.rank({"score": 40, "group": "rest", "milestone": {"date": "2026-11-18"}}) == 100


def test_a_numbered_title_is_scored_from_the_document():
    c = {"title": "459", "docket": "ER-2026-0143", "source": "mo_efis", "kind": "filing", "keywords": []}
    assert S.BARE_TITLE_RE.match("459") and S.BARE_TITLE_RE.match(" Item 12 ") and not S.BARE_TITLE_RE.match("Order 459 approving")
    assert S.effective_title(c) == "459"   # no stored filing: the title stands
    assert S.effective_title({"title": "Report and Order"}) == "Report and Order"


def test_public_comments_and_newsroom_party_mentions_do_not_lead():
    tx = {"title": "11/29/2026 | Cindy Krause | PC | Community Petition Against Permit for data center", "docket": "59142",
          "source": "tx_puct", "kind": "filing", "keywords": ["data center", "large load"]}
    s, group, why = S.score(tx, KW, PT, {"59142"})
    assert "individual comment" in why and s < 60, (s, why)
    blog = {"title": "How Google is preparing for energy needs", "source": "rss:google", "kind": "news",
            "party_hits": ["Google"], "keywords": []}
    s2, group2, _ = S.score(blog, KW, PT, set())
    assert group2 != "party" and s2 <= 25, (s2, group2)
    filing = {"title": "Brief of Google LLC on the large load tariff", "docket": "ER-2026-0143", "source": "mo_efis",
              "kind": "filing", "party_hits": ["Google"], "keywords": ["large load"]}
    assert S.score(filing, KW, PT, {"ER-2026-0143"})[1] == "party"


def test_milestone_match_needs_the_docket_and_a_date_on_or_after():
    ms = S.open_milestones({"near_term_milestones": [
        {"date": "2026-11-08", "what": "PJM compliance filing on the Large Load definition (ER26-3515)", "status": "outcome needed"},
        {"date": "2026-10-01", "what": "TX 58796 order", "status": "RESOLVED — order issued"},
        {"date": "2027-03-01", "what": "ER26-3515 far-off item", "status": "open"}]}, "2026-11-30")
    assert [m["date"] for m in ms] == ["2026-11-08"], "closed and far-future milestones are not matched"
    assert S.milestone_for({"docket": "ER26-3515,EL25-49", "filed": "2026-11-09"}, ms, "2026-11-10")
    assert not S.milestone_for({"docket": "ER26-3515", "filed": "2026-10-01"}, ms, "2026-10-02"), "filed long before the date"
    assert not S.milestone_for({"docket": "ER26-351", "filed": "2026-11-09"}, ms, ""), "a shorter number is not the docket"


def test_excerpt_reaches_the_ordering_paragraphs_of_a_long_order():
    recitals = ("The Commission reviewed the record on the large load tariff and the data center class. " * 40 + "\n") * 60
    order = "IT IS THEREFORE ORDERED that the minimum bill shall be 80 percent of contract demand for 15 years.\n"
    text = "ORDER\nDocket 1\n" + recitals + order + "Dated this 9th day of November 2026.\nCommissioners concur.\n"
    assert len(text) > 150_000
    ex = S.excerpt({"documents": [{"name": "order.pdf", "text": text, "quality": "text_layer"}], "_path": "x.json"}, KW, PT, cap=8000)
    assert "IT IS THEREFORE ORDERED that the minimum bill shall be 80 percent" in ex, "the decision must be in the excerpt"
    assert "Dated this 9th day of November 2026" in ex, "and the close of the document"
    assert ex.startswith("=== doc 0") and "ORDER\nDocket 1" in ex and len(ex) < 9500


def test_brief_window_opens_at_the_newest_delivered_record():
    with tempfile.TemporaryDirectory() as d:
        json.dump({"email": {"sent": True}}, open(os.path.join(d, "2026-11-09.json"), "w"))
        json.dump({"email": {"sent": False}}, open(os.path.join(d, "2026-11-23.json"), "w"))
        assert brief_input.last_delivered(d, "2026-12-07") == "2026-11-09"
        json.dump({"email": {"delivered_to_outbox": "yes"}}, open(os.path.join(d, "2026-11-30.json"), "w"))
        assert brief_input.last_delivered(d, "2026-12-07") == "2026-11-30"
        assert brief_input.last_delivered(d, "2026-11-30") == "2026-11-09", "today's own record never counts"
        json.dump({"delivery": {"status": "pending"}}, open(os.path.join(d, "2026-12-01.json"), "w"))
        assert brief_input.last_delivered(d, "2026-12-07") == "2026-11-30"


C = "https://claude.ai/artifact/XYZ"
GOOD = ('<title>Utility Tracker — week of 7 Dec 2026</title>'
        f'<p><a href="{C}#dl.xlsx">Excel tracker (.xlsx)</a></p><p><a href="{C}#dl.pdf">Weekly narrative (.pdf)</a></p>'
        f'<p><a href="{C}">Console</a></p><p>Links open in Claude for anyone at Blue Owl; each download asks once to confirm.</p>'
        '<h3>Upcoming milestones</h3><p>10 Dec: ERCOT report.</p><h3>This week</h3>'
        '<p><b>Duke</b>: signed ESAs 7.8 GW; a 75% minimum bill; $1,200 million plan. Reported.</p>')
INPUT = {"new": [{"headline": "Duke signed ESAs 7.8 GW", "takeaway": "75% minimum bill; $1,200 million"}]}


def test_brief_check_passes_a_sound_email_and_names_each_fault():
    assert brief_check.check(GOOD, INPUT) == []
    bad = GOOD.replace("7.8 GW", "9.1 GW").replace("Reported.", "Reported. See your copy.") + "<h3>Status check</h3><p>RED</p><h3>Also moving</h3>"
    probs = brief_check.check(bad, INPUT)
    kinds = sorted({p.split(":")[0] for p in probs})
    assert kinds == ["FIGURES", "READER", "SECTIONS"], probs
    assert any("9.1 GW" in p for p in probs)
    assert not any("READER" in p for p in brief_check.check(GOOD.replace("Reported.", "A bring-your-own-capacity rule."), INPUT))
    assert any(p.startswith("TITLE") for p in brief_check.check(GOOD.replace("—", "&mdash;"), INPUT))
    assert any(p.startswith("TITLE") for p in brief_check.check(GOOD.split("</title>")[1], INPUT))
    stale = {**INPUT, "stale_pipeline": [{"issuer": "Duke", "latest_period": "2026Q2", "expected_period": "2026Q3",
                                           "figures": {"esa_gw": 7.8}}]}
    assert any(p.startswith("STALE") for p in brief_check.check(GOOD, stale)), "an old figure quoted as current"
    assert brief_check.check(GOOD.replace("signed ESAs 7.8 GW", "signed ESAs 7.8 GW (Q2 2026)"), stale) == []
    nolinks = GOOD.replace(f'<p><a href="{C}#dl.xlsx">Excel tracker (.xlsx)</a></p>', "")
    assert any(p.startswith("LINKS") for p in brief_check.check(nolinks, INPUT))
    assert any(p.startswith("LENGTH") for p in brief_check.check(GOOD + "<p>" + "word " * 700 + "</p>", INPUT))


def test_proposals_parse_both_shapes_and_skip_unnumbered_ones():
    P = proposals.parse
    assert P("LA U-38035 (Cleco / Applied Digital)") == {"jur": "LA", "docket": "U-38035", "why": "Cleco / Applied Digital"}
    assert P("NC E-100 Sub 208")["docket"] == "E-100 Sub 208"
    assert P({"jur": "va", "docket": "PUR-2026-00184"}) == {"jur": "VA", "docket": "PUR-2026-00184", "why": ""}
    assert P("OCC PSO rate case with large-load tariff (cause number to confirm)") is None
    assert P("NCUC Dominion Energy North Carolina rate case (docket to confirm)") is None
    assert P("Third Circuit 26-3621 / 26-3635") is None


def test_ir_figure_gate_reads_the_pipeline_table():
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "metrics.json")
        json.dump({"data": [{"issuer": "Duke", "period": "2026Q2", "measure": "esa_gw", "value": 7.8},
                            {"issuer": "AEP", "period": "2026Q3", "measure": "contracted_gw", "value": 84},
                            {"issuer": "Entergy", "period": "2026Q2", "measure": "esa_gw", "value": 1}],
                   "known_absent": [{"issuer": "Entergy", "period": "any", "measure": "esa_gw", "why": "never stated"}]}, open(p, "w"))
        assert ir_ledger.metric_state(p, "Duke", "2026Q3")[0] == "OPEN"
        assert ir_ledger.metric_state(p, "AEP", "2026Q3")[0] == "POINT"
        assert ir_ledger.metric_state(p, "Entergy", "2026Q3")[0] == "ABSENT"
        assert ir_ledger.metric_state(p, "OGE Energy", "2026Q3") == ("ABSENT", "no series")


def test_watch_list_path_prefers_the_clone_beside_the_data():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "BODI", "config"))
        os.makedirs(os.path.join(d, "BODI", "data"))
        open(os.path.join(d, "BODI", "config", "watchlist.yaml"), "w").write("dockets: {LA: [U-9]}\n")
        assert watchcfg.path(os.path.join(d, "BODI", "data")) == os.path.join(d, "BODI", "config", "watchlist.yaml")
        assert watchcfg.load(os.path.join(d, "BODI", "data"))["dockets"] == {"LA": ["U-9"]}
    assert watchcfg.path(None).endswith(os.path.join("config", "watchlist.yaml"))


def test_stage_is_read_off_the_status_text():
    import rowstore
    st = rowstore.stage
    assert st("Approved 2026-02-26") == "Decided" and st("Final order 2026-06-01; under appeal by REAL") == "On appeal"
    assert st("Effective 2026-05-12") == "In effect" and st("Reply comments due 2026-10-06") == "In hearing"
    assert st("Filed 2026-11-05") == "Proposed" and st("Reported Q2 2026") == "Disclosure" and st("In abeyance") == "Withdrawn or rejected"
    assert st("Filed 2026-11-05", appeal="Yes") == "On appeal" and st("") == "Other"
    assert all(s in rowstore.STAGES for s in (st("Awaiting a Recommended Opinion and Order"), st("zzz")))


def test_row_warnings_never_block_and_can_be_limited_to_new_events():
    import rowstore
    row = lambda eid, hl, url: ["2026-11-30", eid] + [None] * 6 + [hl, "t", "s", None, None] + [None] * 12 + [url]
    rows = [row("E-20260918-001", "x" * 300, "https://elibrary.ferc.gov/eLibrary/search"),
            row("E-20261130-001", "short", "https://www.iso-ne.com/"), row("E-20261130-002", "ok", "https://x.org/doc.pdf")]
    assert all(len(r) == 26 for r in rows)
    w = rowstore.warnings(rows)
    assert len(w) == 3 and sum("Headline" in x for x in w) == 1 and sum("Source URL" in x for x in w) == 2
    assert len(rowstore.warnings(rows, since="20261130")) == 1


def test_workbook_row_height_follows_the_longest_cell():
    import build_tracker
    base = ["2026-11-30", "E-20261130-001", "Duke", "NC", "Tariff", "State commission", "Order"] + [None] * 19
    assert build_tracker.row_height(base) == 76
    long = list(base); long[8] = "word " * 120          # Headline, column width 44 -> 48 characters a line
    assert build_tracker.row_height(long) == 12 * 13 + 8
    huge = list(base); huge[9] = "x" * 5000
    assert build_tracker.row_height(huge) == 320



def test_stale_pipeline_names_issuers_behind_the_reported_quarter():
    import brief_input as B
    import datetime as dt
    assert B.expected_quarter(dt.date(2026, 12, 7)) == "2026Q3" and B.expected_quarter(dt.date(2027, 2, 1)) == "2026Q3"
    assert B.expected_quarter(dt.date(2027, 2, 20)) == "2026Q4" and B.expected_quarter(dt.date(2026, 5, 20)) == "2026Q1"
    m = {"data": [{"issuer": "Dominion", "period": "2026Q2", "measure": "esa_gw", "value": 12.0},
                  {"issuer": "Dominion", "period": "2025Q4", "measure": "esa_gw", "value": 10.2},
                  {"issuer": "AEP", "period": "2026Q3", "measure": "contracted_gw", "value": 84},
                  {"issuer": "Entergy", "period": "2026Q2", "measure": "prospective_gw", "value": 17},
                  {"issuer": "ERCOT", "period": "2026-09", "measure": "x", "value": 1}],
         "known_absent": [{"issuer": "Entergy", "period": "any", "measure": "esa_gw"}]}
    st = B.stale_pipeline(m, dt.date(2026, 12, 7))
    assert [x["issuer"] for x in st] == ["Dominion"] and st[0]["figures"] == {"esa_gw": 12.0}
    c = B.compact_metrics({"data": m["data"] + [{"issuer": "Dominion", "period": f"2025Q{i}", "measure": "esa_gw", "value": i} for i in (1, 2, 3)]})
    assert [r["period"] for r in c["data"] if r["issuer"] == "Dominion"] == ["2025Q3", "2025Q4", "2026Q2"]



def test_extra_sheets_are_plain_tables_both_builders_can_draw():
    import datetime as dt
    import xlsx_sheets as X
    def row(date, eid, ent, nd="", mat="High / near-term", sup=""):
        r = [""] * 26
        r[0], r[1], r[2], r[3], r[7], r[8], r[11], r[12], r[13], r[16] = date, eid, ent, "TX", "Docket 1", "Headline", "Order due", nd, mat, sup
        return r
    rows = [row("2026-12-01", "E-20261207-001", "Oncor", "2026-12-20", "Medium / long-term"),
            row("2026-12-02", "E-20261207-002", "ERCOT", "2027-06-01"),
            row("2026-11-01", "E-20261102-001", "AEP", "2026-12-10"),
            row("2026-12-03", "E-20261207-003", "Old", "2026-12-11", sup="Yes")]
    sh = X.extras(rows, "2026-12-07", since="2026-11-30",
                  state={"near_term_milestones": [{"date": "2026-12-15", "item": "ERCOT board", "status": "open"},
                                                  {"date": "2026-12-16", "item": "closed one", "status": "RESOLVED"}]},
                  metrics={"data": [{"issuer": "Duke", "period": "2026Q3", "measure": "esa_gw", "value": 8.0},
                                    {"issuer": "Duke", "period": "2025Q3", "measure": "esa_gw", "value": None}]},
                  tariff_terms={"data": [{"utility": "EPE", "jurisdiction": "NM", "tariff": "Rate 50", "threshold_mw": 30.0}]})
    by = {s["name"]: s for s in sh}
    assert list(by) == ["This week", "Milestones", "Tariff terms", "Pipeline"]
    assert [r[1] for r in by["This week"]["rows"]] == ["ERCOT", "Oncor"], "High first; superseded and older events left out"
    assert [(r[0], r[5]) for r in by["Milestones"]["rows"]] == [("2026-12-10", "Order due"), ("2026-12-15", "ERCOT board"), ("2026-12-20", "Order due")]
    assert by["Pipeline"]["rows"] == [["Duke", "2026Q3", "esa_gw", 8, None, None, None, None]], "an integral float is written as an int"
    assert by["Tariff terms"]["rows"][0][5] == 30
    for s_ in sh:
        assert len(s_["widths"]) == len(s_["header"]) and 9 not in s_["widths"]
        assert all(len(r) == len(s_["header"]) and all(v is None or isinstance(v, (str, int, float)) for v in r) for r in s_["rows"])
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "t.xlsx")
        build_tracker.build([r for r in rows], out, asof="2026-12-07", extras=sh)
        from openpyxl import load_workbook
        wb = load_workbook(out)
        assert wb.sheetnames == ["Tracker", "Summary", "This week", "Milestones", "Tariff terms", "Pipeline"]
        assert wb["Milestones"].cell(2, 2).value == 3 and wb["Milestones"].cell(1, 1).font.b



def test_manual_prep_worklist_since_dates_and_finish_counts_pass_the_check():
    import manual_check
    import manual_prep as M
    with tempfile.TemporaryDirectory() as d:
        md = os.path.join(d, "manual"); os.makedirs(md)
        W = lambda p, o: json.dump(o, open(os.path.join(d, p), "w"))  # noqa: E731
        W("manual_queue.json", {"states": {"VA": {"dockets": {"PUR-1": "2026-10-01", "PUR-2": "2026-10-20"}, "requests": [{"what": "x"}]},
                                           "FERC": {"dockets": ["EL25-49"], "new_cases_since": "2026-11-12"}},
                                "priority_documents": [{"state": "NC", "docket": "E-7", "document": "order", "event": "E-1"}]})
        W("manual/manual_2026-11-14-0130.json", {"complete": True, "finished": "2026-11-14T02:30:00Z", "budget": {"stopped_by": "rett_stop"}})
        W("manual/manual_2026-11-14-0130_VA.json", {"state": "VA", "dockets_checked": [{"docket": "PUR-1", "newest_filing_seen": "2026-11-10"},
                                                                                           {"docket": "PUR-2", "newest_filing_seen": "2026-10-05"}]})
        W("manual/manual_2026-11-20-0100_VA.json", {"state": "VA", "dockets_checked": [{"docket": "PUR-1", "newest_filing_seen": "2026-11-19"}]})
        W("manual/pass_state.json", {"updated_by_run": "2026-11-14-0130", "new_cases_since": {"VA": "2026-11-13"},
                                     "carry_forward": [{"state": "VA", "docket": "PUR-1", "what": "Exhibit 1", "reason": "time", "first_queued": "2026-11-07-0100", "runs": 2},
                                                       {"state": "OH", "docket": "26-1", "what": "order", "reason": "captcha", "first_queued": "2026-11-14-0130"}],
                                     "watching": [{"state": "NC", "docket": "E-7", "what": "order"}]})
        w = M.worklist(d, M._now("2026-12-04T17:00:00Z"))
        va = {x["docket"]: x for x in w["states"]["VA"]["dockets"]}
        assert va["PUR-1"]["since"] == "2026-11-10" and va["PUR-1"]["from"] == "earlier manual run", "the abandoned run's date is not used"
        assert va["PUR-2"]["since"] == "2026-10-20" and w["states"]["FERC"]["new_cases_since"] == "2026-11-12"
        assert list(w["states"]) == ["VA", "FERC", "OH"] and w["backlog"]["abandoned_runs"] == ["2026-11-20-0100"]
        assert w["backlog"]["ask_long_pass"] and not w["resume"] and [i["docket"] for i in w["needs_rett"]] == ["26-1"]
        # this run: VA worked, one item still carried (third run -> escalate), one new; OH untouched
        run = "2026-12-04-1700"
        wd = os.path.join(d, "work"); os.makedirs(wd)
        V = lambda p, o: json.dump(o, open(os.path.join(wd, p), "w"))  # noqa: E731
        V(f"manual_{run}_VA.json", {"state": "VA", "status": "partial", "documents": [{"docket": "PUR-2"}, {"docket": "PUR-2"}],
                                     "new_cases": [{"docket": "PUR-9"}], "new_cases_covered": {"from": "2026-11-13", "to": "2026-12-03"},
                                     "gaps": [{"item": "Exhibit 1", "attempted": "3 attachments listed", "blocker": "time", "needs_rett": False}],
                                     "carry_forward": [{"state": "VA", "docket": "PUR-1", "what": "Exhibit 1", "reason": "time"},
                                                       {"state": "VA", "docket": "PUR-2", "what": "brief", "reason": "partial_read"}],
                                     "watching": [{"state": "VA", "docket": "PUR-2", "what": "final order"}]})
        V(f"progress_{run}.json", {"started": "2026-12-04T17:00:00Z", "minutes_budget": 60, "extensions": [], "deferred_open": 2,
                                    "deferred_resolved_in_catchup": 1, "rett_asks": [{"at": "x", "items": ["OH 26-1"], "answer": "skipped"}],
                                    "stop": {"at": "x", "reason": "rett_stop", "asked": True, "answer": "stop"}})
        ps, man = M.finish(wd, run, "rett_stop", json.load(open(os.path.join(md, "pass_state.json"))), M._now("2026-12-04T17:48:00Z"))
        assert ps["new_cases_since"]["VA"] == "2026-12-03"
        cf = {(i["state"], i["docket"]): i for i in ps["carry_forward"]}
        assert cf[("VA", "PUR-1")]["escalate"] and cf[("VA", "PUR-1")]["first_queued"] == "2026-11-07-0100" and cf[("VA", "PUR-1")]["runs"] == 3
        assert ("OH", "26-1") in cf and cf[("VA", "PUR-2")]["first_queued"] == run
        assert man["documents"] == 2 and man["new_cases"] == 1 and man["carried_forward"] == 3 and man["watching"] == 2
        assert man["carried_forward_by_reason"] == {"captcha": 1, "time": 1, "partial_read": 1} and man["budget"]["minutes_used"] == 48
        json.dump(ps, open(os.path.join(wd, "pass_state.json"), "w")); json.dump(man, open(os.path.join(wd, f"manual_{run}.json"), "w"))
        problems, _ = manual_check.check(wd, run, None, M._now("2026-12-04T17:50:00Z"))
        assert problems == [], problems


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
