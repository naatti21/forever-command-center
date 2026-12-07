# FCC weight compatibility with FLB v1.14.0

**Use an explicit FLB-specific export.** The existing raw FCC and Sharpie Pawn strings both parse successfully but apply different incorrect scaling in FLB. A corrected mixed-unit Pawn input and an FCC-authored FLB1 input were tested through parsing, creating a profile, public API readback and FLB1 serialization and re-parse. This was the released Lua under a fixture. No live paste or FCC integration was performed.

## Unit mapping

The FCC source is the Mission 004 level-60 Pre-BiS rear Cat 20,000-iteration finite-difference export, derived from the Mission 003 reference. Its numeric origin is WoWSims commit `eaf385d96a62657790529a5002896c7fba9604ca`. The engine maps 10 Hit Rating, 14 Crit Rating, 10 Expertise Rating and 10 Haste Rating to one percentage point in the tested level-60 convention. The interchange units are separate from what the game displays on item tooltips.

| FCC derivative basis | FLB1 field and value | Input in an FLB-targeted Pawn string |
| --- | --- | --- |
| DPS per Agility, Strength, AP | `agi`, `str`, `atkpwr`, identity | `Agility`, `Strength`, `Ap`, identity |
| DPS per Hit Rating | `hitPct`, multiply by 10 | `HitRating`, multiply by 10. FLB interprets this Pawn name as per +1 percentage point. |
| DPS per Crit Rating | `critPct`, multiply by 14 | `CritRating`, multiply by 14. Same percentage-point convention as Hit. |
| DPS per Expertise Rating | `expPct`, multiply by 10 | `ExpertiseRating`, keep rating derivative. FLB multiplies by 10 itself. |
| DPS per Haste Rating | `hastertng`, keep rating derivative for this release | `HasteRating`, keep rating derivative. FLB translated it to the same value before normalization. The legacy key round-tripped despite being absent from `GetStatKeys()` in the fixture. |
| DPS per equipped weapon DPS | `dps`, identity, with matched weapon setup | `MeleeDps`, identity. Avoid overlapping generic and hand-specific keys because FLB adds overlapping entries. |
| DPS per Feral Combat Skill | Unsupported. Keep it in FCC. | No compatible native key established. Omit and mark the export partial. |

Pawn imports normalize the Druid scale to AP=1 when a positive AP weight is present, and round retained weights. The values in the next table are derived from **FCC’s own inputs**, in normalized FLB score points. They do not reproduce the provider's default weights. FLB1 retained literal supplied values up to the format's rounding after choosing an explicit normalization convention.

| Fixture input | Hit / percentage point | Crit / percentage point | Expertise / percentage point | Haste / rating |
| --- | ---: | ---: | ---: | ---: |
| Existing generic FCC Pawn | 1.910 | 2.176 | 18.915 | 0.810 |
| Existing Sharpie Pawn | 19.104 | 30.469 | 189.153 | 8.103 |
| Corrected FLB-targeted Pawn | 19.104 | 30.469 | 18.915 | 0.810 |

The generic string therefore underweights Hit by 10× and Crit by 14×. The Sharpie string overweights Expertise and Haste by 10× in FLB. The corrected test input was:

```text
( Pawn: v1: "FCC Cat60 FLB test": Agility=0.69128899, Strength=0.60035782, Ap=0.25028512, CritRating=7.62599600, HitRating=4.78134077, ExpertiseRating=0.47342114, HasteRating=0.20281116, MeleeDps=2.18558537 )
```

Select `DRUID / feral / twohand` on import for this comparison. The string contains no talent tree, caps, AP normalization metadata, combat-skill value, or encounter. Treat it as a compressed local derivative for the named gear and rotation. An FLB1 test string that included a Feral Combat Skill key reported it skipped and omitted it on export. Do not adjust the remaining weights to silently compensate.

## Expertise and contextual limits

The scorer assigned an unchanged, positive marginal score to a synthetic +1 percentage-point Expertise item at **0%, 6%, 12%, and 25%** existing Expertise on other gear. The positive Hit control stopped scoring at 12% and 25% before the swap, above the fixture's level-60 8% cap. This isolates an important difference: FLB continues pricing Expertise beyond dodge-cap territory, but it does not calculate the residual parry benefit of facing the target, remove the excess in a rear attack, or stop at a verified parry cap. The FLB score cannot answer whether Expertise is still a DPS upgrade in the current front or rear encounter.

Hit past cap also needs scrutiny. The level-60 model applies whole-set and replacement-aware Hit rules, and a custom profile can provide a second or over-cap weight. The FCC derivative is only a local estimate and should not be carried across a different cap, build, gear bracket or fight duration. A custom Bear import can express separate test weights, such as a TPS-only probe, but combining TPS with DTPS or TMI into a single authority would hide the actual survival trade-offs. Mission 007's Bear weights are screening sensitivities, with signs and units to review independently.

[Mission 004 weight source](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-004/export-stat-weights.json) · [Mission 004 Pawn variants](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-004/export-samples.json) · [Pinned M007 rating constants](https://github.com/wowsims/forever/blob/d32a77a6331d7dc3ac780cf005855b4f3b7efbbe/sim/core/base_stats_auto_gen.go)
