# PROJECT_STATE: Forever Command Center

Updated: 2027-01-02 · Version: 0.27.2 · Rules: `AGENTS.md` · Player-facing history: `CHANGELOG.md`

## What it is

A companion for Teemu's characters on WoW Forever (all 9 classes, one alt per class): in-game addon + desktop app on his Windows PC + phone PWA that reaches the PC over Tailscale. Goal (Teemu 2026-12-12): support every class (talents, simulation, gear) and track alts, professions and Legacy.

## Architecture

- Addon (`addon/ForeverCommandCenter/`, Lua 5.1) writes SavedVariables. WoW writes them only on /reload or logout, so data freshness depends on the addon Sync button (`/fcc sync` = ReloadUI). The client blocks ReloadUI from a timer, so in rest areas a small window asks for the click (`ns.showSyncPrompt`, 0.27.1).
- Desktop app `python -m local_bridge` (stdlib only) reads SavedVariables every 1 s, serves the dashboard on 127.0.0.1:8765 and runs simulations. The page polls every 20 s.
- Dashboard (`local_bridge/dashboard/`, plain JS) is both the desktop UI and the phone PWA. Pure rules live in `*-model.js` files with node tests; shared UI helpers (itemChip, statusChip, slotUpgrades, canWear) in `unified.js`.
- Simulation (`local_bridge/simulation/`) drives `wowsimcli` (WoWSims Forever) from `%LOCALAPPDATA%\FCC\simulation\engine`. Presets in `local_bridge/classes.py`, profiles in `profiles/<preset>.json` built by `tools/build_sim_profiles.py`. FCC computes stat weights itself (`player.bonusStats`) and sends them to the addon as `FCCSIM1` packets.
- Auto-update (`local_bridge/updater.py`, `tools/windows/FCC-Launcher.py`): the launcher opens the installed version first and then installs new GitHub releases in a separate `update` process with its own `runtime\update.lock` (0.27.2); the bridge checks every 3 h. `runtime\python.txt` holds the interpreter path for `FCC-Launch.cmd`. `tests/test_windows_launcher.py` runs the real launcher on Windows CI only. The release zip leaves out `docs/design/` and `docs/screenshots/`; `tests/test_release_archive.py` starts the app from the packed files. A `VERSION` change merged to `main` creates the release (`.github/workflows/release.yml`).

## Important files

