"""Assess-a-claim page: describe a claim, watch the agent work, get a cited decision."""

import html
import json
import tempfile
import uuid

import streamlit as st
from google.genai import errors

from policypilot.agent import run_agent
from policypilot.bootstrap import ensure_all
from policypilot.config import DEFAULT_SOURCE, MODEL
from policypilot.quota import quota_kind
from policypilot.schemas import AgentResult, Step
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
    "Knee replacement, new policy": "46M, planned knee replacement for osteoarthritis (not an "
    "accident) in Pune. Policy is 14 months old, no earlier insurance. Not pre-existing.",
    "Knee replacement with co-pay": "46M, planned knee replacement for osteoarthritis. Policy is "
    "30 months old, not pre-existing. Bill 3,20,000 INR, sum insured 5,00,000 INR, 10% co-pay.",
    "Dengue, ported policy": "33M, hospitalised for dengue. The policy started 20 days ago, but I "
    "ported it from my previous insurer with 2 years of continuous coverage.",
    "Cosmetic surgery": "29F, cosmetic rhinoplasty to change the look of my nose. Policy is 3 "
    "years old, base plan with no optional covers.",
    "Missing details": "I need hernia surgery. Am I covered?",
}
VERDICT = {
    "approve": ("✓", "Approved"),
    "reject": ("✕", "Rejected"),
    "needs_more_info": ("?", "Needs more information"),
}
POLICY_NAMES = {
    "ReAssure30_Policy_Wordings": "Niva Bupa ReAssure 3.0",
    "01-FHO-Insurance-policy-wordings": "Star Health Family Health Optima",
}


@st.cache_resource(show_spinner="Preparing the policies (first start only)...")
def bootstrap() -> None:
    ensure_all()


bootstrap()

# Each browser session gets a random id; uploads are owned by it and visible only to it.
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex
    st.session_state.indexed_uploads = {}  # Streamlit file_id -> private source name
SESSION = st.session_state.session_id
purge_expired_uploads()


def policy_label(src: str) -> str:
    if is_private(src):
        return f"{source_label(src)} (your upload)"
    return POLICY_NAMES.get(src, source_label(src))


def use_example() -> None:
    if choice := st.session_state.get("example"):
        st.session_state.claim = EXAMPLES[choice]


def describe_step(step: Step) -> str | None:
    """Plain-language progress line for a ReAct step (None = don't show it)."""
    if step.kind == "note" and "budget" in step.content:
        return "Step limit reached, deciding with what it has"
    if step.kind != "tool_call":
        return None
    args = json.loads(step.content or "{}")
    if step.name == "search_policy":
        return f"Searching the policy: “{args.get('query', '')}”"
    if step.name == "check_waiting_period":
        served = args.get("policy_age_months", 0) + args.get("prior_continuous_coverage_months", 0)
        need = args.get("waiting_period_months", 0)
        return f"Checking a waiting period: {served:g} of {need:g} months served"
    if step.name == "calculate_payout":
        return "Calculating the payable amount"
    if step.name == "submit_decision":
        return "Writing the decision"
    return None


# ---------------- Hero ----------------
st.markdown(
    '<div class="pp-eyebrow">Health-insurance claim assistant</div>'
    '<h1 class="pp-title">Is this claim covered?</h1>'
    '<p class="pp-sub">Describe the claim in plain English. PolicyPilot reads the policy, checks '
    "waiting periods and payouts with exact calculations, and cites the clauses it relied on.</p>",
    unsafe_allow_html=True,
)

# ---------------- Policy ----------------
# Public policies + this session's uploads only; default first, private uploads last.
sources = sorted(list_sources(SESSION), key=lambda s: (s != DEFAULT_SOURCE, is_private(s), s))
preferred = st.session_state.get("selected_source", DEFAULT_SOURCE)
if st.session_state.get("policy") not in sources:
    st.session_state.policy = preferred if preferred in sources else sources[0]

chip, change = st.columns([3, 1], vertical_alignment="center")
with chip:
    current = st.session_state.policy
    note = '<span class="pp-private">· private to this tab</span>' if is_private(current) else ""
    st.markdown(
        f'<span class="pp-chip"><span class="pp-dot"></span>Policy: <b>'
        f"{html.escape(policy_label(current))}</b>{note}</span>",
        unsafe_allow_html=True,
    )
with change, st.popover("Change policy", width="stretch"):
    st.selectbox("Assess against", sources, key="policy", format_func=policy_label)
    uploaded = st.file_uploader("Or upload your own policy PDF", type="pdf")
    st.caption(
        f"Uploads are private to this tab and deleted after {PRIVATE_TTL_S // 3600} hours. Their "
        "text is sent to Google Gemini, so avoid documents with personal details."
    )
    if uploaded is not None and uploaded.file_id not in st.session_state.indexed_uploads:
        with st.spinner("Reading your policy (about 90 clauses per minute on the free tier)..."):
            try:
                # The PDF is never stored: a temp file exists only while it's indexed.
                with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
                    tmp.write(uploaded.getvalue())
                    tmp.flush()
                    private_source = index_private_upload(tmp.name, uploaded.name, owner=SESSION)
                st.session_state.indexed_uploads[uploaded.file_id] = private_source
                st.session_state.selected_source = private_source
                del st.session_state["policy"]  # re-select: the new upload becomes current
                st.rerun()
            except Exception as exc:
                st.error(f"Could not read this PDF: {exc}")

