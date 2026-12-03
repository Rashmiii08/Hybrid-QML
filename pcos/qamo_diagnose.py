"""Read-only diagnostics for an existing QAMO-FS experiment report.

This script never selects a new model, modifies its input, or runs training.
Usage:
    python -m pcos.qamo_diagnose --report runs/pcos_qamo_fs/report.json
"""
import argparse
import json
from pathlib import Path


def diagnostics(report):
    if report.get("schema") != "pcos-qamo-v1":
        raise ValueError("Expected a pcos-qamo-v1 report")
    folds = report.get("folds", [])
    results = report.get("results", [])
    if not folds or not results:
        raise ValueError("Report must contain folds and evaluated results")

    output = []
    for fold in folds:
        number = fold["fold"]
        chosen = fold["resource_choice"]
        candidates = fold["candidates"]
        same_budget = [c for c in candidates if c["budget"] == chosen["budget"]]
        highest_inner = max(candidates, key=lambda c: c["balanced_accuracy"])
        highest_budget = max(same_budget, key=lambda c: c["balanced_accuracy"])
        outer = [r for r in results if r["fold"] == number and r["model"] == "QSVC"]
        selected = next(
            (r for r in outer if r["method"] == "QAMO-FS adaptive budget"), None
        )
        baselines = [
            r for r in outer
            if r["method"] in ("ANOVA", "Mutual information")
            and r["budget"] == chosen["budget"]
        ]
        output.append({
            "fold": number,
            "adaptive_selection": {
                "budget": chosen["budget"],
                "recipe": chosen["recipe"],
                "circuit": chosen["circuit"],
                "inner_balanced_accuracy": chosen["balanced_accuracy"],
                "inner_sensitivity": chosen["sensitivity"],
                "stability": chosen["stability"],
                "work_proxy": chosen["work"],
                "inner_fold_feature_sets": chosen.get("fold_features", []),
                "outer_features": selected["features"] if selected else None,
                "outer_balanced_accuracy": (
                    selected["metrics"]["balanced_accuracy"] if selected else None
                ),
            },
            "best_inner_score_candidate": {
                "budget": highest_inner["budget"],
                "recipe": highest_inner["recipe"],
                "inner_balanced_accuracy": highest_inner["balanced_accuracy"],
                "work_proxy": highest_inner["work"],
            },
            "best_inner_same_budget": {
                "recipe": highest_budget["recipe"],
                "inner_balanced_accuracy": highest_budget["balanced_accuracy"],
            },
            "matched_outer_baselines": [
                {
                    "method": r["method"],
                    "features": r["features"],
                    "balanced_accuracy": r["metrics"]["balanced_accuracy"],
                    "sensitivity": r["metrics"]["sensitivity"],
                    "specificity": r["metrics"]["specificity"],
                }
                for r in baselines
            ],
        })
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    print(json.dumps(diagnostics(report), indent=2))


if __name__ == "__main__":
    main()