- Version must match in `VERSION`, the addon `.toc`, Lua `local VERSION`, `dist/` zip (`tests/test_version.py`).
- New dashboard file: add it to `server.py` `_ASSETS`, `tools/build_anywhere.py`, `sw.js` paths and a script tag. Run `python tools/build_anywhere.py` after dashboard changes.
- Talent data: `local_bridge/simulation/data/<class>-talents.json` → `tools/build_talent_trees.py` → `dashboard/talent-trees.json` + addon `TalentTrees.lua`. Pick-order rule shared by `talent-plan.js` and `TalentPlan.lua` (fixtures `tests/fixtures/talent-order.*`).
- Talent plan delivery (0.15.0): plans saved on the Talents page live in profiles (`talentPlans[CLASS]`); `local_bridge/game_plans.py` rewrites the addon's `AppPlans.lua` (data only, ASCII with decimal escapes) every 5 s when they change; the addon loads the newest plan for its character key at login/Sync (`ns.applyAppPlan`). The addon writes what the talent window showed to `FCCDB.talentWindow[key]`; `snapshot.py` attaches it to the character as `talentWindow` and the Talents page shows it as "Game check".
- Builds and gear (0.24.0): `classes.GUIDES` = one playable build per talent tree (two for Feral) with a sim preset. `tools/build_spec_guides.py` measures its weights into `dashboard/spec-guides.json` and addon `SpecGuides.lua`; `tools/build_gear_catalog.py` turns the WoWSims item database into `dashboard/gear-catalog.json` and `FCCResearchPack/GearCatalog.lua`. Rules (which build, who wears what, scores) are in `dashboard/gear-model.js` and addon `GearRules.lua`; `tests/fixtures/gear-rules.txt` keeps them equal (rewrite with `node tests/test_gear_model.cjs --write`). Weight indices 40, 41, 42 are main-hand, off-hand and ranged weapon DPS. Build order: chosen by hand (`profile.guide`, sent to the game as `ns.appGuides` in AppPlans.lua) > spent talents > talent plan > class default. Personal level 60 weights win unless another spec was chosen by hand.
- Build research (0.25.0): `tools/build_research_builds.py` (needs a wowsimcli built from source and the upstream `db.json`; about 90 min on 4 cores, keep a `--cache` folder, `--only none` just rewrites the files) writes `research/builds.json` and the addon copy `FCCResearchPack/BuildResearch.lua`: per build three sets, every slot's alternatives, talent worth and 180/60/15 s fights. Shown by `dashboard/research-page.js` and addon `BuildResearch.lua`. Search is one slot at a time, so "best found", not proven best. Quests that reward a raid boss's head count as raid (`RAID_QUESTS`). `build_spec_guides.ESTIMATED` builds have sets by points and no numbers. Alterac Valley rewards count as reputation. The catalogue's `unique` field is 0, 1 or limit category * 10 + how many can be worn; `limitReached` in both gear models and `over_limit` in the tool use it. The old Feral missions live behind "Earlier Feral studies" (`feralStudies` in `unified.js`, view "studies" in the addon).
- Feral hybrids (Mission 008, 2026-12-24, wowsimcli v1.0.134): `research/mission-008/feral-hybrids.json`, data only, not read by the app or the addon (Teemu: keep it with the earlier Feral data, patches can change it). `python tools/build_feral_hybrids.py <wowsimcli> --engine <version>` measures the same builds again in about 90 seconds. Dodge 5/5 without hit talents gains until about +60 hit rating on the base gear; with hit talents only until about +20. Not tested in game.
- Legacy rules: `research/legacy-tree.json` (must match `legacy_optimizer.PERKS`), `dashboard/legacy-model.js`. Alts: `dashboard/alts-model.js`.
- Healer simulation (0.16.0): presets `holy-paladin`, `priest-holy`, `priest-disc` come from the upstream `raidHealingRequest` helpers in `sim/paladin/holy` and `sim/priest/healer` tests (9 target dummies to heal, metric `hps`, shields included); `tools/build_sim_profiles.py` exports them with a temporary test (`HEALER_SUITES`). Healer weights add `mp5` (Stat 31). Restoration Shaman runs since 0.24.0 with FCC's own pre-raid gear (`tools/sim_presets/`); Restoration Druid stays `none`: upstream has no Druid healing spells. Default spec for a class prefers DPS/tank over healers.
- Rested (0.16.2): shown as % of the level (`restLabel` in `unified.js`, Play next in `alts-model.js`, addon Briefing header); a full pool is 150% × (1 + 0.04 × Well Rested rank), the +4%/rank being FCC's reading of the tooltip ("+20% faster, cap +20%" at rank 5). A measurement above the modeled cap raises the cap (`capRaised`, shown as ≥).
- Sim-watch: nightly `.github/workflows/sim-watch.yml` compares the newest wowsimcli to `research/sim-watch/baseline.json`.
- Early-December audits and plans live in `docs/history/` (history, not current state). Root keeps the agent rules, `CHANGELOG.md`, user guides (`README.md`, `MOBILE_SETUP.md`, `ADDON_USER_GUIDE.md`) and the living references `DATA_CONTRACT.md`, `SYNC_PROTOCOL.md`, `DATA_PROVENANCE.md`, `DESIGN_SYSTEM.md`.

## Done (main)

0.27.2: Fast desktop start (Teemu 2027-01-02: black window for a long time). That start ran 4.5 min after a Windows boot while WoW loaded, and installed 0.27.1 before opening. Measured later on the idle PC: Python search 0.9 s, update check 1 s, so the waiting was the download: installing 0.27.2 took 149 s because GitHub gave about 90 KB/s. With the new launcher, two starts took 1.2 s and 0.2 s (bridge already running).

0.27.1: Save reminder window instead of the blocked AFK auto-sync. Legacy route hours between 1 and 25 come from measured level times (`hoursLeft`), and a started profession step counts only the missing points (`goldLeft`, cost grows with the square of the skill, an assumption). Seen in Teemu's saved data on 0.27.0 (client 1.60.1.71619): challenge names, recipes, bank, and talent window marks on Druid, Hunter, Mage, Warlock and Warrior all work.

0.27.0: Legacy route (Teemu 2026-12-24: bring the point research into FCC, with a movable pop-up when points are unspent or the view opens). Data `research/legacy-route.json`; rules in `legacy-model.js` `route` and addon `LegacyRoute.lua`, kept equal by `tests/fixtures/legacy-route.txt`; details in `docs/LEGACY_TRACKER.md`. The addon Legacy tab opens on Route. The pop-up state is in `FCCPersonalDB.ui` (`legacyPopup` false = no auto-open, `legacyPopClosedAt` = points when closed, `legacyPopX/Y`). TRAIT_CONFIG_UPDATED now rereads Legacy ranks. The TOC changed. Not seen in the real client: challenge names (from the wiki), the hook on `LegacySystemFrame`, dragging.

