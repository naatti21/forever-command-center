# Anywhere synchronization protocol

| API | Contract |
| --- | --- |
| GET /api/v1/sync?after=N&generation=ID | Returns changed plan entities, generation, latest cursor, last sync time and Bridge status. A mismatched generation or future cursor returns a reset snapshot. |
| POST /api/v1/operations | Takes operationId, generation, kind, key, baseRevision and value. Revision zero creates a new entity. An exact operation-ID replay returns the original result. Reusing the ID with a different payload is rejected. |
| GET /api/v1/history | Returns a bounded game history and separately identified legacy imports. |
| POST /api/v1/migrate-browser | Loopback desktop only. Writes browser profiles and history transactionally. Existing differing profiles cause a conflict without partial import. Exact retries are safe. |
| GET /api/v1/retired-sessions | Loopback desktop only. Exports historical sessions, addon journal events and notes without restarting their sync. |
| GET /api/snapshot | Preserves the normalized Bridge observation interface. |

The global cursor selects changes. The per-entity baseRevision protects competing edits. HTTP 409 returns the server version. The browser keeps the rejected draft until the user resolves it and offers a JSON download. Dependent edits stay queued. An acknowledged operation is removed only after its result is persisted. An interrupted or timed-out request retains the same operation ID and payload.

Shared data is cached per origin. A reset preserves queued edits for review. The visible PWA retries when connectivity returns. Closed-app background synchronization is outside this version's contract.

When gamePlans.status is ready, gamePlans.receipts contains up to 200 entries of [character key, class, talent string, save time in seconds] from the last successful AppPlans.lua write or content check. An empty build is encoded as an empty string. Missing receipts give no delivery confirmation. The talent window observation is separate evidence that the game loaded the plan.

Shared synchronization covers profiles, account planning and profession projects. Character Briefing comparison inputs, when entered, are part of the shared character profile. Plan comparisons use the same code and cached data on desktop and phone.

Retired session rows and journal entries remain in SQLite. An upgraded browser moves cached sessions and their pending operations to a separate IndexedDB archive before synchronization and offers a download from Settings. The archive is local to that browser origin. Addon journals already present in SavedVariables remain untouched and are no longer applied to active records.

## Backup and rollback

Use the default Windows database at %LOCALAPPDATA%\FCC\anywhere.sqlite3 or the explicit --database path. The Python module local_bridge.db_tools takes the database path, followed by either backup DESTINATION or restore SOURCE --save-current-to DESTINATION. The backup uses SQLite's online backup API and validates integrity. Stop the Bridge before restoration. Restore first backs up the current database, then rotates the synchronization generation. Download pending drafts before rollback when feasible. The Bridge will ingest newer valid game observations again after restart.

### Explicit gear comparisons (0.12.3)

A profile may retain old stat weights for compatibility. Only an approved entry
with a scope (character key including realm, classFile, spec, level 60 and job ID)
can drive scores. The profile key must identify that same character. Cat and Bear
follow the selected role. An explicitly applied other spec sets optional
`gearSpec`, cleared by selecting a Feral role. Activation requires confirmation
from the PC through the existing revision-checked operations endpoint. A
rejected save never stages replacement weights as an offline draft.

The optional FCCSIM1 weight fields are `c`, `spec`, `level` and `owner` (the
UTF-8 character key in hex). Old talent plans remain readable. Unscoped weights
remain dormant. Copy an approved result again to enable gear points.

## Optional Drive preview

The sync response exposes only backup state, UTC upload seconds, channel, public web client ID and file ID. No credential crosses the bridge. The phone pins that file in the same Google Cloud project's appDataFolder. It rejects a different channel, an older Drive revision and regressions in per-character observation times. Drive data is isolated from shared profiles and the observations database. See [Drive setup](DRIVE_SETUP.md).

## 0.21 phone projection

Version 1 Drive rows accept optional xp, xpMax, xpStatus, restedXP, isResting and legacy. Only the Well Rested allocation, matching dungeon criteria and their observation times and ruleset travel with the character. Earlier copies remain readable. Update the PC writer before testing. An older writer can reject the expanded file as unexpected. Never overwrite that file with an older client. Character identity and observation time decide the Briefing source. Upload time is not a game observation. Other surfaces remain on the full PC snapshot.
