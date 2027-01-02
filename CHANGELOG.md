# Changelog

## 0.27.2 FCC opens right away

- The desktop shortcut opens the version you have at once. New versions download in the background, and FCC moves to them by itself a moment later. Before, the window stayed black until the whole update was in place.
- The start window says what it is doing.
- FCC remembers where Python is, so it no longer searches for it on every start.
- Starting or stopping FCC while an update downloads works, and a version that does not start is replaced by a newer one when there is one.
- The first start after this update still works the old way. The change shows from the second start on.

## 0.27.1 Saving that works, better Legacy estimates

- The game blocks addons from saving by themselves, so the automatic save while you were AFK never worked. Instead, a small window in rest areas offers to save for the desktop and phone with one click. It asks at most once an hour and stays away in combat. `/fcc autosync off` turns it off.
- Legacy route: hours to level 25 follow how long each level takes, measured on nine characters. The last levels before 25 are the slow ones, so level 19 to 25 now shows about 17 hours instead of 7.
- Legacy route: a profession that is partly done shows only the cost that is left. Leatherworking 141 to 150 is about 2 gold, not the 14 of the whole way. The cheapest step comes first.

## 0.27.0 The route to your Legacy points

- Legacy now opens with a route: which points to earn next, cheapest first, until you have the 16 a character can spend. It follows your own characters: their levels, professions and finished challenges.
- Each step says who does it, what it costs in gold or hours and, for leveling, how much rested that character has. What follows is listed too, in case you skip a step.
- New in game: a small window you can drag anywhere. It opens by itself when your character has Legacy points to spend, with a suggested perk, and beside the game's own Legacy window. It stays away in combat, and closing it keeps it closed until you earn another point.
- "Auto-open: off" in that window stops it from opening on its own. Open it any time with Pop out on Legacy > Route or with /fcc route.
- Spent Legacy points now update in FCC right away.
- Briefing recognises the profession challenges by their names in the game, such as Journeyman Alchemist.
- Gold and hours are estimates from other players, not measured on your characters.
- This update adds a file to the addon, so it installs the next time WoW is closed.

## 0.26.0 Item stats at a glance, rested time in days

- The time to a full rested pool reads in days and hours everywhere, for example "full in 2 d 5 h". Briefing also names the day and time.
- On the desktop, point at any item to see its stats, its points for your build, what changes against the item you wear and where it comes from. You no longer need to open the item and come back. Keyboard focus shows the same card.
- On the phone, a tap opens the same card over the page. Close it to continue where you were, or choose All details.
- In game, pointing at an item in the FCC window shows the worn item beside it and how many points it adds.
- In game, Gear > Worn marks each slot that has an upgrade with the points it would add. Point at the slot to see the item and where it comes from. Empty slots show theirs too.
- In game, right-click an item in a list to mark it as a gear target or to clear the mark.
- In game, Briefing and Professions > Characters show when each character's rested pool is full. Point at the Briefing card to compare all your characters.
- Item details in game are shorter: points, the stats behind them and the gain are on one card.

## 0.25.0 Research for every class

- Research now covers all 9 classes and 28 builds on the desktop, the phone and in the game, not only Feral. For each build FCC simulated the best gear from three sources (dungeons and quests, everything but raids, with raids), ranked the alternatives in every slot, measured what each talent is worth and compared the class's builds with each other.
- Research opens on the build you play; pick any other class and build at the top. A character below 60 also gets links to what helps now.
- Every class has a researched level 60 talent build. "Use as my talent plan" on Research takes it into use, also in the game under Talents > Build, and the next pick then glows in the talent window.
- Item pages show which builds tested the item and how it did. The Item Library can list only items simulated for your build.
- Gear suggestions no longer pair items the game does not let you wear together (two rings of the Watchers, two Everlook trinkets), and Frostwolf and Stormpike rewards show only for their own faction.
- Suggestions in Agent Exchange, the talent search and the evidence filters work for every class. Cat and Bear choices, Feral exports and Feral patch notes no longer show up for other classes.
- Restoration Druid and Discipline Priest are still estimates without simulated numbers: the simulator cannot heal with them. All results are for level 60.
- The earlier Feral studies are kept at the end of the Cat and Bear pages.
- This update adds files to the addon, so it installs the next time WoW is closed.

