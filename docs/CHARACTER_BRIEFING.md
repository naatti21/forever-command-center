# Character Briefing and Legacy decisions

Open the Windows app or the mobile PWA at `/connected`. Character Briefing uses the latest imported game snapshot and the same model on both devices. An old `#session` bookmark opens the briefing. The Roster, Equipment, Talents, Item Library, Professions, Research and history remain available.

## Comparing activities

Choose a 20-, 40- or 60-minute window. An observed schedule range ranks above an uncertain fit. Within the same fit, a dungeon that combines distinct objectives ranks above one with fewer. A dungeon is eligible only when its native criterion is explicitly missing, the character is in the advisory band and known access does not exclude it. A known completion is shared across characters on the same observed ruleset. An unobserved ruleset uses that character’s own import. Multiple characters pursuing the same challenge do not multiply its account point.

Dungeon overlap uses a character’s wishlist, local research acquisition routes and a native ready-for-turn-in flag for a quest with an identified dungeon source. Unknown queue, travel and drop rates stay visible. Crafting milestones require an observed skill and a supported objective or an explicit comparison input. The Settings comparison panel accepts optional measured or estimated ranges, kill XP, and crafting or reputation goals. It does not record gameplay sessions. The default recommendation can be conditional when measurements are missing.

Parts of the research catalog have incomplete quest and material provenance. A missing match does not establish that the quest, recipe, item or material is unavailable. The rested model is a historical hypothesis. It uses the character’s imported XP requirement and resting status, known Well Rested rank when available, and limits the usable bonus to the modeled kill XP. Quest XP does not consume rested XP.

## Comparing ranks

The Legacy tab links to the detailed calculator. It carries the selected character’s committed ranks and point budget when recognized. Unrecognized or staged ranks stay unknown. Scenario values are estimates until measured. An outdoor Thrill comparison accepts measured recovery minutes for qualifying killing blows. Dungeon kills receive zero Thrill credit. Well Rested reports the extra bonus XP used and the recovery-time break-even. Diplomat compares exact repeat counts for the supplied payout and rounding assumption and reports a next rank that saves no additional run. Working Overtime uses supplied attempt and material estimates. Bountiful Harvest projects scarce materials only.

At level 60, compare keeping the current build with a paid change only after verifying the trainer quote and reset availability for the character. Blizzard support confirmed a US fix on December 1 and anticipated an EU fix. A December 5 player reported success, but those sources do not establish this account’s current behavior or cost. FCC does not execute a reset. [Blizzard support](https://eu.forums.blizzard.com/en/wow/t/wow-forever-legacy-talent-respec-%E2%80%93-unnecessarily-punishing-gold-cost-with-dual-spec/647051/3) · [Player report](https://us.forums.blizzard.com/en/wow/t/cannot-unlearn-my-legacy-talents-at-60/2431347/9)

## Data retention and verification

SQLite retains earlier sessions, notes and progress records. Settings can download the server archive from localhost and the local IndexedDB archive from each browser that held edits. Old addon fields remain untouched in SavedVariables. No new session operations, import or progress reporting are required.

The read-only client check compares `/fcc legacy` and the app’s last import with `Y → Legacy Challenges` after `/reload`, then checks committed ranks on another character in the same ruleset. The mock reports and build do not establish the live client response. Do not incur trainer fees to validate the calculator.
