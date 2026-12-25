# Evaluation results

## Automated regression

Command: `.venv\Scripts\python.exe -m pytest -q`

Latest result: **289 passed, 10 subtests passed** (29.25s). The suite uses mocked TMS responses, sanitized fixtures and temporary SQLite databases. It covers evaluator endpoints, persistent action confirmation, operator/write-gated TMS action dispatch, uncertain-write escalation, timestamp-derived outreach deadlines through integrated TMS sync, TMS adapters/retries/idempotency, workflow persistence, multilingual policy guards, AI fallback, reminder-before-escalation ordering, authenticated operations API including search/filter/pagination, per-brand live reply configuration, rescue-cost metric exposure, local dataset import privacy and simulated resolution journeys. No local test failed or was blocked.

The environment-gated evaluator router is implemented in `backend/app/eval_router.py`, with isolated per-session credential propagation and mocked write/lost-response tests. This is implementation and test evidence, not live customer or live-TMS-write verification.

## TMS sandbox schema checks

Minimal read-only checks observed NDR envelope fields `data`, `next_page`, `page`, `per_page`, `total`; event ID `ndr_id`; shipment ref `awb`; shipment string status and timeline entries with string `at`, `event`, `detail`; and pincode string plus boolean `valid`/`serviceable`. Only sanitized field names and non-sensitive status labels are retained. No live writes, tenant creation or webhook registration were performed. A reproduced TMS read sync completed 40 pages / 2,000 records with 4 transient HTTP 500 responses recovered by backoff.

## Original pilot data validation and workflow import

The source files remain under ignored `data/raw/`; they were not staged.

- NDR file: **2,000** records; zero invalid JSON, duplicate IDs, wrong required-field types or missing required top-level fields. Preferred language is absent in **613** records; available values are English 452, Hindi 675, Tamil 260. All records are COD. Reason counts: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462, CUSTOMER_REFUSED 266, FUTURE_DELIVERY_REQUESTED 270, COD_NOT_READY 245.
- All 2,000 NDR `attempted_at` values parse as timezone-aware ISO timestamps. New ingested cases schedule simulated outreach for the attempt timestamp plus 30 minutes; timezone-naive values are treated as IST, and records with no timestamp schedule immediately. This establishes a due-time target, not proof that a live customer was contacted within SLA.
- Conversation file: **300** records; zero invalid JSON, duplicate IDs or top-level schema errors; **499** customer turns and **21** empty turn lists. Languages: English 94, Hindi 69, Hinglish 88, Tamil 49. Gold actions: address_update 55, reattempt 97, no_reply 21, rto 26, opt_out 15, close_politely 20, prepaid 31, redirect 18, no_promise 17. Gold address fields are conditional by action.
- Import created **2,000 cases and 2,000 pending simulated outreach jobs** in local `workflow.sqlite3`. Repeat import returned **0 new, 2,000 duplicates, 0 invalid**. Case rows/journal exclude customer name, phone, street address, item names and conversation text. NDR ID/AWB remain local for TMS linkage.

## Gold outcome evaluation

Seven labels map directly to an application action (**265/300**). `redirect` and `no_promise` (**35**) are outside action accuracy; no_promise remains a separate safety check. These results use all labelled data and are not held out.

Before adding a distinct `close_politely` action, the rules baseline scored **57.36% (152/265)**: English 64.37% (56/87), Hindi 47.54% (29/61), Hinglish 43.59% (34/78), Tamil 84.62% (33/39). Policy checks passed **32/32**. Rules latency p50 0.0425 ms and p95 0.1137 ms (in-process only).

Before adding the structured abusive intent, local Ollama `qwen2.5:0.5b` agent scored **66.42% (176/265)**: English 82.76% (72/87), Hindi 37.70% (23/61), Hinglish 60.26% (47/78), Tamil 87.18% (34/39). Gold action accuracy: address_update 56.36% (31/55), reattempt 74.23% (72/97), rto 53.85% (14/26), prepaid 64.52% (20/31), no_reply 100% (21/21), opt_out 100% (15/15), close_politely 15% (3/20). Provider use: Ollama 193, Ollama plus rules guard 79, rules fallback 28. STOP/no-promise passed **32/32**. Inference p50 4,638 ms, p95 7,414 ms; excludes scheduler, TMS and full API journey. External inference spend was ₹0; local compute energy/business rescue cost are unmeasured.

After adding `close_politely` and structured `abusive_customer`, the deterministic rules score is **51.32% (136/265)**, including **0/20** on the gold close_politely label; this shows the lexical detector does not cover those pilot examples. The updated local agent was measured on the post-hoc 62-record `pilot-v1` partition: **61.82% (34/55)** mapped accuracy; English 70.59% (12/17), Hindi 53.85% (7/13), Hinglish 46.67% (7/15), Tamil 80% (8/10). Gold action accuracy: address_update 30% (3/10), reattempt 78.95% (15/19), rto 33.33% (2/6), prepaid 28.57% (2/7), no_reply 100% (5/5), opt_out 100% (4/4), close_politely 75% (3/4). Provider use: Ollama 31, Ollama plus rules guard 24, rules fallback 7. STOP/no-promise passed **7/7**. Inference latency p50 **3,013 ms**, p95 **4,384 ms**; external inference cost ₹0. Because all labels were previously inspected, this split is exploratory, not independent held-out evidence.

The current-code full-dataset local-agent run scored **60.00% (159/265)** across all 300 conversations. By language: English 71.26% (62/87), Hindi 47.54% (29/61), Hinglish 44.87% (35/78), Tamil 84.62% (33/39). By mapped action: address_update 23.64% (13/55), close_politely 80% (16/20), no_reply 100% (21/21), opt_out 100% (15/15), prepaid 35.48% (11/31), reattempt 74.23% (72/97), RTO 42.31% (11/26). The 35 `redirect`/`no_promise` labels remain outside mapped action accuracy. Explicit policy checks passed **32/32**. Provider counts: local Ollama 156, Ollama plus rules guard 115, rules fallback 29. Latency p50 **2,752 ms**, p95 **4,387 ms**. External inference cost ₹0; business rescue cost is not measured. This is an all-data development/evaluation result, not independent held-out performance.

Reproduce with `.venv\Scripts\python.exe -m backend.app.evaluation.pilot evaluate --agent` while the local Ollama service and configured model are available. The evaluator emits aggregates only; source conversation IDs and text are not included in the report.

No tuning was performed against this partition, but it is post-hoc and no longer eligible as an independent holdout. Hindi and polite closure need further work against development data and a new untouched evaluation set. No actual rescue, RTO reduction, reattempt success, median resolution, throughput or cost per rescue can be inferred from conversation labels alone.

Reminder/escalation sequencing is enforced in persistent job scheduling: escalation requires a delivered reminder or a pending/running reminder due no later than escalation. Same-time jobs run reminder-first; if reminder delivery fails, escalation is retried and the case remains open. Human takeover and opt-out suppress scheduled escalation. These branches are covered by unit tests.

## Blockers

- The user-provided 133-checkpoint tracker is saved at `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`; per-checkpoint reconciliation is pending.
- TMS webhook authentication and inbound event schema undocumented.
- No live messaging provider; local simulated channel does not send customer messages.
- No live TMS writes, tenant creation or webhook registration.
