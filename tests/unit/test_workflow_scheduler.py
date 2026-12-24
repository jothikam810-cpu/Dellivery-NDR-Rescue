from datetime import datetime, timedelta, timezone

import pytest

from backend.app.workflow.scheduler import WorkflowScheduler
from backend.app.workflow.store import WorkflowStore


def test_new_case_has_persistent_immediate_outreach_and_sends_once(tmp_path):
    path = tmp_path / "scheduler.sqlite3"
    store = WorkflowStore(path)
    store.ingest_case("ndr-schedule", "awb-schedule", "en")
    jobs = store.list_jobs("ndr-schedule")
    assert [(job.kind, job.state) for job in jobs] == [("outreach", "pending")]

    scheduler = WorkflowScheduler(WorkflowStore(path))
    assert scheduler.run_once() == 1
    assert scheduler.run_once() == 0
    messages = store.conversation("ndr-schedule")
    assert len(messages) == 1
    assert messages[0]["direction"] == "outbound"


def test_schedule_outreach_reuses_atomic_ingestion_job(tmp_path):
    store = WorkflowStore(tmp_path / "scheduler.sqlite3")
    store.ingest_case("ndr-repeat", "awb-repeat", "en")

    first = WorkflowScheduler(store).schedule_outreach("ndr-repeat")
    second = WorkflowScheduler(store).schedule_outreach("ndr-repeat")

    assert first.key == second.key == "outreach:ndr-repeat"
    assert len(store.list_jobs("ndr-repeat")) == 1


def test_reminder_and_escalation_are_persistent_due_actions(tmp_path):
    store = WorkflowStore(tmp_path / "scheduler.sqlite3")
    store.ingest_case("ndr-actions", "awb-actions", "ta")
    scheduler = WorkflowScheduler(store)
    scheduler.run_once()
    due = datetime.now(timezone.utc) - timedelta(seconds=1)
    scheduler.schedule_reminder("ndr-actions", due_at=due)
    scheduler.schedule_escalation("ndr-actions", due_at=due)

    assert scheduler.run_once() == 2
    case = store.get_case("ndr-actions")
    assert case.reminder_sent is True
    assert case.state == "escalated"
    assert store.conversation("ndr-actions")[-1]["body"].startswith("நினைவூட்டல்:")


def test_opt_out_before_due_suppresses_scheduled_outreach(tmp_path):
    store = WorkflowStore(tmp_path / "scheduler.sqlite3")
    store.ingest_case("ndr-opt", "awb-opt")
    store.set_opt_out("ndr-opt")

    assert WorkflowScheduler(store).run_once() == 1
    assert store.conversation("ndr-opt") == []
    assert store.list_jobs("ndr-opt")[0].state == "completed"


def test_claim_lease_recovers_after_restart_and_prevents_early_claim(tmp_path):
    path = tmp_path / "scheduler.sqlite3"
    store = WorkflowStore(path)
    store.ingest_case("ndr-lease", "awb-lease")
    start = datetime.now(timezone.utc)
    claimed = store.claim_due_jobs(now=start, lease_seconds=30)
    assert len(claimed) == 1
    assert WorkflowStore(path).claim_due_jobs(now=start + timedelta(seconds=20)) == []
    recovered = WorkflowStore(path).claim_due_jobs(now=start + timedelta(seconds=31))
    assert len(recovered) == 1
    assert recovered[0].attempts == 2


def test_job_keys_cannot_be_reused_for_different_actions(tmp_path):
    store = WorkflowStore(tmp_path / "scheduler.sqlite3")
    store.ingest_case("ndr-key", "awb-key")
    due = datetime.now(timezone.utc)

    with pytest.raises(ValueError, match="different scheduled action"):
        store.schedule_job("outreach:ndr-key", "ndr-key", "reminder", due)