## 0.24.0 Gear help for every class and build

- FCC now ranks gear for all 9 classes and 28 builds, at every level. It reads your build from your talents; pick another one on Equipment or in the new in-game Upgrades view. A choice made in the app also reaches the game.
- New in game: Gear > Upgrades lists the best item for each slot that you can wear now and go and get, with its source. Dungeons shows the loot your class can use, dungeons for your level first. Tooltips, item details and Briefing show points for your build.
- Equipment, Item Library and Dungeons on the desktop and phone cover about 7,700 items for every class instead of the 127 Feral ones. The library starts with what your class can wear.
- Weapons count: weapon damage is part of the points, and suggestions follow how the build fights (a two-hander for Arms, daggers for Assassination, a shield for tanks).
- Simulation has 8 more builds: Marksmanship and Survival Hunter, Assassination, Combat and Subtlety Rogue, Arms and two-handed Fury Warrior, and Restoration Shaman.
- The built-in points come from level 60 simulations, so they are a rough guide while leveling. Restoration Druid and Discipline Priest are estimates. Your own level 60 stat weights still come first. Item data starts around level 12.
- This update adds files to the addon, so it installs the next time WoW is closed.

## 0.23.0 Everything in one view

- In-game Talents has its own row of buttons: Tree, Pick order and Build. The whole tree, the pick order and the build settings each fit the window without scrolling.
- The mouse wheel turns the page of a list when the view has nothing to scroll.
- Legacy points are a card with a progress bar and the time of the last observation.
- Upgrades by dungeon lists the dungeons with the most upgrades first, following the Role and Phase filters.
- Briefing suggests choosing gear targets when nothing else is waiting. The minimap button lights up under the mouse.

## 0.22.0 A clearer in-game window

- The in-game window has a new look: FCC's own icons on the tabs, a class portrait, cards with progress bars, a slim scrollbar and a soft shadow. The minimap button is round and can be dragged around the minimap. The gear-target tracker and the panel beside the talent window share the style.
- Long lists are gone. Lists open one short page at a time with Previous and Next, and each row shows one thing on the left and its status on the right.
- Gear, Legacy and Professions each have one row of buttons under the tabs. Gear: Worn, Dungeons, Targets, Research, Patch. Legacy: To do, Complete, All. Professions: My skills, Characters, Alliance plan, Idol of the Dream. Switch between them without going Back.
- The whole talent tree fits the window without scrolling. Click a mark or tag on an item again to clear it.
- This update adds files to the addon, so it installs the next time WoW is closed.

## 0.21.0 Phone Briefing

- On paired phones, Briefing picks the newest character observation from the PC or your saved Drive copy. See estimated rested XP, time to full, and the most rested leveling character.
- Check current and upcoming dungeon bands, missing Legacy goals and eligible alts together. Gear opens on demand. Manage Google sign-in in Settings.
- Drive now also stores XP, resting state, Well Rested rank and dungeon challenge progress. Other tabs keep using the PC snapshot.

## 0.20.0 Optional Drive backup (preview)

- After setup, the PC sends a compact character and gear snapshot to private Google Drive app storage. Open the read-only backup on the phone even after the PC shuts down. The last successful download stays available offline. No Google connection is made by default.

## 0.19.1 Talent plan delivery

- Talents now waits for the PC to confirm that it wrote your character’s exact build before suggesting Sync. A previous plan’s gold highlight is no longer shown as confirmation of a new save.

## 0.19.0 Simulation plans and addon updates

- Save a simulation build directly to the named character. Confirm before replacing a different plan. A leveling character can follow the level 60 target without applying stat weights. Manual import remains available for rotation thresholds.
- Leave WoW running for compatible addon updates. Once FCC reports the installed version, press Sync in the in-game FCC window or type /reload out of combat. Close WoW for first installs and changes to the addon file list.

## 0.18.0 Shared dungeon goals and Gear breakdowns

- Briefing groups missing Legacy dungeons by objective and lists every character in range. Completing a criterion on one character clears the suggestion for others in the same ruleset.
- Select an equipped item in Gear to see the largest contributions to its estimated score, including enchants. The breakdown follows the selected slot when its enchant changes. A different item returns you to Gear.
- Dungeon shortcuts now come before the research list. Cat and Bear research notes are separate from your personal score.

