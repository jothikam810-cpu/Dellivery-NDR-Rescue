# Dellivery NDR Rescue

This repository is an in-progress pilot project. Read [`docs/discovery.md`](docs/discovery.md), the authoritative source documents under `docs/source/`, and [`HANDOFF.md`](HANDOFF.md). The original 133-checkpoint tracker and supplied datasets are not in this checkout.

## Python environment

The existing Windows virtual environment is `.venv` (Python 3.13.6). From PowerShell:

```powershell
Set-Location D:\Dellivery-NDR-Rescue
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest
```

The permanent local unit suite currently passes 109 tests using mocked HTTP responses, sanitized fixtures, and temporary local SQLite fixtures. A minimal read-only sandbox verification was performed; this is not an end-to-end production validation. Do not use real customer records or live TMS writes for testing.

## Configuration and secrets

`.env.example` lists configuration names. Keep credentials in an ignored local `.env`; never commit or print secret values. The TMS client requires TMS configuration on import. No live writes have been performed.

Set `OPS_API_TOKEN` before starting the local operations app. Set `WORKFLOW_DB_PATH` to choose its SQLite database. The app serves the dashboard at `/` and authenticated operations endpoints under `/api/`. When `WORKFLOW_SCHEDULER_ENABLED=true`, scheduled outreach/reminder jobs use the local simulated channel; no customer messaging provider is configured.

## Local API run

```powershell
$env:OPS_API_TOKEN = "use-a-local-secret"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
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
