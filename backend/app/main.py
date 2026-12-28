"""Local operations API for the NDR rescue pilot."""

from __future__ import annotations

import hmac
import hashlib
import json
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from dotenv import load_dotenv
import httpx
from pydantic import ValidationError

from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.scheduler import WorkflowScheduler
from backend.app.workflow.agent import NdrAgent
from backend.app.workflow.agent import AgentResult
from backend.app.workflow.intent import Action, Intent, classify_intent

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
        _scheduler = WorkflowScheduler(get_store(), auto_followups=True,
            reminder_minutes=float(os.getenv("WORKFLOW_REMINDER_MINUTES", "30")),
            escalation_minutes=float(os.getenv("WORKFLOW_ESCALATION_MINUTES", "30")))
        _scheduler.start(float(os.getenv("WORKFLOW_SCHEDULER_POLL_SECONDS", "1")))
    try:
        yield
    finally:
        if _scheduler:
            _scheduler.stop()
            _scheduler = None


app = FastAPI(title="Dellivery NDR Rescue", version="0.1.0", lifespan=lifespan)

from backend.app.eval_router import router as eval_router

app.include_router(eval_router)

from fastapi.staticfiles import StaticFiles
_react_dist = Path(__file__).resolve().parents[2] / "frontend" / "react" / "dist"
if (_react_dist / "index.html").is_file():
    app.mount("/ui", StaticFiles(directory=_react_dist, html=True), name="react_dashboard")



class ScheduleActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["reminder", "escalate"]
    due_at: datetime


class SimulatedCustomerTurn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=4000)


class ExecuteTmsActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payload: dict[str, str] = Field(default_factory=dict)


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


def execute_tms_action(action: str, awb: str, payload: dict, idempotency_key: str):
    """Dispatch only documented TMS writes; caller must enforce the write gate."""
    from backend.app.integrations.tms import client as tms

    if action == Action.SCHEDULE_REATTEMPT.value:
        return tms.schedule_reattempt(awb, payload, idempotency_key=idempotency_key)
    if action == Action.CORRECT_ADDRESS.value:
        return tms.correct_address(awb, payload, idempotency_key=idempotency_key)
    if action == Action.CONVERT_PREPAID.value:
        if payload:
            raise ValueError("Prepaid conversion does not accept additional fields")
        return tms.convert_to_prepaid(awb, idempotency_key=idempotency_key)
    if action == Action.RTO.value:
        return tms.mark_rto(awb, payload.get("reason", ""), idempotency_key=idempotency_key)
    if action == Action.OPT_OUT.value:
        if payload:
            raise ValueError("Opt-out does not accept additional fields")
        return tms.opt_out(awb, idempotency_key=idempotency_key)
    raise ValueError("Unsupported TMS action")


_AFFIRMATIONS = {
    "yes", "yes please", "yes confirm", "yes correct", "confirm", "confirmed", "haan", "haan correct",
    "han", "हाँ", "हां", "ठीक है", "ஆம்", "சரி",
}
_NEGATIONS = {"no", "no thanks", "cancel", "don't", "dont", "नहीं", "मत", "வேண்டாம்", "இல்லை"}


def is_customer_confirmation(text: str) -> bool:
    normalized = text.casefold().translate(str.maketrans("", "", ".,!?।"))
    return " ".join(normalized.split()) in _AFFIRMATIONS


def is_customer_cancellation(text: str) -> bool:
    normalized = text.casefold().translate(str.maketrans("", "", ".,!?।"))
    return " ".join(normalized.split()) in _NEGATIONS


