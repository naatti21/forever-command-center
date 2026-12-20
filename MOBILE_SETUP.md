# Install FCC Anywhere

## Windows

1. Put the FCC checkout somewhere permanent. Run tools\Install-FCC.ps1 from PowerShell to audit desktop entry points. Pass -WowForever with the exact _forever_ directory to inspect its AddOns folder.
2. Run the same script with -Apply to create the Forever Command Center shortcut. Include -WowForever to back up and install both FCC addon folders while WoW is closed. To move confirmed duplicate shortcuts into the backup, supply their exact desktop paths with -RetireShortcut. Optional -StartAtLogin explicitly enables startup.
3. Open the shortcut. Sign into each character and log out or use /reload so WoW flushes its SavedVariables. If discovery finds several accounts, use --saved-variables with the chosen account's SavedVariables\ForeverCommandCenter.lua.
4. In the original v0.3 browser at its original origin, use Settings to download legacy data and migrate it into SQLite. Review the counts and compare saved targets, ownership and prices. Keep the original data. localhost and 127.0.0.1 are independent browser origins.

## Automatic updates

The desktop launcher (`tools/windows/FCC-Launcher.py`, run through `FCC-Launch.cmd alt`) installs every new GitHub release by itself: at each start, and every few hours while the bridge runs. It downloads `FCC-<version>.zip`, checks it against `SHA256SUMS.txt`, unpacks it to `%LOCALAPPDATA%\FCC\Apps\Anywhere-<version>`, points `Apps\current.json` at it, restarts the bridge on the new version and replaces the `ForeverCommandCenter` and `FCCResearchPack` addon folders (old ones go to `Backups\addons-<time>`). While WoW is running the addon waits for the next run. The phone loads the app from the PC, so it picks up the same version at its next sync and reloads once. Settings are in `%LOCALAPPDATA%\FCC\launcher.json`: `{"wowRoot": "<the _forever_ folder>", "autoUpdate": true}`; set `autoUpdate` to `false` to stop updates. The last run's result is in the launcher's `runtime\update.log`.

## Private phone access

Install Tailscale on Windows and your phone and authorize both devices yourself. Verify the Windows machine's MagicDNS name and your login. Stop the existing Bridge and start FCC with these options, substituting your actual hostname and login.

    .\start-fcc.cmd --tailscale-host your-pc.your-tailnet.ts.net --tailscale-login you@example.com

In a Windows administrator terminal, start private HTTPS Serve and inspect the status.

    tailscale serve 8765
    tailscale serve status

The status must show private tailnet access. Leave Funnel and port forwarding disabled. Use tailscale serve --bg 8765 only if you want Serve to persist while the PC is online. Use tailscale serve off to stop it. A running Bridge and an awake PC are required for new synchronization. [Windows installation](https://tailscale.com/docs/install/windows) · [Serve commands](https://tailscale.com/docs/reference/tailscale-cli/serve)

- On Android, open the private HTTPS URL in Chrome and use Install app or Add to Home screen.
- On iOS, open the URL in Safari and use Share then Add to Home Screen.
- Start the installed app online, select your character, use Sync now and wait for the successful sync timestamp. Keep the app open long enough to download the research assets. Turn on airplane mode and verify Character Briefing, the cached roster, and research before depending on offline access.
- Open the PWA again after restoring connectivity. If you see a conflict, download the draft before selecting the server copy and deciding what to reapply.

The proxy-header behavior passed local tests. Actual Windows setup, mobile install and private connectivity are device acceptance checks.

## Guided Windows installer

Extract the package and double-click INSTALL-FCC.cmd. It copies FCC to a per-user installation directory, asks for the Forever game folder, and runs the existing backup and shortcut installer. It reuses Python when possible and asks before installing system dependencies. Close WoW before the addon step.

The optional phone step asks before installing Tailscale and enabling private HTTPS. Authorize the PC in your browser when prompted. On the phone, install Tailscale, authorize it under the same account, and open the HTTPS address printed by setup. Existing Serve or Funnel settings are left intact. If an old FCC process holds port 8765, shut it down from its own window before retrying. The launcher retains your chosen private hostname and authorized login locally. FCC desktop startup at Windows login remains optional.

For browser data migration, open the same FCC origin used with v0.3 and follow the existing migration steps above. The installer does not read or erase browser-local data.

## Optional backup when the PC is off

See [Drive setup](DRIVE_SETUP.md) for the read-only preview. The ordinary local and Tailscale routes do not need a Google account.
