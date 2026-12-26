# Additional innovation features

Statuses below are implementation evidence, not unsupported completion claims. Track enhancement status separately from the original 133 checkpoints.

| # | Feature | Status |
|---:|---|---|
| 1 | Rescue Probability Engine | **Missing**; no rescue-probability model or live score endpoint/UI is implemented. |
| 2 | Intelligent SLA Scheduler | **Partial**; deterministic reminder/escalation scheduling and outreach deadlines exist in `backend/app/workflow/scheduler.py`, `store.py`, and `service.py`, but it is not probability/prioritization-driven. |
| 3 | Synthetic Customer Simulation Lab | **Partial**; local simulated turns, `POST /api/cases/{ndr_id}/simulate-turn`, React chat, and synthetic journeys exist, but this is not a full scenario/batch simulation lab. |
| 4 | Counterfactual Strategy Comparison | **Missing**; no counterfactual engine or comparison API/UI is implemented. |
| 5 | Live Decision Trace | **Partial**; case audit/provider and conversation evidence are exposed through `backend/app/main.py`, `workflow/store.py`, and React, but there is no unified live decision-trace product surface. |
| 6 | Root-Cause Intelligence | **Done**; deterministic stored-case aggregation is implemented in `backend/app/workflow/operations_metrics.py` (`summarize()`), exposed through `/api/metrics`, and rendered in `frontend/react/src/main.jsx`. It groups normalized reason codes and reports shares, outcomes, top brands/languages, and deterministic recommendations; it is not ML-trained. |
| 7 | Business Impact Simulator | **Done**; interactive modeled what-if controls are implemented in `frontend/react/src/main.jsx`; calculations use monthly volume, rescue rate, outreach cost, and RTO/re-attempt cost saved, with API/live metrics as seeds. Outputs are explicitly labeled modeled estimates, not realized revenue. |
| 8 | Failure Injection Lab | **Partial**; uncertain-write/lost-response behavior and reconciliation exist and are tested, but there is no dedicated operator-facing failure-injection lab. |
