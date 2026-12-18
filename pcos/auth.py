"""Optional local accounts, revocable sessions and same-origin request checks."""
import hmac
import secrets
from threading import BoundedSemaphore
import time
import unicodedata
from typing import Literal

from argon2 import PasswordHasher, Type
from argon2.exceptions import HashingError, InvalidHashError, VerificationError, VerifyMismatchError
from email_validator import validate_email
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError

from pcos.auth_store import attempts, database, digest, reserve_attempt, sessions, users
from pcos.runtime import guest_only


SESSION_SECONDS = 8 * 60 * 60
hasher = PasswordHasher(type=Type.ID, memory_cost=65536, time_cost=3, parallelism=2)
# Bound memory use on the demo laptop, even for requests with different addresses.
hash_slots = BoundedSemaphore(2)


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=320)
    password: SecretStr = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        # This is a login identifier. No DNS checks or external mail service.
        return validate_email(value.strip(), check_deliverability=False, allow_smtputf8=False).normalized.lower()


class Signup(Credentials):
    display_name: str

    @field_validator("display_name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        if not 1 <= len(value.strip()) <= 60 or any(unicodedata.category(c).startswith("C") for c in value):
            raise ValueError("Invalid display name")
        return value.strip()


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=128)
    new_password: SecretStr = Field(min_length=12, max_length=128)


class User(BaseModel):
    email: str
    display_name: str


class Session(BaseModel):
    user: User | None = None
    expires_at: int | None = None
    csrf_token: str | None = None


class GuestSession(Session):
    guest_only: Literal[True] = True


def check_request(request: Request, max_json_bytes: int = 8192) -> None:
    url = request.url
    if url.scheme != "https" and url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(403, "Use HTTPS or open Qureva on localhost.")
    origin = request.headers.get("origin")
    if (origin is not None and origin != f"{url.scheme}://{url.netloc}") or (
        request.headers.get("sec-fetch-site") not in (None, "same-origin", "none")
    ):
        raise HTTPException(403, "Use the same site for Qureva and its API.")
    if request.method in {"POST", "DELETE"}:
        # A cross-origin form cannot set this header. Do not enable CORS on this router.
        if request.headers.get("x-qureva-request") != "1":
            raise HTTPException(403, "Missing Qureva request header.")
    if request.method == "POST":
        if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json":
            raise HTTPException(415, "Send a JSON request.")
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or len(length) > 5 or int(length) > max_json_bytes:
            raise HTTPException(413, "Send a small, fixed-length JSON request.")


class AuthRoute(APIRoute):
    """Apply safeguards before FastAPI reads credentials, including on error paths."""

    max_json_bytes = 8192
    unavailable_message = "Account storage is unavailable. Try again later."

    def validation_message(self, exc: RequestValidationError) -> str:
        # Validation diagnostics can include the submitted password.
        fields = {error["loc"][-1] for error in exc.errors() if error["loc"]}
        if "display_name" in fields:
            return "Enter a display name of 1 to 60 characters."
        if "email" in fields:
            return "Enter a valid email address."
        return "Check your password and the required fields."

    def get_route_handler(self):
        handle = super().get_route_handler()

        async def guarded(request: Request):
            try:
                check_request(request, self.max_json_bytes)
                if guest_only() and self.endpoint is not session:
                    raise HTTPException(403, "This demonstration uses guest access.")
                response = await handle(request)
            except RequestValidationError as exc:
                response = JSONResponse({"detail": self.validation_message(exc)}, status_code=422)
            except HTTPException as exc:
                response = JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)
            except (SQLAlchemyError, OSError, HashingError, InvalidHashError, VerificationError):
                response = JSONResponse({"detail": self.unavailable_message}, status_code=503)
            response.headers["Cache-Control"] = "no-store"
            return response

        return guarded


router = APIRouter(prefix="/api/auth", tags=["accounts"], route_class=AuthRoute)


def cookie_settings(request: Request) -> dict:
    secure = request.url.scheme == "https"
    return dict(key="__Host-qureva_session" if secure else "qureva_session",
                path="/" if secure else "/api/auth", secure=secure, httponly=True, samesite="strict")


def session_cookie(request: Request) -> str | None:
    value = request.cookies.get(cookie_settings(request)["key"])
    return value if value and len(value) == 43 and value.isascii() else None


def current_hash(request: Request) -> str | None:
    token = session_cookie(request)
    return digest(token) if token else None


def csrf_token(token: str) -> str:
    # The browser receives a separate, session-bound proof. The cookie stays HttpOnly.
    return hmac.digest(token.encode(), b"qureva-csrf-v1", "sha256").hex()


def session_data(user: User, expires: int, token: str) -> Session:
    return Session(user=user, expires_at=expires, csrf_token=csrf_token(token))


def active_session(db, request: Request):
    """Find an unrevoked session using the caller's database connection."""
    token_hash = current_hash(request)
    if not token_hash:
        return None
    return db.execute(
        select(users.c.id, users.c.email, users.c.display_name, sessions.c.expires_at)
        .select_from(sessions.join(users))
        .where(sessions.c.token_hash == token_hash, sessions.c.expires_at > int(time.time()))
    ).first()


