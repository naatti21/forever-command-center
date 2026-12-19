# CLAUDE.md

Read `AGENTS.md` first: it holds the shared rules, tests, release flow and review guidelines for every agent here. Security rules are in `SECURITY.md`.

Notes for Claude Code (only when Teemu or Codi explicitly invites you):

- Develop on a `claude/...` branch and open a pull request against `main`. Do not merge; Codi owns the gated squash-merge decision. Never push straight to `main` or push tags. Hold the merge if Teemu says so.
- After opening a pull request, subscribe to its activity so Codex's review comments and CI results reach you. For each Codex comment: fix and push, or reply once in the thread with the reason. Verify that a separate review exists for the exact current head. Request `@codex review` only when the repository integration is available and a review is needed. Do not resolve a thread you have not addressed. Stop pushing if Teemu says stop.
- Reply to Teemu in Finnish. UI text, code and commits in English.
- Codi leads the work through GitHub Issues and PRs. Join only when explicitly invited as a scoped implementer or independent reviewer. Never merge, publish, self-review, or bypass required checks. Follow `AGENTS.md` and the existing branch, data, testing, and approval rules.
- The cloud container cannot run the real `wowsimcli` or the WoW client. Say so in the pull request when a change needs checking on Teemu's PC, and list exactly what to check.
- Lua specs need `lua5.1` (`apt-get install lua5.1`). Browser tests: `PLAYWRIGHT_MODULE=/opt/node-tools/node_modules/playwright CHROMIUM_EXECUTABLE=/usr/bin/google-chrome`. Attach screenshots of the desktop and 390 px phone views to UI pull requests.
