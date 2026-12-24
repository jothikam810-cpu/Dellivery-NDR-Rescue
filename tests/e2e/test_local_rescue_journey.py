import json
from pathlib import Path

from fastapi.testclient import TestClient

import backend.app.integrations.tms.pagination as pagination
from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.main import app, get_agent, get_event_journal, get_store
from backend.app.workflow.agent import AgentOutput, NdrAgent
from backend.app.workflow.intent import Intent
from backend.app.workflow.scheduler import WorkflowScheduler
from backend.app.workflow.store import WorkflowStore


class StubProvider:
    def interpret(self, customer_text, context=None):
        return AgentOutput(
            intent=Intent.UNKNOWN,
            language="en",
            confidence=0.4,
            entities={},
            response="Please clarify.",
        )


def test_end_to_end_local_simulated_rescue_journey(monkeypatch, tmp_path):
    fixture = json.loads(
        (Path(__file__).parents[1] / "fixtures" / "tms_ndr_event.json").read_text()
    )
    store = WorkflowStore(tmp_path / "journey.sqlite3")
    journal = IdempotencyJournal(tmp_path / "journey-events.sqlite3")
    monkeypatch.setattr(pagination, "get_all_ndr_events", lambda per_page: [fixture])
    app.dependency_overrides[get_store] = lambda: store
    app.dependency_overrides[get_event_journal] = lambda: journal
    app.dependency_overrides[get_agent] = lambda: NdrAgent(StubProvider())
    client = TestClient(app)
    headers = {"Authorization": "Bearer test-placeholder-ops-token"}

    try:
        from datetime import datetime, timezone
        before_sync = datetime.now(timezone.utc)
        synced = client.post("/api/sync", headers=headers).json()
        after_sync = datetime.now(timezone.utc)
        assert synced == {"fetched": 1, "created": 1, "duplicates": 0}
        jobs = store.list_jobs("ndr-fixture-001")
        assert len(jobs) == 1
        due = datetime.fromisoformat(jobs[0].due_at)
        assert before_sync <= due <= after_sync
        assert WorkflowScheduler(store).run_once() == 1

        turn = client.post(
            "/api/cases/ndr-fixture-001/simulate-turn",
            headers=headers,
            json={"text": "Please deliver tomorrow"},
        ).json()
        assert turn["action"] == "schedule_reattempt"
        assert turn["requires_confirmation"] is True
        assert turn["tms_action_executed"] is False

        detail = client.get("/api/cases/ndr-fixture-001", headers=headers).json()
        assert [message["direction"] for message in detail["conversation"]] == [
            "outbound",
            "inbound",
            "outbound",
        ]
        metrics = client.get("/api/metrics", headers=headers).json()
        assert metrics["case_count"] == 1
        assert metrics["rescued"] is None
    finally:
        app.dependency_overrides.clear()
