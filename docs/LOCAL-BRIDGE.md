# Local data bridge

Run `start-bridge.cmd` on Windows, or `python -m local_bridge` with Python 3.10 or later. The Windows launcher works from a double-click and forwards arguments. It can reuse the Python runtime bundled with Codex. Set `FCC_PYTHON` to an interpreter's full path to override discovery. Stop the bridge with Ctrl+C and confirm if Windows prompts.

The bridge finds WoW Forever through Blizzard's Windows registry entries and common installation directories. It reads `_forever_/WTF/Account/<account>/SavedVariables/ForeverCommandCenter.lua`. For multiple account files, pick one with `--saved-variables`. An explicit file can be absent at startup if its parent directory already exists. Use `--wow-root` to constrain the search to a specific WoW or `_forever_` installation. On Windows, use the direct path on a local disk if the game folder is linked or redirected.

```powershell
.\start-bridge.cmd --port 8765
.\start-bridge.cmd --wow-root 'C:\Games\World of Warcraft'
.\start-bridge.cmd --saved-variables 'C:\Example\SavedVariables\ForeverCommandCenter.lua'
```

By default, the bridge polls once a second. WoW flushes SavedVariables after a normal logout, exit or UI reload. The bridge checks file metadata before and after the read, and only publishes complete, validated schema 2 data. If a save is invalid or in progress, it keeps serving the previous snapshot until another valid read. The cached snapshot lives in memory until the bridge stops.

## JSON endpoints

Use the printed `http://127.0.0.1:8765` address, or the selected port.

| Route | Response |
|---|---|
| `GET /health` | `status`, `issue`, `loadedAt` and `sourceModifiedAt`. |
| `GET /api/snapshot` | The health fields and `snapshot`. A snapshot contains `schemaVersion: 2` and a `characters` array sorted by its FCC `id`. |

`ready` means the bridge read and validated the file. `stale` means it is serving its last valid snapshot after an unsuccessful read. Both return HTTP 200. `unavailable` means it has no valid snapshot yet and returns HTTP 503. The issue codes are `missing`, `unreadable`, `changed` and `invalid`. Timestamps use ISO 8601 UTC and refer to the snapshot currently served.

Each character contains its identity fields and the addon's known snapshot fields. An unknown optional value is JSON `null`. An observed empty profession list is `[]`. Archived legacy rows remain in the original file.

The listener is bound to IPv4 loopback on this PC. It validates Host and same-origin requests, sends no CORS permissions and asks clients to avoid caching responses. Local processes on the same PC can access the snapshot endpoint. The bridge does not write to SavedVariables, make outbound requests, or export data to another service.

## Tests

Run `python -m unittest discover -s tests -p "test_*.py"` from the repository root. Tests use synthetic tables and temporary files.

## Windows verification, 2026-12-01

- The Windows launcher started the bridge with an automatically discovered installed addon file. `/health` returned `ready` without character data. `/api/snapshot` returned schema 2 with three distinct character records. The actual source file's checksum was unchanged.
- The running bridge detected creation, a truncated write, an atomic replacement and removal of a separate synthetic file. It retained the previous valid snapshot during the failed reads and recovered without a service restart.
- The real-file check used an existing WoW save. SavedVariables writes by the game were verified during the addon smoke test. [Addon smoke test](SMOKE-TEST.md)
