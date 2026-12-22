"""Unit tests for the changes of 2026-12-22 (Rett's review of the 21 Dec brief): manual-route cover
(coverage.py), must-include events in the email (brief_input.py, brief_check.py) and primary tariff documents
(check_run.py TARIFF_DOCS), plus the collector's routed document-yield tag. Run: python tests/test_coverage_and_inclusion.py"""
import json
import os
import sys
import tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tracker"))

import brief_check  # noqa: E402
import brief_input  # noqa: E402
import check_run  # noqa: E402
import coverage as C  # noqa: E402

CFG = os.path.join(ROOT, "config", "accepted_degradations.yaml")


def _manual(d, rid, states, per_state_docs=None, finished=None):
    json.dump({"schema": "grid-docket-manual-v1", "run_id": rid, "complete": True,
               "finished": finished or f"{rid[:10]}T02:00:00Z", "states": states},
              open(os.path.join(d, f"manual_{rid}.json"), "w"))
    for st, docs in (per_state_docs or {}).items():
        json.dump({"schema": "grid-docket-manual-v1", "run_id": rid, "state": st, "documents": docs},
                  open(os.path.join(d, f"manual_{rid}_{st}.json"), "w"))


def test_routes_load_and_name_arizona_and_ferc():
    max_age, routes, accepted = C.load_routes(CFG)
    assert max_age == 14
    assert C.route_for("AZ documents", routes)["manual_state"] == "AZ"
    assert C.route_for("doc_yield:AZ", routes)["manual_state"] == "AZ"
    assert C.route_for("ferc (eLibrary API 403, 17 runs)", routes)["manual_state"] == "FERC"
    assert C.route_for("legistar/pwcgov", routes) is None, "no manual route for Legistar: it stays a regression"


def test_arizona_is_covered_two_days_after_the_pass_and_lapses_after_fourteen():
    _, routes, _ = C.load_routes(CFG)
    with tempfile.TemporaryDirectory() as d:
        _manual(d, "2026-12-19-0046", {"AZ": "ok", "FERC": "partial", "NC": "partial"},
                {"AZ": [{"url": "u1"}, {"url": "u2"}], "FERC": [{"url": "f"}]})
        reads = C.manual_reads([d])
        run = {"steps": {"2": {"access_regressions": [{"source": "AZ documents"}, {"source": "legistar/mesa"},
                                                       {"source": "watch_pages/ferc_news"}]},
                         "6": {"counts": {"ferc_news": {"listed": 4, "read": 1}}}},
               "ACCESS_REGRESSION": ["ferc (eLibrary API 403, 17 runs)"]}
        health = {"doc_yield_problems": [{"jur": "AZ", "nights": 22, "routed": "manual"}]}
        res = C.classify(C.sources_from(run, health), routes, reads, date(2026, 12, 21), 14, run)
        cov = {c["source"] for c in res["covered"]}
        assert {"AZ documents", "doc_yield:AZ", "ferc (eLibrary API 403, 17 runs)", "watch_pages/ferc_news"} <= cov, res
        assert [f["source"] for f in res["flagged"]] == ["legistar/mesa"]
        late = C.classify(C.sources_from(run, health), routes, reads, date(2027, 1, 11), 14, run)
        assert "AZ documents" in {c["source"] for c in late["lapsed"]}, "a manual pass 23 days old no longer covers"
        # a pass that read nothing in the state does not cover it
        _manual(d, "2026-12-20-0100", {"AZ": "ok"}, {"AZ": []})
        res2 = C.classify(["AZ documents"], routes, C.manual_reads([d]), date(2026, 12, 21), 14)
        assert res2["covered"][0]["run_id"] == "2026-12-19-0046", "the empty 20 Dec read is skipped for the 19 Dec one"
        # pending until the run record exists, for the Sweep-reader route
        pend = C.classify(["watch_pages/ferc_news"], routes, reads, date(2026, 12, 21), 14, None)
        assert pend["pending"] and not pend["covered"]


def test_collector_tags_routed_jurisdictions():
    sys.path.insert(0, os.path.join(ROOT, "collector"))
    import run as R  # noqa
    state, health = {}, {"doc_yield": {"AZ": {"docs": 3, "text": 0, "blocked": 3, "error": 0},
                                       "GA": {"docs": 2, "text": 0, "blocked": 2, "error": 0}}}
    R.note_doc_yield(state, health, routed={"AZ"})
    by = {p["jur"]: p for p in health["doc_yield_problems"]}
    assert by["AZ"].get("routed") == "manual" and "routed" not in by["GA"]


def ev(**k):
    base = {"headline": "", "document": "", "instrument": "Final Order", "subject": "Rates & Cost Allocation", "takeaway": ""}
    base.update(k)
    return base


