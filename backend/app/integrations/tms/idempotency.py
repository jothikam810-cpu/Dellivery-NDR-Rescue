"""Persistent local journal for TMS write idempotency.

This module does not define TMS endpoints or perform network requests. Callers
must reserve before a write and must not repeat an uncertain operation until
they reconcile its outcome with the TMS.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path


class OperationState(StrEnum):
    PENDING = "pending"
    UNCERTAIN = "uncertain"
    SUCCEEDED = "succeeded"


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for a different logical request."""


@dataclass(frozen=True)
class Reservation:
    key: str
    fingerprint: str
    state: OperationState
    created_at: str
    updated_at: str
    created: bool


def fingerprint_request(request: object) -> str:
    """Hash canonical JSON without persisting the supplied request contents."""
    canonical = json.dumps(
        request,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class IdempotencyJournal:
    """SQLite-backed operation journal safe across threads/processes.

    Only the opaque idempotency key, a SHA-256 request fingerprint, state, and
    UTC timestamps are persisted. Use a caller-provided file-backed database
    path; an in-memory database would not provide restart persistence.
    """

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        if self.database_path == ":memory:":
            raise ValueError("A file-backed database is required for persistence")
        with closing(self._connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS tms_idempotency_operations (
                    idempotency_key TEXT PRIMARY KEY,
                    request_fingerprint TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('pending', 'uncertain', 'succeeded')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.database_path, timeout=10, isolation_level=None)

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def reserve(self, key: str, request: object) -> Reservation:
        if not isinstance(key, str) or not key.strip():
            raise ValueError("Idempotency key is required")
        fingerprint = fingerprint_request(request)
        now = self._now()
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT request_fingerprint, state, created_at, updated_at "
                "FROM tms_idempotency_operations WHERE idempotency_key = ?",
                (key,),
            ).fetchone()
            if row:
                if row[0] != fingerprint:
                    connection.rollback()
                    raise IdempotencyConflict(
                        "Idempotency key is already bound to a different request"
                    )
                connection.commit()
                return Reservation(key, fingerprint, OperationState(row[1]), row[2], row[3], False)

            connection.execute(
                "INSERT INTO tms_idempotency_operations "
                "(idempotency_key, request_fingerprint, state, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (key, fingerprint, OperationState.PENDING.value, now, now),
            )
            connection.commit()
            return Reservation(key, fingerprint, OperationState.PENDING, now, now, True)

    def mark_uncertain(self, key: str, fingerprint: str) -> Reservation:
        return self._transition(
            key,
            fingerprint,
            allowed={OperationState.PENDING, OperationState.UNCERTAIN},
            target=OperationState.UNCERTAIN,
        )

    def mark_succeeded(self, key: str, fingerprint: str) -> Reservation:
        return self._transition(
            key,
            fingerprint,
            allowed={
                OperationState.PENDING,
                OperationState.UNCERTAIN,
                OperationState.SUCCEEDED,
            },
            target=OperationState.SUCCEEDED,
        )

    def _transition(
        self,
        key: str,
        fingerprint: str,
        *,
        allowed: set[OperationState],
        target: OperationState,
    ) -> Reservation:
        now = self._now()
        with closing(self._connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT request_fingerprint, state, created_at "
                "FROM tms_idempotency_operations WHERE idempotency_key = ?",
                (key,),
            ).fetchone()
            if row is None:
                connection.rollback()
                raise KeyError("Idempotency key has not been reserved")
            if row[0] != fingerprint:
                connection.rollback()
                raise IdempotencyConflict("Request fingerprint does not match reservation")
            current = OperationState(row[1])
            if current not in allowed:
                connection.rollback()
                raise ValueError(f"Cannot transition operation from {current} to {target}")
            connection.execute(
                "UPDATE tms_idempotency_operations SET state = ?, updated_at = ? "
                "WHERE idempotency_key = ?",
                (target.value, now, key),
            )
            connection.commit()
            return Reservation(key, fingerprint, target, row[2], now, False)
