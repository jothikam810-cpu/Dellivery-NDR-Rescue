"""Backfill source-derived SLA deadlines without touching jobs or sending messages."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo


def source_deadline(attempted_at: str | None) -> str | None:
    if not isinstance(attempted_at, str) or not attempted_at.strip():
        return None
    try:
        attempted = datetime.fromisoformat(attempted_at.replace("Z", "+00:00"))
        if attempted.tzinfo is None:
            attempted = attempted.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
        return (attempted.astimezone(timezone.utc) + timedelta(minutes=30)).isoformat()
    except (ValueError, OverflowError):
        return None


def backfill_deadlines(source: Path, database: Path, *, apply: bool = False) -> dict:
    # Pre-validate identifiers before opening a transaction. No raw fields enter the database.
    entries = {}
    with source.open(encoding="utf-8-sig") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            ndr_id, awb = row.get("ndr_id"), row.get("awb")
            if not isinstance(ndr_id, str) or not ndr_id or not isinstance(awb, str) or not awb or ndr_id in entries:
                raise ValueError("Invalid or duplicate source identifiers; no changes applied")
            entries[ndr_id] = (awb, source_deadline(row.get("attempted_at")))
    counts = {"source_records": len(entries), "matched_cases": 0, "missing_cases": 0,
              "identity_conflicts": 0, "invalid_source_timestamps": 0,
              "already_correct": 0, "existing_deadline_conflicts": 0,
              "missing_deadlines": 0, "updated": 0}
    # mode=rw prevents accidentally creating an empty wrong database.
    mode = "rw" if apply else "ro"
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=" + mode, uri=True, timeout=30)) as conn:
        conn.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        stored = {r[0]: (r[1], r[2]) for r in conn.execute(
            "SELECT ndr_id, awb, outreach_deadline_at FROM ndr_cases")}
        updates = []
        for ndr_id, (awb, deadline) in entries.items():
            if ndr_id not in stored:
                counts["missing_cases"] += 1
                continue
            actual_awb, current = stored[ndr_id]
            if actual_awb != awb:
                counts["identity_conflicts"] += 1
                continue
            counts["matched_cases"] += 1
            if deadline is None:
                counts["invalid_source_timestamps"] += 1
                continue
            if current is not None:
                try:
                    parsed = datetime.fromisoformat(current.replace("Z","+00:00"))
                    canonical = parsed.astimezone(timezone.utc).isoformat() if parsed.tzinfo is not None else None
                except (ValueError, OverflowError, AttributeError):
                    canonical = None
                counts["already_correct" if canonical == deadline else "existing_deadline_conflicts"] += 1
                continue
            counts["missing_deadlines"] += 1
            updates.append((deadline, ndr_id, awb))
        if apply:
            if not entries or counts["missing_cases"] or counts["identity_conflicts"]:
                raise ValueError("Source coverage/identity mismatch; transaction not applied")
            conn.executemany(
                "UPDATE ndr_cases SET outreach_deadline_at=? WHERE ndr_id=? AND awb=? AND outreach_deadline_at IS NULL", updates)
            now = datetime.now(timezone.utc).isoformat()
            conn.executemany("INSERT INTO workflow_audit(ndr_id,action,created_at) VALUES (?,'sla_deadline_backfilled',?)",
                             [(ndr_id, now) for _,ndr_id,_ in updates])
            counts["updated"] = len(updates)
            conn.commit()
        else:
            conn.rollback()
    return counts


def main():
    from dotenv import load_dotenv
    load_dotenv(".env")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=Path("data/raw/ndr_events.jsonl"))
    parser.add_argument("--database",type=Path,default=Path(os.getenv("WORKFLOW_DB_PATH","workflow.sqlite3")))
    parser.add_argument("--apply",action="store_true",help="Update missing deadlines only; default is read-only")
    args=parser.parse_args()
    result=backfill_deadlines(args.source,args.database,apply=args.apply)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
