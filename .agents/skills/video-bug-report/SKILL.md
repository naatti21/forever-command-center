---
name: video-bug-report
description: Turn Teemu's screen recording or audio note of an FCC problem (phone, desktop or in-game) into a GitHub issue with steps to reproduce.
---

# Bug report from a recording

1. Watch the whole recording. Note the surface (in-game addon, desktop app, phone PWA), the FCC version if visible, and the timestamps where the problem shows.
2. Find the code that is likely involved (`addon/ForeverCommandCenter/`, `local_bridge/`, `local_bridge/dashboard/`) and say which files you suspect. Do not fix it in the same step unless asked.
3. Open a GitHub issue in Finnish:
   - **Otsikko:** what goes wrong, in a few words.
   - **Pinta ja versio**
   - **Toisto-ohjeet:** numbered steps.
   - **Odotettu / todellinen tulos**
   - **Aikaleimat videossa**
   - **Epäillyt tiedostot**
   - Add the label `needs-game-test` if it can only be confirmed in the game.
4. Do not paste stills that show account names, Battle.net tags, chat with other players, IP or Tailscale addresses. Crop or describe instead.
