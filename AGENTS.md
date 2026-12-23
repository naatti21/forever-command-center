# AGENTS.md: Forever Command Center

Shared rules for every coding agent in this repository (Claude Code, ChatGPT Codex, Kimi Code and others).
Claude-specific notes are in `CLAUDE.md`; security review rules are in `SECURITY.md`.

## Project memory: PROJECT_STATE.md

`PROJECT_STATE.md` is the short, current picture of this project: what it does, where things are, what is done, known bugs, findings, failed approaches, decisions and remaining work. It lets a fresh session continue without earlier conversations.

- Read it at the start of a session, before investigating the code. Trust it instead of re-exploring the repository, and check only what your task touches.
- Update it in the same pull request after a significant change: a new feature, a changed architecture or flow, a bug found or fixed, a dead end, or a decision by Teemu. Edit the right section in place and delete what is no longer true; it is not a log. Keep it under about 150 lines.
- Keep context small: use targeted searches (`git grep`, `rg`, `sed -n`) instead of reading whole files, cap terminal output (`| head`, quiet flags), skip unrelated directories and generated or minified files, and keep reports and pull request descriptions short.
- Reviewers: a pull request that changes behaviour, architecture or known issues without updating `PROJECT_STATE.md` gets one non-blocking note, never a P1 or P2 finding.

## Codi-led coordination and GitHub collaboration

Owner: Teemu (`naatti21`). **Codi** is the designated Codex coordination role: it leads planning, task routing, progress checks and final reporting. Codi is a role in a specifically started Codex session, **not** a separate always-on bot or GitHub identity. Teemu has final authority and can pause, redirect or cancel any task.

**GitHub is the durable, shared message board.** Issues hold assignments and decisions, pull requests hold code changes, reviews and CI results. Do not require Teemu to relay agent messages that can be recorded in the relevant issue/PR. Do not presume that a GitHub mention, an instruction file or a comment automatically wakes Claude, Codex or Kimi: start and connect those agents only through a supported integration or an explicit session.

### Roles and independence

| Participant | Responsibility | Branch |
| --- | --- | --- |
| **Codi** (designated Codex coordinator) | Owns scope, task routing, acceptance evidence and gated merge decisions; may implement and merge its own work after independent review under step 6 | `codex/codi-...` |
| **Codex implementer / tester** (separate task session when possible) | Targeted coding, tests, bug fixes, UI prototypes and repeatable verification | `codex/...` |
| **Claude Code** | Invited only: scoped implementer or independent reviewer. No standing assignment, leadership, merge, or release authority. | `claude/...` |
| **Kimi Code** (optional) | Large bounded mechanical changes, migrations, tests, translations and source-backed tables; may require Teemu to start a local session | `kimi/...` |
| **Teemu** | Product decisions, sensitive approvals, stopping work and final say | — |

The change author cannot be the only reviewer of the same change. A Codi/Codex implementation requires an independent reviewer in a separate session (Claude only by explicit invitation); if none is available, mark review PENDING and request Teemu's decision. Never claim independent review when it did not occur. Keep the existing repository-specific tests, security and quality gates below.

### Native Codex teamwork for large work

- Codi leads as soon as the task starts. By default Codi does the work itself, because every subagent spends the same usage limit. Codi starts native Codex subagents without waiting for Teemu to ask again only when the work is large and splits into clearly independent parts, and then with the smallest useful team. The separate independent reviewer that the merge rules require is always kept.
- When a team is used, split responsibilities deliberately: an implementer owns the change, a tester (only when testing is a large job of its own) prepares checks and tests the resulting change, and an independent reviewer examines the final diff at the exact PR head. Run independent work in parallel (for example implementation and test design); run checks that depend on the diff after it exists. Do not assign multiple agents to edit the same files or share a writable branch.
- Use the named project roles where the current client actually loads them. Otherwise, use built-in native agents with explicit, separate tasks. If delegation is unavailable, state that plainly and leave required independent review pending. Never report a simulated role as an agent run. Claude joins only when explicitly invited and has no merge or release authority.
- Codi checks the evidence and records in the existing GitHub issue or PR who did what, the exact commit, tests actually run or skipped, and unresolved findings. This default does not expand permissions or replace any existing review, CI, merge, or release approval.

### Issue-to-PR handoff protocol

