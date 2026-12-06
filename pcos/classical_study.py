"""Nested classical PCOS comparison using the original workbook and new outputs."""
import argparse
import hashlib
import json
import platform
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from importlib.metadata import version
from itertools import combinations
from multiprocessing import get_context
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier, StackingClassifier, VotingClassifier
from sklearn.feature_selection import RFE, f_classif, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

from pcos.data import CATEGORY_VALUES, DIAGNOSTIC_FEATURES, SYMPTOMS, load_data
from pcos.models import categorical_columns, numeric_columns
from pcos.qsvc_study import row_hash
from pcos.train import SEED, metrics

FAMILIES = (
    "Logistic Regression", "RBF SVM", "Random Forest", "XGBoost", "CatBoost",
    "LightGBM", "Soft voting", "Stacking",
)
SELECTORS = ("all", "anova", "mutual_information", "rfe", "model")
MEASURES = ("accuracy", "balanced_accuracy", "sensitivity", "specificity", "precision", "f1", "roc_auc")


class FieldSelector(TransformerMixin, BaseEstimator):
    """Choose original fields using training-only ranks, before one-hot encoding."""

    def __init__(self, strategy="all"):
        self.strategy = strategy

    def fit(self, X, y):
        self.selected_ = list(X.columns)
        budget = min(8, X.shape[1])
        if self.strategy == "all" or budget == X.shape[1]:
            return self
        rank_data = ColumnTransformer([
            ("numeric", SimpleImputer(strategy="median", keep_empty_features=True), numeric_columns),
            ("categorical", SimpleImputer(strategy="most_frequent", keep_empty_features=True), categorical_columns),
        ], verbose_feature_names_out=False).set_output(transform="pandas").fit_transform(X)
        rank_data = rank_data[X.columns]
        if self.strategy == "rfe":
            rfe = RFE(LogisticRegression(class_weight="balanced", max_iter=1000),
                      n_features_to_select=budget, step=.4)
            rfe.fit(StandardScaler().fit_transform(rank_data), y)
            keep = rfe.get_support()
        else:
            if self.strategy == "anova":
                scores = np.full(X.shape[1], -np.inf)
                variable = rank_data.nunique().to_numpy() > 1
                if variable.any():
                    with np.errstate(divide="ignore", invalid="ignore"):
                        scores[variable] = f_classif(rank_data.loc[:, variable], y)[0]
            elif self.strategy == "mutual_information":
                scores = mutual_info_classif(
                    rank_data, y, discrete_features=[name in CATEGORY_VALUES for name in X],
                    random_state=SEED,
                )
            elif self.strategy == "model":
                scores = ExtraTreesClassifier(n_estimators=40, class_weight="balanced",
                                              random_state=SEED, n_jobs=1).fit(rank_data, y).feature_importances_
            else:
                raise ValueError(f"Unknown selector {self.strategy}")
            ranks = np.argsort(-np.nan_to_num(scores, nan=-np.inf), kind="stable")
            keep = np.isin(np.arange(X.shape[1]), ranks[:budget])
        self.selected_ = list(X.columns[keep])
        return self

    def transform(self, X):
        return X.loc[:, self.selected_]


def stable_feature_names(frame):
    """Use internal labels compatible with every booster; keep source labels for reporting."""
    return frame.set_axis([f"f{i}" for i in range(frame.shape[1])], axis=1)


def pipeline(model):
    prep = ColumnTransformer([
        ("numeric", Pipeline([
            ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scale", StandardScaler()),
        ]), numeric_columns),
        ("category", Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]), categorical_columns),
    ]).set_output(transform="pandas")
    return Pipeline([
        ("select", FieldSelector()), ("prepare", prep),
        ("encode_names", FunctionTransformer(stable_feature_names)), ("model", model),
    ])


