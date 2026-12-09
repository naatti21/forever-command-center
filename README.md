# Forever Command Center

**New here? Read [GETTING_STARTED.md](GETTING_STARTED.md).** It covers install, connecting characters and everyday use in a few minutes.

A local research and planning companion for World of Warcraft Forever. The desktop app provides a command view, roster, equipment, talents, an acquisition library, dungeons, professions, patch review and manual Agent Exchange. The in-game addon reads supported character APIs and displays research and personal targets.

## Start

1. On Windows, run `start-fcc.cmd` with Python 3.10 or later. On other platforms use `python -m local_bridge --open`.
2. Open `http://127.0.0.1:8765/connected`. The previous root URL opens the same shell in Roster. `--research-only` starts the app without SavedVariables.
3. Before replacing addons, close WoW and keep a copy of the previous addon directories. Extract `dist/FCC-Addon-0.3.0.zip` into the Forever `Interface/AddOns` directory. It contains both the addon and Research Pack. Keep your existing SavedVariables.
4. Save an in-game observation with `/reload` or logout. The Bridge reads the file on disk. In game, use the FCC minimap button for research and `/fcc import` for Advisor messages. To import item goals, use **Addon targets package** in Agent Exchange and **Import Personal Plan** in the addon's Overview.

Use the same browser origin to retain existing goals. Agent Exchange includes backup and restore, and Settings exports observed history. No gameplay action results from a desktop recommendation. The addon runs with the desktop and Bridge closed.

## Research and verification

Missions 001–006 remain pinned through the Research Pack manifest. The same compact pack is generated for browser and addon use. Raw simulations stay on the research branch. See [Engineering audit](ENGINEERING_AUDIT.md), [Design system](DESIGN_SYSTEM.md), [Validation](V03_VALIDATION.md), and [Supported integration and rollback](V03_INTEGRATION.md).

## FCC Anywhere 0.4

The unified app uses SQLite for shared goals and Bridge observations, with an installable offline PWA and a manual addon session handoff. Start with **MOBILE_SETUP.md**. The Windows installer defaults to audit mode and supports a single shortcut, addon backup and optional startup. **SYNC_PROTOCOL.md** covers migration, conflicts and rollback. **ADDON_USER_GUIDE.md** documents the companion commands. The addon and candidate Research Pack ZIPs are in **dist/**.
