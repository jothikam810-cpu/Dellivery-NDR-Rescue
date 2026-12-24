# TMS idempotency and NDR event journal

## Storage

`IdempotencyJournal` in `backend/app/integrations/tms/idempotency.py` uses SQLite. The client lazily opens the file at `TMS_IDEMPOTENCY_DB_PATH`, defaulting to `./tms_idempotency.sqlite3`. The database is created on the first write or event reservation, not on import.

The `tms_idempotency_operations` table stores:

| Column | Meaning |
|---|---|
| `idempotency_key` | Caller-provided unique operation key (primary key) |
| `request_fingerprint` | SHA-256 of canonical JSON request/event content |
| `state` | `pending`, `uncertain`, or `succeeded` |
| `created_at`, `updated_at` | UTC ISO timestamps |

Request/event payloads are not stored. A repeated key with changed content raises a conflict. `BEGIN IMMEDIATE` and SQLite's primary key serialize concurrent reservations.

## Write lifecycle

The TMS client reserves a key before sending a POST. It sends the same `Idempotency-Key` through each bounded retry. A successful JSON response moves the local entry to `succeeded`. If retries fail or response decoding fails, the entry moves to `uncertain`; shipment operations then fetch status/timeline evidence. Because the docs do not define timeline event structure, unresolved cases raise `WriteOutcomeUncertain` and require escalation.

An existing `pending` or `uncertain` key is never submitted again. A previously `succeeded` key returns the recorded local state without another POST. Response bodies are not persisted, so that repeated call does not return the original response body.

## NDR webhook and polling deduplication

`events.py` uses the same journal with the `ndr-event:` key namespace. Webhook and poll adapters must provide the verified event ID. Successful processing is deduplicated across both paths. Interrupted/uncertain processing is escalated and not automatically replayed. Event bodies are fingerprinted but not stored.

## Limitations

- The saved API docs do not define the pincode response field or inbound `ndr.created` body/event-ID schema. Address changes therefore require a verified serviceability predicate, and webhook ingestion requires a schema-aware event-ID adapter.
- SQLite persistence is local to the configured file; multi-host deployments need a shared transactional store before horizontal scaling.
- No migration/retention policy or production backup procedure is established yet.

The separate workflow database stores NDR case identifiers/state, language, brand and reason code, local conversation messages, scheduled action rows, pending TMS action/confirmation state, and a PII-minimized audit history. The local pilot importer fingerprints only NDR ID, shipment ID, language, brand and reason; it does not persist customer name, phone or address. `workflow_jobs` uses a unique job key, due time, state, attempts, and a lease to avoid concurrent duplicate dispatch and recover an expired running job after restart. Scheduled simulated outbound message insertion and job completion share one SQLite transaction. Audit rows record action labels and times without conversation text. Additive schema setup adds pending-action columns to an existing workflow database. See `backend/app/workflow/store.py` for the schema and transitions.
