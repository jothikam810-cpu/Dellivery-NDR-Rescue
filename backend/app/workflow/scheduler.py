"""Persistent SLA/action runner with a simulated local messaging channel."""

from __future__ import annotations

from datetime import datetime, timezone
import threading
from apscheduler.schedulers.background import BackgroundScheduler

from backend.app.workflow.intent import Intent, IntentResult
from backend.app.workflow.replies import draft_reply
from backend.app.workflow.store import ScheduledJob, WorkflowStore


class SimulatedMessagingChannel:
    """Local-only channel that records outbound drafts in the conversation."""

    def __init__(self, store: WorkflowStore):
        self.store = store

    def deliver(self, job: ScheduledJob, text: str, language: str) -> bool:
        return self.store.commit_job_message(job.key, text, language, claim_attempt=job.attempts)

    def receive(self, ndr_id: str, text: str, language: str) -> int:
        return self.store.append_message(ndr_id, "inbound", text, language)


class WorkflowScheduler:
    """Restart-safe, lease-based scheduler; no external messaging is performed."""

    def __init__(self, store: WorkflowStore, *, auto_followups: bool = False, reminder_minutes: float = 30, escalation_minutes: float = 30):
        self.store = store
        self.auto_followups = auto_followups
        self.reminder_minutes = reminder_minutes
        self.escalation_minutes = escalation_minutes
        self.channel = SimulatedMessagingChannel(store)
        self._lifecycle_lock = threading.Lock()
        self._runner: BackgroundScheduler | None = None

    def schedule_outreach(self, ndr_id: str, *, due_at: datetime | None = None) -> ScheduledJob:
        existing = next(
            (job for job in self.store.list_jobs(ndr_id) if job.key == f"outreach:{ndr_id}"),
            None,
        )
        if existing is not None:
            return existing
        return self.store.schedule_job(
            f"outreach:{ndr_id}", ndr_id, "outreach", due_at or datetime.now(timezone.utc)
        )

    def schedule_reminder(self, ndr_id: str, *, due_at: datetime) -> ScheduledJob:
        return self.store.schedule_job(f"reminder:{ndr_id}", ndr_id, "reminder", due_at)

    def schedule_escalation(self, ndr_id: str, *, due_at: datetime) -> ScheduledJob:
        return self.store.schedule_job(f"escalate:{ndr_id}", ndr_id, "escalate", due_at)

    def run_once(self, *, now: datetime | None = None, limit: int = 50) -> int:
        if self.auto_followups:
            self.store.reconcile_followups(self.reminder_minutes, self.escalation_minutes)
        jobs = self.store.claim_due_jobs(now=now, limit=limit)
        completed = 0
        for job in jobs:
            try:
                if job.kind == "escalate":
                    if not self.store.complete_escalation(job):
                        self.store.retry_job(job.key, RuntimeError("Reminder has not been delivered or claim expired"), claim_attempt=job.attempts)
                        continue
                else:
                    case = self.store.get_case(job.ndr_id)
                    if case is None:
                        self.store.finish_job(job.key)
                        continue
                    intent = IntentResult(Intent.UNKNOWN, case.language or "en", 0.0, False)
                    draft = draft_reply(intent, case.brand)
                    text = draft.text or ""
                    if job.kind == "reminder":
                        prefix = {
                            "en": "Reminder: ",
                            "hi": "अनुस्मारक: ",
                            "hinglish": "Reminder: ",
                            "ta": "நினைவூட்டல்: ",
                        }.get(case.language or "en", "Reminder: ")
                        text = prefix + text
                    self.channel.deliver(job, text, case.language or "en")
                completed += 1
            except Exception as error:
                self.store.retry_job(job.key, error, claim_attempt=job.attempts)
        return completed

    def start(self, poll_seconds: float = 1.0) -> None:
        if poll_seconds <= 0:
            raise ValueError("Poll interval must be positive")
        with self._lifecycle_lock:
            if self._runner is not None:
                return
            runner = BackgroundScheduler(timezone=timezone.utc)
            runner.add_job(self.run_once, "interval", seconds=poll_seconds,
                           id="persistent-workflow-queue", max_instances=1,
                           coalesce=True, misfire_grace_time=30,
                           next_run_time=datetime.now(timezone.utc))
            runner.start()
            self._runner = runner

    def stop(self, timeout: float = 5.0) -> None:
        # APScheduler 3 shutdown waits for active work; timeout is retained for API compatibility.
        with self._lifecycle_lock:
            if self._runner is not None:
                self._runner.shutdown(wait=True)
                self._runner = None
