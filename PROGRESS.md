# Original checkpoint tracker status

## Block 5 and Block 6 documentation update - 2026-12-26
- Full pytest regression: **289 passed, 10 subtests passed**.
- `backend/app/eval_router.py` implements the environment-gated `/api/eval/conversations` endpoints and isolated per-session TMS credentials.
- Block 4/5: per-brand `brands.py` configuration is wired into live replies/reminders; `cost_per_rescued_shipment_inr` is exposed in operations metrics and the React KPI; React empty-filter searches show "No matching cases found."
- A reproduced read-only/live-read TMS sync completed 40 pages / 2,000 records with 4 transient HTTP 500 responses recovered by backoff (no live writes).

## Block 3 stretch goals - 2026-12-25
- G2: safe per-brand configuration added with neutral single-brand defaults and validated overrides.
- G1: pure estimated cost-per-rescue helper added and optionally wired to pilot reporting.
- Targeted suite: 17 passed. Full suite: 287 passed, 10 subtests passed.

## Block 1 evaluator batch - 2026-12-25
- Added environment-gated evaluator conversation/message endpoints and isolated per-session TMS credentials.
- Added persistent idempotency/lost-response read-only reconciliation to isolated TMS writes.
- Targeted evaluator tests: 8 passed. Full suite: 259 passed, 10 subtests passed.
- No live TMS writes, `.env`, `data/raw/`, or `*.sqlite3` repository files were used or modified.

## Block 2 address and cross-layer journey batch - 2026-12-25
- `AddressRequest.line1` now requires a recognizable house/flat number; parameter collection provides clear follow-up.
- Synthetic cross-layer journeys cover multilingual evaluator turns and key rescue actions with mocked isolated TMS clients.
- Targeted suite: 45 passed. Full suite: 275 passed, 10 subtests passed.

**Authoritative tracker received and reconciled:** all original IDs and descriptions are saved in `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md` (133 numbered checkpoints). Each ID has an evidence-backed status below. Mocked, locally tested, sandbox-verified and externally verified evidence remain distinct.

| Measure | Evidence-based status |
|---|---|
| Original checkpoints verified locally/sandbox | **71/133 (53.38%)** across COMPLETE, TESTED LOCALLY, and SANDBOX VERIFIED statuses |
| Original checkpoints fully COMPLETE | **11/133**; see status lists below |
| Remaining checkpoint statuses | 39 partially implemented; 12 externally blocked; 11 not started; these sum with 71 verified to 133 |
| Immediate target | 91/133 (68.42%); not reached. No unsupported statuses were upgraded to meet the target |
| Additional enhancements | 0/8 verified; separate tracker at `ENHANCEMENTS.md` |
| Latest full regression | 289 passed, 10 subtests passed (`.venv\Scripts\python.exe -m pytest -q`) |
| Current milestone | M3/M4 conversation-to-action integration; next workflow-specific checkpoint is 031 (partially implemented) |

## Original checkpoint reconciliation

The user-provided original tracker remains unchanged at `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`. The following ID sets assign a status to each ID; the evidence key below gives the source/tests and relevant commits. `TESTED LOCALLY` and `SANDBOX VERIFIED` are verified evidence levels, not claims of production completion.

| Status | Checkpoint IDs |
|---|---|
| COMPLETE | 001–006, 010, 089–091, 094 |
| TESTED LOCALLY | 013–016, 019–022, 024–026, 028–030, 037–040, 043–044, 047, 049, 053–057, 059, 061, 063–066, 068–069, 071, 074, 076, 079–080, 082–088, 092, 095, 098, 106–107, 110, 112, 124–125 |
| SANDBOX VERIFIED | 009, 011–012, 122 |
| PARTIALLY IMPLEMENTED | 007, 017–018, 023, 031–036, 041–042, 045–046, 048, 050–052, 058, 062, 067, 070, 072–073, 075, 077–078, 081, 093, 099, 101, 104, 108–109, 123, 126–127, 129, 131 |
| EXTERNALLY BLOCKED | 008, 027, 060, 096–097, 102–103, 111, 118–121 |
| NOT STARTED | 100, 105, 113–117, 128, 130, 132–133 |

Evidence key:

