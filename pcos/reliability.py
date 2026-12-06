"""Exploratory calibration and selective prediction on matched PCOS folds."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, confusion_matrix
from sklearn.model_selection import StratifiedKFold, train_test_split

from pcos.data import SYMPTOMS, load_data
from pcos.models import ClinicalSelector, pipeline as matched_pipeline
from pcos.qsvc_study import row_hash
from pcos.train import SEED, metrics

THRESHOLDS = np.arange(20, 81, 5) / 100
TARGETS = (.6, .7, .8, .9, 1.)
SVM = "Matched RBF SVM"
QSVC = "Matched QSVC"
CONTROL = "Classical average"
HYBRID = "Hybrid average"


def partitions(train, labels, seed):
    fit, remaining = train_test_split(train, test_size=.35, random_state=seed,
                                     stratify=labels.iloc[train])
    calibrate, policy = train_test_split(remaining, test_size=.5, random_state=seed + 1,
                                         stratify=labels.iloc[remaining])
    return fit, calibrate, policy


def score_model(model, features):
    if hasattr(model, "decision_function"):
        return model.decision_function(features)
    return model.predict_proba(features)[:, 1]


def sigmoid(scores, labels):
    return LogisticRegression(C=1., solver="lbfgs").fit(np.asarray(scores).reshape(-1, 1), labels)


def calibrated(link, scores):
    return link.predict_proba(np.asarray(scores).reshape(-1, 1))[:, 1]


def select_threshold(probabilities, labels):
    return max(THRESHOLDS, key=lambda t: (
        balanced_accuracy_score(labels, probabilities >= t), -abs(t - .5), -t,
    ))


def cutoff(probabilities, threshold, coverage):
    if coverage == 0:
        return np.inf
    if coverage == 1:
        return 0.
    margins = np.sort(np.abs(probabilities - threshold))[::-1]
    return float(margins[max(0, int(np.ceil(coverage * len(margins))) - 1)])


def outcome(labels, predictions, scores, retain, probabilistic=True):
    labels = np.asarray(labels)[retain]
    predictions = np.asarray(predictions)[retain]
    scores = np.asarray(scores)[retain]
    cm = confusion_matrix(labels, predictions, labels=[0, 1]).tolist()
    result = metrics(labels, predictions, scores) if np.unique(labels).size == 2 else {
        "confusion_matrix": cm, "accuracy": float(np.mean(predictions == labels)) if len(labels) else None,
        **dict.fromkeys(("balanced_accuracy", "sensitivity", "specificity", "precision", "f1", "roc_auc")),
    }
    return result | {
        "retained": len(labels), "coverage": float(np.mean(retain)),
        "risk": None if result["accuracy"] is None else 1 - result["accuracy"],
        "brier": float(brier_score_loss(labels, scores)) if probabilistic and len(labels) else None,
    }


def policy_rows(p_policy, p_test, y_policy, y_test):
    threshold = float(select_threshold(p_policy, y_policy))
    predictions = p_test >= threshold
    rows = []
    for target in TARGETS:
        margin = cutoff(p_policy, threshold, target)
        retained = np.abs(p_test - threshold) >= margin
        rows.append({"target": target, "margin": margin, **outcome(y_test, predictions, p_test, retained)})
    return {
        "threshold": threshold, "curve": rows,
        "sensitivity_specificity": [
            {"threshold": float(t), **outcome(y_test, p_test >= t, p_test, np.ones(len(y_test), dtype=bool))}
            for t in THRESHOLDS
        ],
    }


def reliability_bins(probabilities, labels):
    groups = np.minimum((probabilities * 5).astype(int), 4)
    return [
        {"count": int(mask.sum()), "probability_sum": float(probabilities[mask].sum()),
         "positive_count": int(labels[mask].sum())}
        for mask in (groups == index for index in range(5))
    ]


def evaluate_fold(X, y, number, train, test):
    fit, cal, policy = partitions(train, y, SEED + number)
    # The existing selector implementation supports an explicit four-field budget.

    shared = ClinicalSelector(4).fit(X.iloc[fit], y.iloc[fit]).selected_
    models = {
        "Full logistic": (matched_pipeline("Logistic Regression", "all", SEED), X),
        "Full random forest": (matched_pipeline("Random Forest", "all", SEED), X),
        SVM: (matched_pipeline("Matched RBF SVM", 4, SEED), X[shared]),
        QSVC: (matched_pipeline("QSVC", 4, SEED), X[shared]),
        "Matched logistic": (matched_pipeline("Logistic Regression", "all", SEED), X[shared]),
    }
    retain_all = np.ones(len(test), dtype=bool)
    probabilities, defaults = {}, {}
    for name, (model, features) in models.items():
        model.fit(features.iloc[fit], y.iloc[fit])
        # Both learners see the same calibration and policy rows.
        link = sigmoid(score_model(model, features.iloc[cal]), y.iloc[cal])
        scores = score_model(model, features.iloc[test])
        probabilities[name] = (
            calibrated(link, score_model(model, features.iloc[policy])), calibrated(link, scores),
        )
        native = model.predict_proba(features.iloc[test])[:, 1] if hasattr(model, "predict_proba") else None
        defaults[name] = {
            "uncalibrated_default": outcome(
                y.iloc[test], model.predict(features.iloc[test]), native if native is not None else scores,
                retain_all, probabilistic=native is not None,
            ),
            "calibrated_default": outcome(y.iloc[test], probabilities[name][1] >= .5,
                                          probabilities[name][1], retain_all),
            "calibrated_bins": reliability_bins(probabilities[name][1], y.iloc[test]),
            "native_bins": reliability_bins(native, y.iloc[test]) if native is not None else None,
        }
    for name, pair in ((CONTROL, (SVM, "Matched logistic")), (HYBRID, (SVM, QSVC))):
        probabilities[name] = tuple((a + b) / 2 for a, b in zip(*(probabilities[k] for k in pair)))
        p_test = probabilities[name][1]
        defaults[name] = {
            "calibrated_default": outcome(y.iloc[test], p_test >= .5, p_test, retain_all),
            "calibrated_bins": reliability_bins(p_test, y.iloc[test]), "native_bins": None,
        }
    results = {
        name: defaults[name] | policy_rows(p_policy, p_test, y.iloc[policy], y.iloc[test])
        for name, (p_policy, p_test) in probabilities.items()
    }
    decisions = {
        name: tuple(p >= results[name]["threshold"] for p in probabilities[name])
        for name in (SVM, QSVC)
    }
    agreement_policy = decisions[SVM][0] == decisions[QSVC][0]
    agreement_test = decisions[SVM][1] == decisions[QSVC][1]
    svm_policy, svm_test = probabilities[SVM]
    threshold = results[SVM]["threshold"]
    same_budget = cutoff(svm_policy, threshold, float(agreement_policy.mean()))
    agree = outcome(y.iloc[test], decisions[SVM][1], svm_test, agreement_test)
    disagree = outcome(y.iloc[test], decisions[SVM][1], svm_test, ~agreement_test)
    return {
        "fold": number, "features": shared,
        "row_hashes": {key: row_hash(ids) for key, ids in
                       zip(("fit", "calibration", "policy", "evaluation"), (fit, cal, policy, test))},
        "counts": [len(ids) for ids in (fit, cal, policy, test)], "models": results,
        "agreement": agree, "disagreement": disagree,
        "agreement_policy_coverage": float(agreement_policy.mean()),
        "matched_svm_confidence": outcome(
            y.iloc[test], decisions[SVM][1], svm_test, np.abs(svm_test - threshold) >= same_budget,
        ),
        "error_counts": {
            "svm_only_correct": int(np.sum((decisions[SVM][1] == y.iloc[test]) & ~agreement_test)),
            "qsvc_only_correct": int(np.sum((decisions[QSVC][1] == y.iloc[test]) & ~agreement_test)),
        },
    }


def summarize(rows):
    fields = ("accuracy", "balanced_accuracy", "sensitivity", "specificity", "f1", "roc_auc",
              "coverage", "risk", "brier")
    values = {field: [row[field] for row in rows if row[field] is not None] for field in fields}
    return {
        "mean": {key: float(np.mean(items)) if items else None for key, items in values.items()},
        "sd": {key: float(np.std(items, ddof=1)) if len(items) > 1 else None for key, items in values.items()},
        "defined_folds": {key: len(items) for key, items in values.items()},
        "confusion_matrix": np.sum([row["confusion_matrix"] for row in rows], axis=0).tolist(),
    }


def summarize_folds(folds):
    results = {}
    for name in folds[0]["models"]:
        rows = [fold["models"][name] for fold in folds]
        results[name] = {
            key: summarize([row[key] for row in rows])
            for key in ("uncalibrated_default", "calibrated_default") if key in rows[0]
        } | {
            "curve": [{"target": t, **summarize([row["curve"][i] for row in rows])}
                      for i, t in enumerate(TARGETS)],
        }
    return {
        "models": results,
        **{name: summarize([fold[name] for fold in folds])
           for name in ("agreement", "disagreement", "matched_svm_confidence")},
        "error_counts": {key: sum(f["error_counts"][key] for f in folds) for key in folds[0]["error_counts"]},
    }


def run(path, output, sheet="Full_new", smoke=False):
    X, y, audit = load_data(path, sheet)
    if len(X) != 541:
        raise ValueError("Use the original 541-record workbook.")
    X = X[[name for name in X if name in SYMPTOMS]]
    ids = np.arange(len(X))
    if smoke:
        ids, _ = train_test_split(ids, train_size=90, stratify=y, random_state=SEED)
    splits = StratifiedKFold(2 if smoke else 5, shuffle=True, random_state=SEED)
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    for number, (train, test) in enumerate(splits.split(ids, y.iloc[ids]), 1):
        print(f"Reliability fold {number} | {len(train)} outer train | {len(test)} evaluation", flush=True)
        rows.append(evaluate_fold(X, y, number, ids[train], ids[test]))
    report = {
        "schema": "pcos-reliability-v1", "exploratory": True, "smoke": smoke, "seed": SEED,
        "records": len(ids), "sheet": audit["sheet"],
        "dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "folds": rows, "summary": summarize_folds(rows),
    }
    from pcos.reliability_figures import save_figures

    save_figures(report, output)
    (output / "report.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sheet", default="Full_new")
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    run(args.data, args.output, args.sheet, smoke=args.smoke)


if __name__ == "__main__":
    main()
