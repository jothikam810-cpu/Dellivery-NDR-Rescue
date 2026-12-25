from datetime import datetime, timedelta, timezone
from threading import Event
from backend.app.workflow.scheduler import WorkflowScheduler
from backend.app.workflow.store import WorkflowStore


def test_apscheduler_lifecycle(tmp_path, monkeypatch):
    scheduler = WorkflowScheduler(WorkflowStore(tmp_path / "life.db"))
    ran = Event()
    monkeypatch.setattr(scheduler, "run_once", ran.set)
    try:
        scheduler.start(0.05)
        assert ran.wait(5)
        runner = scheduler._runner
        scheduler.start(0.05)
        assert scheduler._runner is runner
        assert len(runner.get_jobs()) == 1
    finally:
        scheduler.stop()
    assert scheduler._runner is None
    scheduler.stop()


def test_stale_worker_cannot_send_or_retry(tmp_path):
    store = WorkflowStore(tmp_path / "lease.db")
    store.ingest_case("n", "a", "en")
    now = datetime.now(timezone.utc)
    first = store.claim_due_jobs(now=now, lease_seconds=1)[0]
    second = store.claim_due_jobs(now=now + timedelta(seconds=2))[0]
    assert not store.commit_job_message(first.key, "stale", claim_attempt=first.attempts)
    assert store.retry_job(first.key, TimeoutError(), claim_attempt=first.attempts).state == "running"
    assert store.commit_job_message(second.key, "fresh", claim_attempt=second.attempts)
    assert [m["body"] for m in store.conversation("n")] == ["fresh"]
