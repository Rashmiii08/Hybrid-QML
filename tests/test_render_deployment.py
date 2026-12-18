"""Verify the production server and private artifact setup without external services."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import stat
import subprocess
import sys
from urllib.error import HTTPError
from zipfile import ZipFile, ZipInfo

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient

from pcos import private_artifacts, serve


HOST = "qureva-demo.onrender.com"
ORIGIN = f"https://{HOST}"
AUTH_HEADERS = {"Origin": ORIGIN, "X-Qureva-Request": "1"}
ACCOUNT = {
    "email": "deployment@example.org", "display_name": "Fictional Deployment Account",
    "password": "fictional-deployment-passphrase",
}


@pytest.fixture
def frontend(tmp_path):
    dist = tmp_path / "web" / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text('<html><title>Qureva AI</title><script src="/assets/test.js"></script></html>')
    (dist / "assets" / "test.js").write_text('console.log("fixture");')
    (tmp_path / "runs").mkdir()
    (tmp_path / "runs" / "private.json").write_text("{}")
    return dist


def test_production_serves_public_build_and_api_on_one_origin(frontend, monkeypatch):
    monkeypatch.setenv("QUREVA_RUNS_DIR", str(frontend.parent.parent / "runs"))
    with TestClient(serve.web_application(frontend), base_url="http://127.0.0.1") as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert "Qureva AI" in client.get("/").text
        assert client.get("/assets/test.js").text == 'console.log("fixture");'
        assert client.get("/api/health").json()["reports"]["benchmark"] == "missing"
        assert client.get("/api/models").status_code == 404
        assert client.get("/api/no-such-route").json() == {"detail": "Not Found"}
        assert client.get("/openapi.json").status_code == 200
        for path in ("/runs/private.json", "/data/PCOS.xlsx", "/.qureva/auth.sqlite3", "/.env"):
            assert client.get(path).status_code == 404


def test_liveness_import_does_not_load_ml_libraries():
    script = """
