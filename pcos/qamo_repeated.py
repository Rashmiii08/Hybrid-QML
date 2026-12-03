"""Controlled nested-CV comparison of original and repeated QAMO-FS."""
import argparse
import hashlib
import json
import platform
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold

from pcos.data import SYMPTOMS, load_data
from pcos.qamo import choose, evaluate, pareto, search
from pcos.train import SEED, subset

BUDGETS = (2, 3, 4)
ORIGINAL = "Original adaptive QAMO-FS"
REPEATED = "Repeated-inner adaptive QAMO-FS"
ANOVA = "Repeated-inner ANOVA QSVC"
SCHEMA = "pcos-qamo-repeated-v1"


def inner_splits(frame, labels, repeated):
    cv = (
        RepeatedStratifiedKFold(n_splits=3, n_repeats=3, random_state=SEED)
        if repeated else StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
    )
    return list(cv.split(frame, labels))


def search_protocol(frame, labels, repeated):
    splits = inner_splits(frame, labels, repeated)
    start = perf_counter()
    candidates, _ = search(frame, labels, splits, BUDGETS)
    adaptive = choose(pareto(candidates))
    anova = {
        budget: max(
            (row for row in candidates if row["recipe"] == "anova" and row["budget"] == budget),
            key=lambda row: (row["balanced_accuracy"], row["sensitivity"]),
        )
        for budget in BUDGETS
    } if repeated else {}
    return {
        "inner_evaluations": len(splits),
        "candidate_count": len(candidates),
        "search_seconds": perf_counter() - start,
        "kernel_seconds": sum(row["kernel_seconds"] for row in candidates),
        "kernel_calls": sum(row["kernel_calls"] for row in candidates),
        "adaptive": adaptive, "anova": anova,
    }


def compare_fold(frame, labels, fit, test):
    train, targets = frame.iloc[fit], labels.iloc[fit]
    # Both searches and all selections finish before any outer scoring.
    original = search_protocol(train, targets, repeated=False)
    repeated = search_protocol(train, targets, repeated=True)
    comparisons = [
        (ORIGINAL, original["adaptive"]),
        (REPEATED, repeated["adaptive"]),
        *((ANOVA, repeated["anova"][budget]) for budget in BUDGETS),
    ]
    rows = []
    for method, selected in comparisons:
        row = evaluate(
            frame, labels, fit, test, selected["budget"], selected["recipe"],
            "QSVC", selected, selected["circuit"],
        )
        rows.append({
            "method": method, **row,
            "selection": {
                "recipe": selected["recipe"], "stability": selected["stability"],
                "inner_sensitivity": selected["sensitivity"], "work": selected["work"],
                "matrix_entries": selected["matrix_entries"],
                "fold_features": selected["fold_features"],
            },
        })
    delta = rows[1]["metrics"]["balanced_accuracy"] - rows[0]["metrics"]["balanced_accuracy"]
    return {
        "train_count": len(fit), "test_count": len(test),
        "original_search": {k: v for k, v in original.items() if k not in {"adaptive", "anova"}},
        "repeated_search": {k: v for k, v in repeated.items() if k not in {"adaptive", "anova"}},
        "paired_balanced_accuracy_difference": delta,
        "results": rows,
    }


def numbered_fold(frame, labels, assignment):
    number, fit, test = assignment
    print(f"Repeated CV outer fold {number} | {len(fit)} train | {len(test)} test", flush=True)
    row = compare_fold(frame, labels, fit, test)
    print(f"  Fold {number} search seconds: original={row['original_search']['search_seconds']:.1f}, "
          f"repeated={row['repeated_search']['search_seconds']:.1f}", flush=True)
    return {"fold": number, **row}


def run(path, output, sheet="Full_new", smoke=False, jobs=1):
    if not 1 <= jobs <= 5:
        raise ValueError("Use between one and five outer-fold workers.")
    frame, labels, audit = load_data(path, sheet)
    if len(frame) != 541:
        raise ValueError(f"The controlled protocol requires the 541-record workbook; got {len(frame)}.")
    frame = frame.loc[:, [name for name in frame if name in SYMPTOMS]]
    if frame.shape[1] <= max(BUDGETS):
        raise ValueError("The search needs at least five symptom features.")
    ids = np.arange(len(frame))
    if smoke:
        ids = subset(ids, labels, 60)
    folds = 2 if smoke else 5
    outer = StratifiedKFold(n_splits=folds, shuffle=True, random_state=SEED)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": SCHEMA, "exploratory": True, "smoke": smoke,
        "dataset": audit["source"], "sheet": audit["sheet"],
        "dataset_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        "records": len(ids), "seed": SEED, "outer_folds": folds, "jobs": jobs,
        "python": platform.python_version(), "platform": platform.platform(),
        "packages": {name: version(name) for name in
                     ("numpy", "scikit-learn", "qiskit", "qiskit-machine-learning")},
        "folds": [],
    }
    start = perf_counter()
    assignments = [
        (number, ids[fit], ids[test])
        for number, (fit, test) in enumerate(outer.split(ids, labels.iloc[ids]), 1)
    ]
    if jobs == 1:
        report["folds"] = [numbered_fold(frame, labels, pair) for pair in assignments]
    else:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            report["folds"] = list(pool.map(numbered_fold, repeat(frame), repeat(labels), assignments))
    report["elapsed_seconds"] = perf_counter() - start
    temporary = output / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(output / "report.json")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sheet", default="Full_new")
    parser.add_argument("--smoke", action="store_true", help="Use 60 workbook records and two outer folds for verification.")
    parser.add_argument("--jobs", type=int, default=1, help="Independent outer-fold workers.")
    args = parser.parse_args()
    run(args.data, args.output, args.sheet, smoke=args.smoke, jobs=args.jobs)


if __name__ == "__main__":
    main()
