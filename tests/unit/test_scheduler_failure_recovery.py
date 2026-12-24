
from datetime import datetime, timezone, timedelta
import pytest
from backend.app.workflow.store import WorkflowStore
@pytest.mark.parametrize("kind", ["outreach", "reminder"])
def test_terminal_delivery_failure_escalates(tmp_path, kind):
    store = WorkflowStore(tmp_path / "failure.sqlite3")
    store.ingest_case("ndr-fail", "awb-fail", "en")
    now = datetime.now(timezone.utc) + timedelta(minutes=1)
    if kind == "outreach":
        job = next(
            j for j in store.claim_due_jobs(now=now)
            if j.kind == "outreach"
        )
        key = job.key
    else:
        key = "reminder-failure"
        store.schedule_job(key, "ndr-fail", kind, now)
        store.claim_due_jobs(now=now)
    failed = store.retry_job(
        key, TimeoutError("private error"), max_attempts=1
    )
    assert failed.state == "failed"
    case = store.get_case("ndr-fail")
    assert case.state == "escalated"
    assert not case.reminder_sent
def test_retryable_failure_keeps_case_open(tmp_path):
    store = WorkflowStore(tmp_path / "retry.sqlite3")
    store.ingest_case("ndr-retry", "awb-retry", "en")
    now = datetime.now(timezone.utc) + timedelta(minutes=1)
    job = store.claim_due_jobs(now=now)[0]
    retried = store.retry_job(
        job.key, TimeoutError(), max_attempts=5
    )
    assert retried.state == "pending"
    assert store.get_case("ndr-retry").state == "open"
def test_completed_job_cannot_be_reopened_by_retry(tmp_path):
    store = WorkflowStore(tmp_path / "completed.sqlite3")
    store.ingest_case("ndr-done", "awb-done", "en")
    now = datetime.now(timezone.utc) + timedelta(minutes=1)
    job = store.claim_due_jobs(now=now)[0]
    store.commit_job_message(job.key, "Delivery update", "en")
    result = store.retry_job(
        job.key, TimeoutError(), max_attempts=1
    )
    assert result.state == "completed"
    assert store.get_case("ndr-done").state == "open"
