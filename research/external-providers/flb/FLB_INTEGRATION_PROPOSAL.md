# Optional FLB provider for FCC

**Recommend coexistence now.** If the author confirms permission for local persistence across devices, offer an opt-in, read-only score provider in a later FCC release. The evidence supports useful, narrowly scoped scores for a player's chosen spec line. It does not support a public whole-set interface or exact correspondence with the FCC simulation model.

## Proposed boundary

1. **Addon.** FCC remains functional if FLB is missing, old, disabled or not ready. An optional dependency may order loading without adding a requirement. Feature-detect the global API, version and function presence after login. Make calls outside combat on a capture request or a slow, coalesced refresh. A single OnChanged listener marks data dirty and item-load callbacks may permit a bounded retry. Score only a capped set of links, such as equipped items and explicitly chosen candidates. Do not iterate the third-party catalogue.
2. **Observations.** Capture addon version, API version, capture time, game build as observed by FCC, character identity, selected FLB spec/setup, comparison mode, weight source label if allowed, and item ID plus variant/enchant metadata FCC already observes. Store score or gain, availability state and source provenance. The source's research engine revision is unknown. Use finite ranges and tri-state availability for missing, pending and known zero. Treat FLB's line number as ephemeral. Identify it by descriptive attributes plus the time of capture and refresh the spec-line list before reading numeric outputs.
3. **Transport.** After permission, a bounded optional record can travel with normal FCC SavedVariables and the existing Bridge, using logout or reload. The Bridge validates these rows as external provider observations, under a separate versioned namespace. The App reads the latest valid data and preserves independent FCC and game observations. No direct FLB file reading, network call from Lua, internal table access or automation.
4. **Presentation.** Show an optional “FLB estimate” section, its comparison mode, age and any acquisition caveat. Use the label “score points.” Never add it to DPS/TPS, treat it as observed character power, or assign a missed item zero value. If stored context is incompatible, hide the comparative claim and keep the external source label. Mobile shares the same optional row, with the time of the last game observation and separate offline status.
5. **Compatibility.** Use v4 for spec-line deltas, v5 where a verified v5-only field matters. The user's current gear versus an unnamed FLB equipment set is an important limitation. GetSpecLines exposes comparison mode, not the actual items in the comparison set. GetWeights does not accept a line ID. A raw weight request does not authenticate another line's weights.
6. **Consent and rights.** Calling the public API is allowed by its published terms. Ask the author to confirm that bounded derived score rows can be persisted in personal FCC data and surfaced on a user's other devices. Initial FCC should use no copied weights, third-party tables or assets. Preserve physically installed FLB. FCC must not offer an invented export that serializes FLB's internal complete set. A user may independently record their own gear in FCC, or ask FLB for a documented opt-in structured export.

## Feature ownership

| Capability | Recommendation |
| --- | --- |
| General item score, sidegrade or upgrade hint | Integrate optionally after permission and live validation. Distinct from authoritative acquisition and FCC simulation. |
| Named weight profiles, manual FLB1 and Pawn import | Coexist. A future FCC desktop exporter can transform **FCC-owned** numbers for FLB. Keep basis, scope, and omitted stats visible. |
| Item search, filters, source blacklist, gear locks, enchant selection, gearing actions | Reuse the established FLB workflow. FCC can improve its own research navigation without recreating the planner or invoking gear changes. |
| Complete optimized-set export | Avoid private internal access. Public contract does not expose it. Request an author-supported read if warranted. |
| Tank Damage/Survival scalar | Coexist as a provider exploration preference. FCC maintains separate axes with appropriate encounter assumptions. |
| Multiple specs and leveling | Use FLB on its own for broad per-character suggestions. FCC can attach a provider score to a planned goal when explicitly captured. |
| Combat Skill, Expertise caps and facing, proc scheduling, exact gear/patch validation | Retain in FCC Research. |
| Roster, profession projects, mobile sessions, notes and offline synchronization | Retain in FCC. Avoid mirroring FLB's private storage or adding a new optimization engine. |

Acceptance before implementation: installed-release and version drift check, confirmed license boundary, native tooltip-versus-API fixture and live equality, pending load recovery, malformed/stale snapshots, independent off-spec selections, provider missing/uninstalled, suffix and enchant variant preservation, live combat load and unknown acquisition separation. No adapter or addon changes were made in this investigation. [Public API](https://github.com/thunder426/ForeverLevelingBiS-API) · [Provider benchmark](FLB_BENCHMARK.md)
