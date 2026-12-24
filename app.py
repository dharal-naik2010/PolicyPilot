"""PolicyPilot web UI: pick or upload a policy PDF, describe a claim, get a cited decision.

streamlit run app.py
"""

import os
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="PolicyPilot", page_icon="🩺", layout="wide")

# On Streamlit Community Cloud the key comes from st.secrets; locally from .env.
try:
    if "GEMINI_API_KEY" in st.secrets:
        os.environ.setdefault("GEMINI_API_KEY", st.secrets["GEMINI_API_KEY"])
except FileNotFoundError:
    pass

from google.genai import errors  # noqa: E402

from policypilot.agent import run_agent  # noqa: E402
from policypilot.bootstrap import ensure_index  # noqa: E402
from policypilot.config import DEFAULT_SOURCE, MODEL  # noqa: E402
from policypilot.quota import quota_kind  # noqa: E402
from policypilot.telemetry import log_result  # noqa: E402
from policypilot.tools import format_inr  # noqa: E402
from policypilot.vectorstore import get_clause_text, index_pdf, list_sources  # noqa: E402

UPLOAD_DIR = Path("data/uploads")
EXAMPLES = {
    "Knee replacement, 14-month policy": "46M, planned knee replacement for osteoarthritis (not an "
    "accident) in Pune. Policy is 14 months old, no earlier insurance. Not pre-existing.",
    "Knee replacement, 30-month policy, 10% co-pay": "46M, planned knee replacement for "
    "osteoarthritis. Policy is 30 months old, not pre-existing. Bill 3,20,000 INR, sum insured "
    "5,00,000 INR, 10% co-pay.",
    "Dengue in first month, ported policy": "33M, hospitalised for dengue. The policy started 20 "
    "days ago, but I ported it from my previous insurer with 2 years of continuous coverage.",
    "Cosmetic surgery": "29F, cosmetic rhinoplasty to change the look of my nose. Policy is 3 "
    "years old, base plan with no optional covers.",
    "Not enough information": "I need hernia surgery. Am I covered?",
}
BADGE = {
    "approve": ("✅ Approve", st.success),
    "reject": ("❌ Reject", st.error),
    "needs_more_info": ("❓ Needs more information", st.warning),
}


@st.cache_resource(show_spinner="Preparing the default policy (first start only)...")
def bootstrap() -> None:
    ensure_index(DEFAULT_SOURCE)


bootstrap()

# ---------------- Sidebar: choose the policy ----------------
with st.sidebar:
    st.header("Policy")
    uploaded = st.file_uploader("Upload a health-insurance policy PDF", type="pdf")
    if uploaded is not None and st.button("Index this PDF"):
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        path = UPLOAD_DIR / Path(uploaded.name).name
        path.write_bytes(uploaded.getvalue())
        with st.spinner("Chunking and embedding (free tier: ~90 chunks per minute)..."):
            try:
                n = index_pdf(path)
                st.success(f"Indexed {n} chunks from {path.name}")
            except Exception as exc:
                st.error(f"Indexing failed: {exc}")

    sources = list_sources()
    source = st.selectbox(
        "Policy to assess against",
        sources,
        index=sources.index(DEFAULT_SOURCE) if DEFAULT_SOURCE in sources else 0,
    )
    st.caption(f"Model: `{MODEL}` · temperature 0")
    st.caption(
        "Agent: hand-written ReAct loop with Gemini function calling, RAG over clause-level "
        "chunks, deterministic tools and guardrails."
    )

# ---------------- Main: the claim ----------------
st.title("🩺 PolicyPilot")
st.write(
    "Describe a health-insurance claim. The agent searches the policy, checks waiting periods "
    "and payouts with tools, and returns a decision that cites the exact clauses it relied on."
)

example = st.selectbox("Try an example", ["(write your own)", *EXAMPLES])
claim = st.text_area(
    "Claim",
    value=EXAMPLES.get(example, ""),
    height=110,
    placeholder="e.g. 46M, knee surgery in Pune, 3-month-old policy. Am I covered?",
)

if st.button("Assess claim", type="primary", disabled=not claim.strip()):
    with st.spinner("The agent is reading the policy..."):
        try:
            result = run_agent(claim.strip(), source=source)
        except errors.APIError as exc:
            kind = quota_kind(exc)
            if kind == "per-minute":
                st.warning(
                    "The demo runs on Gemini's free tier, which allows only a few requests per "
                    "minute, and it's busy right now. Please wait a minute and try again."
                )
            elif kind == "daily":
                st.error(
                    "Today's free-tier Gemini quota for this demo is used up. It resets daily; "
                    "please try again tomorrow, or run it locally with your own key."
                )
            else:
                st.error(f"Gemini API error {exc.code}: {exc.message}")
            st.stop()
    log_result(result)

    d = result.decision
    if d is None:
        st.error(f"The agent did not reach a decision: {result.error}")
    else:
        label, show = BADGE[d.decision]
        show(f"### {label}")
        if d.payout_inr is not None:
            st.metric("Payable amount", format_inr(d.payout_inr))
        st.write(d.justification)
        if d.missing_info:
            st.write("**Information needed:**")
            for item in d.missing_info:
                st.write(f"- {item}")
        for warning in d.warnings:
            st.warning(f"⚠️ Needs human review: {warning}")

        st.subheader("Cited clauses")
        for c in d.citations:
            tag = "" if c.verified else " · ⚠️ not retrieved"
            with st.expander(f"Clause {c.clause_id} · page {c.page}{tag}"):
                st.text(get_clause_text(source, c.clause_id) or "(clause text not found)")

    u = result.usage
    cols = st.columns(4)
    cols[0].metric("LLM calls", u.llm_calls)
    cols[1].metric("Tokens", f"{u.total_tokens:,}")
    cols[2].metric("Thinking tokens", f"{u.thinking_tokens:,}")
    cols[3].metric("Latency", f"{u.latency_s:.1f}s")

    with st.expander("Agent trace (ReAct steps)"):
        for step in result.steps:
            name = f" `{step.name}`" if step.name else ""
            st.markdown(f"**{step.kind}**{name}")
            st.code(step.content[:1500], language="json" if step.kind.startswith("tool") else None)
