"""Synthetic Block 2 cross-layer journeys; all TMS interactions are mocked."""

from datetime import datetime as RealDateTime

import httpx
import pytest
from fastapi.testclient import TestClient

import backend.app.eval_router as eval_router
import backend.app.main as main
import backend.app.integrations.tms.schemas as tms_schemas
import backend.app.workflow.parameters as workflow_parameters
from backend.app.workflow.agent import AgentResult
from backend.app.workflow.intent import Action, Intent


class FrozenTuesday(RealDateTime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 22, 12, tzinfo=tz)


def freeze_weekday(monkeypatch):
    monkeypatch.setattr(workflow_parameters, "datetime", FrozenTuesday)
    monkeypatch.setattr(tms_schemas, "datetime", FrozenTuesday)


class JourneyAgent:
    def interpret(self, text, context=None):
        lower = text.casefold()
        if "stop" in lower or "रोक" in lower or "நிறுத்து" in lower:
            return AgentResult(intent=Intent.STOP, language="en", confidence=1.0, entities={}, response=None,
                               action=Action.OPT_OUT, requires_confirmation=False, provider="synthetic")
        if any(word in lower for word in ("address", "pata", "पता", "முகவரி")):
            return AgentResult(intent=Intent.ADDRESS_CORRECTION, language="en", confidence=1.0, entities={}, response="",
                               action=Action.CORRECT_ADDRESS, requires_confirmation=True, provider="synthetic")
        if any(word in lower for word in ("prepaid", "online", "ऑनलाइन")):
            return AgentResult(intent=Intent.PREPAID, language="en", confidence=1.0, entities={}, response="",
                               action=Action.CONVERT_PREPAID, requires_confirmation=True, provider="synthetic")
        if any(word in lower for word in ("rto", "return", "वापस")):
            return AgentResult(intent=Intent.REFUSAL, language="en", confidence=1.0, entities={}, response="",
                               action=Action.RTO, requires_confirmation=True, provider="synthetic")
        return AgentResult(intent=Intent.RESCHEDULE, language="en", confidence=1.0, entities={}, response="",
                           action=Action.SCHEDULE_REATTEMPT, requires_confirmation=True, provider="synthetic")


class MockTMSClient:
    instances = {}

    def __init__(self, base_url, key):
        self.key = key
        self.calls = []
        self.instances[key] = self

    def get_shipment(self, awb):
        self.calls.append(("GET", "shipment", awb))
        return {"status": "ndr", "timeline": []}

    def get_ndr_events(self, *, awb):
        self.calls.append(("GET", "ndr", awb))
        language = {
            "EN-AWB": "en",
            "HING-AWB": "hinglish",
            "HI-AWB": "hi",
            "TA-AWB": "ta",
        }.get(awb, "en")
        return {"data": [{"ndr_id": "ndr", "awb": awb, "preferred_language": language}], "next_page": None}

    def validate_pincode(self, pincode):
        return {"pincode": pincode, "valid": True, "serviceable": True}

    def schedule_reattempt(self, awb, body, *, idempotency_key):
        self.calls.append(("POST", "reattempt", awb, body, idempotency_key))

    def correct_address(self, awb, body, *, idempotency_key):
        self.calls.append(("POST", "address", awb, body, idempotency_key))

    def convert_to_prepaid(self, awb, *, idempotency_key):
        self.calls.append(("POST", "prepaid", awb, idempotency_key))

    def mark_rto(self, awb, reason, *, idempotency_key):
        self.calls.append(("POST", "rto", awb, reason, idempotency_key))

    def opt_out(self, awb, *, idempotency_key):
        self.calls.append(("POST", "opt_out", awb, idempotency_key))


@pytest.fixture
def enabled_eval(monkeypatch):
    monkeypatch.setenv("EVAL_ENDPOINTS_ENABLED", "true")
    monkeypatch.setenv("TMS_BASE_URL", "https://fake.invalid")
    monkeypatch.setattr(eval_router, "TMSClient", MockTMSClient)
    monkeypatch.setattr(eval_router, "NdrAgent", lambda: JourneyAgent())
    MockTMSClient.instances = {}
    eval_router._sessions.clear()
    return TestClient(main.app)


def create(client, awb, key):
    response = client.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": key})
    assert response.status_code == 200
    return response.json()["conversation_id"]


@pytest.mark.parametrize(
    ("awb", "key", "turn", "action"),
    [
        ("EN-AWB", "en-key", "reschedule tomorrow morning", "reattempt"),
        ("HING-AWB", "hing-key", "kal reschedule morning", "reattempt"),
        ("HI-AWB", "hi-key", "ऑनलाइन payment", "prepaid"),
        ("TA-AWB", "ta-key", "rto return", "rto"),
    ],
)
def test_multilingual_evaluator_journeys(enabled_eval, monkeypatch, awb, key, turn, action):
    freeze_weekday(monkeypatch)
    conversation = create(enabled_eval, awb, key)
    response = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": turn},
    )
    assert response.status_code == 200
    confirmed = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "confirm"},
    )
    assert confirmed.status_code == 200
    assert any(call[1] == action for call in MockTMSClient.instances[key].calls)


def test_address_missing_house_number_follow_up_and_write(enabled_eval):
    conversation = create(enabled_eval, "EN-AWB", "address-key")
    first = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "address change; line1=MG Road; landmark=Near park; city=Pune; pincode=411001"},
    )
    assert first.status_code == 200
    assert "house/flat number" in first.json()["messages"][0]["text"]

    corrected = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "line1=12 MG Road"},
    )
    assert corrected.status_code == 200
    confirmed = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "confirm"},
    )
    assert confirmed.status_code == 200
    assert any(call[1] == "address" for call in MockTMSClient.instances["address-key"].calls)


def test_evaluator_stop_suppresses_follow_up(enabled_eval):
    conversation = create(enabled_eval, "EN-AWB", "stop-key")
    stopped = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "STOP"},
    )
    assert stopped.status_code == 200
    count = len(MockTMSClient.instances["stop-key"].calls)
    follow_up = enabled_eval.post(
        f"/api/eval/conversations/{conversation}/messages",
        json={"text": "reschedule tomorrow"},
    )
    assert follow_up.status_code == 200
    assert len(MockTMSClient.instances["stop-key"].calls) == count
