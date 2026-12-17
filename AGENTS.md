# AGENTS.md: Forever Command Center

Shared rules for every coding agent in this repository (Claude Code, ChatGPT Codex, Kimi Code and others).
Claude-specific notes are in `CLAUDE.md`; security review rules are in `SECURITY.md`.

## Project memory: PROJECT_STATE.md

`PROJECT_STATE.md` is the short, current picture of this project: what it does, where things are, what is done, known bugs, findings, failed approaches, decisions and remaining work. It lets a fresh session continue without earlier conversations.

- Read it at the start of a session, before investigating the code. Trust it instead of re-exploring the repository, and check only what your task touches.
- Update it in the same pull request after a significant change: a new feature, a changed architecture or flow, a bug found or fixed, a dead end, or a decision by Teemu. Edit the right section in place and delete what is no longer true; it is not a log. Keep it under about 150 lines.
- Keep context small: use targeted searches (`git grep`, `rg`, `sed -n`) instead of reading whole files, cap terminal output (`| head`, quiet flags), skip unrelated directories and generated or minified files, and keep reports and pull request descriptions short.
- Reviewers: a pull request that changes behaviour, architecture or known issues without updating `PROJECT_STATE.md` gets one non-blocking note, never a P1 or P2 finding.

## How we work together

The owner is Teemu (`naatti21`). Agents collaborate through GitHub pull requests so that he does not have to relay messages.

