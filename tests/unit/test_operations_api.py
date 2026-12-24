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
    assert "NDR Rescue Operations" in response.text
    assert 'id="conversation" class="chat-log"' in response.text
    assert "Local simulated channel. No WhatsApp or live message is sent." in response.text
    assert "/simulate-turn" in response.text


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
        conversation = store.conversation("ndr-chat-api")
        assert [entry["direction"] for entry in conversation] == ["inbound", "outbound"]
    finally:
        app.dependency_overrides.clear()


def test_simulated_stop_turn_persists_optout_and_sends_no_reply(tmp_path):
    store = WorkflowStore(tmp_path / "api-stop.sqlite3")
    store.ingest_case("ndr-chat-stop", "awb-chat-stop", "en")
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
