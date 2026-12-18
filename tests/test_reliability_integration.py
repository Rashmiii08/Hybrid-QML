"""Tests for the trusted reliability artifact and fictional-only API."""
import json

import joblib
import pandas as pd
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from pcos.api import app
from pcos.models import pipeline
from pcos.reliability import calibrated, score_model, sigmoid
from pcos.reliability_bundle import SCHEMA, digest, estimate, load_verified, runtime


@pytest.fixture
def saved(tmp_path, monkeypatch):
    study, demo = tmp_path / "study", tmp_path / "demo"
    study.mkdir()
    demo.mkdir()
    monkeypatch.setenv("PCOS_RELIABILITY_STUDY_DIR", str(study))
    monkeypatch.setenv("PCOS_RELIABILITY_BUNDLE_DIR", str(demo))
    monkeypatch.setenv("PCOS_RUN_DIR", str(tmp_path / "missing"))
    X = pd.DataFrame({"Age (yrs)": [18, 20, 30, 38]})
    y = [0, 0, 1, 1]
    model = pipeline("Logistic Regression", "all", 42).fit(X, y)
    calibrator = sigmoid(score_model(model, X), y)
    middle = pd.DataFrame({"Age (yrs)": [25]})
    threshold = float(calibrated(calibrator, score_model(model, middle))[0])
    bundle = {"pipeline": model, "calibrator": calibrator, "features": list(X),
              "threshold": threshold, "margin": .02}
    examples = [{"id": name, "inputs": inputs, "verified_state": estimate(bundle, inputs)}
                for name, inputs in (("classification", {"Age (yrs)": 38}),
                                     ("abstention", {"Age (yrs)": 25}))]
    assert [e["verified_state"] for e in examples] == ["positive", "abstained"]
    bins = [{"count": 2, "probability_sum": .6, "positive_count": 1}]
    (study / "report.json").write_text(json.dumps({
        "schema": "pcos-reliability-v1", "records": 541, "smoke": False,
        "folds": [{"models": {"Full logistic": {"native_bins": bins, "calibrated_bins": bins}}}] * 5,
        "summary": {"models": {}, "agreement": {}, "error_counts": {}},
    }))
    joblib.dump(bundle, demo / "model.joblib")
    (demo / "manifest.json").write_text(json.dumps({
        "schema": SCHEMA, "runtime": runtime(), "fold": 1, "target_coverage": .8,
        "threshold": threshold, "margin": .02, "examples": examples,
        "report_sha256": digest(study / "report.json"), "bundle_sha256": digest(demo / "model.joblib"),
    }))
    return study, demo


def test_research_and_actual_loaded_fictional_decisions(saved):
    study, demo = saved
    manifest, fit = load_verified(demo, study)
    assert estimate(fit, manifest["examples"][0]["inputs"]) == "positive"
    with TestClient(app) as client:
        r = client.get("/api/reliability/research")
        assert r.status_code == 200
        assert r.json()["calibration"]["Calibrated full logistic"][0]["count"] == 10
        catalog = client.get("/api/reliability/examples").json()["examples"]
        assert {row["id"] for row in catalog} == {"classification", "abstention"}
        assert all("verified_state" not in row for row in catalog)
        for name, state in (("classification", "positive"), ("abstention", "abstained")):
            r = client.post("/api/reliability/assess", json={"example_id": name})
            assert r.status_code == 200 and r.json() == {"state": state}
        assert client.post("/api/reliability/assess", json={"example_id": "personal"}).status_code == 422
        assert client.post("/api/reliability/assess", json={"example_id": "classification", "inputs": {}}).status_code == 422


def test_tamper_blocks_decisions_without_disabling_research(saved):
    _, demo = saved
    (demo / "model.joblib").write_bytes(b"tampered")
    with TestClient(app) as client:
        assert client.get("/api/reliability/research").status_code == 200
        assert client.get("/api/reliability/examples").status_code == 503
        assert client.post("/api/reliability/assess", json={"example_id": "classification"}).status_code == 503
        (demo / "model.joblib").unlink()
        assert client.get("/api/reliability/examples").status_code == 503


def test_explanation_uses_raw_logistic_score_and_respects_abstention(saved):
    study, demo = saved
    manifest, fit = load_verified(demo, study)
    inputs = manifest["examples"][0]["inputs"]
    raw = score_model(fit["pipeline"], pd.DataFrame([inputs]))[0]
    with TestClient(app) as client:
        classified = client.post("/api/reliability/assess", json={"example_id": "classification", "explain": True})
        assert classified.status_code == 200 and classified.json()["state"] == "positive"
        explanation = classified.json()["local_explanation"]
        assert explanation["raw_score"] == pytest.approx(raw)
        assert explanation["reference_score"] + sum(
            item["contribution"] for item in explanation["contributions"]
        ) == pytest.approx(raw)
        abstained = client.post("/api/reliability/assess", json={"example_id": "abstention", "explain": True})
        assert abstained.status_code == 200 and abstained.json() == {"state": "abstained"}