## 0.17.0 Find the next challenge and check your gear

- Open a suggested dungeon in Legacy to see its missing criteria. Page through every challenge, including those past the old 18-row limit.
- Six more Forever dungeons, including City of Dalaran and Blackmaw Hold, can appear when your character is missing a criterion. Check preview ranges in the group finder.
- Professions puts your skills and trainer hints first. Expand the saved roster or the full Alliance plan when you need it.
- Check the selected character's age separately from the PC sync. Equipment shows when gear was seen, tells you how to capture missing gear and lets you jump to weapons on your phone.

## 0.16.3 Addon window stays put when you switch tabs

- The addon window now keeps one size and place on every tab. It used to shrink on the Briefing and grow on Gear, Talents, Legacy and Professions, so it jumped around when you switched tabs; the Research views opened from Gear, item details and Back no longer move it either.
- After you drag the window, it stays exactly where you left it.

## 0.16.2 Rested shown as in game: a full pool is 150%

- Rested XP is now shown as a share of the current level, the way the game and other addons count it. A full pool reads "150% rested · full" (more with Legacy Well Rested, +4% per rank) instead of "100% rested". The Briefing, Roster, Play next and the addon's Briefing header all use it, and the Briefing says at what percent the pool is full.
- If the game reports more rested XP than FCC's model allows, FCC now shows that amount as "≥ N% rested" instead of "Rested not reported".
- Settings: a rest rate or cap you enter from now on is the base value, and Well Rested is added on top for each character. Values saved earlier keep working as entered until you change them.

## 0.16.1 Bear build checked again on the newest simulator

- The Simulation page's starting Bear build is now `050022-5021031212310212501-055`: 1/3 Feral Instinct (was 3/3), 1/3 Shredding Attacks and 2/2 Blood Frenzy. On the newest WoWSims it makes about 0.4% more threat in both the 1 minute and 3 minute boss tanks, and you take the same damage.
- The rise in Bear damage taken that the nightly check reported (about 491 to 514 per second) comes from the newer simulator and hits every build alike; no talent build or Barkskin setting brings it back down.

## 0.16.0 Stat weights for healers

- Simulation now covers Holy Paladin, Holy Priest and Discipline Priest. Pick the class and "Holy" or "Discipline", choose "Stat weights for this gear" and you get healing per second (HPS, shields included) per point of each stat, with Healing power = 1.
- Two healing fights: raid healing for 3 minutes, where mana runs short so Intellect, Spirit and Mana per 5 s weigh most, and a 1 minute fight that shows raw healing throughput.
- Mana per 5 s is now a weighed stat. Equipment, the Item Library, the addon's item tooltips and the Pawn scale count it.
- Restoration Druid and Restoration Shaman are not simulated yet: WoWSims Forever has no healing model for them. The Simulation page says so.
- Update the simulator on the Simulation page first: older wowsimcli versions do not know the healer setups.

## 0.15.2 Legacy trees in game style

- Legacy trees now show a framed symbol and rank for every perk. Gold marks a full perk, a green glow shows where you can spend a point, and grey marks locked perks. Select a perk to check its requirements.

## 0.15.1 Every addon page one click away: no More menu — pending review

- The addon window has no "More" menu any more. Its tabs are Briefing, Gear, Talents, Legacy and Professions, so talents and professions open with one click.
- Research views that only some characters need (upgrades by dungeon, gear targets, Feral research findings, patch simulations) open from the bottom of the Gear tab; the Gear tab stays lit and Back returns to it. A non-Druid sees only the dungeon and target links.
- Hints in the game and in the PC app now say "Talents > Import a build" instead of "More > Import from app".

## 0.15.0 Talent plans reach the game by themselves, and the talent window shows the way — 2026-12-18

