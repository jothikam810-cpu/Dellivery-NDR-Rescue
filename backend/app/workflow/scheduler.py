"""Persistent SLA/action runner with a simulated local messaging channel."""

from __future__ import annotations

from datetime import datetime, timezone
import threading

from backend.app.workflow.intent import Intent, IntentResult
from backend.app.workflow.replies import draft_reply
from backend.app.workflow.store import ScheduledJob, WorkflowStore


class SimulatedMessagingChannel:
    """Local-only channel that records outbound drafts in the conversation."""

    def __init__(self, store: WorkflowStore):
        self.store = store

    def deliver(self, job: ScheduledJob, text: str, language: str) -> bool:
        return self.store.commit_job_message(job.key, text, language)

    def receive(self, ndr_id: str, text: str, language: str) -> int:
        return self.store.append_message(ndr_id, "inbound", text, language)


class WorkflowScheduler:
    """Restart-safe, lease-based scheduler; no external messaging is performed."""

    def __init__(self, store: WorkflowStore):
        self.store = store
        self.channel = SimulatedMessagingChannel(store)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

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
        jobs = self.store.claim_due_jobs(now=now, limit=limit)
        completed = 0
        for job in jobs:
            try:
                if job.kind == "escalate":
                    case = self.store.get_case(job.ndr_id)
                    if case and not case.opted_out and not case.human_takeover and case.state == "open" and not case.reminder_sent:
                        self.store.retry_job(job.key, RuntimeError("Reminder has not been delivered"))
                        continue
                    if case and not case.opted_out and not case.human_takeover and case.state == "open":
                        self.store.set_state(job.ndr_id, "escalated")
                    self.store.finish_job(job.key)
                else:
                    case = self.store.get_case(job.ndr_id)
                    if case is None:
                        self.store.finish_job(job.key)
                        continue
                    intent = IntentResult(Intent.UNKNOWN, case.language or "en", 0.0, False)
                    draft = draft_reply(intent)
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
                self.store.retry_job(job.key, error)
        return completed

    def start(self, poll_seconds: float = 1.0) -> None:
        if poll_seconds <= 0:
            raise ValueError("Poll interval must be positive")
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run_loop,
            args=(poll_seconds,),
            name="ndr-workflow-scheduler",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)

    def _run_loop(self, poll_seconds: float) -> None:
        while not self._stop.is_set():
            self.run_once()
            self._stop.wait(poll_seconds)
