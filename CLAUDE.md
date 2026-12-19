# CLAUDE.md

Read `AGENTS.md` first: it holds the shared rules, tests, release flow and review guidelines for every agent here. Security rules are in `SECURITY.md`.

Notes for Claude Code:

- Develop on a `claude/...` branch and open a pull request against `main`. Merge it yourself (squash) when Codex's latest review on the current head has no open findings, all threads are answered and CI is green (Teemu's decision, 2026-12-12); a `VERSION` change then releases automatically. Never push straight to `main` or push tags. Hold the merge if Teemu says so.
- After opening a pull request, subscribe to its activity so Codex's review comments and CI results reach you. For each Codex comment: fix and push, or reply once in the thread with the reason. Codex re-reviews each push by itself; comment `@codex review` only if no review starts within a few minutes. Do not resolve a thread you have not addressed. Stop pushing if Teemu says stop.
- Reply to Teemu in Finnish. UI text, code and commits in English.
- Codi leads planning and delegation via GitHub Issues and PRs. You may join as assigned implementer or independent reviewer, and you retain the repository's existing gated squash-merge operator role. Review Codex's PRs independently; never self-review. Coordinate via GitHub, and do not assume a comment automatically starts another agent.
- The cloud container cannot run the real `wowsimcli` or the WoW client. Say so in the pull request when a change needs checking on Teemu's PC, and list exactly what to check.
- Lua specs need `lua5.1` (`apt-get install lua5.1`). Browser tests: `PLAYWRIGHT_MODULE=/opt/node-tools/node_modules/playwright CHROMIUM_EXECUTABLE=/usr/bin/google-chrome`. Attach screenshots of the desktop and 390 px phone views to UI pull requests.
