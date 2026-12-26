"""Evidence-backed local pilot metrics. No raw customer fields are processed."""
from datetime import datetime, timezone
from statistics import median
import re

from backend.app.economics import estimated_cost_per_rescue

RECOVERY_ACTIONS = {"schedule_reattempt", "correct_address", "convert_prepaid"}


def _normalize_reason(value):
    if not isinstance(value, str) or not value.strip():
        return "UNKNOWN"
    return re.sub(r"[^A-Za-z0-9]+", "_", value.strip()).strip("_").upper() or "UNKNOWN"


def _top_values(cases, key, limit=3):
    counts = {}
    for case in cases:
        value = case.get(key)
        if not isinstance(value, str) or not value.strip():
            continue
        normalized = value.strip()
        counts[normalized] = counts.get(normalized, 0) + 1
    return [
        {"value": value, "count": count}
        for value, count in sorted(counts.items(), key=lambda item: (-item[1], item[0].casefold()))[:limit]
    ]


def _recommended_action(reason):
    normalized = reason.casefold()
    if "address" in normalized or "house" in normalized or "flat" in normalized:
        return "Prompt for missing house/flat number, landmark, city and pincode; validate address fields."
    if "unreachable" in normalized or "not_reachable" in normalized or "callback" in normalized:
        return "Prioritize a callback slot and schedule a reattempt within the configured outreach SLA."
    if "refus" in normalized or "rto" in normalized:
        return "Confirm the return preference and STOP/return handling; avoid an unnecessary reattempt."
    if "future" in normalized or "resched" in normalized:
        return "Offer callback/reattempt slots and confirm a permitted delivery date and time."
    if "cod" in normalized or "payment" in normalized:
        return "Confirm COD readiness or offer prepaid conversion with explicit confirmation."
    return "Review stored case evidence and route the customer to the most applicable rescue action."


