"""Tests for the read-only QAMO-FS diagnostic report."""
import copy

import pytest

from pcos.qamo_diagnose import diagnostics


def test_diagnostics_reports_saved_choices_without_mutating_data():
    candidate = {
        "budget": 3, "recipe": "anova_swap",
        "circuit": {"repetitions": 1, "entanglement": "linear"},
        "balanced_accuracy": .74, "sensitivity": .8,
        "stability": .5, "work": 128,
        "fold_features": [["BMI", "Cycle(R/I)", "Pimples(Y/N)"]],
    }
    stronger = {**candidate, "budget": 4, "balanced_accuracy": .78, "work": 256}
    report = {
        "schema": "pcos-qamo-v1",
        "folds": [{
            "fold": 1, "resource_choice": candidate,
            "candidates": [candidate, stronger],
        }],
        "results": [
            {"fold": 1, "method": "QAMO-FS adaptive budget",
             "model": "QSVC", "budget": 3,
             "features": ["BMI", "Cycle(R/I)", "Pimples(Y/N)"],
             "metrics": {"balanced_accuracy": .67, "sensitivity": .7, "specificity": .64}},
            {"fold": 1, "method": "ANOVA", "model": "QSVC", "budget": 3,
             "features": ["BMI", "Cycle(R/I)", "Weight gain(Y/N)"],
             "metrics": {"balanced_accuracy": .73, "sensitivity": .74, "specificity": .72}},
        ],
    }
    original = copy.deepcopy(report)
    rows = diagnostics(report)
    assert report == original
    assert rows[0]["adaptive_selection"]["outer_balanced_accuracy"] == .67
    assert rows[0]["best_inner_score_candidate"]["budget"] == 4
    assert rows[0]["matched_outer_baselines"][0]["method"] == "ANOVA"


def test_rejects_missing_or_wrong_schema():
    with pytest.raises(ValueError, match="pcos-qamo-v1"):
        diagnostics({"schema": "unknown"})
    with pytest.raises(ValueError, match="folds"):
        diagnostics({"schema": "pcos-qamo-v1", "folds": [], "results": []})
