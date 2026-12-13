---
name: long-data-task
description: Run a long, delegated data task for FCC (for example all-class talent data or dungeon level ranges) in persistent mode, with sources and resumable progress.
---

# Long data task

Use this for work Claude or Teemu hands over that takes hours: collecting or verifying game data for every class, dungeon or item.

1. Write the plan and a checklist to `docs/tasks/<task>/PROGRESS.md` first, and update it as you go so the task can be resumed after an interruption.
2. Every value needs a source (URL or in-game observation) and a date. Mark each one as `Confirmed` (seen in WoW Forever), `Classic reference` (from Classic/Era data, not yet seen in Forever) or `Unknown`. Never invent or extrapolate a value without saying so; AGENTS.md treats unverified data presented as certain as P1.
3. Keep the existing data format (`research/`, `addon/FCCResearchPack/`, `DATA_CONTRACT.md`). Regenerate with `python tools/build_research_pack.py` and run its `--check`.
4. Open small PRs (one class or one data area per PR) from `codex/...` branches against `main`, so each can be reviewed. List in each what still needs checking in the game and add the label `needs-game-test`.
