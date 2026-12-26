import httpx
import pytest
from datetime import datetime as RealDateTime
from fastapi.testclient import TestClient

import backend.app.eval_router as eval_router
import backend.app.main as main
import backend.app.integrations.tms.schemas as tms_schemas
import backend.app.workflow.parameters as workflow_parameters
from backend.app.integrations.tms.client import TMSClient
from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.workflow.agent import AgentResult
from backend.app.workflow.intent import Action, Intent


class FrozenTuesday(RealDateTime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 22, 12, tzinfo=tz)


def freeze_weekday(monkeypatch):
    monkeypatch.setattr(workflow_parameters, "datetime", FrozenTuesday)
    monkeypatch.setattr(tms_schemas, "datetime", FrozenTuesday)


class FakeAgent:
    def interpret(self, text, context=None):
        lower = text.casefold()
        if "reschedule" in lower or "tomorrow" in lower:
            action = Action.SCHEDULE_REATTEMPT
            intent = Intent.RESCHEDULE
        elif "address" in lower:
            action = Action.CORRECT_ADDRESS
            intent = Intent.ADDRESS_CORRECTION
        elif "prepaid" in lower:
            action = Action.CONVERT_PREPAID
            intent = Intent.PREPAID
        elif "rto" in lower or "return" in lower:
            action = Action.RTO
            intent = Intent.REFUSAL
        else:
            action = Action.NO_ACTION
            intent = Intent.UNKNOWN
        return AgentResult(
            intent=intent, language="en", confidence=1.0, entities={},
            response="How can I help?", action=action, requires_confirmation=action != Action.NO_ACTION,
            provider="test",
        )


class FakeHttp:
    def __init__(self, key, tmp_path, lost=False):
        self.key = key
        self.tmp_path = tmp_path
        self.lost = lost
        self.calls = []
        self.shipment_state = {"status": "ndr", "timeline": []}

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        headers = kwargs.get("headers") or {}
        if headers:
            assert headers.get("Authorization") is None
        def response(status_code, payload):
            return httpx.Response(status_code, json=payload, request=httpx.Request(method, path))
        if method == "GET" and path.startswith("/v1/shipments/"):
            return response(200, self.shipment_state)
        if method == "GET" and path == "/v1/ndr":
            return response(200, {"data": [{"ndr_id": "N1", "awb": "AWB1"}], "next_page": None})
        if method == "GET" and path.startswith("/v1/pincodes/"):
            return response(200, {"pincode": "110001", "valid": True, "serviceable": True})
        if method == "POST":
            payload = kwargs.get("json", {})
            if "/reattempt" in path:
                self.shipment_state["date"] = payload.get("date")
            elif "/address" in path:
                self.shipment_state["address"] = payload
            elif "/payment-mode" in path:
                self.shipment_state["payment_mode"] = "prepaid"
            elif "/rto" in path:
                self.shipment_state["status"] = "rto"
            elif "/opt-out" in path:
                self.shipment_state["opt"] = "out"
            if self.lost and "/opt-out" not in path:
                self.lost = False
                raise httpx.ReadError("lost response")
            return response(200, {"ok": True})
        raise AssertionError((method, path))


@pytest.fixture
def eval_app(monkeypatch, tmp_path):
    monkeypatch.setenv("EVAL_ENDPOINTS_ENABLED", "true")
    monkeypatch.setenv("TMS_BASE_URL", "https://fake.invalid")
    monkeypatch.setattr(eval_router, "NdrAgent", lambda: FakeAgent())
    clients = {}

    def factory(base_url, key):
        http = FakeHttp(key, tmp_path)
        journal = IdempotencyJournal(tmp_path / f"{len(clients)}-{key[:8]}.sqlite3")
        clients[key] = http
        return TMSClient(base_url, key, journal=journal, http_client=http)

    monkeypatch.setattr(eval_router, "TMSClient", factory)
    eval_router._sessions.clear()
    return TestClient(main.app), clients


def create(eval_app, awb="AWB1", key="key-one"):
    client, _ = eval_app
    return client.post("/api/eval/conversations", json={"awb": awb, "tms_api_key": key})


def test_flag_disabled(monkeypatch):
    monkeypatch.setenv("EVAL_ENDPOINTS_ENABLED", "false")
    client = TestClient(main.app)
    assert client.post("/api/eval/conversations", json={"awb": "A", "tms_api_key": "x"}).status_code == 404


def test_key_isolation_across_conversations(eval_app):
    first = create(eval_app, "AWB1", "key-one")
    second = create(eval_app, "AWB2", "key-two")
    assert first.status_code == second.status_code == 200
    _, clients = eval_app
    assert set(clients) == {"key-one", "key-two"}


def test_stop_opt_out_suppresses_followup(eval_app):
    client, clients = eval_app
    conversation = create(eval_app, key="key-stop").json()["conversation_id"]
    response = client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "stop"})
    assert response.status_code == 200
    calls = clients["key-stop"].calls
    assert sum(1 for method, path, _ in calls if method == "POST" and path.endswith("/opt-out")) == 1
    before = len(calls)
    suppressed = client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "hello"})
    assert suppressed.status_code == 200
    assert suppressed.json() == {"messages": [{"text": ""}]}
    assert len(clients["key-stop"].calls) == before


@pytest.mark.parametrize(
    ("initial", "confirmed", "action_path"),
    [
        ("reschedule tomorrow morning", "confirm", "/reattempt"),
        ("address change; line1=1 Main; landmark=Near X; city=Delhi; pincode=110001", "confirm", "/address"),
        ("convert to prepaid", "confirm", "/payment-mode"),
        ("rto return", "confirm", "/rto"),
    ],
)
def test_confirmed_write_back(eval_app, monkeypatch, initial, confirmed, action_path):
    freeze_weekday(monkeypatch)
    client, clients = eval_app
    key = "key-" + action_path.replace("/", "-")
    conversation = create(eval_app, key=key).json()["conversation_id"]
    client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": initial})
    response = client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": confirmed})
    assert response.status_code == 200
    assert any(method == "POST" and path.endswith(action_path) for method, path, _ in clients[key].calls)


def test_yes_correct_is_a_valid_confirmation(eval_app):
    client, _ = eval_app
    conversation = create(eval_app, key="yes-correct-key").json()["conversation_id"]
    client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "reschedule tomorrow morning"})
    response = client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "Yes, correct"})
    assert response.status_code == 200


def test_lost_response_reconciles_without_duplicate_post(monkeypatch, tmp_path):
    freeze_weekday(monkeypatch)
    monkeypatch.setenv("EVAL_ENDPOINTS_ENABLED", "true")
    monkeypatch.setenv("TMS_BASE_URL", "https://fake.invalid")
    monkeypatch.setattr(eval_router, "NdrAgent", lambda: FakeAgent())
    http = FakeHttp("lost-key", tmp_path, lost=True)
    journal = IdempotencyJournal(tmp_path / "lost.sqlite3")

    def factory(base_url, key):
        return TMSClient(base_url, key, journal=journal, http_client=http)

    monkeypatch.setattr(eval_router, "TMSClient", factory)
    eval_router._sessions.clear()
    client = TestClient(main.app)
    conversation = client.post("/api/eval/conversations", json={"awb": "AWB1", "tms_api_key": "lost-key"}).json()["conversation_id"]
    client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "reschedule tomorrow morning"})
    response = client.post(f"/api/eval/conversations/{conversation}/messages", json={"text": "confirm"})
    assert response.status_code == 200
    assert sum(1 for method, path, _ in http.calls if method == "POST" and path.endswith("/reattempt")) == 1
