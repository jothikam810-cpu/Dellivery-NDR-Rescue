# Evaluation results

## Automated tests

Latest command: `.venv\Scripts\python.exe -m pytest -q`

Result: **109 passed in 9.61s**. The suite uses mocked TMS responses, sanitized fixtures, and temporary local SQLite databases. It covers TMS request/response adapters, retries/idempotency, event deduplication, workflow protections, intent/reply rules, operations API, scheduler persistence and a simulated local resolution journey. It is not a production benchmark.

## Read-only sandbox observations

One NDR event and its shipment were retrieved. The response showed `ndr_id` and `awb`; shipment status is a string and timeline entries have `at`, `event`, `detail` string fields. A pincode query showed string `pincode` and boolean `valid`/`serviceable`. Raw customer values were not recorded. These checks verified schemas only; they do not reproduce the historical full-data retrieval metrics.

## Business and AI evaluation

The 2,000 NDR dataset and 300 gold-labelled conversations are not available locally. No full dataset evaluation, AI quality result, RTO reduction, re-attempt success, resolution latency, throughput, or cost result has been measured. The agent includes structured local Ollama inference with deterministic policy and rules fallback; its six-prompt smoke is synthetic only and not a gold-label evaluation. Discovery metrics remain client targets/baselines.

User-reported historical retrieval values (2,000/2,000, 40/40 pages, 94.91 seconds, five recovered HTTP 500 errors, zero duplicate IDs, and 18 inline tests) remain unverified in this environment.

## Limitations

- No customer messaging provider is configured; outbound messages are recorded by the local simulated channel only.
- Webhook authentication and inbound event schema remain undocumented.
- No live TMS writes, tenant creation, or webhook registration were performed.
