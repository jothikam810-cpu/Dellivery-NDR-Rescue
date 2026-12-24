# Architecture and data flow

## Current implementation evidence

The repository contains a synchronous TMS client, paginated polling, per-key limiter, typed TMS schemas, SQLite idempotency/event journal, persistent workflow/job store, local simulated channel, local Ollama agent with deterministic policy guard, authenticated FastAPI operations surface, and a static dashboard. Conversation actions and customer confirmations persist in the workflow database. An operator-authenticated route can dispatch existing typed TMS methods only when `TMS_WRITES_ENABLED=true`; the default is false. Uncertain writes escalate and accepted writes do not prove delivery. Scheduled outreach remains local simulation; no real messaging provider is configured. The application has not been deployment-verified.

## Discovery-level target architecture

The available discovery document describes this flow:

```text
TMS webhook / polling -> NDR deduplication -> persisted case/workflow
  -> customer outreach -> intent interpretation -> deterministic policy validation
  -> confirmed TMS action -> reconciliation -> customer/operations status
```

It also calls for multilingual conversations, reminders and human escalation, an operations console, and evaluation/monitoring. The client brief and kickoff transcript confirm that webhooks need polling fallback, writes must carry `Idempotency-Key`, address pincodes need serviceability checks, and STOP must update opt-out state. The saved API documentation verifies routes and request bodies; webhook authentication/event shape and pincode response fields remain unspecified. This is a scope sketch, not a verified complete application architecture.
