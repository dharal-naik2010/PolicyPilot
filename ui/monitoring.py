"""LLMOps monitoring: live query telemetry (cost, latency, tokens, guardrail hits) and the
eval history. Reads logs/queries.jsonl and evals/results/v*.json."""

import json
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from policypilot.telemetry import LOG_PATH

SERIES = "#257de0"  # categorical slot 1 of the validated reference palette (single series)
GRID = "#e5e5e5"
RESULTS_DIR = Path("evals/results")


def _axis(title: str, fmt: str | None = None, grid: bool = True) -> alt.Axis:
    return alt.Axis(
        title=title, format=fmt, grid=grid, gridColor=GRID, domain=False, tickColor=GRID
    )


def line_chart(df: pd.DataFrame, y: str, title: str, fmt: str, tooltip: list) -> alt.Chart:
    base = alt.Chart(df).encode(
        x=alt.X("query_no:Q", axis=_axis("Query #", "d", grid=False)),
        y=alt.Y(f"{y}:Q", axis=_axis(title, fmt)),
        tooltip=tooltip,
    )
    line = base.mark_line(color=SERIES, strokeWidth=2)
    points = base.mark_point(color=SERIES, filled=True, size=64)  # ~8px markers
    return (line + points).properties(height=240)


def load_queries() -> pd.DataFrame:
    if not LOG_PATH.exists():
        return pd.DataFrame()
    rows = [json.loads(line) for line in LOG_PATH.read_text().splitlines() if line.strip()]
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df["ts"])
    df["total_tokens"] = df["prompt_tokens"] + df["output_tokens"] + df["thinking_tokens"]
    df["has_warning"] = df["warnings"].apply(bool)
    df.insert(0, "query_no", range(1, len(df) + 1))
    return df


def load_eval_history() -> pd.DataFrame:
    rows = []
    for path in sorted(RESULTS_DIR.glob("v*.json")):
        summary = json.loads(path.read_text())["summary"]
        rows.append(
            {
                "version": path.stem,
                "accuracy": summary["accuracy"],
                "citation_recall": summary["citation_recall"],
                "avg_llm_calls": summary["avg_llm_calls"],
                "avg_tokens": summary["avg_tokens"],
                "avg_latency_s": summary["avg_latency_s"],
                "model": summary["model"],
            }
        )
    return pd.DataFrame(rows)


st.title("Monitoring")
st.caption(
    "LLMOps view: what each query cost and how the agent's measured accuracy changed. "
    "Live data comes from this server's query log (it resets when the app restarts). "
    "Claim texts are never shown here, and uploaded policies appear only as 'private upload'."
)

# ---------------- Live queries ----------------
st.header("Live queries")
df = load_queries()
if df.empty:
    st.info("No queries logged yet. Assess a claim on the main page and come back.")
else:
    cols = st.columns(3)
    cols[0].metric("Queries", len(df))
    cols[1].metric("Avg latency", f"{df['latency_s'].mean():.1f}s")
    cols[2].metric("Avg tokens / query", f"{df['total_tokens'].mean():,.0f}")
    cols = st.columns(3)
    cols[0].metric("Est. total cost", f"${df['est_cost_usd'].sum():.4f}")
    cols[1].metric("Guardrail warnings", f"{df['has_warning'].mean():.0%}")

    mix = df["decision"].fillna("no decision").value_counts()
    labels = {
        "approve": "Approved",
        "reject": "Rejected",
        "needs_more_info": "Needs info",
        "no decision": "No decision",
    }
    for col, (key, label) in zip(st.columns(4), labels.items(), strict=True):
        col.metric(label, int(mix.get(key, 0)))

    tooltip = [
        alt.Tooltip("query_no:Q", title="Query #"),
        alt.Tooltip("ts:T", title="Time", format="%d %b %H:%M"),
        alt.Tooltip("decision:N", title="Decision"),
        alt.Tooltip("latency_s:Q", title="Latency (s)", format=".1f"),
        alt.Tooltip("total_tokens:Q", title="Tokens", format=","),
        alt.Tooltip("llm_calls:Q", title="LLM calls"),
    ]
    left, right = st.columns(2)
    with left:
        st.subheader("Latency per query")
        st.altair_chart(line_chart(df, "latency_s", "Seconds", ".0f", tooltip), width="stretch")
    with right:
        st.subheader("Tokens per query")
        st.altair_chart(line_chart(df, "total_tokens", "Tokens", ",.0f", tooltip), width="stretch")

    with st.expander("Query log (table view)"):
        st.dataframe(
            df[
                [
                    "query_no",
                    "ts",
                    "source",
                    "decision",
                    "payout_inr",
                    "citations",
                    "warnings",
                    "llm_calls",
                    "total_tokens",
                    "latency_s",
                    "est_cost_usd",
                ]
            ],
            hide_index=True,
            width="stretch",
        )

# ---------------- Eval history ----------------
st.header("Eval history")
hist = load_eval_history()
if hist.empty:
    st.info("No eval results found in evals/results/.")
else:
    latest = hist.iloc[-1]
    cols = st.columns(3)
    cols[0].metric("Latest accuracy", f"{latest['accuracy']:.0%}", help=latest["version"])
    cols[1].metric("Citation recall", f"{latest['citation_recall']:.0%}")
    cols[2].metric("Avg latency / case", f"{latest['avg_latency_s']:.1f}s")

    st.subheader("Decision accuracy by version (25 labelled claims)")
    bars = (
        alt.Chart(hist)
        .mark_bar(color=SERIES, size=36, cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
        .encode(
            x=alt.X("version:N", sort=None, axis=alt.Axis(title=None, labelAngle=0)),
            y=alt.Y("accuracy:Q", scale=alt.Scale(domain=[0, 1]), axis=_axis("Accuracy", ".0%")),
            tooltip=[
                alt.Tooltip("version:N", title="Version"),
                alt.Tooltip("accuracy:Q", title="Accuracy", format=".0%"),
                alt.Tooltip("citation_recall:Q", title="Citation recall", format=".0%"),
                alt.Tooltip("avg_tokens:Q", title="Avg tokens", format=",.0f"),
                alt.Tooltip("model:N", title="Model"),
            ],
        )
        .properties(height=260)
    )
    labels = bars.mark_text(dy=-8, color="#3d3d3d").encode(
        text=alt.Text("accuracy:Q", format=".0%")
    )
    st.altair_chart(bars + labels, width="stretch")
    st.caption(
        "v1 baseline → v2 coverage-vs-payout prompt fix → v3 forced final decision. "
        "A nightly GitHub Actions job re-runs all 25 cases and fails on drift."
    )
    with st.expander("Eval history (table view)"):
        st.dataframe(hist, hide_index=True, width="stretch")
