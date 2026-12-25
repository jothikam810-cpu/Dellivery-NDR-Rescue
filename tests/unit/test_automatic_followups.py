from datetime import datetime, timedelta, timezone
from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.scheduler import WorkflowScheduler


def test_automatic_followups_restart(tmp_path):
    path = tmp_path / "auto.db"
    store = WorkflowStore(path)
    deadline = datetime.now(timezone.utc) + timedelta(minutes=30)
    store.ingest_case("n", "a", outreach_deadline_at=deadline)
    assert store.get_case("n").outreach_deadline_at == deadline.isoformat()
    scheduler = WorkflowScheduler(store, auto_followups=True)
    scheduler.run_once()
    store = WorkflowStore(path)
    scheduler = WorkflowScheduler(store, auto_followups=True)
    scheduler.run_once(now=datetime.now(timezone.utc)+timedelta(minutes=31))
    assert store.get_case("n").reminder_sent
    scheduler.run_once(now=datetime.now(timezone.utc)+timedelta(minutes=61))
    assert store.get_case("n").state == "escalated"
    assert len(store.conversation("n")) == 2


def test_inbound_suppresses_reminder(tmp_path):
    store = WorkflowStore(tmp_path / "reply.db")
    store.ingest_case("n", "a")
    scheduler = WorkflowScheduler(store, auto_followups=True)
    scheduler.run_once()
    scheduler.run_once()
    store.append_message("n", "inbound", "hello")
    scheduler.run_once(now=datetime.now(timezone.utc)+timedelta(hours=2))
    assert not store.get_case("n").reminder_sent
    assert store.get_case("n").state == "open"
