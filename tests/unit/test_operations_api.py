import pytest
from fastapi.testclient import TestClient

from backend.app.main import app, get_agent, get_event_journal, get_store
from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.workflow.agent import AgentOutput, NdrAgent
from backend.app.workflow.intent import Intent
from backend.app.workflow.store import WorkflowStore


def test_operations_api_auth_case_list_history_metrics_and_takeover(tmp_path):
    store = WorkflowStore(tmp_path / "api-workflow.sqlite3")
    store.ingest_case("ndr-api-fixture", "awb-api-fixture", "en")
    store.append_message("ndr-api-fixture", "inbound", "synthetic customer text", "en")
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}

    try:
        assert client.get("/healthz").json() == {"status": "ok"}
        assert client.get("/api/cases").status_code == 401
        cases = client.get("/api/cases?state=open", headers=headers)
        assert cases.status_code == 200
        assert cases.json()[0]["ndr_id"] == "ndr-api-fixture"

        store.ingest_case("ndr-other-brand", "awb-other-brand", "ta", brand="Plum", reason_code="ADDRESS_ISSUE")
        filtered = client.get(
            "/api/cases?brand=Plum&reason_code=ADDRESS_ISSUE&language=ta&limit=1",
            headers=headers,
        )
        assert filtered.status_code == 200
        assert [case["ndr_id"] for case in filtered.json()] == ["ndr-other-brand"]
        page = client.get("/api/cases?limit=1&offset=1", headers=headers)
        assert page.status_code == 200
        assert len(page.json()) == 1
        assert page.json()[0]["ndr_id"] != cases.json()[0]["ndr_id"]
        assert client.get("/api/cases?limit=501", headers=headers).status_code == 422

        detail = client.get("/api/cases/ndr-api-fixture", headers=headers)
        assert detail.json()["conversation"][0]["direction"] == "inbound"

        metrics = client.get("/api/metrics", headers=headers).json()
        assert metrics["case_count"] == 2
        assert metrics["open"] == 2
        assert metrics["rescued"] is None
        assert metrics["pending_jobs"] == 2
        assert client.get("/api/jobs", headers=headers).json()[0]["kind"] == "outreach"

        takeover = client.post("/api/cases/ndr-api-fixture/takeover", headers=headers)
        assert takeover.status_code == 200
        assert takeover.json()["human_takeover"] is True
        release = client.post("/api/cases/ndr-api-fixture/release", headers=headers)
        assert release.json()["human_takeover"] is False
    finally:
        app.dependency_overrides.clear()


def test_operations_api_rejects_invalid_filter_and_missing_case(tmp_path):
    store = WorkflowStore(tmp_path / "api-workflow.sqlite3")
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        assert client.get("/api/cases?state=invalid", headers=headers).status_code == 422
        assert client.get("/api/cases/missing", headers=headers).status_code == 404
        assert client.post("/api/cases/missing/takeover", headers=headers).status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_dashboard_is_served_locally():
    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert '<div id="root"></div>' in response.text
    assert "/ui/assets/" in response.text

class StubProvider:
    def interpret(self, customer_text, context=None):
        return AgentOutput(
            intent=Intent.UNKNOWN,
            language="en",
            confidence=0.4,
            entities={},
            response="Please clarify.",
        )


