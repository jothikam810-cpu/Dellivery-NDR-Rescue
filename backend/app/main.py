"""Local operations API for the NDR rescue pilot."""

from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from dotenv import load_dotenv

from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.scheduler import WorkflowScheduler
from backend.app.workflow.agent import NdrAgent

load_dotenv()
from backend.app.workflow.service import sync_ndr_records
from backend.app.integrations.tms.idempotency import IdempotencyJournal


_store: WorkflowStore | None = None
_scheduler: WorkflowScheduler | None = None


def get_agent() -> NdrAgent:
    return NdrAgent()


def get_event_journal() -> IdempotencyJournal:
    path = os.getenv("TMS_IDEMPOTENCY_DB_PATH", "./tms_idempotency.sqlite3")
    return IdempotencyJournal(Path(path))


@asynccontextmanager
async def lifespan(application: FastAPI):
    global _scheduler
    if os.getenv("WORKFLOW_SCHEDULER_ENABLED", "false").lower() == "true":
        _scheduler = WorkflowScheduler(get_store())
        _scheduler.start(float(os.getenv("WORKFLOW_SCHEDULER_POLL_SECONDS", "1")))
    try:
        yield
    finally:
        if _scheduler:
            _scheduler.stop()
            _scheduler = None


app = FastAPI(title="Dellivery NDR Rescue", version="0.1.0", lifespan=lifespan)


class ScheduleActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["reminder", "escalate"]
    due_at: datetime


class SimulatedCustomerTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=4000)


def get_store() -> WorkflowStore:
    global _store
    if _store is None:
        path = os.getenv("WORKFLOW_DB_PATH", "./workflow.sqlite3")
        _store = WorkflowStore(Path(path))
    return _store


def require_operator(authorization: str | None = Header(default=None)) -> None:
    expected = os.getenv("OPS_API_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="Operator authentication is not configured")
    supplied = authorization.removeprefix("Bearer ") if authorization else ""
    if not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="Operator authentication failed")


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).parents[2] / "frontend" / "index.html")


@app.get("/api/cases")
def list_cases(
    state: str | None = Query(default=None),
    brand: str | None = Query(default=None, max_length=100),
    reason_code: str | None = Query(default=None, max_length=100),
    language: str | None = Query(default=None, max_length=20),
    search: str | None = Query(default=None, max_length=120),
    opted_out: bool | None = Query(default=None),
    human_takeover: bool | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    if state is not None and state not in {"open", "resolved", "escalated"}:
        raise HTTPException(status_code=422, detail="Unsupported case state")
    return [asdict(case) for case in store.list_cases(
        state, brand=brand, reason_code=reason_code, language=language,
        search=search, opted_out=opted_out, human_takeover=human_takeover,
        limit=limit, offset=offset,
    )]


@app.get("/api/cases/{ndr_id}")
def get_case(
    ndr_id: str,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    case = store.get_case(ndr_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return {
        "case": asdict(case),
        "conversation": store.conversation(ndr_id),
        "audit": store.audit_entries(ndr_id),
    }


@app.post("/api/cases/{ndr_id}/takeover")
def takeover_case(
    ndr_id: str,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    try:
        return asdict(store.set_human_takeover(ndr_id, True))
    except KeyError:
        raise HTTPException(status_code=404, detail="Case not found")


@app.post("/api/cases/{ndr_id}/release")
def release_case(
    ndr_id: str,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    try:
        return asdict(store.set_human_takeover(ndr_id, False))
    except KeyError:
        raise HTTPException(status_code=404, detail="Case not found")


@app.post("/api/cases/{ndr_id}/schedule", dependencies=[Depends(require_operator)])
def schedule_action(ndr_id: str, request: ScheduleActionRequest, store: WorkflowStore = Depends(get_store)):
    if store.get_case(ndr_id) is None:
        raise HTTPException(status_code=404, detail="Case not found")
    key = f"{request.kind}:{ndr_id}"
    try:
        job = store.schedule_job(key, ndr_id, request.kind, request.due_at)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    return asdict(job)


@app.post("/api/cases/{ndr_id}/simulate-turn")
def simulate_customer_turn(
    ndr_id: str,
    turn: SimulatedCustomerTurn,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
    agent: NdrAgent = Depends(get_agent),
):
    case = store.get_case(ndr_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    language = case.language or "en"
    store.append_message(ndr_id, "inbound", turn.text, language)
    context = store.conversation(ndr_id)[-10:]
    result = agent.interpret(turn.text, context)
    if result.intent.value == "stop":
        store.set_opt_out(ndr_id)
    elif case.human_takeover:
        pass
    elif result.action.value == "escalate":
        store.set_state(ndr_id, "escalated")
    elif result.response:
        store.append_message(ndr_id, "outbound", result.response, result.language)
        if result.action.value == "close_politely":
            store.set_state(ndr_id, "resolved")
    return {**result.model_dump(mode="json"), "channel": "simulated", "tms_action_executed": False}


@app.post("/api/sync")
def sync_from_tms(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
    journal: IdempotencyJournal = Depends(get_event_journal),
):
    from backend.app.integrations.tms.pagination import get_all_ndr_events

    try:
        return sync_ndr_records(
            lambda: get_all_ndr_events(per_page=50),
            store=store,
            journal=journal,
        )
    except Exception as error:
        raise HTTPException(status_code=503, detail=f"TMS sync failed: {type(error).__name__}")


@app.get("/api/metrics")
def metrics(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    cases = store.list_cases()
    jobs = store.list_jobs()
    now = datetime.now(timezone.utc).isoformat()
    return {
        "case_count": len(cases),
        "open": sum(case.state == "open" for case in cases),
        "resolved": sum(case.state == "resolved" for case in cases),
        "escalated": sum(case.state == "escalated" for case in cases),
        "opted_out": sum(case.opted_out for case in cases),
        "pending_jobs": sum(job.state == "pending" for job in jobs),
        "overdue_jobs": sum(job.state == "pending" and job.due_at <= now for job in jobs),
        "rescued": None,
        "note": "Rescued count requires verified delivery outcome data from TMS.",
    }


@app.get("/api/jobs")
def list_jobs(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    return [asdict(job) for job in store.list_jobs()]