1. **Author** (usually Claude; Codex or Kimi for delegated work and graphics) works on a branch (`claude/...`, `codex/...`, `kimi/...`), opens a pull request against `main` and describes what changed, why, how it was tested and which surfaces were checked.
2. **Reviewer** (usually Codex; Claude reviews Codex's pull requests) reviews the pull request automatically using the guidelines below.
3. The author answers every review comment: fixes it and pushes, or replies once with the reason it should stay as it is. Codex reviews automatically when a pull request is opened and again on each new push. If no review starts within a few minutes, comment `@codex review` on the pull request.
4. **Claude merges** (squash) once Codex's latest review on the current head has no open findings, every review thread is answered and CI is green. Teemu decided this on 2026-12-12. A merge that changes `VERSION` publishes a release automatically. Teemu can stop any merge by saying so in the pull request or thread.

No agent pushes straight to `main`, creates tags or releases by hand, force-pushes shared branches or deletes others' branches. Codex and Kimi do not merge Claude's pull requests; Claude merges theirs only after reviewing them.

If the author and reviewer disagree after one round, leave the thread open and let Teemu decide. Do not loop.

Teemu writes Finnish. Write pull request descriptions and review comments in Finnish. App and addon UI text, code, code comments and commit messages stay in English.

## Who does what

Claude is the lead and planner. Codex and Kimi are Claude's assistants, and each gets the kind of work it is best at. Teemu owns the project, can reassign any task and has the final word.

| Agent | Role | Gets this kind of work | Branch |
| --- | --- | --- | --- |
| **Claude** (Claude Code) | Lead, planner, main implementer | Plans and splits the work, writes the issues for others, implements core features and tests, reviews the assistants' pull requests, merges, checks every surface with screenshots | `claude/...` |
| **Codex** (ChatGPT Codex, GPT-6.3 Astra) | Reviewer and visual assistant | Reviews every pull request (Review guidelines below); images and graphics (icons, illustrations, empty-state art); UI and chart mockups before a UI change; Teemu's screen recordings to bug reports; small fixes found in review | `codex/...` |
| **Kimi** (Kimi Code CLI, Moonshot) | Bulk and long-context assistant | Well-defined, mechanical work over many files: test coverage for existing code, repetitive refactors, translations and UI text passes, data and research tables with a source for every value, documentation; a second-opinion review when Claude asks for one | `kimi/...` |

The author never reviews its own pull request. Codex and Kimi do not merge; Claude merges their pull requests only after reviewing them against this file.

### How Claude delegates

Claude hands work over in writing on GitHub, so nobody has to relay messages and every task has a record:

1. **Issue first.** Claude opens an issue with the goal, the files to touch, what not to touch, acceptance criteria and the checks to run, and labels it `agent:codex` or `agent:kimi`.
2. **Codex** is started by a comment that mentions `@codex` with the task (for example `@codex make the empty-state illustration described in this issue`), on the issue or on a pull request. `@codex review` asks for a review. Codex answers on GitHub and opens a `codex/...` pull request.
3. **Kimi** has no GitHub bot. Teemu starts Kimi Code on his PC with the prompt Claude gives him (below); Kimi reads this file, works on a `kimi/...` branch and opens a pull request that says `Closes #12`.
4. The assistant's pull request goes through the normal loop: review, answer every comment, CI green, Claude merges.

What Claude can and cannot do: Claude can write issues, labels and `@codex` comments, review and merge. Claude cannot start a Kimi session, see the assistants' own chats or order another service directly.

### Ready-to-copy prompt for Teemu

Whenever a task needs an agent Claude cannot start itself (Kimi always; Codex when an `@codex` comment gets no answer within a few minutes, or the task needs the Codex app, such as image generation from Teemu's own sketch), Claude gives Teemu, in the same reply:

- **who** gets it, in one line (for example "Anna tämä Kimi Codelle Majakka-reposta" or "Anna tämä Codexille, repo osakevahti"), and
- **one copyable block** that works on its own: the repository and base branch, the issue link, the goal, the files to touch and not to touch, the acceptance criteria, the checks to run and "open a pull request against <base> that says Closes #N, and follow AGENTS.md".

Teemu only pastes the block. When the pull request appears, Claude reviews it as usual.

### Images and mockups

Generated assets go in a pull request like any other change, with the prompt or source noted in the description:

- Desktop and phone app images: `local_bridge/dashboard/` (PNG or SVG; app icons are `fcc-192.png` and `fcc-512.png`). Run `python tools/build_anywhere.py` afterwards so `sw.js` caches them and `dist/` is rebuilt.
- In-game addon textures: `addon/ForeverCommandCenter/Media/`, as TGA (or BLP) with power-of-two sizes, since the WoW client cannot load PNG or SVG.
- Mockups and visual explorations that are not shipped: `docs/design/`.
- Keep images small (icons under 50 KB, illustrations under 300 KB). No Blizzard art or other copyrighted game assets.

## Codex skills and tools

Repository skills for Codex are in `.agents/skills/` (Codex reads them by itself; in the CLI or app they can also be called with `$<name>`):

- `pr-review`: how to review a pull request here, which checks to run, P1/P2, GitHub suggestion blocks and the `needs-game-test` label.
- `ui-mockup`: sketch or screenshot to a clickable HTML mockup of the desktop, 390 px phone and addon views, in `docs/design/<topic>/`, before Claude implements a larger UI change.
- `video-bug-report`: Teemu's screen recording (phone, desktop or game) to a GitHub issue with steps to reproduce.
- `long-data-task`: long delegated data work (for example talent data for every class, dungeon level ranges) run in Codex persistent mode, with a source and a Confirmed / Classic reference / Unknown status for every value.

The label `needs-game-test` marks pull requests and issues that CI cannot prove and Teemu must check in the WoW client; the author lists exactly what to check.

## Repository map

- `addon/ForeverCommandCenter/`: the in-game WoW addon (Lua 5.1, WoW Forever client). `addon/FCCResearchPack/`: generated research data for the addon.
- `local_bridge/`: the desktop app, `python -m local_bridge` (Python 3.10+, **standard library only**, no numpy or other packages). It reads SavedVariables, serves the dashboard on `127.0.0.1:8765` and runs simulations.
- `local_bridge/dashboard/`: the desktop and phone (PWA) UI, plain JS. `sw.js` cache version and `dist/` zips are regenerated by `python tools/build_anywhere.py`.
- `local_bridge/simulation/`: drives `wowsimcli` (WoWSims Forever). Tests use `tests/fixtures/fake_wowsimcli.py`; the real engine runs only on Teemu's PC.
- `research/`: pinned research data and the sim-watch baseline. `docs/`: feature docs.

## Versions and releases

- The version lives in `VERSION` and must match `addon/ForeverCommandCenter/ForeverCommandCenter.toc` (`## Version:`), the Lua `local VERSION` line and `dist/FCC-Addon-<version>.zip`. `tests/test_version.py` enforces this.
- A user-visible change bumps the version (patch for fixes, minor for features) and adds a `CHANGELOG.md` entry written for the player, not the developer.
- A `VERSION` change on `main` makes `.github/workflows/release.yml` create the tag and GitHub release. Merging such a pull request is therefore a release; say so in the description.

## Tests

Run what your change touches before asking for review, and list the results in the pull request:

```
python -m unittest discover -s tests -p "test_*.py"
python tools/build_research_pack.py --check
node tests/test_briefing_model.cjs
luac5.1 -p addon/ForeverCommandCenter/*.lua addon/FCCResearchPack/*.lua
lua5.1 tests/addon_spec.lua && lua5.1 tests/legacy_tracker_spec.lua && lua5.1 tests/research_spec.lua
```

These are the same checks as `.github/workflows/quality.yml` (Ubuntu and Windows). Browser tests (`tests/*_browser.cjs`, Playwright) cover UI; `tests/briefing_browser.cjs` checks the 390 px phone layout. `tests/connected_browser.cjs` is known to fail and is not in CI.

## UI rule: every surface

Every UI change must look sensible on **all three surfaces**: the in-game addon, the desktop app and the phone (PWA, check at 390 px). Check each one and say in the pull request how. A surface must never show a bare "unknown" when a safe value or lower bound exists (for example, missing rested XP counts as 0). The visual reference is the Blizzard Armory: modern, calm, readable.

## Review guidelines

Reviewers: flag these as P1 (must fix before merge):

- Anything that could break the addon in the real WoW client: Lua 5.1 syntax errors, globals leaking out of the addon namespace, APIs that do not exist in the Forever client, unbounded work in `OnUpdate` or event handlers, errors when a value the game returns is nil (for example during logout).
- A non-stdlib import in `local_bridge/`, or code that only works on one OS (the bridge runs on Windows; CI also runs Ubuntu). Watch for path separators and file encodings (always `encoding="utf-8"`).
- Version drift: `VERSION`, TOC, Lua `VERSION` and `dist/` not in step, or a user-visible change with no `CHANGELOG.md` entry.
- A UI change that was not checked on the addon, desktop and 390 px phone surfaces, or that shows "unknown" where a lower bound is available.
- Changes to the SavedVariables or sync data format without migration of existing data (`DATA_CONTRACT.md`, `SYNC_PROTOCOL.md`).
- A test that was removed, skipped or weakened to get green.
- Simulation results or stat weights presented as certain when they come from a fake engine, a small sample or an unverified assumption.
- Anything listed in `SECURITY.md`.

Flag as P2 (worth fixing, not blocking): English UI text that is unclear, dead code, missing tests for new logic, docs that no longer match behaviour.

Do not comment on formatting or style that the surrounding code already uses.
