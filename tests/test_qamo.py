from itertools import product

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import StratifiedKFold

from pcos.qamo import choose, evaluate, matrices, pareto, search, select_features
from pcos.qsvc_study import row_hash


@pytest.fixture
def records():
    rng = np.random.default_rng(7)
    labels = pd.Series(np.tile([0, 0, 1, 1], 12), index=np.arange(100, 148))
    frame = pd.DataFrame({
        "Age (yrs)": rng.normal(25 + labels, 3),
        "BMI": rng.normal(24 + 3 * labels, 2),
        "Height(Cm)": rng.normal(160, 3, len(labels)),
        "Weight (Kg)": rng.normal(59 + labels, 3),
        "Cycle length(days)": rng.normal(28 + 2 * labels, 2),
    }, index=labels.index)
    frame.iloc[0, 1] = np.nan
    return frame, labels


def test_candidates_use_in_budget_subsets_with_aligned_labels(records):
    frame, labels = records
    for recipe, size in product(("anova", "mutual_information"), (2, 3, 4)):
        original = set(select_features(frame, labels, recipe, size))
        swapped = set(select_features(frame, labels, recipe + "_swap", size))
        assert len(original) == len(swapped) == size
        assert len(original & swapped) == size - 1
    with pytest.raises(ValueError, match="ordered index"):
        select_features(frame, labels.iloc[::-1], "anova", 2)


def test_pareto_discards_dominated_and_retains_resource_tradeoff():
    low_cost = dict(balanced_accuracy=.78, sensitivity=.80, stability=.9, budget=2, work=10)
    high_score = dict(low_cost, balanced_accuracy=.785, budget=4, work=20)
    dominated = dict(low_cost, balanced_accuracy=.70)
    front = pareto([low_cost, high_score, dominated])
    assert front == [low_cost, high_score]
    assert choose(front) == low_cost


def test_inner_search_and_matched_outer_metrics(records):
    frame, labels = records
    fit, test = next(StratifiedKFold(2, shuffle=True, random_state=42).split(frame, labels))
    assert not set(fit) & set(test)
    cv = list(StratifiedKFold(2).split(frame.iloc[fit], labels.iloc[fit]))
    original, _ = search(frame.iloc[fit], labels.iloc[fit], cv, [2])
    changed = labels.copy()
    changed.iloc[test] = 1 - changed.iloc[test]
    rerun, _ = search(frame.iloc[fit], changed.iloc[fit], cv, [2])
    omit_time = lambda rows: [{k: v for k, v in row.items() if k != "kernel_seconds"} for row in rows]
    assert omit_time(original) == omit_time(rerun)
    assert len(original) == 8
    choice = choose(pareto(original))
    output = [
        evaluate(frame, labels, fit, test, 2, choice["recipe"], model, choice, circuit)
        for model, circuit in (("QSVC", choice["circuit"]), ("RBF SVM", None))
    ]
    assert output[0]["features"] == output[1]["features"]
    assert {row["test_hash"] for row in output} == {row_hash(test)}
    for row in output:
        tn, fp, fn, tp = np.asarray(row["metrics"]["confusion_matrix"]).ravel()
        assert tn + fp + fn + tp == len(test)
        assert row["metrics"]["balanced_accuracy"] == pytest.approx(
            (tp / (tp + fn) + tn / (tn + fp)) / 2,
        )
    assert output[0]["kernel_calls"] == 2
    assert output[0]["kernel_seconds"] > 0


def test_three_qubit_fidelity_kernel():
    train = np.array([[.1, .2, .3], [.7, .5, .8], [.2, .1, .9]])
    fit, val, *_ = matrices(train, train[:1], {"repetitions": 2, "entanglement": "full"})
    np.testing.assert_allclose(np.diag(fit), 1)
    np.testing.assert_allclose(val, fit[:1])
    assert 0 < fit[0, 1] < 1
