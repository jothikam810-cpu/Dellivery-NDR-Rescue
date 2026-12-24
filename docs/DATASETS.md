# Pilot datasets and local preprocessing

## Source and privacy

The supplied files are kept locally under ignored `data/raw/`:

- `ndr_events.jsonl`: 2,000 NDR events (932,981 bytes at validation).
- `sample_conversations.jsonl`: 300 labelled conversations (95,425 bytes at validation).

They contain customer identifiers/contact and address fields. They are never included in Git or aggregate reports. Dataset commands process them locally. The NDR workflow importer retains only NDR ID, shipment/AWB, preferred language, brand and reason code in the ignored local SQLite workflow DB; the import journal fingerprints those same minimized fields. It does not persist raw names, phone numbers, addresses, item names or conversation text.

## Validated fields and data quality

NDR events have `ndr_id`, `awb`, `brand`, `reason_code`, `courier_remark`, `attempt_no`, `attempted_at`, `payment_mode`, `cod_amount`, `customer`, `address`, and `items`. Observed required top-level and typed fields had zero schema errors, zero invalid JSON records, zero duplicate IDs and zero missing required fields. `customer.preferred_language` is missing on 613 records; remaining supplied language values are English 452, Hindi 675 and Tamil 260. Reason-code counts: CUSTOMER_NOT_REACHABLE 757, ADDRESS_ISSUE 462, CUSTOMER_REFUSED 266, FUTURE_DELIVERY_REQUESTED 270, COD_NOT_READY 245. All 2,000 are COD.

Conversation records have `conversation_id`, `reason_code`, `language`, `city`, `brand`, `customer_turns` and `gold`. Validation found zero invalid JSON records, duplicate IDs or wrong top-level field types. There are 499 customer turns; 21 records have an empty turn list, consistent with the labelled no-reply category. Language counts are English 94, Hindi 69, Hinglish 88, Tamil 49. Gold actions are address_update 55, reattempt 97, no_reply 21, rto 26, opt_out 15, close_politely 20, prepaid 31, redirect 18, no_promise 17. Gold address fields are conditional: 245 records have no address correction values, so these are not classified as missing required fields.

## Reproducible local commands

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot validate
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot import --database .\workflow.sqlite3
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot evaluate
.\.venv\Scripts\python.exe -m backend.app.evaluation.pilot evaluate --agent
```

`validate` and `evaluate` emit aggregate-only JSON. `import` creates/reuses local cases and one immediate simulated outreach job per new NDR. Repeating import is safe and reports duplicates. Use `--database` to select the same local database configured for the operations app. No live message or TMS mutation is performed.

Evaluation supports deterministic `--split development|heldout` partitions. Records are grouped by gold action and language and sorted by a SHA-256 key of the private conversation ID plus `--split-seed`; IDs are not stored or printed. The default seed is `pilot-v1`. The split function is stable and covered by tests. This partition was created after inspecting all 300 labels, so its result is exploratory, not an independent held-out score.

## Evaluation scope

`evaluate` compares the rules baseline to the seven directly mapped gold action labels; `redirect` and `no_promise` are outside action accuracy because they are not standalone `Action` labels; `no_promise` has a separate forbidden-promise check. `--agent` uses only the configured local Ollama provider plus deterministic safeguards. Metrics are pilot-data evaluation, not production delivery outcomes. Freeze a future system and use a new, untouched evaluation set before making an unbiased held-out claim.
