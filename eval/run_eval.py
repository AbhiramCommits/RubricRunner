"""Score prompt versions against the reference grades (which an AI model wrote).

It uses the same prompts and validator as production and needs no database.

    PYTHONPATH=api python eval/run_eval.py                                    # mock, for CI
    PYTHONPATH=api python eval/run_eval.py --provider deepseek --repeats 3    # DEEPSEEK_API_KEY
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "api"))

import seed
from app.config import get_settings
from app.grading.grader import MAX_ATTEMPTS, GradingError, review_reasons, run_grading
from app.grading.prompts import REGISTRY
from app.grading.providers import DeepSeekProvider, build_provider

from eval.metrics import (
    needs_review_stats,
    overall_mae,
    pearson,
    per_criterion_metrics,
    rubric_adherence,
    spearman,
    total_score_mae,
)

GOLD_PATH = ROOT / "eval" / "data" / "gold_scores.json"
RESULTS_DIR = ROOT / "eval" / "results"

# DeepSeek flash, US dollars per million tokens, off-peak on 2026-12-27.
PRICE = {"input": 0.15, "cached": 0.003, "output": 0.60}


@dataclass
class CriterionSpec:
    name: str
    description: str
    max_points: float


@dataclass
class AssignmentSnapshot:
    title: str
    prompt_text: str
    max_points: float
    criteria: list[CriterionSpec] = field(default_factory=list)
    submissions: dict[str, str] = field(default_factory=dict)


def load_gold() -> dict[str, object]:
    return json.loads(GOLD_PATH.read_text())


def load_assignment() -> AssignmentSnapshot:
    """The same assignment and essays that `make seed` puts in the database."""
    return AssignmentSnapshot(
        title=seed.ASSIGNMENT_TITLE,
        prompt_text=seed.PROMPT_TEXT,
        max_points=sum(item[2] for item in seed.RUBRIC),
        criteria=[CriterionSpec(name, text, points) for name, text, points, _ in seed.RUBRIC],
        submissions={external_id: essay for external_id, _, essay in seed.STUDENTS},
    )


def grade_one(
    provider_name: str, version: str, assignment: AssignmentSnapshot, external_id: str
) -> dict[str, object]:
    calls: list[dict[str, float]] = []
    provider = DeepSeekProvider(calls.append) if provider_name == "deepseek" else build_provider(provider_name)
    row: dict[str, object] = {"external_id": external_id}
    try:
        outcome = run_grading(
            provider=provider,
            assignment_title=assignment.title,
            prompt_text=assignment.prompt_text,
            submission_text=assignment.submissions[external_id],
            criteria=assignment.criteria,
            prompt_version=version,
        )
    except GradingError as error:
        row |= {"attempts": 0, "rejections": [str(error)]}
    else:
        items = outcome.result.criteria
        total = sum(item.points for item in items)
        row |= {
            "attempts": outcome.attempts,
            "rejections": list(outcome.rejections),
            "predicted": {item.criterion_name: float(item.points) for item in items},
            "confidence": {item.criterion_name: item.confidence for item in items},
            "justification": {item.criterion_name: item.justification for item in items},
            "needs_review": bool(
                review_reasons(outcome.result, total, assignment.max_points, outcome.needed_retry)
            ),
        }
    if calls:
        row["seconds"] = round(sum(call["seconds"] for call in calls), 3)
        row["cost_usd"] = sum(call_cost(call) for call in calls)
    return row


def call_cost(call: dict[str, float]) -> float:
    fresh = call["prompt_tokens"] - call["cached_tokens"]
    dollars = fresh * PRICE["input"] + call["cached_tokens"] * PRICE["cached"]
    return (dollars + call["completion_tokens"] * PRICE["output"]) / 1e6


def evaluate_version(
    version: str,
    assignment: AssignmentSnapshot,
    gold: dict[str, object],
    provider_name: str = "mock",
    repeats: int = 1,
) -> dict[str, object]:
    names = [criterion.name for criterion in assignment.criteria]
    gold_scores = gold["scores"]
    assert isinstance(gold_scores, dict)
    ids = sorted(gold_scores)
    jobs = [external_id for _ in range(repeats) for external_id in ids]
    with ThreadPoolExecutor(1 if provider_name == "mock" else 24) as pool:
        rows = list(pool.map(lambda i: grade_one(provider_name, version, assignment, i), jobs))
    for index, row in enumerate(rows):
        row["repeat"] = index // len(ids)
        row["gold"] = {k: float(v) for k, v in gold_scores[row["external_id"]].items()}

    graded: list[dict[str, Any]] = [row for row in rows if row["attempts"]]
    predictions = [row["predicted"] for row in graded]
    golds = [row["gold"] for row in graded]
    totals = [sum(p[name] for name in names) for p in predictions]
    gold_totals = [sum(g.values()) for g in golds]
    errors = [abs(a - b) for a, b in zip(totals, gold_totals, strict=True)]
    model_calls = sum(
        row["attempts"] or MAX_ATTEMPTS for row in rows if isinstance(row["attempts"], int)
    )
    rejected = sum(
        MAX_ATTEMPTS if not row["attempts"] else int(str(row["attempts"])) - 1 for row in rows
    )
    spread: dict[str, list[dict[str, float]]] = {}
    for row in graded:
        spread.setdefault(row["external_id"], []).append(row["predicted"])
    changed = sum(len({p[name] for p in runs}) > 1 for runs in spread.values() for name in names)
    provider, model = provider_name, "mock"
    if provider_name == "deepseek":
        model = get_settings().deepseek_model
    result: dict[str, object] = {
        "prompt_version": version,
        "provider": provider,
        "model": model,
        "n": len(graded),
        "repeats": repeats,
        "criteria": per_criterion_metrics(predictions, golds, names),
        "overall_mae": overall_mae(predictions, golds, names),
        "total_score_mae": total_score_mae(totals, gold_totals),
        "total_score_bias": round(
            sum(a - b for a, b in zip(totals, gold_totals, strict=True)) / len(totals), 4
        ),
        "pearson_total": pearson(totals, gold_totals),
        "spearman_total": spearman(totals, gold_totals),
        "rubric_adherence_rate": rubric_adherence(int(str(row["attempts"])) for row in rows),
        "model_calls": model_calls,
        "rejected_outputs": rejected,
        "scores_that_changed_between_repeats": f"{changed} of {len(ids) * len(names)}",
        **needs_review_stats([row["needs_review"] for row in graded], errors),
    }
    seconds = sorted(float(str(row["seconds"])) for row in rows if "seconds" in row)
    if seconds:
        result["p50_seconds"] = round(statistics.median(seconds), 2)
        result["max_seconds"] = round(seconds[-1], 2)
        result["usd_per_submission"] = round(
            sum(float(str(row["cost_usd"])) for row in rows) / len(rows), 6
        )
    result["rows"] = rows
    return result


def render_summary_markdown(results: list[dict[str, Any]]) -> str:
    criteria = list(results[0]["criteria"])
    model = f"{results[0]['provider']}, {results[0]['model']}"
    lines = [
        "# RubricRunner evaluation",
        "",
        f"Provider: {model}. Reference: 12 essays scored by an AI model, not by a teacher.",
    ]

    def table(title: str, headers: list[str], cells: Callable[[dict[str, Any]], list[str]]) -> None:
        lines.extend(["", f"### {title}", "", "| Prompt | " + " | ".join(headers) + " |"])
        lines.append("|" + "---|" * (len(headers) + 1))
        for result in results:
            row = " | ".join(cells(result))
            lines.append(f"| `{result['prompt_version']}` | {row} |")

    for title, metric, form in (
        ("Exact match", "exact_match_rate", ".0%"),
        ("Within 1 point", "within_1_rate", ".0%"),
        ("Mean absolute error", "mae", ".2f"),
    ):
        table(title, criteria, lambda r, m=metric, f=form: [format(r["criteria"][c][m], f) for c in criteria])  # type: ignore[misc]
    table(
        "All criteria",
        ["Graded", "Criterion error", "Total error", "Total bias", "Spearman", "Rejected outputs",
         "Scores that changed between repeats", "Sent to review", "Sent to review and off by more than 1"],
        lambda r: [
            str(r["n"]), f"{r['overall_mae']:.2f}", f"{r['total_score_mae']:.2f}",
            f"{r['total_score_bias']:+.2f}", f"{r['spearman_total']:.3f}",
            f"{r['rejected_outputs']} of {r['model_calls']}",
            r["scores_that_changed_between_repeats"], f"{r['flagged_rate']:.0%}",
            f"{r['flagged_precision']:.0%}",
        ],
    )
    if "p50_seconds" in results[0]:
        table(
            "Speed and cost",
            ["Median time", "Longest time", "Cost per 1,000 essays"],
            lambda r: [f"{r['p50_seconds']:.1f} s", f"{r['max_seconds']:.1f} s", f"${1000 * r['usd_per_submission']:.2f}"],
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Score prompt versions against the reference grades")
    parser.add_argument("--prompt-versions", default=",".join(REGISTRY))
    parser.add_argument("--provider", choices=["mock", "deepseek"], default="mock")
    parser.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args()
    versions = [item.strip() for item in args.prompt_versions.split(",") if item.strip()]

    gold, assignment = load_gold(), load_assignment()
    folder = RESULTS_DIR / ("mock" if args.provider == "mock" else get_settings().deepseek_model)
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for version in versions:
        result = evaluate_version(version, assignment, gold, args.provider, args.repeats)
        results.append(result)
        (folder / f"{version}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    summary = render_summary_markdown(results)
    (folder / "summary.md").write_text(summary)
    print(summary)


if __name__ == "__main__":
    main()
