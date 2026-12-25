"""Persistent dispatch and conservative read-back checks; no network calls."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from backend.app.integrations.tms.verification import action_state_matches
from backend.app.workflow.store import WorkflowStore


class DispatchSafetyTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.db = Path(self.directory.name) / "dispatch.sqlite3"
        self.store = WorkflowStore(self.db)

    def confirmed(self, ndr, awb="awb", action="convert_prepaid"):
        self.store.ingest_case(ndr, awb, "en")
        case = self.store.set_pending_action(ndr, action)
        self.store.confirm_pending_action(ndr)
        return case.pending_action_id

    def test_only_one_concurrent_worker_claims(self):
        action = self.confirmed("n")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.store.claim_action_dispatch("n", action), range(8)))
        self.assertEqual(results.count(True), 1)
        self.assertFalse(WorkflowStore(self.db).claim_action_dispatch("n", action))

    def test_same_shipment_different_cases_blocked(self):
        first, second = self.confirmed("first"), self.confirmed("second")
        self.assertTrue(self.store.claim_action_dispatch("first", first))
        self.assertFalse(self.store.claim_action_dispatch("second", second))
        self.store.finish_action_dispatch(first, "accepted_unverified")
        self.assertFalse(self.store.claim_action_dispatch("second", second))
        self.assertTrue(self.store.finish_action_dispatch(first, "verified", reconcile=True))
        self.assertTrue(self.store.claim_action_dispatch("second", second))

    def test_unverified_escalates_and_readback_can_resolve(self):
        action = self.confirmed("n")
        self.assertTrue(self.store.claim_action_dispatch("n", action))
        self.assertTrue(self.store.finish_action_dispatch(action, "accepted_unverified"))
        self.assertEqual(self.store.get_case("n").state, "escalated")
        self.assertTrue(self.store.get_case("n").action_confirmed)
        self.assertFalse(self.store.claim_action_dispatch("n", action))
        self.assertTrue(WorkflowStore(self.db).finish_action_dispatch(action, "verified", reconcile=True))
        self.assertEqual(self.store.get_case("n").state, "resolved")
        self.assertIsNone(self.store.get_case("n").pending_action_id)
        self.assertFalse(self.store.finish_action_dispatch(action, "uncertain"))

    def test_stop_supersedes_inflight_action_without_losing_optout(self):
        action = self.confirmed("n")
        self.assertTrue(self.store.claim_action_dispatch("n", action))
        self.store.set_opt_out("n")
        stop = self.store.set_pending_action("n", "opt_out")
        self.store.confirm_pending_action("n")
        self.assertFalse(self.store.claim_action_dispatch("n", stop.pending_action_id))
        self.assertTrue(self.store.finish_action_dispatch(action, "uncertain"))
        current = self.store.get_case("n")
        self.assertTrue(current.opted_out)
        self.assertEqual(current.pending_action_id, stop.pending_action_id)
        self.assertTrue(self.store.claim_action_dispatch("n", stop.pending_action_id))

    def test_takeover_blocks_claim_and_prevents_late_resolution(self):
        action = self.confirmed("n")
        self.store.set_human_takeover("n")
        self.assertFalse(self.store.claim_action_dispatch("n", action))
        self.store.set_human_takeover("n", False)
        self.assertTrue(self.store.claim_action_dispatch("n", action))
        self.store.set_human_takeover("n")
        self.assertTrue(self.store.finish_action_dispatch(action, "verified"))
        self.assertTrue(self.store.get_case("n").human_takeover)
        self.assertEqual(self.store.get_case("n").state, "open")

    def test_only_matching_observable_state_verifies(self):
        params = {"date": "2026-12-26", "slot": "morning", "note": "confirmed"}
        address = {"line1": "1 Test Road", "landmark": "Park", "city": "Pune", "pincode": "411001"}
        cases = [
            ("convert_prepaid", {}, {"payment_mode": "PREPAID"}, True),
            ("convert_prepaid", {}, {"payment_mode": "COD"}, False),
            ("opt_out", {}, {"opted_out": True}, True),
            ("opt_out", {}, {"opted_out": "true"}, False),
            ("rto", {"reason": "refusal"}, {"status": "RTO"}, True),
            ("schedule_reattempt", params, {"next_attempt": {"date": params["date"], "slot": "morning"}}, True),
            ("schedule_reattempt", params, {"next_attempt": {"date": params["date"], "slot": "evening"}}, False),
            ("correct_address", address, {"address": address}, True),
            ("correct_address", address, {"address": {k:v for k,v in address.items() if k!="landmark"}}, False),
            ("convert_prepaid", {}, {}, False),
        ]
        for action, payload, snapshot, expected in cases:
            with self.subTest(action=action, expected=expected):
                self.assertEqual(action_state_matches(action, "awb", payload, {"awb":"awb", **snapshot}), expected)
                self.assertFalse(action_state_matches(action, "awb", payload, {"awb":"wrong", **snapshot}))
        self.assertFalse(action_state_matches("opt_out", "awb", {}, None))
