"""Owner-only storage for explicitly saved fictional assessment snapshots."""

import base64
import binascii
from contextlib import contextmanager
import hmac
import time
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import (
    BaseModel, ConfigDict, Field, FiniteFloat, StrictBool, TypeAdapter, UUID4, ValidationError,
)
from sqlalchemy import func, select

from pcos.auth import AuthRoute, active_session, check_csrf, csrf_token, session_cookie
from pcos.auth_store import ASSESSMENT_SNAPSHOT_BYTES, assessment_history, assessment_receipts, database
from pcos.validation import Validation

HISTORY_LIMIT = 50
RECEIPT_SECONDS = 15 * 60
RECEIPT_LENGTH = 35_000
ACTIVE_RECEIPT_LIMIT = 100
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class SavedInput(BaseModel):
    name: str
    label: str
    unit: str
    value: FiniteFloat | None
    choice: str | None = None


class SnapshotBase(BaseModel):
    version: Literal[1] = 1
    disease: Literal["PCOS"] = "PCOS"
    evaluated_at: int
    model_id: str
    model_name: str
    scenario: str
    artifact_sha256: Digest
    report_sha256: Digest
    inputs: list[SavedInput] = Field(min_length=1, max_length=50)
    validation: Validation


class BenchmarkSnapshot(SnapshotBase):
    kind: Literal["benchmark"] = "benchmark"
    classification: Literal["PCOS-positive class", "PCOS-negative class"]
    cohort: str
    train_count: int
    test_count: int
    qubits: int | None
    metrics: dict[str, FiniteFloat]


class ReliabilitySnapshot(SnapshotBase):
    kind: Literal["reliability"] = "reliability"
    classification: Literal["positive", "negative", "abstained"]
    example_id: Literal["classification", "abstention"]
    fold: int
    target_coverage: FiniteFloat
    policy_version: str


Snapshot = Annotated[BenchmarkSnapshot | ReliabilitySnapshot, Field(discriminator="kind")]
snapshot_parser = TypeAdapter(Snapshot)


class Receipt(BaseModel):
    id: UUID4
    expires_at: int
    snapshot: Snapshot


class SaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    receipt: str = Field(min_length=1, max_length=RECEIPT_LENGTH)
    fictional: StrictBool


class HistoryEntry(BaseModel):
    id: UUID4
    created_at: int
    snapshot: Snapshot


class EntrySummary(BaseModel):
    id: UUID4
    created_at: int
    kind: Literal["benchmark", "reliability"]
    model_name: str
    scenario: str
    classification: str
    warnings: list[str]
    warning_count: int


class HistoryList(BaseModel):
    entries: list[EntrySummary]
    limit: int


class HistoryRoute(AuthRoute):
    max_json_bytes = 40 * 1024
    unavailable_message = "Assessment history is unavailable. Try again later."

    def validation_message(self, exc: RequestValidationError) -> str:
        return "Check the fictional assessment request and its required fields."


router = APIRouter(prefix="/api/auth/assessments", tags=["assessment history"], route_class=HistoryRoute)


@contextmanager
def account_access(request: Request, *, write: bool = False):
    token = session_cookie(request)
    if not token:
        raise HTTPException(401, "Sign in to use assessment history.")
    with database().begin() as db:
        if write:
            # Serialize quota checks, receipt consumption and inserts across workers.
            db.exec_driver_sql("BEGIN IMMEDIATE")
        session = active_session(db, request)
        if session is None:
            raise HTTPException(401, "Your session has ended. Sign in again.")
        if request.method in {"POST", "DELETE"}:
            check_csrf(request, csrf_token(token))
        yield db, session.id, token


def authorize_run(request: Request) -> tuple[int, str]:
    with account_access(request) as (_, owner_id, token):
        return owner_id, token


def signature(payload: bytes, owner_id: int, token: str) -> bytes:
    scope = f"qureva-assessment-receipt-v1:{owner_id}:".encode("ascii")
    return hmac.digest(token.encode("ascii"), scope + payload, "sha256").hex().encode("ascii")


def snapshot_json(snapshot: Snapshot) -> str:
    if not snapshot.validation.can_predict or any(issue.blocking for issue in snapshot.validation.issues):
        raise HTTPException(422, "A blocked demonstration cannot be saved.")
    body = snapshot.model_dump_json()
    if len(body.encode("utf-8")) > ASSESSMENT_SNAPSHOT_BYTES:
        raise HTTPException(413, "This demonstration is too large to save.")
    return body


def issue_receipt(owner_id: int, token: str, snapshot: Snapshot) -> str:
    snapshot_json(snapshot)
    receipt = Receipt(id=uuid4(), expires_at=int(time.time()) + RECEIPT_SECONDS, snapshot=snapshot)
    payload = base64.urlsafe_b64encode(receipt.model_dump_json().encode("utf-8"))
    return (payload + b"." + signature(payload, owner_id, token)).decode("ascii")


