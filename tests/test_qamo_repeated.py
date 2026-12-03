import numpy as np
import pandas as pd
import pytest

from pcos.qamo_repeated import ANOVA, ORIGINAL, REPEATED, compare_fold, inner_splits


def test_repeated_inner_folds_are_stratified_and_reproducible():
    labels = pd.Series([0, 0, 1] * 12)
    frame = pd.DataFrame({"feature": range(len(labels))})
    first = inner_splits(frame, labels, repeated=True)
    second = inner_splits(frame, labels, repeated=True)
    assert len(first) == 9
    for (fit, val), (other_fit, other_val) in zip(first, second):
        np.testing.assert_array_equal(fit, other_fit)
        np.testing.assert_array_equal(val, other_val)
        assert not set(fit) & set(val)
        assert labels.iloc[val].sum() == 4
    for i in range(0, 9, 3):
        np.testing.assert_array_equal(
            np.sort(np.concatenate([val for _, val in first[i:i + 3]])),
            np.arange(len(labels)),
        )
    assert len({tuple(val) for _, val in first}) == 9
    assert len(inner_splits(frame, labels, repeated=False)) == 2


def test_compares_identical_outer_rows_and_reuses_repeated_search_for_anova(monkeypatch):
    from pcos import qamo_repeated as study

    frame = pd.DataFrame({"feature": range(36)})
    labels = pd.Series([0, 0, 1] * 12)
    fit, test = np.arange(30), np.arange(30, 36)
    searches, evaluations = [], []

    def fake_search(train, targets, splits, budgets):
        np.testing.assert_array_equal(train.index, fit)
        np.testing.assert_array_equal(targets.index, fit)
        searches.append(len(splits))
        repeated = len(splits) == 9
        return [
            {"budget": budget, "recipe": recipe, "balanced_accuracy": score,
             "sensitivity": .8, "work": budget, "stability": .8,
             "circuit": {"repetitions": 1}, "matrix_entries": 1, "fold_features": [],
             "kernel_seconds": .1, "kernel_calls": 2 * len(splits)}
            for budget in budgets
            for recipe, score in (("anova", .73), ("anova_swap", .81 if repeated else .75))
        ], {}

    def fake_evaluate(frame_arg, labels_arg, fit_arg, test_arg, budget, recipe, model, choice, circuit):
        assert searches == [2, 9]
        assert frame_arg is frame and labels_arg is labels
        np.testing.assert_array_equal(fit_arg, fit)
        np.testing.assert_array_equal(test_arg, test)
        evaluations.append((budget, recipe, model, choice["balanced_accuracy"]))
        return {"metrics": {"balanced_accuracy": choice["balanced_accuracy"]}}

    monkeypatch.setattr(study, "search", fake_search)
    monkeypatch.setattr(study, "evaluate", fake_evaluate)
    row = compare_fold(frame, labels, fit, test)
    assert [r["method"] for r in row["results"]] == [ORIGINAL, REPEATED, ANOVA, ANOVA, ANOVA]
    assert row["paired_balanced_accuracy_difference"] == pytest.approx(.06)
    assert evaluations[2:] == [(b, "anova", "QSVC", .73) for b in (2, 3, 4)]
    assert row["repeated_search"]["inner_evaluations"] == 9