0.26.0: Item stats on hover (Teemu 2026-12-24: no clicking back and forth). `dashboard/item-hover.js` serves every `#items/<id>` link and `data-item-id` element: card for mouse and keyboard, bottom sheet for touch; `itemTooltip` in `unified.js` draws the stats for it and the item card. Rested time is written by `altsModel.durationText` and addon `ns.durationText`; addon `ns.restedEstimate` repeats the app's rested model. Addon hover goes through `ns.itemTip`. TOC file list unchanged. Not seen in the real client: worn item beside the tooltip (`GameTooltip_ShowCompareItem`), right-click on rows, one points line per tooltip.

0.25.0: Research, researched talent plans, tested-for notes and recommendations for every class and build on all surfaces (Teemu 2026-12-23: Research was still Druid only). A page by page audit with a synthetic account of nine classes found the other Feral leftovers. The TOCs of both addon folders changed. Not seen in the real client.

0.24.0: Gear points, upgrades and dungeon loot for every class and build on all surfaces; 8 new sim presets. The TOCs of both addon folders changed, so the update waits until WoW is closed. Not seen in the real client: weapon damage in `GetItemStats` (`ITEM_MOD_DAMAGE_PER_SECOND_SHORT`), build detection on non-Druids, load time of the 650 KB item list. Points below 60 use level 60 weights.

0.23.0: Talents split into Tree, Pick order and Build; the wheel turns pages; Legacy points card; dungeons sorted by upgrades. TOC file list unchanged from 0.22.0.
0.22.0: Addon window restyled and its menus simplified (Teemu 2026-12-21: clear menus, no long lists). `Style.lua` (`ns.ui`) holds the palette and every control; `Media/*.tga` are FCC's own drawings from `tools/build_addon_media.py`; `tools/preview_addon.py tests/fixtures/addon-preview.lua out.png` (view by `FCC_VIEW`) renders the window without WoW. The TOC changed, so the update waits until WoW is closed. Not seen in the real client: fonts, masks, scrollbar, dragging the minimap button.
0.21.0 preview on top of #45: phone Briefing projects observations by character, keeps the full PC snapshot and profiles separate, and compares Legacy sub-capture times independently. Older backups can lack XP and challenges. No Google pairing changes.
0.20.0 preview: opt-in Google Drive app storage. See DRIVE_SETUP.md. Windows DPAPI, real Google consent, common app storage across both OAuth clients and Android cold starts still need a device check. No real account configured.
0.19.1: The bridge reports plans from the last successful AppPlans.lua write or content check. Talents matches the character, class, talent string and save time separately from the talent-window observation.

0.19.0: Simulation saves a character plan via the existing AppPlans.lua channel. Thresholds and approved level 60 weights use separate manual packets. The dashboard reads the installed TOC version, which does not prove that the client has reloaded. Compatible upgrades stage both folders before swapping. The previous updater may defer the first upgrade until the new bridge retries.

0.18.0: Legacy.lua merges same-ruleset challenge observations for display only. Do not share character perk allocations or points. Briefing groups dungeon suggestions across eligible characters in game and on the dashboard.

0.18.0: ResearchUI.lua explains the active scale on item selection and refreshes the exact worn slot on snapshot changes. Only one personal scale is stored. Cat and Bear research notes are not a second personal simulation.

0.17.0: Legacy pages all challenges and opens criteria from a suggested dungeon. Professions separates current and last-known skills, with expandable roster and Alliance plan. Dashboard freshness follows the selected character independently of PC sync. Equipment distinguishes missing and last-known data, with a mobile Weapons shortcut.

