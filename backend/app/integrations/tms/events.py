"""Shared durable deduplication for webhook and polling NDR ingestion.

The saved TMS documentation does not define the NDR event body or identifier
field. A verified adapter must provide the event ID extractor; this module
does not assume undocumented event fields.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

from backend.app.integrations.tms.idempotency import (
    IdempotencyJournal,
    OperationState,
)
from backend.app.integrations.tms.schemas import JsonObject


class NdrEventOutcomeUncertain(RuntimeError):
    """A previous processing attempt may have completed partially."""

    def __init__(self, event_id: str):
        super().__init__("NDR event processing is uncertain and requires escalation")
        self.event_id = event_id
        self.escalation_required = True


@dataclass(frozen=True)
class IngestResult:
    event_id: str
    duplicate: bool


@dataclass(frozen=True)
class PollResult:
    fetched: int
    processed: int
    duplicates: int


def ingest_ndr_event(
    event_id: str,
    event: JsonObject,
    handler: Callable[[JsonObject], object],
    *,
    journal: IdempotencyJournal,
) -> IngestResult:
    """Process one event once across webhook and polling delivery paths."""
    if not isinstance(event, dict):
        raise ValueError("NDR event must be a JSON object")
    reservation = journal.reserve(f"ndr-event:{event_id}", event)
    if not reservation.created:
        if reservation.state is OperationState.SUCCEEDED:
            return IngestResult(event_id, duplicate=True)
        if reservation.state is OperationState.PENDING:
            journal.mark_uncertain(reservation.key, reservation.fingerprint)
        raise NdrEventOutcomeUncertain(event_id)

    try:
        handler(event)
    except Exception as error:
        journal.mark_uncertain(reservation.key, reservation.fingerprint)
        raise NdrEventOutcomeUncertain(event_id) from error
    journal.mark_succeeded(reservation.key, reservation.fingerprint)
    return IngestResult(event_id, duplicate=False)


def poll_ndr_events(
    fetch_all: Callable[[], Iterable[JsonObject]],
    identify: Callable[[JsonObject], str],
    handler: Callable[[JsonObject], object],
    *,
    journal: IdempotencyJournal,
) -> PollResult:
    """Poll all available NDRs and deduplicate them against webhook events."""
    fetched = processed = duplicates = 0
    for event in fetch_all():
        fetched += 1
        event_id = identify(event)
        result = ingest_ndr_event(event_id, event, handler, journal=journal)
        if result.duplicate:
            duplicates += 1
        else:
            processed += 1
    return PollResult(fetched, processed, duplicates)


def poll_tms_ndr_events(
    identify: Callable[[JsonObject], str],
    handler: Callable[[JsonObject], object],
    *,
    journal: IdempotencyJournal,
    per_page: int = 50,
):
    """Use the existing paginated TMS feed as the webhook recovery path."""
    from backend.app.integrations.tms.pagination import get_all_ndr_events

    return poll_ndr_events(
        lambda: get_all_ndr_events(per_page=per_page),
        identify,
        handler,
        journal=journal,
    )
