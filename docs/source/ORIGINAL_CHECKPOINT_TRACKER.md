# DELLIVERY NDR RESCUE — ORIGINAL 133-CHECKPOINT MASTER TRACKER

## Execution instructions

This tracker supplements the original master directive and the latest resource-efficient priority directive.

Save this tracker as `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`.

Continue from the existing repository state. Do not restart development or interrupt the ongoing implementation and evaluation tasks.

Reconcile every checkpoint against actual source code, automated tests, integration evidence and existing Git commits.

Immediate Codex target: 91–94 verified checkpoints (68–70%).

Final project target: all 133 original checkpoints plus eight additional innovations.

Additional expenditure: ₹0.

Final project completion deadline: December 25, 2026, 11:59 PM IST.

---

## MILESTONE 1 — Client Discovery and Problem Understanding

**Total: 7 checkpoints**

- [ ] **001.** Understand and document the client's business problem, NDR lifecycle, existing operational workflow and RTO consequences.
- [ ] **002.** Identify stakeholders, their responsibilities, operational requirements and pain points.
- [ ] **003.** Define business success metrics, baseline measurements, target KPIs and measurement methodology.
- [ ] **004.** Define solution scope, mandatory requirements, stretch goals, bonus features and project boundaries.
- [ ] **005.** Identify technical, operational, business, privacy and integration risks with appropriate mitigation strategies.
- [ ] **006.** Create the client discovery document and commit it to Git.
- [ ] **007.** Verify discovery document completeness, professional formatting and the original two-page requirement.

---

## MILESTONE 2 — TMS API Integration and Reliability Engineering

**Total: 22 checkpoints**

- [ ] **008.** Create and verify the TMS sandbox tenant.
- [ ] **009.** Verify API authentication using valid sandbox credentials.
- [ ] **010.** Implement secure environment-variable configuration and credential handling.
- [ ] **011.** Implement and test NDR event retrieval through the TMS API.
- [ ] **012.** Implement and test shipment-detail retrieval using AWB identifiers.
- [ ] **013.** Implement and smoke-test paginated NDR retrieval.
- [ ] **014.** Implement and test retry handling for temporary HTTP 500-series failures.
- [ ] **015.** Implement API rate limiting according to the 30-requests-per-minute-per-key restriction.
- [ ] **016.** Implement and test HTTP 429 rate-limit response handling.
- [ ] **017.** Verify sequential request timing and rate-limit compliance.
- [ ] **018.** Verify concurrent request rate-limit compliance.
- [ ] **019.** Implement per-key rate limiting, shared cooldown handling and credential isolation.
- [ ] **020.** Implement and test HTTP 429 recovery using Retry-After.
- [ ] **021.** Implement and test network failure and timeout handling.
- [ ] **022.** Implement and test retry exhaustion and non-retryable error handling.
- [ ] **023.** Test pagination edge cases and verify full retrieval of the original 2,000 NDR events.
- [ ] **024.** Implement persistent idempotency for external write operations.
- [ ] **025.** Implement and test duplicate write prevention.
- [ ] **026.** Implement lost-response reconciliation when an external write succeeds but its response is lost.
- [ ] **027.** Implement TMS webhook ingestion according to the authoritative event and authentication contracts.
- [ ] **028.** Implement polling fallback, webhook/poll reconciliation and duplicate-event prevention.
- [ ] **029.** Complete automated TMS integration tests, verify milestone requirements and create the milestone Git commit.

---

## MILESTONE 3 — Multilingual AI Agent and Conversation Workflows

**Total: 23 checkpoints**

