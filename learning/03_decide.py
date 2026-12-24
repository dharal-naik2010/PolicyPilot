import os
from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
MODEL = "gemini-3.5-flash"
client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options=types.HttpOptions(
        retry_options=types.HttpRetryOptions(
            attempts=5
        )  # backoff 1s→2s→4s→8s with jitter; retries 429/5xx only
    ),
)

CLAUSES = """
Clause A: For all medical procedures, the policy must be active for at least 6 months from the inception date to be eligible for claims, unless it's an emergency life-threatening situation.
Clause B: Knee surgery is covered for individuals between the ages of 18 and 60 years. For individuals above 60, a special medical review is required.
Clause D: The maximum payout for knee surgery is INR 1,50,000 for policies active for 12 months or more. For policies less than 12 months old, the maximum payout is INR 1,00,000.
Clause E: Emergency medical treatments are covered from day one, irrespective of policy duration.
Clause M: The policy does not cover cosmetic surgeries.
Clause O: For policies less than 6 months old, only accidental injuries are covered for non-emergency procedures.
"""


class Decision(BaseModel):
    justification: str = Field(
        description="2-3 sentences linking the claim facts to the clauses, written before deciding"
    )
    cited_clauses: list[str] = Field(
        description="Letters of ONLY the clauses that determine the decision. Do not cite clauses that were checked but did not change the outcome."
    )
    decision: Literal["approve", "reject", "needs_more_info"] = Field(
        description="Final claim decision"
    )
    payout_inr: int | None = Field(
        description="Maximum payable amount in INR if approved, otherwise null"
    )


SYSTEM_PROMPT = """You are a health-insurance claims adjudicator.
Decide using ONLY the policy clauses provided. Cite every clause you rely on by its letter.
If a fact needed for the decision is missing from the claim, choose needs_more_info. Never assume facts."""

query = "46M, planned knee surgery (not an accident or emergency) in Pune, 3-month-old policy"

response = client.models.generate_content(
    model=MODEL,
    contents=f"POLICY CLAUSES:\n{CLAUSES}\n\nCLAIM:\n{query}",
    config=types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0,
        response_mime_type="application/json",
        response_schema=Decision,
    ),
)

decision: Decision = response.parsed
print(decision.model_dump_json(indent=2))
print("thinking tokens:", response.usage_metadata.thoughts_token_count)