def estimators():
    logistic = LogisticRegression(max_iter=1500, class_weight="balanced", random_state=SEED)
    forest = RandomForestClassifier(n_estimators=100, class_weight="balanced", random_state=SEED, n_jobs=1)
    light = LGBMClassifier(n_estimators=100, verbosity=-1, random_state=SEED, n_jobs=1)
    base = [("linear", pipeline(logistic)), ("forest", pipeline(forest)), ("boost", pipeline(light))]
    inner_stack = StratifiedKFold(3, shuffle=True, random_state=SEED + 1)
    return {
        "Logistic Regression": (pipeline(logistic), [{"model__C": [.1, 1, 10]}]),
        "RBF SVM": (pipeline(SVC(class_weight="balanced")), [
            {"model__C": [1, 10], "model__gamma": ["scale", .02]},
        ]),
        "Random Forest": (pipeline(forest), [{"model__max_depth": [5, None], "model__min_samples_leaf": [1, 4]}]),
        "XGBoost": (pipeline(XGBClassifier(n_estimators=120, tree_method="hist", n_jobs=1,
                                         random_state=SEED, eval_metric="logloss")), [
            {"model__max_depth": [2, 4], "model__learning_rate": [.05, .12]},
        ]),
        "CatBoost": (pipeline(CatBoostClassifier(iterations=120, random_seed=SEED, thread_count=1,
                                                verbose=False, allow_writing_files=False)), [
            {"model__depth": [3, 5], "model__learning_rate": [.04, .12]},
        ]),
        "LightGBM": (pipeline(light), [{"model__num_leaves": [7, 15], "model__learning_rate": [.04, .12]}]),
        "Soft voting": (VotingClassifier(base, voting="soft", n_jobs=1), [{"weights": [(1, 1, 1), (1, 1, 2)]}]),
        "Stacking": (StackingClassifier(base, cv=inner_stack, stack_method="predict_proba",
                                        final_estimator=LogisticRegression(max_iter=1500), n_jobs=1), [
            {"final_estimator__C": [.1, 1, 10]},
        ]),
    }


def configs(family):
    model, grids = estimators()[family]
    selector_grid = (
        [{f"{member}__select__strategy": [strategy] for member in ("linear", "forest", "boost")}
         for strategy in SELECTORS] if family in {"Soft voting", "Stacking"}
        else [{"select__strategy": list(SELECTORS)}]
    )
    return model, [params | selectors for params in grids for selectors in selector_grid]


def audit_leakage(frame, labels, audit):
    exact = []
    for name in frame:
        present = frame[name].notna()
        values = frame.loc[present, name]
        if len(values) > 0 and (
            np.array_equal(values, labels[present]) or np.array_equal(values, 1 - labels[present])
        ):
            exact.append(name)
        elif values.nunique() > 1 and values.nunique() <= 8 and labels[present].nunique() == 2:
            table = pd.crosstab(values, labels[present])
            if (table.gt(0).sum(axis=1) == 1).all():
                exact.append(name)
    duplicates = [(a, b) for a, b in combinations(frame, 2) if frame[a].equals(frame[b])]
    return {
        "records": len(frame), "classes": audit["classes"],
        "duplicate_records_removed": audit["duplicate_records"],
        "repeated_identifiers": audit["repeated_identifiers"], "excluded_columns": audit["excluded_columns"],
        "exact_or_deterministic_target_encodings": exact, "identical_feature_pairs": duplicates,
        "diagnostic_overlap": sorted(DIAGNOSTIC_FEATURES.intersection(frame)),
    }


def search(family, train, y_train):
    estimator, grid = configs(family)
    cv = StratifiedKFold(3, shuffle=True, random_state=SEED)
    job = GridSearchCV(estimator, grid, cv=cv, scoring="balanced_accuracy", n_jobs=1, error_score="raise")
    start = perf_counter()
    job.fit(train, y_train)
    best = job.best_index_
    info = {
        "family": family, "parameters": job.best_params_, "inner_mean": job.best_score_,
        "inner_std": job.cv_results_["std_test_score"][best],
        "inner_scores": [job.cv_results_[f"split{i}_test_score"][best] for i in range(3)],
        "candidate_count": len(job.cv_results_["params"]),
        "search_seconds": perf_counter() - start, "train_seconds": job.refit_time_,
    }
    return job.best_estimator_, info


def selected_fields(estimator):
    if isinstance(estimator, Pipeline):
        return {"model": estimator["select"].selected_}
    return {name: model["select"].selected_ for name, model in estimator.named_estimators_.items()}


def evaluate(fit, info, X, y):
    start = perf_counter()
    predicted = fit.predict(X)
    elapsed = perf_counter() - start
    scores = fit.predict_proba(X)[:, 1] if hasattr(fit, "predict_proba") else fit.decision_function(X)
    return info | {
        "prediction_seconds": elapsed, "metrics": metrics(y, predicted, scores),
        "selected_fields": selected_fields(fit),
    }


