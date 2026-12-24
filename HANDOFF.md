# Continuous handoff

## Current position

- Milestone: M2 continuation per owner; exact original checkpoint number unavailable because the 133-checkpoint tracker is missing. No original checkpoint is marked verified.
- Eight enhancements: 0/8 verified; tracked separately in `ENHANCEMENTS.md`.
- Dataset commit `c7f29f7`; baseline evaluation docs `c47ce23`. Current explicit abusive-close feature and updated requirement/evaluation docs are uncommitted pending final staged-content scan/commit.
- Latest full regression: `.venv\Scripts\python.exe -m pytest -q` -> **119 passed in 3.57s**. No failures or blocked tests.
- Completed bounded task: deterministic multilingual explicit-abuse guard, structured `abusive_customer` model intent, STOP precedence, one polite final reply, case closure and human-takeover suppression. The deterministic SHA-256 language/action split is implemented and tested.

## Verified work and data evidence

- Existing TMS pagination, typed adapters, per-key rate limiting, persistent idempotency, bounded retries, uncertain-write reconciliation and polling/event dedupe are preserved and tested with mocks. No live TMS writes/webhook registration.
- Read-only sandbox verified one NDR, shipment timeline/status and pincode schema; fixtures are sanitized under `tests/fixtures/`.
- SQLite workflow store persists case identifiers, language, brand, reason, messages, jobs and minimized audit actions. Authenticated dashboard/API supports case queue, conversation/audit, metrics, takeover and simulated turns.
- Original raw data remains local/ignored: 2,000 NDR events and 300 labelled conversations. Validation found no malformed JSON, duplicate IDs or top-level type errors. NDR preferred language is absent in 613 records; 21 conversations have zero turns.
- Import created 2,000 local workflow cases and 2,000 pending simulated outreach jobs. Repeat import: 0 new / 2,000 duplicates / 0 invalid. Only identifiers, language, brand and reason are imported; contact/address/item/conversation text is excluded from import journal/case rows.
- Pre-close baseline: rules 57.36% (152/265), local Ollama 66.42% (176/265), STOP/no-promise 32/32. These are not held-out scores. After the close action change, rules score is 51.32% (136/265), close_politely 0/20; current 300-record local-agent score not measured. See `EVALUATION.md`.
- Current local model on post-hoc 62-record partition: 61.82% (34/55); STOP/no-promise 7/7; p50 3,013ms/p95 4,384ms. The split is exploratory because all labels were inspected before it was created.

## Blockers and limits

- Exact 133-checkpoint tracker unavailable; no checkpoint percentage can be claimed.
- TMS webhook auth/inbound schema undocumented.
- No live customer messaging provider; all outbound channel operation is local simulation.
- No production RTO/rescue/reattempt outcome, median resolution, throughput or cost measurement. Historical full TMS retrieval values are user-reported only.
- A deterministic split exists, but it was created post-hoc; an untouched evaluation set is still required for unbiased holdout claims.

## Exact next task

Review and commit the polite-close/split code, tests and updated requirements/evaluation/handoff docs, excluding raw data, `.env`, runtime DBs and `docs/source/`. Next improve Hindi/close_politely on development records only; do not describe the post-hoc split as independent holdout evidence. Request new untouched labeled data only if available.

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
