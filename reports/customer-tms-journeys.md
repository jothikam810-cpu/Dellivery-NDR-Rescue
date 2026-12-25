# Cross-layer journey evidence

## Synthetic customer-to-TMS journeys
- Baseline: `988e496`. Three cross-layer tests passed: customer-confirmed prepaid conversion with typed read-back, STOP dispatch with persistent suppression, and lost-response retries with a stable idempotency key, read-back and escalation.
- Full regression: 251 passed. Covers local evidence for M3/M4/M6, especially checkpoint range 53–63. No live TMS writes, WhatsApp messages, external evaluator verification or real delivery outcome claims.
- Test-only fake TMS HTTP transport, temporary SQLite workflow and idempotency databases, with remote socket connections blocked during the journeys.
- Authoritative checkpoint status counts remain unchanged pending ID-by-ID reconciliation.
