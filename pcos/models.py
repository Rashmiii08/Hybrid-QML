"""Fold-fitted preprocessing and genuine statevector fidelity classification."""
from functools import partial

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, StandardScaler
from sklearn.svm import SVC

from pcos.data import CATEGORY_VALUES


class ClinicalSelector(TransformerMixin, BaseEstimator):
    """Rank original clinical fields before encoding to preserve feature budgets."""

    def __init__(self, budget="all"):
        self.budget = budget

    def fit(self, X, y):
        self.feature_names_in_ = np.asarray(X.columns)
        if self.budget == "all":
            self.selected_ = list(X.columns)
        else:
            imputed = SimpleImputer(strategy="median", keep_empty_features=True).fit_transform(X)
            selector = SelectKBest(self.score_function(X), k=self.budget).fit(imputed, y)
            self.selected_ = list(self.feature_names_in_[selector.get_support()])
        return self

    def score_function(self, X):
        return f_classif

    def transform(self, X):
        return X.loc[:, self.selected_]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(self.selected_)


class MutualInformationSelector(ClinicalSelector):
    """Use discrete MI for coded categories and continuous MI for measurements."""

    def __init__(self, budget="all", seed=42):
        super().__init__(budget)
        self.seed = seed

    def score_function(self, X):
        return partial(
            mutual_info_classif,
            discrete_features=[name in CATEGORY_VALUES for name in X],
            random_state=self.seed,
        )


def categorical_columns(frame):
    return [c for c in frame if c in CATEGORY_VALUES]


def numeric_columns(frame):
    return [c for c in frame if c not in CATEGORY_VALUES]


def angle_preprocessor():
    return Pipeline([
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("angle", MinMaxScaler(feature_range=(0, np.pi), clip=True)),
    ])


def fidelity_kernel(budget, repetitions=1, entanglement="linear"):
    from qiskit.circuit.library import zz_feature_map
    from qiskit_machine_learning.kernels import FidelityStatevectorKernel

    circuit = zz_feature_map(budget, reps=repetitions, entanglement=entanglement)
    return FidelityStatevectorKernel(feature_map=circuit)


def pipeline(model, budget, seed):
    if model in {"QSVC", "Matched RBF SVM"}:
        prep = angle_preprocessor()
        if model == "QSVC":
            from qiskit_machine_learning.algorithms import QSVC

            estimator = QSVC(
                quantum_kernel=fidelity_kernel(budget),
                class_weight="balanced", random_state=seed,
            )
        else:
            estimator = SVC(class_weight="balanced", random_state=seed)
    else:
        prep = ColumnTransformer([
            ("numeric", Pipeline([
                ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
                ("scale", StandardScaler()),
            ]), numeric_columns),
            ("categorical", Pipeline([
                ("impute", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
                ("encode", OneHotEncoder(handle_unknown="ignore")),
            ]), categorical_columns),
        ])
        estimator = {
            "Logistic Regression": LogisticRegression(max_iter=2000, class_weight="balanced", random_state=seed),
            "SVM": SVC(class_weight="balanced", random_state=seed),
            "Random Forest": RandomForestClassifier(n_estimators=150, class_weight="balanced", random_state=seed),
        }[model]
    return Pipeline([("select", ClinicalSelector(budget)), ("prepare", prep), ("model", estimator)])