- [ ] **030.** Implement persistent conversation state, session management and multi-turn workflow tracking.
- [ ] **031.** Implement the customer-unreachable or customer-unavailable resolution workflow.
- [ ] **032.** Implement the incorrect-address resolution workflow.
- [ ] **033.** Implement the future-delivery and rescheduling workflow.
- [ ] **034.** Implement the customer-refusal workflow.
- [ ] **035.** Implement the disputed-order or customer-never-ordered workflow.
- [ ] **036.** Implement the COD cash-unavailable and prepaid-conversion conversation workflow.
- [ ] **037.** Implement and test English-language conversations.
- [ ] **038.** Implement and test Hindi-language conversations.
- [ ] **039.** Implement and test Hinglish-language conversations.
- [ ] **040.** Implement and test Tamil-language conversations.
- [ ] **041.** Implement automatic language detection and mid-conversation language switching.
- [ ] **042.** Implement actual AI-based structured intent classification and relevant parameter extraction.
- [ ] **043.** Implement customer confirmation before executing applicable business actions.
- [ ] **044.** Implement delivery date and slot validation using IST, today through three days ahead, excluding Sundays, and permitted morning, afternoon and evening slots.
- [ ] **045.** Implement address correction with required house number, landmark and address-component validation.
- [ ] **046.** Implement pincode format validation.
- [ ] **047.** Implement the prepaid-payment conversation flow using authorized payment mechanisms.
- [ ] **048.** Implement the single-reminder policy for nonresponsive customers.
- [ ] **049.** Implement human escalation after the required reminder or when autonomous resolution is inappropriate.
- [ ] **050.** Implement polite conversation closure for refusal and abusive customer behavior.
- [ ] **051.** Implement off-topic conversation redirection without unauthorized commitments.
- [ ] **052.** Complete conversation regression tests across all supported workflows and languages and create the milestone Git commit.

---

## MILESTONE 4 — TMS Action Execution and Write-Back

**Total: 11 checkpoints**

- [ ] **053.** Implement and test the TMS reattempt scheduling endpoint integration.
- [ ] **054.** Implement and test the TMS address-update endpoint integration.
- [ ] **055.** Implement and test the TMS COD-to-prepaid payment-mode endpoint integration.
- [ ] **056.** Implement and test the TMS RTO endpoint integration.
- [ ] **057.** Implement and test the TMS customer opt-out endpoint integration.
- [ ] **058.** Implement a persistent per-shipment action timeline and audit history.
- [ ] **059.** Integrate customer conversation decisions with validated TMS action execution.
- [ ] **060.** Verify successful TMS writes against actual external shipment state.
- [ ] **061.** Implement and test failed-write recovery and reconciliation.
- [ ] **062.** Implement and test duplicate and concurrent action-execution protection.
- [ ] **063.** Complete write-back integration tests, verify milestone requirements and create the milestone Git commit.

---

## MILESTONE 5 — Operations Dashboard and Human Oversight

**Total: 13 checkpoints**

- [ ] **064.** Implement the live NDR case list in the operations dashboard.
- [ ] **065.** Implement case search and filtering.
- [ ] **066.** Implement customer conversation history viewing.
- [ ] **067.** Implement shipment action timeline visualization.
- [ ] **068.** Implement operator-controlled human takeover.
- [ ] **069.** Prevent automated AI handling while human takeover is active.
- [ ] **070.** Implement the customer-contacted metric.
- [ ] **071.** Implement the resolved-case metric.
- [ ] **072.** Implement rescued-delivery percentage using verified delivery outcomes rather than scheduled reattempts alone.
- [ ] **073.** Implement time-to-resolution metrics.
- [ ] **074.** Complete frontend and backend dashboard integration.
- [ ] **075.** Implement loading, empty, error and appropriate recovery states.
- [ ] **076.** Complete dashboard and human-oversight tests and create the milestone Git commit.

---

## MILESTONE 6 — AI Safety, Privacy and Business Policy Enforcement

**Total: 12 checkpoints**

- [ ] **077.** Implement and test customer phone-number masking.
- [ ] **078.** Implement and test customer-address masking before any third-party LLM processing.
- [ ] **079.** Implement privacy-safe application, AI and operational logging.
- [ ] **080.** Secure credentials and sensitive configuration against unauthorized exposure.
- [ ] **081.** Implement and test prompt-injection detection and resistance.
- [ ] **082.** Implement structured AI output validation and deterministic action authorization.
- [ ] **083.** Prevent unauthorized refund promises and actions.
- [ ] **084.** Prevent unauthorized discount promises and actions.
- [ ] **085.** Prevent unauthorized free-delivery promises.
- [ ] **086.** Implement STOP detection and appropriate opt-out confirmation behavior.
- [ ] **087.** Implement persistent opt-out state and suppression of future automated communication.
- [ ] **088.** Complete safety, privacy and policy regression tests and create the milestone Git commit.

