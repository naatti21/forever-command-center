# FCC Legacy tracker

The **Legacy** tab reports the last native achievement import from the selected
player's observed ruleset (Hardcore versus non-Hardcore). On an unobserved
ruleset, it uses only the selected character's import. It does not merge
unverified status across rulesets, infer credit from kill history, or assume
unavailable data means incomplete. Account challenges and each character's
committed perk allocations are separate. Pending/staged changes are not
exported as committed. Candidate characters are from the observed roster, not
planned alts. The dungeon ranges are planning suggestions, not rules for
earning criterion credit. A confirmed missing criterion uses the same level-band
and ruleset checks for the main and all alts, with no character-specific exceptions.

## Legacy trees

The page draws the three trees from `research/legacy-tree.json` (perks, max ranks, 5/10 point gates, prerequisites
and FCC's layout). `tests/test_legacy_tree.py` fails if it drifts from `local_bridge/legacy_optimizer.py`. Committed
ranks come from the addon; a perk is matched by spell id first, then by name, and a perk FCC does not know is
listed under the trees and still counts toward its tree's gate. States: can take a point (requirements met and a
free point), partly ranked, maxed, locked (with the reasons), and requirements met when no point is free or the
budget is unknown. The pure rules are in `local_bridge/dashboard/legacy-model.js` (`tests/test_legacy_model.cjs`).

## Route to 16 points

The page, the addon's Legacy > Route and the movable window (`/fcc route`) list which points to earn next until the
account has the 16 a character can spend. Costs are in `research/legacy-route.json` (sources and limits are in the
file); `tools/build_anywhere.py` copies them into `addon/ForeverCommandCenter/LegacyRoute.lua`. The rules are in
`route` of `legacy-model.js` and in `ns.legacyRoute`, and `tests/fixtures/legacy-route.txt` keeps the two equal
(rewrite with `node tests/test_legacy_model.cjs --write`).

Novice Spelunker adds up across the characters (Teemu 2026-12-24: one dungeon on the Mage finished it).

Order: crafting 150, Novice Spelunker, crafting 225 up to 50 g, the highest character's next level point when it is
within 45 h, then level 25s and PvP rank 3 by hours, the dear 225s and the long level points. A challenge counts as done when the game says so or a saved character
already meets it. Challenges are matched by name ("Journeyman Alchemist", "Novice Druid", "Rank 3"), so a localized
client shows finished ones as open unless a character meets them. Hardcore has other challenges and gets no route.

## Dungeon suggestions

Suggestions cover every unfinished challenge, not only Novice Spelunker. A criterion is suggested
when the game reports it as missing (`complete=false`) and its dungeon's planning band contains the
character's last saved level. Not observed criteria are never suggested.

Bands live in one catalog, `research/legacy-dungeons.json`, which the app loads directly.
`tools/build_anywhere.py` copies it into the generated block in `addon/ForeverCommandCenter/Legacy.lua`,
and `tests/test_legacy_dungeons.py` fails if the copies drift apart. Each band has a source.
`handoff` bands came with the Legacy handoff. `classic` bands are common Classic Era ranges that
have not been verified for Forever. Names match without case, punctuation or a leading "The", with
aliases such as *Stormwind Stockade*. Players can adjust a band, or add one for an unknown dungeon, on
the Legacy page. These overrides are stored per browser and do not reach the addon.

The in-game **Legacy** tab or `/fcc legacy` offers a searchable challenge list
and recommends confirmed missing, level-appropriate Novice Spelunker criteria.

On login, relevant achievement events, debug capture and logout, FCC reads
the achievement/criteria APIs used by Blizzard's Legacy screen. The bridge
publishes the data only after the SavedVariables file is flushed by logout
or `/reload`. The app shows the import time, and unknown fields stay unknown.

## Native sources and test

- [Blizzard's published Legacy system guide](https://worldofwarcraft.blizzard.com/en-gb/news/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system).
- [Forever UI source mirror, Legacy System](https://github.com/Gethe/wow-ui-source/tree/e52e9b10ac9a55e7e3a7956f407da0872bf8a922/Interface/AddOns/Blizzard_LegacySystem): First-party Lua as shipped by the game. `Blizzard_LegacyChallenges.lua` enumerates categories, `Blizzard_LegacyAchievementOverrides.lua` reads each challenge's Legacy currency, and `Blizzard_LegacyTree.lua` looks up committed configs by tree.
- [Client achievement record](https://www.wowhead.com/forever/achievement=62031/novice-spelunker). Both observed IDs 62031 and 64016 describe the Novice Spelunker challenge; the addon does not assume which variant a character can see.
- [Shadowfang Keep Group Finder band](https://www.warcrafttavern.com/forever/guides/shadowfang-keep/). Other initial dungeon ranges are advisory where sources disagree.

Windows/game check still required: with the updated addon, compare the
**Novice Spelunker** list under `Y → Legacy Challenges` against FCC after
`/reload` and **Sync now**. Compare one known complete and one known missing
criterion; switch to an alt, confirm roster candidates and compare committed
ranks; temporarily stage but do not apply a perk and check FCC does not present
it as purchased. Capture unsupported or mismatched APIs as unknown and report
the build number, not raw SavedVariables or account information.
