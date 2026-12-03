"""Nested cross-validation of a bounded quantum-aware feature search."""
import argparse
import hashlib
import json
import platform
from importlib.metadata import version
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np
from qiskit_machine_learning.algorithms import QSVC
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, recall_score
from sklearn.model_selection import StratifiedKFold
from sklearn.svm import SVC

from pcos.data import SYMPTOMS, load_data
from pcos.models import angle_preprocessor, fidelity_kernel
from pcos.qsvc_study import SELECTORS, row_hash
from pcos.train import SEED, metrics, subset

RECIPES = ("anova", "anova_swap", "mutual_information", "mutual_information_swap")
GRIDS = {
    "Logistic Regression": [{"C": c} for c in (.1, 1, 10)],
    "RBF SVM": [{"C": c, "gamma": g} for c, g in product((.1, 1, 10), ("scale", .1, 1))],
    "Random Forest": [{"max_depth": depth, "min_samples_leaf": leaf}
                      for depth, leaf in product((4, None), (1, 4))],
    "QSVC": [{"C": c} for c in (.1, 1, 10)],
}


def select_features(frame, labels, recipe, size):
    """Optionally replace rank k with rank k+1 within the same fold."""
    if not frame.index.equals(labels.index):
        raise ValueError("Feature rows and labels must have the same ordered index.")
    name = recipe.removesuffix("_swap")
    method = SELECTORS[name]
    primary = method(size).fit(frame, labels).selected_
    if recipe.endswith("_swap"):
        expanded = method(size + 1).fit(frame, labels).selected_
        rank_k = set(primary) - set(method(size - 1).fit(frame, labels).selected_)
        keep = set(expanded) - rank_k
        return [column for column in frame if column in keep]
    return primary


def objectives(row):
    return (row["balanced_accuracy"], row["sensitivity"], row["stability"],
            -row["budget"], -row["budget"], -row["work"])


def pareto(rows):
    vectors = [objectives(row) for row in rows]
    return [
        row for row, vector in zip(rows, vectors)
        if not any(all(a >= b for a, b in zip(other, vector)) and other != vector
                   for other in vectors)
    ]


def choose(front):
    best = max(row["balanced_accuracy"] for row in front)
    near = [row for row in front if row["balanced_accuracy"] >= best - .01]
    sensitivity = max(row["sensitivity"] for row in near)
    return min(
        (row for row in near if row["sensitivity"] >= sensitivity - .02),
        key=lambda row: (row["budget"], row["work"], -row["stability"],
                         -row["balanced_accuracy"], -row["sensitivity"]),
    )


def matrices(train, test, circuit):
    kernel = fidelity_kernel(train.shape[1], **circuit)
    start = perf_counter()
    fit = kernel.evaluate(train)
    fit_seconds = perf_counter() - start
    start = perf_counter()
    evaluate = kernel.evaluate(test, train)
    return fit, evaluate, fit_seconds, perf_counter() - start


def estimator(model, parameters):
    if model == "Random Forest":
        return RandomForestClassifier(
            n_estimators=80, class_weight="balanced", random_state=SEED, **parameters,
        )
    if model == "Logistic Regression":
        return LogisticRegression(class_weight="balanced", max_iter=1000, **parameters)
    kernel = "precomputed" if model == "QSVC" else "rbf"
    return SVC(kernel=kernel, class_weight="balanced", **parameters)


def encode(frame, labels, fit, val, recipe, budget):
    columns = select_features(frame.iloc[fit], labels.iloc[fit], recipe, budget)
    prep = angle_preprocessor()
    train = prep.fit_transform(frame.iloc[fit][columns])
    test = prep.transform(frame.iloc[val][columns])
    return columns, train, test


def tune(model, folds, matrices_by_fold=None):
    rows = []
    for params in GRIDS[model]:
        balanced, sensitivity = [], []
        for index, (_, train, val, y_train, y_val) in enumerate(folds):
            fit, evaluate = matrices_by_fold[index][:2] if matrices_by_fold else (train, val)
            pred = estimator(model, params).fit(fit, y_train).predict(evaluate)
            balanced.append(balanced_accuracy_score(y_val, pred))
            sensitivity.append(recall_score(y_val, pred, zero_division=0))
        rows.append({
            "parameters": params, "balanced_accuracy": float(np.mean(balanced)),
            "cv_std": float(np.std(balanced)), "sensitivity": float(np.mean(sensitivity)),
        })
    return max(rows, key=lambda row: (row["balanced_accuracy"], row["sensitivity"]))


def search(frame, labels, splits, budgets):
    candidates, encoded = [], {}
    for budget, recipe in product(budgets, RECIPES):
        folds = [
            (*encode(frame, labels, fit, val, recipe, budget), labels.iloc[fit], labels.iloc[val])
            for fit, val in splits
        ]
        encoded[budget, recipe] = folds
        sets = [set(fold[0]) for fold in folds]
        stability = float(np.mean([
            len(a & b) / len(a | b) for i, a in enumerate(sets) for b in sets[i + 1:]
        ]))
        patterns = ("linear",) if budget == 2 else ("linear", "full")
        for reps, pattern in product((1, 2), patterns):
            circuit = {"repetitions": reps, "entanglement": pattern}
            kernels = [matrices(fold[1], fold[2], circuit) for fold in folds]
            edges = budget - 1 if pattern == "linear" else budget * (budget - 1) // 2
            pairs = sum(len(f[1]) ** 2 + len(f[1]) * len(f[2]) for f in folds)
            candidates.append({
                **tune("QSVC", folds, kernels), "budget": budget, "recipe": recipe,
                "circuit": circuit, "stability": stability, "work": pairs * (2 ** budget) * reps * (budget + edges),
                "kernel_seconds": sum(k[2] + k[3] for k in kernels),
                "kernel_calls": 2 * len(folds), "matrix_entries": pairs,
                "fold_features": [fold[0] for fold in folds],
            })
    return candidates, encoded


