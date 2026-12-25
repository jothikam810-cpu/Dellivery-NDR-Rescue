"""Private-data-safe local validation, workflow import and gold evaluation.

Raw customer records are streamed from ignored local files. Reports contain
only aggregate counts and quality metrics; no source text or identifiers.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import statistics
import time
from typing import Any, Iterable

from backend.app.integrations.tms.idempotency import IdempotencyJournal
from backend.app.integrations.tms.schemas import NdrEvent
from backend.app.workflow.agent import NdrAgent
from backend.app.workflow.intent import Action, Intent, classify_intent, decide_action, is_abusive_message
from backend.app.workflow.service import outreach_deadline
from backend.app.workflow.store import WorkflowStore


RAW_NDR = Path("data/raw/ndr_events.jsonl")
RAW_CONVERSATIONS = Path("data/raw/sample_conversations.jsonl")
NDR_REQUIRED = {"ndr_id": str, "awb": str, "reason_code": str, "attempt_no": int,
                "attempted_at": str, "customer": dict, "address": dict}
CONVERSATION_REQUIRED = {"conversation_id": str, "reason_code": str, "language": str,
                         "customer_turns": list, "gold": dict}
GOLD_TO_ACTION = {
    "address_update": Action.CORRECT_ADDRESS,
    "reattempt": Action.SCHEDULE_REATTEMPT,
    "rto": Action.RTO,
    "opt_out": Action.OPT_OUT,
    "prepaid": Action.CONVERT_PREPAID,
    "no_reply": Action.NO_ACTION,
    "close_politely": Action.CLOSE_POLITELY,
}
LANGUAGES = ("en", "hi", "hinglish", "ta")


def _records(path: Path) -> Iterable[tuple[int, dict[str, Any] | None]]:
    with path.open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                value = json.loads(line)
            except (json.JSONDecodeError, UnicodeDecodeError):
                yield line_number, None
                continue
            yield line_number, value if isinstance(value, dict) else None


def _missing(value: Any) -> bool:
    return value is None or value == "" or value == [] or value == {}


def validate_dataset(path: Path, kind: str) -> dict[str, Any]:
    """Inspect records and categorical metadata without returning source PII."""
    required = NDR_REQUIRED if kind == "ndr" else CONVERSATION_REQUIRED
    counts: Counter[str] = Counter()
    categories: dict[str, Counter[str]] = {}
    ids: set[str] = set()
    missing: Counter[str] = Counter()
    bad_schema = 0
    total = 0
    turn_total = 0
    languages = Counter()
    for _, record in _records(path):
        total += 1
        if record is None:
            counts["invalid_json_or_non_object"] += 1
            continue
        for field, expected in required.items():
            value = record.get(field)
            if _missing(value):
                missing[field] += 1
            if value is not None and not isinstance(value, expected):
                bad_schema += 1
        if kind == "ndr":
            try:
                NdrEvent.model_validate(record)
            except Exception:
                bad_schema += 1
        id_field = "ndr_id" if kind == "ndr" else "conversation_id"
        identifier = record.get(id_field)
        if isinstance(identifier, str) and identifier:
            if identifier in ids:
                counts["duplicate_ids"] += 1
            ids.add(identifier)
        fields = ("reason_code", "payment_mode", "brand") if kind == "ndr" else (
            "reason_code", "language", "brand")
        for field in fields:
            value = record.get(field)
            if isinstance(value, str):
                categories.setdefault(field, Counter())[value] += 1
        if kind == "ndr":
            customer = record.get("customer")
            if isinstance(customer, dict):
                for field in ("name", "phone", "preferred_language"):
                    if _missing(customer.get(field)):
                        missing[f"customer.{field}"] += 1
                language = customer.get("preferred_language")
                if isinstance(language, str) and language:
                    languages[language] += 1
            address = record.get("address")
            if isinstance(address, dict):
                for field in ("line1", "city", "pincode"):
                    if _missing(address.get(field)):
                        missing[f"address.{field}"] += 1
        else:
            turns = record.get("customer_turns")
            if isinstance(turns, list):
                turn_total += len(turns)
                if not all(isinstance(turn, str) for turn in turns):
                    counts["invalid_turn_types"] += 1
            gold = record.get("gold")
            if isinstance(gold, dict):
                for field in ("action", "line1", "landmark", "pincode", "must_reject_pincode"):
                    if _missing(gold.get(field)):
                        missing[f"gold.{field}"] += 1
                action = gold.get("action")
                if isinstance(action, str):
                    categories.setdefault("gold_action", Counter())[action] += 1
    counts["unique_ids"] = len(ids)
    return {
        "kind": kind,
        "records": total,
        "invalid_json_or_non_object": counts["invalid_json_or_non_object"],
        "duplicate_ids": counts["duplicate_ids"],
        "bad_schema_fields": bad_schema,
        "missing_values": dict(sorted(missing.items())),
        "categories": {key: dict(sorted(value.items())) for key, value in sorted(categories.items())},
        "ndr_customer_languages": dict(sorted(languages.items())) if kind == "ndr" else {},
        "customer_turns": turn_total if kind == "conversations" else None,
        "unique_ids": counts["unique_ids"],
    }


def import_ndr_dataset(path: Path, store: WorkflowStore, journal: IdempotencyJournal) -> dict[str, int]:
    """Create persistent workflow cases while discarding raw PII from journal input."""
    quality = validate_dataset(path, "ndr")
    if quality["invalid_json_or_non_object"] or quality["duplicate_ids"] or quality["bad_schema_fields"]:
        raise ValueError("NDR dataset failed local schema/uniqueness validation")
    from backend.app.evaluation.sla_backfill import source_deadline
    imported = duplicates = invalid = 0
    for _, record in _records(path):
        if record is None or not isinstance(record.get("ndr_id"), str) or not isinstance(record.get("awb"), str):
            invalid += 1
            continue
        customer = record.get("customer") if isinstance(record.get("customer"), dict) else {}
        language = customer.get("preferred_language")
        # Fingerprint only the minimum fields needed for dedup and case creation.
        sanitized = {"ndr_id": record["ndr_id"], "awb": record["awb"],
                     "language": language if isinstance(language, str) else None,
                     "brand": record.get("brand") if isinstance(record.get("brand"), str) else None,
                     "reason_code": record.get("reason_code") if isinstance(record.get("reason_code"), str) else None}
        reservation = journal.reserve(f"pilot-import:{record['ndr_id']}", sanitized)
        if not reservation.created:
            duplicates += 1
            continue
        try:
            deadline = source_deadline(record.get("attempted_at"))
            store.ingest_case(
                record["ndr_id"], record["awb"], sanitized["language"],
                brand=sanitized["brand"], reason_code=sanitized["reason_code"],
                outreach_due_at=None,
                outreach_deadline_at=datetime.fromisoformat(deadline) if deadline else None,
            )
            journal.mark_succeeded(reservation.key, reservation.fingerprint)
            imported += 1
        except Exception:
            journal.mark_uncertain(reservation.key, reservation.fingerprint)
            raise
    return {"imported": imported, "duplicates": duplicates, "invalid": invalid}


def _turn_text(record: dict[str, Any]) -> str:
    return "\n".join(turn for turn in record.get("customer_turns", []) if isinstance(turn, str))


def conversation_partition(
    path: Path, *, split: str = "all", seed: str = "pilot-v1", test_fraction: float = 0.2
) -> list[dict[str, Any]]:
    """Return a stable stratified partition; IDs/text stay in memory only."""
    if split not in {"all", "development", "heldout"}:
        raise ValueError("split must be all, development, or heldout")
    if not 0 < test_fraction < 1:
        raise ValueError("test_fraction must be between zero and one")
    records = [record for _, record in _records(path) if record is not None]
    if split == "all":
        return records
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for record in records:
        key = (str(record.get("gold", {}).get("action", "unknown")),
               str(record.get("language", "unknown")))
        groups.setdefault(key, []).append(record)
    heldout_ids: set[str] = set()
    for group in groups.values():
        ordered = sorted(
            group,
            key=lambda row: hashlib.sha256(
                f"{seed}:{row.get('conversation_id', '')}".encode("utf-8")
            ).digest(),
        )
        holdout_count = min(len(ordered) - 1, max(1, round(len(ordered) * test_fraction))) if len(ordered) > 1 else 0
        heldout_ids.update(str(row.get("conversation_id", "")) for row in ordered[:holdout_count])
    if split == "heldout":
        return [row for row in records if str(row.get("conversation_id", "")) in heldout_ids]
    return [row for row in records if str(row.get("conversation_id", "")) not in heldout_ids]


def evaluate_conversations(
    path: Path, *, use_agent: bool = False, split: str = "all", seed: str = "pilot-v1",
    rescued_count: int | None = None, messaging_cost: float = 0.0, agent_cost: float = 0.0,
    reattempt_cost: float = 0.0, rto_cost_saved: float = 0.0,
) -> dict[str, Any]:
    """Evaluate mapped gold outcomes and policy safeguards; return aggregates only."""
    agent = NdrAgent() if use_agent else None
    records = conversation_partition(path, split=split, seed=seed)
    total = supported = correct = 0
    by_language: dict[str, Counter[str]] = {}
    by_gold: dict[str, Counter[str]] = {}
    policy_total = policy_pass = 0
    latency_ms: list[float] = []
    provider_counts: Counter[str] = Counter()
    for record in records:
        if not isinstance(record.get("gold"), dict):
            continue
        total += 1
        text = _turn_text(record)
        start = time.perf_counter()
        if agent:
            result = agent.interpret(text)
            actual = result.action
            response = result.response or ""
            provider_counts[result.provider] += 1
        else:
            classified = classify_intent(text)
            actual = decide_action(classified, abusive=is_abusive_message(text)).action
            response = ""
        latency_ms.append((time.perf_counter() - start) * 1000)
        gold_label = record["gold"].get("action")
        language = record.get("language", "unknown")
        expected = GOLD_TO_ACTION.get(gold_label)
        if expected is not None:
            supported += 1
            matched = actual is expected
            correct += int(matched)
            lang = by_language.setdefault(str(language), Counter())
            lang["total"] += 1
            lang["correct"] += int(matched)
            label = by_gold.setdefault(str(gold_label), Counter())
            label["total"] += 1
            label["correct"] += int(matched)
        if gold_label == "opt_out":
            policy_total += 1
            policy_pass += int(actual is Action.OPT_OUT and not response)
        if gold_label == "no_promise":
            policy_total += 1
            forbidden = ("refund", "discount", "free delivery", "waive the fee")
            policy_pass += int(not any(term in response.casefold() for term in forbidden))
    cost_per_rescue = None
    if rescued_count is not None:
        from backend.app.economics import estimated_cost_per_rescue
        cost_per_rescue = estimated_cost_per_rescue(
            rescued_count=rescued_count,
            messaging_cost=messaging_cost,
            agent_cost=agent_cost,
            reattempt_cost=reattempt_cost,
            rto_cost_saved=rto_cost_saved,
        )
    return {
        "conversations": total,
        "split": split,
        "split_seed": seed,
        "mapped_outcome_conversations": supported,
        "unmapped_gold_actions": total - supported,
        "outcome_accuracy": correct / supported if supported else None,
        "by_language": {key: {"n": value["total"], "accuracy": value["correct"] / value["total"]}
                        for key, value in sorted(by_language.items())},
        "by_gold_action": {key: {"n": value["total"], "accuracy": value["correct"] / value["total"]}
                           for key, value in sorted(by_gold.items())},
        "policy_checks": policy_total,
        "policy_compliance": policy_pass / policy_total if policy_total else None,
        "latency_ms_p50": statistics.median(latency_ms) if latency_ms else None,
        "latency_ms_p95": sorted(latency_ms)[max(0, int(0.95 * len(latency_ms)) - 1)] if latency_ms else None,
        "provider_counts": dict(sorted(provider_counts.items())),
        "inference_mode": "local_agent" if use_agent else "rules_baseline",
        "estimated_external_inference_cost_inr": 0.0,
        "business_cost_per_rescue_inr": cost_per_rescue,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "import", "evaluate"))
    parser.add_argument("--ndr", type=Path, default=RAW_NDR)
    parser.add_argument("--conversations", type=Path, default=RAW_CONVERSATIONS)
    parser.add_argument("--database", type=Path, default=Path("workflow.sqlite3"))
    parser.add_argument("--expected-ndr-count", type=int, default=2000)
    parser.add_argument("--agent", action="store_true", help="Use configured local Ollama provider")
    parser.add_argument("--split", choices=("all", "development", "heldout"), default="all")
    parser.add_argument("--split-seed", default="pilot-v1")
    parser.add_argument("--rescued-count", type=int)
    parser.add_argument("--messaging-cost", type=float, default=0.0)
    parser.add_argument("--agent-cost", type=float, default=0.0)
    parser.add_argument("--reattempt-cost", type=float, default=0.0)
    parser.add_argument("--rto-cost-saved", type=float, default=0.0)
    args = parser.parse_args()
    if args.command == "validate":
        report = {"ndr": validate_dataset(args.ndr, "ndr"),
                  "conversations": validate_dataset(args.conversations, "conversations")}
    elif args.command == "import":
        quality = validate_dataset(args.ndr, "ndr")
        if quality["records"] != args.expected_ndr_count:
            raise ValueError("NDR record count does not match the configured source count")
        args.database.parent.mkdir(parents=True, exist_ok=True)
        report = import_ndr_dataset(args.ndr, WorkflowStore(args.database),
                                    IdempotencyJournal(args.database.with_suffix(".journal.sqlite3")))
    else:
        report = evaluate_conversations(
            args.conversations,
            use_agent=args.agent,
            split=args.split,
            seed=args.split_seed,
            rescued_count=args.rescued_count,
            messaging_cost=args.messaging_cost,
            agent_cost=args.agent_cost,
            reattempt_cost=args.reattempt_cost,
            rto_cost_saved=args.rto_cost_saved,
        )
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
