import pytest

from backend.app.integrations.tms.events import (
    NdrEventOutcomeUncertain,
    ingest_ndr_event,
    poll_ndr_events,
    poll_tms_ndr_events,
)
from backend.app.integrations.tms.idempotency import IdempotencyJournal


def test_webhook_and_polling_share_durable_event_deduplication(tmp_path):
    journal = IdempotencyJournal(tmp_path / "events.sqlite3")
    handled = []
    event = {"event_id": "fixture-event-1", "test_value": "synthetic"}

    first = ingest_ndr_event(
        "fixture-event-1", event, handled.append, journal=journal
    )
    polled = poll_ndr_events(
        lambda: [event, event],
        lambda row: row["event_id"],
        handled.append,
        journal=IdempotencyJournal(tmp_path / "events.sqlite3"),
    )

    assert first.duplicate is False
    assert polled.fetched == 2
    assert polled.processed == 0
    assert polled.duplicates == 2
    assert handled == [event]


def test_polling_processes_new_records_and_skips_duplicate_ids(tmp_path):
    journal = IdempotencyJournal(tmp_path / "events.sqlite3")
    handled = []
    events = [
        {"event_id": "fixture-1", "value": 1},
        {"event_id": "fixture-2", "value": 2},
        {"event_id": "fixture-1", "value": 1},
    ]

    result = poll_ndr_events(
        lambda: events,
        lambda row: row["event_id"],
        handled.append,
        journal=journal,
    )

    assert (result.fetched, result.processed, result.duplicates) == (3, 2, 1)
    assert len(handled) == 2


def test_event_handler_failure_is_persisted_as_uncertain_and_not_replayed(tmp_path):
    path = tmp_path / "events.sqlite3"
    journal = IdempotencyJournal(path)

    def failed_handler(event):
        raise RuntimeError("simulated interruption")

    with pytest.raises(NdrEventOutcomeUncertain) as captured:
        ingest_ndr_event("fixture-uncertain", {"safe": True}, failed_handler, journal=journal)
    assert captured.value.escalation_required is True

    calls = []
    with pytest.raises(NdrEventOutcomeUncertain):
        ingest_ndr_event(
            "fixture-uncertain",
            {"safe": True},
            calls.append,
            journal=IdempotencyJournal(path),
        )
    assert calls == []


def test_same_event_id_with_changed_payload_is_rejected(tmp_path):
    journal = IdempotencyJournal(tmp_path / "events.sqlite3")
    ingest_ndr_event("fixture-conflict", {"value": 1}, lambda event: None, journal=journal)

    with pytest.raises(ValueError, match="different request"):
        ingest_ndr_event("fixture-conflict", {"value": 2}, lambda event: None, journal=journal)


def test_tms_polling_fallback_uses_existing_paginated_reader(monkeypatch, tmp_path):
    import backend.app.integrations.tms.pagination as pagination

    calls = []
    monkeypatch.setattr(
        pagination,
        "get_all_ndr_events",
        lambda per_page: calls.append(per_page) or [{"event_id": "poll-fixture"}],
    )
    handled = []

    result = poll_tms_ndr_events(
        lambda event: event["event_id"],
        handled.append,
        journal=IdempotencyJournal(tmp_path / "poll.sqlite3"),
    )

    assert calls == [50]
    assert result.processed == 1
    assert handled == [{"event_id": "poll-fixture"}]
