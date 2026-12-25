# Launch and demonstrate

From the existing repository in PowerShell:

```powershell
Set-Location D:\Dellivery-NDR-Rescue
$env:TMS_WRITES_ENABLED="false"
$env:WORKFLOW_SCHEDULER_ENABLED="true"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ui/ for the React dashboard. The legacy dashboard remains at /.
Use the existing operator token from your local configuration; do not publish or paste it into Git.
Run npm ci --prefix frontend/react and npm run build --prefix frontend/react if dist is missing; restart FastAPI.
For local Docker, if installed, build with docker build -t ndr-rescue . and run with
docker run --rm --env-file .env -e TMS_WRITES_ENABLED=false -p 127.0.0.1:8000:8000 -v ndr-runtime:/app/runtime ndr-rescue.
Docker is optional and does not constitute a public deployment. Never expose the app to the internet without evaluator access review.
The two documented evaluator endpoint contracts are still unavailable. Real live delivery and messaging results are not claimed.