- The plan you save on the Talents page goes to the addon by itself: the PC app writes it into the addon folder, and the game picks it up at login or when you press Sync in the FCC window. No more copy and paste (Copy by hand is still there for a phone without the PC).
- The game's own talent window now marks the plan on its own talent icons: the next pick glows gold and pulses, the next picks get gold numbers 1, 2, 3, talents planned for later get a green edge, points the plan does not have get a red edge, and talents outside the plan are dimmed. A panel beside the window lists the next five picks with their icons, tree and point numbers. "Hide marks" keeps only the gold glow.
- The addon records what it saw when the talent window was open (talents found, marks drawn, any error), and the Talents page shows it as "Game check", so you can see whether the marks work without reporting back.
- Talents are found even if a game update renumbers them (by spell id, then by name), and a client difference hides the marks quietly instead of raising a Lua error.

## 0.14.0 Skill-ups and every bag and bank on the Professions page — 2026-12-18

- Professions opens with **Skill-ups**: for each character and profession, the recipes that still give skill (orange always, yellow usually) and how many you can make now. They come from the last time that profession window was open in game, and the age is shown.
- **Bags and bank across characters**: search any item ("leather", "ore") and see the total and who holds how many, in bags or bank. Bags save with every Sync; the bank after you open it once in game.
- Addon: reads bags, the bank (only while its window is open) and the open profession window, at most every 2 seconds. A read the game does not answer keeps the previous capture.

## 0.13.0 Play next and every character's Legacy at a glance — 2026-12-18

- Roster opens with "Play next": up to three characters worth playing now and why. A full rested pool (more rest is wasted) comes first, then rested at 50% or more with the time until full, Legacy dungeons that fit the character's level, profession training and Legacy profession milestones within 10 points.
- The rested estimate uses each character's own Legacy Well Rested rank (another character's rank no longer counts) and says which rank it counts (+4% rest rate and cap per rank), or that the rank has not been seen yet. A character resting outside an inn or city gets a hint to log out there.
- Legacy page: a Characters section shows each character's own Legacy points (spent / budget, free to spend), the perks chosen and, while levelling, the suggested next point: Well Rested first (rested builds faster, higher cap), then Thrill of Adventure and Talented. Tap a name to see that character's trees. Play next also names free Legacy points and the suggested perk.

## 0.12.3 Character-specific comparisons and reliable sync — 2026-12-18

- Opening a simulation leaves gear ratings alone. Apply weights on the PC for the matching level 60 character and spec. Earlier weights without a character and level stay saved but inactive. A rejected save keeps the previous scale. Leveling characters can inspect stats and sources without endgame scores.
- On a phone, see characters, observation ages and rested estimates first. Tap Equipment for the slot grid. Use Sync in the addon to save game data, and More → Import from app to paste an approved build.
- The app keeps the last good character download on a failed refresh. It distinguishes old game data, unreachable PC, refresh errors and different PC and app versions.
- Missing rested measurements are labeled. Legacy suggestions use the dungeon catalog, missing criteria and level windows. Partial game reads retain earlier dated challenges on the same ruleset. Outdoor recovery no longer adds leveling time savings at the cap.

## 0.12.2 Clearer sync hints on the phone — 2026-12-13

- When the phone or browser cannot reach the PC, the status line turns amber and says "Can't reach your PC. Is it on, with FCC running?" instead of only "Offline".
- Hints about old game data now point to the Sync button in the addon's window instead of the /fcc sync command (the command still works). The addon's own reminder says the same.

## 0.12.1 The phone no longer gets stuck on old character data — 2026-12-13

- Fixed: when the phone's download of the character data failed or timed out once (a slow mobile connection), the app never tried it again until the game wrote new data, so the phone could keep showing hours-old characters while the status line said it had just synced. The app now keeps retrying at every sync until the download succeeds, and also re-downloads whenever the PC sees the game file change. The download may take up to 20 seconds instead of 6.

## 0.12.0 The addon fits every class — 2026-12-13

- The minimap button shows your character's class icon instead of Cat Form.
- Item tooltips show points with your own stat weights on every class: after /fcc sim with a simulation from the desktop app (Mage Fire, Protection Warrior, any spec), hovering any item adds "FCC · 27.1 points · <the simulation>". Item details in the addon show the same.
- Cat and Bear research (role filter, Cat/Bear rows, Mission findings, the Research Pack line on the Briefing) only appears on Druids. Other classes see where their own numbers come from: Simulation in the desktop app, then /fcc sim.
- Crafting lists every character's observed professions (level, class, skill), so the whole account is visible from any alt. The Idol of the Dream checklist stays on the Druid. Item tags on other classes are Main spec / Off spec target instead of Cat / Bear target.

