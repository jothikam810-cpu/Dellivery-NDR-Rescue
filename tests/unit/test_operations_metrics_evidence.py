"""Measure only evidence-derived outcomes. Stdlib tests run without web dependencies."""
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.app.workflow.store import WorkflowStore
from backend.app.workflow.operations_metrics import shipment_observation
from backend.app.workflow.operations_metrics import summarize

class OperationsMetricsTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = WorkflowStore(Path(self.directory.name) / "workflow.sqlite3")
        self.base = datetime(2026, 12, 24, 9, tzinfo=timezone.utc)
        self.store._now = lambda: self.base.isoformat()

    def test_empty_and_simulated_contact(self):
        self.assertIsNone(self.store.operations_metrics()["rescued"])
        self.store.ingest_case("first", "awb-1", "en", outreach_deadline_at=self.base + timedelta(minutes=30))
        self.store.ingest_case("second", "awb-2", "en")
        job = next(j for j in self.store.claim_due_jobs(now=self.base) if j.ndr_id=="first")
        self.store.commit_job_message(job.key, "synthetic outreach", "en")
        self.store.append_message("second", "outbound", "other reply", "en")
        metrics = self.store.operations_metrics()
        self.assertEqual(metrics["contacted_shipments"], 1)
        self.assertEqual(metrics["contact_channel"], "local_simulation")
        self.assertEqual(metrics["outreach_sla_on_time"], 1)
        self.assertEqual(metrics["outreach_sla_unknown"], 1)

    def test_same_shipment_not_double_counted(self):
        self.store.ingest_case("first", "awb")
        self.store._now = lambda: (self.base + timedelta(minutes=1)).isoformat()
        self.store.ingest_case("second", "awb")
        self.store.set_state("first", "resolved")
        metrics = self.store.operations_metrics()
        self.assertEqual(metrics["case_count"], 2)
        self.assertEqual(metrics["shipment_count"], 1)
        self.assertEqual(metrics["resolved_shipments"], 0)

    def test_delivery_only_after_verified_action_with_timestamp(self):
        self.store.ingest_case("n", "awb")
        action = self.store.set_pending_action("n", "convert_prepaid")
        self.store.confirm_pending_action("n")
        self.store.claim_action_dispatch("n", action.pending_action_id)
        self.store._now = lambda: (self.base + timedelta(minutes=10)).isoformat()
        self.store.finish_action_dispatch(action.pending_action_id, "verified")
        m = self.store.operations_metrics()
        self.assertEqual(m["median_resolution_minutes"], 10.0)
        self.assertEqual(m["resolution_sample_size"], 1)
        self.assertIsNone(m["rescued"])
        self.store.ingest_case("n", "awb")
        self.store.observe_shipment("n", {"awb":"awb","status":"delivered","timeline":[]})
        self.assertEqual(self.store.operations_metrics()["rescued"], 0)
        self.store.observe_shipment("n", {"awb":"awb","status":"delivered","timeline":[
            {"at":self.base.isoformat(),"event":"delivered","detail":"private address"}]})
        self.assertEqual(self.store.operations_metrics()["rescued"], 0)
        self.store._now = lambda: (self.base + timedelta(minutes=20)).isoformat()
        self.store.observe_shipment("n", {"awb":"awb","status":"delivered","timeline":[
            {"at":self.store._now(),"event":"delivered","detail":"private address"}]})
        m = self.store.operations_metrics()
        self.assertEqual(m["rescued"], 1)
        self.assertEqual(m["rescued_percentage"], 100.0)
        self.assertNotIn("private address", str(self.store.shipment_observation("n")))

    def test_cost_per_rescued_shipment_metric_is_exposed(self):
        now = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
        metrics = summarize(
            [{"ndr_id": "n", "awb": "awb", "state": "resolved", "opted_out": False,
              "created_at": "2026-12-24T09:00:00+00:00", "outreach_deadline_at": None}],
            [],
            [],
            [{"ndr_id": "n", "action": "convert_prepaid", "updated_at": "2026-12-24T10:00:00+00:00"}],
            [{"ndr_id": "n", "status": "delivered", "delivered_at": "2026-12-24T11:00:00+00:00"}],
            [],
            now,
            messaging_cost=5,
            agent_cost=3,
            rto_cost_saved=2,
        )
        self.assertEqual(metrics["rescued"], 1)
        self.assertEqual(metrics["cost_per_rescued_shipment_inr"], 6.0)

    def test_accepted_not_verified_cannot_count_as_rescue(self):
        self.store.ingest_case("n", "awb")
        action = self.store.set_pending_action("n", "convert_prepaid")
        self.store.confirm_pending_action("n")
        self.store.claim_action_dispatch("n", action.pending_action_id)
        self.store.finish_action_dispatch(action.pending_action_id, "accepted_unverified")
        self.store.observe_shipment("n", {"awb":"awb","status":"delivered","timeline":[
            {"at":self.base.isoformat(),"event":"delivered"}]})
        m = self.store.operations_metrics()
        self.assertEqual(m["rescue_eligible_shipments"],0)
        self.assertIsNone(m["rescued"])

    def test_privacy_and_identity_boundary(self):
        with self.assertRaises(ValueError):
            shipment_observation("awb", {"awb":"different"})
        data = shipment_observation("awb", {"awb":"awb","status":"arbitrary secret","timeline":[
            {"at":self.base.isoformat(),"event":"customer_secret","detail":"private address"},
            {"at":"2026-12-24T09:00:00","event":"delivered"}]})
        self.assertEqual(data["status"],"unknown")
        self.assertEqual(data["timeline"],[{"at":self.base.isoformat(),"event":"other"}])
        self.assertIsNone(data["delivered_at"])