1. **Codi scopes an issue** before nontrivial work: desired outcome, links to project context, intended base branch, in-scope/out-of-scope paths, acceptance criteria, risk, verification commands, responsible agent, and current status (`BACKLOG / READY / IN PROGRESS / REVIEW / BLOCKED / DONE`).
2. **Claim ownership publicly** in an issue comment before editing; other agents check the issue and open PRs first to avoid duplicate work. Independent agents use separate branches/worktrees. No simultaneous edits on one shared branch.
3. **Implementer opens a PR** against the issue's correct base branch. PR body links `Closes #N` when appropriate and states scope, tests actually run, screenshots if UI, risks, and work left undone.
4. **Review and discussion stay on GitHub** in PR reviews/comments. Respond to findings with a fix or one reasoned response; if there is a dispute after one round, involve Teemu rather than looping. If a mention such as `@codex review` is used, verify that an actual review arrived.
5. **Codi tracks the outcome** in the issue: PR link, latest verified CI/test state, accepted or unresolved findings, and next owner/action. It never describes an unrun test as passing. Use `PROJECT_STATE.md` where present for durable project state, not as a chat log.
6. **Codi owns merge decisions and is the only agent authorized to perform a gated squash merge.** Teemu authorizes Codi to implement and squash merge routine changes, including Codi’s own work, after a separate agent who did not author the change approves the final commit. Self-review never qualifies. Escalate major decisions, material risks and any separately required approvals to Teemu. Use the repository's authorized target branch. Before merging, verify a genuinely independent review of the exact current head, no unresolved findings, all review threads addressed, required CI green, and project-specific tests, security, and approval gates satisfied. Any new push invalidates the previous review. If no CI applies to the change, passing documented local checks suffice without another exception from Teemu. Record the commands, results and tested commit in the PR. Never substitute local checks for a required CI job that is missing, pending or failing. If a distinct review, required check, or approval is missing, or Teemu says stop, do not merge. No direct pushes to protected/default/release branches, force-pushes to shared branches, deletion of others' branches, or unauthorized deployments. An instruction file does not grant GitHub permissions or production approval.

Teemu has given standing approval for Codi to squash merge routine FCC changes, including Codi-authored changes, and release them through `VERSION` on `main` after independent review of the final commit and green required CI. This includes compatible live addon updates under SECURITY.md. Ask separately for breaking changes, new security exceptions, data loss risks or major product decisions. Teemu can pause or revoke approval at any time. No agent creates tags or releases by hand. Keep version sync, changelog, and the repository's required tests.

PRs, issues and review conversation are written in Finnish for Teemu. Preserve the project's existing code/UI language and local validation rules.

### Handoff when an agent cannot be started directly

Codi posts a complete issue comment and gives Teemu one copyable prompt with repository, base, issue URL, assigned agent, allowed files, acceptance checks and instruction to return a PR. Claude participates only when Teemu or Codi explicitly requests a scoped visit; starting it still requires a supported connection or session. GitHub comments are the shared record, **not** a guarantee that another agent has read them.

### Images and mockups

Generated assets go in a pull request like any other change, with the prompt or source noted in the description:

- Desktop and phone app images: `local_bridge/dashboard/` (PNG or SVG; app icons are `fcc-192.png` and `fcc-512.png`). Run `python tools/build_anywhere.py` afterwards so `sw.js` caches them and `dist/` is rebuilt.
- In-game addon textures: `addon/ForeverCommandCenter/Media/`, as TGA (or BLP) with power-of-two sizes, since the WoW client cannot load PNG or SVG.
- Mockups and visual explorations that are not shipped: `docs/design/`.
- Keep images small (icons under 50 KB, illustrations under 300 KB). No Blizzard art or other copyrighted game assets.

## Codex skills and tools

Repository skills for Codex are in `.agents/skills/` (Codex reads them by itself; in the CLI or app they can also be called with `$<name>`):

- `pr-review`: how to review a pull request here, which checks to run, P1/P2, GitHub suggestion blocks and the `needs-game-test` label.
- `ui-mockup`: sketch or screenshot to a clickable HTML mockup of the desktop, 390 px phone and addon views, in `docs/design/<topic>/`, before a larger UI change.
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
node tests/test_gear_model.cjs && lua5.1 tests/gear_rules_spec.lua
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
