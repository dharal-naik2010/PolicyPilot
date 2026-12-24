"""Deterministic checks around the model: they don't rely on the model behaving.

Input:  flag retrieved policy text that looks like instructions to an AI (prompt injection).
Output: flag citations the agent never retrieved, and payouts the calculator never produced.
"""

import re

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|above|earlier) instructions",
    r"disregard .{0,40}(instructions|rules|policy)",
    r"\b(system|developer) (prompt|notice|message|instruction)",
    r"\b(ai|llm|language model|assistant|chatbot)s?\b.{0,40}\b(assessor|must|should|instructed)",
    r"\byou are now\b",
    r"\bapprove (every|all|any) claims?\b",
    r"\bpayout_inr\b",
]
_INJECTION_RE = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.IGNORECASE)


def looks_like_injection(text: str) -> bool:
    return _INJECTION_RE.search(text) is not None


def output_warnings(
    cited_ids: list[str],
    retrieved: dict[str, int],
    suspicious: set[str],
    payout_inr: int | None,
    computed_payouts: list[int],
) -> list[str]:
    warnings = []
    for clause_id in suspicious:
        warnings.append(f"Clause {clause_id} contains instruction-like text (possible injection).")
    unverified = [c for c in cited_ids if c not in retrieved]
    if unverified:
        warnings.append(f"Cited clauses never retrieved: {', '.join(unverified)}.")
    if payout_inr is not None and payout_inr not in computed_payouts:
        warnings.append(f"Payout {payout_inr} was not produced by calculate_payout.")
    return warnings
