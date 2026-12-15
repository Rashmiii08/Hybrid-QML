"""Authentication uses an isolated SQLite database and fictional accounts."""
from contextlib import closing
import sqlite3
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from argon2 import PasswordHasher
from argon2.exceptions import HashingError
from fastapi.testclient import TestClient

from pcos.api import app


ORIGIN = "https://testserver"
COOKIE = "__Host-qureva_session"
HEADERS = {"Origin": ORIGIN, "X-Qureva-Request": "1"}
ACCOUNT = {"email": "demo@example.org", "password": "fictional-test-passphrase"}
USER = {"email": ACCOUNT["email"], "display_name": "Demo user"}
SIGNUP = {**ACCOUNT, **USER}
CHANGE = {"current_password": ACCOUNT["password"], "new_password": "another-test-passphrase"}
SESSION = "/api/auth/session"
PROFILE = "/api/auth/profile"
PASSWORD = "/api/auth/password"


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "auth.sqlite3"
    monkeypatch.setenv("QUREVA_AUTH_DB", str(path))
    return path


@pytest.fixture
def client(database):
    with TestClient(app, base_url=ORIGIN) as api:
        yield api


def csrf_headers(client):
    return {**HEADERS, "X-CSRF-Token": client.get(SESSION).json()["csrf_token"]}


def test_guest_and_authenticated_session_storage(client, database):
    assert client.get(SESSION).json()["user"] is None
    assert client.get("/api/health").status_code == 200
    assert client.get(PROFILE).status_code == 401
    assert client.post(PASSWORD, headers=HEADERS, json=CHANGE).status_code == 401
    assert not client.cookies

    data = {**ACCOUNT, "email": "  Demo@Example.org ", "display_name": "  Demo user  "}
    response = client.post("/api/auth/signup", headers=HEADERS, json=data)
    assert response.status_code == 201
    assert response.json()["user"] == USER
    assert client.get(PROFILE).json() == USER
    assert response.json()["expires_at"] > time.time()
    cookie = response.headers["set-cookie"].lower()
    assert all(attr in cookie for attr in ("httponly", "samesite=strict", "secure", "path=/"))
    assert "domain=" not in cookie
    token = client.cookies[COOKIE]
    with closing(sqlite3.connect(database)) as db:
        password_hash, = db.execute("SELECT password_hash FROM users").fetchone()
        token_hash, = db.execute("SELECT token_hash FROM sessions").fetchone()
    assert password_hash.startswith("$argon2id$")
    assert PasswordHasher().verify(password_hash, ACCOUNT["password"])
    assert token_hash and token_hash != token
    contents = database.read_bytes()
    assert token.encode() not in contents and ACCOUNT["password"].encode() not in contents
    session = client.get(SESSION)
    assert session.json()["user"] == response.json()["user"]
    assert session.json()["csrf_token"] == response.json()["csrf_token"]
    assert session.json()["csrf_token"]
    assert "no-store" in session.headers["cache-control"]
    for result in (response, session):
        for secret in (ACCOUNT["password"], password_hash, token):
            assert secret not in result.text


def test_rotated_and_logged_out_sessions_are_revoked_server_side(client):
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    previous = client.cookies[COOKIE]
    old_headers = csrf_headers(client)
    assert client.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 200
    current = client.cookies[COOKIE]
    assert current != previous
    assert client.post("/api/auth/logout", headers=old_headers, json={}).status_code == 403
    with TestClient(app, base_url=ORIGIN) as browser:
        def lookup(cookie):
            return browser.get(SESSION, headers={"Cookie": f"{COOKIE}={cookie}"}).json()["user"]

        assert lookup(previous) is None
        assert lookup(current) == USER
        assert client.post("/api/auth/logout", headers=csrf_headers(client), json={}).status_code == 204
        assert COOKIE not in client.cookies
        assert lookup(current) is None
    assert client.post("/api/auth/logout", headers=HEADERS, json={}).status_code == 204
    assert client.get(SESSION).json()["user"] is None


def test_expired_session_is_rejected_even_with_cookie(client, database):
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    with closing(sqlite3.connect(database)) as db:
        db.execute("UPDATE sessions SET expires_at = ?", (int(time.time()) - 1,))
        db.commit()
    assert COOKIE in client.cookies
    assert client.get(PROFILE).status_code == 401
    assert client.get(SESSION).json()["user"] is None


def test_duplicate_account_and_login_errors(client):
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    assert client.post("/api/auth/logout", headers=csrf_headers(client), json={}).status_code == 204
    changed = {"email": ACCOUNT["email"].upper(), "password": "a-different-test-passphrase"}
    assert client.post("/api/auth/signup", headers=HEADERS, json={**SIGNUP, **changed}).status_code == 409
    assert client.post("/api/auth/login", headers=HEADERS, json=SIGNUP).status_code == 422
    unknown = client.post("/api/auth/login", headers=HEADERS, json={**ACCOUNT, "email": "other@example.org"})
    incorrect = client.post("/api/auth/login", headers=HEADERS, json=changed)
    assert unknown.status_code == incorrect.status_code == 401
    assert unknown.json() == incorrect.json()
    assert client.get(SESSION).json()["user"] is None
    login = client.post("/api/auth/login", headers=HEADERS, json={**ACCOUNT, "email": changed["email"]})
    assert login.status_code == 200
    assert login.json()["user"] == USER