def test_must_include_rate_cases_and_large_load_approvals():
    R = brief_input.must_include_reason
    assert R(ev(headline="Pinnacle West's 8-K says the ACC approved APS's rate case on 2026-12-17 with amendments",
                subject="Large Load Customer Terms"))
    assert R(ev(headline="ACC Staff recommends approving AEPCO/Mohave Electric's 20-year ESA with Project Burro for 1,300 MW",
                instrument="Contract", subject="Commercial Activity"))
    assert R(ev(headline="The PUCT approved Amazon's ~1,200 MW load co-located with Comanche Peak",
                subject="Self-Supply & Colocation"))
    assert R(ev(headline="Ameren Missouri files a general rate case seeking $400M", instrument="Application / Petition"))
    assert R(ev(headline="DENC's rate-case stipulation creates Schedule 6LX for loads of 50 MW+",
                instrument="Settlement / Stipulation", subject="Large Load Customer Terms"))
    # a party's position, a denial, a rate case promised for later: not on their own
    assert not R(ev(headline="Google's rate-design testimony in Ameren Missouri's rate case asks for a split FAC",
                    instrument="Application / Petition"))
    assert not R(ev(headline="Microsoft asks the NCUC to reconsider curtailment", instrument="Application / Petition",
                    subject="Large Load Customer Terms"))
    assert not R(ev(headline="SOAH judges again recommend denying the Oncor 765-kV applications, cutting load by 3,571 MW",
                    instrument="Procedural Order", subject="Transmission & Delivery"))
    assert not R(ev(headline="The DESC merger settlement commits a large-load tariff in DESC's next rate case",
                    instrument="Settlement / Stipulation", subject="Large Load Customer Terms"))
    assert not R(ev(headline="The SCC set notice and comment on Dominion's amended Line Extension Policy",
                    instrument="Procedural Order", subject="Large Load Customer Terms"))


def _email(body):
    return ('<title>Utility Tracker — 21 Dec · 2 high-impact</title>'
            '<a href="https://claude.ai/artifact/X#dl.xlsx">Excel</a><a href="https://claude.ai/artifact/X#dl.pdf">PDF</a>'
            '<a href="https://claude.ai/artifact/X">Console</a><p>Links open in Claude for anyone at Blue Owl.</p>'
            '<h3>Upcoming milestones</h3><p>22 Dec — ICC.</p><h3>This week</h3>' + body + '<h3>Status check</h3><p>Amber.</p>')


def test_brief_check_requires_every_must_include_event():
    bi = {"must_include": [{"id": "E-20261221-031", "why": "large-load terms approved or recommended"},
                           {"id": "E-20261221-011", "why": "rate case decided or recommended"}],
          "new_events": [{"id": "E-20261221-031", "url": "https://docket.images.azcc.gov/E000056392.pdf"},
                         {"id": "E-20261221-011", "url": "https://www.sec.gov/x/"}]}
    bad = brief_check.check(_email('<p data-event="E-20261221-031">Burro.</p>'), bi)
    assert [p for p in bad if p.startswith("MUST_INCLUDE")] and "E-20261221-011" in " ".join(bad)
    good = brief_check.check(_email('<p data-event="E-20261221-031">Burro.</p>'
                                    '<h3>Also moving</h3><p>AZ: APS rate case <a href="https://www.sec.gov/x/">8-K</a>.</p>'), bi)
    assert not [p for p in good if p.startswith("MUST_INCLUDE")], good
    late = brief_check.check(_email('<p>x</p>').replace('<p>Amber.</p>', '<p data-event="E-20261221-031 E-20261221-011">y</p>'), bi)
    assert len([p for p in late if p.startswith("MUST_INCLUDE")]) == 2, "an id cited only inside the status check does not count"


def test_tariff_docs_flags_a_terms_document_no_row_records():
    with tempfile.TemporaryDirectory() as d:
        md = os.path.join(d, "manual", "2026-12-19-0046")
        os.makedirs(md)
        doc = {"docket": "E-01345A-25-0105", "title": "Recommended Opinion and Order - APS rate case",
               "url": "https://docket.images.azcc.gov/E000056014.pdf", "native_id": "472918 / E000056014",
               "text": "a minimum monthly demand charge, a minimum load factor of 92 percent, baseline minimum initial "
                       "contract term of 20 years, early termination liabilities"}
        motion = {"docket": "X", "title": "Microsoft's Motion for Reconsideration", "url": "https://x/1",
                  "text": "minimum bill; load factor; exit fee"}
        json.dump({"state": "AZ", "documents": [doc, motion]}, open(os.path.join(md, "manual_2026-12-19-0046_AZ.json"), "w"))
        run = {"manual_runs_ingested": ["2026-12-19-0046"], "steps": {"8.5": {}}}
        probs = []
        check_run.check_tariff_docs(run, None, os.path.join(d, "manual"), run["steps"], probs)
        assert len(probs) == 1 and "E000056014" in probs[0] and "TARIFF_DOCS" in probs[0], probs
        run["steps"]["8.5"]["no_terms_docs"] = {"E000056014": "terms recorded from the same order in E-20261228-004"}
        probs = []
        check_run.check_tariff_docs(run, None, os.path.join(d, "manual"), run["steps"], probs)
        assert probs == []


if __name__ == "__main__":
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            n += 1
            print("ok", name)
    print(f"{n} tests passed")
