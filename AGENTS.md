# Engineering instructions

- Preserve the existing architecture and all user changes. Inspect before editing.
- Treat the three source brief files, `docs/source/tms_api_docs.html`, and `docs/discovery.md` as available requirements. The original 133-entry tracker remains unavailable; do not infer undocumented contract details or reconstruct checkpoint text.
- Keep business actions deterministic and validated; never send real customer messages or modify live shipment records during development.
- Do not read, print, commit, or transmit `.env` values. Use sanitized fixtures and mocks.
- The repository uses `.venv` (Python 3.13.6). Run Python and pytest through `.venv\Scripts\python.exe`.
- Report only tests that actually ran. Empty test collection is not a passing test result.
- Before implementation, reconcile the original brief, TMS API specification, full 133-checkpoint tracker, and current M2 evidence when supplied.
- Update `HANDOFF.md` at the start and end of each bounded task. Keep original checkpoints separate from enhancements.
- No additional spending, paid service enablement, destructive Git/filesystem commands, external writes, or public publishing.
- For remaining development, optimize execution speed: batch independent reads/tool calls, parallelize independent work when supported, and avoid repeated audits, lengthy narration, and unnecessary refactoring.
- Reuse existing code and verified requirements. Run targeted tests immediately, then the full regression suite after each implementation batch.
- Continue independent work when a component is blocked, while preserving all 60 passing tests, original scope, and security constraints.
- Search only likely local download/project locations for the original NDR and conversation datasets and exact checkpoint tracker; keep search scoped and record paths/outcomes without exposing file contents. Copy relevant resources without overwriting existing work and inspect archive entries before selective extraction.
- After each verified coherent batch, review `.gitignore`, stage only intended project artifacts, inspect staged paths and scan for secrets/PII, then create a descriptive local commit. Never push or publish without approval.
- Maintain a working functional end-to-end application as the priority. Record model/provider and live messaging limitations precisely; do not describe rule-based fallback or simulated delivery as actual LLM or live channel operation.
