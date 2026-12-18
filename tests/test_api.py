"""API contract checks using isolated software fixtures."""
import json

import joblib
import pandas as pd
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from pcos.api import app
from pcos.models import pipeline


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PCOS_RUN_DIR", str(tmp_path))
    for variable in ("PCOS_STUDY_DIR", "PCOS_QAMO_DIR", "PCOS_QAMO_REPEATED_DIR", "PCOS_RELIABILITY_STUDY_DIR"):
        monkeypatch.setenv(variable, str(tmp_path / "missing"))
    features = ["Age (yrs)", "hair growth(Y/N)"]
    train = pd.DataFrame([[22, 0], [25, 1], [24, 0], [27, 1]], columns=features)
    y = [0, 0, 1, 1]
    records = []
    for name, artifact in (("Logistic Regression", "logistic.joblib"), ("QSVC", "qsvc.joblib")):
        saved = pipeline(name, 2, 42).fit(train, y)
        joblib.dump({"pipeline": saved, "features": features,
                     "observed_range": {features[0]: [22, 27], features[1]: [0, 1]}}, tmp_path / artifact)
        records.append({
            "artifact": artifact, "features": features, "model": name,
            "scenario": "symptoms", "cohort": "matched", "train_count": 4, "test_count": 2,
            "train_seconds": 1, "inference_seconds": .1,
            "quantum": {"qubits": 2, "repetitions": 1, "entanglement": "linear"} if name == "QSVC" else None,
            "metrics": {"accuracy": 1, "confusion_matrix": [[1, 0], [0, 1]]},
            "importance": [{"feature": features[0], "mean": .2, "std": .1}],
            "predictions": {"actual": [0, 1]},
        })
    path = tmp_path / "report.json"
    path.write_text(json.dumps({"data": {"records": 4, "classes": {"0": 2, "1": 2}, "sheet": "fixture",
                  "missing": {}, "duplicate_records": 0, "correlation": {}, "outliers": {}}, "results": records}))
    with TestClient(app) as test_client:
        yield test_client, tmp_path


def test_health_discovery_and_public_data(client):
    api, _ = client
    health = api.get("/api/health").json()
    assert health == {"status": "ok", "reports": {"benchmark": "available", "learning": "missing",
                                                  "qamo": "missing", "repeated": "missing", "reliability": "missing"}}
    models = api.get("/api/models").json()
    assert {m["id"] for m in models} == {"logistic.joblib", "qsvc.joblib"}
    assert all(m["available"] and "predictions" not in m for m in models)
    assert api.get("/api/dataset").json()["records"] == 4
    assert api.get("/api/research/repeated").status_code == 404
    assert api.get("/api/models/elsewhere.joblib/features").status_code == 404
    assert api.get("/api/models/logistic.joblib/explainability").json()["scope"] == "global"


def test_predictions_use_saved_models_without_training(client, monkeypatch):
    from sklearn.pipeline import Pipeline

    def unexpected_fit(*args, **kwargs):
        pytest.fail("Inference must not refit preprocessing or models")

    monkeypatch.setattr(Pipeline, "fit", unexpected_fit)
    api, _ = client
    for name in ("logistic", "qsvc"):
        prefix = f"/api/models/{name}.joblib"
        fields = api.get(prefix + "/features").json()
        assert fields[0]["label"] == "Age (years)"
        valid = {"inputs": {"Age (yrs)": None, "hair growth(Y/N)": 1}, "explain": True}
        response = api.post(prefix + "/predict", json=valid)
        assert response.status_code == 200
        assert response.json()["imputed_fields"] == ["Age (yrs)"]
        assert response.json()["experimental_class"] in {"PCOS-positive class", "PCOS-negative class"}
        explanation = response.json()["local_explanation"]
        if name == "logistic":
            assert next(row["contribution"] for row in explanation["contributions"]
                        if row["feature"] == "Age (yrs)") == 0
        else:
            assert explanation is None
    circuit = api.get("/api/models/qsvc.joblib/circuit").json()
    assert circuit["qubits"] == 2 and {"h", "p", "cx"} <= {gate["name"] for gate in circuit["gates"]}


