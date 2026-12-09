# Changelog

## Desktop simulation and addon usability — 2026-12-09

- New **Simulation** page in the desktop app (Character group). It runs WoWSims Forever's `wowsimcli` on this PC in the background with a progress bar and a Stop button. Three goals: check one talent build, compare up to six builds on shared seeds, or search talents and APL start thresholds together (SimLoop racing search with a holdout on fresh seeds). Bear searches keep DTPS no worse than the starting build.
- Gear can be the character's last observed equipment from the addon or the research reference gear. Results show the mean with a 95% interval, the difference to the best and a copy button for each talent string, and are kept on this PC.
- **Install simulator** downloads the latest official `wowsimcli` release for this operating system into `%LOCALAPPDATA%\FCC\simulation\engine`. `--wowsimcli PATH` or `FCC_WOWSIMCLI` point to a self-built binary. Simulation endpoints answer only on the PC itself, never through the phone link.
- Addon 0.4.1: section titles and short notes are styled apart from list rows, clickable rows end with ›, and actions (Done, Later, notes, Mark, tags, tracker switches) are buttons that show their state. The active tab is highlighted and remembered. Header controls and the minimap button have hover help, right-click on the minimap button opens the session, the search box shows a hint, empty states say what to do, and `/fcc help` lists every command.

## Usability pass — 2026-12-09

- Legacy dungeon suggestions now cover every challenge with dungeon criteria, not only Shadowfang Keep and Novice Spelunker. One shared catalog (`research/legacy-dungeons.json`) holds 26 dungeons and wings and feeds both the app and the addon.
- Home lists the Legacy dungeons the selected character can run now. If it can run none, Home names the next one and the level it opens at. The Legacy page adds a *Dungeons to run now* summary for the whole roster.
- Level ranges can be adjusted, or added for unknown dungeons, directly on the Legacy page. Open challenge groups stay open.
- Includes the corrected Legacy tracker and planner (handoff/legacy-v0.4-corrected).
- New Home page. Before any character is connected, it shows a three-step getting-started checklist and links to research that works offline. With a character, it shows level progress, how old the snapshot is, suggested next steps (Add to goals / Later / Dismiss), current goals and shortcuts.
- The header shows game-data health as a coloured dot and one plain-language line, for example "Game data up to date · 2 characters · read just now", instead of internal Bridge states. Research and Bridge details moved to Settings → About this data.
- The sidebar is grouped into Play, Character, Explore and Tools. On phones, a bottom bar holds Home, Session, Roster and Items, and More opens everything else. This replaces the sideways-scrolling tab strip, which overflowed at 320 px.
- Press / to search from anywhere. The Compact layout option moved into Settings. Added a skip link and visible focus styles.
- New GETTING_STARTED.md for players, linked from the README.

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