def lookup(request: Request) -> Session:
    token = session_cookie(request)
    if not token:
        return Session()
    with database().connect() as db:
        row = active_session(db, request)
    if not row:
        return Session()
    return session_data(User(email=row.email, display_name=row.display_name), row.expires_at, token)


def require_user(request: Request) -> User:
    session = lookup(request)
    if not session.user:
        raise HTTPException(401, "Your session has ended. Sign in again.")
    if request.method == "POST":
        check_csrf(request, session.csrf_token)
    return session.user


def check_csrf(request: Request, expected: str | None) -> None:
    if not expected or not hmac.compare_digest(
        request.headers.get("x-csrf-token", "").encode(), expected.encode()
    ):
        raise HTTPException(403, "Your session changed. Refresh the page and try again.")


def start_session(db, request: Request, response: Response, user_id: int, user: User) -> Session:
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    expires = now + SESSION_SECONDS
    db.execute(sessions.delete().where(
        (sessions.c.expires_at <= now) | (sessions.c.token_hash == current_hash(request))))
    db.execute(sessions.insert().values(token_hash=digest(token), user_id=user_id, expires_at=expires))
    response.set_cookie(value=token, max_age=SESSION_SECONDS, **cookie_settings(request))
    return session_data(user, expires, token)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def new_password(secret: SecretStr) -> str:
    password = secret.get_secret_value()
    if len(password) < 12 or not password.strip():
        raise HTTPException(422, "Use 12 to 128 characters with at least one non-space character.")
    return password


@router.post("/signup", status_code=201)
def signup(credentials: Signup, request: Request, response: Response) -> Session:
    password = new_password(credentials.password)
    user = User(email=credentials.email, display_name=credentials.display_name)
    reserve_attempt(client_ip(request), user.email, "signup")
    with hash_slots:
        password_hash = hasher.hash(password)
    with database().begin() as db:
        cursor = db.execute(insert(users).values(**user.model_dump(), password_hash=password_hash)
                            .on_conflict_do_nothing(index_elements=[users.c.email]))
        if not cursor.rowcount:
            raise HTTPException(409, "This email is already registered. Try signing in.")
        return start_session(db, request, response, cursor.lastrowid, user)


def verify_password(email: str, secret: SecretStr, error: HTTPException):
    with database().connect() as db:
        row = db.execute(select(users).where(users.c.email == email)).first()
    password = secret.get_secret_value()
    with hash_slots:
        if not row:
            hasher.hash(password)  # Comparable Argon2 work for an unknown email.
            raise error
        try:
            hasher.verify(row.password_hash, password)
        except VerifyMismatchError:
            raise error from None
    return row


@router.post("/login")
def login(credentials: Credentials, request: Request, response: Response) -> Session:
    email = credentials.email
    bucket = reserve_attempt(client_ip(request), email, "login")
    invalid = HTTPException(401, "Email or password is incorrect.")
    row = verify_password(email, credentials.password, invalid)
    with database().begin() as db:
        # Acquire the write lock before checking for a concurrent password change.
        db.execute(attempts.delete().where(attempts.c.bucket == bucket))
        if db.scalar(select(users.c.password_hash).where(users.c.id == row.id)) != row.password_hash:
            raise invalid
        return start_session(db, request, response, row.id, User(email=email, display_name=row.display_name))


@router.get("/session")
def session(request: Request) -> GuestSession | Session:
    return GuestSession() if guest_only() else lookup(request)


@router.get("/profile")
def profile(request: Request) -> User:
    return require_user(request)


@router.post("/password")
def change_password(data: PasswordChange, request: Request, response: Response) -> Session:
    user = require_user(request)
    password = new_password(data.new_password)
    bucket = reserve_attempt(client_ip(request), user.email, "password")
    row = verify_password(user.email, data.current_password, HTTPException(400, "Current password is incorrect."))
    if password == data.current_password.get_secret_value():
        raise HTTPException(400, "Choose a different password.")
    with hash_slots:
        replacement = hasher.hash(password)
    with database().begin() as db:
        db.execute(attempts.delete().where(attempts.c.bucket == bucket))
        # Recheck authorization after hashing, while holding the SQLite write lock.
        valid_session = select(sessions.c.user_id).where(
            sessions.c.token_hash == current_hash(request), sessions.c.expires_at > int(time.time()))
        updated = db.execute(users.update().where(
            users.c.id == row.id, users.c.password_hash == row.password_hash,
            users.c.id == valid_session.scalar_subquery()).values(password_hash=replacement))
        if not updated.rowcount:
            raise HTTPException(401, "Your session has ended. Sign in again.")
        db.execute(sessions.delete().where(sessions.c.user_id == row.id))
        return start_session(db, request, response, row.id, user)


@router.post("/logout", status_code=204)
def logout(request: Request) -> Response:
    token_hash = current_hash(request)
    if token_hash:
        active = lookup(request)
        if active.user:
            check_csrf(request, active.csrf_token)
        with database().begin() as db:
            db.execute(sessions.delete().where(sessions.c.token_hash == token_hash))
    response = Response(status_code=204)
    response.delete_cookie(**cookie_settings(request))
    return response