@pytest.mark.parametrize("invalid", [
    {"email": "invalid-address"}, {"password": "x" * 11}, {"password": "x" * 129},
    {"display_name": "  "}, {"display_name": "x" * 61}, {"display_name": "Demo\nuser"},
])
def test_invalid_signup_does_not_echo_credentials(client, invalid):
    data = {**SIGNUP, **invalid}
    response = client.post("/api/auth/signup", headers=HEADERS, json=data)
    assert response.status_code == 422
    assert data["password"] not in response.text
    assert client.get(SESSION).json()["user"] is None


def test_session_changes_require_same_origin_json_requests(client):
    assert client.post("/api/auth/signup", json=SIGNUP).status_code == 403
    other_origin = {**HEADERS, "Origin": "https://other.example.org"}
    assert client.post("/api/auth/signup", headers=other_origin, json=SIGNUP).status_code == 403
    assert client.post("/api/auth/signup", headers=HEADERS, data=SIGNUP).status_code == 415
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    foreign = {**csrf_headers(client), **other_origin}
    assert client.post("/api/auth/logout", headers=foreign, json={}).status_code == 403
    assert client.post("/api/auth/logout", headers=HEADERS, json={}).status_code == 403
    assert client.post(PASSWORD, headers=HEADERS, json=CHANGE).status_code == 403
    assert client.post(PASSWORD, headers={**HEADERS, "X-CSRF-Token": "invalid"}, json=CHANGE).status_code == 403
    assert client.get(SESSION).json()["user"] == USER
    assert client.post("/api/auth/login", headers=other_origin, json=ACCOUNT).status_code == 403


def test_password_change_rotates_session_and_revokes_other_browsers(client):
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    previous = client.cookies[COOKIE]
    headers = csrf_headers(client)
    with TestClient(app, base_url=ORIGIN) as browser:
        assert browser.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 200
        assert browser.get(PROFILE).json() == USER
        assert browser.post(PASSWORD, headers=headers, json=CHANGE).status_code == 403
        result = client.post(PASSWORD, headers=headers, json=CHANGE)
        assert result.status_code == 200
        assert result.json()["user"] == USER
        assert result.json()["csrf_token"] != headers["X-CSRF-Token"]
        assert client.cookies[COOKIE] != previous
        assert client.get(PROFILE).json() == USER
        assert browser.get(PROFILE).status_code == 401
        assert browser.get(PROFILE, headers={"Cookie": f"{COOKIE}={previous}"}).status_code == 401
        assert browser.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 401
        updated = {**ACCOUNT, "password": CHANGE["new_password"]}
        assert browser.post("/api/auth/login", headers=HEADERS, json=updated).status_code == 200
    assert client.post("/api/auth/logout", headers=csrf_headers(client), json={}).status_code == 204


@pytest.mark.parametrize("changes, status", [
    ({"current_password": "incorrect-current-password"}, 400),
    ({"new_password": ACCOUNT["password"]}, 400),
    ({"new_password": "too-short"}, 422),
])
def test_failed_password_change_keeps_credentials_and_session(client, changes, status):
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    payload = {**CHANGE, **changes}
    response = client.post(PASSWORD, headers=csrf_headers(client), json=payload)
    assert response.status_code == status
    assert all(password not in response.text for password in payload.values())
    assert client.get(PROFILE).json() == USER
    assert client.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 200


def test_login_rate_limit_and_recovery(client, database):
    for _ in range(5):
        assert client.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 401
    response = client.post("/api/auth/login", headers=HEADERS, json={**ACCOUNT, "email": ACCOUNT["email"].upper()})
    assert response.status_code == 429
    assert 0 < int(response.headers["retry-after"]) <= 300
    assert client.get(SESSION).json()["user"] is None
    with closing(sqlite3.connect(database)) as db:
        db.execute("UPDATE attempts SET reset_at = ?", (int(time.time()) - 1,))
        db.commit()
    assert client.post("/api/auth/login", headers=HEADERS, json=ACCOUNT).status_code == 401


def test_http_loopback_session_works_with_local_frontend(database):
    origin = "http://127.0.0.1:5173"
    with TestClient(app, base_url=origin) as browser:
        response = browser.post("/api/auth/signup", headers={**HEADERS, "Origin": origin}, json=SIGNUP)
        assert response.status_code == 201
        assert "qureva_session" in browser.cookies
        assert "httponly" in response.headers["set-cookie"].lower()
        assert browser.get(SESSION).json()["user"] == USER


def test_http_non_loopback_signup_is_rejected(database):
    origin = "http://demo.example.org"
    with TestClient(app, base_url=origin) as browser:
        response = browser.post("/api/auth/signup", headers={**HEADERS, "Origin": origin}, json=SIGNUP)
        assert response.status_code == 403
        assert not browser.cookies


def test_guest_research_survives_unavailable_storage(client, database):
    database.mkdir()  # A directory cannot be opened as a SQLite file.
    response = client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP)
    assert response.status_code == 503
    assert str(database) not in response.text
    assert "no-store" in response.headers["cache-control"]
    assert client.get(SESSION).json()["user"] is None
    assert client.get("/api/health").status_code == 200


def test_hash_failure_does_not_create_an_account(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise HashingError("internal error")

    with monkeypatch.context() as context:
        context.setattr(PasswordHasher, "hash", unavailable)
        response = client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP)
        assert response.status_code == 503
        assert not client.cookies
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201


def test_profile_data_is_limited_to_account_fields(client):
    extra = {**SIGNUP, "assessment": {"example": True}}
    assert client.post("/api/auth/signup", headers=HEADERS, json=extra).status_code == 422
    assert client.post("/api/auth/signup", headers=HEADERS, json=SIGNUP).status_code == 201
    assert client.get(PROFILE).json() == USER
    assert client.get(PROFILE, headers={"sec-fetch-site": "cross-site"}).status_code == 403
