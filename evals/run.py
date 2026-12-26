"""Run the labelled eval set against the agent and write a report.

    python -m evals.run                      # all cases
    python -m evals.run --tag smoke          # the small CI subset
    python -m evals.run --ids spec-01,ped-02 --no-cache
    python -m evals.run --tag smoke --min-accuracy 0.66   # exit 1 below threshold
    python -m evals.run --no-cache --baseline evals/results/v3-forced-exit.json --max-drop 0.08
                                             # drift check: exit 1 if accuracy fell >8 points

Results are cached per case (keyed on model + system prompt + agent code + query), so
re-runs only call the API for new or changed cases.
"""

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

from policypilot import agent as agent_module
from policypilot.agent import SYSTEM_PROMPT, run_agent
from policypilot.config import DEFAULT_SOURCE, MODEL
from policypilot.quota import describe_error
from policypilot.schemas import AgentResult

ROOT = Path(__file__).parent
CASES_PATH = ROOT / "cases.jsonl"
CACHE_DIR = ROOT / "cache"
RESULTS_DIR = ROOT / "results"
PAUSE_S = 3  # between uncached cases, to stay polite with free-tier rate limits


def load_cases(
    tag: str | None = None, ids: list[str] | None = None, path: Path = CASES_PATH
) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if tag:
        cases = [c for c in cases if tag in c.get("tags", [])]
    if ids:
        cases = [c for c in cases if c["id"] in ids]
    return cases


def _code_version() -> str:
    """Hash of the agent's code, so a code change invalidates cached results too."""
    pkg = Path(agent_module.__file__).parent
    return hashlib.sha256(
        b"".join((pkg / f).read_bytes() for f in ("agent.py", "tools.py", "vectorstore.py"))
    ).hexdigest()[:12]


def _cache_path(case: dict, source: str) -> Path:
    key = hashlib.sha256(
        f"{MODEL}|{SYSTEM_PROMPT}|{_code_version()}|{source}|{case['query']}".encode()
    ).hexdigest()
    return CACHE_DIR / f"{case['id']}-{key[:12]}.json"


def run_case(case: dict, source: str, use_cache: bool) -> tuple[AgentResult, bool]:
    path = _cache_path(case, source)
    if use_cache and path.exists():
        return AgentResult.model_validate_json(path.read_text()), True
    result = run_agent(case["query"], source=source)
    if result.decision is not None:  # don't cache failures
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(result.model_dump_json(indent=2))
    return result, False


def _cites(cited: set[str], clause: str) -> bool:
    return any(
        c == clause or c.startswith(clause + ".") or c.startswith(clause + "#") for c in cited
    )


def score(case: dict, result: AgentResult) -> dict:
    d = result.decision
    cited = {c.clause_id for c in d.citations} if d else set()
    must = case.get("must_cite", [])
    expected_payout = case.get("expected_payout_inr")
    u = result.usage
    correct = bool(d) and d.decision == case["expected_decision"]
    payout_ok = (
        (d is not None and d.payout_inr == expected_payout) if expected_payout is not None else None
    )
    return {
        "id": case["id"],
        "expected": case["expected_decision"],
        "got": d.decision if d else None,
        "correct": correct,
        # right decision AND right payout; a case with no expected payout is judged on decision
        "fully_correct": correct and payout_ok is not False,
        "citation_recall": (sum(_cites(cited, m) for m in must) / len(must)) if must else None,
        "grounded": (sum(c.verified for c in d.citations) / len(d.citations))
        if d and d.citations
        else None,
        "payout_ok": payout_ok,
        "cited": sorted(cited),
        "must_cite": must,
        "llm_calls": u.llm_calls,
        "total_tokens": u.total_tokens,
        "latency_s": round(u.latency_s, 1),
        "error": result.error,
    }


