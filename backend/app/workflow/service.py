"""Application services joining validated NDRs to persistent local cases."""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.app.integrations.tms.events import ingest_ndr_event
from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.integrations.tms.schemas import NdrEvent
from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.replies import draft_reply
from backend.app.workflow.intent import Intent, IntentResult
from backend.app.workflow.replies import draft_reply
from backend.app.workflow.intent import Intent, IntentResult


def brand_escalation_reply(language: str, brand: str | None = None) -> str:
    """Build the escalation/reminder reply through the live brand-aware reply path."""
    draft = draft_reply(IntentResult(Intent.HUMAN, language or "en", 1.0, False), brand)
    return draft.text or ""


def outreach_deadline(attempted_at: str | None) -> datetime | None:
    """Compute the brief's 30-minute contact deadline from a supplied attempt time."""
    if attempted_at is None:
        return None
    value = datetime.fromisoformat(attempted_at.replace("Z", "+00:00"))
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
    return value + timedelta(minutes=30)


def ingest_tms_record(
    record: dict,
    *,
    store: WorkflowStore,
    journal: IdempotencyJournal,
) -> bool:
    """Validate an observed NDR and persist only workflow identifiers/language."""
    event = NdrEvent.model_validate(record)

    def create_case(validated_record: dict):
        preferred = event.customer.preferred_language if event.customer else None
        if preferred not in {"en", "hi", "hinglish", "ta"}:
            preferred = None
        outreach_language = preferred or "en"
        store.ingest_case(
            event.ndr_id, event.awb, preferred,
            brand=event.brand, reason_code=event.reason_code,
            outreach_due_at=None,
            outreach_deadline_at=outreach_deadline(event.attempted_at),
        )
        draft = draft_reply(IntentResult(Intent.UNKNOWN, outreach_language, 1.0, False))
        if draft.text:
            store.record_initial_outreach(event.ndr_id, draft.text, outreach_language)

    result = ingest_ndr_event(
        event.ndr_id,
        event.model_dump(mode="json"),
        create_case,
        journal=journal,
    )
    return not result.duplicate


def sync_ndr_records(
    fetch_all,
    *,
    store: WorkflowStore,
    journal: IdempotencyJournal,
) -> dict[str, int]:
    """Import records from a provided paginated fetcher into local cases."""
    fetched = created = duplicates = 0
    for record in fetch_all():
        fetched += 1
        if ingest_tms_record(record, store=store, journal=journal):
            created += 1
        else:
            duplicates += 1
    return {"fetched": fetched, "created": created, "duplicates": duplicates}


def apply_stop(
    ndr_id: str,
    *,
    store: WorkflowStore,
    tms_opt_out,
    idempotency_key: str,
):
    """Suppress locally first, then request the documented TMS opt-out."""
    case = store.set_opt_out(ndr_id)
    remote_result = tms_opt_out(case.awb, idempotency_key=idempotency_key)
    return case, remote_result
