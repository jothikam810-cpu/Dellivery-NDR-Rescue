# Engineering instructions

- Preserve the existing architecture and all user changes. Inspect before editing.
- Treat the source brief files, `docs/source/tms_api_docs.html`, `docs/discovery.md`, and `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md` as available requirements. Reconcile checkpoint status only against evidence; do not infer undocumented API contract details.
- Keep business actions deterministic and validated; never send real customer messages or modify live shipment records during development.
- Do not read, print, commit, or transmit `.env` values. Use sanitized fixtures and mocks.
- The repository uses `.venv` (Python 3.13.6). Run Python and pytest through `.venv\Scripts\python.exe`.
- Report only tests that actually ran. Empty test collection is not a passing test result.
- Before implementation, reconcile the original brief, TMS API specification, full 133-checkpoint tracker, and current M2 evidence when supplied.
- Update `HANDOFF.md` at the start and end of each bounded task. Keep original checkpoints separate from enhancements.
- No additional spending, paid service enablement, destructive Git/filesystem commands, external writes, or public publishing.
- For remaining development, optimize execution speed: batch independent reads/tool calls, parallelize independent work when supported, and avoid repeated audits, lengthy narration, and unnecessary refactoring.
- Reuse existing code and verified requirements. Run targeted tests immediately, then the full regression suite after each implementation batch.
- Continue independent work when a component is blocked, while preserving all currently passing tests, original scope, and security constraints.
- The original NDR and conversation datasets are already present under ignored `data/raw/` and must not be searched for or copied again. The exact 133-checkpoint tracker is saved at `docs/source/ORIGINAL_CHECKPOINT_TRACKER.md`; do not invent checkpoint IDs or percentages.
- After each verified coherent batch, review `.gitignore`, stage only intended project artifacts, inspect staged paths and scan for secrets/PII, then create a descriptive local commit. Never push or publish without approval.
- Maintain a working functional end-to-end application as the priority. Record model/provider and live messaging limitations precisely; do not describe rule-based fallback or simulated delivery as actual LLM or live channel operation.
