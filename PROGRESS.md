# Original checkpoint tracker

**Status: blocked pending authoritative source.** The full 133-checkpoint tracker and evidence of the current M2 checkpoint are absent. No checkpoint rows have been reconstructed from the summary in `docs/discovery.md`; therefore no completion percentage can be calculated honestly.

| Measure | Current status |
|---|---|
| Original checkpoints verified complete | Not established |
| Original checkpoints remaining | Not established |
| Completion percentage | Not calculable |
| Tests passed | 112 current permanent tests, including sanitized importer/evaluation unit tests |
| Tests failed | 0 on the latest complete run |
| Tests blocked | No local failures; historical full retrieval and dataset evaluation remain unverified. Webhook authentication/event payload schema and event-ID extraction are still undocumented. |
| Current milestone/checkpoint | Not established; user identifies M2 as continuation milestone, exact checkpoint unavailable |

Populate the original 133 entries verbatim from the supplied authoritative tracker, then reconcile each against implementation and test evidence. Keep innovation features in `ENHANCEMENTS.md`.

## Latest test evidence

Command: `.venv\Scripts\python.exe -m pytest -q`
Result: **109 passed in 9.61s**. Targeted scheduler regression: `tests/unit/test_workflow_scheduler.py -q` -> **6 passed in 1.63s**. Coverage includes typed TMS adapters, persistent idempotency, webhook/poll dedupe, workflow persistence and safeguards, rules-based intent/policy, multilingual response drafts, authenticated operations API, simulated local journey and scheduler job reuse. Read-only sandbox observations confirmed event, shipment, and pincode shapes; sanitized fixtures cover them. No original numbered checkpoint is marked complete because the authoritative tracker is missing. Full 2,000-record retrieval remains unverified. Webhook authentication/event schema and real messaging channel remain blocked.

## M2 component work status (not original checkpoint numbering)

| Component | Local status |
|---|---|
| Saved API docs read and request paths/bodies mapped | Implemented and unit-tested from local docs |
| Typed requests and response validation | Implemented; NDR page/event, shipment status/timeline entries, and pincode validity/serviceability adapters validated against sanitized read-only observations |
| Persistent `Idempotency-Key` writes | Implemented for all documented POST routes; mocked retries and duplicate suppression tested |
| IST re-attempt dates/slots | Implemented and boundary-tested |
| Address correction and pincode check | Implemented; exact observed pincode response validated and address POST requires matching, valid, serviceable pincode |
| Prepaid, RTO, STOP opt-out | Implemented and mocked-tested |
| Lost response | Same-key bounded retries, shipment status/timeline read, unresolved escalation; mocked-tested |
| Webhook/polling | Durable shared event deduplication and paginated polling consumer; adapter must provide verified event ID; no live webhook registration |
| Persistent workflow and operations surface | Local SQLite case/conversation state, authenticated case APIs, metrics, and human takeover dashboard implemented and tested |
| Intent and customer response | Local structured Ollama provider with Pydantic output and deterministic policy/rules fallback; synthetic smoke only, not gold-label evaluation. Safe simulated responses only; no live messaging provider. |
| Original pilot datasets | Validated locally: 2,000 NDR events and 300 labelled conversations; imported all 2,000 into local workflow DB, created 2,000 simulated outreach jobs, and implemented aggregate gold-action evaluation. Rules baseline is 57.36% on the mapped 265 conversations; see `EVALUATION.md`. |
