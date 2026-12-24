from datetime import datetime

import pytest

from backend.app.workflow.store import OutreachSuppressed, WorkflowStore


def test_case_ingestion_is_idempotent_and_persistent(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    store = WorkflowStore(path)

    first, created = store.ingest_case("ndr-fixture", "awb-fixture", "en")
    duplicate, duplicate_created = WorkflowStore(path).ingest_case(
        "ndr-fixture", "awb-fixture", "en"
    )

    assert created is True
    assert duplicate_created is False
    assert duplicate == first
    assert WorkflowStore(path).get_case("ndr-fixture").language == "en"


def test_same_ndr_id_cannot_be_rebound_to_another_shipment(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case("ndr-fixture", "awb-fixture")

    with pytest.raises(ValueError, match="different AWB"):
        store.ingest_case("ndr-fixture", "different-awb")


def test_outreach_deadline_must_be_timezone_aware(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")

    with pytest.raises(ValueError, match="must include a timezone"):
        store.ingest_case(
            "ndr-naive-deadline", "awb-naive-deadline",
            outreach_due_at=datetime(2026, 12, 24, 10, 30),
        )


def test_pending_tms_action_confirmation_persists_and_unconfirmed_action_can_cancel(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    store = WorkflowStore(path)
    store.ingest_case("ndr-pending", "awb-pending")

    pending = store.set_pending_action("ndr-pending", "schedule_reattempt")
    restored = WorkflowStore(path).get_case("ndr-pending")
    assert restored.pending_action == "schedule_reattempt"
    assert restored.pending_action_id == pending.pending_action_id
    assert restored.action_confirmed is False

    payload = {"date": "2026-12-25", "slot": "morning", "note": "Customer confirmed reattempt"}
    store.save_proposal("ndr-pending", pending.pending_action_id, payload)
    confirmed = store.confirm_pending_action("ndr-pending", payload)
    assert confirmed.action_confirmed is True
    with pytest.raises(ValueError, match="cannot be cancelled"):
        store.cancel_pending_action("ndr-pending")

    # A separate unconfirmed case can be cancelled without writing to TMS.
    store.ingest_case("ndr-cancel", "awb-cancel")
    store.set_pending_action("ndr-cancel", "convert_prepaid")
    cancelled = store.cancel_pending_action("ndr-cancel")
    assert cancelled.pending_action is None


def test_opt_out_and_human_takeover_block_automated_outbound(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case("ndr-optout", "awb-optout")
    store.set_opt_out("ndr-optout")
    with pytest.raises(OutreachSuppressed):
        store.append_message("ndr-optout", "outbound", "synthetic reminder", "en")

    store.ingest_case("ndr-takeover", "awb-takeover")
    store.set_human_takeover("ndr-takeover")
    with pytest.raises(OutreachSuppressed):
        store.append_message("ndr-takeover", "outbound", "synthetic message", "en")
    store.append_message("ndr-takeover", "internal", "agent note", "en")
    assert len(store.conversation("ndr-takeover")) == 1


def test_reminder_is_one_time_and_suppressed_after_takeover(tmp_path):
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    store.ingest_case("ndr-reminder", "awb-reminder")

    first = store.mark_reminder_sent("ndr-reminder")
    second = store.mark_reminder_sent("ndr-reminder")
    assert first.reminder_sent is True
    assert second.reminder_sent is True

    store.ingest_case("ndr-human", "awb-human")
    store.set_human_takeover("ndr-human")
    with pytest.raises(OutreachSuppressed):
        store.mark_reminder_sent("ndr-human")


def test_conversation_and_state_are_persisted(tmp_path):
    path = tmp_path / "workflow.sqlite3"
    store = WorkflowStore(path)
    store.ingest_case("ndr-chat", "awb-chat", "ta")
    store.append_message("ndr-chat", "inbound", "synthetic customer text", "ta")
    store.append_message("ndr-chat", "outbound", "synthetic response", "ta")
    store.set_state("ndr-chat", "resolved")

    restored = WorkflowStore(path)
    assert [item["direction"] for item in restored.conversation("ndr-chat")] == [
        "inbound",
        "outbound",
    ]
    with pytest.raises(OutreachSuppressed):
        restored.append_message("ndr-chat", "outbound", "too late", "ta")
    actions = [entry["action"] for entry in restored.audit_entries("ndr-chat")]
    assert "case_created" in actions
    assert "message_inbound" in actions
    assert "message_outbound" in actions
    assert "state_resolved" in actions
