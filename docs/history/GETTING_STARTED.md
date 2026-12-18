# Start here

Forever Command Center (FCC) is a companion for WoW Forever. An in-game addon records what your characters have (level, gear, talents, professions, Legacy challenges). A small program on your PC shows that next to research on gear, dungeons and leveling, and helps you plan your next play session. It never plays or changes anything in the game for you.

## 1. Install (Windows, about 5 minutes)

1. **Close WoW.**
2. Download or extract this folder and double-click **`INSTALL-FCC.cmd`**. It asks for your WoW Forever folder, backs up any older FCC addon, installs the new one and creates a **Forever Command Center** shortcut on your desktop.
3. Open the shortcut. Your browser shows the **Home** page with a three-step checklist.

You need Python 3.10 or newer. If it is missing, the installer offers to set it up first.

## 2. Connect your characters

1. Start WoW and check that **Forever Command Center** is enabled in the AddOns list on the character screen.
2. Log in and type **`/reload`**, or just log out. WoW only writes addon data to disk at those moments.
3. The character appears on the Home page within a few seconds. You do not need to refresh the page.

Repeat for each alt you want to track. The dot in the top-left corner tells you how things stand:

| Dot | Meaning | What to do |
| --- | --- | --- |
| Green: *Game data up to date* | Everything works. | Nothing. |
| Blue: *Waiting for game data* | No character has been saved yet. | Log in and type `/reload`. |
| Yellow: *Showing the last good game data* | The latest save could not be read. Older data is still shown. | Usually fixes itself. If it stays, `/reload` again. |
| Blue: *Offline* | The phone or browser cannot reach your PC. | Data saved on the device is still available. Reconnect to sync. |

## 3. Everyday use

- **Home** shows the selected character, what the research suggests next, your goals and shortcuts.
- **Next Session** lets you pick an objective and a few tasks. Copy the session into the game with `/fcc session import`, tick tasks off with `/fcc session` while you play, then `/reload` to bring your ticks and notes back.
- **Roster** compares all characters at a glance: level, rested XP and professions.
- **Legacy** tracks account challenges. When the game reports a dungeon criterion as missing, FCC suggests it to every character whose level is in that dungeon's range, both on Home and under *Dungeons to run now*. If a range looks wrong for Forever, open the dungeon under Legacy and use *Adjust level range*. Dungeons FCC doesn't know yet get a *Set a level range* button.
- **Item Library**, **Dungeons** and **Research** work even before any character is connected. Press **/** anywhere to search.
- **Simulation** runs WoWSims Forever on your PC. Click **Install simulator** once (about 10 MB from the official WoWSims Forever releases), pick a fight and press **Run simulation**. It can check one talent build on your own observed gear, compare up to six builds side by side, or search for the best Cat or Bear talents and start thresholds. Click **Update simulator** after a game patch so results follow the game.

On a phone, the five most-used pages sit in the bar at the bottom. **More** opens everything else.

## Optional: use it on your phone

FCC can be opened privately on your phone through Tailscale. Your PC needs to be on for new data. The installer offers this as an optional step. Full details are in [MOBILE_SETUP.md](../../MOBILE_SETUP.md).

## In-game commands

| Command | Does |
| --- | --- |
| `/fcc` | Open or close the FCC window. Left-click the minimap button does the same, right-click opens the session. |
| `/fcc help` | List every command in the chat window. |
| `/fcc session` | Show the active session plan and tracker. |
| `/fcc legacy` | Show missing Legacy challenges for this character. |
| `/fcc import` | Paste a package copied from Agent Exchange in the desktop app. |
| `/fcc tooltips` | Turn FCC lines in item tooltips on or off. |

More commands are listed in [ADDON_USER_GUIDE.md](../../ADDON_USER_GUIDE.md).

## If something goes wrong

- **The character does not appear.** Check that the addon is enabled, then `/reload`. If you have several WoW accounts, start FCC with `start-fcc.cmd --saved-variables "<path to>\WTF\Account\<ACCOUNT>\SavedVariables\ForeverCommandCenter.lua"`.
- **The page will not open.** Another FCC window may already be running. Close it and open the shortcut again.
- **Restore an older addon.** The installer keeps a dated backup in `%LOCALAPPDATA%\FCC\Backups`. Close WoW and copy the folders back into `Interface\AddOns`.

Technical documentation for developers starts at [ARCHITECTURE.md](ARCHITECTURE.md).
