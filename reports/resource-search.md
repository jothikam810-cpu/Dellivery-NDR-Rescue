# Local source resource search

Search date: 2026-12-24. Search was limited to likely project/download locations and matching filenames; file contents were not opened.

## Results

- No `ndr_events.jsonl` or `sample_conversations.jsonl` was found in the available filename search.
- No exact original 133-checkpoint tracker or Dellivery pilot package filename was found.
- A filename search over accessible portions of `D:\` returned unrelated archives (security dashboards, encryption examples, Turbo C, CAD software and fonts). They were not opened or extracted because they were not relevant to this project.
- Access was denied for several locations, including `D:\WindowsApps`, `D:\DeliveryOptimization`, and protected user/system profile directories. The search therefore does not establish that resources are absent from every protected location.
- No files were copied or overwritten. `data/raw/` remains reserved for original authorized files and excluded from Git.

## Resolution update (2026-12-24)

The owner supplied the project-local resources directly. No new search was performed. `data/raw/ndr_events.jsonl` (932,981 bytes) and `data/raw/sample_conversations.jsonl` (95,425 bytes) now exist and validate at 2,000 and 300 records respectively. See `docs/DATASETS.md` for aggregate schema/quality details. Raw files remain ignored and were not staged. The original 133-checkpoint tracker is still unavailable.

## Continuation

The datasets no longer require recovery. Ask the project owner for the exact tracker only when needed for checkpoint reconciliation. Preserve original files and record aggregate schema/counts without printing PII. Numbered checkpoint completion remains blocked; source-backed implementation continues.