## 0.11.0 Clearer Patch Intelligence, Agent Exchange and Settings — 2026-12-12

- Patch Intelligence starts with one answer: does the research match the game build you play (green), is your build newer (amber) or not seen yet. Below it, the latest research findings with a status tag each (Changed, Blocked, Preview only, Still valid) and a count per status, then earlier game changes with what FCC did about them (No change, Needs live check…). Long evidence lists and mission sources are folded away.
- Agent Exchange is split into cards: the package box on top (copy or download), Ask an agent, Wishlist and addon targets, Material prices and Backup. Export samples for other tools are folded away.
- Settings: cards for This app, Rested XP estimate (labels above their fields), Planning and Your data; moving data from an old browser version is folded away.

## 0.10.0 Briefing up next and Dungeons by boss — 2026-12-12

- Briefing opens with three "Up next" cards: which character to play next (most rested XP, with a Select button), the best gear upgrade for the selected character (with an Equipment link, or a hint to set stat weights), and the next Legacy dungeon with its level band and goals. Roster names are in class colours, and phone rows show an open/closed arrow.
- Dungeons: a card per dungeon with its level band, the researched loot as icons, and how many items are on your wishlist or are upgrades for you; those dungeons come first. A dungeon's page groups the loot by boss (quest rewards apart), with item cards, upgrade points and wishlist marks.

## 0.9.0 Equipment and Item Library at a glance — 2026-12-12

- Item cards read like the in-game tooltip: name in quality colour, binding, slot and armour type, white stats, green enchant and equip effects, set name, required level (red if too high) and item level. Below it "How to get" lists each source once with a tag (Dungeon, Crafted, Quest…) and the materials, and "Your plan" sets the wishlist with one tap (Want, Working on it, Have it, Skip).
- Equipment: with stat weights set, every slot shows its best researched upgrade you can wear now (↑ +points and the item), and the selected slot shows it on top of the item card.
- Item Library: quick slot and availability chips, a card grid with icons, slot, level and source, your wishlist marks and upgrade points, and "Show more" instead of a hard limit of 60.

## 0.8.1 Fresher game data on the desktop and phone — 2026-12-12

- Why data looked hours old: WoW writes the addon's data to disk only on /reload, logout or exit. The desktop app reads that file within a second and the phone syncs with the PC every 20 seconds, so both could only show what the game had last written.
- Addon: a Sync button in the window's title bar and `/fcc sync` save the game data for the apps now (the UI reloads; never in combat). The button's tooltip says how old the apps' data is.
- Addon auto-sync: when you are AFK in a rest area, out of combat and outside instances, and the apps' data is 30 minutes or older, the addon reloads the UI to save it. Once an hour in town it reminds you when data is an hour old. `/fcc autosync off` turns it off.
- Desktop and phone: the status line shows how old the game data is ("Game data 4 h ago") and when the page last synced, with a Sync button next to it. Data 30 minutes or older turns amber with a hint to type /fcc sync. Opening the phone app (or returning to the tab) syncs at once instead of waiting for the next 20-second round. Settings shows the FCC version.

## 0.8.0 Updates install themselves, on the PC and the phone — 2026-12-12

- FCC updates itself: the desktop launcher installs each new release when it starts and checks again every few hours while it runs, then restarts on the new version. The in-game addon is updated at the same time; if WoW is open, it is updated the next time the game is closed and FCC starts or checks.
- The phone app follows the PC: after the PC updates, the phone picks up the new version at its next sync and reloads once. The status line under the menu shows the version, for example "FCC 0.8.0", so you can see both are the same.
- Downloads come only from FCC's own GitHub releases and are checked against the release's checksums before anything is replaced; old addon folders are kept in a backup.

## 0.7.1 The addon's Talents view as a talent tree — 2026-12-12

- Addon, More > Talents: the class's talent trees drawn like the game's window, one tree at a time behind tabs (with the points in each tree): the game's own spell icons, the plan's rank on every talent ("4/5"), "now 0" where your rank differs, prerequisite lines, locked talents greyed out, and the next pick in a pulsing gold frame. Hover a talent for the game's tooltip plus the plan rank and what it still needs. Without a plan it shows the talents you have now.
- The old plain list of learned talents and the Druid research leveling list are gone from that tab; the pick order stays below the tree.
- Addon text no longer uses characters the game font cannot draw (arrows, minus and check marks showed as boxes). A test now checks every addon file for them.

