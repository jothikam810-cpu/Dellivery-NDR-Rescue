# Dellivery NDR Rescue
## Live Demo
- **App:** https://dellivery-ndr-rescue-production-8340453f.up.railway.app/
- **UI Route:** https://dellivery-ndr-rescue-production-8340453f.up.railway.app/ui/
- **Operator Token:** `demo-ops-2026`

This repository is an in-progress pilot project. Read [`docs/discovery.md`](docs/discovery.md), the authoritative source documents under `docs/source/`, and [`HANDOFF.md`](HANDOFF.md). The original 133-checkpoint tracker is [`docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`](docs/source/ORIGINAL_CHECKPOINT_TRACKER.md). Raw pilot datasets remain local under ignored `data/raw/`.

## Python environment

The existing Windows virtual environment is `.venv` (Python 3.13.6). From PowerShell:

```powershell
Set-Location D:\Dellivery-NDR-Rescue
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest
```

The permanent local suite currently passes **296 passed, 10 subtests passed** using mocked HTTP responses, sanitized fixtures, and temporary local SQLite fixtures. A minimal read-only sandbox verification was performed; this is not an end-to-end production validation. Do not use real customer records or live TMS writes for testing.

## Configuration and secrets

`.env.example` lists configuration names. Keep working credentials and tenant configuration in the ignored local `.env`; never commit or print secret values. The TMS client reads and validates `TMS_BASE_URL` and `TMS_API_KEY` at request time, sends the key as a Bearer token, and defaults to a 30-second request timeout. NDR sync follows the documented `next_page` field for both `open` and `closed` NDRs and imports the complete paginated result. Evaluator/TMS names are `EVAL_ENDPOINTS_ENABLED`, `TMS_WRITES_ENABLED`, and `TMS_BASE_URL`; other names include `TMS_API_KEY`, `TMS_RATE_LIMIT`, `TMS_TIMEOUT_SECONDS`, `TMS_MAX_RETRIES`, `TMS_IDEMPOTENCY_DB_PATH`, `OPS_API_TOKEN`, `WORKFLOW_DB_PATH`, `WORKFLOW_SCHEDULER_ENABLED`, `WORKFLOW_SCHEDULER_POLL_SECONDS`, and `OLLAMA_MODEL`. `TMS_WRITES_ENABLED` defaults to `false`; it gates confirmed-action dispatch and simulated STOP opt-out writes, not read-only `POST /api/sync`. When `EVAL_ENDPOINTS_ENABLED=true`, evaluator conversation endpoints are enabled and their confirmed write-backs use the request's `tms_api_key` in an isolated `TMSClient`, even if `TMS_WRITES_ENABLED=false`; set `EVAL_ENDPOINTS_ENABLED=true` in the deployment environment only when those evaluator routes are needed.

Set `OPS_API_TOKEN` before starting the local operations app. Set `WORKFLOW_DB_PATH` to choose its SQLite database. The app serves the dashboard at `/` and authenticated operations endpoints under `/api/`. When `WORKFLOW_SCHEDULER_ENABLED=true`, scheduled outreach/reminder jobs use the local simulated channel; no customer messaging provider is configured. The customer chat view and simulator do not send WhatsApp messages. A customer confirmation is persisted; TMS write execution also requires `TMS_WRITES_ENABLED=true` and an operator-authenticated request.

## Local API run

```powershell
$env:OPS_API_TOKEN = "use-a-local-secret"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

On Windows, if port `8000` returns `[WinError 10013]` (an address/port access conflict), run the same server with an alternate port:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
```

## 300-conversation harness and rescue cost

The current-code all-data 300-conversation harness result is **60.00% (159/265 mapped outcomes)** over the 265 supported gold actions; 35 labels are unmapped (`redirect`/`no_promise`) and this is an exploratory all-data run, not an independent holdout. An actual ₹ cost per rescued shipment is not established in the checked-in code/output: the helper and metrics are implemented, but no verified rescued-count plus cost inputs/RTO savings result is recorded. Re-run or supply measured inputs before reporting a single production cost figure.

## Ops Console demo login

Set `OPS_API_TOKEN` locally or in Render to a chosen operator token, then open `/ui/` or `/` and enter that exact token in the Ops Console operator-token field. Until deployment, use `<set-in-Render>` only as a placeholder; do not put a real secret in documentation or source control.

## Current status

- **M1–M6:** locally implemented/tested pilot milestones; live WhatsApp, production rescue outcomes and hosted deployment remain externally/production dependent.
- **G1:** pure estimated cost-per-rescue helper plus optional pilot reporting.
- **G2:** per-brand display name/support/tone/policy/reschedule configuration.
- **Official bonuses:** pincode serviceability validation and native Hindi/Tamil script reply support.
- **Root-Cause Intelligence:** deterministic stored-case aggregation, `/api/metrics` exposure and React chart/table.
- **Business Impact Simulator:** interactive modeled React what-if estimates; not realized revenue or live RTO savings.
- **Out of scope:** outbound voice calls/live WhatsApp delivery and real customer messaging.

## Project notes

- [Architecture](ARCHITECTURE.md)
- [Database and idempotency](docs/DATABASE.md)
- [Local AI and policy boundary](docs/AI.md)
- [Pilot datasets and local evaluation](docs/DATASETS.md)
- [Requirements status](REQUIREMENTS.md)
- [Checkpoint tracker status](PROGRESS.md)
- [Engineering decisions](DECISIONS.md)
- [Evaluation results](EVALUATION.md)
- [Enhancement tracker](ENHANCEMENTS.md)
- [Initial audit](reports/initial-audit.md)

## Local pilot data

With authorized files in `data/raw/`, validate, import workflow cases, or evaluate labelled conversations using the commands in [docs/DATASETS.md](docs/DATASETS.md). Outputs are aggregate-only; raw datasets, the workflow SQLite database, and customer content are excluded from Git.
