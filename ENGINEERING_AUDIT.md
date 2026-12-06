# FCC v0.3 engineering audit

Baseline: dev/research-intelligence-v0.2 at 391671e. Reviewed the Lua collector, Readiness, Advisor, ResearchUI, Python SavedVariables parser and bridge, Research Pack builder, two browser dashboards and their fixture tests. Reviewed GitHub issue #3 and the Mission 003 rested-XP research. The managed Linux environment has no access to the user's Windows installation or a live Forever client.

| Severity | Problem and impact | Effort | Benefit and resolution |
|---|---|---|---|
| High | Two dashboards split the workflow. Navigation and filters are volatile and asynchronous views can append into the wrong screen. | Medium | Route both entry points into a shared shell. Isolate in-flight renders, preserve selection and support browser navigation. |
| High | A coherent file read can still contain a startup observation. Realm scoping, contradictory XP, field-level freshness and observation vs file-load time affect conclusions. | Medium | Retain authoritative observations, flag inconsistent progress, show field-specific timestamps and keep bounded local history. Live event ordering remains a verification gate. |
| High | Numeric variant IDs can be interpreted as verified item stats. | Low | Preserve original links and numeric tokens. Unknown suffix resolution withholds base stats on the equipped variant. Use indexed Forever research for comparison. |
| High | Rested amounts and Bridge synchronization can be mistaken for live data, especially after level-up or in an unknown rest area. | Low | Keep measured values immutable. Separate conditional model and its inputs. Show why estimates are unavailable. |
| High | The old profession plan incorrectly advises the main to replace Skinning. | Low | Use the new confirmed player account plan and show latest measured skills separately. |
| Medium | Some research UI displays raw JSON and build mismatch blocks recommendations without identifying affected dependencies. | Medium | Build dedicated acquisition views, contextual evidence, and patch triage using Mission 004 affected groups. Preserve source files for diagnostics. |
| Medium | Large catalog load and repeated DOM rebuilds affect responsiveness. | Medium | Reuse the compiled pack and cached assets, bound library results and avoid replacing the active view after an unchanged poll. |
| Medium | Snapshot history is ephemeral. A database would add dependencies without addressing identity or measurement quality. | Low | Use a separate bounded, deduplicated browser history for observations seen while the app is open. Retain the existing goals store and backup schema. |
| Medium | Optional APIs and other addon formats are insufficiently verified. | High | Retain the existing guarded talent and link readers, native tooltip and manual exchange. Leave Polestar, Syndicator, Auctionator and DBM unsupported until interface evidence is available. |
| Low | Manual update can replace a working pack with stale files. | Low | Keep the deterministic pack validation and separate distribution artifacts. Retain release rollback instructions. |

The localhost Host/Origin checks, constrained Lua SavedVariables parser, per-character addon settings and deterministic research generator are useful existing components. The addon continues to perform only collection and research lookup. FCC1 and FCCPLAN1 remain unchanged in format. Windows startup, DaylightUI interaction, the reported Shaman observation, exact live item-link field positions and Forever rested rates require device-side evidence.
