# Mission 007 — Bear Rebalance & Threat Recovery

Pinned WoWSims master on build **1.60.1.71309** simulates the announced Druid tuning. Public December 5 combat logs support the direct Lacerate damage and the four threat coefficients for the tested ranks. Blizzard’s December 4 announcement and hotfix history do not establish the full regional rollout or verify every talent rank. State A preserves Mission 006. B uses upstream with the current values. The announced scenario C resolves to B. Diagnostic reversions are counterfactual. [Patch evidence](PATCH_IMPACT_REPORT.md)

## Before and after

| Context | Old TPS | Current TPS | Paired TPS change, 95% CI half-width | Old → current DTPS |
| --- | ---: | ---: | ---: | ---: |
| raid-mt | 2,090.4 | 1,601.4 | -489.0 ± 0.8 | 521.7 → 515.2 |
| heavy-mt | 1,991.9 | 1,530.7 | -461.1 ± 1.3 | 666.5 → 656.1 |
| ot-idle | 1,079.3 | 836.7 | -242.6 ± 0.7 | 0.0 → 0.0 |
| dungeon-st | 1,266.7 | 953.8 | -312.9 ± 0.8 | 287.0 → 283.4 |
| dungeon-pack | 1,569.9 | 1,195.8 | -374.1 ± 0.7 | 543.8 → 537.0 |
| rage-starved | 1,302.6 | 1,007.2 | -295.5 ± 0.9 | 60.4 → 59.7 |

All rows above are matched 20,000-iteration runs. Configuration is level-60 Night Elf, original Feralheart gear and Bear APL. Incoming damage and healer assumptions vary by row. Raid main tank uses one level-63 Demon, a 2,601 base melee roll every 2 s and 650 modeled HPS with 2 s cadence. Heavy main tank uses 4,100 damage, a 2.4 s swing and 650 HPS with 3 s cadence. The dungeon pack is three level-61 Humanoids at 1,100 base swing damage every 2 s and 650 HPS at 2.5 s cadence. Inactive off-tank is assigned no enemies. [All gear and encounter comparisons](bear-before-after.csv)

The raid reference rose from 425.5 to 497.0 DPS while losing 489.0 TPS (-23.4%). Sheet Armor rose from 12,250.2 to 12,475.6, and landed physical EHP from 32,328 to 32,733. EHP excludes avoidance and healing. Damage spikes, death intervals, healing settings and individual enemy threat are archived. [Character sheets](character-sheets.json) · [Threat breakdown](threat-breakdown.csv)

| Source on raid main tank | Old TPS | Current TPS | Change |
| --- | ---: | ---: | ---: |
| Maul | 725.9 | 497.8 | -228.2 |
| Lacerate direct | 515.5 | 457.0 | -58.5 |
| Lacerate ticks | 251.0 | 180.7 | -70.3 |
| Primal Bite | 443.6 | 311.1 | -132.6 |

The combined change cannot be obtained by applying one nerf percentage to aggregate threat. Lacerate uses the number of stacks after the successful application. At zero through five existing stacks, the current direct weapon coefficients are 20%, 40%, 60%, 80%, 100%, 100%, before Rend and Tear and other damage modifiers. Periodic damage has a separate threat multiplier, keeps its three-second tick grid when refreshed and has no direct AP term. Maul and Primal Bite threat-only diagnostic toggles preserve damage samples. Swipe and Demoralizing Roar are unchanged spell controls. [Isolation records](mechanic-isolation.json) · [Upstream mechanic tests](upstream-mechanics-tests.txt)

## Threat recovery and the survival tradeoff

| Context | Best tested TPS | Gain over current baseline | Loss recovered | DTPS / TMI | Best meeting old survival point estimates |
| --- | ---: | ---: | ---: | ---: | --- |
| dungeon-large | 1,667.2 | +470.9 ± 1.4 | 128% | 1117.8 / 33.36 | 1,378.4 TPS (+182.1, 785.0 DTPS) |
| dungeon-pack | 1,482.1 | +286.2 ± 1.4 | 77% | 644.5 / 10.56 | 1,338.9 TPS (+143.1, 471.5 DTPS) |
| dungeon-st | 1,117.0 | +163.2 ± 1.4 | 52% | 361.8 / 3.06 | 1,012.2 TPS (+58.3, 283.4 DTPS) |
| heavy-mt | 1,748.2 | +217.4 ± 2.4 | 47% | 818.7 / 29.47 | 1,581.3 TPS (+50.6, 655.8 DTPS) |
| ot-idle | 1,371.2 | +534.5 ± 2.4 | 220% | 0.0 / 0.00 | 1,371.2 TPS (+534.5, 0.0 DTPS) |
| rage-starved | 1,487.3 | +480.1 ± 2.2 | 163% | 79.7 / 0.24 | 1,007.2 TPS (+0.0, 59.7 DTPS) |
| raid-mt | 1,778.4 | +177.1 ± 1.4 | 36% | 646.0 / 12.89 | 1,601.4 TPS (+0.0, 515.2 DTPS) |