def test_simulated_customer_turn_uses_agent_and_persists_reply(tmp_path):
    store = WorkflowStore(tmp_path / "api-chat.sqlite3")
    store.ingest_case("ndr-chat-api", "awb-chat-api", "en")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        response = client.post(
            "/api/cases/ndr-chat-api/simulate-turn",
            headers=headers,
            json={"text": "Please deliver tomorrow"},
        )
        assert response.status_code == 200
        assert response.json()["channel"] == "simulated"
        assert response.json()["tms_action_executed"] is False
        assert response.json()["action"] == "schedule_reattempt"
        assert store.get_case("ndr-chat-api").pending_action == "schedule_reattempt"
        assert store.get_case("ndr-chat-api").action_confirmed is False
        conversation = store.conversation("ndr-chat-api")
        assert [entry["direction"] for entry in conversation] == ["inbound", "outbound"]

        incomplete = client.post("/api/cases/ndr-chat-api/simulate-turn", headers=headers, json={"text":"Yes"})
        assert incomplete.json()["action_confirmed"] is False
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo
        day = datetime.now(ZoneInfo("Asia/Kolkata")).date()
        if day.weekday() == 6: day += timedelta(days=1)
        proposed = client.post("/api/cases/ndr-chat-api/simulate-turn", headers=headers, json={"text":f"{day} morning"})
        assert str(day) in proposed.json()["response"]
        confirmed = client.post(
            "/api/cases/ndr-chat-api/simulate-turn",
            headers=headers,
            json={"text": "Yes, confirm"},
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["action"] == "schedule_reattempt"
        assert confirmed.json()["action_confirmed"] is True
        assert confirmed.json()["tms_action_executed"] is False
        assert store.get_case("ndr-chat-api").action_confirmed is True
        assert WorkflowStore(store.database_path).get_case("ndr-chat-api").action_confirmed is True
    finally:
        app.dependency_overrides.clear()


def test_confirmed_tms_action_requires_write_gate_and_is_operator_authorized(monkeypatch, tmp_path):
    store = WorkflowStore(tmp_path / "confirmed-action.sqlite3")
    store.ingest_case("ndr-confirmed", "awb-confirmed", "en")
    store.set_pending_action("ndr-confirmed", "convert_prepaid")
    store.confirm_pending_action("ndr-confirmed")
    calls = []
    monkeypatch.setattr("backend.app.main.execute_tms_action",
                        lambda *args: calls.append(args))
    monkeypatch.setattr("backend.app.integrations.tms.client.get_shipment",
                        lambda awb: {"awb": awb, "payment_mode": "prepaid"})
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    monkeypatch.delenv("TMS_WRITES_ENABLED", raising=False)
    try:
        disabled = client.post(
            "/api/cases/ndr-confirmed/execute-action", headers=headers, json={"payload": {}}
        )
        assert disabled.status_code == 503
        assert calls == []

        monkeypatch.setenv("TMS_WRITES_ENABLED", "true")
        result = client.post(
            "/api/cases/ndr-confirmed/execute-action", headers=headers, json={"payload": {}}
        )
        assert result.status_code == 200
        assert result.json()["outcome"] == "tms_state_verified"
        assert result.json()["action_verified"] is True
        assert result.json()["delivery_verified"] is False
        assert calls[0][0:3] == ("convert_prepaid", "awb-confirmed", {})
        assert store.get_case("ndr-confirmed").state == "resolved"
        assert store.audit_entries("ndr-confirmed")[-1]["action"] == "tms_action_convert_prepaid_verified"
        duplicate = client.post(
            "/api/cases/ndr-confirmed/execute-action", headers=headers, json={"payload": {}}
        )
        assert duplicate.status_code == 409
        assert len(calls) == 1
    finally:
        app.dependency_overrides.clear()


def test_uncertain_tms_action_is_escalated_without_assuming_success(monkeypatch, tmp_path):
    store = WorkflowStore(tmp_path / "uncertain-action.sqlite3")
    store.ingest_case("ndr-uncertain", "awb-uncertain", "en")
    store.set_pending_action("ndr-uncertain", "convert_prepaid")
    store.confirm_pending_action("ndr-uncertain")

    def uncertain(*_):
        error = RuntimeError("mock lost response")
        error.escalation_required = True
        raise error

    monkeypatch.setattr("backend.app.main.execute_tms_action", uncertain)
    monkeypatch.setenv("TMS_WRITES_ENABLED", "true")
    app.dependency_overrides[get_store] = lambda: store
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        result = client.post(
            "/api/cases/ndr-uncertain/execute-action", headers=headers, json={"payload": {}}
        )
        assert result.status_code == 200
        assert result.json()["outcome"] == "uncertain"
        assert result.json()["delivery_verified"] is False
        case = store.get_case("ndr-uncertain")
        assert case.state == "escalated"
        assert case.pending_action == "convert_prepaid"
        assert case.action_confirmed is True
        assert store.audit_entries("ndr-uncertain")[-1]["action"] == "tms_action_convert_prepaid_uncertain"
    finally:
        app.dependency_overrides.clear()


def test_simulated_stop_turn_persists_optout_and_sends_no_reply(tmp_path):
    store = WorkflowStore(tmp_path / "api-stop.sqlite3")
    store.ingest_case("ndr-chat-stop", "awb-chat-stop", "en")
    store.set_pending_action("ndr-chat-stop", "convert_prepaid")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        result = client.post(
            "/api/cases/ndr-chat-stop/simulate-turn",
            headers=headers,
            json={"text": "STOP"},
        ).json()
        assert result["intent"] == "stop"
        assert result["response"] is None
        assert store.get_case("ndr-chat-stop").opted_out is True
        assert store.get_case("ndr-chat-stop").pending_action == "opt_out"
        assert store.get_case("ndr-chat-stop").action_confirmed is True
        assert [entry["direction"] for entry in store.conversation("ndr-chat-stop")] == ["inbound"]
    finally:
        app.dependency_overrides.clear()


def test_abusive_customer_gets_one_polite_close_then_case_resolves(tmp_path):
    store = WorkflowStore(tmp_path / "api-abuse.sqlite3")
    store.ingest_case("ndr-abuse", "awb-abuse", "hi")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        result = client.post(
            "/api/cases/ndr-abuse/simulate-turn", headers=headers,
            json={"text": "तुम बेवकूफ हो"},
        ).json()
        assert result["action"] == "close_politely"
        assert store.get_case("ndr-abuse").state == "resolved"
        conversation = store.conversation("ndr-abuse")
        assert [entry["direction"] for entry in conversation] == ["inbound", "outbound"]
        assert "बातचीत समाप्त" in conversation[-1]["body"]
    finally:
        app.dependency_overrides.clear()


def test_human_takeover_suppresses_automated_close_reply(tmp_path):
    store = WorkflowStore(tmp_path / "api-abuse-takeover.sqlite3")
    store.ingest_case("ndr-abuse-human", "awb-abuse-human", "en")
    store.set_human_takeover("ndr-abuse-human", True)
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        client.post(
            "/api/cases/ndr-abuse-human/simulate-turn", headers=headers,
            json={"text": "You are an idiot"},
        )
        assert store.get_case("ndr-abuse-human").state == "open"
        assert [entry["direction"] for entry in store.conversation("ndr-abuse-human")] == ["inbound"]
    finally:
        app.dependency_overrides.clear()


def test_read_only_tms_sync_creates_cases_and_deduplicates(monkeypatch, tmp_path):
    import json
    from pathlib import Path
    import backend.app.integrations.tms.pagination as pagination

    monkeypatch.setenv("TMS_SOURCE_MODE", "live")
    monkeypatch.setenv("TMS_BASE_URL", "https://tms.example.invalid")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-test-api-key")
    store = WorkflowStore(tmp_path / "api-sync.sqlite3")
    journal = IdempotencyJournal(tmp_path / "api-sync-events.sqlite3")
    fixture = json.loads((Path(__file__).parents[1] / "fixtures" / "tms_ndr_event.json").read_text())
    monkeypatch.setattr(pagination, "get_all_ndr_events", lambda per_page: [fixture])
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_event_journal] = lambda: journal
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        first = client.post("/api/sync", headers=headers).json()
        second = client.post("/api/sync", headers=headers).json()
        assert first == {"fetched": 1, "created": 1, "duplicates": 0}
        assert second == {"fetched": 1, "created": 0, "duplicates": 1}
        assert store.get_case("ndr-fixture-001") is not None
    finally:
        app.dependency_overrides.clear()


