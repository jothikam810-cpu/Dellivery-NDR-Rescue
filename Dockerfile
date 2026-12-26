FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/react/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/react/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./backend/
COPY frontend/index.html ./frontend/index.html
COPY --from=ui /ui/dist ./frontend/react/dist
RUN mkdir /app/runtime
ENV WORKFLOW_DB_PATH=/app/runtime/workflow.sqlite3 TMS_IDEMPOTENCY_DB_PATH=/app/runtime/tms.sqlite3 TMS_WRITES_ENABLED=false WORKFLOW_SCHEDULER_ENABLED=false
EXPOSE 8000
CMD ["sh", "-c", "python -m uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
