---
name: pr-review
description: Review a pull request in this repository (FCC addon, desktop bridge, phone PWA) against AGENTS.md and SECURITY.md. Use for every PR review.
---

# Reviewing an FCC pull request

1. Read `AGENTS.md` ("Review guidelines", "UI rule: every surface", "Versions and releases") and `SECURITY.md`. They decide what is P1 and P2.
2. Read the PR description and the whole diff. Check that the description says what changed, why, how it was tested and which surfaces (addon, desktop, 390 px phone) were checked.
3. Run the checks the diff touches (they are the same as `.github/workflows/quality.yml`):
   - Python bridge: `python -m unittest discover -s tests -p "test_*.py"`
   - Research pack: `python tools/build_research_pack.py --check`
   - Briefing model: `node tests/test_briefing_model.cjs`
   - Addon Lua: `luac5.1 -p addon/ForeverCommandCenter/*.lua addon/FCCResearchPack/*.lua`, then `lua5.1 tests/addon_spec.lua && lua5.1 tests/legacy_tracker_spec.lua && lua5.1 tests/research_spec.lua`
   Say in the review which ones you ran and whether they passed.
4. Write each finding as an inline comment marked **P1** or **P2**, in Finnish. When the fix is a few lines, add a GitHub suggestion block so the author can apply it directly:

   ````
   ```suggestion
   corrected line(s)
   ```
   ````

   Use a suggestion only when you are sure the replacement is complete and correct; otherwise describe the fix in words.
5. If the change touches `addon/` (Lua, TOC, textures) or real `wowsimcli` behaviour, CI cannot prove it works in the game. Add the label `needs-game-test` to the PR and list exactly what Teemu should check in the game.
6. Do not comment on style the surrounding code already uses. Reviewers do not approve or merge. Follow the merge and release gates in `AGENTS.md`.