## 0.7.0 Every alt and profession at a glance, simulation for every class — 2026-12-12

- Roster: how many of the nine classes and nine primary professions you have (and which are missing), total gold, and one row per character with level and XP, rested (↑ while it grows), professions, gold and when it was last seen. Click a name to open that character's briefing. Sort by level, rested, gold or last seen. On the phone each character is a card.
- Professions: who holds each profession, at what skill, and the next step: train the next rank, the Legacy milestones at 150, 225 and 300 for crafting, or the cap. "Plan by class" shows each class's planned pair against what that character has learned, "Not learned" for a gap, and the classes you have no character for yet.
- Simulation works for every DPS and tank spec, not only Feral: pick a class, a spec and build preset, and a fight (raid, dungeon, burst, or tank fights with threat and damage taken). Stat weights for each spec, and Equipment and the addon tooltip use the right spec's weights.

## 0.6.0 Talent trees for every class, the next pick in game, Legacy trees and research you can act on — 2026-12-12

- Talents page: every class's three trees laid out like the game's talent window (rows, columns, points needed per row, prerequisite arrows, ranks). Your learned talents fill in from the addon. Edit a plan with +1/−1 or by clicking the tree, paste a talent string, or load a simulator result. The page lists the order to pick the remaining points, with levels, and flags a respec when your points sit where the plan has none. Works on the phone with one tree at a time.
- Send to the addon: Copy for the addon, then /fcc sim in game. The game's talent window marks the next talent with a pulsing gold frame and a banner ("Next talent: Furor 2/5"), staged clicks included; each level up says the next pick in chat; More → Talents shows the order.
- Simulation results have Show in Talents next to each build, and the addon text now says which class the build is for.
- Talent data for all nine classes comes from WoWSims Forever (tools/build_talent_trees.py).
- The Legacy page shows the three Legacy trees (Adventure, Professions, Resourcefulness) as trees: ranks as pips, the 5 and 10 point gates, prerequisite lines, and which perks can take a point now. Tap a perk for its effect and exactly what it still needs. Tree rules live in `research/legacy-tree.json` and are checked against the planner's rules.
- Challenges at a glance: points spent and free, challenges complete and points still to earn, a "Next up" list of missing dungeons that someone on the roster can run now (every challenge, not only Novice Spelunker), and the challenges closest to done with what is missing.
- The challenge list has Unfinished / All / Complete filters, search, a progress bar per challenge and missing criteria first with the suggested level and the characters in range.
- The Briefing's dungeon suggestions use the full dungeon catalog for every unfinished challenge.
- Addon: the Legacy tab shows points per tree, progress (2/5) on every challenge, sorts by closest to done and lists missing criteria first with their level band and "In range now".
- Research page redesigned: one bar per gear budget (best possible, within 95%, no T0.5, dungeon loot only…) with the simulated DPS/TPS and the gap to the best. Picking a bar shows that set as a gear grid with icons, quality colours and enchants, and a ✓ on every item you already wear.
- New actions on the chosen set: Simulate with my gear (opens Simulation with the build filled in), Copy for the addon (/fcc sim) and Add missing items to the wishlist.
- Idols show icons, the fight in plain words and a bar for the measured lead against the named rival idol instead of an item number. Findings are a compact list with an evidence tag (confirmed, screening, theory, review required). Data files and the FLB export moved under "Data files and exports".
- Equipment shows the enchant name instead of "Enchant #id" when the catalogue knows it.

## 0.5.9 Where a character logged out — 2026-12-11

- Each character shows where it was last seen: in a rest area (an inn, a city or a sleeping bag), where rested keeps growing while offline (marked ↑ in the list, with hours to full), or outside one, where rested stays as it was. Outside a rest area the app no longer assumes any growth, so the number is exact instead of a lower bound.

## 0.5.8 Rested after logging out anywhere — 2026-12-11