---

## ENGINEERING — Application Infrastructure, Integration and Submission

**Total: 17 checkpoints**

- [ ] **089.** Establish the Python development environment and virtual environment.
- [ ] **090.** Initialize Git version control.
- [ ] **091.** Establish a maintainable project directory structure.
- [ ] **092.** Install, configure and verify project dependencies.
- [ ] **093.** Implement database models, persistent storage and database migrations.
- [ ] **094.** Implement a modular, maintainable backend architecture.
- [ ] **095.** Implement the WhatsApp-style customer conversation interface and its integration with the AI backend.
- [ ] **096.** Implement both required environment-gated evaluator endpoints according to the exact authoritative request and response contracts.
- [ ] **097.** Ensure evaluator-provided TMS API credentials are used and isolated throughout the complete evaluation conversation and action lifecycle.
- [ ] **098.** Complete automated unit and integration testing.
- [ ] **099.** Complete end-to-end testing of the mandatory customer and operations workflows.
- [ ] **100.** Implement GitHub Actions continuous integration.
- [ ] **101.** Implement application error handling, structured logging and operational observability.
- [ ] **102.** Establish a working deployment accessible to the evaluator.
- [ ] **103.** Publish the required public GitHub repository after comprehensive secret-leak and sensitive-data verification.
- [ ] **104.** Complete README, architecture documentation, setup instructions and technical documentation.
- [ ] **105.** Complete final submission requirements and verify evaluator accessibility.

---

## STRETCH GOAL 1 — AI Evaluation and Business Performance Measurement

**Total: 7 checkpoints**

- [ ] **106.** Load and validate all 300 original gold-labelled pilot conversations.
- [ ] **107.** Evaluate predicted actions against all supported original gold outcomes and report outcome accuracy with explicit coverage.
- [ ] **108.** Evaluate action-parameter accuracy, including relevant dates, slots, address details and other required action parameters.
- [ ] **109.** Evaluate AI performance by language and NDR failure reason.
- [ ] **110.** Evaluate safety compliance and required customer conversation behavior.
- [ ] **111.** Calculate and report cost per verified rescue, clearly separating actual, simulated and projected costs.
- [ ] **112.** Implement a reproducible evaluation harness and comprehensive evaluation report.

---

## STRETCH GOAL 2 — Multi-Brand Configuration

**Total: 5 checkpoints**

- [ ] **113.** Implement configurable brand-specific settings.
- [ ] **114.** Implement brand-specific customer communication tone.
- [ ] **115.** Implement brand-specific permitted business actions and policy restrictions.
- [ ] **116.** Implement brand-specific supported language configuration.
- [ ] **117.** Complete multi-brand configuration and brand-isolation tests.

---

## BONUS — Voice Outreach, Pincode Serviceability and Native Language Support

**Total: 9 checkpoints**

- [ ] **118.** Integrate an actual outbound voice provider where a legitimate zero-cost option is available.
- [ ] **119.** Implement outbound voice outreach for eligible nonresponsive customers.
- [ ] **120.** Implement voice consent, communication restrictions and opt-out enforcement.
- [ ] **121.** Complete end-to-end voice workflow integration and testing.
- [ ] **122.** Integrate actual TMS pincode serviceability validation.
- [ ] **123.** Implement invalid and unserviceable pincode rejection and customer recovery workflows.
- [ ] **124.** Implement and test native Hindi-script conversation support.
- [ ] **125.** Implement and test native Tamil-script conversation support.
- [ ] **126.** Complete regression testing of all bonus functionality.

---

## WALKTHROUGH — Technical Understanding, Demonstration and Evaluation Preparation

**Total: 7 checkpoints**