- **Discovery (001–006):** `docs/discovery.md`, `docs/source/client_brief.md`, `docs/source/kickoff_transcript.md`, and source-backed discovery commit `b93b5a5`. Checkpoint 007 remains partial because the original two-page formatting requirement has not been verified.
- **TMS reads/reliability (009–029):** `backend/app/integrations/tms/client.py`, `pagination.py`, `rate_limiter.py`, `idempotency.py`, and `events.py`; tests `test_tms_client.py`, `test_tms_pagination.py`, `test_tms_rate_limiter.py`, `test_tms_idempotency.py`, `test_tms_events.py`; relevant TMS batch commit `0d955e9`. Sandbox reads verified one NDR, shipment/timeline and pincode schemas. The 2,000-record live retrieval remains historical/user-reported, not reproduced.
- **Conversation/action flow (030–063):** `backend/app/workflow/agent.py`, `intent.py`, `service.py`, `store.py`, `scheduler.py`, `main.py`; tests `test_workflow_agent.py`, `test_workflow_intent.py`, `test_workflow_store.py`, `test_workflow_scheduler.py`, `test_workflow_service.py`, `test_tms_writes.py`, and `test_operations_api.py`; current action integration commit `3091f1f`, AI policy commit `206c6f9`. All TMS write tests use mocks. No live shipment mutation or actual post-write shipment verification was performed.
- **Operations/customer interface (064–076, 095, 099):** `frontend/index.html`, `backend/app/main.py`; `test_operations_api.py` and `test_local_rescue_journey.py`; commits `0c87f8e`, `3091f1f`. This is an authenticated operations UI with a local simulated customer chat, not a live WhatsApp integration. Shipment timeline visualization, contacted/rescue/time-to-resolution metrics and full journey coverage remain partial.
- **Safety/configuration (077–088, 101):** `agent.py`, `intent.py`, `.env.example`, `.gitignore`; `test_workflow_agent.py`, `test_operations_api.py`, `test_pilot_evaluation.py`; policy commit `206c6f9`, action commit `3091f1f`. Prompt text labels customer content untrusted and typed outputs are validated, but explicit phone/address masking and adversarial prompt-injection test coverage remain incomplete.
- **Engineering/evaluator (089–105):** `README.md`, `ARCHITECTURE.md`, `docs/DATABASE.md`, `backend/app/main.py`, `backend/app/workflow/store.py`; database/test evidence above, action commit `3091f1f`. Two evaluator endpoint paths/schemas and per-evaluator credential propagation are absent from supplied authoritative docs, so 096–097 are blocked. Deployment/accessibility and public-repository publication were not performed.
- **Evaluation (106–112):** `backend/app/evaluation/pilot.py`, tests `test_pilot_evaluation.py`, original local dataset aggregates in `EVALUATION.md`; dataset commit `c7f29f7`, full model baseline commit `9221f86`. Action accuracy is measured across all 300 records with 265 mapped outcomes. Parameter accuracy, reason-level AI results and cost per verified delivery are not established.
- **Brand/voice/bonus/walkthrough (113–133):** Pincode support is `client.validate_pincode` and address validation in `test_tms_writes.py`; script support is in `intent.py`/`replies.py` and language tests. No zero-cost voice provider or brand-specific source profile values were supplied. Owner walkthrough and deployment have not been performed.

## Source-backed implementation coverage (not checkpoint count)

| Requirement area | Current evidence/status |
|---|---|
| TMS reads/writes, pagination, rate limit, retries and persistent idempotency | Implemented and unit-tested with mocked HTTP; one NDR/shipment/pincode schema set verified read-only in sandbox; no live writes |
| Event ingestion and persistence | SQLite event journal, polling fallback, shared dedupe, cases/conversations/jobs and leases implemented; restart/dedupe tests pass |
| Customer resolution journey | Local simulated outreach, timestamp-derived 30-minute contact deadline, inbound turns, policy handling, human takeover, STOP, localized polite close and dashboard state implemented; no real messages |
| Conversation-to-TMS action | Pending action and customer confirmation persist; operator-authenticated action dispatch uses typed existing TMS methods and requires `TMS_WRITES_ENABLED=true`; tests mock dispatch, uncertain writes escalate; no live write performed |
| Reminder/escalation safety | Escalation requires reminder; reminder failure retries without escalation; same-time reminder runs first; takeover/opt-out suppress escalation |
| AI integration | Structured local Ollama agent and deterministic guards/fallback; current full 300-record run: 60.00% (159/265 mapped action accuracy), 32/32 explicit policy checks, p50 2,752 ms/p95 4,387 ms; not an independent holdout |
| Original datasets | 2,000 NDR/300 conversations validated; 2,000 workflow cases and jobs imported; repeat import yields 2,000 duplicates; raw data excluded from Git |
| Gold outcome evaluation | Pre-change rules 57.36%, local agent 66.42% over 265 mapped labels. Current rules 51.32%; current agent exploratory 61.82% (34/55) on 62-record post-hoc split |
| Dashboard | Authenticated searchable/paginated case queue; local WhatsApp-style simulated conversation view, audit events, metrics and takeover; no live WhatsApp provider; API covered by TestClient |
| Evaluator endpoints | `backend/app/eval_router.py` implements the environment-gated `/api/eval/conversations` contracts with isolated per-session TMS credentials; live TMS writes remain disabled and tested with mocks |
| Production/deployment targets | Not production-verified; no RTO, rescue, reattempt success, business latency or cost claims |
| Webhook/live messaging | Auth/event schema undocumented; live messaging provider unavailable; local simulated channel only |

