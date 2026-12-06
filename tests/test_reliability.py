import numpy as np
import pandas as pd
import pytest

from pcos.reliability import calibrated, cutoff, outcome, partitions, policy_rows, sigmoid


def test_three_training_partitions_are_disjoint_and_repeatable():
    labels = pd.Series(np.tile([0, 0, 1], 40))
    train = np.arange(90)
    parts = partitions(train, labels, 42)
    assert sorted(np.concatenate(parts)) == list(train)
    assert all(np.isclose(labels.iloc[p].mean(), 1 / 3, atol=.05) for p in parts)
    for left, right in zip(parts, partitions(train, labels, 42)):
        np.testing.assert_array_equal(left, right)


def test_policy_does_not_depend_on_outer_outcomes():
    policy = np.array([.1, .25, .3, .55, .7, .85])
    y_policy = [0, 0, 0, 1, 1, 1]
    test = np.array([.3, .45, .55, .8])
    first = policy_rows(policy, test, y_policy, [0, 0, 1, 1])
    second = policy_rows(policy, test, y_policy, [1, 1, 0, 0])
    assert first["threshold"] == second["threshold"]
    for a, b in zip(first["curve"], second["curve"]):
        assert a["margin"] == b["margin"]
        assert a["coverage"] == b["coverage"]
    assert first["curve"][-1]["coverage"] == 1
    assert np.isinf(cutoff(policy, .5, 0))


def test_sigmoid_and_selective_metrics():
    link = sigmoid([-2, -1, 1, 2], [0, 0, 1, 1])
    probabilities = calibrated(link, [-3, -1, 1, 3])
    assert np.all(np.diff(probabilities) > 0)
    labels = [0, 1, 0, 1]
    scored = outcome(labels, probabilities >= .5, probabilities, np.ones(4, dtype=bool))
    assert scored["balanced_accuracy"] == .5
    assert scored["brier"] is not None
    margins = [-3, -1, 1, 3]
    raw = outcome(labels, probabilities >= .5, margins, np.ones(4, dtype=bool), probabilistic=False)
    assert raw["brier"] is None
    kept = outcome(labels, probabilities >= .5, probabilities, np.array([1, 0, 0, 0], dtype=bool))
    assert kept["coverage"] == pytest.approx(.25)
    assert kept["roc_auc"] is None
    assert kept["confusion_matrix"] == [[1, 0], [0, 0]]
