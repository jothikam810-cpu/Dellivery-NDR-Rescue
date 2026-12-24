# Evaluation results

## Automated tests

Latest command: `.venv\Scripts\python.exe -m pytest -q`

Result: **109 passed in 9.61s**. The suite uses mocked TMS responses, sanitized fixtures, and temporary local SQLite databases. It covers TMS request/response adapters, retries/idempotency, event deduplication, workflow protections, intent/reply rules, operations API, scheduler persistence and a simulated local resolution journey. It is not a production benchmark.

## Read-only sandbox observations

One NDR event and its shipment were retrieved. The response showed `ndr_id` and `awb`; shipment status is a string and timeline entries have `at`, `event`, `detail` string fields. A pincode query showed string `pincode` and boolean `valid`/`serviceable`. Raw customer values were not recorded. These checks verified schemas only; they do not reproduce the historical full-data retrieval metrics.

## Business and AI evaluation

The original 2,000 NDR and 300 gold-labelled conversation datasets are now available locally and validated below. No actual RTO reduction, re-attempt success, production resolution latency, throughput, or business cost result has been measured. The agent includes structured local Ollama inference with deterministic policy and rules fallback; its earlier six-prompt smoke was synthetic and is not a gold-label evaluation. Discovery metrics remain client targets/baselines.

User-reported historical retrieval values (2,000/2,000, 40/40 pages, 94.91 seconds, five recovered HTTP 500 errors, zero duplicate IDs, and 18 inline tests) remain unverified in this environment.

## Original pilot data evaluation (local, 2026-12-24)

`python -m backend.app.evaluation.pilot validate` read the two supplied local files. The 2,000 NDR records had zero invalid JSON, duplicate IDs, wrong required-field types, or missing required fields. Preferred language was absent for 613 records; all 2,000 had COD payment and the five documented reason categories. The 300 conversations had zero invalid JSON, duplicate IDs, or wrong top-level field types; there were 499 turns and 21 empty turn lists. The language distribution was English 94, Hindi 69, Hinglish 88 and Tamil 49. Gold action labels: address_update 55, reattempt 97, no_reply 21, rto 26, opt_out 15, close_politely 20, prepaid 31, redirect 18, no_promise 17.

The rules baseline was evaluated on all 300 conversations. Seven gold actions map directly to the current action enum (265 records); redirect and no_promise are excluded from action accuracy (35 records) and no_promise remains a separate safety check. Outcome accuracy was **57.36% (152/265)**. Accuracy among mapped labels: English **64.37% (56/87)**, Hindi **47.54% (29/61)**, Hinglish **43.59% (34/78)**, Tamil **84.62% (33/39)**. Address update was the largest weakness (10.91%, 6/55); reattempt 74.23%, RTO 42.31%, prepaid 35.48%, no_reply 100%, close_politely 80%, opt_out 100%. Policy checks passed **32/32 (100%)** across opt_out and no_promise labels. In-process rules latency was p50 **0.0425 ms**, p95 **0.1137 ms** (not end-to-end latency). External inference cost for this rules run was ₹0; business cost per rescue is not calculable from this dataset.

The entire labelled dataset was used for this coverage evaluation; this is not a held-out result and no tuning was performed. Local Ollama evaluation over the same records is in progress. No actual rescue, reattempt success or RTO reduction can be inferred from conversation labels alone.

## Limitations

- No customer messaging provider is configured; outbound messages are recorded by the local simulated channel only.
- Webhook authentication and inbound event schema remain undocumented.
- No live TMS writes, tenant creation, or webhook registration were performed.
