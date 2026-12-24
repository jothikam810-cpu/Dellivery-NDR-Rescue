from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.app.integrations.tms.idempotency import (
    IdempotencyConflict,
    IdempotencyJournal,
    OperationState,
    fingerprint_request,
)


def test_fingerprint_is_stable_across_object_key_order():
    assert fingerprint_request({"a": 1, "b": 2}) == fingerprint_request(
        {"b": 2, "a": 1}
    )


def test_reservation_persists_without_storing_request_body(tmp_path):
    path = tmp_path / "operations.sqlite3"
    journal = IdempotencyJournal(path)
    payload = {"action": "reschedule", "address": "SENSITIVE TEST VALUE"}

    created = journal.reserve("op-test-1", payload)
    reopened = IdempotencyJournal(path).reserve("op-test-1", payload)

    assert created.created is True
    assert created.state is OperationState.PENDING
    assert reopened.created is False
    assert reopened.fingerprint == created.fingerprint
    assert b"SENSITIVE TEST VALUE" not in path.read_bytes()


def test_same_key_with_different_request_is_rejected(tmp_path):
    journal = IdempotencyJournal(tmp_path / "operations.sqlite3")
    journal.reserve("op-test-2", {"action": "reschedule", "slot": "morning"})

    with pytest.raises(IdempotencyConflict):
        journal.reserve("op-test-2", {"action": "reschedule", "slot": "evening"})


def test_uncertain_operation_survives_restart_and_can_be_reconciled(tmp_path):
    path = tmp_path / "operations.sqlite3"
    payload = {"action": "reschedule", "shipment_ref": "fixture-123"}
    first = IdempotencyJournal(path)
    reservation = first.reserve("op-test-3", payload)
    uncertain = first.mark_uncertain("op-test-3", reservation.fingerprint)

    restored = IdempotencyJournal(path).reserve("op-test-3", payload)
    succeeded = IdempotencyJournal(path).mark_succeeded(
        "op-test-3", restored.fingerprint
    )

    assert uncertain.state is OperationState.UNCERTAIN
    assert restored.created is False
    assert restored.state is OperationState.UNCERTAIN
    assert succeeded.state is OperationState.SUCCEEDED


def test_journal_rejects_invalid_keys_and_memory_database(tmp_path):
    with pytest.raises(ValueError, match="file-backed"):
        IdempotencyJournal(":memory:")

    journal = IdempotencyJournal(tmp_path / "operations.sqlite3")
    for key in (None, "", "   "):
        with pytest.raises(ValueError, match="required"):
            journal.reserve(key, {"action": "test"})


def test_concurrent_reservations_create_one_operation(tmp_path):
    path = tmp_path / "operations.sqlite3"
    payload = {"action": "reschedule", "slot": "afternoon"}

    def reserve():
        return IdempotencyJournal(path).reserve("op-test-race", payload)

    with ThreadPoolExecutor(max_workers=8) as pool:
        reservations = list(pool.map(lambda _: reserve(), range(16)))

    assert sum(item.created for item in reservations) == 1
    assert {item.fingerprint for item in reservations} == {
        reservations[0].fingerprint
    }
