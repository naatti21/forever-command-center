# Forever Command Center — APP-SPEC
Version 0.1.0-dev | 2026-11-30

## Goal
An independently developed Alliance alt planner and learning project. PC browser next to WoW; read-only addon -> SavedVariables -> local bridge -> dashboard.

## First milestone
Collect each logged-in character's name, realm, race, class, faction, level, XP, rested XP, resting flag, primary professions, copper and timestamp. Account-wide schema v1 keyed by player GUID. Missing values remain unknown; unsupported schemas are not overwritten. No spec inference, secondary professions or Legacy calculation yet. No network, game automation, or live memory reading.

## Data boundary
SavedVariables never enter the public repository. Use only synthetic fixtures in tests. Local bridge must parse data, never execute arbitrary Lua. Dashboard must distinguish live snapshot, stale observation, planned values and unknowns. File flush only on normal logout/reload/exit, not real time.

## Gates
Development branch and draft PR; mock tests first, actual Forever smoke test next; no merge until approved. Shared App Engineering Playbook v1.9.2 principles apply proportionately; desktop addon is not a PWA and needs a client test instead of mobile smoke.

## Roadmap
0.1 addon collector; 0.2 safe local import/bridge; 0.3 dashboard and roster; 0.4 rested and Legacy logic based on verified mechanics; 0.5 inventory/crafting.
