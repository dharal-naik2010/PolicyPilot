"""Per-query log: tokens, LLM calls, latency, estimated cost, decision and guardrail warnings.

Prices come from env vars (USD per 1M tokens) so they can be set from the Gemini pricing
page; they default to 0 because the project runs on the free tier.
"""

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from policypilot.config import MODEL
from policypilot.schemas import AgentResult
from policypilot.vectorstore import is_private

LOG_PATH = Path(os.getenv("POLICYPILOT_LOG", "logs/queries.jsonl"))
PRICE_INPUT_PER_M = float(os.getenv("POLICYPILOT_PRICE_INPUT_PER_M", "0"))
PRICE_OUTPUT_PER_M = float(os.getenv("POLICYPILOT_PRICE_OUTPUT_PER_M", "0"))  # incl. thinking


def estimate_cost_usd(result: AgentResult) -> float:
    u = result.usage
    return (
        u.prompt_tokens * PRICE_INPUT_PER_M
        + (u.output_tokens + u.thinking_tokens) * PRICE_OUTPUT_PER_M
    ) / 1_000_000


def log_result(result: AgentResult) -> dict:
    u = result.usage
    record = {
        "ts": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": MODEL,
        # A private upload's name can itself be personal, so it is never logged.
        "source": "private upload" if is_private(result.source) else result.source,
        "query": result.query,
        "decision": result.decision.decision if result.decision else None,
        "payout_inr": result.decision.payout_inr if result.decision else None,
        "citations": [c.clause_id for c in result.decision.citations] if result.decision else [],
        "warnings": result.decision.warnings if result.decision else [],
        "error": result.error,
        "llm_calls": u.llm_calls,
        "prompt_tokens": u.prompt_tokens,
        "output_tokens": u.output_tokens,
        "thinking_tokens": u.thinking_tokens,
        "latency_s": round(u.latency_s, 2),
        "est_cost_usd": round(estimate_cost_usd(result), 6),
    }
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record
