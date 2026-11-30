# Changelog

## 0.1.1-dev — 2026-11-30

- Identify Forever characters by first name and surname. A missing or restricted component leaves the last snapshot intact.
- Report client, identity and capture status in `/fcc debug` even when a snapshot cannot be saved.
- Store active records in schema v2 and preserve any v1 GUID records for local inspection.

## 0.1.0-dev — 2026-11-30
- Initial read-only account-wide snapshot collector.
- Explicit unknowns and last-known profession data.
- /fcc and /fcc debug; client smoke instructions.
- Synthetic Lua mock test. Live Forever compatibility is not yet verified.
