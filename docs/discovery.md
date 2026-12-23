# Dellivery NDR Rescue - Client Discovery
**Project:** India AI Open | Round 2 | FDE Build
**Status:** Pilot requirements and proposed solution
**Sources:** Client brief, kickoff transcript, pilot dataset and TMS API documentation.
## 1. Business Problem and Current Workflow
Approximately 18% of cash-on-delivery (COD) shipments fail on their first delivery attempt, generating non-delivery reports (NDRs). A 40-person operations desk in Gurugram manually contacts customers using spreadsheets, reaching approximately 35%, often after shipments have been marked for return.
Each return-to-origin (RTO) costs brands INR 150-200 in two-way freight. Delayed intervention increases avoidable returns, operational workload and brand dissatisfaction.
Current workflow:
Failed delivery -> NDR generated -> Manual spreadsheet review ->
Customer call -> Resolution or RTO -> TMS update.
## 2. Stakeholders and Users
| Stakeholder | Need |
|---|---|
| Ritu Malhotra, Operations Head | Lower RTO rates, measurable rescue performance and cost visibility |
| Fatima, NDR Desk Lead | Conversation visibility, exception handling and human takeover |
| Karan, TMS Engineer | Reliable API integration without duplicate writes or excessive traffic |
| Customers | Timely, understandable and convenient delivery resolution |
| Courier personnel | Accurate delivery instructions and confirmed re-attempt schedules |
| D2C brands | Reduced return costs and improved customer experience |
## 3. Proposed Solution and Scope
A multilingual AI-assisted NDR resolution system that initiates customer outreach within 30 minutes, identifies the delivery issue, obtains confirmation and executes validated TMS updates.
Core scope:
- Webhook ingestion with polling fallback and NDR deduplication.
- Resilient TMS client with pagination, rate limiting, retries, idempotency and write reconciliation.
- WhatsApp-style customer chat supporting English, Hindi, Hinglish and Tamil.
- Resolution flows for unreachable customers, address issues, future delivery requests, refusal or disputed orders, and COD unavailability.
- Confirmed re-attempt scheduling, address correction, prepaid conversion and RTO handling.
- One reminder for non-response, followed by human escalation.
- Operations console with filters, conversation history, human takeover, shipment timeline and performance metrics.
- Privacy controls, structured AI outputs, automated tests and required evaluation endpoints.
Stretch and bonus scope:
- Evaluation harness using all 300 supplied conversations.
- Outcome accuracy and cost per rescued shipment.
- Per-brand tone, permitted actions and language configuration.
- Pincode serviceability validation.
- Native Hindi and Tamil script support.
- Outbound voice outreach for non-responsive, eligible customers.
Non-scope:
Payment processing, refunds, discounts, free-delivery promises,
courier route optimization and replacement of the existing TMS.
## 4. Success Metrics
| Metric | Baseline | Pilot target |
|---|---|---|
| RTO rate on pilot brands | 31% | Below 24% within four weeks |
| Re-attempt success | Not supplied | Above 70% |
| Median resolution time | Not supplied | Below 2 hours |
| Customer outreach | Approximately 35% reached | Initiate outreach within 30 minutes for every eligible NDR |
| Cost per rescued shipment | Not supplied | Investigate and justify costs above INR 10 |
Operational monitoring will include contacted, resolved, rescued,
escalated and opted-out shipments, API failures and resolution latency.
A scheduled re-attempt is a leading indicator, not proof of successful
delivery. Actual rescue and RTO outcomes must be verified using TMS data.
## 5. Constraints and Risk Mitigation
| Risk or constraint | Proposed mitigation |
|---|---|
| TMS limit of 30 requests/minute/key | Shared per-key throttling and Retry-After handling |
| Temporary HTTP 500 errors | Bounded retries with exponential backoff and jitter |
| Lost responses and duplicate writes | Persistent idempotency keys and shipment-state reconciliation |
| Dropped webhook events | Polling fallback and event deduplication |
| Invalid delivery dates | IST validation: today through three days ahead, excluding Sundays |
| Invalid address or pincode | Required address fields and TMS serviceability validation |
| Incorrect AI decisions | Structured outputs, deterministic validation and customer confirmation |
| Privacy exposure | Remove customer phone numbers and addresses from third-party AI prompts and logs |
| STOP requests | Persist opt-out, update TMS and suppress future automated outreach |
| Abuse or refusal | Close politely; confirm RTO when the customer insists on refusal or disputed order |
| Unauthorized promises | Prohibit refunds, discounts and free-delivery commitments |
## 6. Pilot Validation and Open Questions
Use the supplied 2,000 NDR events for integration validation and the
300 gold-labelled conversations for repeatable outcome evaluation.
Confirm with the client before production rollout:
- Exact RTO and re-attempt success metric denominators.
- Reminder timing and permitted outbound voice contact windows.
- Brand-specific action permissions and escalation ownership.
- Production data retention, access controls and communication consent.
The competition sandbox hostname has been verified. The alternate
hostname in the pilot-pack README did not resolve during initial testing.
Pilot targets are client requirements, not measured project results.
