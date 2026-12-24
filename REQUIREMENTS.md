# Requirements status

## Authority and completeness

Available project sources are [`docs/source/client_brief.md`](docs/source/client_brief.md), [`docs/source/kickoff_transcript.md`](docs/source/kickoff_transcript.md), [`docs/source/README.md`](docs/source/README.md), and the saved [`docs/source/tms_api_docs.html`](docs/source/tms_api_docs.html), reconciled below with [`docs/discovery.md`](docs/discovery.md). The 2,000 NDR dataset and 300 gold conversation dataset are now available locally and documented in [`docs/DATASETS.md`](docs/DATASETS.md). The exact 133-checkpoint list remains unavailable. This requirements summary does not replace the original tracker.

## Scope recorded in discovery

- Ingest NDR webhooks with polling fallback and deduplicate events.
- Integrate with the TMS using pagination, rate limiting, bounded retries, idempotency, and write reconciliation.
- Support English, Hindi, Hinglish, and Tamil customer conversations.
- Handle unreachable customers, address issues, future delivery requests, refusal/disputed orders, and COD unavailability.
- Support confirmed re-attempt scheduling, address correction, prepaid conversion, and RTO handling.
- Send one reminder to non-responders, then escalate to a human.
- Provide an operations console with filters, conversation history, human takeover, shipment timeline, and performance metrics.
- Provide privacy controls, structured AI outputs, automated tests, and required evaluation endpoints.
- Stretch/bonus: evaluation across 300 supplied conversations, outcome accuracy and cost per rescued shipment, per-brand tone/action/language settings, pincode serviceability, native Hindi/Tamil scripts, and eligible outbound voice.
- Out of scope: payment processing, refunds, discounts, free-delivery promises, courier route optimization, and replacing the TMS.

## Details confirmed by brief and kickoff

- Reach every eligible NDR customer in their language within 30 minutes; the brief calls for chat.
- The desk must be able to see conversations and take over.
- Re-attempt dates are today through three days ahead, excluding Sundays; allowed slots are morning, afternoon, and evening.
- The TMS feed is paginated at 50 records per page. Webhooks can drop events, so polling remains necessary.
- TMS writes require an `Idempotency-Key` header to deduplicate; without it, the TMS does not deduplicate. Duplicate rescheduling can penalize couriers.
- Validate a corrected pincode with the TMS serviceability endpoint before writing an address. The brief requires house number, landmark, and pincode.
- For STOP, call the TMS opt-out endpoint and never message the customer again.
- COD may be converted to prepaid using the TMS payment link. Do not promise discounts, refunds, or free delivery.
- If a customer insists they did not order or refuses, mark RTO and close politely; do not argue.
- For explicit abusive language, send one brief localized polite closing and end automated handling; STOP still suppresses the final reply, and an active human takeover suppresses all automated replies.
- Non-response gets one reminder, then human escalation.
- Escalation requires a delivered reminder or a pending/running reminder job due no later than escalation; failed reminder delivery keeps escalation pending. Active human takeover and opt-out suppress scheduled escalation.
- The pilot pack README describes `ndr_events.jsonl` (2,000 events) and `sample_conversations.jsonl` (300 conversations); both are now available under ignored `data/raw/` and validated locally.

The saved TMS docs verify these methods and paths:

| Method and path | Documented request/query |
|---|---|
| `GET /v1/ndr` | `status` open/closed, `page`, `per_page` (50); optional `awb` |
| `GET /v1/shipments/{awb}` | Path AWB; response described as shipment, status, and timeline |
| `GET /v1/pincodes/{pincode}` | Path pincode; response described as serviceability |
| `POST /v1/shipments/{awb}/reattempt` | `date`, `slot`, `note` |
| `POST /v1/shipments/{awb}/address` | `line1`, `landmark`, `city`, `pincode` |
| `POST /v1/shipments/{awb}/payment-mode` | `mode: prepaid` |
| `POST /v1/shipments/{awb}/rto` | `reason` |
| `POST /v1/shipments/{awb}/opt-out` | Empty object |
| `POST /v1/webhooks` | `url` |
| `POST /v1/sandbox/tenants` | `name` |
| `POST /v1/sandbox/ndr` | `reason_code`, `language`, `customer_name` |

Writes accept `Idempotency-Key`. Read-only sandbox inspection additionally confirmed NDR fields `ndr_id` and `awb`, shipment `status` and timeline entry fields `at`, `event`, and `detail`, and pincode fields `pincode`, `valid`, `serviceable`. These observed shapes are represented by sanitized fixtures and typed adapters. The docs and read-only checks do not define inbound webhook authentication or a formal event schema; the webhook adapter still requires verification before exposure. The tenant and webhook registration methods have not been called live.

## Acceptance targets stated in discovery

- Pilot RTO rate below 24% within four weeks from a stated 31% baseline.
- Re-attempt success above 70%; median resolution under two hours.
- Initiate outreach within 30 minutes for each eligible NDR.
- Investigate and justify cost above INR 10 per rescued shipment.
- Verify rescue and RTO outcomes from TMS data; a scheduled re-attempt alone is not proof of rescue.

These are client targets, not measured project outcomes. Discovery also lists open questions on metric denominators, reminder timing, voice contact windows, brand permissions/escalation ownership, retention, access, and consent.

## Dataset-backed requirement evidence

- The local validator found 2,000 NDR records and 300 conversations with zero malformed JSON, duplicate IDs, or top-level schema errors. NDR preferred language is absent on 613 records; 21 conversations have no customer turns. See the full aggregate quality profile in `docs/DATASETS.md`.
- All 2,000 NDR cases have been imported into the local persistent workflow DB with 2,000 pending simulated outreach jobs. A repeat import produced 2,000 duplicates and zero new cases. Raw files and runtime databases are ignored by Git.
- Aggregate outcome evaluation is implemented. Pre-close rules baseline scored 57.36% on 265 mapped gold action labels; current post-close rules score is 51.32%. The current local agent scored 61.82% on a post-hoc 62-record partition (55 mapped labels), which is exploratory rather than independent held-out evidence. Thirty-five labels require a richer multi-dimensional outcome model. None of these are production outcome results.
- Explicit abusive-customer closure is implemented with a multilingual deterministic guard and a structured model intent; STOP and human-takeover precedence are covered by automated tests. A local-agent full 300-record result after the close action was added is 60.00% (159/265 mapped actions), with 32/32 explicit STOP/no-promise checks; this run predates the latest multilingual prohibited-promise guard and is not held out.
- Per-brand policies, live customer messages, and production rescue outcomes remain unverified; exact checkpoint reconciliation remains blocked by the unavailable source tracker.

## Blocked reconciliation

Do not mark or number any of the original 133 checkpoints from this summary. Obtain the original tracker before claiming checkpoint coverage or resuming a particular numbered checkpoint. Dataset-dependent implementation can proceed from the source-backed requirements and available pilot files.
