# Continuous handoff

## Live TMS sync task - 2026-12-28
- Started: harden request-time TMS configuration, complete documented NDR pagination, and expose actionable sync failures without weakening operator/write gates.
- Completed: TMS base URL/key are read on each request; URL/path joining is validated; sync traverses `next_page` for open and closed records without a page cap and DB idempotency remains in place. UI reports fetched/created/duplicate counts and displays actionable backend errors.
- Verification: focused API/client tests passed (38); full suite passed (306 tests, 10 subtests); production React build passed; unit pagination retrieved 2,000 fake test records across 40 pages. No live sync or TMS write was attempted because `TMS_BASE_URL`/`TMS_API_KEY` are absent from environment and no `.env` exists.
- `TMS_WRITES_ENABLED` still gates confirmed operator dispatch and simulated STOP opt-out writes only; it does not gate read-only `POST /api/sync`. `OPS_API_TOKEN` checks and evaluator router behavior remain unchanged.
- User authorized pushing this task; implementation commit `84574c3a1fe67718b4a18d7fac668ff7751b2ed6` was pushed to `origin/main`.
- The referenced `docs/source/tms_api_docs.html` and `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md` are absent from this checkout; endpoint behavior is being constrained to the checked-in TMS client/schema/tests.

## Block 5 start - 2026-12-26
- Wiring per-brand configuration into live replies/escalation and rescue economics into operations metrics/dashboard.
- Completed: brand-aware live reply drafts/reminders, cost-per-rescue operations metric/dashboard KPI, and React zero-filter-result messaging.
- React bundle rebuilt; targeted suite 26 passed; full suite 289 passed, 10 subtests passed.

## Block 3 start - 2026-12-25
- Implementing stretch goals G2 per-brand configuration and G1 cost-per-rescue helper.
- Existing evaluator contracts and restricted files remain unchanged.
- Completed: safe per-brand defaults/overrides and pure cost-per-rescue helper wired into optional pilot reporting.
- Targeted stretch-goal/pilot suite: 17 passed. Full regression: 287 passed, 10 subtests passed.

## Block 1 start - 2026-12-25
- Implementing official evaluator endpoints from the current request contract, gated behind `EVAL_ENDPOINTS_ENABLED` (default false).
- Baseline requested: commit `4bb42f5` (251 passed, 10 subtests). Repository status includes pre-existing untracked source brief/documentation files; preserve them.
- No `.env`, `data/raw/`, `*.sqlite3`, live TMS writes, or GitHub push will be performed.
- Completed: isolated evaluator TMS client/session routing, persistent write fencing/lost-response reconciliation, and fake-HTTP endpoint tests.
- Targeted evaluator suite: 8 passed. Full regression: 259 passed, 10 subtests passed.

## Block 2 - 2026-12-25
- Added house/flat number validation to address requests and clear parameter follow-up.
- Added synthetic cross-layer evaluator journeys for English, Hinglish, Hindi, Tamil, address correction, reschedule, prepaid, RTO and STOP.
- Targeted address/evaluator/E2E suite: 45 passed. Full regression: 275 passed, 10 subtests passed.
- No live TMS writes or restricted files were used or modified.

## Current position

