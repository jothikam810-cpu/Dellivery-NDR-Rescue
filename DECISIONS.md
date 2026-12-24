# Engineering decisions and open questions

## Decisions grounded in repository evidence

| Decision | Evidence / rationale |
|---|---|
| Use the existing `.venv` and pinned `requirements.txt` for Python work | Both are present; `.venv` runs Python 3.13.6. |
| Preserve the existing TMS integration slice while adding contract-backed methods | The saved API docs provide the operation paths and request bodies; no replacement was needed. |
| Keep checkpoint reconciliation blocked until the original tracker is provided | The 133 entries and exact M2 checkpoint are not present; reconstructing them would fabricate requirements. |
| Keep a local SQLite idempotency journal separate from TMS transport for now | Persistent duplicate prevention is required, but exact TMS write/reconciliation contracts could not be retrieved. This allows local verification without guessing transport behavior. |

## Open decisions

- TMS endpoint schemas, auth details, pagination contract, write reconciliation, webhook verification, and sandbox behavior.
- Database, workflow persistence, customer channel, AI provider/model, deployment target, and operational access model.
- Client-confirmed metric denominators, retention, consent, brand permissions, reminders, and voice contact windows.

Resolve these from authoritative project materials and constraints before implementation choices depend on them.

The original TMS documentation host was inaccessible, but the user supplied the authoritative saved copy at `docs/source/tms_api_docs.html`. API work uses that local document. Pincode serviceability and webhook event details remain unspecified there.
