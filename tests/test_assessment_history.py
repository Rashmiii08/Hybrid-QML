"""History authorization and persistence with isolated stores and fictional inputs."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
import sqlite3
import time
from unittest.mock import Mock

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from pcos import api, history, reliability_bundle
from pcos.auth import hasher
from pcos.auth_store import _engine, schema, users, sessions, attempts


ORIGIN = "https://testserver"
AUTH = "/api/auth"
HISTORY = AUTH + "/assessments"
COOKIE = "__Host-qureva_session"
HEADERS = {"Origin": ORIGIN, "X-Qureva-Request": "1"}
ACCOUNT = {"email": "history@example.org", "password": "fictional-history-passphrase"}
MODEL = "clinical-classical-logistic-regression-all.joblib"
BENCHMARK = HISTORY + "/run/benchmark/" + MODEL
RELIABILITY = HISTORY + "/run/reliability"
AGE = "Age (yrs)"
PULSE = "Pulse rate(bpm)"
WEIGHT = "Weight (Kg)"
INPUTS = {AGE: 26, PULSE: 45, WEIGHT: None}


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    path = tmp_path / "auth.sqlite3"
    monkeypatch.setenv("QUREVA_AUTH_DB", str(path))
    return path


@pytest.fixture
def client(db_path):
    with TestClient(api.app, base_url=ORIGIN) as browser:
        yield browser


@pytest.fixture
def benchmark(tmp_path, monkeypatch):
    root = tmp_path / "benchmark"
    root.mkdir()
    monkeypatch.setenv("PCOS_RUN_DIR", str(root))
    # The file fingerprints and stored report are real. The estimator double
    # verifies call counts without changing or requiring any fitted bundles.
    (root / MODEL).write_bytes(b"test model fingerprint")
    row = {
        "artifact": MODEL, "model": "Logistic Regression", "scenario": "clinical",
        "cohort": "classical", "features": list(INPUTS), "train_count": 405, "test_count": 136,
        "quantum": None, "metrics": {"balanced_accuracy": .81}, "predictions": {"ignore": "omitted"},
    }
    (root / "report.json").write_text(json.dumps({"data": {}, "results": [row]}))
    pipeline = Mock()
    pipeline.predict.return_value = [1]
    monkeypatch.setattr(api, "bundle", lambda model: {
        "features": list(INPUTS), "pipeline": pipeline,
        "observed_range": {AGE: [20, 48], PULSE: [13, 82], WEIGHT: [32, 108]},
    })
    return root, pipeline


def register(client, account=ACCOUNT):
    reply = client.post(AUTH + "/signup", json={**account, "display_name": "Demo Historian"}, headers=HEADERS)
    assert reply.status_code == 201
    return {**HEADERS, "X-CSRF-Token": reply.json()["csrf_token"]}


def run(client, headers):
    reply = client.post(BENCHMARK, json={"inputs": INPUTS}, headers=headers)
    assert reply.status_code == 200
    assert reply.headers["cache-control"] == "no-store"
    return reply.json()


def save(client, headers, receipt):
    return client.post(HISTORY, json={"receipt": receipt, "fictional": True}, headers=headers)


def test_explicit_save_survives_new_session_and_unavailable_artifacts(client, db_path, benchmark, monkeypatch):
    root, pipeline = benchmark
    headers = register(client)
    output = run(client, headers)
    assert {item["code"] for item in output["validation"]["issues"]} == {"resting_pulse", "imputation"}
    assert client.get(HISTORY).json()["entries"] == []
    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("SELECT count(*) FROM assessment_history").fetchone() == (0,)
        assert db.execute("SELECT count(*) FROM assessment_receipts").fetchone() == (0,)
    reply = save(client, headers, output["receipt"])
    assert reply.status_code == 201
    assert reply.headers["cache-control"] == "no-store"
    summary = reply.json()
    assert summary["kind"] == "benchmark" and summary["classification"] == output["experimental_class"]
    assert "60–100 bpm" in summary["warnings"][0]
    assert "inputs" not in summary
    record_path = f"{HISTORY}/{summary['id']}"
    original = client.get(record_path).json()
    saved = original["snapshot"]
    assert {field["name"]: field["value"] for field in saved["inputs"]} == INPUTS
    assert saved["classification"] == output["experimental_class"]
    assert saved["validation"] == output["validation"]
    assert saved["disease"] == "PCOS" and saved["model_id"] == MODEL
    assert saved["artifact_sha256"] == sha256((root / MODEL).read_bytes()).hexdigest()
    assert saved["report_sha256"] == sha256((root / "report.json").read_bytes()).hexdigest()
    assert saved["metrics"] == {"balanced_accuracy": .81}
    with closing(sqlite3.connect(db_path)) as db:
        raw, = db.execute("SELECT snapshot FROM assessment_history").fetchone()
        ledger_columns = {col[1] for col in db.execute("PRAGMA table_info(assessment_receipts)")}
    assert ledger_columns == {"id", "owner_id", "expires_at"}
    for value in (ACCOUNT["email"], ACCOUNT["password"], "Demo Historian", client.cookies[COOKIE],
                  headers["X-CSRF-Token"], output["receipt"], "predictions"):
        assert value not in raw

    assert client.post(AUTH + "/logout", headers=headers, json={}).status_code == 204
    assert client.get(record_path).status_code == 401
    monkeypatch.setenv("PCOS_RUN_DIR", str(root / "unavailable"))
    _engine.cache_clear()  # Prove history does not rely on the engine's process cache.
    with TestClient(api.app, base_url=ORIGIN) as browser:
        assert browser.post(AUTH + "/login", headers=HEADERS, json=ACCOUNT).status_code == 200
        assert browser.get(HISTORY).json()["entries"] == [summary]
        reopened = browser.get(record_path)
        assert reopened.status_code == 200 and reopened.json() == original
        assert reopened.headers["cache-control"] == "no-store"
    pipeline.predict.assert_called_once()


def test_concurrent_duplicates_create_one_record_and_delete_cannot_replay(client, benchmark):
    headers = register(client)
    receipt = run(client, headers)["receipt"]
    cookie = f"{COOKIE}={client.cookies[COOKIE]}"

    def duplicate():
        with TestClient(api.app, base_url=ORIGIN) as browser:
            return save(browser, {**headers, "Cookie": cookie}, receipt)

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(lambda _: duplicate(), range(2)))
    assert sorted((first.status_code, second.status_code)) == [200, 201]
    assert first.json() == second.json()
    url = f"{HISTORY}/{first.json()['id']}"
    assert client.delete(url, headers=headers).json() == {"deleted": 1}
    assert client.get(url).status_code == 404
    assert save(client, headers, receipt).status_code == 410
    assert client.get(HISTORY).json()["entries"] == []


def test_account_isolation_and_clear_history(client, benchmark):
    headers = register(client)
    receipts = [run(client, headers)["receipt"] for _ in range(2)]
    ids = [save(client, headers, receipt).json()["id"] for receipt in receipts]
    with TestClient(api.app, base_url=ORIGIN) as second:
        second_headers = register(second, {**ACCOUNT, "email": "other-demo@example.org"})
        assert second.get(HISTORY).json()["entries"] == []
        assert second.get(f"{HISTORY}/{ids[0]}").status_code == 404
        assert second.delete(f"{HISTORY}/{ids[0]}", headers=second_headers).status_code == 404
        assert save(second, second_headers, receipts[0]).status_code == 422
        other = save(second, second_headers, run(second, second_headers)["receipt"]).json()
        assert client.delete(HISTORY, headers=headers).json() == {"deleted": 2}
        assert client.get(HISTORY).json()["entries"] == []
        assert second.get(HISTORY).json()["entries"] == [other]
        assert save(client, headers, receipts[0]).status_code == 410


def test_guest_and_request_guards(client, benchmark):
    assert client.get(HISTORY).status_code == 401
    assert client.post(BENCHMARK, headers=HEADERS, json={"inputs": INPUTS}).status_code == 401
    assert client.post(RELIABILITY, headers=HEADERS, json={"example_id": "classification"}).status_code == 401
    assert save(client, HEADERS, "missing").status_code == 401
    assert client.delete(HISTORY, headers=HEADERS).status_code == 401
    public = client.post(f"/api/models/{MODEL}/predict", json={"inputs": INPUTS})
    assert public.status_code == 200 and "receipt" not in public.json()
    headers = register(client)
    receipt = run(client, headers)["receipt"]
    assert client.get(HISTORY, headers={"Origin": "https://elsewhere.example"}).status_code == 403
    assert save(client, HEADERS, receipt).status_code == 403
    assert save(client, {**headers, "Origin": "https://elsewhere.example"}, receipt).status_code == 403
    assert save(client, {**headers, "Sec-Fetch-Site": "cross-site"}, receipt).status_code == 403
    assert client.delete(HISTORY, headers=HEADERS).status_code == 403
    assert client.delete(HISTORY, headers={"X-CSRF-Token": headers["X-CSRF-Token"]}).status_code == 403
    assert save(client, headers, "x" * 45_000).status_code == 413
    assert client.get(HISTORY).json()["entries"] == []


@pytest.mark.parametrize("values", [
    {**INPUTS, PULSE: 100}, {**INPUTS, AGE: 0}, {**INPUTS, AGE: "private-sentinel"},
    {**INPUTS, WEIGHT: -3}, {**INPUTS, AGE: None, PULSE: None}, {**INPUTS, "unexpected": 1},
])
def test_unaccepted_inputs_never_receive_receipt(client, benchmark, values):
    headers = register(client)
    result = client.post(BENCHMARK, headers=headers, json={"inputs": values})
    assert result.status_code == 422
    assert "receipt" not in result.json() and "private-sentinel" not in result.text
    assert client.get(HISTORY).json()["entries"] == []
    benchmark[1].predict.assert_not_called()


def test_fictional_confirmation_and_receipt_integrity(client, benchmark):
    headers = register(client)
    receipt = run(client, headers)["receipt"]
    payload = {"receipt": receipt, "fictional": False}
    assert client.post(HISTORY, json=payload, headers=headers).status_code == 422
    assert client.post(HISTORY, json={**payload, "fictional": True, "classification": "other"}, headers=headers).status_code == 422
    changed = receipt[:-1] + ("a" if receipt[-1] != "a" else "b")
    assert save(client, headers, changed).status_code == 422
    assert client.get(HISTORY).json()["entries"] == []
    assert save(client, headers, receipt).status_code == 201


def test_expired_receipt_and_revoked_session(client, db_path, benchmark, monkeypatch):
    headers = register(client)
    monkeypatch.setattr(history, "RECEIPT_SECONDS", 0)
    receipt = run(client, headers)["receipt"]
    assert save(client, headers, receipt).status_code == 410
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("UPDATE sessions SET expires_at = ?", (int(time.time()) - 1,))
        db.commit()
    assert client.get(HISTORY).status_code == 401
    assert client.delete(HISTORY, headers=headers).status_code == 401
    assert save(client, headers, receipt).status_code == 401


def test_history_limit_and_temporary_receipt_limit(client, benchmark, monkeypatch):
    monkeypatch.setattr(history, "HISTORY_LIMIT", 1)
    monkeypatch.setattr(history, "ACTIVE_RECEIPT_LIMIT", 1)
    headers = register(client)
    first = run(client, headers)["receipt"]
    second = run(client, headers)["receipt"]
    assert save(client, headers, first).status_code == 201
    assert save(client, headers, first).status_code == 200
    assert save(client, headers, second).status_code == 409
    assert client.delete(HISTORY, headers=headers).json() == {"deleted": 1}
    assert save(client, headers, second).status_code == 429
    assert client.get(HISTORY).json() == {"entries": [], "limit": 1}


def test_fixed_reliability_examples_save_original_policy_context(client, monkeypatch):
    manifest = {
        "model": "Full logistic", "bundle_sha256": "a" * 64, "report_sha256": "b" * 64,
        "schema": "pcos-reliability-bundle-v1", "fold": 1, "target_coverage": .8,
        "examples": [
            {"id": "classification", "inputs": {AGE: 38}},
            {"id": "abstention", "inputs": {AGE: 26}},
        ],
    }
    monkeypatch.setattr(api, "verified_reliability", lambda: (manifest, {"features": [AGE, WEIGHT]}))
    estimator = Mock(side_effect=["positive", "abstained"])
    monkeypatch.setattr(reliability_bundle, "estimate", estimator)
    headers = register(client)
    assert client.post(RELIABILITY, headers=headers, json={"example_id": "classification", "inputs": INPUTS}).status_code == 422
    for example, state in (("classification", "positive"), ("abstention", "abstained")):
        output = client.post(RELIABILITY, headers=headers, json={"example_id": example})
        assert output.status_code == 200 and output.json()["state"] == state
        saved = save(client, headers, output.json()["receipt"])
        assert saved.status_code == 201
        record = client.get(f"{HISTORY}/{saved.json()['id']}").json()["snapshot"]
        assert record["kind"] == "reliability" and record["classification"] == state
        assert record["model_id"] == "model.joblib" and record["model_name"] == "Full logistic"
        assert record["policy_version"] == manifest["schema"] and record["fold"] == manifest["fold"]
        assert record["example_id"] == example and record["target_coverage"] == manifest["target_coverage"]
        assert "metrics" not in record
        assert record["inputs"][1]["value"] is None
    assert estimator.call_count == 2


def test_existing_account_database_is_extended_in_place(client, db_path):
    legacy = create_engine(f"sqlite:///{db_path}", hide_parameters=True)
    password_hash = hasher.hash(ACCOUNT["password"])
    with legacy.begin() as db:
        schema.create_all(db, tables=[users, sessions, attempts])
        db.execute(users.insert().values(email=ACCOUNT["email"], display_name="Existing demo account",
                                        password_hash=password_hash))
    legacy.dispose()
    login = client.post(AUTH + "/login", headers=HEADERS, json=ACCOUNT)
    assert login.status_code == 200 and login.json()["user"]["display_name"] == "Existing demo account"
    assert client.get(HISTORY).json()["entries"] == []
    with closing(sqlite3.connect(db_path)) as db:
        assert db.execute("SELECT password_hash FROM users").fetchone() == (password_hash,)
        assert db.execute("SELECT count(*) FROM assessment_history").fetchone() == (0,)