def evaluate(frame, labels, fit, test, budget, recipe, model, choice, circuit):
    start = perf_counter()
    columns = select_features(frame.iloc[fit], labels.iloc[fit], recipe, budget)
    prep = angle_preprocessor()
    train = prep.fit_transform(frame.iloc[fit][columns])
    fit_seconds = perf_counter() - start
    start = perf_counter()
    val = prep.transform(frame.iloc[test][columns])
    inference_seconds = perf_counter() - start
    kernel_times = []
    if model == "QSVC":
        kernel = fidelity_kernel(budget, **circuit)
        original_evaluate = kernel.evaluate

        def timed_kernel(*args, **kwargs):
            start = perf_counter()
            matrix = original_evaluate(*args, **kwargs)
            kernel_times.append(perf_counter() - start)
            return matrix

        kernel.evaluate = timed_kernel
        svc = QSVC(quantum_kernel=kernel, class_weight="balanced", **choice["parameters"])
    else:
        svc = estimator(model, choice["parameters"])
    start = perf_counter()
    svc.fit(train, labels.iloc[fit])
    fit_seconds += perf_counter() - start
    start = perf_counter()
    pred = svc.predict(val)
    inference_seconds += perf_counter() - start
    kernel_seconds, kernel_calls = sum(kernel_times), len(kernel_times)
    scores = svc.predict_proba(val)[:, 1] if model == "Random Forest" else svc.decision_function(val)
    return {
        "model": model, "budget": budget, "features": columns,
        "qubits": budget if model == "QSVC" else 0, "circuit": circuit,
        "cv_mean": choice["balanced_accuracy"], "cv_std": choice["cv_std"],
        "parameters": choice["parameters"], "metrics": metrics(labels.iloc[test], pred, scores),
        "train_seconds": fit_seconds, "inference_seconds": inference_seconds,
        "kernel_seconds": kernel_seconds,
        "kernel_calls": kernel_calls,
        "matrix_entries": len(fit) * (len(fit) + len(test)) if model == "QSVC" else 0,
        "train_hash": row_hash(fit), "test_hash": row_hash(test),
    }


def run(path, output, sheet, records=240, outer_folds=3, budgets=(2, 3, 4)):
    frame, labels, audit = load_data(path, sheet)
    frame = frame.loc[:, [name for name in frame if name in SYMPTOMS]]
    if max(budgets) >= frame.shape[1]:
        raise ValueError("The search needs at least one symptom beyond the largest budget.")
    cohort = subset(np.arange(len(frame)), labels, records)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "pcos-qamo-v1", "seed": SEED, "dataset": audit["source"],
        "dataset_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        "records": len(cohort), "outer_folds": outer_folds, "inner_folds": 2,
        "python": platform.python_version(), "platform": platform.platform(),
        "packages": {name: version(name) for name in ("scikit-learn", "qiskit", "qiskit-machine-learning")},
        "folds": [], "results": [],
    }
    outer = StratifiedKFold(n_splits=outer_folds, shuffle=True, random_state=SEED)
    for fold, (fit_rel, test_rel) in enumerate(outer.split(cohort, labels.iloc[cohort]), 1):
        print(f"QAMO-FS outer fold {fold}/{outer_folds}", flush=True)
        fit, test = cohort[fit_rel], cohort[test_rel]
        inner = StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
        outer_train, outer_labels = frame.iloc[fit], labels.iloc[fit]
        candidates, encoded = search(
            outer_train, outer_labels, list(inner.split(outer_train, outer_labels)), budgets,
        )
        frontier = pareto(candidates)
        overall = choose(frontier)
        report["folds"].append({
            "fold": fold, "frontier": frontier, "candidates": candidates,
            "resource_choice": overall, "train_count": len(fit), "test_count": len(test),
        })
        for budget in budgets:
            matched = [row for row in candidates if row["budget"] == budget]
            methods = {
                "QAMO-FS": choose(pareto(matched)),
                **{name: max((r for r in matched if r["recipe"] == recipe),
                             key=lambda r: (r["balanced_accuracy"], r["sensitivity"]))
                   for name, recipe in (("ANOVA", "anova"), ("Mutual information", "mutual_information"))},
            }
            for method, selected in methods.items():
                recipe = selected["recipe"]
                for model in GRIDS:
                    choice = selected if model == "QSVC" else tune(model, encoded[budget, recipe])
                    circuit = selected["circuit"] if model == "QSVC" else None
                    row = evaluate(frame, labels, fit, test, budget, recipe, model, choice, circuit)
                    report["results"].append({"fold": fold, "method": method, **row})
        row = evaluate(frame, labels, fit, test, overall["budget"], overall["recipe"],
                       "QSVC", overall, overall["circuit"])
        report["results"].append({"fold": fold, "method": "QAMO-FS adaptive budget", **row})
    temporary = output / "report.json.tmp"
    temporary.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(output / "report.json")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--sheet")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--records", type=int, default=240)
    parser.add_argument("--outer-folds", type=int, choices=[2, 3, 5], default=3)
    parser.add_argument("--budgets", nargs="+", type=int, choices=[2, 3, 4], default=[2, 3, 4])
    args = parser.parse_args()
    run(args.data, args.output, args.sheet, args.records, args.outer_folds, sorted(set(args.budgets)))


if __name__ == "__main__":
    main()
