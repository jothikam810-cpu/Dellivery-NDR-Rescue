"""Rules-based intent baseline and deterministic action policy.

This deliberately bounded classifier is a local fallback, not an LLM and not
an accuracy claim. Consequential actions still require explicit confirmation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    STOP = "stop"
    REFUSAL = "refusal_or_dispute"
    ADDRESS_CORRECTION = "address_correction"
    RESCHEDULE = "reschedule"
    PREPAID = "prepaid_conversion"
    HUMAN = "human_request"
    ABUSIVE = "abusive_customer"
    UNKNOWN = "unknown"


class Action(StrEnum):
    OPT_OUT = "opt_out"
    RTO = "rto"
    CORRECT_ADDRESS = "correct_address"
    SCHEDULE_REATTEMPT = "schedule_reattempt"
    CONVERT_PREPAID = "convert_prepaid"
    ESCALATE = "escalate"
    CLOSE_POLITELY = "close_politely"
    NO_ACTION = "no_action"


@dataclass(frozen=True)
class IntentResult:
    intent: Intent
    language: str
    confidence: float
    frustrated: bool


@dataclass(frozen=True)
class PolicyDecision:
    action: Action
    requires_confirmation: bool
    reason: str


_STOP = ("stop", "unsubscribe", "do not message", "don't message", "बंद करो", "நிறுத்து")
_REFUSAL = (
    "did not order", "didn't order", "never ordered", "cancel the order",
    "refuse delivery", "return it", "rto", "order இல்லை", "வேண்டாம்",
)
_ADDRESS = ("wrong address", "address change", "change address", "new address", "முகவரி", "पता बदल")
_RESCHEDULE = ("tomorrow", "deliver later", "come later", "reschedule", "another day", "kal", "நாளை", "कल")
_PREPAID = ("pay online", "prepaid", "online payment", "காசு இல்லை", "cash nahi", "cash nahin")
_HUMAN = ("human", "agent", "call me", "manager", "மனிதர்", "इंसान")
_FRUSTRATED = ("angry", "useless", "idiot", "terrible", "போங்க", "बकवास")
_ABUSIVE = (
    "fuck off", "shut up", "you idiot", "idiot", "moron", "bastard", "you are stupid", "stupid",
    "fucker", "बेवकूफ", "मूर्ख", "कमीने", "முட்டாள்",
)


def _contains_any(text: str, phrases: tuple[str, ...]) -> bool:
    lowered = text.casefold()
    return any(phrase in lowered for phrase in phrases)


def detect_language(text: str) -> str:
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    lowered = text.casefold()
    if re.search(r"\b(?:nahi|nahin|kal|haan|bhai|mat|hai|aap|tum|tu)\b", lowered):
        return "hinglish"
    return "en"


def classify_intent(text: str) -> IntentResult:
    if not text.strip():
        return IntentResult(Intent.UNKNOWN, "unknown", 0.0, False)
    language = detect_language(text)
    frustrated = _contains_any(text, _FRUSTRATED)
    for intent, phrases in (
        (Intent.STOP, _STOP),
        (Intent.HUMAN, _HUMAN),
        (Intent.REFUSAL, _REFUSAL),
        (Intent.ADDRESS_CORRECTION, _ADDRESS),
        (Intent.RESCHEDULE, _RESCHEDULE),
        (Intent.PREPAID, _PREPAID),
    ):
        if _contains_any(text, phrases):
            return IntentResult(intent, language, 0.9, frustrated)
    if is_abusive_message(text):
        return IntentResult(Intent.ABUSIVE, language, 0.95, frustrated)
    return IntentResult(Intent.UNKNOWN, language, 0.0, frustrated)


def is_abusive_message(text: str) -> bool:
    """Recognize explicit insults while leaving general frustration to escalation."""
    return _contains_any(text, _ABUSIVE)


def decide_action(
    result: IntentResult,
    *,
    opted_out: bool = False,
    human_takeover: bool = False,
    confirmed: bool = False,
    abusive: bool = False,
) -> PolicyDecision:
    if result.intent is Intent.STOP:
        return PolicyDecision(Action.OPT_OUT, False, "Customer requested opt-out")
    if opted_out:
        return PolicyDecision(Action.NO_ACTION, False, "Opt-out suppresses automated action")
    if abusive:
        return PolicyDecision(Action.CLOSE_POLITELY, False, "Explicit abuse; send one polite closing and end automation")
    if human_takeover or result.frustrated or result.intent is Intent.HUMAN:
        return PolicyDecision(Action.ESCALATE, False, "Human review required")
    mapping = {
        Intent.REFUSAL: Action.RTO,
        Intent.ADDRESS_CORRECTION: Action.CORRECT_ADDRESS,
        Intent.RESCHEDULE: Action.SCHEDULE_REATTEMPT,
        Intent.PREPAID: Action.CONVERT_PREPAID,
        Intent.ABUSIVE: Action.CLOSE_POLITELY,
    }
    action = mapping.get(result.intent, Action.NO_ACTION)
    if action is Action.NO_ACTION:
        return PolicyDecision(action, False, "Intent is not actionable")
    return PolicyDecision(
        action,
        not confirmed,
        "Customer confirmation required" if not confirmed else "Confirmed action; validate business constraints",
    )
