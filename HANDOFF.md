# Continuous handoff

## Current position

- Milestone: source-backed M2/M3/M5 continuation. Original tracker is now saved at `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`; per-ID evidence reconciliation is outstanding. Do not use the supplied 91–94 target as a completion claim without evidence.
- Eight enhancements: 0/8 verified; tracked separately in `ENHANCEMENTS.md`.
- Dataset commit `c7f29f7`; polite-close/split commit `775bec4`; reminder/escalation safeguard commit `7c8e545`; dashboard filters `0ac2c48`; dashboard pagination `e3839ce`; timestamp-derived outreach deadline `4e7aef2`; integrated SLA regression `3ba47f5`; multilingual policy guard `206c6f9`; full 300-record baseline `9221f86`; dataset/test continuity instructions `b247925`.
- Latest full regression after chat UI changes: `.venv\Scripts\python.exe -m pytest -q` -> **127 passed in 3.84s**. Targeted dashboard/E2E suite: **9 passed**.
- Latest bounded task: the deterministic no-refund/discount/free-delivery response guard now covers English, Hindi, Hinglish, and Tamil output terms; adversarial multilingual model-output tests pass.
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
- The supplied 133-checkpoint tracker is saved; per-checkpoint evidence reconciliation remains open. No 91+ completion claim has been established.
- TMS webhook auth/inbound schema undocumented.
- No live customer messaging provider; dashboard chat is local simulation and does not send WhatsApp messages.
- No production RTO/rescue/reattempt outcome, median resolution, throughput or cost measurement. Historical full TMS retrieval values are user-reported only.
- A deterministic split exists, but it was created post-hoc; an untouched evaluation set is still required for unbiased holdout claims.

## Exact next task

Next: commit the current simulated chat UI batch. Then implement persistent pending-action/confirmation state and a separately gated TMS action executor with mocked tests; do not perform live writes. In parallel, reconcile all 133 IDs in `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`; exact evaluator routes remain blocked until supplied. Preserve all 127 tests and the all-data evaluation caveat.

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
