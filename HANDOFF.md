# Continuous handoff

## Current position

- Current work: M2 workflow reliability and integrated local customer-resolution journey.
- Exact original checkpoint cannot be established; the authoritative 133-checkpoint tracker is still missing. Original checkpoints marked complete: **none**.
- Additional enhancements completed: **0/8**; do not begin counting them as original scope.
- Latest full regression: `.venv\Scripts\python.exe -m pytest -q` -> **112 passed in 3.18s** (2026-12-24).
- Targeted scheduler regression: `.venv\Scripts\python.exe -m pytest tests/unit/test_workflow_scheduler.py -q` -> **6 passed in 1.63s**.
- `git diff --check` passed after source/test edits.
- Dataset implementation commit: `c7f29f7` (`feat: import and evaluate local pilot datasets`). Aggregate evaluation/handoff docs are committed as `c47ce23`.

## Verified local implementation

- Existing TMS pagination, rate limiting and typed adapters preserved. Read-only sandbox schema checks verified NDR event, shipment status/timeline and pincode serviceability shapes; sanitized fixtures are under `tests/fixtures/`.
- SQLite idempotency journal, safe mocked write retries, uncertain-write reconciliation and persistent polling/webhook event deduplication are implemented. No live writes or webhook registration were made. Inbound webhook auth/event contract remains undocumented.
- Persistent workflow store atomically creates a case and immediate outreach job; leases recover after restart, retry backoff is present, duplicate scheduling reuses the initial outreach job, and STOP/takeover suppress automation.
- Authenticated FastAPI operations API and local dashboard support case views, histories, metrics, takeover and simulated turns. Messaging is simulated only; no real customer messaging provider is configured.
- `backend/app/workflow/agent.py` provides structured Ollama inference on loopback with `trust_env=False`, validated output and deterministic rules/template fallback. A synthetic local smoke run exercised the model; this is not gold-label evaluation. The rules fallback is not presented as LLM inference.
- Full journey tests exercise local NDR ingestion through scheduled simulated outreach, customer turn, intent/policy handling and persisted/dashboard-visible state.
- Original local pilot data validated and imported: 2,000/2,000 NDR records to the app workflow DB, yielding 2,000 cases and 2,000 pending simulated outreach jobs. The importer is idempotent and stores only NDR ID, AWB, language, brand and reason code. 300 labelled conversations are evaluated without persisting their text.
- Repeated real-data import returned 0 new / 2,000 duplicates / 0 invalid. Rules evaluation covered 265 mapped gold actions at 57.36% accuracy and 32/32 opt-out/no-promise checks; full language breakdown is in `EVALUATION.md`.
- Actual local Ollama agent evaluation: 66.42% (176/265); English 82.76%, Hindi 37.70%, Hinglish 60.26%, Tamil 87.18%; STOP/no-promise 32/32; inference p50 4,638ms/p95 7,414ms; 28/300 deterministic fallbacks. All 300 records are evaluation data, not held out.

## Evidence and limitations

- Latest complete test command/results are above. Tests use mocked TMS requests, sanitized fixtures and temporary local SQLite databases; they are not production benchmarks.
- Historical user-reported 2,000-record/40-page retrieval and 18 inline tests were not reproduced in this run.
- Original NDR and conversation datasets are available under `data/raw/` and validated; see `docs/DATASETS.md` and `EVALUATION.md`. Raw files remain untracked. The exact 133-checkpoint tracker remains unavailable.
- No production outcome claims: RTO reduction, contact SLA, rescue rate, median resolution and cost remain unevaluated against original data.
- Rules baseline: 57.36% (152/265). Local agent: 66.42% (176/265). 35 labels are not directly mapped. Hindi and close_politely remain weak; tune only with a documented split and separate held-out measurement.
- No live customer messages, shipment mutations, tenant creation, webhook registration or remote Git push.

## Main remaining requirements/blockers

- Recover original checkpoint tracker and map each original checkpoint to evidence; until then report source-backed requirement coverage only.
- Recover original datasets for actual preprocessing and held-out evaluation; do not fabricate gold labels.
- Obtain documented webhook auth/event schema before enabling ingestion at a live boundary.
- Configure/authorize a real messaging provider only when credentials/spec are available; local simulated channel is for demonstrations/tests.
- Continue original mandatory/stretch/bonus requirements and verify complete integrated scenarios; then establish original-scope baseline before the eight enhancements.

## Exact next task

Run full regression after the aggregate result update, commit the evaluation docs, and keep raw files/runtime DBs excluded. Next, improve Hindi and close_politely with a documented development/held-out split; do not reuse the 300-record baseline as holdout evidence.

## Continuation commands (PowerShell)

```powershell
Set-Location D:\Dellivery-NDR-Rescue
git status --short --branch
Get-Content .\HANDOFF.md
rg -n "Blocked|Verified|Implemented|pending" .\REQUIREMENTS.md .\PROGRESS.md
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
```