def outer_fold(frame, labels, assignment):
    number, train, test = assignment
    print(f"Classical study outer fold {number} | {len(train)} train and {len(test)} validation", flush=True)
    outcomes = {}
    for scenario, fields in {
        "symptoms": [name for name in frame if name in SYMPTOMS],
        "diagnostic_assisted": list(frame),
    }.items():
        print(f"  Fold {number} | {scenario}", flush=True)
        X = frame[fields]
        fits = [search(family, X.iloc[train], labels.iloc[train]) for family in FAMILIES]
        winner = max(range(len(fits)), key=lambda i: fits[i][1]["inner_mean"])
        outer = [
            evaluate(fit, info, X.iloc[test], labels.iloc[test]) for fit, info in fits
        ]
        importance = permutation_importance(
            fits[winner][0], X.iloc[test], labels.iloc[test], scoring="balanced_accuracy",
            n_repeats=5, random_state=SEED + number,
        )
        outcomes[scenario] = {
            "models": outer, "selected_family": outer[winner]["family"],
            "permutation_importance": dict(zip(fields, importance.importances_mean)),
        }
    return {
        "fold": number, "train_count": len(train), "validation_count": len(test),
        "train_hash": row_hash(train), "validation_hash": row_hash(test), "scenarios": outcomes,
    }


def aggregate(folds):
    result = {}
    for scenario in folds[0]["scenarios"]:
        entries = [fold["scenarios"][scenario] for fold in folds]
        groups = {family: [next(r for r in entry["models"] if r["family"] == family) for entry in entries]
                  for family in FAMILIES}
        groups["Inner-selected family"] = [
            next(r for r in entry["models"] if r["family"] == entry["selected_family"]) for entry in entries
        ]
        result[scenario] = {
            "models": {family: {
                "mean": {m: float(np.mean([row["metrics"][m] for row in rows])) for m in MEASURES},
                "sd": {m: float(np.std([row["metrics"][m] for row in rows], ddof=1)) for m in MEASURES},
                "confusion_matrix": np.sum([row["metrics"]["confusion_matrix"] for row in rows], axis=0).tolist(),
                "mean_train_seconds": float(np.mean([row["train_seconds"] for row in rows])),
                "mean_prediction_seconds": float(np.mean([row["prediction_seconds"] for row in rows])),
                "mean_search_seconds": float(np.mean([row["search_seconds"] for row in rows])),
            } for family, rows in groups.items()},
            "permutation_importance": {
                name: float(np.mean([entry["permutation_importance"][name] for entry in entries]))
                for name in entries[0]["permutation_importance"]
            },
        }
    return result


def final_models(frame, labels, output):
    choices = {}
    for scenario, fields in {
        "symptoms": [name for name in frame if name in SYMPTOMS],
        "diagnostic_assisted": list(frame),
    }.items():
        print(f"Full-data training-only recommendation | {scenario}", flush=True)
        fits = [search(family, frame[fields], labels) for family in FAMILIES]
        best, info = max(fits, key=lambda item: item[1]["inner_mean"])
        filename = f"{scenario}-demo.joblib"
        joblib.dump({"pipeline": best, "features": fields}, output / filename)
        choices[scenario] = info | {"selected_fields": selected_fields(best), "artifact": filename}
    return choices


def run(data, output, sheet, jobs=1):
    if not 1 <= jobs <= 5:
        raise ValueError("Use one to five outer-fold workers.")
    frame, labels, audit = load_data(data, sheet)
    if len(frame) != 541:
        raise ValueError("This study requires the original 541-record workbook.")
    leakage = audit_leakage(frame, labels, audit)
    if leakage["exact_or_deterministic_target_encodings"]:
        raise ValueError("Potential direct target encodings found. Review the workbook before analysis.")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started = perf_counter()
    outer = StratifiedKFold(5, shuffle=True, random_state=SEED)
    tasks = [(i, train, test) for i, (train, test) in enumerate(outer.split(frame, labels), 1)]
    worker = partial(outer_fold, frame, labels)
    if jobs == 1:
        folds = list(map(worker, tasks))
    else:
        with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context("spawn")) as pool:
            folds = list(pool.map(worker, tasks))
    report = {
        "schema": "pcos-classical-study-v1", "exploratory": True, "audit": leakage,
        "dataset_sha256": hashlib.sha256(Path(data).read_bytes()).hexdigest(),
        "sheet": audit["sheet"], "outer_folds": 5, "inner_folds": 3, "seed": SEED, "jobs": jobs,
        "python": platform.python_version(), "platform": platform.platform(),
        "packages": {name: version(name) for name in ("scikit-learn", "xgboost-cpu", "catboost", "lightgbm")},
        "folds": folds, "summary": aggregate(folds), "recommendations": final_models(frame, labels, output),
        "elapsed_seconds": perf_counter() - started,
    }
    from pcos.classical_figures import save_figures

    save_figures(report, output)
    pending = output / "report.json.tmp"
    pending.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    pending.replace(output / "report.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--sheet", default="Full_new")
    parser.add_argument("--jobs", default=1, type=int)
    args = parser.parse_args()
    run(args.data, args.output, args.sheet, args.jobs)


if __name__ == "__main__":
    # Canonical module names keep fitted bundles loadable from other programs.
    from pcos.classical_study import main

    main()