A recovery fraction is the gain over current original divided by the original TPS loss in that context. The candidate column uses DTPS, TMI and observed death point estimates no worse than historical original. Survival noninferiority was outside this test. The machine-readable output includes separate paired intervals for DTPS and TMI, along with Wilson death bounds for each arm. Exact gear, talents, APL and healer model follow each run reference. [Recovery stages and intervals](threat-recovery.json) · [Threat/survival frontiers](bear-gear-pareto.json)

- **Raid main tank.** Keep the Feralheart baseline and Primal Bite priority under the tested survival limits. The offensive gear and Blood Frenzy variant recovered 177.1 TPS, while raising DTPS by 130.8 relative to current original.
- **Heavy physical damage.** The Vigilance Charm and Adaptive Combat Assistant pair with the Maul-20 policy recovered 50.6 TPS, about 11% of the loss. This held DTPS and TMI below the historical reference in the tested healer model. The outright threat winner showed 7.5% simulated death probability.
- **Three-target dungeons.** Feralheart with the five-point Rend and Tear to Natural Reaction swap plus Swipe-first recovered 143.1 TPS, about 38% of the loss, with DTPS at 471.5 versus the historical 543.8. The policy keeps Demoralizing Roar ahead of Swipe. Snap-pull puts Swipe ahead of the debuff and raised DTPS in the APL-only holdout.
- **Dungeon single target.** A 40-rage Maul threshold recovered 58.3 TPS, about 19% of the loss, under the historical survival point estimates. In the explicitly rage-starved raid model, a 60-rage Maul threshold recovered 256.0 TPS but slightly exceeded historical DTPS. It is a threat option when the healer can handle that trade.
- **Inactive off-tank.** Offensive gear plus the screened Blood Frenzy variant and no Maul exceeded the old inactive threat value. The encounter assigns no enemies to the player. Keep a separate pickup setup when taking physical damage.
- The apparent gain at the three-second dungeon boundary is an engine event-order confounder. Primal Bite averaged 0.003 casts on A and 0.998 on B. The B engine with historical rules also includes the cast and reaches 1789.7 TPS. Short horizons are standalone replays ending at the declared time, so boundary behavior can affect their results. [Diagnostic runs](diagnostic-runs.json)
- In the raid isolation series, applying the Natural Reaction dodge increment at the tested 3/5 build moved DTPS by -17.0 ± 2.3 and TPS by -4.1 ± 1.9. The proc pays rage for dodging, but the prevented hit would have paid rage too. A max-rank Natural Reaction trade often also gives up Rend and Tear. Use the Pareto rows to see that cost rather than assigning a single talent score. [Talent candidates](bear-talent-ranking.csv) · [Raw rage by source](rage-economy.csv)

## Idols and gearing

| Context | Item ID | Acquisition | TPS | Paired delta vs optimized empty | DTPS delta |
| --- | ---: | --- | ---: | ---: | ---: |
| raid-mt | 23198 | Pre-Raid: dungeon | 1601.4 | +6.4 ± 0.6 | +0.0 |
| raid-mt | 279251 | Raid-material pool | 1600.8 | +5.8 ± 0.9 | +0.1 |
| raid-mt | 272428 | Pre-Raid: vendor | 1600.8 | +5.7 ± 0.8 | -0.0 |
| raid-mt | 0 | Empty | 1595.0 | +0.0 ± 0.0 | +0.0 |
| raid-mt | 263411 | Unresolved acquisition | 1595.0 | +0.0 ± 0.0 | +0.0 |
| raid-mt | 263435 | Unresolved acquisition | 1594.4 | -0.6 ± 0.1 | -11.2 |
| dungeon-pack | 23198 | Pre-Raid: dungeon | 1386.4 | +10.9 ± 0.5 | +3.2 |
| dungeon-pack | 272428 | Pre-Raid: vendor | 1382.2 | +6.8 ± 0.4 | +2.3 |
| dungeon-pack | 0 | Empty | 1375.4 | +0.0 ± 0.0 | +0.0 |
| dungeon-pack | 279251 | Raid-material pool | 1375.4 | +0.0 ± 0.0 | +0.0 |
| dungeon-pack | 263411 | Unresolved acquisition | 1375.4 | +0.0 ± 0.0 | +0.0 |
| dungeon-pack | 263435 | Unresolved acquisition | 1374.5 | -0.9 ± 0.0 | -12.7 |