## Latest test evidence

Command: `.venv\Scripts\python.exe -m pytest -q`

Result: **289 passed, 10 subtests passed**. Includes evaluator endpoints, persistent multi-turn confirmation, gated TMS dispatch, uncertain-write escalation, the local simulated customer chat interface, multilingual policy guards, timestamp-derived outreach deadline, brand live wiring, rescue-cost metrics, dashboard filters/search/pagination and prior TMS/workflow regression.

Dataset quality, aggregate outcomes and model-version boundaries are documented in `EVALUATION.md`. Raw sources and runtime SQLite files remain ignored.

## Next task

Continue source-backed original requirements and end-to-end testing. The 300-record split is post-hoc, so obtain a fresh untouched labelled set before claiming holdout performance. Improve Hindi/close_politely only with development data and preserve current baselines.


### Manual security batch
077–078: external provider boundary now sends fixed-vocabulary intent/language signals only; raw conversation stays local. 081: explicit injection patterns escalate before inference; not comprehensive adversarial coverage. All three remain partial pending local verification and broader acceptance evidence.

## TMS verification and dispatch safety batch
- Checkpoints 025–026, 058–063: persistent per-action/per-shipment dispatch claim, explicit read-back verification, read-only reconciliation, stale completion fencing; mocked/local evidence.
- Accepted but unverified writes escalate; a verified action is not proof of delivery. In-flight/crash-ambiguous claims remain blocked for operator investigation. No live TMS writes performed. Historical checkpoint totals require reconciliation.
- Full regression: 237 passed.
- Next mandatory batch: evaluator contracts and end-to-end submission flow; then dashboard and deployment.

## Submission frontend and engineering batch
- React/Vite/Tailwind/Recharts/Lucide dashboard at /ui/; legacy dashboard preserved at /. Production build verified locally. Checkpoints 064–076, 095, 099–100, 104: implemented locally as applicable; actual browser walkthrough, hosted deployment and external CI run remain pending. Environment-gated evaluator endpoints are implemented in `eval_router.py`.
- Full regression: 238 passed.
- GitHub Actions and Docker configurations added; no remote push or paid service. Docker image and public deployment have not been verified. See docs/SUBMISSION_RUN.md.

## Operations metrics and shipment timeline batch
- Checkpoints 067, 070–073, 074–076: sanitized, operator-authenticated read-only TMS shipment timeline; deduplicated local simulated outreach/resolution metrics; contact deadline metrics; median resolution time; post-verified-intervention delivery count and conservative rate with evidence coverage.
- Explicit delivered status and timezone-aware delivery event after verified recovery action required. No live rescue, real WhatsApp contact, or causation claimed. Environment-gated evaluator endpoints are implemented; live channel/TMS-write outcomes remain governed by mocks and write gates.
- Full regression: 244 passed.
- Next: React/Vite/Tailwind dashboard and submission deployment path.

## Latest submission reconciliation

Baseline `abbf3ba`: 83/133 locally evidenced; 29 partial; 12 external dependencies; 9 not verified/not started. See reports/submission-progress.md. Dataset membership 2000/2000; 300 labelled conversations; current rules accuracy 62.64%. This supersedes historical counts and is not production verification.

## Source dataset SLA repair
- Import now persists the attempt timestamp plus 30-minute outreach deadline. Read-only preview and transactional backfill repair missing deadlines, match AWB, preserve existing conflicting deadlines, and leave jobs/messages untouched.
- Full regression: 248 passed. No live TMS writes.

## Read-only browser verification
- Baseline: `c2d18ce`. Chromium verified authenticated React queue, SLA metrics, two-page navigation, case search, conversation detail, timeline and audit panels.
- Checkpoints 064–067, 074–076, 099: additional read-only browser evidence. No browser customer replies, takeover, live TMS writes or shipment outcome verification.

## Synthetic customer-to-TMS journeys
- Baseline: `988e496`. Three cross-layer tests passed: customer-confirmed prepaid conversion with typed read-back, STOP dispatch with persistent suppression, and lost-response retries with a stable idempotency key, read-back and escalation.
- Full regression: 251 passed. Covers local evidence for M3/M4/M6, especially checkpoint range 53–63. No live TMS writes, WhatsApp messages, external evaluator verification or real delivery outcome claims.
- Test-only fake TMS HTTP transport, temporary SQLite workflow and idempotency databases, with remote socket connections blocked during the journeys.
- Authoritative checkpoint status counts remain unchanged pending ID-by-ID reconciliation.