- Fix: a character logged out outside an inn or city showed "Rested unknown" on the desktop and phone, because no outdoor rest rate is configured. The pool never shrinks while offline, so the app now shows the last measured rested as a lower bound ("≥ 10% rested") and suggests parking in a rest area. Set an outdoor rate under Settings to get a full estimate.

## 0.5.7 Rested from an empty pool — 2026-12-10

- Fix: the game reports no rested value at all when a character's rested pool is empty, so a character that had used up its rested XP showed "Rested unknown". The app now estimates from zero at the last save, shown as a lower bound ("≥ 12% rested").
- Releases publish themselves: a new version number on main runs the checks and creates the GitHub release with its files.

## 0.5.6 Rested XP that survives logging out — 2026-12-10

- Fix: while the game logs a character out it reports XP 0/0, no rested pool and zero stats. The addon saved that as the character's latest state, so the app showed "Rested unknown" and "Level progress unknown". Such a capture is now ignored and the last real measurement (taken seconds earlier) is kept. Characters saved the old way are fixed the next time you log in with them.
- Rested estimates use a Well Rested rank observed on any character of the same ruleset (Legacy perks are shared). Without one, the app shows a lower bound ("≥ 39% rested") instead of "Rested unknown".

## 0.5.5 Easier import into the game — 2026-12-10

- Every simulation result shows a gold **Copy for the addon** button with the three in-game steps beside it, instead of hiding the text in a collapsed box.
- `/fcc sim` also accepts a bare talent string (from "Copy talent string") and text with stray spaces or a leading `/fcc sim`. The paste box no longer stops at 255 letters, and a failed import says what was pasted and what to copy instead.

## 0.5.4 Gear points from your stat weights — 2026-12-10

- A stat weights result on your own gear becomes that character's weights (other results have a "Use for … gear comparison" button). Weights are stored in the shared profile, so the phone sees them too.
- **Equipment** shows points per slot and a total gear score; item details show the item's points and the gain over the item it would replace. Random suffixes and enchants count, with stats from the WoWSims database. Weapon damage is not scored yet.
- **Item Library** sorts by "Biggest upgrade I can wear now" (or at any level) and marks each item's gain.
- Equipped random-suffix items now show their full stats instead of withholding them.
- Bear stat weights include bonus armor (armor kits and cloak enchants).
- **Addon redesign:** a dark, flat window like the desktop app with underlined tabs. Gear is a paperdoll around your 3D character with quality-coloured slots, the game's own item tooltip on hover, enchant names instead of numbers and a gear score. Briefing opens with a character card and an XP bar that shades rested XP, then "Next step" and "Simulated build" cards.
- Stat weights reach the addon: every "Send to the addon" text now carries the character's weights (`w=`), and a stat weights result has its own. Item points in game use the item's real stats (random suffixes included) plus enchant stats from the WoWSims database (`GearNames.lua`).

## 0.5.3 Stat weights — 2026-12-10

- New Simulation goal **Stat weights for this gear**: one simulation per stat with a bonus added, on shared seeds, for Cat (Agility, Strength, Attack power, Hit, Crit, Haste, Expertise) and Bear (also Stamina, Defense, Dodge, Armor, with damage taken per point). Weights are per point with Agility = 1 and come with a Pawn import string.
- The nightly simulation watch also reports Cat stat weights on the newest engine and raises a finding if the engine stops reading bonus stats.

## 0.5.2 Paperdoll and fresh recommendations — 2026-12-10

- **Equipment** is a paperdoll like the Armory: slots left and right of the character, weapons below, the character's level and stats in the middle and the chosen item's details beside them. Item quality colours the icon frame; enchants and random suffixes show by name (names from the WoWSims Forever database, `tools/build_gear_names.py`).
- **Out-of-date recommendations are flagged.** The Simulation page marks results made on an older wowsimcli, offers the newest WoWSims release and shows a banner when the nightly simulation watch has an open finding. The bridge checks GitHub at most every 6 hours.
- Addon: a build sent with `/fcc sim` remembers the game build and date. When the game updates (or the build is over 14 days old) Talents and Overview say so, and a chat line reminds you at login.

## 0.5.1 Command Desk + Simulation — 2026-12-09

