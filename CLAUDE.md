# CLAUDE.md

Read `AGENTS.md` first: it holds the shared rules, tests, release flow and review guidelines for every agent here. Security rules are in `SECURITY.md`.

Notes for Claude Code:

- Develop on a `claude/...` branch and open a pull request against `main`. Never merge, push to `main`, push tags or create releases yourself; Teemu merges.
- After opening a pull request, subscribe to its activity so Codex's review comments and CI results reach you. For each Codex comment: fix and push, or reply once in the thread with the reason. After pushing fixes, comment `@codex review` on the pull request (Codex does not re-review new pushes by itself). Do not resolve a thread you have not addressed. Stop pushing if Teemu says stop.
- Reply to Teemu in Finnish. UI text, code and commits in English.
- You lead; Codex is your assistant (see "Who does what" in AGENTS.md). Hand Codex graphics (icons, illustrations, mockups) and well-defined subtasks by describing them in the pull request or issue, or by asking Teemu to start them in Codex, rather than drawing placeholder art yourself. Review Codex's own pull requests against AGENTS.md.
- The cloud container cannot run the real `wowsimcli` or the WoW client. Say so in the pull request when a change needs checking on Teemu's PC, and list exactly what to check.
- Lua specs need `lua5.1` (`apt-get install lua5.1`). Browser tests: `PLAYWRIGHT_MODULE=/opt/node-tools/node_modules/playwright CHROMIUM_EXECUTABLE=/usr/bin/google-chrome`. Attach screenshots of the desktop and 390 px phone views to UI pull requests.
