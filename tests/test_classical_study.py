"""Check study boundaries and all requested model families on software fixtures."""
import numpy as np
import pandas as pd
import pytest

for dependency in ("xgboost", "catboost", "lightgbm"):
    pytest.importorskip(dependency)

from pcos.classical_study import FAMILIES, SELECTORS, FieldSelector, audit_leakage, configs
from pcos.data import SYMPTOMS


@pytest.fixture
def records():
    rng = np.random.default_rng(42)
    y = pd.Series(np.tile([0, 0, 1], 16))
    X = pd.DataFrame(rng.normal(25, 2, size=(len(y), 9)), columns=SYMPTOMS[:9])
    for c in SYMPTOMS[4:5]:
        X[c] = rng.choice([2, 4], size=len(y))
    for c in SYMPTOMS[6:9]:
        X[c] = rng.integers(0, 2, size=len(y))
    X.loc[3, "BMI"] = np.nan
    return X, y


@pytest.mark.parametrize("name", SELECTORS)
def test_selector_keeps_raw_columns_without_refitting_on_validation(records, name):
    X, y = records
    selector = FieldSelector(name).fit(X.iloc[:36], y.iloc[:36])
    selected = selector.selected_.copy()
    heldout = X.iloc[36:] * 500
    assert list(selector.transform(heldout)) == selected
    assert len(selected) == (9 if name == "all" else 8)
    assert selector.selected_ == selected


@pytest.mark.parametrize("family", FAMILIES)
def test_family_fit_predict_and_fold_local_pipelines(records, family):
    X, y = records
    model, grids = configs(family)
    assert len(grids) and any("anova" in values for g in grids for k, values in g.items() if "select" in k)
    X = X.rename(columns={"Height(Cm)": "Field: with punctuation"})
    model.fit(X.iloc[:36], y.iloc[:36])
    assert set(model.predict(X.iloc[36:])) <= {0, 1}
    if family in {"Soft voting", "Stacking"}:
        assert all("select" in fitted.named_steps and "prepare" in fitted.named_steps
                   for fitted in model.named_estimators_.values())


def test_audit_detects_coded_target_and_duplicate_feature(records):
    X, y = records
    X["leak"] = 42 + y
    X["same_age"] = X.iloc[:, 0]
    audit = {"classes": {"0": 32, "1": 16}, "duplicate_records": 0,
             "repeated_identifiers": {}, "excluded_columns": []}
    result = audit_leakage(X, y, audit)
    assert result["exact_or_deterministic_target_encodings"] == ["leak"]
    assert result["identical_feature_pairs"] == [(X.columns[0], "same_age")]
