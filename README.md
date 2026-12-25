# Dellivery NDR Rescue

This repository is an in-progress pilot project. Read [`docs/discovery.md`](docs/discovery.md), the authoritative source documents under `docs/source/`, and [`HANDOFF.md`](HANDOFF.md). The original 133-checkpoint tracker is [`docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`](docs/source/ORIGINAL_CHECKPOINT_TRACKER.md). Raw pilot datasets remain local under ignored `data/raw/`.

## Python environment

The existing Windows virtual environment is `.venv` (Python 3.13.6). From PowerShell:

```powershell
Set-Location D:\Dellivery-NDR-Rescue
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest
```

The permanent local suite currently passes 289 tests plus 10 subtests using mocked HTTP responses, sanitized fixtures, and temporary local SQLite fixtures. A minimal read-only sandbox verification was performed; this is not an end-to-end production validation. Do not use real customer records or live TMS writes for testing.

## Configuration and secrets

`.env.example` lists configuration names. Keep working credentials and tenant configuration in the existing ignored local `.env`; do not overwrite or regenerate it. Never commit or print secret values. Relevant names include `TMS_BASE_URL`, `TMS_API_KEY`, `TMS_RATE_LIMIT`, `TMS_TIMEOUT_SECONDS`, `TMS_MAX_RETRIES`, `TMS_IDEMPOTENCY_DB_PATH`, `OPS_API_TOKEN`, `WORKFLOW_DB_PATH`, `WORKFLOW_SCHEDULER_ENABLED`, `WORKFLOW_SCHEDULER_POLL_SECONDS`, and `OLLAMA_MODEL`. The TMS client reads `TMS_BASE_URL` and `TMS_API_KEY` from environment at import. `TMS_WRITES_ENABLED` defaults to `false`; the confirmed-action endpoint refuses writes until an operator explicitly enables this server-side gate. Environment-gated evaluator conversation endpoints are implemented in `backend/app/eval_router.py`.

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
