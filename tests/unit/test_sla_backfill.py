import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from backend.app.workflow.store import WorkflowStore
from backend.app.evaluation.sla_backfill import source_deadline,backfill_deadlines

class SlaBackfillTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db=Path(self.tmp.name)/"db.sqlite3"
        self.source=Path(self.tmp.name)/"source.jsonl"
        self.store=WorkflowStore(self.db)
    def source_rows(self,rows):
        self.source.write_text("\n".join(json.dumps(r) for r in rows),encoding="utf-8")
    def test_timezone_and_missing(self):
        self.assertEqual(source_deadline("2026-12-24T10:00:00+05:30"),"2026-12-24T05:00:00+00:00")
        self.assertEqual(source_deadline("2026-12-24T10:00:00"),"2026-12-24T05:00:00+00:00")
        self.assertIsNone(source_deadline("invalid"))
        self.assertIsNone(source_deadline(None))
    def test_read_only_apply_and_repeat(self):
        self.store.ingest_case("n","a")
        jobs_before=self.store.list_jobs("n")
        self.source_rows([{"ndr_id":"n","awb":"a","attempted_at":"2026-12-24T10:00:00+05:30","customer":{"phone":"private"}}])
        preview=backfill_deadlines(self.source,self.db)
        self.assertEqual(preview["missing_deadlines"],1)
        self.assertIsNone(self.store.get_case("n").outreach_deadline_at)
        actual=backfill_deadlines(self.source,self.db,apply=True)
        self.assertEqual(actual["updated"],1)
        self.assertEqual(self.store.get_case("n").outreach_deadline_at,"2026-12-24T05:00:00+00:00")
        self.assertEqual(self.store.list_jobs("n"),jobs_before)
        self.assertEqual(backfill_deadlines(self.source,self.db,apply=True)["updated"],0)
        self.assertEqual(len([a for a in self.store.audit_entries("n") if a["action"]=="sla_deadline_backfilled"]),1)
    def test_identity_conflict_rolls_back_entire_batch(self):
        self.store.ingest_case("first","a")
        self.store.ingest_case("second","b")
        self.source_rows([{"ndr_id":"first","awb":"a","attempted_at":"2026-12-24T10:00:00Z"},
                          {"ndr_id":"second","awb":"wrong","attempted_at":"2026-12-24T10:00:00Z"}])
        with self.assertRaises(ValueError):
            backfill_deadlines(self.source,self.db,apply=True)
        self.assertIsNone(self.store.get_case("first").outreach_deadline_at)

    def test_existing_conflicting_deadline_is_preserved(self):
        from datetime import datetime, timezone
        original = datetime(2026,12,25,10,tzinfo=timezone.utc)
        self.store.ingest_case("n","a",outreach_deadline_at=original)
        self.source_rows([{"ndr_id":"n","awb":"a","attempted_at":"2026-12-24T10:00:00Z"}])
        result=backfill_deadlines(self.source,self.db,apply=True)
        self.assertEqual(result["existing_deadline_conflicts"],1)
        self.assertEqual(result["updated"],0)
        self.assertEqual(self.store.get_case("n").outreach_deadline_at,original.isoformat())