Character Briefing with "Up next" cards, Equipment paperdoll + Item Library + upgrades, Dungeons by boss, Research, Patch Intelligence, Agent Exchange, Settings (0.6–0.11 redesign); all-class simulation and stat weights; Talents page for 9 classes + in-game next-talent highlight; Legacy planner; Roster + Professions tracker; class-neutral addon (0.12.0); auto-update; sync hints and phone retry fixes (0.12.1–0.12.2); Codex 0.12.3: stat weights scoped to a level 60 character + spec (old unscoped weights stay saved but inactive), last good sync kept, compact phone Briefing; 0.13.0 Roster "Play next" (`altsModel.rotation`: full rested pool, rested ≥ 50 %, Legacy dungeons in level range, profession training, free Legacy points); Legacy page Characters section (`legacyModel.characters`: per-character points, chosen perks, levelling suggestion Well Rested → Thrill → Talented). Rested is what matters most to Teemu while levelling. 0.14.0: addon `Inventory.lua` captures bags, bank (only while open) and the open trade skill/craft window (classic TradeSkill/Craft API, C_TradeSkillUI fallback) into `bags`, `bank`, `recipes`; bridge drops a malformed capture instead of the character; Professions page shows Skill-ups and a materials finder (`altsModel.skillUps`, `altsModel.materials`). Not verified in game which recipe API Forever answers.

## Known issues and open checks

- Legacy trees (#25) use a 56 px atlas of original FCC symbols. All 21 spell IDs and game icon filenames are sourced in DATA_PROVENANCE.md. Verify filenames in the live client. The private sprite builder accepts authorised game images, which must stay out of git.

- Not verified in the real game client: how the windows look (talent panel, Legacy pop-up, save reminder), tooltip points, Legacy dungeon detection and dungeon level ranges (Classic and preview values, including six from 9d071f3).
- `tests/connected_browser.cjs` passed with Chromium and Lua 5.1 on 0.17.0 (previous Level 60 heading timeout). It is outside CI.
- 0.12.3 (PR #22) merged without a game test (Teemu 2026-12-18: he is levelling, checks happen in normal play). PR #2 is stale.

## Technical findings

- The cloud container cannot run the downloaded wowsimcli, but can build it from source (wowsims/forever, protoc, `go build -tags with_db ./cmd/wowsimcli`). CI uses `tests/fixtures/fake_wowsimcli.py`.
- Forever's talent window is Blizzard `PlayerSpellsFrame.TalentsFrame`; game spellIDs match WoWSims trees.
- Rested XP: missing value = 0; rested does not grow logged out outside a rest area on Forever. Well Rested (+4 % rate and cap per rank) differs per character (Teemu has rank 2 on some), so only the character's own observed rank counts (0.13.0); Permanence only lengthens camp rest, irrelevant offline.
- WoW's font lacks →, −, ✓; addon Lua may contain only Latin-1 + cp1252 (`tests/test_addon_glyphs.py`).
- Phone "Offline" usually means the bridge is not running on the PC (Windows Startup shortcut "FCC bridge.lnk" fixes autostart) or Tailscale args are missing (403).

- Bear re-optimisation (issue #20, 2026-12-19, wowsimcli built from wowsims `037681a`): DTPS rose ~491 → ~514 on every build (engine change, not ours). Optimizer (standard + thorough, 1 and 3 min, DTPS constrained to the old build) chose `050022-5021031212310212501-055`: +6.9 TPS (1 min) / +6.1 TPS (3 min), ±0.5, same DTPS. Barkskin and Swipe thresholds make no measurable difference, so the profile keeps them. The sim-watch baseline is re-accepted after merge.

## Failed approaches

- Session workflow (Session.lua/session.py) retired in favour of Command Desk.
- Hand-made releases / pushing tags from the container (blocked); releases come from `VERSION` changes only.

## Decisions

- Every surface (addon, desktop, 390 px phone) must show something sensible; never a bare "unknown" when a lower bound exists.
- Visual reference: Blizzard Armory (modern, calm). UI text, code and commits in English; Teemu gets Finnish.
- Desktop and phone always on the same version, updated automatically.
- Addon window has no "More" menu (Teemu 2026-12-18: things one click away). Tabs: Briefing, Gear, Talents, Legacy, Professions (internal id `Crafting`); a tab with several views shows them on one strip under the tabs (Gear: Worn, Upgrades, Dungeons, Targets, Research, Patch; Talents: Tree, Pick order, Build; Legacy: To do, Complete, All; Professions: My skills, Characters, Alliance plan, Idol of the Dream), and Back appears only on detail pages (0.22.0). Lists are paged to fit the window instead of growing (`paged` in `ResearchUI.lua`). The window is one fixed size (680×512, clamped to the screen) on every tab and subview and re-anchors to its centre after a drag, so switching tabs never moves it (0.16.3).

## Next

All survey ideas from 2026-12-18 are done. Restoration Druid weights once WoWSims Forever models it. Weights measured at leveling levels would need a level 20/40 sim model. Items without a WoWSims icon show a placeholder. On Teemu's next PC visit check what is installed there.