- Milestone: M3/M4 conversation-to-action integration, with M5 dashboard work in place. The original tracker is saved at `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md` and all 133 IDs have evidence-backed statuses in `PROGRESS.md`: 71 locally/sandbox verified (53.38%), 11 fully complete, 39 partial, 12 externally blocked, 11 not started. The 91/133 target is not met.
- Eight enhancements: 0/8 verified; tracked separately in `ENHANCEMENTS.md`.
- Dataset commit `c7f29f7`; polite-close/split commit `775bec4`; reminder/escalation safeguard commit `7c8e545`; dashboard filters `0ac2c48`; dashboard pagination `e3839ce`; timestamp-derived outreach deadline `4e7aef2`; integrated SLA regression `3ba47f5`; multilingual policy guard `206c6f9`; full 300-record baseline `9221f86`; dataset/test continuity instructions `b247925`.
- Latest full regression: `.venv\Scripts\python.exe -m pytest -q` -> **204 passed in 6.03s**. Targeted agent suite: **14 passed**.
- Latest bounded task: verified checkpoint 081 prompt injection protection by ensuring that deterministic rules-based fallback triggers on invalid model output (including potential injection-induced schema violations), and that untrusted customer content is explicitly delimited in the agent prompt. All 204 tests passed.
- Latest bounded task: persistent customer confirmation now gates operator-authenticated TMS dispatch; writes remain disabled unless `TMS_WRITES_ENABLED=true`. Targeted tests: 17 passed; full suite: 130 passed.
- Latest commit: `1090bae docs: reconcile checkpoint progress and handoff`. Previous functional commit: `3091f1f feat: gate confirmed customer actions through TMS`.
- Latest bounded task: checkpoint 031 customer-unreachable/unavailable resolution workflow implemented with intent detection and SCHEDULE_REATTEMPT action mapping in `backend/app/workflow/intent.py`. New `Intent.CUSTOMER_UNAVAILABLE` enum value added, detection patterns for multilingual "customer unreachable/unavailable" expressions, and mapping to schedule reattempt action.
- Local config continuity: retain the existing root `.env` (ignored by Git). Variable names and safe defaults are listed in `.env.example`; setup notes are in `README.md`. TMS uses `TMS_BASE_URL`/`TMS_API_KEY`, operator authentication uses `OPS_API_TOKEN`, and local Ollama uses `OLLAMA_MODEL`. Secret values were not inspected or committed.
- Latest bounded task: workflow outreach jobs now use `attempted_at + 30 minutes` for incoming TMS and local dataset records; timezone-naive source timestamps are interpreted as IST, store deadlines must be timezone-aware, and missing timestamps retain immediate scheduling. The integrated API sync journey asserts the persisted deadline.
- Latest bounded task completed: dashboard case search, filters and usable previous/next pagination; targeted API suite passes 8 tests and full regression passes.
- Persistent reminder-before-escalation guard remains verified; targeted scheduler suite passed 9 tests.
- Completed bounded task: deterministic multilingual explicit-abuse guard, structured `abusive_customer` model intent, STOP precedence, one polite final reply, case closure and human-takeover suppression. The deterministic SHA-256 language/action split is implemented and tested.

## Verified work and data evidence

- Existing TMS pagination, typed adapters, per-key rate limiting, persistent idempotency, bounded retries, uncertain-write reconciliation and polling/event dedupe are preserved and tested with mocks. No live TMS writes/webhook registration.
- Read-only sandbox verified one NDR, shipment timeline/status and pincode schema; fixtures are sanitized under `tests/fixtures/`.
- SQLite workflow store persists case identifiers, language, brand, reason, messages, jobs and minimized audit actions. Authenticated dashboard/API supports search by NDR/AWB and filtering by state, brand, reason, language, opt-out and takeover, with bounded pagination, conversation/audit, metrics, takeover and simulated turns.
- Original raw data remains local/ignored: 2,000 NDR events and 300 labelled conversations. Validation found no malformed JSON, duplicate IDs or top-level type errors. All 2,000 NDR attempt timestamps parsed as timezone-aware ISO timestamps; NDR preferred language is absent in 613 records; 21 conversations have zero turns.
- Import created 2,000 local workflow cases and 2,000 pending simulated outreach jobs. Repeat import: 0 new / 2,000 duplicates / 0 invalid. Only identifiers, language, brand and reason are imported; contact/address/item/conversation text is excluded from import journal/case rows.
- Pre-close baseline: rules 57.36% (152/265), local Ollama 66.42% (176/265), STOP/no-promise 32/32. After the close action change, rules score is 51.32% (136/265); current local Ollama all-300 score is 60.00% (159/265), 32/32 explicit policy checks, p50 2,752 ms/p95 4,387 ms. This all-data run is not held out. See `EVALUATION.md`.
- Current local model on post-hoc 62-record partition: 61.82% (34/55); STOP/no-promise 7/7; p50 3,013ms/p95 4,384ms. The split is exploratory because all labels were inspected before it was created.
- Escalation now requires reminder delivery or a prior due reminder job; failure retries leave case open; same-time jobs claim reminders first; operator takeover/STOP suppress escalation.