def verify_receipt(value: str, owner_id: int, token: str, now: int) -> Receipt:
    error = HTTPException(422, "This result cannot be saved from this session. Run a new fictional assessment.")
    if not value.isascii():
        raise error
    payload, _, proof = value.encode("ascii").partition(b".")
    if len(proof) != 64 or not hmac.compare_digest(proof, signature(payload, owner_id, token)):
        raise error
    try:
        receipt = Receipt.model_validate_json(base64.b64decode(payload, altchars=b"-_", validate=True))
    except (ValidationError, binascii.Error) as exc:
        raise error from exc
    if receipt.expires_at <= now:
        raise HTTPException(410, "The save window expired. Run a new fictional assessment.")
    return receipt


def history_rows(owner_id: int):
    return select(assessment_history).where(assessment_history.c.owner_id == owner_id)


def entry(row) -> HistoryEntry:
    try:
        snapshot = snapshot_parser.validate_json(row.snapshot)
    except ValidationError as exc:
        raise HTTPException(503, "This saved demonstration could not be read.") from exc
    return HistoryEntry(id=row.id, created_at=row.created_at, snapshot=snapshot)


def summarize(saved: HistoryEntry) -> EntrySummary:
    snapshot = saved.snapshot
    order = {"unusual": 0, "context": 1, "missing": 2}
    issues = sorted(snapshot.validation.issues, key=lambda item: order.get(item.kind, 3))
    return EntrySummary(
        id=saved.id, created_at=saved.created_at, kind=snapshot.kind, model_name=snapshot.model_name,
        scenario=snapshot.scenario, classification=snapshot.classification,
        warnings=[item.message for item in issues[:2]], warning_count=len(issues),
    )


@router.get("", response_model=HistoryList)
def list_history(request: Request):
    with account_access(request) as (db, owner_id, _):
        rows = db.execute(history_rows(owner_id).order_by(
            assessment_history.c.created_at.desc(), assessment_history.c.id.desc()
        ).limit(HISTORY_LIMIT))
        return HistoryList(entries=[summarize(entry(row)) for row in rows], limit=HISTORY_LIMIT)


@router.get("/{assessment_id}", response_model=HistoryEntry)
def get_entry(assessment_id: UUID4, request: Request):
    with account_access(request) as (db, owner_id, _):
        row = db.execute(history_rows(owner_id).where(assessment_history.c.id == str(assessment_id))).first()
        if row is None:
            raise HTTPException(404, "Saved demonstration not found.")
        return entry(row)


@router.post("", status_code=201, response_model=EntrySummary, responses={200: {"model": EntrySummary}})
def save_entry(data: SaveRequest, request: Request, response: Response):
    with account_access(request, write=True) as (db, owner_id, token):
        if not data.fictional:
            raise HTTPException(422, "Confirm that the assessment inputs are fictional.")
        now = int(time.time())
        receipt = verify_receipt(data.receipt, owner_id, token, now)
        record_id = str(receipt.id)
        existing = db.execute(history_rows(owner_id).where(assessment_history.c.id == record_id)).first()
        if existing is not None:
            response.status_code = 200
            return summarize(entry(existing))
        if db.scalar(select(assessment_receipts.c.id).where(
            assessment_receipts.c.id == record_id, assessment_receipts.c.owner_id == owner_id,
        )):
            raise HTTPException(410, "This demonstration was deleted. Run a new one to save again.")
        count = db.scalar(select(func.count()).select_from(assessment_history)
                          .where(assessment_history.c.owner_id == owner_id))
        if count >= HISTORY_LIMIT:
            raise HTTPException(409, f"History holds {HISTORY_LIMIT} demonstrations. Delete one before saving.")
        db.execute(assessment_receipts.delete().where(assessment_receipts.c.expires_at <= now))
        active = db.scalar(select(func.count()).select_from(assessment_receipts)
                           .where(assessment_receipts.c.owner_id == owner_id))
        if active >= ACTIVE_RECEIPT_LIMIT:
            raise HTTPException(429, "Too many demonstrations saved recently. Try again in a few minutes.")
        db.execute(assessment_receipts.insert().values(
            id=record_id, owner_id=owner_id, expires_at=receipt.expires_at,
        ))
        db.execute(assessment_history.insert().values(
            id=record_id, owner_id=owner_id, created_at=now, snapshot=snapshot_json(receipt.snapshot),
        ))
        return summarize(HistoryEntry(id=receipt.id, created_at=now, snapshot=receipt.snapshot))


@router.delete("/{assessment_id}")
def delete_entry(assessment_id: UUID4, request: Request):
    with account_access(request, write=True) as (db, owner_id, _):
        removed = db.execute(assessment_history.delete().where(
            assessment_history.c.owner_id == owner_id, assessment_history.c.id == str(assessment_id),
        ))
        if not removed.rowcount:
            raise HTTPException(404, "Saved demonstration not found.")
        return {"deleted": removed.rowcount}


@router.delete("")
def clear_history(request: Request):
    with account_access(request, write=True) as (db, owner_id, _):
        removed = db.execute(assessment_history.delete().where(assessment_history.c.owner_id == owner_id))
        return {"deleted": removed.rowcount}
