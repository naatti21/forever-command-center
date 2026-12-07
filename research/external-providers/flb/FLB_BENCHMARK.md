# FLB vs. FCC Missions 005–007

The FLB measurements in this report are **released-addon scores and set selection** from an isolated WoW API fixture. The FCC numbers are **previously archived combat simulations**. There is no direct units conversion between them and no new combat simulation was run.

## Matched inputs and limits

- All six level-60 comparisons use a Night Elf Alliance Druid, two-handed weapons and Leatherworking 300 plus Enchanting 300 as the acquisition assumption. The FLB fixture received the corresponding FCC reference loadout as owned comparison gear wherever its item ID existed. It used the native FLB planner and default Cat or Bear model weights unless marked otherwise.
- An ephemeral item blacklist restricted FLB to the independently indexed FCC Mission 005 default, Darkmoon and PvE reputation pools. PvP, unresolved sources, the known Grovekeeper raid-material crafted IDs and Ursine Twins were excluded. This matches the shared **pre-raid acquisition intent** and provides a common starting pool. Source rules, item coverage, quest state, classes of available variants and character skill checks can narrow that pool differently. Synthetic ownership and profession values were test settings only.
- Each primary FCC build has **2/2 Nature's Reach**. The fixture used FLB's native +4-point talent Hit override, with Night Elf identity. No FLB input accepted the complete FCC talent string, its rear/front status, the creature category, raid buffs, rotation, encounter duration, incoming damage or healing model. Comparisons therefore match the supported character factors and pool, with contextual model mismatches explicitly retained.
- Gear comparisons are by slot-compatible base item ID, with interchangeable ring and trinket slots. FLB captured the supplied comparison links where available. FLB and WoWSims may resolve suffix and enchant identities differently, so the counts do not certify exact variant parity. Candidate enchant optimization was disabled in the default pass and checked separately on the M007 Bear raid profile.
- Exact patch/engine equality was unavailable. FCC Mission 005 pinned `6d9f826e21a1a0f5b0a93c79e26f63917aa77cf9` and item build 1.60.1.71139. Mission 006 pinned `fe67265b77c8c5ccda0ca425a96d56590222aee1`. Mission 007 current used `d32a77a6331d7dc3ac780cf005855b4f3b7efbbe` and spell build 1.60.1.71309. FLB v1.14.0 ships Dec 1 model weights and various later data files with no matching immutable engine or build metadata. [FCC M005 contexts](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-005/cat-contexts.json) · [M007 lock](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-007/ENGINE_LOCK.json)

## Original combat references and measured planner overlap

| FCC reference | Archived WoWSims result | Same base item IDs in FLB's 16 picks | FLB main hand / relic in the constrained fixture |
| --- | --- | ---: | --- |
| M005 Cat Maximum, 180 s rear Demon, bleed-pool, `050022-55000032023012125001-055` | 817.14 ± 0.37 DPS | 12 | Beastslayer's Trident / Idol of the Dream |
| M005 Bear threat reference, raid MT, Lacerate, `050022-5023020212310212501-055` | 2,276.33 ± 2.85 TPS, 595.04 DTPS | 8 | Tuskblade Halberd / Idol of Brutality |
| M006 Cat, Dream and bleed-pool, 180 s rear | 816.91 ± 0.37 DPS | 12 | Beastslayer's Trident / Idol of the Dream |
| M006 Bear, Idol of Brutality and Enrage, raid MT | 2,095.96 ± 2.51 TPS, 530.95 DTPS | 9 | Tuskblade Halberd / Idol of Brutality |
| M007 current Bear raid MT, original Feralheart and prior APL, `050022-5023030212310112501-055` | 1,601.4 TPS, 515.2 DTPS | 9 | Tuskblade Halberd / Idol of Brutality |
| M007 current Bear three-mob dungeon, Feralheart and Natural Reaction with Swipe-first | 1,338.9 TPS, 471.5 DTPS | 9 | Tuskblade Halberd / Idol of Brutality |

The Cat M005 holdout run prefix is `0fe9a4e5`. The M005 Bear reference is `eb2f6f14`. The M006 Cat and Bear references are `422b3274` and `1d997816`. The M007 current Bear runs are `ea2ebfd8` and `e123b46f`. M007's separately matched Cat replays remained within their declared ±0.5% DPS band. [M005 Smart BiS](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-005/smart-bis.json) · [M006 relic trials](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-006/MISSION_006_REPORT.md) · [M007 results](https://github.com/naatti21/forever-command-center/blob/feral-simulation-lab/feral-simulation-lab/mission-007/MISSION_007_REPORT.md)