## Blockers and limits

- Two required evaluator endpoint paths/request/response contracts and evaluator-supplied credential propagation are absent from the supplied authoritative docs; do not invent them.
- The tracker has been reconciled. Current evidence is 71/133 locally/sandbox verified; no 91+ completion claim has been established.
- TMS webhook auth/inbound schema undocumented.
- No live customer messaging provider; dashboard chat is local simulation and does not send WhatsApp messages.
- No production RTO/rescue/reattempt outcome, median resolution, throughput or cost measurement. Historical full TMS retrieval values are user-reported only.
- A deterministic split exists, but it was created post-hoc; an untouched evaluation set is still required for unbiased holdout claims.

## Exact next task

Next: improve mandatory conversation parameter extraction and address/pincode recovery with targeted tests; then run full regression. Evaluator endpoint/credential contracts remain blocked. Keep live TMS writes disabled, preserve all 130 tests and do not claim scheduled delivery as a rescue.

## Continuation commands (PowerShell)

```powershell
Set-Location D:\Dellivery-NDR-Rescue
git status --short --branch
Get-Content .\HANDOFF.md
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot validate
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot evaluate
git diff --check
```
## Manual security batch - 2026-12-25
- Checkpoints 077-078: external provider privacy boundary implemented.
- Checkpoint 081: injection detection and safe escalation implemented; broader adversarial verification remains pending.
- Targeted security and agent tests: 23 passed.
- Full regression: 213 passed in 12.64 seconds.
- Next priority: mandatory conversation-to-action workflows.
## Mandatory conversation batch - 2026-12-25
- Corrected multilingual intent expressions.
- Extended mandatory NDR scenario handling.
- Improved pending-action switching.
- Corrected abuse handling and preserved STOP priority.
- Targeted tests: 21 passed.
- Full regression: 226 passed.
- Next: mandatory TMS action verification.

## Scheduler lifecycle batch
- APScheduler drives existing persistent queue; message/retry claim fencing tested.
- Targeted and full regression passed. Automatic follow-up policy, escalation fencing, SLA persistence and TMS read-back remain pending.

## Scheduler lifecycle batch
- Automatic follow-up policy, atomic escalation and source-derived SLA deadline added.
- Targeted and full regression passed. Historical SLA backfill and TMS read-back remain pending.

## TMS verification and dispatch safety batch
- Checkpoints 025–026, 058–063: persistent per-action/per-shipment dispatch claim, explicit read-back verification, read-only reconciliation, stale completion fencing; mocked/local evidence.
- Accepted but unverified writes escalate; a verified action is not proof of delivery. In-flight/crash-ambiguous claims remain blocked for operator investigation. No live TMS writes performed. Historical checkpoint totals require reconciliation.
- Full regression: 237 passed.
- Next mandatory batch: evaluator contracts and end-to-end submission flow; then dashboard and deployment.

## Submission frontend and engineering batch
- React/Vite/Tailwind/Recharts/Lucide dashboard at /ui/; legacy dashboard preserved at /. Production build verified locally. Checkpoints 064–076, 095, 099–100, 104: implemented locally as applicable; actual browser walkthrough, hosted deployment, external CI run, and exact evaluator contracts remain pending.
- Full regression: 238 passed.
- GitHub Actions and Docker configurations added; no remote push or paid service. Docker image and public deployment have not been verified. See docs/SUBMISSION_RUN.md.

## Operations metrics and shipment timeline batch
- Checkpoints 067, 070–073, 074–076: sanitized, operator-authenticated read-only TMS shipment timeline; deduplicated local simulated outreach/resolution metrics; contact deadline metrics; median resolution time; post-verified-intervention delivery count and conservative rate with evidence coverage.
- Explicit delivered status and timezone-aware delivery event after verified recovery action required. No live rescue, real WhatsApp contact, or causation claimed. Exact evaluator contracts remain blocked.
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