- Combines the Command Desk 0.5.0 build from the player's PC (Character Briefing, FLB export, item icons, retired session workflow) with desktop simulation.
- New **Simulation** page: installs the official WoWSims Forever `wowsimcli`, then checks one talent build, compares up to six builds on shared seeds, or searches talents and APL start thresholds together on observed or reference gear. Bear searches keep DTPS no worse than the starting build. Endpoints answer only on the PC itself.
- One version number in `VERSION`; pushing a `v*` tag runs the tests and publishes the app and addon pack as a GitHub Release.
- Nightly **Simulation watch** workflow downloads the newest `wowsimcli`, re-runs the research Cat/Bear builds against their nearest talent rivals on shared seeds and opens a `sim-watch` issue when a recommendation may be out of date.
- Simulated talents show as trees; `/fcc sim` imports a simulated build (talents and start thresholds) into the addon.
- Addon 0.5.1: hover help on the tabs, header buttons and minimap button, the active tab is highlighted, and `/fcc help` lists the commands. Legacy dungeon suggestions for every challenge come from `research/legacy-dungeons.json`.

## v0.4 Character Briefing

- Replace the session workspace with evidence-backed character and activity comparisons on desktop and mobile.
- Import native Legacy challenge criteria and committed ranks; expose the legal next-rank comparison and its breakpoints.
- Retire manual session import, execution and logging. Preserve existing database rows, browser drafts and SavedVariables.

## Research Intelligence 0.2.0 — 2026-12-05

- FCC avaa oman ikkunan komennolla `/fcc` ja minimapin painikkeesta. Gear, Talents, Dungeons, Crafting ja Research toimivat myös Bridgen ollessa suljettuna.
- Yhteinen versioitu Research Pack tuo Mission 001–006:n löydöksiä ja hankintalähteitä sekä kontekstikohtaiset Cat/Bear-suositukset. Pelissä käytetään generoituja tietotauluja.
- Luetaan aktiivisen trait-konfiguraation talentit, saatavilla olevat statit ja item-linkin enchant- ja suffix-kentät. Uloskirjautuminen säilyttää viimeisen pelinaikaisen tallenteen. Aiemmat varuste- ja Rested XP -havainnot erotellaan tarvittaessa nykyisistä.
- Hahmokohtainen suunnitelma tallentaa tavoitteet, omistuksen, materiaalimäärät, valmiusmerkinnät ja UI-asetukset. App voi tuoda validoidun suunnitelman ja viedä paikallisen tavoitepaketin addoniin.
- Connected näyttää varustelistat ja Mission 006:n idolivertailut. Aiempi Alt Dashboard pysyy omassa osoitteessaan.

## 0.2.0-dev — 2026-12-01

- Discover the Windows Forever SavedVariables file and parse schema 2 as Lua literals without executing the file.
- Serve character snapshots as JSON on loopback. Keep the last valid snapshot during incomplete or invalid writes.
- Add a Windows launcher, endpoint documentation and synthetic Python tests.

## 0.1.1-dev — 2026-11-30

- Identify Forever characters by first name and surname. A missing or restricted component leaves the last snapshot intact.
- Report client, identity and capture status in `/fcc debug` even when a snapshot cannot be saved.
- Store active records in schema v2 and preserve any v1 GUID records for local inspection.

## 0.1.0-dev — 2026-11-30
- Initial read-only account-wide snapshot collector.
- Explicit unknowns and last-known profession data.
- /fcc and /fcc debug; client smoke instructions.
- Synthetic Lua mock test. Live Forever compatibility is not yet verified.

## Connected Intelligence v0.1

Paikallinen tutkimusdashboard, Mission 005:n versioitu aineisto, Druidin Cat- ja Bear-profiilit, Gear Roadmap, Advisorin käsin liitettävä paketti ja Agent Exchange. Snapshotin skeema 2 saa yhteensopivat valinnaiset realm-, gear-, build- ja stats-kentät.

## 0.4.0 Anywhere

- Shared SQLite profiles, observation history, profession projects and session plans.
- Unified installable app with offline research assets and a durable conflict-aware synchronization queue.
- Optional localhost-backed private Tailscale Serve access.
- Manual FCCSESSION1 addon handoff, lightweight tracker and SavedVariables progress return.
- Explicit v0.3 migration, database backup/restore and a separate Mission 007 research candidate.
