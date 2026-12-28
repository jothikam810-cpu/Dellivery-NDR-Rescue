# Dellivery NDR Rescue
## Live Demo
- **App:** https://dellivery-ndr-rescue-production-8340453f.up.railway.app/
- **UI Route:** https://dellivery-ndr-rescue-production-8340453f.up.railway.app/ui/
- **Operator Token:** configure `OPS_API_TOKEN` in the deployment environment; do not store it in this repository.

This repository is an in-progress pilot project. Read [`docs/discovery.md`](docs/discovery.md), the authoritative source documents under `docs/source/`, and [`HANDOFF.md`](HANDOFF.md). The original 133-checkpoint tracker is [`docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`](docs/source/ORIGINAL_CHECKPOINT_TRACKER.md). Raw pilot datasets remain local under ignored `data/raw/`.

## Python environment

The existing Windows virtual environment is `.venv` (Python 3.13.6). From PowerShell:

```powershell
Set-Location D:\Dellivery-NDR-Rescue
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pytest
```

The local suite uses mocked HTTP responses, sanitized fixtures, and temporary local SQLite fixtures. A minimal read-only sandbox verification was performed; this is not an end-to-end production validation. Do not use real customer records or live TMS writes for testing.

## Configuration and secrets

`.env.example` lists configuration names. Keep credentials and tenant configuration in an ignored local `.env`; never commit or print secret values. TMS configuration is read from the environment for each operation. `TMS_BASE_URL` is normalized and must be an absolute `http://` or `https://` URL. `TMS_SOURCE_MODE` accepts `live` or `mock`: it defaults to `live` when both TMS URL and key are configured, and otherwise uses the bundled deterministic mock fixture. Set it explicitly to select a mode.

`TMS_WRITES_ENABLED` defaults to `false`; confirmed-action write routes remain blocked unless an operator explicitly enables this server-side gate. `OPS_API_TOKEN` is required for every protected operations API route. The customer chat view and simulator do not send WhatsApp messages. A customer confirmation is persisted, but it does not itself execute a TMS write.

### Railway deployment variables

For an immediately populated demo dashboard, set these Railway variables:

```text
OPS_API_TOKEN=<generate a private operator token>
TMS_SOURCE_MODE=mock
TMS_BASE_URL=
TMS_API_KEY=
TMS_WRITES_ENABLED=false
```

For live read-only sync, set `TMS_SOURCE_MODE=live`, `TMS_BASE_URL=https://<your-tms-host>`, and `TMS_API_KEY=<your-TMS-key>`. Keep `TMS_WRITES_ENABLED=false` unless production write access has been separately approved. To persist local workflow data across Railway restarts, attach a Railway volume and set `WORKFLOW_DB_PATH` to a SQLite file on its mount, for example `/data/workflow.sqlite3`. The mock fixture contains synthetic shipment metadata only; sync creates cases and simulated outreach jobs in the workflow database.

After deployment, paste the private `OPS_API_TOKEN` into the `/ui/` operator-token field and select **Refresh**. The dashboard identifies the active source as **mock demo data** or **live TMS** after refresh. **Sync TMS** imports the selected source and refreshes cases, metrics, and jobs.

Authenticated API smoke checks (replace the base URL; keep the token in your shell environment):

```bash
export OPS_API_TOKEN='<your-private-operator-token>'
BASE_URL='https://<your-railway-host>'
curl -sS -X POST "$BASE_URL/api/sync" -H "Authorization: Bearer $OPS_API_TOKEN"
curl -sS "$BASE_URL/api/cases" -H "Authorization: Bearer $OPS_API_TOKEN"
curl -sS "$BASE_URL/api/metrics" -H "Authorization: Bearer $OPS_API_TOKEN"
curl -sS "$BASE_URL/api/jobs" -H "Authorization: Bearer $OPS_API_TOKEN"
```

PowerShell equivalent:

```powershell
$env:OPS_API_TOKEN = '<your-private-operator-token>'
$baseUrl = 'https://<your-railway-host>'
$headers = @{ Authorization = "Bearer $env:OPS_API_TOKEN" }
Invoke-RestMethod -Method Post -Uri "$baseUrl/api/sync" -Headers $headers
Invoke-RestMethod -Uri "$baseUrl/api/cases" -Headers $headers
Invoke-RestMethod -Uri "$baseUrl/api/metrics" -Headers $headers
Invoke-RestMethod -Uri "$baseUrl/api/jobs" -Headers $headers
```

Set `WORKFLOW_DB_PATH` locally to choose its SQLite database. The app serves the dashboard at `/` and authenticated operations endpoints under `/api/`. When `WORKFLOW_SCHEDULER_ENABLED=true`, scheduled outreach/reminder jobs use the local simulated channel; no customer messaging provider is configured.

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
