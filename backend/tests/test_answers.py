from app.api.evaluations import evaluations
from app.evaluation.answers import summarize


def test_summary_separates_abstention_cases():
    source = {"path": "a.py", "start_line": 1, "end_line": 5}
    rows = [{"gold": [{"path": "a.py", "start": 3, "end": 4}], "answered": True, "rejected_claims": 1,
             "seconds": 2, "claims": [{"evidence": ["E1"]}], "sources": {"E1": source}},
            {"gold": [], "answered": False, "rejected_claims": 0, "seconds": 4, "claims": [], "sources": {}}]
    got = summarize(rows)
    assert got["abstained_when_unanswerable"] == "1/1" and got["citations_on_gold_lines"] == "1/1"


def test_stored_runs_are_listed():
    assert all(run["results"] for run in evaluations())