def test_mock_tms_sync_populates_cases_metrics_and_jobs_idempotently(monkeypatch, tmp_path):
    monkeypatch.setenv("OPS_API_TOKEN", "test-placeholder-ops-token")
    monkeypatch.setenv("TMS_SOURCE_MODE", "mock")
    store = WorkflowStore(tmp_path / "mock-sync.sqlite3")
    journal = IdempotencyJournal(tmp_path / "mock-sync-events.sqlite3")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_event_journal] = lambda: journal
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        assert client.post("/api/sync").status_code == 401
        first = client.post("/api/sync", headers=headers)
        assert first.status_code == 200
        assert first.json() == {"fetched": 5, "created": 5, "duplicates": 0}
        assert len(client.get("/api/cases", headers=headers).json()) == 5
        assert len(client.get("/api/jobs", headers=headers).json()) == 5
        metrics = client.get("/api/metrics", headers=headers).json()
        assert metrics["case_count"] == 5
        assert metrics["pending_jobs"] == 5
        assert metrics["source_mode"] == "mock"
        assert store.get_case("mock-ndr-1002").brand == "Blue Oak"
        assert store.get_case("mock-ndr-1002").language == "hi"

        second = client.post("/api/sync", headers=headers)
        assert second.status_code == 200
        assert second.json() == {"fetched": 5, "created": 0, "duplicates": 5}
        assert len(WorkflowStore(store.database_path).list_cases()) == 5
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("failure", "status_code", "error_code"),
    [
        ("http", 502, "tms_upstream_http_error"),
        ("timeout", 503, "tms_timeout"),
    ],
)
def test_live_tms_sync_returns_structured_upstream_errors(
    monkeypatch, tmp_path, failure, status_code, error_code
):
    import httpx
    import backend.app.integrations.tms.pagination as pagination

    monkeypatch.setenv("OPS_API_TOKEN", "test-placeholder-ops-token")
    monkeypatch.setenv("TMS_SOURCE_MODE", "live")
    monkeypatch.setenv("TMS_BASE_URL", "https://tms.example.invalid/")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-test-api-key")
    store = WorkflowStore(tmp_path / f"live-sync-{failure}.sqlite3")
    app.dependency_overrides[get_store] = lambda: store
    if failure == "http":
        upstream = httpx.Response(
            503,
            request=httpx.Request("GET", "https://tms.example.invalid/v1/ndr"),
        )
        error = httpx.HTTPStatusError(
            "upstream unavailable", request=upstream.request, response=upstream
        )
    else:
        error = httpx.ReadTimeout("synthetic timeout")
    def fail_sync(per_page):
        raise error

    monkeypatch.setattr(pagination, "get_all_ndr_events", fail_sync)
    client = TestClient(app)
    try:
        response = client.post(
            "/api/sync",
            headers={"Authorization": "Bearer test-placeholder-ops-token"},
        )
        assert response.status_code == status_code
        assert response.json()["detail"]["code"] == error_code
        if failure == "http":
            assert response.json()["detail"]["upstream_status"] == 503
            assert response.json()["detail"]["reason"] == "Service Unavailable"
        else:
            assert response.json()["detail"]["reason"] == "ReadTimeout"
    finally:
        app.dependency_overrides.clear()


