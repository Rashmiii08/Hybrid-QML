"""Local SQLAlchemy storage for Qureva accounts and opt-in fictional history."""
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import time

from fastapi import HTTPException
from sqlalchemy import (
    CheckConstraint, Column, ForeignKey, Index, Integer, MetaData, String, Table, Text,
    create_engine, event, select,
)
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.engine import Engine, URL
from sqlalchemy.pool import NullPool


schema = MetaData()
users = Table(
    "users", schema,
    Column("id", Integer, primary_key=True),
    Column("email", String, unique=True, nullable=False),
    Column("display_name", String, nullable=False),
    Column("password_hash", String, nullable=False),
)
sessions = Table(
    "sessions", schema,
    Column("token_hash", String, primary_key=True),
    Column("user_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("expires_at", Integer, index=True, nullable=False),
)
attempts = Table(
    "attempts", schema,
    Column("bucket", String, primary_key=True),
    Column("attempts", Integer, nullable=False),
    Column("reset_at", Integer, nullable=False),
)
ASSESSMENT_SNAPSHOT_BYTES = 24 * 1024
assessment_history = Table(
    "assessment_history", schema,
    Column("id", String(36), primary_key=True),
    Column("owner_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("created_at", Integer, nullable=False),
    Column("snapshot", Text, nullable=False),
    CheckConstraint(f"length(CAST(snapshot AS BLOB)) <= {ASSESSMENT_SNAPSHOT_BYTES}", name="snapshot_size"),
    Index("assessment_history_owner_created", "owner_id", "created_at"),
)
# A consumed receipt stays unusable after deletion. Keep only its ID, owner
# and expiry here. Saving prunes expired entries.
assessment_receipts = Table(
    "assessment_receipts", schema,
    Column("id", String(36), primary_key=True),
    Column("owner_id", ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("expires_at", Integer, nullable=False, index=True),
)


@lru_cache(maxsize=4)
def _engine(path: Path) -> Engine:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.exists():
        path.touch(mode=0o600)
    engine = create_engine(URL.create("sqlite", database=str(path)), poolclass=NullPool, hide_parameters=True)

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA secure_delete = ON")

    with engine.begin() as db:
        # Serialize first use even if two workers start up together.
        db.exec_driver_sql("BEGIN IMMEDIATE")
        schema.create_all(db)
    return engine


def database() -> Engine:
    configured = os.getenv("QUREVA_AUTH_DB")
    path = Path(configured).expanduser() if configured else Path.home() / ".qureva" / "auth.sqlite3"
    return _engine(path.resolve())


def digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def reserve_attempt(ip: str, email: str, action: str) -> str:
    """Commit rate limits before hashing, without holding a write lock during Argon2."""
    now = int(time.time())
    account = digest(f"{action}:{email}")
    limits = [(digest(f"{action}-ip:{ip}"), 10 if action == "signup" else 30)]
    if action != "signup":
        limits.append((account, 5))
    with database().begin() as db:
        db.execute(attempts.delete().where(attempts.c.reset_at <= now))
        for key, limit in limits:
            row = db.execute(select(attempts).where(attempts.c.bucket == key)).first()
            if row and row.attempts >= limit:
                raise HTTPException(429, "Too many attempts. Try again in a few minutes.",
                                    headers={"Retry-After": str(row.reset_at - now)})
            db.execute(insert(attempts).values(bucket=key, attempts=1, reset_at=now + 300)
                       .on_conflict_do_update(index_elements=[attempts.c.bucket],
                                              set_={"attempts": attempts.c.attempts + 1}))
    return account