import sys
from fastapi.testclient import TestClient
from pcos.api import app
assert TestClient(app).get("/healthz").json() == {"status": "ok"}
assert not {"numpy", "pandas", "sklearn", "qiskit", "joblib"}.intersection(sys.modules)
"""
    process = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=15)
    assert process.returncode == 0, process.stderr


def test_guest_mode_never_opens_account_database(frontend, tmp_path, monkeypatch):
    database = tmp_path / "must-not-be-created.sqlite3"
    monkeypatch.setenv("QUREVA_GUEST_ONLY", "1")
    monkeypatch.setenv("QUREVA_AUTH_DB", str(database))
    with TestClient(serve.web_application(frontend, ORIGIN), base_url=f"http://{HOST}") as client:
        response = client.get("/api/auth/session", headers={"Cookie": "qureva_session=" + "A" * 43})
        assert response.json() == {"user": None, "expires_at": None, "csrf_token": None, "guest_only": True}
        assert response.headers["Cache-Control"] == "no-store"
        assert client.get("/api/auth/profile").status_code == 403
        assert client.get("/api/auth/assessments").status_code == 403
        assert client.post("/api/auth/signup", json=ACCOUNT, headers=AUTH_HEADERS).status_code == 403
        assert client.post("/api/auth/assessments/run/reliability", json={
            "example_id": "classification",
        }, headers=AUTH_HEADERS).status_code == 403
    assert not database.exists()


def test_tls_ingress_sets_secure_cookies_and_uses_configured_origin(frontend, tmp_path, monkeypatch):
    monkeypatch.setenv("QUREVA_GUEST_ONLY", "0")
    monkeypatch.setenv("QUREVA_AUTH_DB", str(tmp_path / "accounts.sqlite3"))
    with TestClient(serve.web_application(frontend, ORIGIN), base_url=f"http://{HOST}") as client:
        response = client.post("/api/auth/signup", json=ACCOUNT, headers=AUTH_HEADERS)
        assert response.status_code == 201
        cookie = response.headers["set-cookie"].lower()
        assert all(attribute in cookie for attribute in ("__host-qureva_session=", "secure", "httponly", "samesite=strict", "path=/"))
        assert client.get(ORIGIN + "/api/auth/profile").json()["email"] == ACCOUNT["email"]
        assert client.get("/api/auth/session", headers={"Host": "unconfigured.example.org"}).status_code == 400
        assert client.get("/healthz", headers={"Host": "127.0.0.1"}).status_code == 200
        assert client.post("/api/auth/login", json=ACCOUNT, headers={
            **AUTH_HEADERS, "Origin": "https://unconfigured.example.org",
        }).status_code == 403


def test_unconfigured_public_http_connection_cannot_enable_accounts(frontend):
    with TestClient(serve.web_application(frontend), base_url=f"http://{HOST}") as client:
        assert client.get("/api/auth/session", headers={"X-Forwarded-Proto": "https"}).status_code == 403


def zip_content(extra=None):
    data = BytesIO()
    with ZipFile(data, "w") as archive:
        for parts in sorted(private_artifacts.REQUIRED_FILES):
            archive.writestr("/".join(parts), b"deployment test fixture")
        if extra is not None:
            archive.writestr(extra, b"unexpected deployment test fixture")
    return data.getvalue()


def fake_download(monkeypatch, content):
    class FixtureOpener:
        def open(self, request, timeout):
            assert request.full_url.startswith("https://")
            assert request.get_header("Authorization") == "Bearer temporary-fixture-token"
            return BytesIO(content)

    def opener(handler):
        assert isinstance(handler, private_artifacts.NoRedirect)
        return FixtureOpener()

    monkeypatch.setattr(private_artifacts, "build_opener", opener)


def test_private_archive_download_and_fingerprints(tmp_path, monkeypatch):
    content = zip_content()
    fake_download(monkeypatch, content)
    runs = private_artifacts.load_private_runs(
        tmp_path, "https://store.example.org/bundle.zip", sha256(content).hexdigest().upper(), "temporary-fixture-token",
    )
    assert runs == tmp_path / "runs"
    assert {path.name for path in runs.iterdir()} == private_artifacts.RUN_NAMES
    assert (runs / "pcos" / "report.json").read_bytes() == b"deployment test fixture"
    assert not (tmp_path / "artifacts.zip").exists()


def test_bad_checksum_does_not_unpack_any_artifacts(tmp_path, monkeypatch):
    fake_download(monkeypatch, zip_content())
    with pytest.raises(private_artifacts.ArtifactError, match="does not match"):
        private_artifacts.load_private_runs(tmp_path, "https://store.example.org/bundle.zip", "0" * 64, "temporary-fixture-token")
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("name", [
    "runs/pcos/../extra.json", "runs/pcos/research.xlsx", "other/pcos/report.json",
    "symlink",
])
def test_unexpected_zip_members_are_rejected_before_extraction(tmp_path, monkeypatch, name):
    if name == "symlink":
        entry = ZipInfo("runs/pcos/unexpected.joblib")
        entry.create_system = 3
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
    else:
        entry = name
    content = zip_content(entry)
    fake_download(monkeypatch, content)
    with pytest.raises(private_artifacts.ArtifactError, match="unexpected entry"):
        private_artifacts.load_private_runs(
            tmp_path, "https://store.example.org/bundle.zip", sha256(content).hexdigest(), "temporary-fixture-token",
        )
    assert not (tmp_path / "runs").exists()


def test_http_and_secret_bearing_transport_errors_are_rejected(tmp_path, monkeypatch):
    url = "https://store.example.org/bundle.zip?signature=fixture-secret"

    class UnavailableStore:
        def open(self, request, timeout):
            raise HTTPError(url, 403, "Expired fixture secret", {}, None)

    monkeypatch.setattr(private_artifacts, "build_opener", lambda _: UnavailableStore())
    with pytest.raises(private_artifacts.ArtifactError, match="direct HTTPS"):
        private_artifacts.load_private_runs(tmp_path, "http://store.example.org/bundle.zip", "f" * 64)
    with pytest.raises(private_artifacts.ArtifactError, match="Could not download") as error:
        private_artifacts.load_private_runs(tmp_path, url, "f" * 64)
    assert "fixture-secret" not in str(error.value)


def test_launcher_uses_render_port_one_worker_and_managed_origin(frontend, monkeypatch):
    monkeypatch.chdir(frontend.parent.parent)
    monkeypatch.setenv("PORT", "18321")
    monkeypatch.setenv("RENDER_EXTERNAL_URL", ORIGIN)
    monkeypatch.setenv("QUREVA_GUEST_ONLY", "1")
    for name in ("QUREVA_PUBLIC_ORIGIN", "QUREVA_ARTIFACT_URL", "QUREVA_ARTIFACT_SHA256", "QUREVA_ARTIFACT_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    calls = []
    monkeypatch.setattr(serve.uvicorn, "run", lambda app, **settings: calls.append((app, settings)))
    serve.main()
    assert len(calls) == 1
    app, settings = calls[0]
    assert settings["host"] == "0.0.0.0" and settings["port"] == 18321
    assert settings["workers"] == 1 and settings["proxy_headers"] is False
    with TestClient(app, base_url=f"http://{HOST}") as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/auth/session").json()["guest_only"] is True
    assert Path("web/dist/index.html").exists()
