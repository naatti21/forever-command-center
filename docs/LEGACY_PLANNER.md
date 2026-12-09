# FCC Legacy challenges and planner

## Use

1. Open FCC's **Legacy** tab. Identify unfinished challenges from game evidence and review suitable roster characters. An unknown criterion is not an incomplete criterion.
2. Open **Legacy Planner**. Select a goal: leveling, reputation, crafting or gathering. The offered values are examples, not observations. Enter the character's total eligible spending budget (maximum 16 for this game rules build) and, if already allocated, the current ranks.
3. Compare allocations. Existing ranks stay in place unless **Include hypothetical respec** is selected. Nothing is applied to WoW by FCC. Costs are not deducted; compare the actual trainer quote and check the Talented reset bug before spending.
4. For leveling, measure time spent recovering on the same route before and after the change. Outdoor killing blows can trigger Thrill of Adventure; dungeon kills cannot. Missing recovery inputs do not become projected gains.

### Transparent examples

- **Leveling:** 48 hours resting, 25,000 XP to level, 30,000 baseline XP/h and enough kill XP to use the extra pool. One Well Rested rank adds 300 consumed bonus XP, equivalent to 0.6 minutes. Thrill wins if it saves more recovery time in this particular session. If the rested pool is not used up in a session, evaluate the advantage over multiple sessions before discarding it.
- **Reputation:** 22,000 reputation remaining, 1,000 per eligible run, 20 minutes per run: 22 runs without the perk, 20 with rank 5. The calculator chooses the cheapest rank that reaches the modeled run-count breakpoint. Verify one real payout before assuming all rewards honor Diplomat.
- **Crafting:** supply expected attempts by rank. The tooltip only states the skill-up chance increase; no recipe-specific gain, yield or gold saving is assumed without input.
- **Gathering:** Bountiful Harvest estimates extra Scarce materials, not ordinary gathering yield.

The planner compares one goal at a time; it does not invent an exchange rate between gold, reputation, questing speed and raid utility. On an endgame main, make a rep respec before a meaningful rep grind; use profession ranks while skill points are still a bottleneck. A geared main without an active grind need not respec just because it has reached level 60.

## Validation boundary

Locally served UI/API, pure calculations, and addon snapshots with fixtures do not confirm the real WoW client exposes your live criterion progress. Verify in real play: log in, open Legacy Challenges in WoW, export via the addon's normal capture, `/reload` or relog, then check FCC. Compare a completed and a pending dungeon criterion (e.g. Shadowfang Keep) and compare alt vs main allocations. An offline phone cannot ask the PC Bridge to run a fresh calculation.

## Codex follow-on: model the best next session, not only the best perk

Keep the native addon read-only: observe account challenge evidence and the active character's level/build, and show a small number of confirmed pending candidates with a reason. Keep scheduling, simulation and data joins in FCC Desktop. Mobile should mirror the same plan data, not maintain a second set of rules.

- **Dungeon overlap:** Join unresolved encounter criteria to build-versioned dungeon level bands, faction/access rules, boss loot priorities and quest readiness. Hard exclusions: known completed, outside the intended level band, unavailable entrance/queue path, unverified player identity. A Shadowfang Keep objective unsuitable for the main can become valuable for another character in band, especially if gear or quest objectives overlap. Route-level labels are not minimum entrance or queue requirements.
- **Rested and character choice:** For a 20/40/60 minute slot compare an inn-parked alt's useful rested pool, expected base kill XP, and travel/queue time; don't treat quest XP as consuming the pool. Re-rank after a real session observation. Keep observed, modeled, and missing inputs separate.
- **Profession milestones:** Rank likely quick routes to 150/225/300 only for unearned, eligible crafting milestones. Use existing inventory and observed prices, measured crafting attempts, trainer gates, travel and material costs. Never assume a gather-only milestone awards points. Compare farming on Hunter then mailing materials versus buying or postponing.
- **Reputation route:** Compare one-shot quests and repeatables, rank-specific rounding and unlock gates, using actual payout and duration. Show how many runs the next Diplomat point saves and whether a speculative respec is worth its quoted cost for the goal.
- **Coalesce goals:** Score confirmed activities by time ranges and their distinct outcomes (e.g. missing Legacy criterion + a desired loot drop + quest turn-ins). Do not count the same account-wide point twice. Avoid a combined opaque score: expose fastest qualifying objective, most goals, and alternatives if the queue runs long. Unknown drop odds or queue times are not zero.

Acceptance: same save with Shadowfang Keep pending produces a candidate only for an in-band character; completion after a real client reload clears the objective on every character of the same ruleset; missing data never becomes a recommendation. Test ordinary dungeon grouping without a killing blow, rested not fully used, reputation crossing with equal perk ranks, and expensive respec versus no respec. Use injected snapshots and versioned fixtures first; verify with a real Forever client before calling the results live.
