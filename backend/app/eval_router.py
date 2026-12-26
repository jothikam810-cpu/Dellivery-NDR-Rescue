from __future__ import annotations

import hashlib
import os
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.app.integrations.tms.client import TMSClient
from backend.app.workflow.agent import NdrAgent
from backend.app.workflow.intent import Action, Intent, classify_intent
from backend.app.workflow.parameters import collect, prompt, validate


router = APIRouter()


class EvalConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    awb: str = Field(min_length=1)
    tms_api_key: str = Field(min_length=1)


class EvalMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)


class EvalSession:
    def __init__(self, awb: str, tms_client: TMSClient, language: str):
        self.awb = awb
        self.tms_client = tms_client
        self.language = language
        self.pending_action: str | None = None
        self.pending_payload: dict = {}
        self.pending_parameters_complete = False
        self.opted_out = False
        self.write_count = 0


_sessions: dict[str, EvalSession] = {}
_AFFIRMATIONS = {
    "yes", "yes please", "yes correct", "confirm", "confirmed", "haan", "haan correct",
    "ha", "हाँ", "हां", "ठीक है", "ஆம்", "சரி",
}


def _enabled() -> bool:
    return os.getenv("EVAL_ENDPOINTS_ENABLED", "false").lower() in {"1", "true", "yes", "on"}


def _language(value: object) -> str:
    text = str(value).casefold()
    if "hinglish" in text:
        return "hinglish"
    if "tamil" in text or text == "ta":
        return "ta"
    if "hindi" in text or text == "hi":
        return "hi"
    return "en"


def _opening(language: str) -> str:
    return {
        "hi": "नमस्ते। मैं आपके डिलीवरी में मदद करने के लिए यहाँ हूँ।",
        "ta": "வணக்கம். உங்கள் டெலிவரிக்கு உதவ நான் இருக்கிறேன்.",
        "hinglish": "Namaste. Main aapki delivery mein madad karne ke liye hoon.",
    }.get(language, "Hello. I am here to help with your delivery.")


def _confirmation(text: str) -> bool:
    normalized = " ".join(text.casefold().translate(str.maketrans("", "", ".,!?।")).split())
    return normalized in _AFFIRMATIONS


def _shipment_language(shipment: object, ndr: object) -> str:
    for source in (shipment, ndr):
        if isinstance(source, dict):
            for key in ("preferred_language", "language", "customer_language"):
                if key in source:
                    language = _language(source[key])
                    if language != "en":
                        return language
    return "en"


def _idempotency_key(conversation_id: str, session: EvalSession) -> str:
    session.write_count += 1
    material = f"{conversation_id}:{session.write_count}".encode("utf-8")
    return "eval-" + hashlib.sha256(material).hexdigest()[:32]


def _execute(client: TMSClient, action: str, awb: str, payload: dict, idempotency_key: str):
    if action == Action.SCHEDULE_REATTEMPT.value:
        return client.schedule_reattempt(awb, payload, idempotency_key=idempotency_key)
    if action == Action.CORRECT_ADDRESS.value:
        return client.correct_address(awb, payload, idempotency_key=idempotency_key)
    if action == Action.CONVERT_PREPAID.value:
        return client.convert_to_prepaid(awb, idempotency_key=idempotency_key)
    if action == Action.RTO.value:
        return client.mark_rto(awb, payload.get("reason", ""), idempotency_key=idempotency_key)
    if action == Action.OPT_OUT.value:
        return client.opt_out(awb, idempotency_key=idempotency_key)
    raise ValueError("Unsupported action")


