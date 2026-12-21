# Optional Drive backup (preview)

Leave this off unless you want to send character data to your own Google account.
Tailscale and the local PC view continue to work without Google. The phone copy
is read-only. It never replaces profiles, writes to WoW or selects simulation weights.

## One-time setup

1. On the PC, use a dedicated personal Google Cloud project. Enable the Google Drive API.
   Configure the Google OAuth consent screen and add your account as a test user.
   Request only https://www.googleapis.com/auth/drive.appdata. External projects
   in Testing can expire refresh grants after seven days. Reauthorization may be required.
2. In that same project create a Desktop app OAuth client. Download the installed-client
   JSON somewhere private outside the repository. Create a Web application client too.
   Register the exact HTTPS phone origin from Tailscale Serve and the exact redirect
   URI https://YOUR-PC.YOUR-TAILNET.ts.net/connected (no trailing slash or fragment).
   If Google refuses the domain or requests domain verification you cannot complete,
   stop. Never make FCC public or use a public redirect service.
3. From the FCC application folder on Windows, run
   `python -m local_bridge.drive_auth connect "PATH-TO-DESKTOP-CLIENT.json" WEB-CLIENT-ID.apps.googleusercontent.com`.
   The command discovers the sole WoW account file. If needed append
   `--wow-root "YOUR-WOW-FOLDER"` or `--saved-variables "YOUR-ACCOUNT-FILE"`.
   The Windows grant is pinned to this exact source. Other accounts cannot upload
   through the pairing. Use the full actual client ID. Approve access in your own browser. Do not send anyone
   the JSON, codes, URLs with tokens, or credential file. Connecting enables real uploads.
4. Start FCC with the usual WoW account. After **Drive backup · Uploaded** appears,
   open the phone PWA once with Tailscale and the PC online. Use the same HTTPS address
   as above. Reload once if necessary to install the new offline shell. From Briefing, open Settings and expand Drive
   backup, select **Connect Drive** and choose the same account. Verify a character.
5. Optionally enable **Try Google sign-in automatically on launch** after the first
   download. This attempts a top-level Google redirect on a clean /connected launch,
   only with a reachable Drive host. Google may briefly open a browser tab. It can fail
   if cookies expire, Android changes browser contexts, or Google requests interaction.
   Connect again manually if needed. No background push or permanent browser grant.
   An active page checks at most once per minute automatically when refreshed by FCC.
   Refresh Drive in Briefing checks immediately. A different browser or origin needs setup again.

## What is stored

The PC sends one private, unshared appDataFolder JSON file per pairing. It contains
a random channel ID, character identity (including realm when known), display name,
class, level, observation time, equipped slot numbers and item IDs. It also includes XP, rested state, Well Rested rank and dungeon-related Legacy criteria with their ruleset and observation times. No raw saves,
inventory, chat, logs, prices, account paths, imported plans or weights. Google can
process this data. It is not end-to-end encrypted. The Drive API scope permits both
reading and writing this project's app folder. Phone code only reads. Drive quota applies.

The Windows refresh credential is encrypted per Windows user with DPAPI. The PWA
keeps the short-lived Google access token in memory only. The validated backup
and pairing are stored on this browser, separately from the PC snapshot. Use a
trusted device with screen lock. **Forget Drive copy** clears this browser copy.
To stop uploads, run `python -m local_bridge.drive_auth disconnect` on the PC.
Also revoke FCC access in your Google account. To erase stored backups, remove the
app's hidden data via Google Drive settings. Reconnecting creates a new pairing
and does not delete old files. Reopen the phone PWA with the PC online to re-pair.

## Acceptance check

Compare the same character's WoW observation and Drive upload times. Lock the phone,
close FCC on it, change a visible level or gear slot and log out normally. Wait for
the PC's new upload time before powering off. Open FCC on the phone with internet,
then close and reopen without internet. Check the same level and timestamps in
the phone Briefing. The rest of the app can still show older PC data. Test a broken
connection before upload too. The prior backup must survive. No guarantee if the
game never wrote, Windows shut down before acknowledgment, browser data was evicted,
or the device never fetched a copy. Unsent changes rely on the saved WoW file on
restart. The worker retries while the PC is running.
