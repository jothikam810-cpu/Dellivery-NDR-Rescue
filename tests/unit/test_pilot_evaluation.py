import json

from backend.app.evaluation.pilot import (
    conversation_partition,
    evaluate_conversations,
    import_ndr_dataset,
    validate_dataset,
)
from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.workflow.service import outreach_deadline
from backend.app.workflow.store import WorkflowStore


def write_jsonl(path, records):
    path.write_text("".join(json.dumps(row) + "\n" for row in records), encoding="utf-8")


def test_validation_reports_aggregates_and_missing_fields_without_source_values(tmp_path):
    path = tmp_path / "conversations.jsonl"
    write_jsonl(path, [
        {"conversation_id": "c-1", "reason_code": "CUSTOMER_REFUSED", "language": "en",
         "customer_turns": ["Please return it"], "gold": {"action": "rto"}},
        {"conversation_id": "c-2", "reason_code": "ADDRESS_ISSUE", "language": "ta",
         "customer_turns": [], "gold": {"action": "no_reply"}},
    ])

    result = validate_dataset(path, "conversations")

    assert result["records"] == result["unique_ids"] == 2
    assert result["missing_values"]["gold.pincode"] == 2
    assert result["categories"]["gold_action"] == {"no_reply": 1, "rto": 1}
    assert "Please return it" not in json.dumps(result)


def test_local_ndr_import_persists_cases_once_without_customer_fields(tmp_path):
    path = tmp_path / "ndr.jsonl"
    write_jsonl(path, [{
        "ndr_id": "event-1", "awb": "shipment-1", "reason_code": "ADDRESS_ISSUE",
        "brand": "Plum",
        "attempted_at": "2026-12-24T10:00:00+05:30",
        "customer": {"phone": "secret-test-phone", "name": "Private Test", "preferred_language": "ta"},
    }])
    store = WorkflowStore(tmp_path / "workflow.sqlite3")
    journal = IdempotencyJournal(tmp_path / "journal.sqlite3")

    from datetime import datetime, timezone
    before_ingestion = datetime.now(timezone.utc)
    assert import_ndr_dataset(path, store, journal) == {"imported": 1, "duplicates": 0, "invalid": 0}
    after_ingestion = datetime.now(timezone.utc)
    assert import_ndr_dataset(path, store, journal) == {"imported": 0, "duplicates": 1, "invalid": 0}
    case = store.get_case("event-1")
    assert case and case.language == "ta"
    assert case.brand == "Plum" and case.reason_code == "ADDRESS_ISSUE"
    assert case.outreach_deadline_at == "2026-12-24T05:00:00+00:00"
    jobs = store.list_jobs("event-1")
    assert len(jobs) == 1
    due = datetime.fromisoformat(jobs[0].due_at)
    assert before_ingestion <= due <= after_ingestion
    assert "secret-test-phone" not in (tmp_path / "journal.sqlite3").read_bytes().decode("latin1")
    assert "secret-test-phone" not in (tmp_path / "workflow.sqlite3").read_bytes().decode("latin1")


def test_outreach_deadline_uses_ist_for_timezone_naive_source_timestamp():
    due = outreach_deadline("2026-12-24T10:00:00")

    assert due.isoformat() == "2026-12-24T10:30:00+05:30"


def test_gold_action_evaluation_reports_only_supported_labeled_subset(tmp_path):
    path = tmp_path / "conversations.jsonl"
    write_jsonl(path, [
        {"conversation_id": "c-1", "language": "en", "customer_turns": ["STOP"],
         "gold": {"action": "opt_out"}},
        {"conversation_id": "c-2", "language": "hi", "customer_turns": [],
         "gold": {"action": "no_promise"}},
    ])

    result = evaluate_conversations(path)

    assert result["conversations"] == 2
    assert result["mapped_outcome_conversations"] == 1
    assert result["unmapped_gold_actions"] == 1
    assert result["outcome_accuracy"] == 1.0
    assert result["policy_compliance"] == 1.0


def test_evaluate_conversations_can_report_cost_per_rescue(tmp_path):
    path = tmp_path / "conversations.jsonl"
    write_jsonl(path, [
        {"conversation_id": "c-1", "language": "en", "customer_turns": ["STOP"],
         "gold": {"action": "opt_out"}},
    ])

    result = evaluate_conversations(
        path,
        rescued_count=2,
        messaging_cost=10,
        agent_cost=20,
        reattempt_cost=5,
        rto_cost_saved=75,
    )

    assert result["business_cost_per_rescue_inr"] == -20.0


def test_conversation_split_is_stable_disjoint_and_stratified(tmp_path):
    path = tmp_path / "split.jsonl"
    rows = []
    for language in ("en", "ta"):
        for action in ("rto", "reattempt"):
            for index in range(10):
                rows.append({
                    "conversation_id": f"private-id-{language}-{action}-{index}",
                    "language": language,
                    "customer_turns": ["synthetic message"],
                    "gold": {"action": action},
                })
    write_jsonl(path, rows)

    dev = conversation_partition(path, split="development")
    heldout = conversation_partition(path, split="heldout")
    heldout_again = conversation_partition(path, split="heldout")
    dev_ids = {row["conversation_id"] for row in dev}
    heldout_ids = {row["conversation_id"] for row in heldout}

    assert len(dev) == 32 and len(heldout) == 8
    assert not dev_ids & heldout_ids
    assert heldout_ids == {row["conversation_id"] for row in heldout_again}
    assert {row["gold"]["action"] for row in heldout} == {"rto", "reattempt"}
