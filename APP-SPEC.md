# Forever Command Center — APP-SPEC
Version 0.2.0-dev | 2026-12-01

## Goal
An independently developed Alliance alt planner and learning project. PC browser next to WoW; read-only addon -> SavedVariables -> local bridge -> dashboard.

## First milestone
Collect each logged-in character's full name, race, class, faction, level, XP, rested XP, resting flag, primary professions, copper and timestamp. Account-wide schema v2 keys each character by the exact first name and surname, a combination unique within a Forever region. A rename starts a new record. A name reused after a rename or deletion resolves to the existing record for that name. Schema v1 entries are preserved in `legacyCharacters` because they do not contain enough information for a safe association. Missing values remain unknown, and unsupported schemas are preserved. No spec inference, secondary professions or Legacy calculation yet. No network, game automation, or live memory reading.

## Data boundary
SavedVariables never enter the public repository. Use only synthetic fixtures in tests. Local bridge must parse data, never execute arbitrary Lua. Dashboard must distinguish live snapshot, stale observation, planned values and unknowns. File flush only on normal logout/reload/exit, not real time.

## Local bridge

Discover the account-wide Forever FCCDB file and read schema 2 into JSON on this PC. Poll for file changes and retain the last valid snapshot in memory when the file is missing, unreadable, changing or invalid. Expose read-only JSON on IPv4 loopback for the dashboard. The health endpoint omits character data. The bridge needs no Python packages.

## Gates
Development branch and draft PR; mock tests first, actual Forever smoke test next; no merge until approved. Shared App Engineering Playbook v1.9.2 principles apply proportionately; desktop addon is not a PWA and needs a client test instead of mobile smoke.

## Roadmap
0.1 addon collector; 0.2 safe local import/bridge; 0.3 dashboard and roster; 0.4 rested and Legacy logic based on verified mechanics; 0.5 inventory/crafting.
