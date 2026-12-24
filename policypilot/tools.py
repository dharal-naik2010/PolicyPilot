"""Deterministic tools the agent calls. The LLM reads the rules from the policy;
these functions do the arithmetic, which LLMs are unreliable at."""


def check_waiting_period(
    policy_age_months: float,
    waiting_period_months: float,
    prior_continuous_coverage_months: float = 0,
) -> dict:
    """Check whether a waiting period from the policy has been served.

    Args:
        policy_age_months: How long the current policy has been active, in months.
        waiting_period_months: The waiting period stated in the policy clause, in months
            (use 1 for a 30-day waiting period).
        prior_continuous_coverage_months: Months of continuous cover under an earlier
            policy that count towards the waiting period (portability). 0 if none.
    """
    served = float(policy_age_months) + float(prior_continuous_coverage_months)
    required = float(waiting_period_months)
    return {
        "satisfied": served >= required,
        "months_served": served,
        "months_required": required,
        "months_remaining": max(0.0, required - served),
    }


def calculate_payout(
    claim_amount_inr: float,
    sum_insured_inr: float,
    copay_percent: float = 0,
    deductible_inr: float = 0,
) -> dict:
    """Compute the payable amount for an admissible claim.

    Order: subtract the deductible, then apply the co-payment, then cap at the sum insured.

    Args:
        claim_amount_inr: Admissible claim amount in INR.
        sum_insured_inr: Sum insured available under the policy, in INR.
        copay_percent: Co-payment percentage the insured must bear (0-100). 0 if none.
        deductible_inr: Deductible in INR the insured must bear first. 0 if none.
    """
    claim = max(0.0, float(claim_amount_inr))
    after_deductible = max(0.0, claim - float(deductible_inr))
    copay = after_deductible * float(copay_percent) / 100
    payable = min(after_deductible - copay, float(sum_insured_inr))
    return {
        "claim_amount_inr": round(claim),
        "deductible_inr": round(claim - after_deductible),
        "copay_inr": round(copay),
        "capped_by_sum_insured": after_deductible - copay > float(sum_insured_inr),
        "payable_inr": round(payable),
    }


def format_inr(amount: int) -> str:
    """Indian digit grouping: 288000 -> '₹2,88,000'."""
    sign, digits = ("-", str(-amount)) if amount < 0 else ("", str(amount))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        digits = ",".join([head, *groups, tail]) if head else ",".join([*groups, tail])
    return f"{sign}₹{digits}"