def _mean(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def summarize(rows: list[dict]) -> dict:
    return {
        "model": MODEL,
        "cases": len(rows),
        "accuracy": _mean([r["correct"] for r in rows]),
        "fully_correct_accuracy": _mean([r["fully_correct"] for r in rows]),
        "citation_recall": _mean([r["citation_recall"] for r in rows]),
        "grounded_citation_rate": _mean([r["grounded"] for r in rows]),
        "payout_accuracy": _mean([r["payout_ok"] for r in rows]),
        "avg_llm_calls": _mean([r["llm_calls"] for r in rows]),
        "avg_tokens": _mean([r["total_tokens"] for r in rows]),
        "avg_latency_s": _mean([r["latency_s"] for r in rows]),
    }


def compare_to_baseline(rows: list[dict], baseline_path: Path) -> dict:
    """Which cases flipped since the baseline run, and how far accuracy moved."""
    baseline = json.loads(baseline_path.read_text())
    before = {r["id"]: r["correct"] for r in baseline["rows"]}
    shared = [r for r in rows if r["id"] in before]
    return {
        "baseline": baseline_path.stem,
        "baseline_model": baseline["summary"]["model"],
        "baseline_accuracy": _mean([before[r["id"]] for r in shared]),
        "accuracy": _mean([r["correct"] for r in shared]),
        "regressions": [r["id"] for r in shared if before[r["id"]] and not r["correct"]],
        "fixes": [r["id"] for r in shared if not before[r["id"]] and r["correct"]],
    }


def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def write_report(
    rows: list[dict], summary: dict, name: str, comparison: dict | None = None
) -> Path:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"summary": summary, "rows": rows, "comparison": comparison}
    (RESULTS_DIR / f"{name}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    correct = sum(r["correct"] for r in rows)
    fully_correct = sum(r["fully_correct"] for r in rows)
    lines = [
        f"# PolicyPilot eval: {name}",
        "",
        f"Model `{summary['model']}`, {summary['cases']} cases.",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Decision accuracy | **{correct}/{len(rows)} ({_pct(summary['accuracy'])})** |",
        f"| Fully correct (decision and payout) | "
        f"{fully_correct}/{len(rows)} ({_pct(summary['fully_correct_accuracy'])}) |",
        f"| Citation recall (must-cite clauses found) | {_pct(summary['citation_recall'])} |",
        f"| Grounded citations (cited clause was retrieved) | "
        f"{_pct(summary['grounded_citation_rate'])} |",
        f"| Payout exact match | {_pct(summary['payout_accuracy'])} |",
        f"| Avg LLM calls / case | {summary['avg_llm_calls'] or 0:.1f} |",
        f"| Avg tokens / case | {summary['avg_tokens'] or 0:,.0f} |",
        f"| Avg latency / case | {summary['avg_latency_s'] or 0:.0f}s |",
        "",
    ]
    if comparison:
        lines += [
            f"**Drift vs `{comparison['baseline']}`** ({comparison['baseline_model']}): accuracy "
            f"{_pct(comparison['baseline_accuracy'])} → {_pct(comparison['accuracy'])}. "
            f"Regressions: {', '.join(comparison['regressions']) or 'none'}. "
            f"Fixed: {', '.join(comparison['fixes']) or 'none'}.",
            "",
        ]
    lines += [
        "| Case | Expected | Got | Must cite | Cited | Tokens |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        mark = "✅" if r["correct"] else "❌"
        lines.append(
            f"| {r['id']} | {r['expected']} | {mark} {r['got']} | {', '.join(r['must_cite'])} | "
            f"{', '.join(r['cited'])} | {r['total_tokens']:,} |"
        )
    path = RESULTS_DIR / f"{name}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag")
    parser.add_argument("--ids", type=lambda s: s.split(","))
    parser.add_argument(
        "--cases", type=Path, default=CASES_PATH, help="JSONL file of labelled cases"
    )
    parser.add_argument(
        "--source", default=DEFAULT_SOURCE, help="policy for cases without a 'source' field"
    )
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--min-accuracy", type=float)
    parser.add_argument("--name", help="report name (default: tag or 'full')")
    parser.add_argument("--baseline", type=Path, help="earlier results JSON to compare against")
    parser.add_argument(
        "--max-drop", type=float, default=0.0, help="allowed accuracy drop vs --baseline"
    )
    args = parser.parse_args()

    cases = load_cases(args.tag, args.ids, args.cases)
    rows = []
    for i, case in enumerate(cases, start=1):
        try:
            source = case.get("source", args.source)
            result, cached = run_case(case, source, use_cache=not args.no_cache)
        except Exception as exc:  # retries already waited ~1 min, so this is persistent
            print(f"[{i}/{len(cases)}] {case['id']}: ERROR {describe_error(exc)}")
            break
        row = score(case, result)
        rows.append(row)
        mark = "PASS" if row["correct"] else "FAIL"
        print(
            f"[{i}/{len(cases)}] {case['id']:8s} {mark} expected={row['expected']:15s} "
            f"got={row['got']} cited={row['cited']}{' (cached)' if cached else ''}",
            flush=True,
        )
        if not cached and i < len(cases):
            time.sleep(PAUSE_S)

    if not rows:
        sys.exit("no cases ran")
    summary = summarize(rows)
    comparison = compare_to_baseline(rows, args.baseline) if args.baseline else None
    report = write_report(rows, summary, args.name or args.tag or "full", comparison)
    print(
        f"\naccuracy {_pct(summary['accuracy'])} | citation recall "
        f"{_pct(summary['citation_recall'])} | report: {report}"
    )
    if step_summary := os.getenv("GITHUB_STEP_SUMMARY"):  # show the report on the CI run page
        with open(step_summary, "a") as f:
            f.write(report.read_text())

    if args.min_accuracy is not None and (summary["accuracy"] or 0) < args.min_accuracy:
        sys.exit(f"accuracy below {args.min_accuracy:.0%}")
    if comparison:
        print(f"regressions vs baseline: {comparison['regressions'] or 'none'}")
        drop = (comparison["baseline_accuracy"] or 0) - (comparison["accuracy"] or 0)
        if drop > args.max_drop:
            sys.exit(f"DRIFT: accuracy fell {drop:.0%} vs {comparison['baseline']}")
    if len(rows) < len(cases):
        sys.exit(f"only {len(rows)}/{len(cases)} cases ran")


if __name__ == "__main__":
    main()