@router.post("/api/eval/conversations")
def create_eval_conversation(request: EvalConversationRequest):
    if not _enabled():
        raise HTTPException(status_code=404, detail="Not found")
    base_url = os.getenv("TMS_BASE_URL", "")
    if not base_url:
        raise HTTPException(status_code=503, detail="TMS base URL is not configured")
    client = TMSClient(base_url, request.tms_api_key)
    try:
        shipment = client.get_shipment(request.awb)
        ndr = client.get_ndr_events(awb=request.awb)
    except Exception as error:
        raise HTTPException(status_code=502, detail="TMS lookup failed") from error
    language = _shipment_language(shipment, ndr)
    conversation_id = str(uuid.uuid4())
    _sessions[conversation_id] = EvalSession(request.awb, client, language)
    return {"conversation_id": conversation_id, "messages": [{"text": _opening(language)}]}


@router.post("/api/eval/conversations/{conversation_id}/messages")
def send_eval_message(conversation_id: str, request: EvalMessageRequest):
    if not _enabled():
        raise HTTPException(status_code=404, detail="Not found")
    session = _sessions.get(conversation_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if session.opted_out:
        return {"messages": [{"text": ""}]}

    if classify_intent(request.text).intent is Intent.STOP:
        session.opted_out = True
        key = _idempotency_key(conversation_id, session)
        try:
            _execute(session.tms_client, Action.OPT_OUT.value, session.awb, {}, key)
        except Exception as error:
            if getattr(error, "escalation_required", False):
                raise HTTPException(status_code=502, detail="TMS write outcome requires reconciliation")
            raise HTTPException(status_code=502, detail="TMS write failed") from error
        return {"messages": [{"text": ""}]}

    if session.pending_action and _confirmation(request.text):
        try:
            payload = session.pending_payload
            if session.pending_action in {"schedule_reattempt", "correct_address"}:
                payload = validate(session.pending_action, payload)
            key = _idempotency_key(conversation_id, session)
            _execute(session.tms_client, session.pending_action, session.awb, payload, key)
        except ValueError as error:
            reply = prompt(session.pending_action, session.pending_payload, session.language)
            return {"messages": [{"text": reply}]}
        except Exception as error:
            if getattr(error, "escalation_required", False):
                raise HTTPException(status_code=502, detail="TMS write outcome requires reconciliation")
            raise HTTPException(status_code=502, detail="TMS write failed") from error
        session.pending_action = None
        session.pending_payload = {}
        confirmed = {
            "hi": "धन्यवाद। आपका अनुरोध दर्ज कर दिया गया है।",
            "ta": "நன்றி. உங்கள் கோரிக்கை பதிவு செய்யப்பட்டுள்ளது.",
            "hinglish": "Thanks. Aapka request record ho gaya hai.",
        }.get(session.language, "Thanks. Your request has been recorded.")
        return {"messages": [{"text": confirmed}]}

    if session.pending_action in {"schedule_reattempt", "correct_address"}:
        session.pending_payload = collect(
            session.pending_action,
            request.text,
            session.pending_payload,
        )
        try:
            session.pending_payload = validate(session.pending_action, session.pending_payload)
        except ValueError:
            reply = prompt(session.pending_action, session.pending_payload, session.language)
            return {"messages": [{"text": reply}]}
        reply = prompt(session.pending_action, session.pending_payload, session.language)
        return {"messages": [{"text": reply}]}

    result = NdrAgent().interpret(request.text)
    action = result.action.value
    if action in {"schedule_reattempt", "correct_address", "convert_prepaid", "rto"}:
        session.pending_action = action
        session.pending_payload = collect(action, request.text, {}) if action in {"schedule_reattempt", "correct_address"} else (
            {"reason": "Customer requested return or disputed order"} if action == "rto" else {}
        )
        try:
            if action in {"schedule_reattempt", "correct_address"}:
                validate(action, session.pending_payload)
        except ValueError:
            pass
        if action in {"schedule_reattempt", "correct_address"}:
            try:
                session.pending_payload = validate(action, session.pending_payload)
            except ValueError:
                reply = prompt(action, session.pending_payload, session.language)
                return {"messages": [{"text": reply}]}
        reply = prompt(action, session.pending_payload, session.language)
        return {"messages": [{"text": reply}]}

    text = result.response or ""
    return {"messages": [{"text": text}]}
