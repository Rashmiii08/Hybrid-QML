import numpy as np
import pandas as pd
import pytest

from pcos.models import ClinicalSelector, MutualInformationSelector
from pcos.qsvc_study import candidate_groups, evaluate_pair, nested_subsets, row_hash
from pcos.train import full_split


@pytest.fixture
def symptom_data():
    rng = np.random.default_rng(12)
    labels = pd.Series(np.tile([0, 0, 1], 24))
    frame = pd.DataFrame({
        "Age (yrs)": rng.normal(25, 5, len(labels)),
        "BMI": rng.normal(22 + 4 * labels, 2, len(labels)),
        "Weight gain(Y/N)": rng.binomial(1, .25 + .5 * labels),
        "hair growth(Y/N)": rng.binomial(1, .2 + .6 * labels),
    })
    frame.loc[0, "BMI"] = np.nan
    return frame, labels


def test_nested_subsets_are_stratified_and_reproducible(symptom_data):
    _, labels = symptom_data
    train, test = full_split(labels)
    cohorts = nested_subsets(train, labels, [36, 12, 24])
    repeated = nested_subsets(train, labels, [12, 24, 36])
    assert list(cohorts) == [12, 24, 36]
    assert set(cohorts[12]) < set(cohorts[24]) < set(cohorts[36]) < set(train)
    assert not set(train).intersection(test)
    for size, indices in cohorts.items():
        np.testing.assert_array_equal(indices, repeated[size])
        assert len(indices) == size
        assert labels.iloc[indices].mean() == pytest.approx(1 / 3)


def test_selectors_choose_exact_budget_reproducibly(symptom_data):
    frame, labels = symptom_data
    for factory in (ClinicalSelector, MutualInformationSelector):
        first = factory(2).fit(frame, labels)
        second = factory(2).fit(frame, labels)
        assert first.selected_ == second.selected_
        assert len(first.selected_) == 2
        assert list(first.transform(frame).columns) == first.selected_
    assert all(len(circuits) == 2 for _, circuits in candidate_groups(2))
    assert all(len(circuits) == 4 for _, circuits in candidate_groups(4))


def test_matched_evaluation_and_training_only_tuning(symptom_data):
    frame, labels = symptom_data
    train, test = full_split(labels)
    train_ids = nested_subsets(train, labels, [18])[18]
    result = evaluate_pair(frame, labels, train_ids, test, 2, repeats=2)
    changed = labels.copy()
    changed.iloc[test] = 1 - changed.iloc[test]
    rerun = evaluate_pair(frame, changed, train_ids, test, 2, repeats=2)
    assert result["validation_candidates"] == rerun["validation_candidates"]
    assert result["features"] == rerun["features"]
    assert len(result["features"]) == result["budget"] == 2
    assert result["train_row_hash"] == row_hash(train_ids)
    assert result["test_row_hash"] == row_hash(test)
    svm, qsvc = result["models"]
    assert svm["selector"] == qsvc["selector"] == result["selector"]
    assert "gamma" in svm["parameters"] and qsvc["circuit"]["repetitions"] in [1, 2]
    assert len(qsvc["fold_scores"]) == 6
    for row in (*result["models"], result["majority_baseline"]):
        assert np.sum(row["metrics"]["confusion_matrix"]) == len(test)
        assert 0 <= row["metrics"]["balanced_accuracy"] <= 1
    assert result["majority_baseline"]["class"] == 0
