"""Conservative verification of observable shipment state, not proof of delivery."""

def action_state_matches(action: str, awb: str, payload: dict, snapshot: object) -> bool:
    if not isinstance(snapshot, dict) or snapshot.get("awb") != awb:
        return False
    if action == "convert_prepaid":
        return str(snapshot.get("payment_mode", "")).casefold() == "prepaid"
    if action == "opt_out":
        return snapshot.get("opted_out") is True
    if action == "rto":
        return str(snapshot.get("status", "")).casefold() == "rto"
    fields = {
        "schedule_reattempt": ("next_attempt", ("date", "slot")),
        "correct_address": ("address", ("line1", "landmark", "city", "pincode")),
    }
    if action not in fields:
        return False
    key, required = fields[action]
    observed = snapshot.get(key)
    return isinstance(observed, dict) and all(
        field in payload and field in observed and observed[field] == payload[field]
        for field in required
    )