def test_local_explanation_matches_fitted_score_and_groups_one_hot_columns(client):
    api, root = client
    prefix = "/api/models/logistic.joblib"
    fitted = joblib.load(root / "logistic.joblib")["pipeline"]
    inputs = {"Age (yrs)": 26., "hair growth(Y/N)": 1.}
    baseline = pd.DataFrame([[None, None]], columns=list(inputs), dtype=float)
    reference_score = fitted.decision_function(baseline)[0]
    global_importance = api.get(prefix + "/explainability").json()

    original = api.post(prefix + "/predict", json={"inputs": inputs}).json()
    response = api.post(prefix + "/predict", json={"inputs": inputs, "explain": True})
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    output = response.json()
    explanation = output.pop("local_explanation")
    assert output == original
    assert explanation["reference_score"] == pytest.approx(reference_score)
    assert explanation["raw_score"] == pytest.approx(fitted.decision_function(pd.DataFrame([inputs]))[0])

    actual = {item["feature"]: item["contribution"] for item in explanation["contributions"]}
    expected = {}
    for feature, value in inputs.items():
        changed = baseline.assign(**{feature: value})
        expected[feature] = fitted.decision_function(changed)[0] - reference_score
    assert actual == pytest.approx(expected)
    assert list(actual) == sorted(expected, key=lambda name: (-abs(expected[name]), name))
    assert reference_score + sum(actual.values()) == pytest.approx(explanation["raw_score"])
    assert api.get(prefix + "/explainability").json() == global_importance


@pytest.mark.parametrize("payload", [
    {"inputs": {"Age (yrs)": -1, "hair growth(Y/N)": 1}},
    {"inputs": {"Age (yrs)": "26", "hair growth(Y/N)": 1}},
    {"inputs": {"Age (yrs)": 26, "hair growth(Y/N)": 3}},
    {"inputs": {"Age (yrs)": None, "hair growth(Y/N)": None}},
    {"inputs": {"Age (yrs)": 26}},
    {"inputs": {"Age (yrs)": 26, "hair growth(Y/N)": 0}, "name": "Extra field"},
])
def test_invalid_inputs_are_rejected(client, payload):
    api, _ = client
    response = api.post("/api/models/logistic.joblib/predict", json={**payload, "explain": True})
    assert response.status_code == 422
    assert "local_explanation" not in response.json()


def test_missing_model_and_corrupt_report(client):
    api, path = client
    (path / "logistic.joblib").unlink()
    assert not api.get("/api/models/logistic.joblib").json()["available"]
    assert api.get("/api/models/logistic.joblib/features").status_code == 404
    (path / "report.json").write_text("{bad data")
    assert api.get("/api/models").status_code == 503


def test_classical_optimization_endpoint_returns_aggregates_only(client, tmp_path, monkeypatch):
    api, _ = client
    monkeypatch.setenv("PCOS_CLASSICAL_STUDY_DIR", str(tmp_path / "missing"))
    assert api.get("/api/research/classical").status_code == 404
    path = tmp_path / "classical"
    path.mkdir()
    monkeypatch.setenv("PCOS_CLASSICAL_STUDY_DIR", str(path))
    details = {
        "models": {"RBF SVM": {"mean": {"accuracy": .8}, "sd": {"accuracy": .02},
                               "confusion_matrix": [[30, 2], [4, 12]],
                               "mean_train_seconds": .1, "mean_prediction_seconds": .01}},
        "permutation_importance": {"Age (yrs)": .01},
    }
    (path / "report.json").write_text(json.dumps({
        "schema": "pcos-classical-study-v1", "audit": {"records": 48}, "outer_folds": 5,
        "summary": {"symptoms": details, "diagnostic_assisted": details},
        "folds": [{"test_hash": "fixture"}], "recommendations": {"artifact": "private.joblib"},
    }))
    response = api.get("/api/research/classical")
    assert response.status_code == 200
    assert response.json()["scenarios"]["symptoms"]["models"]["RBF SVM"]["mean"]["accuracy"] == .8
    assert "folds" not in response.json() and "recommendations" not in response.json()
