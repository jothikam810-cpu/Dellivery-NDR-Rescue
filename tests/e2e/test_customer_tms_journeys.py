"""Cross-layer customer-to-TMS journeys; synthetic data and no network."""
import socket

import httpx
import pytest
from fastapi.testclient import TestClient

import backend.app.integrations.tms.client as tms
from backend.app.integrations.tms.idempotency import IdempotencyJournal, OperationState
from backend.app.main import app, get_agent, get_store, get_event_journal
from backend.app.workflow.agent import AgentOutput, NdrAgent
from backend.app.workflow.intent import Intent
from backend.app.workflow.store import WorkflowStore

NDR = "ndr-e2e-synthetic"
AWB = "awb-e2e-synthetic"
HEADERS = {"Authorization": "Bearer test-placeholder-ops-token"}
PATH = f"/api/cases/{NDR}"
SHIPMENT = f"/v1/shipments/{AWB}"


class StubProvider:
    def interpret(self, customer_text, context=None):
        return AgentOutput(intent=Intent.UNKNOWN, language="en", confidence=0.4,
                           entities={}, response="Please clarify.")


class SyntheticTms:
    def __init__(self):
        self.calls = []
        self.lose_response = False
        self.mode = "cod"
        self.readback_identity = False
        self.opted_out = False

    def request(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        if method == "GET" and path == SHIPMENT:
            body = {"status": "in_transit", "payment_mode": self.mode,
                    "timeline": [{"at": "fixture-time", "event": "scan", "detail": "synthetic"}]}
            if self.readback_identity:
                body["awb"] = AWB
        elif method == "POST" and path == SHIPMENT + "/payment-mode":
            assert kwargs["json"] == {"mode": "prepaid"}
            assert kwargs["headers"].get("Idempotency-Key")
            if self.lose_response:
                raise httpx.ReadTimeout("synthetic lost response")
            self.mode = "prepaid"
            body = {"accepted": True}
        elif method == "POST" and path == SHIPMENT + "/opt-out":
            assert kwargs["json"] == {}
            assert kwargs["headers"].get("Idempotency-Key")
            self.opted_out = True
            body = {"accepted": True}
        else:
            pytest.fail("Unexpected synthetic TMS route or method")
        return httpx.Response(200, json=body, request=httpx.Request(method, "https://tms.invalid" + path))

    @property
    def posts(self):
        return [call for call in self.calls if call[0] == "POST"]


@pytest.fixture
def journey(monkeypatch, tmp_path):
    # Windows asyncio may use loopback socket pairs internally. Permit only
    # local sockets, never remote destinations; the TMS transport is replaced.
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    def check_address(address):
        if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1"}:
            raise AssertionError("Non-loopback network forbidden during synthetic journey")
    def guarded_connect(sock, address):
        check_address(address)
        return original_connect(sock, address)
    def guarded_connect_ex(sock, address):
        check_address(address)
        return original_connect_ex(sock, address)
    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", guarded_connect_ex)
    monkeypatch.setenv("OPS_API_TOKEN", "test-placeholder-ops-token")
    monkeypatch.setenv("WORKFLOW_SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("TMS_WRITES_ENABLED", "false")
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case(NDR, AWB, "en")
    journal_path = tmp_path / "writes.sqlite3"
    journal = IdempotencyJournal(journal_path)
    transport = SyntheticTms()
    monkeypatch.setattr(tms, "http_client", transport)
    monkeypatch.setattr(tms, "get_idempotency_journal", lambda: journal)
    monkeypatch.setattr(tms.rate_limiter, "acquire", lambda: None)
    monkeypatch.setattr(tms, "backoff", lambda retry_state: 0)
    overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    app.dependency_overrides[get_event_journal] = lambda: IdempotencyJournal(tmp_path / "events.sqlite3")
    try:
        # Avoid starting background application jobs. TestClient dispatches in process.
        yield TestClient(app), store, journal_path, transport
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides)


def turn(client, text):
    response = client.post(PATH + "/simulate-turn", headers=HEADERS, json={"text": text})
    assert response.status_code == 200
    return response.json()


def execute(client, headers=HEADERS):
    return client.post(PATH + "/execute-action", headers=headers, json={"payload": {}})


def confirm_prepaid(client, store, transport, monkeypatch):
    proposed = turn(client, "I want to pay online")
    assert proposed["action"] == "convert_prepaid"
    assert proposed["tms_action_executed"] is False
    assert store.get_case(NDR).action_confirmed is False
    assert not transport.posts
    assert execute(client).status_code == 503  # default write gate
    monkeypatch.setenv("TMS_WRITES_ENABLED", "true")  # fake transport only
    assert execute(client, {}).status_code == 401
    assert execute(client).status_code == 409  # no confirmation yet
    confirmed = turn(client, "Yes, confirm")
    assert confirmed["action_confirmed"] is True
    assert confirmed["tms_action_executed"] is False
    assert not transport.posts
    assert WorkflowStore(store.database_path).get_case(NDR).action_confirmed is True


def journal_state(journal_path, call):
    method, path, kwargs = call
    key = kwargs["headers"]["Idempotency-Key"]
    reservation = IdempotencyJournal(journal_path).reserve(
        key, {"method": method, "path": path, "body": kwargs["json"]}
    )
    assert reservation.created is False
    return reservation.state



def test_prepaid_customer_confirmation_real_dispatch_and_readback(journey, monkeypatch):
    client, store, journal_path, transport = journey
    confirm_prepaid(client, store, transport, monkeypatch)
    pending_id = store.get_case(NDR).pending_action_id
    result = execute(client)
    assert result.status_code == 200
    assert result.json()["outcome"] == "tms_write_accepted_unverified"
    assert result.json()["action_verified"] is False
    assert result.json()["delivery_verified"] is False
    assert result.json()["escalated"] is True
    assert len(transport.posts) == 1
    assert journal_state(journal_path, transport.posts[0]) is OperationState.SUCCEEDED
    assert store.get_action_dispatch(pending_id)["status"] == "accepted_unverified"
    assert execute(client).status_code == 409
    assert len(transport.posts) == 1
    transport.readback_identity = True
    reconciled = client.post(
        PATH + "/reconcile-action",
        headers=HEADERS
    )
    assert reconciled.status_code == 200
    assert reconciled.json()["outcome"] == "tms_state_verified"
    assert reconciled.json()["action_verified"] is True
    assert reconciled.json()["delivery_verified"] is False
    assert store.get_action_dispatch(pending_id)["status"] == "verified"
    assert len(transport.posts) == 1

def test_stop_real_dispatch_and_persistent_suppression(journey, monkeypatch):
    client, store, journal_path, transport = journey
    stop = turn(client, "STOP")
    assert stop["action"] == "opt_out"
    assert stop["response"] is None
    assert stop["tms_action_executed"] is False
    assert store.get_case(NDR).opted_out is True
    assert not transport.posts
    assert execute(client).status_code == 503
    monkeypatch.setenv("TMS_WRITES_ENABLED", "true")
    result = execute(client)
    assert result.status_code == 200
    assert result.json()["delivery_verified"] is False
    assert transport.opted_out is True
    assert len(transport.posts) == 1
    assert journal_state(journal_path, transport.posts[0]) is OperationState.SUCCEEDED
    assert WorkflowStore(store.database_path).get_case(NDR).opted_out is True
    assert execute(client).status_code == 409
    outbound = sum(m["direction"] == "outbound" for m in store.conversation(NDR))
    assert turn(client, "Please deliver tomorrow")["response"] is None
    assert sum(m["direction"] == "outbound" for m in store.conversation(NDR)) == outbound
    assert len(transport.posts) == 1


def test_uncertain_write_reads_back_escalates_and_preserves_same_key(journey, monkeypatch):
    client, store, journal_path, transport = journey
    confirm_prepaid(client, store, transport, monkeypatch)
    transport.lose_response = True
    result = execute(client)
    assert result.status_code == 200
    assert result.json()["outcome"] == "uncertain"
    assert result.json()["escalated"] is True
    assert result.json()["delivery_verified"] is False
    assert transport.posts
    keys = {c[2]["headers"]["Idempotency-Key"] for c in transport.posts}
    assert len(keys) == 1
    assert any(c[0] == "GET" and c[1] == SHIPMENT for c in transport.calls)
    assert journal_state(journal_path, transport.posts[0]) is OperationState.UNCERTAIN
    assert WorkflowStore(store.database_path).get_case(NDR).state == "escalated"
    assert any(x["action"] == "tms_action_convert_prepaid_uncertain" for x in store.audit_entries(NDR))
    assert transport.mode == "cod"
    count = len(transport.posts)
    # Reattempting an uncertain action must never dispatch another write.
    execute(client)
    assert len(transport.posts) == count