@app.get("/healthz")
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def dashboard():
    return RedirectResponse(url="/ui/", status_code=307)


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
    dispatch = store.get_action_dispatch(case.pending_action_id) if case.pending_action_id else None
    return {
        "case": asdict(case),
        "dispatch_status": dispatch["status"] if dispatch else None,
        "shipment_observation": store.shipment_observation(ndr_id),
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
    from backend.app.workflow.parameters import PARAMETER_ACTIONS, collect, validate, prompt
    classified = classify_intent(turn.text)
    language = case.language or "en"
    if classified.language in {"hi", "hinglish", "ta"}:
        language = classified.language
    elif classified.language == "en" and len(turn.text.split()) >= 3:
        language = "en"
    if language != case.language:
        case = store.set_language(ndr_id, language)
    store.append_message(ndr_id, "inbound", turn.text, language)
    if classify_intent(turn.text).intent is Intent.STOP:
        case = store.set_opt_out(ndr_id)
        store.suppress_pending_jobs(ndr_id)
        store.set_pending_action(ndr_id, Action.OPT_OUT.value)
        store.confirm_pending_action(ndr_id)
        if os.getenv("TMS_WRITES_ENABLED", "false").casefold() == "true" and os.getenv("TMS_API_KEY"):
            try:
                from backend.app.integrations.tms import client as tms
                key_material = f"{ndr_id}:{case.pending_action_id}".encode("utf-8")
                idempotency_key = "workflow-" + hashlib.sha256(key_material).hexdigest()[:32]
                tms.opt_out(case.awb, idempotency_key=idempotency_key)
            except Exception as error:
                store.record_audit(ndr_id, f"tms_opt_out_failed:{type(error).__name__}")
        else:
            store.record_audit(ndr_id, "tms_opt_out_queued:write_gate_or_api_key_unavailable")
        return {
            "intent": Intent.STOP.value, "language": language, "confidence": 1.0,
            "entities": {}, "response": None, "action": Action.OPT_OUT.value,
            "requires_confirmation": False, "provider": "deterministic_stop_guard",
            "channel": "simulated", "tms_action_executed": False, "action_confirmed": True,
        }
    if case.opted_out or case.human_takeover or case.state != "open":
        return {
            "intent": Intent.UNKNOWN.value,
            "language": language,
            "confidence": 1.0,
            "entities": {},
            "response": None,
            "action": Action.NO_ACTION.value,
            "requires_confirmation": False,
            "provider": "persistent_workflow_state",
            "channel": "simulated",
            "tms_action_executed": False,
            "action_confirmed": case.action_confirmed,
        }
    if case.pending_action and case.action_confirmed:
        if case.human_takeover or case.opted_out:
            return {
                "intent": Intent.UNKNOWN.value, "language": language, "confidence": 1.0,
                "entities": {}, "response": None, "action": case.pending_action,
                "requires_confirmation": False, "provider": "persistent_workflow_state",
                "channel": "simulated", "tms_action_executed": False, "action_confirmed": True,
            }
        response_text = "Your confirmed action is awaiting operator processing. No TMS write was made by this simulated chat."
        store.append_message(ndr_id, "outbound", response_text, language)
        return {
            "intent": Intent.UNKNOWN.value, "language": language, "confidence": 1.0,
            "entities": {}, "response": response_text, "action": case.pending_action,
            "requires_confirmation": False, "provider": "persistent_workflow_state",
            "channel": "simulated", "tms_action_executed": False, "action_confirmed": True,
        }
    if case.pending_action and not case.action_confirmed and is_customer_confirmation(turn.text):
        if case.human_takeover or case.opted_out:
            return {
                "intent": Intent.UNKNOWN.value, "language": language, "confidence": 1.0,
                "entities": {}, "response": None, "action": case.pending_action,
                "requires_confirmation": True, "provider": "persistent_workflow_state",
                "channel": "simulated", "tms_action_executed": False,
                "action_confirmed": False,
            }
        try:
            payload = store.get_proposal(case.pending_action_id)
            if case.pending_action in PARAMETER_ACTIONS:
                try:
                    payload = validate(case.pending_action, payload or {})
                except ValueError:
                    reply = prompt(case.pending_action, payload or {}, language)
                    store.append_message(ndr_id, "outbound", reply, language)
                    return {"intent": Intent.UNKNOWN.value, "language": language, "confidence": 1.0,
                            "entities": {}, "response": reply, "action": case.pending_action,
                            "requires_confirmation": True, "provider": "parameter_guard", "channel": "simulated",
                            "tms_action_executed": False, "action_confirmed": False}
            if case.pending_action == Action.CORRECT_ADDRESS.value:
                from backend.app.integrations.tms.client import validate_pincode
                try:
                    checked = validate_pincode(payload["pincode"])
                except Exception:
                    reply = {
                        "en": "Address verification is temporarily unavailable. Please try confirming again shortly.",
                        "hi": "पते की जांच अभी उपलब्ध नहीं है। कृपया बाद में पुष्टि करें।",
                        "hinglish": "Address verification abhi available nahi hai. Thodi der baad confirm karein.",
                        "ta": "முகவரி சரிபார்ப்பு இப்போது கிடைக்கவில்லை. மீண்டும் முயற்சி செய்யுங்கள்.",
                    }.get(language, "Address verification is temporarily unavailable.")
                else:
                    if (
                        checked.get("pincode") == payload["pincode"]
                        and checked.get("valid") is True
                        and checked.get("serviceable") is True
                    ):
                        reply = None
                    else:
                        reply = {
                            "en": "This pincode is invalid or not serviceable. Please provide a corrected six-digit pincode.",
                            "hi": "यह पिनकोड अमान्य है या सेवा उपलब्ध नहीं है। सही छह अंकों का पिनकोड दें।",
                            "hinglish": "Yeh pincode valid ya serviceable nahi hai. Sahi six-digit pincode batayein.",
                            "ta": "இந்த அஞ்சல் குறியீடு செல்லாது அல்லது சேவை இல்லை. சரியான ஆறு இலக்க குறியீட்டை தருங்கள்.",
                        }.get(language, "Please provide a serviceable six-digit pincode.")
                if reply is not None:
                    store.append_message(ndr_id, "outbound", reply, language)
                    return {
                        "intent": Intent.UNKNOWN.value,
                        "language": language,
                        "confidence": 1.0,
                        "entities": {},
                        "response": reply,
                        "action": case.pending_action,
                        "requires_confirmation": True,
                        "provider": "pincode_serviceability_guard",
                        "channel": "simulated",
                        "tms_action_executed": False,
                        "action_confirmed": False,
                    }
            case = store.confirm_pending_action(ndr_id, payload)
        except ValueError as error:
            raise HTTPException(status_code=409, detail=str(error))
        response_text = {
            "en": "Thanks. Your confirmation is saved for operator review. No TMS write was made by this simulated chat.",
            "hi": "धन्यवाद। आपकी पुष्टि ऑपरेटर समीक्षा के लिए सहेजी गई है। इस सिमुलेशन में TMS में बदलाव नहीं किया गया।",
            "hinglish": "Thanks. Aapki confirmation operator review ke liye save hui. Is simulation ne TMS mein koi change nahi kiya.",
            "ta": "நன்றி. உங்கள் உறுதிப்படுத்தல் ஆபரேட்டர் பரிசீலனைக்காக சேமிக்கப்பட்டது. இந்த உருவகப்படுத்தலில் TMS மாற்றம் செய்யப்படவில்லை.",
        }.get(language, "Thanks. Your confirmation is saved for operator review. No TMS write was made by this simulated chat.")
        store.append_message(ndr_id, "outbound", response_text, language)
        confirmed = AgentResult(
            intent=Intent.UNKNOWN, language=language, confidence=1.0, entities={},
            response=response_text, action=Action(case.pending_action),
            requires_confirmation=False, provider="persistent_workflow_state",
        )
        return {
            **confirmed.model_dump(mode="json"), "channel": "simulated",
            "tms_action_executed": False, "action_confirmed": True,
        }
    if case.pending_action and not case.action_confirmed and is_customer_cancellation(turn.text):
        case = store.cancel_pending_action(ndr_id)
    # Explicitly changing the requested action invalidates the old unconfirmed proposal.
    from backend.app.workflow.intent import decide_action
    requested = decide_action(classified).action
    if case.pending_action and not case.action_confirmed and requested not in {Action.NO_ACTION, Action(case.pending_action)}:
        case = store.cancel_pending_action(ndr_id)
    if case.pending_action in PARAMETER_ACTIONS and not case.action_confirmed and requested in {Action.NO_ACTION, Action(case.pending_action)}:
        payload = collect(case.pending_action, turn.text, store.get_proposal(case.pending_action_id))
        store.save_proposal(ndr_id, case.pending_action_id, payload)
        reply = prompt(case.pending_action, payload, language)
        store.append_message(ndr_id, "outbound", reply, language)
        return {"intent": classified.intent.value, "language": language, "confidence": 1.0,
                "entities": {}, "response": reply, "action": case.pending_action,
                "requires_confirmation": True, "provider": "parameter_collection", "channel": "simulated",
                "tms_action_executed": False, "action_confirmed": False}
    context = store.conversation(ndr_id)[-10:]
    result = agent.interpret(turn.text, context, brand=case.brand)
    if result.action is Action.NO_ACTION:
        reason_actions = {
            "CUSTOMER_NOT_REACHABLE": Action.SCHEDULE_REATTEMPT,
            "ADDRESS_ISSUE": Action.CORRECT_ADDRESS,
            "CUSTOMER_REFUSED": Action.RTO,
            "FUTURE_DELIVERY_REQUESTED": Action.SCHEDULE_REATTEMPT,
            "COD_NOT_READY": Action.CONVERT_PREPAID,
        }
        reason_action = reason_actions.get(str(case.reason_code or "").upper())
        if reason_action is not None:
            if reason_action in {Action.SCHEDULE_REATTEMPT, Action.CORRECT_ADDRESS, Action.RTO}:
                payload = collect(reason_action.value, turn.text)
                response = prompt(reason_action.value, payload, language)
            else:
                response = "Please confirm whether you want to switch this COD shipment to prepaid."
            result = result.model_copy(update={
                "action": reason_action,
                "requires_confirmation": True,
                "response": response,
                "language": language,
            })
    if result.intent.value == "stop":
        store.set_opt_out(ndr_id)
        store.set_pending_action(ndr_id, Action.OPT_OUT.value)
        store.confirm_pending_action(ndr_id)
    elif case.human_takeover:
        pass
    elif result.action.value == "escalate":
        store.set_state(ndr_id, "escalated")
    elif result.response:
        if result.requires_confirmation and result.action in {
            Action.RTO, Action.CORRECT_ADDRESS, Action.SCHEDULE_REATTEMPT, Action.CONVERT_PREPAID
        }:
            try:
                pending = store.set_pending_action(ndr_id, result.action.value)
                if result.action.value in PARAMETER_ACTIONS:
                    payload = collect(result.action.value, turn.text, store.get_proposal(pending.pending_action_id))
                    store.save_proposal(ndr_id, pending.pending_action_id, payload)
                    result = result.model_copy(update={"response": prompt(result.action.value, payload, language), "language": language})
            except ValueError as error:
                raise HTTPException(status_code=409, detail=str(error))
        store.append_message(ndr_id, "outbound", result.response, result.language)
        if result.action.value == "close_politely":
            store.set_state(ndr_id, "resolved")
    return {**result.model_dump(mode="json"), "channel": "simulated", "tms_action_executed": False}


@app.post("/api/cases/{ndr_id}/execute-action")
def execute_confirmed_action(
    ndr_id: str,
    request: ExecuteTmsActionRequest,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    if os.getenv("TMS_WRITES_ENABLED", "false").casefold() != "true":
        raise HTTPException(status_code=503, detail="TMS write execution is disabled")
    case = store.get_case(ndr_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if not case.pending_action or not case.action_confirmed or not case.pending_action_id:
        raise HTTPException(status_code=409, detail="No customer-confirmed action is pending")
    if case.human_takeover and case.pending_action != Action.OPT_OUT.value:
        raise HTTPException(status_code=409, detail="Human takeover blocks automated TMS actions")
    from backend.app.workflow.parameters import PARAMETER_ACTIONS, validate
    saved = store.get_proposal(case.pending_action_id)
    try:
        if case.pending_action in PARAMETER_ACTIONS and saved is None:
            raise ValueError("Missing confirmed parameters")
        payload = validate(case.pending_action, saved or {})
    except ValueError:
        raise HTTPException(status_code=409, detail="Confirmed parameters missing or invalid")
    if request.payload and request.payload != payload:
        raise HTTPException(status_code=409, detail="Payload differs from customer confirmation")
    key_material = f"{ndr_id}:{case.pending_action_id}".encode("utf-8")
    idempotency_key = "workflow-" + hashlib.sha256(key_material).hexdigest()[:32]
    if not store.claim_action_dispatch(ndr_id, case.pending_action_id):
        raise HTTPException(status_code=409, detail="Action already dispatched or blocked by current shipment state")
    try:
        execute_tms_action(case.pending_action, case.awb, payload, idempotency_key)
    except Exception as error:
        if getattr(error, "escalation_required", False):
            store.finish_action_dispatch(case.pending_action_id, "uncertain")
            return {"action": case.pending_action, "outcome": "uncertain", "escalated": True,
                    "action_verified": False, "delivery_verified": False}
        if isinstance(error, ValueError):
            store.finish_action_dispatch(case.pending_action_id, "failed")
            raise HTTPException(status_code=422, detail="TMS action validation failed")
        store.finish_action_dispatch(case.pending_action_id, "uncertain")
        raise HTTPException(status_code=502, detail="TMS action outcome requires reconciliation")
    verified = verify_tms_state(case.pending_action, case.awb, payload)
    store.finish_action_dispatch(case.pending_action_id, "verified" if verified else "accepted_unverified")
    return {"action": case.pending_action,
            "outcome": "tms_state_verified" if verified else "tms_write_accepted_unverified",
            "action_verified": verified, "escalated": not verified,
            "delivery_verified": False, "idempotency_key": idempotency_key}


def verify_tms_state(action: str, awb: str, payload: dict) -> bool:
    from backend.app.integrations.tms import client as tms
    from backend.app.integrations.tms.verification import action_state_matches
    try:
        return action_state_matches(action, awb, payload, tms.get_shipment(awb))
    except Exception:
        # Neither raw response nor customer PII is logged or returned.
        return False


@app.post("/api/cases/{ndr_id}/reconcile-action")
def reconcile_action(
    ndr_id: str, _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    """Read-only TMS reconciliation; never repeats a POST."""
    case = store.get_case(ndr_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    if not case.pending_action_id or not case.action_confirmed:
        raise HTTPException(status_code=409, detail="No confirmed action to reconcile")
    dispatch = store.get_action_dispatch(case.pending_action_id)
    if not dispatch or dispatch["status"] not in {"uncertain", "accepted_unverified"}:
        raise HTTPException(status_code=409, detail="No reconcilable dispatch")
    payload = store.get_proposal(case.pending_action_id) or {}
    verified = verify_tms_state(case.pending_action, case.awb, payload)
    if verified and not store.finish_action_dispatch(case.pending_action_id, "verified", reconcile=True):
        raise HTTPException(status_code=409, detail="Dispatch state changed")
    return {"action": case.pending_action, "action_verified": verified,
            "outcome": "tms_state_verified" if verified else dispatch["status"],
            "delivery_verified": False, "escalated": not verified}

@app.post("/api/sync")
def sync_from_tms(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
    journal: IdempotencyJournal = Depends(get_event_journal),
):
    try:
        from backend.app.integrations.tms import client as tms

        source_mode = tms.get_source_mode()
        if source_mode == "mock":
            fixture_path = Path(__file__).resolve().parent / "integrations" / "tms" / "mock_ndr_events.json"
            fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
            records = [shipment["ndr"] for shipment in fixture["shipments"]]
            fetch_all = lambda: records
        else:
            tms.get_tms_config()
            from backend.app.integrations.tms.pagination import get_all_ndr_events

            fetch_all = lambda: get_all_ndr_events(per_page=50)
        return sync_ndr_records(
            fetch_all,
            store=store,
            journal=journal,
        )
    except tms.TMSConfigurationError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_tms_configuration", "message": str(error)},
        ) from error
    except httpx.HTTPStatusError as error:
        status = error.response.status_code
        reason = error.response.reason_phrase or "Upstream returned an error"
        raise HTTPException(
            status_code=502,
            detail={
                "code": "tms_upstream_http_error",
                "message": f"TMS returned HTTP {status}: {reason}",
                "upstream_status": status,
                "reason": reason,
            },
        ) from error
    except httpx.TimeoutException as error:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "tms_timeout",
                "message": "TMS did not respond before the request timed out",
                "reason": type(error).__name__,
            },
        ) from error
    except httpx.TransportError as error:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "tms_unreachable",
                "message": "TMS could not be reached",
                "reason": type(error).__name__,
            },
        ) from error
    except (ValidationError, KeyError, json.JSONDecodeError) as error:
        raise HTTPException(
            status_code=502,
            detail={
                "code": "invalid_tms_response",
                "message": "TMS sync data did not match the expected NDR format",
                "reason": type(error).__name__,
            },
        ) from error
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail={"code": "tms_sync_failed", "message": "TMS sync failed", "reason": type(error).__name__},
        ) from error


@app.get("/api/metrics")
def metrics(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    result = store.operations_metrics()
    from backend.app.integrations.tms.client import get_source_mode
    try:
        result["source_mode"] = get_source_mode()
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_tms_configuration", "message": str(error)},
        ) from error
    return result


@app.post("/api/cases/{ndr_id}/refresh-shipment")
def refresh_shipment(
    ndr_id: str,
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    case = store.get_case(ndr_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    from backend.app.integrations.tms import client as tms
    try:
        return store.observe_shipment(ndr_id, tms.get_shipment(case.awb))
    except Exception:
        raise HTTPException(status_code=503, detail="Shipment state could not be verified")



@app.get("/api/jobs")
def list_jobs(
    _: None = Depends(require_operator),
    store: WorkflowStore = Depends(get_store),
):
    return [asdict(job) for job in store.list_jobs()]
