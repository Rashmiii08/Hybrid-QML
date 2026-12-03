"""Run the held-out experiment and save results in a new local directory."""
import argparse
import hashlib
import json
import platform
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
    precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split

from pcos.data import DIAGNOSTIC_FEATURES, SYMPTOMS, load_data
from pcos.models import pipeline

SEED = 42
CLASSICAL = ("Logistic Regression", "SVM", "Random Forest")
GRIDS = {
    "Logistic Regression": {"model__C": [.1, 1, 10]},
    "SVM": {"model__C": [.1, 1, 10]},
    "Random Forest": {"model__max_depth": [4, 8, None]},
    "QSVC": {"model__C": [.1, 1, 10]},
    "Matched RBF SVM": {"model__C": [.1, 1, 10]},
}


def metrics(y, labels, scores):
    tn, fp, fn, tp = confusion_matrix(y, labels, labels=[0, 1]).ravel()
    return {
        "accuracy": accuracy_score(y, labels),
        "balanced_accuracy": balanced_accuracy_score(y, labels),
        "sensitivity": recall_score(y, labels, zero_division=0),
        "specificity": float(tn / (tn + fp)),
        "precision": precision_score(y, labels, zero_division=0),
        "f1": f1_score(y, labels, zero_division=0),
        "roc_auc": roc_auc_score(y, scores),
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
    }


def evaluate(model, budget, scenario, cohort, train, test, y_train, y_test, output):
    print(f"{scenario} | {cohort} | {model} | {budget} features", flush=True)
    folds = min(3, int(y_train.value_counts().min()))
    if folds < 2 or y_test.nunique() < 2:
        raise ValueError("Each test class needs one record and each train class needs two.")
    cv = StratifiedKFold(n_splits=folds, shuffle=True, random_state=SEED)
    search = GridSearchCV(
        pipeline(model, budget, SEED), GRIDS[model], cv=cv,
        scoring="balanced_accuracy", error_score="raise",
    )
    start = perf_counter()
    search.fit(train, y_train)
    search_time = perf_counter() - start
    fitted = search.best_estimator_
    features = fitted.named_steps["select"].selected_
    test = test.loc[:, features]
    start = perf_counter()
    labels = fitted.predict(test)
    inference_time = perf_counter() - start
    if model == "Random Forest":
        scores = fitted.predict_proba(test)[:, 1]
    else:
        scores = fitted.decision_function(test)
    importance = permutation_importance(
        fitted, test, y_test, scoring="balanced_accuracy",
        n_repeats=3, random_state=SEED,
    )
    artifact = f"{scenario}-{cohort}-{model.lower().replace(' ', '-')}-{budget}.joblib"
    bounds = {}
    for name in features:
        observed = train[name].dropna()
        bounds[name] = None if observed.empty else [
            float(observed.min()), float(observed.max()),
        ]
    joblib.dump({"pipeline": fitted, "features": features, "observed_range": bounds}, output / artifact)
    quantum = None
    if model == "QSVC":
        quantum = {
            "qubits": budget, "feature_map": "ZZ", "repetitions": 1,
            "entanglement": "linear", "backend": "Qiskit exact statevector",
            "shots": None, "final_train_gram_entries": len(train) ** 2,
            "test_gram_entries": len(train) * len(test),
        }
    return {
        "model": model, "scenario": scenario, "cohort": cohort, "budget": budget,
        "features": features, "train_count": len(train), "test_count": len(test),
        "parameters": search.best_params_, "cv_folds": folds,
        "cv_mean": search.best_score_,
        "cv_std": float(search.cv_results_["std_test_score"][search.best_index_]),
        "search_seconds": search_time, "train_seconds": search.refit_time_,
        "inference_seconds": inference_time, "quantum": quantum,
        "artifact": artifact, "metrics": metrics(y_test, labels, scores),
        "predictions": {"actual": y_test.tolist(), "predicted": labels.tolist(), "score": scores.tolist()},
        "importance": [
            {"feature": name, "mean": float(mean), "std": float(std)}
            for name, mean, std in zip(features, importance.importances_mean, importance.importances_std)
        ],
    }


def subset(indices, y, limit):
    if len(indices) <= limit:
        return indices
    selected, _ = train_test_split(
        indices, train_size=limit, stratify=y.iloc[indices], random_state=SEED,
    )
    return np.sort(selected)


def full_split(y):
    return train_test_split(
        np.arange(len(y)), test_size=.25, stratify=y, random_state=SEED,
    )


def run(path, output, sheet=None, quantum_train=96, quantum_test=36, qubits=(2, 4)):
    if min(quantum_train, quantum_test) < 4:
        raise ValueError("Quantum sample caps must be at least four.")
    X, y, data_report = load_data(path, sheet)
    train_ids, test_ids = full_split(y)
    report = {
        "data": data_report, "seed": SEED, "dataset_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        "split": {"test_fraction": .25, "train": len(train_ids), "test": len(test_ids)},
        "runtime": {"platform": platform.platform(), "python": platform.python_version(),
                    "processor": platform.processor() or platform.machine(),
                    "packages": {name: version(name) for name in (
                        "numpy", "pandas", "scikit-learn", "qiskit", "qiskit-machine-learning")}},
        "results": [], "failures": [],
    }
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    matched_train = subset(train_ids, y, quantum_train)
    matched_test = subset(test_ids, y, quantum_test)
    scenarios = {
        "symptoms": [name for name in X if name in SYMPTOMS],
        "clinical": [name for name in X if name not in DIAGNOSTIC_FEATURES],
        "diagnostic_assisted": list(X),
    }
    for scenario, features in scenarios.items():
        if len(features) < 2:
            report["failures"].append({"scenario": scenario, "error": "Fewer than two eligible inputs."})
            continue
        experiments = [
            ("classical", model, budget, train_ids, test_ids)
            for model in CLASSICAL for budget in ("all", 2, 4, 6, 8)
            if budget == "all" or budget < len(features)
        ]
        experiments.extend(
            ("matched", model, budget, matched_train, matched_test)
            for budget in qubits if budget <= len(features)
            for model in ("Matched RBF SVM", "QSVC")
        )
        for cohort, model, budget, fit_ids, eval_ids in experiments:
            try:
                result = evaluate(
                    model, budget, scenario, cohort, X.iloc[fit_ids][features],
                    X.iloc[eval_ids][features], y.iloc[fit_ids], y.iloc[eval_ids], output,
                )
            except Exception as exc:
                if model != "QSVC":
                    raise
                print(f"QSVC failed: {exc}", flush=True)
                report["failures"].append({
                    "scenario": scenario, "cohort": cohort, "model": model,
                    "budget": budget, "error": str(exc),
                })
            else:
                report["results"].append(result)
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sheet")
    parser.add_argument("--qsvc-study", action="store_true", help="Run only the exploratory matched symptom study.")
    parser.add_argument("--study-sizes", nargs="+", type=int, default=[96, 160, 240])
    parser.add_argument("--study-repeats", type=int, default=2)
    parser.add_argument("--quantum-train", default=96, type=int)
    parser.add_argument("--quantum-test", default=36, type=int)
    parser.add_argument("--qubits", nargs="+", type=int, choices=[2, 4], default=[2, 4])
    args = parser.parse_args()
    if args.qsvc_study:
        from pcos.qsvc_study import run_study

        run_study(
            args.data, args.output, args.sheet, args.study_sizes, args.qubits,
            args.study_repeats,
        )
        return 0
    report = run(args.data, args.output, args.sheet, args.quantum_train, args.quantum_test, args.qubits)
    return bool(report["failures"])


if __name__ == "__main__":
    raise SystemExit(main())