source = st.session_state.policy

# ---------------- Claim ----------------
st.pills("Try an example", list(EXAMPLES), key="example", on_change=use_example)
claim = st.text_area(
    "Your claim",
    key="claim",
    height=120,
    placeholder="e.g. 46M, knee surgery in Pune, policy is 3 months old. Am I covered?",
)

if st.button("Assess claim", type="primary", width="stretch", disabled=not claim.strip()):
    if not can_access(source, SESSION):  # defence in depth: never search another session's doc
        st.error("That policy is not available in this session. Please upload it again.")
        st.stop()
    with st.status("Reading the policy...", expanded=True) as status:

        def show_progress(step: Step) -> None:
            if line := describe_step(step):
                status.write(line)

        try:
            result = run_agent(claim.strip(), source=source, on_step=show_progress)
        except errors.APIError as exc:
            status.update(label="Couldn't reach the model", state="error", expanded=False)
            kind = quota_kind(exc)
            if kind == "per-minute":
                st.warning(
                    "This demo runs on Gemini's free tier, which allows only a few requests per "
                    "minute, and it's busy right now. Please wait a minute and try again."
                )
            elif kind == "daily":
                st.error(
                    "Today's free-tier Gemini quota for this demo is used up. It resets daily; "
                    "please try again tomorrow, or run PolicyPilot locally with your own key."
                )
            else:
                st.error(f"Gemini API error {exc.code}. Please try again.")
            st.stop()
        status.update(
            label=f"Done in {result.usage.latency_s:.1f}s", state="complete", expanded=False
        )
    log_result(result)
    st.session_state.last = {"result": result.model_dump(), "source": source}


# ---------------- Result (kept across reruns, e.g. opening the policy menu) ----------------
def render(result: AgentResult, source: str) -> None:
    d = result.decision
    if d is None:
        st.error(f"The agent did not reach a decision ({result.error}). Please try again.")
        return
    icon, label = VERDICT[d.decision]
    parts = [
        f'<div class="pp-card {d.decision}">',
        f'<span class="pp-verdict">{icon} {label}</span>',
    ]
    if d.payout_inr is not None:
        parts.append(
            '<div class="pp-payout-label">Payable amount</div>'
            f'<div class="pp-payout">{format_inr(d.payout_inr)}</div>'
        )
    parts.append(f'<p class="pp-why">{html.escape(d.justification)}</p>')
    if d.missing_info:
        items = "".join(f"<li>{html.escape(m)}</li>" for m in d.missing_info)
        parts.append(
            f'<div class="pp-h">Information needed</div><ul class="pp-missing">{items}</ul>'
        )
    if d.citations:
        parts.append('<div class="pp-h">Clauses relied on</div>')
        for c in d.citations:
            text = get_clause_text(source, c.clause_id) or "(clause text not found)"
            flag = (
                ""
                if c.verified
                else '<span class="pp-unverified">not retrieved, check manually</span>'
            )
            # Page-chunked policies (no numbered clauses) cite pages as "p10".
            is_page = c.clause_id.startswith("p") and c.clause_id[1:].split("#")[0].isdigit()
            name = (
                f"Page {c.page}"
                if is_page
                else f"Clause {html.escape(c.clause_id)} · page {c.page}"
            )
            parts.append(
                f"<details><summary>{name}{flag}"
                f'</summary><div class="pp-clause">{html.escape(text)}</div></details>'
            )
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)

    for warning in d.warnings:
        st.markdown(
            f'<div class="pp-warn">⚠ Needs human review: {html.escape(warning)}</div>',
            unsafe_allow_html=True,
        )

    u = result.usage
    st.markdown(
        f'<p class="pp-meta">{u.llm_calls} model calls · {u.total_tokens:,} tokens · '
        f"{u.latency_s:.1f}s · {MODEL}</p>",
        unsafe_allow_html=True,
    )
    steps = "".join(
        f'<div class="pp-step"><b>{s.kind.replace("_", " ")}</b>'
        f"{' <code>' + html.escape(s.name) + '</code>' if s.name else ''}: "
        f"{html.escape(s.content[:400])}</div>"
        for s in result.steps
    )
    st.markdown(
        '<div class="pp-trace"><details><summary>How the agent decided '
        f"({len(result.steps)} steps)</summary>{steps}</details></div>",
        unsafe_allow_html=True,
    )


if last := st.session_state.get("last"):
    render(AgentResult.model_validate(last["result"]), last["source"])
