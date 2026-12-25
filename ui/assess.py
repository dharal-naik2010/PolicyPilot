"""Assess-a-claim page: pick or upload a policy PDF, describe a claim, get a cited decision."""

import tempfile
import uuid

import streamlit as st
from google.genai import errors

from policypilot.agent import run_agent
from policypilot.bootstrap import ensure_index
from policypilot.config import DEFAULT_SOURCE, MODEL
from policypilot.quota import quota_kind
from policypilot.telemetry import log_result
from policypilot.tools import format_inr
from policypilot.vectorstore import (
    PRIVATE_TTL_S,
    can_access,
    get_clause_text,
    index_private_upload,
    is_private,
    list_sources,
    purge_expired_uploads,
    source_label,
)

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

# Each browser session gets a random id; uploads are owned by it and visible only to it.
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex
    st.session_state.indexed_uploads = {}  # Streamlit file_id -> private source name
SESSION = st.session_state.session_id
purge_expired_uploads()


def policy_label(src: str) -> str:
    return f"{source_label(src)} (your upload, private)" if is_private(src) else source_label(src)


# ---------------- Sidebar: choose the policy ----------------
with st.sidebar:
    st.header("Policy")
    uploaded = st.file_uploader(
        "Upload your own policy PDF",
        type="pdf",
        help=f"Private to this browser tab and deleted after {PRIVATE_TTL_S // 3600} hours.",
    )
    st.caption(
        "Uploads are private to this tab and deleted after 2 hours. Their text is sent to "
        "Google Gemini for processing, so avoid documents with personal details."
    )
    if uploaded is not None and uploaded.file_id not in st.session_state.indexed_uploads:
        with st.spinner("Reading your policy (free tier: ~90 clauses per minute)..."):
            try:
                # The PDF is never stored: a temp file exists only while it's indexed.
                with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
                    tmp.write(uploaded.getvalue())
                    tmp.flush()
                    private_source = index_private_upload(tmp.name, uploaded.name, owner=SESSION)
                st.session_state.indexed_uploads[uploaded.file_id] = private_source
                st.session_state.selected_source = private_source
            except Exception as exc:
                st.error(f"Could not read this PDF: {exc}")

    sources = list_sources(SESSION)  # public policies + this session's uploads only
    preferred = st.session_state.get("selected_source", DEFAULT_SOURCE)
    source = st.selectbox(
        "Policy to assess against",
        sources,
        index=sources.index(preferred) if preferred in sources else 0,
        format_func=policy_label,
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
    if not can_access(source, SESSION):  # defence in depth: never search another session's doc
        st.error("That policy is not available in this session. Please upload it again.")
        st.stop()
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
        show(f"**{label}**")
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
