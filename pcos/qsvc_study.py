"""Exploratory symptom-only learning curves with matched model inputs."""
import hashlib
import json
import platform
from importlib.metadata import version
from itertools import product
from pathlib import Path
from time import perf_counter

import numpy as np
from qiskit_machine_learning.algorithms import QSVC
from sklearn.metrics import balanced_accuracy_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.svm import SVC

from pcos.data import SYMPTOMS, load_data
from pcos.models import (
    ClinicalSelector, MutualInformationSelector, angle_preprocessor, fidelity_kernel,
)
from pcos.train import SEED, full_split, metrics, subset

SELECTORS = {"anova": ClinicalSelector, "mutual_information": MutualInformationSelector}
C_VALUES = (.1, 1, 10)
GAMMAS = ("scale", .01, .1, 1.0)


def nested_subsets(train_ids, labels, sizes):
    """Stratify from largest to smallest so each smaller cohort is contained."""
    sizes = sorted(set(sizes))
    if not sizes or sizes[0] < 4 or sizes[-1] > len(train_ids):
        raise ValueError("Study sizes must be between 4 and the available training records.")
    cohorts = {}
    current = train_ids
    for size in reversed(sizes):
        current = subset(current, labels, size)
        cohorts[size] = np.sort(current)
    return dict(sorted(cohorts.items()))


def encode_pipeline(selector, budget):
    return make_pipeline(SELECTORS[selector](budget), angle_preprocessor())


def candidate_groups(budget):
    # A two-qubit ZZ map has the same one edge for linear and full entanglement.
    entanglements = ("linear", "full") if budget == 4 else ("linear",)
    for selector in SELECTORS:
        yield selector, [
            {"repetitions": reps, "entanglement": entanglement}
            for reps, entanglement in product((1, 2), entanglements)
        ]


def tune(train, labels, budget, repeats):
    folds = min(3, int(labels.value_counts().min()))
    if folds < 2:
        raise ValueError("Study cohorts need at least two training records per class.")
    cv = list(RepeatedStratifiedKFold(
        n_splits=folds, n_repeats=repeats, random_state=SEED,
    ).split(train, labels))
    results = []
    for selector, circuits in candidate_groups(budget):
        folds_encoded = []
        for fit_ids, val_ids in cv:
            prep = encode_pipeline(selector, budget)
            y_fit, y_val = labels.iloc[fit_ids], labels.iloc[val_ids]
            fit = prep.fit_transform(train.iloc[fit_ids], y_fit)
            val = prep.transform(train.iloc[val_ids])
            folds_encoded.append((fit, val, y_fit, y_val))

        def validate(model, config, choices):
            scores = [[] for _ in choices]
            for fit, val, y_fit, y_val in folds_encoded:
                if config:
                    kernel = fidelity_kernel(budget, **config)
                    gram_fit = kernel.evaluate(fit)
                    gram_val = kernel.evaluate(val, fit)
                    fit, val = gram_fit, gram_val
                for params, fold_scores in zip(choices, scores):
                    svc = SVC(class_weight="balanced", **params).fit(fit, y_fit)
                    fold_scores.append(balanced_accuracy_score(y_val, svc.predict(val)))
            for params, fold_scores in zip(choices, scores):
                results.append({
                    "model": model, "selector": selector, "circuit": config,
                    "parameters": {key: value for key, value in params.items() if key != "kernel"},
                    "cv_mean": float(np.mean(fold_scores)),
                    "cv_std": float(np.std(fold_scores)),
                    "fold_scores": fold_scores,
                })

        validate("RBF SVM", None, [
            {"C": c, "gamma": gamma} for c, gamma in product(C_VALUES, GAMMAS)
        ])
        for circuit in circuits:
            # Qiskit's QSVC uses SVC over the fidelity matrix. Reuse each
            # fold's matrix across C values, then refit a QSVC for evaluation.
            validate("QSVC", circuit, [{"kernel": "precomputed", "C": c} for c in C_VALUES])
    return results, folds


def row_hash(ids):
    return hashlib.sha256(np.asarray(ids, dtype="<i8").tobytes()).hexdigest()


