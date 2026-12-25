# 🩺 PolicyPilot

[![CI](https://github.com/dharal-naik2010/PolicyPilot/actions/workflows/ci.yml/badge.svg)](https://github.com/dharal-naik2010/PolicyPilot/actions/workflows/ci.yml)

**An AI agent that decides health-insurance claims from the real policy document and cites the
exact clauses it relied on.**

Ask *"46M, planned knee replacement, policy is 14 months old. Am I covered?"* PolicyPilot searches
the insurer's policy wording, finds the 24-month waiting period for joint replacement (clause
5.1.2, page 30), checks the arithmetic with a tool, and returns **Reject**, citing that clause.

**Eval result: 32/33 hand-labelled claims correct across two insurers' policies, 100% citation
recall, every citation grounded in retrieved text.** Accuracy went from 84% to 100% over three
measured iterations. A second policy then exposed a missed co-pay (a ₹40,000 overpayment), which
was fixed. The [eval history](evals/results/HISTORY.md) explains what each failure taught,
including one borderline case that flips between runs.

**▶ Live demo: [policypilot-llm.streamlit.app](https://policypilot-llm.streamlit.app)** (runs on Gemini's free tier, so it may ask you to wait a minute when busy)

## How it works

```mermaid
flowchart LR
    PDF[Policy PDF] --> C[Clause-level chunking<br/>2.1.41, 5.1.2 ...]
    C --> E[Gemini embeddings<br/>cached + rate-limited]
    E --> V[(Chroma<br/>vector DB)]
    Q[Claim in plain English] --> A{ReAct agent<br/>Gemini function calling}
    A -- search_policy --> V
    A -- check_waiting_period --> T[Deterministic tools]
    A -- calculate_payout --> T
    A -- submit_decision --> G[Guardrails<br/>citation + payout checks]
    G --> D[Decision + payout +<br/>verified citations]
```

1. **RAG over clause-level chunks.** The policy is split at its own numbered clauses, so each
   chunk is one whole clause and its number becomes the citation. Long clauses are split at line
   breaks (each part keeps its page), running headers and footers are stripped, and PDFs without
   numbered clauses fall back to page-based chunks.
2. **A hand-written ReAct loop** over Gemini function calling (no framework). Each step, the model
   either requests tools or answers. Every step, token and second is logged.
3. **The LLM reads the rules; code does the arithmetic.** `check_waiting_period` and
   `calculate_payout` are plain Python, so "14 months < 24 months" is never left to the model.
4. **A final-answer tool.** The agent must finish by calling `submit_decision`. Its citations are
   checked against the clauses actually retrieved, so a made-up clause is flagged, never trusted.

## Engineering decisions worth discussing

| Problem | Decision |
|---|---|
| Fixed-size chunks cut clauses mid-sentence ("covered … *unless*") | Chunk at the policy's own clause numbers; a regex test suite guards edge cases like `5.1.3. 30-day…` |
| Free tier: 100 embedded texts/min, each text in a batch counts | Throttle to 90/min and cache vectors by text hash. Re-indexing went from 130s to 1s, and cold starts make zero embedding calls |
| Agent sometimes looped on searches until it ran out of steps | On the final step, `tool_config` mode `ANY` allows **only** `submit_decision` |
| Ambiguous prompt: missing bill amounts led to "needs more info" | Spec stated explicitly: the decision is about coverage; amounts only affect the payout (84% → 96%) |
| Gemini Flash free tier is 20 requests/day; ~80 s per claim | Measured Flash-Lite: same accuracy, ~9 s and ~8k tokens per claim |
| Uploaded policies are personal, but the demo has no login | Session-private uploads: each upload is owned by a random browser-session id, indexed under an unguessable name, listed only for that session, access-checked before every query, kept out of the committed cache and logs, and deleted after 2 hours. Pre-loaded insurer policies stay public. (Production answer: OIDC login + per-user namespaces in a hosted vector DB.) |
| Prompt injection hidden in a PDF (white text) | Tested an attack. The model resisted, and deterministic guardrails also flag the chunk for human review (0 false positives on 297 real chunks) |

## Evaluation

[`evals/cases.jsonl`](evals/cases.jsonl) holds 25 claims against the Niva Bupa ReAssure 3.0 policy,
each with an expected decision and the clauses it must cite. They cover specified-disease,
initial and pre-existing-disease waiting periods, portability credit, accident exemptions,
exclusions, payouts with co-pay, and claims with missing information.

| Version | Change | Accuracy |
|---|---|---|
| v1 | Baseline agent | 21/25 (84%) |
| v2 | Coverage-vs-payout prompt fix | 24/25 (96%) |
| v3 | Forced final decision on the last step | **25/25 (100%)** |
| v4 | Co-payment search before any payout (found by the Star cases) | 24/25 (96%), plus Star **8/8** |

[`evals/cases_star.jsonl`](evals/cases_star.jsonl) adds 8 claims against **Star Health Family
Health Optima**, a policy without numbered clauses that is chunked and cited by page. Run it with
`python -m evals.run --cases evals/cases_star.jsonl`. The one v4 miss (info-02) also failed 1 of
3 reruns under v3; it's kept in the record rather than re-rolled.

Results are cached per case, keyed on model + prompt + agent-code hash, so a change to the prompt
or the code re-runs only what it affects. CI runs a 3-case smoke eval with a minimum-accuracy gate.
Known limitations (the eval author also tuned the prompt; one run per case; a small second set)
are listed in [HISTORY.md](evals/results/HISTORY.md#limitations-be-honest-about-these).

## LLMOps

Hosted models change underneath you, and prompts are code, so the pipeline treats evals as tests:

| Practice | Where |
|---|---|
| **Eval gate on every push and PR**: 3 real claims, must score ≥66% to merge | [`ci.yml`](.github/workflows/ci.yml) → `eval-smoke` |
| **Nightly drift detection**: all 33 claims (both policies) re-run against the committed baselines; the job fails (and GitHub emails) if accuracy drops more than 2 cases, and the report lists exactly which cases flipped | [`nightly-eval.yml`](.github/workflows/nightly-eval.yml), `evals/run.py --baseline` |
| **Continuous delivery**: every merge to `main` publishes a versioned image (`:sha` and `:latest`) to GitHub Container Registry | `ci.yml` → `docker` |
| **Observability**: per-query tokens, LLM calls, latency, estimated cost and guardrail hits, with a monitoring page in the app | `policypilot/telemetry.py`, `ui/monitoring.py` |
| **Reproducible evals**: results cached on model + prompt + agent-code hash, so changing any of them re-runs exactly what it affects | `evals/run.py` |

## Run it

Requires Python 3.12 and a [Gemini API key](https://aistudio.google.com/apikey) (free tier works).

```bash
uv venv --python 3.12 && source .venv/bin/activate
uv pip install -r requirements-dev.txt
echo "GEMINI_API_KEY=..." > .env           # or edit .env in your editor

python -m policypilot.bootstrap            # downloads and indexes the ReAssure policy
streamlit run app.py                       # web UI: upload a policy, describe a claim
python -m policypilot.agent "35M, hernia surgery, policy 18 months old"   # CLI with full trace

pytest -q                                  # unit tests (no API key needed)
python -m evals.run --tag smoke            # 3-case eval; drop --tag for all 25
python -m evals.run --baseline evals/results/v3-forced-exit.json --max-drop 0.08   # drift check
python -m evals.injection                  # prompt-injection test
```

Docker:

```bash
docker build -t policypilot .
docker run -p 8501:8501 -e GEMINI_API_KEY=... policypilot
```

## Project layout

```
policypilot/
  chunking.py      clause-level PDF chunking with page numbers
  vectorstore.py   Gemini embeddings (cached, throttled) + Chroma search
  agent.py         hand-written ReAct loop, tool execution, citation verification
  tools.py         waiting-period and payout calculators
  guardrails.py    injection detection + output checks
  telemetry.py     per-query tokens / latency / cost log
  prompts/         system prompt, versioned separately from code
evals/             labelled cases, runner (with drift check), injection test, results history
app.py             Streamlit UI
ui/                Streamlit pages: assess a claim, monitoring dashboard
.github/workflows/ CI (lint, tests, image build + GHCR push, eval gate) and nightly drift eval
learning/          the first scripts written while learning the Gemini API
```

Built with Python, Google Gemini (`google-genai`), Chroma, pypdf, Pydantic and Streamlit.
