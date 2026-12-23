---
name: ui-mockup
description: Turn a sketch, screenshot or description into a clickable HTML mockup of an FCC screen for the desktop app, 390 px phone and in-game addon before implementation.
---

# Making an FCC UI mockup

Mockups are for deciding a design before implementation. They are not shipped.

1. Read `DESIGN_SYSTEM.md` (navy/gold palette, Georgia headings, Segoe UI body, compact rows, Observed/Estimate/... vocabulary) and look at the current screen in `local_bridge/dashboard/` and `/screenshots` in the PR or issue that asked for the mockup.
2. Put the mockup in `docs/design/<topic>/`: one self-contained `index.html` (inline CSS and JS, no CDN, no build step). Use obviously sample data; no Blizzard art or other copyrighted game assets.
3. Show all three surfaces: desktop (1280 px), phone (390 px) and the in-game addon panel. The addon panel is a browser rendering of what the Lua frame would look like; keep it within the sizes the existing addon frames use.
4. Never show a bare "unknown" where a lower bound or safe default exists (see AGENTS.md).
5. Save screenshots next to it: `desktop-1280.png`, `phone-390.png`, `addon.png` (each under 300 KB).
6. Open a PR from a `codex/...` branch against `main`. In Finnish, describe the design choices and open questions, and note the sketch or prompt it came from. Claude arranges independent review and assigns implementation of the chosen design.