def parse_time(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(timezone.utc) if parsed.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def shipment_observation(awb, snapshot):
    """Keep only recognized status and timestamped event codes, never details/PII."""
    if not isinstance(snapshot, dict) or snapshot.get("awb") != awb:
        raise ValueError("Shipment identity is missing or mismatched")
    shipment_status = str(snapshot.get("status", "")).strip().casefold()
    if shipment_status not in {"delivered", "rto", "ndr", "in_transit", "out_for_delivery", "pending", "cancelled"}:
        shipment_status = "unknown"
    timeline = []
    delivered = []
    source_events = snapshot.get("timeline")
    for item in source_events if isinstance(source_events, list) else []:
        if not isinstance(item, dict):
            continue
        timestamp = parse_time(item.get("at"))
        event = str(item.get("event", "")).strip().casefold()
        # Restrict event values to a small known vocabulary: no raw free-text logs.
        allowed = {"ndr_created", "scan", "delivered", "rto", "reattempt_scheduled",
                   "address_updated", "payment_mode_updated", "opt_out", "out_for_delivery",
                   "in_transit", "shipment_created"}
        if timestamp is None:
            continue
        if event == "delivered":
            delivered.append(timestamp)
        timeline.append({"at": timestamp.isoformat(), "event": event if event in allowed else "other"})
    timeline.sort(key=lambda item: item["at"])
    return {
        "status": shipment_status,
        "delivered_at": max(delivered).isoformat() if shipment_status == "delivered" and delivered else None,
        "timeline": timeline[-100:],
    }


def summarize(cases, outreach, resolutions, dispatches, observations, jobs, now,
             *, messaging_cost=0.0, agent_cost=0.0, reattempt_cost=0.0, rto_cost_saved=0.0):
    # Shipment-level counts use the latest local NDR case by creation timestamp;
    # a shipment is never counted twice in the same KPI.
    latest = {}
    for case in sorted(cases, key=lambda c: (c["created_at"], c["ndr_id"])):
        latest[case["awb"]] = case
    selected = list(latest.values())
    outreach_by_case = {r["ndr_id"]: r["first_outreach"] for r in outreach}
    resolution_by_case = {r["ndr_id"]: r["resolved_at"] for r in resolutions}
    dispatch_by_case = {}
    for d in dispatches:
        if d["action"] not in RECOVERY_ACTIONS:
            continue
        # Use the time at which TMS state was explicitly verified, not an accepted POST.
        checked = parse_time(d["updated_at"])
        if checked is not None:
            dispatch_by_case.setdefault(d["ndr_id"], []).append(checked)
    observed = {r["ndr_id"]: r for r in observations}
    contacted = sum(c["ndr_id"] in outreach_by_case for c in selected)
    on_time = late = unknown_deadline = pending_deadline = 0
    resolution_minutes = []
    eligible = checked_count = rescued = 0
    for c in selected:
        nid = c["ndr_id"]
        deadline = parse_time(c["outreach_deadline_at"])
        sent = parse_time(outreach_by_case.get(nid))
        if deadline is None:
            unknown_deadline += 1
        elif sent is not None:
            if sent <= deadline:
                on_time += 1
            else:
                late += 1
        else:
            if now > deadline:
                late += 1
            else:
                pending_deadline += 1
        if c["state"] == "resolved":
            start, finish = parse_time(c["created_at"]), parse_time(resolution_by_case.get(nid))
            if start and finish and finish >= start:
                resolution_minutes.append((finish - start).total_seconds() / 60)
        recovery_times = dispatch_by_case.get(nid, [])
        if recovery_times:
            eligible += 1
            obs = observed.get(nid)
            if obs is not None:
                checked_count += 1
                delivered = parse_time(obs["delivered_at"])
                if obs["status"] == "delivered" and delivered and any(t <= delivered for t in recovery_times):
                    rescued += 1
    cost_per_rescue = None
    if rescued:
        cost_per_rescue = estimated_cost_per_rescue(
            rescued_count=rescued,
            messaging_cost=messaging_cost,
            agent_cost=agent_cost,
            reattempt_cost=reattempt_cost,
            rto_cost_saved=rto_cost_saved,
        )
    scheduled_nids = {
        d["ndr_id"] for d in dispatches
        if d.get("action") in RECOVERY_ACTIONS
    }
    rescued_nids = set()
    for nid in dispatch_by_case:
        obs = observed.get(nid)
        if obs is not None:
            delivered = parse_time(obs["delivered_at"])
            if obs["status"] == "delivered" and delivered and any(
                checked <= delivered for checked in dispatch_by_case[nid]
            ):
                rescued_nids.add(nid)

    reason_groups = {}
    for case in cases:
        reason = _normalize_reason(case.get("reason_code"))
        group = reason_groups.setdefault(reason, [])
        group.append(case)
    root_cause_intelligence = []
    case_total = len(cases)
    for reason in sorted(reason_groups, key=lambda value: (-len(reason_groups[value]), value)):
        group = reason_groups[reason]
        nids = {case["ndr_id"] for case in group}
        root_cause_intelligence.append({
            "reason_code": reason,
            "total": len(group),
            "share_pct": round(100 * len(group) / case_total, 2) if case_total else 0.0,
            "outcomes": {
                "escalated": sum(case.get("state") == "escalated" for case in group),
                "opted_out": sum(bool(case.get("opted_out")) for case in group),
                "human_takeover": sum(bool(case.get("human_takeover")) for case in group),
                "scheduled": sum(case["ndr_id"] in scheduled_nids for case in group),
                "rescued": sum(case["ndr_id"] in rescued_nids for case in group),
            },
            "top_brands": _top_values(group, "brand"),
            "top_languages": _top_values(group, "language"),
            "recommended_action": _recommended_action(reason),
        })
    return {
        "case_count": len(cases),
        "shipment_count": len(selected),
        "open": sum(c["state"] == "open" for c in cases),
        "resolved": sum(c["state"] == "resolved" for c in cases),
        "escalated": sum(c["state"] == "escalated" for c in cases),
        "opted_out": sum(bool(c["opted_out"]) for c in cases),
        "contacted_shipments": contacted,
        "resolved_shipments": sum(c["state"] == "resolved" for c in selected),
        "contact_channel": "local_simulation",
        "outreach_sla_on_time": on_time,
        "outreach_sla_late": late,
        "outreach_sla_pending": pending_deadline,
        "outreach_sla_unknown": unknown_deadline,
        "median_resolution_minutes": round(median(resolution_minutes), 2) if resolution_minutes else None,
        "resolution_sample_size": len(resolution_minutes),
        "rescue_eligible_shipments": eligible,
        "rescue_checked_shipments": checked_count,
        "rescued": rescued if checked_count else None,
        "rescued_percentage": round(100 * rescued / eligible, 2) if checked_count and eligible else None,
        "cost_per_rescued_shipment_inr": round(cost_per_rescue, 2) if cost_per_rescue is not None else None,
        "root_cause_intelligence": root_cause_intelligence,
        "targets": {
            "rto_rate_baseline_pct": 31,
            "rto_rate_target_pct": 24,
            "reattempt_success_target_pct": 70,
            "median_resolution_target_hours": 2,
            "cost_per_rescued_target_inr": 10,
        },
        "pending_jobs": sum(j["state"] == "pending" for j in jobs),
        "overdue_jobs": sum(j["state"] == "pending" and (parse_time(j["due_at"]) or now) <= now for j in jobs),
        "note": "Contact is simulated. Rescue is a lower-bound observed delivery-after-verified-intervention rate, not causal attribution. Unchecked shipments are not assumed delivered.",
    }
