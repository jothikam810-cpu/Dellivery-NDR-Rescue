"""Local persistent case state with deterministic outreach safeguards."""

from __future__ import annotations

import sqlite3
import json
import os
from uuid import uuid4
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path


class OutreachSuppressed(RuntimeError):
    """Automated outbound communication is disallowed for this case."""


@dataclass(frozen=True)
class Case:
    ndr_id: str
    awb: str
    state: str
    opted_out: bool
    human_takeover: bool
    reminder_sent: bool
    language: str | None
    created_at: str
    updated_at: str
    brand: str | None
    reason_code: str | None
    pending_action: str | None
    pending_action_id: str | None
    action_confirmed: bool
    outreach_deadline_at: str | None = None


@dataclass(frozen=True)
class ScheduledJob:
    key: str
    ndr_id: str
    kind: str
    due_at: str
    state: str
    attempts: int


class WorkflowStore:
    """SQLite-backed NDR cases and conversation history."""

    def __init__(self, database_path: str | Path):
        self.database_path = str(database_path)
        with closing(self._connect()) as db:
            db.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE IF NOT EXISTS ndr_cases (
                    ndr_id TEXT PRIMARY KEY,
                    awb TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('open', 'resolved', 'escalated')),
                    opted_out INTEGER NOT NULL DEFAULT 0 CHECK (opted_out IN (0,1)),
                    human_takeover INTEGER NOT NULL DEFAULT 0 CHECK (human_takeover IN (0,1)),
                    reminder_sent INTEGER NOT NULL DEFAULT 0 CHECK (reminder_sent IN (0,1)),
                    language TEXT,
                    brand TEXT,
                    reason_code TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS ndr_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ndr_id TEXT NOT NULL REFERENCES ndr_cases(ndr_id),
                    direction TEXT NOT NULL CHECK (direction IN ('inbound','outbound','internal')),
                    body TEXT NOT NULL,
                    language TEXT,
                    created_at TEXT NOT NULL,
                    job_key TEXT UNIQUE
                );
                CREATE INDEX IF NOT EXISTS idx_ndr_messages_case_time
                    ON ndr_messages(ndr_id, created_at, id);
                CREATE TABLE IF NOT EXISTS workflow_jobs (
                    job_key TEXT PRIMARY KEY,
                    ndr_id TEXT NOT NULL REFERENCES ndr_cases(ndr_id),
                    kind TEXT NOT NULL CHECK (kind IN ('outreach','reminder','escalate')),
                    due_at TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('pending','running','completed','failed')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    lease_until TEXT,
                    last_error_type TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_workflow_jobs_due
                    ON workflow_jobs(state, due_at, lease_until);
                CREATE TABLE IF NOT EXISTS workflow_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ndr_id TEXT,
                    action TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_workflow_audit_case_time
                    ON workflow_audit(ndr_id, created_at, id);
                """
            )
            db.execute("""CREATE TABLE IF NOT EXISTS action_proposals (
                action_id TEXT PRIMARY KEY, payload TEXT NOT NULL
            )""")
            db.execute("""CREATE TABLE IF NOT EXISTS action_dispatches (
                action_id TEXT PRIMARY KEY, ndr_id TEXT NOT NULL REFERENCES ndr_cases(ndr_id),
                awb TEXT NOT NULL, action TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running','verified','accepted_unverified','uncertain','failed')),
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_dispatch_awb ON action_dispatches(awb, status)")
            db.execute("""CREATE TABLE IF NOT EXISTS shipment_observations (
                ndr_id TEXT PRIMARY KEY REFERENCES ndr_cases(ndr_id), status TEXT NOT NULL,
                delivered_at TEXT, timeline TEXT NOT NULL, checked_at TEXT NOT NULL
            )""")
            message_columns = {
                row["name"] for row in db.execute("PRAGMA table_info(ndr_messages)").fetchall()
            }
            if "job_key" not in message_columns:
                db.execute("ALTER TABLE ndr_messages ADD COLUMN job_key TEXT")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_ndr_messages_job ON ndr_messages(job_key)")
            case_columns = {row["name"] for row in db.execute("PRAGMA table_info(ndr_cases)").fetchall()}
            if "outreach_deadline_at" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN outreach_deadline_at TEXT")
            if "brand" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN brand TEXT")
            if "reason_code" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN reason_code TEXT")
            if "pending_action" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN pending_action TEXT")
            if "pending_action_id" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN pending_action_id TEXT")
            if "action_confirmed" not in case_columns:
                db.execute("ALTER TABLE ndr_cases ADD COLUMN action_confirmed INTEGER NOT NULL DEFAULT 0")

    def _connect(self):
        db = sqlite3.connect(self.database_path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        return db

    @staticmethod
    def _now():
        return datetime.now(timezone.utc).isoformat()

    def ingest_case(
        self, ndr_id: str, awb: str, language: str | None = None,
        *, brand: str | None = None, reason_code: str | None = None,
        outreach_due_at: datetime | None = None,
        outreach_deadline_at: datetime | None = None,
    ) -> tuple[Case, bool]:
        if not ndr_id or not awb:
            raise ValueError("NDR ID and AWB are required")
        if outreach_deadline_at is not None and outreach_deadline_at.tzinfo is None:
            raise ValueError("SLA deadline must include a timezone")
        if outreach_due_at is not None and outreach_due_at.tzinfo is None:
            raise ValueError("Outreach deadline must include a timezone")
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            if old:
                if old["awb"] != awb:
                    db.rollback()
                    raise ValueError("NDR identifier is already associated with a different AWB")
                db.commit()
                return self._to_case(old), False
            db.execute(
                "INSERT INTO ndr_cases "
                "(ndr_id, awb, state, language, brand, reason_code, created_at, updated_at) "
                "VALUES (?, ?, 'open', ?, ?, ?, ?, ?)",
                (ndr_id, awb, language, brand, reason_code, now, now),
            )
            db.execute(
                "INSERT INTO workflow_jobs "
                "(job_key, ndr_id, kind, due_at, state, created_at, updated_at) "
                "VALUES (?, ?, 'outreach', ?, 'pending', ?, ?)",
                (f"outreach:{ndr_id}", ndr_id,
                 (outreach_due_at.astimezone(timezone.utc).isoformat()
                  if outreach_due_at else now), now, now),
            )
            if outreach_deadline_at is not None:
                db.execute("UPDATE ndr_cases SET outreach_deadline_at=? WHERE ndr_id=?", (outreach_deadline_at.astimezone(timezone.utc).isoformat(), ndr_id))
            self._audit(db, ndr_id, "case_created", now)
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            db.commit()
            return self._to_case(row), True

    def get_case(self, ndr_id: str) -> Case | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            return self._to_case(row) if row else None

    def list_cases(
        self,
        state: str | None = None,
        *,
        brand: str | None = None,
        reason_code: str | None = None,
        language: str | None = None,
        search: str | None = None,
        opted_out: bool | None = None,
        human_takeover: bool | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[Case]:
        if offset < 0 or (limit is not None and limit <= 0):
            raise ValueError("Pagination values must be positive")
        clauses: list[str] = []
        params: list[object] = []
        for column, value in (("state", state), ("brand", brand),
                              ("reason_code", reason_code), ("language", language)):
            if value:
                clauses.append(f"{column} = ?")
                params.append(value)
        if search:
            clauses.append("(ndr_id LIKE ? OR awb LIKE ?)")
            pattern = f"%{search.strip()}%"
            params.extend((pattern, pattern))
        if opted_out is not None:
            clauses.append("opted_out = ?")
            params.append(int(opted_out))
        if human_takeover is not None:
            clauses.append("human_takeover = ?")
            params.append(int(human_takeover))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        pagination = " LIMIT ? OFFSET ?" if limit is not None else ""
        if limit is not None:
            params.extend((limit, offset))
        with closing(self._connect()) as db:
            rows = db.execute(
                f"SELECT * FROM ndr_cases{where} ORDER BY created_at, ndr_id{pagination}", params
            ).fetchall()
            return [self._to_case(row) for row in rows]

    def set_language(self, ndr_id: str, language: str) -> Case:
        return self._update_case(ndr_id, "language = ?", (language,), audit_action="language_updated")

    def set_opt_out(self, ndr_id: str) -> Case:
        return self._update_case(ndr_id, "opted_out = 1", (), audit_action="opt_out_recorded")

    def set_human_takeover(self, ndr_id: str, active: bool = True) -> Case:
        action = "human_takeover_started" if active else "human_takeover_released"
        return self._update_case(ndr_id, "human_takeover = ?", (int(active),), audit_action=action)

    def mark_reminder_sent(self, ndr_id: str) -> Case:
        case = self._require_case(ndr_id)
        if case.reminder_sent:
            return case
        if case.opted_out or case.human_takeover or case.state != "open":
            raise OutreachSuppressed("Reminder is blocked by current case state")
        return self._update_case(ndr_id, "reminder_sent = 1", (), audit_action="reminder_sent")

    def set_state(self, ndr_id: str, state: str) -> Case:
        if state not in {"open", "resolved", "escalated"}:
            raise ValueError("Unsupported case state")
        return self._update_case(ndr_id, "state = ?", (state,), audit_action=f"state_{state}")

    def set_pending_action(self, ndr_id: str, action: str) -> Case:
        allowed = {"rto", "correct_address", "schedule_reattempt", "convert_prepaid", "opt_out"}
        if action not in allowed:
            raise ValueError("Unsupported pending TMS action")
        case = self._require_case(ndr_id)
        if case.pending_action:
            if case.pending_action == action:
                return case
            if action != "opt_out":
                raise ValueError("A different TMS action is already pending")
        if action != "opt_out" and (case.human_takeover or case.state != "open" or case.opted_out):
            raise OutreachSuppressed("Pending action is blocked by current case state")
        return self._update_case(
            ndr_id,
            "pending_action = ?, pending_action_id = ?, action_confirmed = 0",
            (action, uuid4().hex),
            audit_action=f"action_pending_{action}",
        )

    def save_proposal(self, ndr_id: str, action_id: str, payload: dict) -> None:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT pending_action_id, action_confirmed, state, opted_out, human_takeover FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            if not row or row[0] != action_id or row[1] or row[2] != "open" or row[3] or row[4]:
                raise ValueError("Proposal is no longer editable")
            db.execute("INSERT INTO action_proposals VALUES (?, ?) ON CONFLICT(action_id) DO UPDATE SET payload=excluded.payload", (action_id, json.dumps(payload, ensure_ascii=False)))
            db.commit()

    def get_proposal(self, action_id: str | None) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT payload FROM action_proposals WHERE action_id = ?", (action_id,)).fetchone()
            return json.loads(row[0]) if row else None

    def confirm_pending_action(self, ndr_id: str, expected_payload: dict | None = None) -> Case:
        case = self._require_case(ndr_id)
        if not case.pending_action:
            raise ValueError("No pending TMS action to confirm")
        if case.action_confirmed:
            return case
        if case.pending_action != "opt_out" and (case.human_takeover or case.opted_out):
            raise OutreachSuppressed("Action confirmation is blocked by current case state")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            if row["pending_action_id"] != case.pending_action_id:
                raise ValueError("Pending action changed")
            if case.pending_action != "opt_out" and (row["state"] != "open" or row["human_takeover"] or row["opted_out"]):
                raise ValueError("Action is no longer confirmable")
            if case.pending_action in {"schedule_reattempt", "correct_address", "rto"}:
                proposal = db.execute("SELECT payload FROM action_proposals WHERE action_id = ?", (case.pending_action_id,)).fetchone()
                if expected_payload is None or not proposal or json.loads(proposal[0]) != expected_payload:
                    raise ValueError("Exact proposal required")
            db.execute("UPDATE ndr_cases SET action_confirmed=1, updated_at=? WHERE ndr_id=?", (self._now(), ndr_id))
            db.execute("INSERT INTO workflow_audit(ndr_id, action, created_at) VALUES (?, ?, ?)", (ndr_id, "customer_confirmed_tms_action", self._now()))
            db.commit()
        return self._require_case(ndr_id)

    def cancel_pending_action(self, ndr_id: str) -> Case:
        case = self._require_case(ndr_id)
        if case.action_confirmed:
            raise ValueError("A confirmed TMS action cannot be cancelled as unconfirmed")
        if not case.pending_action:
            return case
        return self._update_case(
            ndr_id,
            "pending_action = NULL, pending_action_id = NULL, action_confirmed = 0",
            (), audit_action="customer_cancelled_pending_action",
        )

    def claim_action_dispatch(self, ndr_id: str, action_id: str) -> bool:
        """Durably reserve one confirmed action per shipment before any HTTP write."""
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id=?", (ndr_id,)).fetchone()
            if not row or row["pending_action_id"] != action_id or not row["action_confirmed"]:
                return False
            action = row["pending_action"]
            if action != "opt_out" and (row["state"] != "open" or row["opted_out"] or row["human_takeover"]):
                return False
            if db.execute("SELECT 1 FROM action_dispatches WHERE action_id=?", (action_id,)).fetchone():
                return False
            # STOP may still be dispatched after a previous ambiguous action,
            # but never while another write is actively in flight.
            blocked = ("running",) if action == "opt_out" else ("running", "uncertain", "accepted_unverified")
            placeholders = ",".join("?" for _ in blocked)
            if db.execute(
                f"SELECT 1 FROM action_dispatches WHERE awb=? AND status IN ({placeholders})",
                (row["awb"], *blocked),
            ).fetchone():
                return False
            db.execute("INSERT INTO action_dispatches VALUES (?, ?, ?, ?, 'running', ?, ?)",
                       (action_id, ndr_id, row["awb"], action, now, now))
            self._audit(db, ndr_id, f"tms_action_{action}_dispatched", now)
            db.commit()
            return True

    def observe_shipment(self, ndr_id: str, snapshot: dict) -> dict:
        from backend.app.workflow.operations_metrics import shipment_observation
        case = self._require_case(ndr_id)
        observation = shipment_observation(case.awb, snapshot)
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""INSERT INTO shipment_observations VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(ndr_id) DO UPDATE SET status=excluded.status,
                delivered_at=excluded.delivered_at, timeline=excluded.timeline, checked_at=excluded.checked_at""",
                (ndr_id, observation["status"], observation["delivered_at"], json.dumps(observation["timeline"]), now))
            self._audit(db, ndr_id, "shipment_state_observed", now)
            db.commit()
        return {**observation, "checked_at": now}

    def shipment_observation(self, ndr_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT status, delivered_at, timeline, checked_at FROM shipment_observations WHERE ndr_id=?", (ndr_id,)).fetchone()
            if not row:
                return None
            return {**dict(row), "timeline": json.loads(row["timeline"])}

    def operations_metrics(self) -> dict:
        from backend.app.workflow.operations_metrics import summarize
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            cases = [dict(x) for x in db.execute(
                "SELECT ndr_id, awb, state, opted_out, human_takeover, language, brand, reason_code, "
                "created_at, outreach_deadline_at FROM ndr_cases"
            )]
            outreach = [dict(x) for x in db.execute("""SELECT ndr_id, MIN(created_at) AS first_outreach
                FROM ndr_messages WHERE direction='outbound' AND job_key='outreach:' || ndr_id GROUP BY ndr_id""")]
            resolutions = [dict(x) for x in db.execute("""SELECT ndr_id, MAX(created_at) AS resolved_at
                FROM workflow_audit WHERE action='state_resolved' OR
                action IN ('tms_action_schedule_reattempt_verified','tms_action_correct_address_verified',
                'tms_action_convert_prepaid_verified','tms_action_rto_verified',
                'tms_action_schedule_reattempt_succeeded','tms_action_correct_address_succeeded',
                'tms_action_convert_prepaid_succeeded','tms_action_rto_succeeded')
                GROUP BY ndr_id""")]
            dispatches = [dict(x) for x in db.execute("SELECT ndr_id, action, updated_at FROM action_dispatches WHERE status='verified'")]
            observations = [dict(x) for x in db.execute("SELECT ndr_id, status, delivered_at FROM shipment_observations")]
            jobs = [dict(x) for x in db.execute("SELECT state, due_at FROM workflow_jobs")]
            db.commit()
        def cost(name, default=0.0):
            try:
                return float(os.getenv(name, default))
            except (TypeError, ValueError):
                return default
        return summarize(
            cases, outreach, resolutions, dispatches, observations, jobs, datetime.now(timezone.utc),
            messaging_cost=cost("RESCUE_MESSAGING_COST_INR"),
            agent_cost=cost("RESCUE_AGENT_COST_INR"),
            reattempt_cost=cost("RESCUE_REATTEMPT_COST_INR"),
            rto_cost_saved=cost("RESCUE_RTO_COST_SAVED_INR"),
        )

    def get_action_dispatch(self, action_id: str) -> dict | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT * FROM action_dispatches WHERE action_id=?", (action_id,)).fetchone()
            return dict(row) if row else None

    def finish_action_dispatch(self, action_id: str, status: str, *, reconcile: bool = False) -> bool:
        """Fence stale completion: never clear a newer proposal or override takeover."""
        if status not in {"verified", "accepted_unverified", "uncertain", "failed"}:
            raise ValueError("Unsupported dispatch status")
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            dispatch = db.execute("SELECT * FROM action_dispatches WHERE action_id=?", (action_id,)).fetchone()
            allowed = {"uncertain", "accepted_unverified"} if reconcile else {"running"}
            if not dispatch or dispatch["status"] not in allowed or (reconcile and status != "verified"):
                return False
            db.execute("UPDATE action_dispatches SET status=?, updated_at=? WHERE action_id=?",
                       (status, now, action_id))
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id=?", (dispatch["ndr_id"],)).fetchone()
            if row and row["pending_action_id"] == action_id and row["action_confirmed"]:
                if status == "verified":
                    db.execute("""UPDATE ndr_cases SET pending_action=NULL, pending_action_id=NULL,
                        action_confirmed=0, state=CASE WHEN opted_out=0 AND human_takeover=0
                        AND ?!='opt_out' THEN 'resolved' ELSE state END, updated_at=?
                        WHERE ndr_id=?""", (dispatch["action"], now, dispatch["ndr_id"]))
                elif not row["human_takeover"] and not row["opted_out"]:
                    db.execute("UPDATE ndr_cases SET state='escalated', updated_at=? WHERE ndr_id=?",
                               (now, dispatch["ndr_id"]))
            self._audit(db, dispatch["ndr_id"], f"tms_action_{dispatch['action']}_{status}", now)
            db.commit()
            return True

    def record_tms_action(self, ndr_id: str, action: str, outcome: str) -> Case:
        if outcome not in {"succeeded", "uncertain", "failed"}:
            raise ValueError("Unsupported TMS action outcome")
        case = self._require_case(ndr_id)
        if case.pending_action != action or not case.action_confirmed:
            raise ValueError("TMS action is not confirmed for this case")
        audit = f"tms_action_{action}_{outcome}"
        if outcome == "succeeded":
            if action == "opt_out":
                return self._update_case(
                    ndr_id,
                    "pending_action = NULL, pending_action_id = NULL, action_confirmed = 0",
                    (), audit_action=audit,
                )
            return self._update_case(
                ndr_id,
                "state = 'resolved', pending_action = NULL, pending_action_id = NULL, action_confirmed = 0",
                (), audit_action=audit,
            )
        if outcome == "uncertain":
            return self._update_case(ndr_id, "state = 'escalated'", (), audit_action=audit)
        return self._update_case(ndr_id, "state = 'escalated'", (), audit_action=audit)

    def append_message(
        self,
        ndr_id: str,
        direction: str,
        body: str,
        language: str | None = None,
    ) -> int:
        if direction not in {"inbound", "outbound", "internal"}:
            raise ValueError("Unsupported message direction")
        if not body.strip():
            raise ValueError("Message body cannot be empty")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            if row is None:
                db.rollback()
                raise KeyError(ndr_id)
            if direction == "outbound" and (row["opted_out"] or row["human_takeover"] or row["state"] != "open"):
                db.rollback()
                raise OutreachSuppressed("Automated outbound message is blocked by case state")
            now = self._now()
            cursor = db.execute(
                "INSERT INTO ndr_messages (ndr_id, direction, body, language, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (ndr_id, direction, body, language, now),
            )
            db.execute("UPDATE ndr_cases SET updated_at = ? WHERE ndr_id = ?", (now, ndr_id))
            self._audit(db, ndr_id, f"message_{direction}", now)
            db.commit()
            return int(cursor.lastrowid)

    def record_initial_outreach(self, ndr_id: str, body: str, language: str | None = None) -> int:
        """Record immediate initial outreach and associate it with outreach SLA tracking."""
        if not body.strip():
            raise ValueError("Initial outreach message is required")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT opted_out, human_takeover, state FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            if row is None:
                db.rollback()
                raise KeyError(ndr_id)
            if row["opted_out"] or row["human_takeover"] or row["state"] != "open":
                db.rollback()
                return 0
            job_key = f"outreach:{ndr_id}"
            if db.execute("SELECT 1 FROM ndr_messages WHERE ndr_id=? AND job_key=?", (ndr_id, job_key)).fetchone():
                db.commit()
                return 0
            now = self._now()
            cursor = db.execute(
                "INSERT INTO ndr_messages (ndr_id, direction, body, language, created_at, job_key) "
                "VALUES (?, 'outbound', ?, ?, ?, ?)",
                (ndr_id, body, language, now, job_key),
            )
            db.execute("UPDATE ndr_cases SET updated_at = ? WHERE ndr_id = ?", (now, ndr_id))
            self._audit(db, ndr_id, "initial_outreach_recorded", now)
            db.commit()
            return int(cursor.lastrowid)

    def suppress_pending_jobs(self, ndr_id: str) -> int:
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute(
                "UPDATE workflow_jobs SET state='completed', lease_until=NULL, updated_at=? "
                "WHERE ndr_id=? AND state IN ('pending','running')",
                (now, ndr_id),
            )
            db.commit()
            return cursor.rowcount

    def record_audit(self, ndr_id: str, action: str) -> None:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            self._audit(db, ndr_id, action, self._now())
            db.commit()

    def conversation(self, ndr_id: str) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT direction, body, language, created_at FROM ndr_messages "
                "WHERE ndr_id = ? ORDER BY created_at, id",
                (ndr_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def schedule_job(self, key: str, ndr_id: str, kind: str, due_at: datetime) -> ScheduledJob:
        if kind not in {"outreach", "reminder", "escalate"}:
            raise ValueError("Unsupported scheduled action")
        if not key.strip():
            raise ValueError("Job key is required")
        if due_at.tzinfo is None:
            raise ValueError("Scheduled time must include a timezone")
        due = due_at.astimezone(timezone.utc).isoformat()
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)).fetchone()
            if row:
                if row["ndr_id"] != ndr_id or row["kind"] != kind or row["due_at"] != due:
                    db.rollback()
                    raise ValueError("Job key is already bound to a different scheduled action")
                db.commit()
                return self._to_job(row)
            if kind == "escalate":
                case = db.execute(
                    "SELECT state, opted_out, human_takeover, reminder_sent FROM ndr_cases WHERE ndr_id = ?",
                    (ndr_id,),
                ).fetchone()
                if case is None:
                    db.rollback()
                    raise KeyError(ndr_id)
                if case["state"] != "open" or case["opted_out"] or case["human_takeover"]:
                    db.rollback()
                    raise ValueError("Escalation is blocked by the current case state")
                if not case["reminder_sent"]:
                    reminder = db.execute(
                        "SELECT due_at, state FROM workflow_jobs WHERE ndr_id = ? AND kind = 'reminder'",
                        (ndr_id,),
                    ).fetchone()
                    if reminder is None or reminder["state"] not in {"pending", "running"}:
                        db.rollback()
                        raise ValueError("A reminder must be scheduled and delivered before escalation")
                    if reminder["due_at"] > due:
                        db.rollback()
                        raise ValueError("Escalation must be due after its reminder")
            db.execute(
                "INSERT INTO workflow_jobs (job_key, ndr_id, kind, due_at, state, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
                (key, ndr_id, kind, due, now, now),
            )
            self._audit(db, ndr_id, f"scheduled_{kind}", now)
            row = db.execute("SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)).fetchone()
            db.commit()
            return self._to_job(row)

    def claim_due_jobs(
        self,
        *,
        now: datetime | None = None,
        lease_seconds: int = 60,
        limit: int = 50,
    ) -> list[ScheduledJob]:
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None or lease_seconds <= 0 or limit <= 0:
            raise ValueError("A timezone-aware clock and positive lease/limit are required")
        current = current.astimezone(timezone.utc)
        now_text = current.isoformat()
        lease = datetime.fromtimestamp(current.timestamp() + lease_seconds, timezone.utc).isoformat()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute(
                "SELECT job_key FROM workflow_jobs WHERE due_at <= ? AND "
                "(state = 'pending' OR (state = 'running' AND lease_until <= ?)) "
                "ORDER BY due_at, CASE kind WHEN 'reminder' THEN 0 WHEN 'escalate' THEN 1 ELSE 2 END LIMIT ?",
                (now_text, now_text, limit),
            ).fetchall()
            keys = [row["job_key"] for row in rows]
            for key in keys:
                db.execute(
                    "UPDATE workflow_jobs SET state = 'running', attempts = attempts + 1, "
                    "lease_until = ?, updated_at = ? WHERE job_key = ?",
                    (lease, now_text, key),
                )
            claimed = [
                self._to_job(db.execute("SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)).fetchone())
                for key in keys
            ]
            db.commit()
            return claimed

    def reconcile_followups(self, reminder_minutes: float, escalation_minutes: float) -> None:
        if reminder_minutes <= 0 or escalation_minutes <= 0:
            raise ValueError("Follow-up intervals must be positive")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            for source, target, delay in (("outreach", "reminder", reminder_minutes), ("reminder", "escalate", escalation_minutes)):
                rows = db.execute("""SELECT j.ndr_id, m.created_at FROM workflow_jobs j
                    JOIN ndr_messages m ON m.job_key=j.job_key JOIN ndr_cases c ON c.ndr_id=j.ndr_id
                    WHERE j.kind=? AND j.state='completed' AND c.state='open'
                    AND c.opted_out=0 AND c.human_takeover=0
                    AND NOT EXISTS (SELECT 1 FROM ndr_messages i WHERE i.ndr_id=j.ndr_id AND i.direction='inbound')""", (source,)).fetchall()
                for row in rows:
                    due = (datetime.fromisoformat(row['created_at']) + timedelta(minutes=delay)).isoformat()
                    now = self._now()
                    db.execute("INSERT OR IGNORE INTO workflow_jobs (job_key,ndr_id,kind,due_at,state,created_at,updated_at) VALUES (?,?,?,?,'pending',?,?)", (f"{target}:{row['ndr_id']}",row['ndr_id'],target,due,now,now))
            db.commit()

    def complete_escalation(self, job: ScheduledJob) -> bool:
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM workflow_jobs WHERE job_key=?", (job.key,)).fetchone()
            if not row or row['state'] != 'running' or row['attempts'] != job.attempts:
                return False
            case = db.execute("SELECT * FROM ndr_cases WHERE ndr_id=?", (job.ndr_id,)).fetchone()
            inbound = db.execute("SELECT 1 FROM ndr_messages WHERE ndr_id=? AND direction='inbound' LIMIT 1", (job.ndr_id,)).fetchone()
            if case and case['state']=='open' and not case['opted_out'] and not case['human_takeover'] and not inbound:
                if not case['reminder_sent']:
                    return False
                db.execute("UPDATE ndr_cases SET state='escalated',updated_at=? WHERE ndr_id=?", (self._now(),job.ndr_id))
                self._audit(db,job.ndr_id,'state_escalated',self._now())
            db.execute("UPDATE workflow_jobs SET state='completed',lease_until=NULL,updated_at=? WHERE job_key=?", (self._now(),job.key))
            db.commit()
            return True

    def finish_job(self, key: str) -> ScheduledJob:
        return self._update_job(key, "state = 'completed', lease_until = NULL, last_error_type = NULL", ())

    def retry_job(self, key: str, error: BaseException, *, max_attempts: int = 5, claim_attempt: int | None = None) -> ScheduledJob:
        if max_attempts < 1:
            raise ValueError("max_attempts must be positive")
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)
            ).fetchone()
            if row is None:
                raise KeyError(key)
            if row["state"] != "running" or (claim_attempt is not None and row["attempts"] != claim_attempt):
                db.commit()
                return self._to_job(row)
            attempts = row["attempts"]
            state = "pending" if attempts < max_attempts else "failed"
            delay = min(300, 2 ** min(9, max(1, attempts)))
            due_at = datetime.now(timezone.utc).timestamp() + delay
            due_text = datetime.fromtimestamp(due_at, timezone.utc).isoformat()
            now = self._now()
            db.execute(
                "UPDATE workflow_jobs SET state = ?, due_at = ?, "
                "lease_until = NULL, last_error_type = ?, updated_at = ? "
                "WHERE job_key = ?",
                (state, due_text, type(error).__name__, now, key),
            )
            if state == "failed" and row["kind"] in {"outreach", "reminder"}:
                changed = db.execute(
                    "UPDATE ndr_cases SET state = 'escalated', updated_at = ? "
                    "WHERE ndr_id = ? AND state = 'open' "
                    "AND opted_out = 0 AND human_takeover = 0",
                    (now, row["ndr_id"]),
                ).rowcount
                if changed:
                    self._audit(
                        db, row["ndr_id"],
                        "escalated_after_delivery_failure", now
                    )
            updated = db.execute(
                "SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)
            ).fetchone()
            db.commit()
            return self._to_job(updated)
    def commit_job_message(self, key: str, body: str, language: str | None = None, *, claim_attempt: int | None = None) -> bool:
        """Atomically persist a simulated send and complete its scheduled job."""
        now = self._now()
        with closing(self._connect()) as db:
            db.execute("BEGIN IMMEDIATE")
            job = db.execute("SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)).fetchone()
            if job is None:
                db.rollback()
                raise KeyError(key)
            if claim_attempt is not None and job["attempts"] != claim_attempt:
                db.commit()
                return False
            if job["state"] == "completed":
                db.commit()
                return False
            if job["state"] != "running":
                db.rollback()
                raise ValueError("Scheduled job must be claimed before delivery")
            case = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (job["ndr_id"],)).fetchone()
            if case is None:
                db.rollback()
                raise KeyError(job["ndr_id"])
            if case["opted_out"] or case["human_takeover"] or case["state"] != "open":
                db.execute(
                    "UPDATE workflow_jobs SET state = 'completed', lease_until = NULL, updated_at = ? "
                    "WHERE job_key = ?",
                    (now, key),
                )
                self._audit(db, job["ndr_id"], "scheduled_outbound_suppressed", now)
                db.commit()
                return False
            if job["kind"] == "reminder" and (case["reminder_sent"] or db.execute(
                "SELECT 1 FROM ndr_messages WHERE ndr_id=? AND direction='inbound' LIMIT 1", (job['ndr_id'],)
            ).fetchone()):
                db.execute(
                    "UPDATE workflow_jobs SET state = 'completed', lease_until = NULL, updated_at = ? "
                    "WHERE job_key = ?",
                    (now, key),
                )
                self._audit(db, job["ndr_id"], "duplicate_reminder_suppressed", now)
                db.commit()
                return False
            db.execute(
                "INSERT OR IGNORE INTO ndr_messages (ndr_id, direction, body, language, created_at, job_key) "
                "VALUES (?, 'outbound', ?, ?, ?, ?)",
                (job["ndr_id"], body, language, now, key),
            )
            db.execute("UPDATE ndr_cases SET updated_at = ? WHERE ndr_id = ?", (now, job["ndr_id"]))
            if job["kind"] == "reminder":
                db.execute("UPDATE ndr_cases SET reminder_sent = 1, updated_at = ? WHERE ndr_id = ?", (now, job["ndr_id"]))
            db.execute(
                "UPDATE workflow_jobs SET state = 'completed', lease_until = NULL, updated_at = ? "
                "WHERE job_key = ?",
                (now, key),
            )
            self._audit(db, job["ndr_id"], f"scheduled_{job['kind']}_delivered", now)
            db.commit()
            return True

    def list_jobs(self, ndr_id: str | None = None) -> list[ScheduledJob]:
        with closing(self._connect()) as db:
            if ndr_id is None:
                rows = db.execute("SELECT * FROM workflow_jobs ORDER BY due_at").fetchall()
            else:
                rows = db.execute(
                    "SELECT * FROM workflow_jobs WHERE ndr_id = ? ORDER BY due_at", (ndr_id,)
                ).fetchall()
            return [self._to_job(row) for row in rows]

    def _update_job(self, key: str, assignment: str, params: tuple) -> ScheduledJob:
        with closing(self._connect()) as db:
            cursor = db.execute(
                f"UPDATE workflow_jobs SET {assignment}, updated_at = ? WHERE job_key = ?",
                (*params, self._now(), key),
            )
            if cursor.rowcount != 1:
                raise KeyError(key)
            return self._to_job(db.execute("SELECT * FROM workflow_jobs WHERE job_key = ?", (key,)).fetchone())

    def _require_case(self, ndr_id: str) -> Case:
        case = self.get_case(ndr_id)
        if case is None:
            raise KeyError(ndr_id)
        return case

    def _update_case(
        self, ndr_id: str, assignment: str, params: tuple, *, audit_action: str | None = None
    ) -> Case:
        now = self._now()
        with closing(self._connect()) as db:
            cursor = db.execute(
                f"UPDATE ndr_cases SET {assignment}, updated_at = ? WHERE ndr_id = ?",
                (*params, now, ndr_id),
            )
            if cursor.rowcount != 1:
                raise KeyError(ndr_id)
            if audit_action:
                self._audit(db, ndr_id, audit_action, self._now())
            row = db.execute("SELECT * FROM ndr_cases WHERE ndr_id = ?", (ndr_id,)).fetchone()
            return self._to_case(row)

    def audit_entries(self, ndr_id: str) -> list[dict]:
        with closing(self._connect()) as db:
            rows = db.execute(
                "SELECT action, created_at FROM workflow_audit WHERE ndr_id = ? ORDER BY id",
                (ndr_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    @staticmethod
    def _audit(db: sqlite3.Connection, ndr_id: str, action: str, timestamp: str) -> None:
        db.execute(
            "INSERT INTO workflow_audit (ndr_id, action, created_at) VALUES (?, ?, ?)",
            (ndr_id, action, timestamp),
        )

    @staticmethod
    def _to_case(row: sqlite3.Row) -> Case:
        return Case(
            ndr_id=row["ndr_id"],
            awb=row["awb"],
            state=row["state"],
            opted_out=bool(row["opted_out"]),
            human_takeover=bool(row["human_takeover"]),
            reminder_sent=bool(row["reminder_sent"]),
            language=row["language"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            brand=row["brand"],
            reason_code=row["reason_code"],
            pending_action=row["pending_action"],
            pending_action_id=row["pending_action_id"],
            action_confirmed=bool(row["action_confirmed"]),
            outreach_deadline_at=row["outreach_deadline_at"],
        )

    @staticmethod
    def _to_job(row: sqlite3.Row) -> ScheduledJob:
        return ScheduledJob(
            key=row["job_key"],
            ndr_id=row["ndr_id"],
            kind=row["kind"],
            due_at=row["due_at"],
            state=row["state"],
            attempts=row["attempts"],
        )