def evaluate_pair(X, labels, train_ids, test_ids, budget, repeats):
    train, y_train = X.iloc[train_ids], labels.iloc[train_ids]
    start = perf_counter()
    candidates, folds = tune(train, y_train, budget, repeats)
    search_seconds = perf_counter() - start
    quantum = max(
        (row for row in candidates if row["model"] == "QSVC"),
        key=lambda row: row["cv_mean"],
    )
    classical = max(
        (row for row in candidates if row["model"] == "RBF SVM"
         and row["selector"] == quantum["selector"]),
        key=lambda row: row["cv_mean"],
    )
    prep = encode_pipeline(quantum["selector"], budget)
    start = perf_counter()
    encoded_train = prep.fit_transform(train, y_train)
    prep_fit_seconds = perf_counter() - start
    y_test = labels.iloc[test_ids]
    start = perf_counter()
    encoded_test = prep.transform(X.iloc[test_ids])
    prep_test_seconds = perf_counter() - start
    evaluated = []
    for choice in (classical, quantum):
        if choice["circuit"]:
            estimator = QSVC(
                quantum_kernel=fidelity_kernel(budget, **choice["circuit"]),
                class_weight="balanced", **choice["parameters"],
            )
        else:
            estimator = SVC(class_weight="balanced", **choice["parameters"])
        start = perf_counter()
        estimator.fit(encoded_train, y_train)
        fit_seconds = perf_counter() - start
        start = perf_counter()
        predictions = estimator.predict(encoded_test)
        inference_seconds = perf_counter() - start
        scores = estimator.decision_function(encoded_test)
        evaluated.append({
            **choice, "metrics": metrics(y_test, predictions, scores),
            "train_seconds": fit_seconds + prep_fit_seconds,
            "inference_seconds": inference_seconds + prep_test_seconds,
        })
    majority = int(y_train.mode().iloc[0])
    baseline = np.full(len(y_test), majority)
    return {
        "train_count": len(train_ids), "test_count": len(test_ids), "budget": budget,
        "train_row_hash": row_hash(train_ids), "test_row_hash": row_hash(test_ids),
        "features": prep[0].selected_, "selector": quantum["selector"],
        "cv_folds": folds, "cv_repeats": repeats, "search_seconds": search_seconds,
        "models": evaluated, "validation_candidates": candidates,
        "majority_baseline": {
            "class": majority, "metrics": metrics(y_test, baseline, baseline),
        },
    }


def run_study(path, output, sheet=None, sizes=(96, 160, 240), budgets=(2, 4), repeats=2):
    if repeats < 1 or not budgets or set(budgets) - {2, 4}:
        raise ValueError("Use budgets 2 and/or 4 and at least one validation repeat.")
    X, labels, audit = load_data(path, sheet)
    X = X.loc[:, [name for name in X if name in SYMPTOMS]]
    if X.shape[1] < max(budgets):
        raise ValueError("The dataset has fewer symptom features than the requested budget.")
    train_ids, test_ids = full_split(labels)
    cohorts = nested_subsets(train_ids, labels, sizes)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    report = {
        "schema": "pcos-qsvc-study-v1", "evaluation": "exploratory",
        "dataset_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        "dataset": {"source": audit["source"], "sheet": audit["sheet"], "records": len(X)},
        "seed": SEED, "partition": {"train": len(train_ids), "test": len(test_ids)},
        "quantum_backend": "Qiskit FidelityStatevectorKernel (exact statevector, no shots)",
        "feature_map": "ZZ", "results": [],
        "runtime": {
            "platform": platform.platform(), "python": platform.python_version(),
            "packages": {name: version(name) for name in (
                "numpy", "pandas", "scikit-learn", "qiskit", "qiskit-machine-learning",
            )},
        },
    }
    for size, cohort in cohorts.items():
        for budget in sorted(set(budgets)):
            print(f"QSVC study | {size} training | {len(test_ids)} test | {budget} symptom inputs", flush=True)
            report["results"].append(evaluate_pair(X, labels, cohort, test_ids, budget, repeats))
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report
