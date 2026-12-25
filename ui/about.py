"""How it works: a short explainer for visitors and recruiters."""

import streamlit as st

REPO = "https://github.com/dharal-naik2010/PolicyPilot"

st.markdown(
    '<div class="pp-eyebrow">How it works</div>'
    '<h1 class="pp-title">An agent that reads the fine print</h1>'
    '<p class="pp-sub">PolicyPilot answers claim questions from the insurer\'s own policy wording, '
    "and every answer is checked against the clauses it actually read.</p>",
    unsafe_allow_html=True,
)

cols = st.columns(3)
cols[0].metric("Labelled claims correct", "32 / 33")
cols[1].metric("Citation recall", "100%")
cols[2].metric("Avg time per claim", "~9 s")
st.caption(
    "Measured on 33 hand-labelled claims across two insurers' policies (25 Niva Bupa, 8 Star "
    "Health). Accuracy went from 84% to 100% over three iterations; the latest run missed one "
    "borderline case that flips between runs."
)

STEPS = [
    (
        "Read the policy",
        "The PDF is split at its own numbered clauses (5.1.2, 2.1.41 …), so every search result is a "
        "whole clause and its number becomes the citation.",
    ),
    (
        "Search by meaning",
        "Each clause is turned into a Gemini embedding and stored in a vector database, so “knee "
        "replacement” finds the clause about “joint replacement”.",
    ),
    (
        "Reason and act in a loop",
        "A hand-written ReAct agent decides what to look up next, calls tools, reads the results and "
        "repeats until it can decide.",
    ),
    (
        "Exact calculations",
        "Waiting periods and payouts are computed by plain code, never by the language model.",
    ),
    (
        "Checked answers",
        "Every cited clause must be one the agent actually retrieved, payouts must come from the "
        "calculator, and instruction-like text hidden in a PDF is flagged for human review.",
    ),
]
st.markdown(
    '<div class="pp-flow">'
    + "".join(
        f'<div class="pp-flow-step"><span class="pp-num">{i}</span><b>{title}</b>'
        f"<span>{body}</span></div>"
        for i, (title, body) in enumerate(STEPS, start=1)
    )
    + "</div>",
    unsafe_allow_html=True,
)

st.subheader("Built and measured like a product")
st.markdown(
    "- **Evals in CI:** every change runs real claims; a nightly job re-runs all 33 to catch "
    "model drift.\n"
    "- **Privacy:** uploaded policies are private to your browser tab and deleted after 2 hours.\n"
    "- **Observability:** tokens, latency and cost are logged for every query (see Monitoring).\n"
    "- **Stack:** Python, Google Gemini, Chroma, Streamlit, Docker, GitHub Actions."
)
st.markdown(
    f"[Source code on GitHub]({REPO}) · [Eval history]({REPO}/blob/main/evals/results/HISTORY.md)"
)
st.caption("A portfolio project. Not insurance advice.")
