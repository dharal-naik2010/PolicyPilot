"""Typed results returned by the agent."""

from typing import Literal

from pydantic import BaseModel, Field


class Citation(BaseModel):
    clause_id: str  # the policy's clause number, or "p4" for page-cited documents
    page: int
    verified: bool  # True only if the agent actually retrieved this clause


class Decision(BaseModel):
    decision: Literal["approve", "reject", "needs_more_info"]
    payout_inr: int | None = Field(description="Payable amount if approved, else null")
    citations: list[Citation]
    justification: str
    missing_info: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)  # set by guardrails, not by the model


class Step(BaseModel):
    kind: Literal["thought", "tool_call", "tool_result", "note"]
    name: str = ""
    content: str


class Usage(BaseModel):
    llm_calls: int = 0
    prompt_tokens: int = 0
    output_tokens: int = 0
    thinking_tokens: int = 0
    latency_s: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.output_tokens + self.thinking_tokens


class AgentResult(BaseModel):
    query: str
    source: str
    decision: Decision | None  # None if the agent never submitted a decision
    steps: list[Step]
    usage: Usage
    error: str | None = None