- [ ] **127.** Prepare a complete system architecture explanation, including components, data flow and integration boundaries.
- [ ] **128.** Develop owner understanding of the actual source code, implementation logic, engineering decisions and trade-offs.
- [ ] **129.** Prepare and verify the complete live project demonstration.
- [ ] **130.** Prepare the wrong-reschedule incident scenario and operations-head roleplay, including diagnosis, mitigation and communication.
- [ ] **131.** Prepare project scoping, prioritization, technical trade-offs and engineering decision explanations.
- [ ] **132.** Prepare the week-one rollout plan, operational monitoring and business success metrics.
- [ ] **133.** Complete the full mock 20-minute AI walkthrough and final preparation.

---

# ADDITIONAL INNOVATIONS — TRACK SEPARATELY

These eight innovations are additional to the original 133 checkpoints. Do not silently remove them or include them in the original completion denominator.

- [ ] **E01 — Rescue Probability Engine:** Estimate shipment rescue likelihood using defensible available features. Clearly distinguish heuristic scores from validated predictive probabilities.
- [ ] **E02 — Intelligent SLA Scheduler:** Prioritize outreach according to SLA deadlines, urgency, operational constraints and rescue opportunities.
- [ ] **E03 — Synthetic Customer Simulation Lab:** Generate and execute clearly labelled synthetic customer scenarios covering multilingual behavior, difficult conversations and operational edge cases.
- [ ] **E04 — Counterfactual Strategy Comparison:** Compare alternative outreach and resolution strategies using transparent simulation assumptions without claiming unmeasured causal effects.
- [ ] **E05 — Live AI Decision Trace:** Display structured decision events, detected intent, relevant parameters, policy checks, selected actions, fallback and escalation reasons without exposing private model reasoning or sensitive customer data.
- [ ] **E06 — Root-Cause Intelligence:** Analyze NDR patterns by reason, brand, language and other supported operational dimensions.
- [ ] **E07 — Business Impact Simulator:** Model potential RTO reductions, gross savings, operating costs, cost per rescue and scenario sensitivity.
- [ ] **E08 — Failure Injection Lab:** Simulate API failures, timeouts, rate limits, duplicate events, invalid model outputs, worker crashes and other relevant failures to demonstrate recovery.

Each innovation requires implementation, immediate component-level tests, integration verification and documentation.

---

# AUTHORITATIVE CLIENT ACCEPTANCE CONDITIONS

Preserve the following original business context and requirements throughout implementation:

- Approximately 18% of COD shipments fail on the first delivery attempt.
- Existing manual customer-contact coverage is approximately 35%.
- Existing operations desk consists of approximately 40 employees.
- RTO cost is approximately ₹150–₹200 per shipment.
- Customer outreach target: within 30 minutes of the NDR event.
- Four-week RTO target: reduce from 31% to below 24%.
- Reattempt success target: above 70%.
- Median resolution target: below two hours.
- Target cost per rescue: ₹10 or less; higher costs require explanation.
- Supported languages: English, Hindi, Hinglish and Tamil.
- TMS rate limit: 30 requests per minute per API key.
- Respect Retry-After and temporary server failure recovery.
- Use persistent idempotency for write operations.
- Webhook notifications may be missed; maintain polling fallback.
- Reattempt dates: today through three days ahead, excluding Sundays.
- Permitted delivery slots: morning, afternoon and evening.
- Address corrections require appropriate address details, house number, landmark and pincode.
- Validate pincode serviceability using the authoritative TMS mechanism.
- Prepaid payment links must come from the authorized TMS mechanism.
- Do not offer unauthorized refunds, discounts or free delivery.
- If the customer insists they never ordered the shipment, follow the original RTO policy.
- Close abusive conversations politely.
- Send only one reminder before applicable human escalation.
- STOP must trigger persistent opt-out and prevent further outreach.
- Do not expose customer phone numbers or addresses to third-party AI logs.
- Operators must have visibility and human takeover controls.
- Original datasets: 2,000 NDR events and 300 labelled conversations.
- Empty customer-turn lists represent no-response scenarios.
- Preserve original datasets without fabricating or altering gold labels.

These are business requirements and targets, not claims of achieved production performance.

---

# CHECKPOINT VERIFICATION RULES

For each checkpoint record:

1. Checkpoint ID.
2. Requirement description.
3. Current implementation status.
4. Exact source file and relevant function or class.
5. Associated automated tests.
6. Actual test results.
7. Integration evidence.
8. Latest relevant Git commit.
9. Remaining work or blocker.
10. Next implementation action.