## Why the recommendations diverge

- **Cat weapon.** M005's reference used Bonecrusher, while FLB selected Beastslayer's Trident. The independently indexed Trident has +26 Agility, +16 Hit Rating in the simulator encoding and a Beast-specific AP bonus. Bonecrusher has +26 Strength, +14 Crit Rating and an Undead-specific AP bonus in that encoding. Neither conditional AP bonus should be counted on the reference Demon. Different default marginal valuations, Hit room and contextual creature treatment can change the choice. This audit did not establish the per-component cause of the weapon ordering.
- **Cat neck and accessory pool.** The released FLB item table did not contain the FCC reference Amulet of the Darkmoon, and the fixture had no live tooltip fallback for this ID. FLB selected Mark of Fordring in that slot. It is an availability/catalogue discrepancy before any performance conclusion. A live numeric ID can lead FLB to query game item data for item scoring, but that is not proof the native acquisition planner discovers the item. The native planner also used the Cleansed Vilebranch Medallion, whose indexed benefit is partly area-specific. Generic ranking cannot substitute for a location test.
- **Bear weapon and priorities.** Tuskblade Halberd brings Agility, Stamina and Expertise. Unyielding Maul adds Stamina, Defense and bonus Armor. The default FLB blend and 80% Damage selected Tuskblade in the M007 fixture, while 20% Damage selected Unyielding Maul. The overlap with M007's Feralheart control changed from nine pieces at default, to five at 80% Damage and ten at 20% Damage. Enabling candidate enchants kept nine matched IDs and the same weapon in this particular comparison. This result is consistent with the models emphasizing different inputs. It cannot settle rage stability, a healer-dependent survival limit or a December threat coefficient.
- **Relics.** Under the tested pool, FLB and FCC agreed on Idol of the Dream for Cat and Idol of Brutality for Bear. The same score order cannot replace M006's Dream vs Howling duration and rotation evidence, or the M007 Bear comparison of Brutality, Enraged and raid-material Ursine Twins. In M007's dungeon holdout, Brutality and Enraged both improved TPS relative to optimized empty, with different DTPS effects and a selected APL per idol.
- **Encounter separation.** The M007 raid and dungeon fixtures produced the same FLB main hand and relic under the matched weights. WoWSims used different action priorities and target/healing assumptions. FLB's cap and blend settings cannot represent that physical-damage versus opener trade-off.

The level-35 Cat fixture produced current per-slot and five-level look-ahead recommendations. It did not produce the level-60 whole-set plan. This confirms usable lower-level recommendations in the model. The level-60 FCC raid benchmark cannot validate their actual leveling performance.

## Bounded candidate sets for later simulation

These are **FCC baseline plus named substitutions**, sourced independently from Mission 005's catalogue. They are experimental designs, not exported FLB sets or new BiS recommendations. Keep the original loadout, talents and exact variant IDs in each initial pairing. Use M007 current for the Bear comparisons.

| Candidate | Change from archived FCC set | Future comparison |
| --- | --- | --- |
| C1 | M005 Cat Maximum, replace only Bonecrusher with Beastslayer's Trident (279910) | Same legal shared enchant, paired 180 s rear Demon and a separate Beast scenario. Compare temporary front exposure only as a distinct run. |
| C2 | M005 Cat Maximum with Mark of Fordring (15411) and Cleansed Vilebranch Medallion (270275) in distinct one-change arms, then combined if warranted | Keep Darkmoon acquisition explicit. Separate generic and area-eligible trinket encounters. Use matched alternatives rather than modeling acquisition through FLB score. |
| B1 | M007 Feralheart main-tank reference, substitute Tuskblade Halberd (280059) for Unyielding Maul (18531), then test both with one shared eligible enchant | Paired raid MT and heavy physical, TPS, DTPS, TMI, rage and death bound. Revisit the APL only once the gear trade-off is established. |
| B2 | M007 original Feralheart Bear, keep its weapon and isolate Defender's Grip Stabilizer (272440) or Adaptive Combat Assistant (272437) in the same trinket slot | Short heavy damage burst and sustained dungeon pack. Verify on-use and shared cooldowns, then compare against the original trinkets. |

No manually transcribed full FLB roster of items, weights or catalogue data is redistributed here.
