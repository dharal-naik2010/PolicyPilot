from policypilot.agent import _build_decision
from policypilot.tools import calculate_payout, check_waiting_period


def test_waiting_period_not_served():
    r = check_waiting_period(policy_age_months=14, waiting_period_months=24)
    assert r["satisfied"] is False
    assert r["months_remaining"] == 10


def test_waiting_period_portability_credit():
    r = check_waiting_period(14, 24, prior_continuous_coverage_months=12)
    assert r["satisfied"] is True
    assert r["months_remaining"] == 0


def test_payout_applies_deductible_then_copay_then_cap():
    r = calculate_payout(320000, 500000, copay_percent=10)
    assert r["payable_inr"] == 288000 and r["copay_inr"] == 32000

    r = calculate_payout(100000, 500000, copay_percent=20, deductible_inr=10000)
    assert r["payable_inr"] == 72000  # (100000 - 10000) * 0.8

    r = calculate_payout(900000, 500000)
    assert r["payable_inr"] == 500000 and r["capped_by_sum_insured"] is True


def test_citations_are_verified_against_retrieved_clauses():
    submitted = {
        "decision": "Reject",
        "justification": "Waiting period not served.",
        "cited_clause_ids": ["5.1.2", "Clause 4.19.", "9.9.9"],
        "payout_inr": None,
        "missing_info": [],
    }
    d = _build_decision(submitted, retrieved={"5.1.2": 30, "4.19": 18})
    assert d.decision == "reject"
    assert [(c.clause_id, c.page, c.verified) for c in d.citations] == [
        ("5.1.2", 30, True),
        ("4.19", 18, True),
        ("9.9.9", 0, False),  # hallucinated citation is flagged, not trusted
    ]


def test_unknown_decision_falls_back_to_needs_more_info():
    submitted = {"decision": "maybe", "justification": "", "cited_clause_ids": []}
    assert _build_decision(submitted, retrieved={}).decision == "needs_more_info"
