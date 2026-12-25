"""Pure rescue-cost calculations."""

from __future__ import annotations

import math


def estimated_cost_per_rescue(
    *,
    rescued_count: int,
    messaging_cost: float = 0.0,
    agent_cost: float = 0.0,
    reattempt_cost: float = 0.0,
    rto_cost_saved: float = 0.0,
) -> float:
    """Return net rescue program cost per rescued shipment.

    Formula: (messaging + agent + reattempt - RTO cost avoided) / rescued_count.
    Costs may produce a negative result when avoided RTO cost exceeds spend.
    """
    if isinstance(rescued_count, bool) or not isinstance(rescued_count, int) or rescued_count <= 0:
        raise ValueError("rescued_count must be a positive integer")
    costs = {
        "messaging_cost": messaging_cost,
        "agent_cost": agent_cost,
        "reattempt_cost": reattempt_cost,
        "rto_cost_saved": rto_cost_saved,
    }
    for name, value in costs.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be numeric")
        if not math.isfinite(float(value)) or value < 0:
            raise ValueError(f"{name} must be a finite non-negative number")
    net = messaging_cost + agent_cost + reattempt_cost - rto_cost_saved
    return net / rescued_count