def test_live_tms_sync_rejects_invalid_runtime_configuration(monkeypatch, tmp_path):
    monkeypatch.setenv("OPS_API_TOKEN", "test-placeholder-ops-token")
    monkeypatch.setenv("TMS_SOURCE_MODE", "live")
    monkeypatch.setenv("TMS_BASE_URL", "ftp://tms.example.invalid")
    monkeypatch.setenv("TMS_API_KEY", "synthetic-test-api-key")
    app.dependency_overrides[get_store] = lambda: WorkflowStore(tmp_path / "bad-config.sqlite3")
    client = TestClient(app)
    try:
        response = client.post(
            "/api/sync",
            headers={"Authorization": "Bearer test-placeholder-ops-token"},
        )
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "invalid_tms_configuration"
        assert "http or https" in response.json()["detail"]["message"]
    finally:
        app.dependency_overrides.clear()


def test_customer_language_switch_is_persisted(tmp_path):
    store = WorkflowStore(tmp_path / "language-switch.sqlite3")
    store.ingest_case("ndr-language", "awb-language", "en")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        response = client.post(
            "/api/cases/ndr-language/simulate-turn",
            headers=headers,
            json={"text": "\u0915\u0932"},
        )
        assert response.status_code == 200
        assert store.get_case("ndr-language").language == "hi"
        assert WorkflowStore(store.database_path).get_case(
            "ndr-language"
        ).language == "hi"
        response = client.post(
            "/api/cases/ndr-language/simulate-turn",
            headers=headers,
            json={"text": "Please help with delivery"},
        )
        assert response.status_code == 200
        assert store.get_case("ndr-language").language == "en"
    finally:
        app.dependency_overrides.clear()
def test_closed_case_suppresses_further_ai_processing(tmp_path):
    store = WorkflowStore(tmp_path / "closed-case.sqlite3")
    store.ingest_case("ndr-closed", "awb-closed", "en")
    store.set_state("ndr-closed", "resolved")
    class ForbiddenAgent:
        def interpret(self, *args, **kwargs):
            raise AssertionError("AI must not process closed cases")
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_agent] = lambda: ForbiddenAgent()
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}
    try:
        response = client.post(
            "/api/cases/ndr-closed/simulate-turn",
            headers=headers,
            json={"text": "Please deliver tomorrow"},
        )
        assert response.status_code == 200
        assert response.json()["response"] is None
        assert response.json()["action"] == "no_action"
        assert store.get_case("ndr-closed").state == "resolved"
        assert not any(
            message["direction"] == "outbound"
            for message in store.conversation("ndr-closed")
        )
    finally:
        app.dependency_overrides.clear()