23198 is Idol of Brutality, 272428 Enraged Idol, 279251 Idol of the Ursine Twins, 263435 Mark of Urs’endris and 263411 Idol of Shifting Tides. The published holdouts optimize within the tested policy subset for each idol. Ursine Twins stays in the raid-material pool. Mark of Urs’endris and Idol of Shifting Tides remain acquisition-unresolved. Leatherworking + Enchanting stays the planning assumption. Weapon rows compare Bonecrusher and Unyielding Maul enchant alternatives without proposing a profession change. [Relic ranking](bear-relic-ranking.csv) · [Ring, trinket, weapon and enchant screens](bear-gear-pareto.json) · [Local stat sensitivities](updated-stat-weights.json)

## Cat, crossover and Tier

- raid-burst-15 1025.22 → 1025.22 DPS, paired difference +0.01 ± 0.01.
- raid-front-180 712.17 → 712.05 DPS, paired difference -0.12 ± 0.06.
- raid-rear-180 817.03 → 816.99 DPS, paired difference -0.04 ± 0.06.

These Cat changes fall within the specified ±0.5% DPS equivalence band on the tested references. No new Cat build ordering is implied. [Cat regression](cat-regression.json)

| 15-second pickup profile, already in Bear | Current TPS | Current DTPS | Observed death | Wilson 95% upper bound |
| --- | ---: | ---: | ---: | ---: |
| cat.cat | 1025.6 | 762.6 | 0.270% | 0.352% |
| cat.bear | 904.1 | 563.0 | 0.000% | 0.019% |
| bear.cat | 1667.9 | 695.5 | 0.080% | 0.130% |
| bear.bear | 1421.5 | 495.1 | 0.000% | 0.019% |

Cat talents with Bear gear improve emergency physical durability versus Cat gear in this scenario, while full Bear talents and gear sustain more threat. The encounter starts with the tank already in Bear. Recovery of an active secondary target, form transition, lead over another player, and healer reaction are not modeled. Preserve separate Cat and Bear builds at 60. [All crossover runs](cross-spec-tanking.json) · [Leveling impact](leveling-impact.md)

Current upstream implements Grovekeeper Rage 3-piece and 5-piece modifiers. The 320-second test shows Challenging Roar casts change from 1 to 2 with 3-piece. There is no validated competing-threat model for Roar’s taunt, nor a legal 5-piece kit in the pinned DB to test Barkskin uptime. The 2/3/4-piece runs are labeled raid-material research. No raid BiS is inferred. [Tier interactions and blockers](tier-interactions.json)

## Validation and remaining work

- **2,779,000 iterations across 859 distinct archived requests.** Seed 707101 for screening, 707203 for targeted diagnostics, and 707302 for matched finalist runs. The budget exceeded the initial target to independently test short-window engine differences and maintain separate 20,000-iteration baselines, candidate categories, crossovers and relics.
- Paired intervals use per-iteration differences under common seeds. Changes in APL and engine can alter event streams. Holdout intervals are nominal and do not adjust for multiple comparisons. Treat close rankings and factorial screen results as leads.
- Explicit rage-starvation time, modeled aggro loss, live gear acquisition for unresolved items, broad live rank confirmation and Tier 5-piece outcomes remain unavailable. Raw rage gain/spend/waste and cast counts are retained as observable proxies. No first-hand live client test was performed.
- Targeted legal swaps and gear candidates reuse Missions 005–006. Search coverage is limited to the tested shortlist. Gear swaps reuse validated source pairs. Profession switching was outside the tested scenarios.
- Run envelopes keep complete requests, CLI responses and seed notices. The FCC delta is versioned, approval-gated and independent of production. [Run index](RUN_INDEX.json) · [Tests](TEST_REPORT.md) · [FCC research delta](FCC_RESEARCH_DELTA.json)
