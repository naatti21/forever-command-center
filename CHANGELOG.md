# Changelog

## 0.2.0-dev — 2026-12-01

- Discover the Windows Forever SavedVariables file and parse schema 2 as Lua literals without executing the file.
- Serve character snapshots as JSON on loopback. Keep the last valid snapshot during incomplete or invalid writes.
- Add a Windows launcher, endpoint documentation and synthetic Python tests.

## 0.1.1-dev — 2026-11-30

- Identify Forever characters by first name and surname. A missing or restricted component leaves the last snapshot intact.
- Report client, identity and capture status in `/fcc debug` even when a snapshot cannot be saved.
- Store active records in schema v2 and preserve any v1 GUID records for local inspection.

## 0.1.0-dev — 2026-11-30
- Initial read-only account-wide snapshot collector.
- Explicit unknowns and last-known profession data.
- /fcc and /fcc debug; client smoke instructions.
- Synthetic Lua mock test. Live Forever compatibility is not yet verified.

## Connected Intelligence v0.1

Paikallinen tutkimusdashboard, Mission 005:n versioitu aineisto, Druidin Cat- ja Bear-profiilit, Gear Roadmap, Advisorin käsin liitettävä paketti ja Agent Exchange. Snapshotin skeema 2 saa yhteensopivat valinnaiset realm-, gear-, build- ja stats-kentät.