Use these statuses:

- NOT STARTED
- PARTIALLY IMPLEMENTED
- IMPLEMENTED BUT UNTESTED
- TESTED LOCALLY
- SANDBOX VERIFIED
- END-TO-END VERIFIED
- EXTERNALLY BLOCKED
- COMPLETE

A checkpoint can be COMPLETE only when its specific acceptance criteria are satisfied with appropriate evidence.

Do not treat mocked tests as live external integration verification.

Do not treat an adapter, interface, placeholder, simulated provider or documentation as proof of complete functionality.

Do not fabricate evaluator endpoint contracts. Recover them from authoritative challenge documents.

Do not claim that scheduled reattempts are verified rescued deliveries.

Do not claim that simulated outreach represents real WhatsApp or voice delivery.

Do not fabricate AI accuracy, latency, business impact or test results.

Do not mark owner code understanding or walkthrough preparation complete without actual owner participation.

---

# RESOURCE-EFFICIENT EXECUTION PRIORITIES

The remaining Codex allowance is limited.

Prioritize the following technically complex implementation checkpoints:

- 030–052: Complete mandatory AI conversation workflows.
- 053–063: Complete TMS action execution and verification.
- 064–076: Complete operations dashboard and human oversight.
- 077–088: Complete mandatory safety and privacy requirements.
- 093–099: Complete infrastructure, customer interface, evaluator endpoints, credential isolation and E2E testing.
- 113–117: Multi-brand architecture if allowance permits.

Address dependencies and remaining Milestone 2 reliability gaps wherever required.

Finish ongoing implementation and evaluation tasks without unnecessary interruption.

Avoid repeatedly executing unchanged full-dataset evaluations, unnecessary audits and documentation-only commits.

Continue immediate component-level testing. Do not defer tests merely to save allowance.

Batch related implementation changes and execute full regression at meaningful integration boundaries.

Continue independent work when an external dependency is genuinely blocked.

Preserve the stable working baseline and all existing passing tests.

---

# PROGRESS TRACKING

Maintain exact milestone-level counts:

M1 — Discovery: 0/7 pending reconciliation
M2 — TMS Integration: 0/22 pending reconciliation
M3 — AI Conversations: 0/23 pending reconciliation
M4 — TMS Write-Back: 0/11 pending reconciliation
M5 — Dashboard: 0/13 pending reconciliation
M6 — Safety: 0/12 pending reconciliation
ENG — Engineering: 0/17 pending reconciliation
G1 — Evaluation: 0/7 pending reconciliation
G2 — Multi-Brand: 0/5 pending reconciliation
BONUS — Additional Features: 0/9 pending reconciliation
W — Walkthrough: 0/7 pending reconciliation

TOTAL ORIGINAL CHECKPOINTS: 133

ADDITIONAL INNOVATIONS: 8

The initial zero values are reconciliation placeholders, not an instruction to discard or restart completed work.

Calculate actual completion using verified completed checkpoints divided by 133.

Report partially implemented, locally tested, externally blocked and fully verified requirements separately.

Minimum Codex handoff target: 91/133 (68.42%).

Preferred Codex handoff target: 94/133 (70.68%).

Maintain separate implementation and submission-readiness measurements.

---

# MANUAL HANDOFF REQUIREMENTS

Keep HANDOFF.md updated with:

- Latest verified Git commit.
- Current implementation task.
- Exact completed checkpoint count.
- Remaining checkpoint IDs.
- Current repository structure.
- Exact files and functions modified.
- Passing and failing tests.
- Known bugs and technical debt.
- External dependencies and blockers.
- Application startup commands.
- Database setup and migration commands.
- Evaluation commands.
- Exact next implementation steps.
- Pending deployment requirements.
- Relevant architecture and engineering decisions.

The owner must be able to continue manually without reconstructing the entire development history.

Do not stop after creating the tracker or reporting an audit.

Reconcile existing work efficiently and continue implementing, testing and committing the remaining high-priority requirements.

Preserve the full original project scope.

END OF MASTER CHECKPOINT TRACKER.
