import json

from evals.run import compare_to_baseline, score
from policypilot.schemas import AgentResult, Citation, Decision, Usage


def _row(case_id: str, correct: bool) -> dict:
    return {"id": case_id, "correct": correct}


def test_compare_to_baseline_lists_flipped_cases(tmp_path):
    baseline = tmp_path / "base.json"
    rows_before = [_row("a", True), _row("b", True), _row("c", False)]
    baseline.write_text(json.dumps({"summary": {"model": "m"}, "rows": rows_before}))
    now = [_row("a", True), _row("b", False), _row("c", True)]
    cmp = compare_to_baseline(now, baseline)
    assert cmp["regressions"] == ["b"]
    assert cmp["fixes"] == ["c"]
    assert cmp["baseline_accuracy"] == cmp["accuracy"] == 2 / 3


def test_score_checks_decision_citations_and_grounding():
    case = {"id": "x", "expected_decision": "reject", "must_cite": ["5.1.2"]}
    decision = Decision(
        decision="reject",
        payout_inr=None,
        citations=[
            Citation(clause_id="5.1.2", page=30, verified=True),
            Citation(clause_id="9.9", page=0, verified=False),
        ],
        justification="",
    )
    result = AgentResult(query="q", source="s", decision=decision, steps=[], usage=Usage())
    row = score(case, result)
    assert row["correct"] is True
    assert row["citation_recall"] == 1.0
    assert row["grounded"] == 0.5


def test_describe_error_names_the_quota():
    from policypilot.quota import describe_error as _describe_error

    daily = Exception("429 ... 'quotaId': 'GenerateRequestsPerDayPerProjectPerModel-FreeTier' ...")
    minute = Exception("429 ... 'quotaId': 'GenerateRequestsPerMinutePerProjectPerModel-FreeTier'")
    assert _describe_error(daily).startswith("daily quota exhausted")
    assert _describe_error(minute).startswith("per-minute quota exhausted")
    assert _describe_error(ValueError("boom")) == "ValueError: boom"


def test_star_cases_name_a_known_public_policy():
    from pathlib import Path

    from evals.run import load_cases
    from policypilot.bootstrap import KNOWN_POLICIES

    cases = load_cases(path=Path("evals/cases_star.jsonl"))
    assert len(cases) == 8
    assert {c["source"] for c in cases} <= set(KNOWN_POLICIES)
    assert len({c["id"] for c in cases}) == len(cases)
