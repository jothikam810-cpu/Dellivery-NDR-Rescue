import json
from pathlib import Path

import pytest

from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.workflow.service import apply_stop, ingest_tms_record
from backend.app.workflow.store import OutreachSuppressed, WorkflowStore


def fixture_event():
    return json.loads((Path(__file__).parents[1] / "fixtures" / "tms_ndr_event.json").read_text())


def test_tms_record_creates_minimal_persistent_case_and_deduplicates(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    journal = IdempotencyJournal(tmp_path / "idempotency.sqlite3")
    record = fixture_event()

    assert ingest_tms_record(record, store=store, journal=journal) is True
    assert ingest_tms_record(record, store=store, journal=journal) is False
    case = store.get_case(record["ndr_id"])
    assert case.awb == record["awb"]
    assert case.language is None
    conversation = store.conversation(case.ndr_id)
    assert len(conversation) == 1
    assert conversation[0]["direction"] == "outbound"
    assert conversation[0]["language"] == "en"


def test_stop_suppresses_locally_before_calling_tms_and_blocks_messages(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case("ndr-stop", "awb-stop")
    calls = []

    case, result = apply_stop(
        "ndr-stop",
        store=store,
        tms_opt_out=lambda awb, idempotency_key: calls.append((awb, idempotency_key)) or "ok",
        idempotency_key="stop-fixture-key",
    )

    assert case.opted_out is True
    assert result == "ok"
    assert calls == [("awb-stop", "stop-fixture-key")]
    with pytest.raises(OutreachSuppressed):
        store.append_message("ndr-stop", "outbound", "synthetic", "en")


def test_stop_remains_suppressed_if_tms_request_fails(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case("ndr-stop-fail", "awb-stop-fail")

    def fail(awb, idempotency_key):
        raise TimeoutError("mock timeout")

    with pytest.raises(TimeoutError):
        apply_stop(
            "ndr-stop-fail",
            store=store,
            tms_opt_out=fail,
            idempotency_key="stop-fail-key",
        )
    assert store.get_case("ndr-stop-fail").opted_out is True
