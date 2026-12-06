# Feral hybrid leveling impact

**Mechanics and spell data only.** The current build is tested with level overrides in the archived additional runs. The hidden schema fields do not make a DPS/TPS prediction for a lower-level Druid valid. The analysis retains the Mission 003 mixed path and the plan to use current talent points through level 60, then run separate full Cat and Bear builds. [Mission 003 mixed path](../mission-003/leveling-paths.json)

| Ability | Evidence from the pinned Druid spell ladder | Practical consequence |
| --- | --- | --- |
| Bear Form / Dire Bear Form | Level 10 / 40 | Compare Bear and Dire Bear separately. The same base armor addition receives different form multipliers in the engine. |
| Maul | Ranks at 10, 18, 26, 34, 42, 50 and 58 | Maul replaces a white swing. When a short pull or low incoming damage leaves little rage, use it after keeping enough rage for the next important global. |
| Swipe | Feral Bear ranks at 16, 24, 34, 44 and 54 in the selected ladder | Its immediate multi-target damage gives it a stronger relative case on short packs. Other Swipe rows exist and should not be substituted for the Bear ladder. |
| Lacerate | Spell ranks at 25, 34, 42, 50 and 58. Talent requires at least 15 prior Feral points and Savage Fury 2/2. | Rank 1 can be selected at 25 in a qualifying build. The mixed schedule assigns it at 40. It is still useful against a durable priority target, especially with time to build stacks. |

The mixed path places Feral Swiftness at levels 15–16 and Thick Hide at 17–19. The tuning increases the case for defensive future talent points if actual play is mostly dungeon tanking. Keep the existing path for solo/dungeon play without a respec. Natural Reaction can grant rage on dodges in Bear, but avoiding a hit also removes the rage that hit would have generated. There is no measured sub-60 cutoff for changing the next point. [Pinned Druid spell ladder](https://github.com/wowsims/forever/blob/d32a77a6331d7dc3ac780cf005855b4f3b7efbbe/sim/druid/spell_data_auto_gen.go) · [Pinned spell rows](https://github.com/wowsims/forever/blob/d32a77a6331d7dc3ac780cf005855b4f3b7efbbe/sim/core/spelldata/spells_auto_gen.go)
