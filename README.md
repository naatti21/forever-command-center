# Forever Command Center v0.4

A local research and planning companion for World of Warcraft Forever. The desktop app provides a command view, roster, equipment, talents, an acquisition library, dungeons, professions, patch review and manual Agent Exchange. The in-game addon reads supported character APIs and displays research and personal targets.

## Start

1. On Windows, run `start-fcc.cmd` with Python 3.10 or later. On other platforms use `python -m local_bridge --open`.
2. Open `http://127.0.0.1:8765/connected`. The previous root URL opens the same shell in Roster. `--research-only` starts the app without SavedVariables.
3. Before replacing addons, close WoW and keep a copy of the previous addon directories. Install `dist/FCC-Addon-0.4.0.zip` and the separate Research Pack from `dist/` into `Interface/AddOns`. Keep SavedVariables.
4. Save an in-game observation with `/reload` or logout. The Bridge reads the file on disk. In game, use the FCC minimap button for research and `/fcc import` for Advisor messages. To import item goals, use **Addon targets package** in Agent Exchange and **Import Personal Plan** in the addon's Overview.

Use the same browser origin to retain existing goals. Agent Exchange includes backup and restore, and Settings exports observed history. No gameplay action results from a desktop recommendation. The addon runs with the desktop and Bridge closed.

## Research and verification

Missions 001–006 remain pinned through the Research Pack manifest. The same compact pack is generated for browser and addon use. Raw simulations stay on the research branch. See [Engineering audit](docs/history/ENGINEERING_AUDIT.md), [Design system](DESIGN_SYSTEM.md), [Validation](docs/history/V03_VALIDATION.md), and [Supported integration and rollback](docs/history/V03_INTEGRATION.md).

## FCC Anywhere 0.4

The desktop and installable PWA share Character Briefing. It displays the latest character observations and compares evidence-backed options for 20, 40 and 60 minutes. Open **Legacy** for account challenges and per-character rank comparisons. See [what is modeled and how to verify it](docs/CHARACTER_BRIEFING.md).

SQLite continues to synchronize goals and Bridge observations. [Mobile setup](MOBILE_SETUP.md) explains private HTTPS and offline use. [The sync protocol](SYNC_PROTOCOL.md) covers backups and the read-only export of retired session data. [The addon guide](ADDON_USER_GUIDE.md) covers the in-game views.
