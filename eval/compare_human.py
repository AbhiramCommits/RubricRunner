"""Compare the saved DeepSeek grades and the AI-written reference with my own scores.

It reads the outputs that run_eval.py saved, so it calls no model.

    python eval/compare_human.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from eval.metrics import overall_mae, per_criterion_metrics, spearman, total_score_mae

DATA = ROOT / "eval" / "data"
RESULTS = ROOT / "eval" / "results" / "deepseek-flash"

Scores = dict[str, float]


def compare(pairs: list[tuple[Scores, Scores]]) -> dict[str, Any]:
    """Metrics for (scores, my scores) pairs."""
    scores, mine = [a for a, _ in pairs], [b for _, b in pairs]
    names = list(mine[0])
    totals, my_totals = [sum(s.values()) for s in scores], [sum(s.values()) for s in mine]
    return {
        "graded": len(pairs),
        "criterion_error": overall_mae(scores, mine, names),
        "total_error": total_score_mae(totals, my_totals),
        "total_bias": round((sum(totals) - sum(my_totals)) / len(pairs), 4),
        "spearman": spearman(totals, my_totals),
        "criteria": {k: v["mae"] for k, v in per_criterion_metrics(scores, mine, names).items()},
    }


def missed(rows: list[dict[str, Any]], human: dict[str, Scores]) -> str:
    """Grades more than 2 points from mine that the review rules let through."""
    off = [
        row["needs_review"]
        for row in rows
        if abs(sum(row["predicted"].values()) - sum(human[row["external_id"]].values())) > 2
    ]
    return f"{off.count(False)} of {len(off)}"


def main() -> None:
    human: dict[str, Scores] = json.loads((DATA / "reference_human.json").read_text())["scores"]
    reference: dict[str, Scores] = json.loads((DATA / "gold_scores.json").read_text())["scores"]
    rows = {"AI reference": compare([(reference[key], human[key]) for key in sorted(human)])}
    reviews: dict[str, str] = {}
    for path in sorted(RESULTS.glob("v*.json")):
        graded = [row for row in json.loads(path.read_text())["rows"] if row["attempts"]]
        rows[f"`{path.stem}`"] = compare([(r["predicted"], human[r["external_id"]]) for r in graded])
        reviews[path.stem] = missed(graded, human)

    names = list(rows["AI reference"]["criteria"])
    lines = [
        "# Compared with my own scores",
        "",
        "| Scored by | Graded | Criterion error | Total error | Total bias | Spearman |",
        "|---|---|---|---|---|---|",
    ]
    for name, r in rows.items():
        lines.append(
            f"| {name} | {r['graded']} | {r['criterion_error']:.2f} | {r['total_error']:.2f} "
            f"| {r['total_bias']:+.2f} | {r['spearman']:.3f} |"
        )
    lines += ["", "Mean error per criterion:", ""]
    lines += ["| Scored by | " + " | ".join(names) + " |", "|" + "---|" * (len(names) + 1)]
    for name, r in rows.items():
        lines.append(f"| {name} | " + " | ".join(f"{r['criteria'][n]:.2f}" for n in names) + " |")
    lines += ["", "Grades more than 2 points from mine, and not sent to review:", ""]
    lines += [f"- `{name}`: {count}" for name, count in reviews.items()]
    text = "\n".join(lines) + "\n"
    (RESULTS / "human.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
