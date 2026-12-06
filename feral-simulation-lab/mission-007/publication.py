"""Generate the narrative summary and a read-only FCC research delta."""
from pathlib import Path
import csv
import json
from mission007 import HERE, OLD, NEW, dump
from aggregate007 import get, case_index

def write(name,text):
    (HERE/name).write_text(text.strip()+'\n')

def delta(stage):
    return stage['paired_improvement_over_new_baseline']['threat']

def main():
    before=list(csv.DictReader((HERE/'bear-before-after.csv').open()))
    core={r['case'].split('/')[0]:r for r in before if r['case'].endswith('/feralheart/holdout')}
    recovery=get('threat-recovery')['contexts']
    cat=get('cat-regression')['comparisons']
    cross=get('cross-spec-tanking')['cases']
    tier=get('tier-interactions')
    index=get('RUN_INDEX')
    iso=get('mechanic-isolation')
    hold={r['case']:r for r in get('optimization-holdouts')}
    diag=case_index(get('diagnostic-runs'))
    stat=get('updated-stat-weights')
    rel=list(csv.DictReader((HERE/'bear-relic-ranking.csv').open()))
    selected={}
    for c,r in recovery.items():
        stages=r['stages']
        best=max(stages.values(),key=lambda x:x['threat'])
        safe=max((s for s in stages.values() if s['point_estimates_no_worse_than_old_baseline_dtps_tmi_death']),
                 key=lambda x:x['threat'],default=None)
        selected[c]={'best':best,'old_limit_candidate':safe}
    table=['| Context | Old TPS | Current TPS | Paired TPS change, 95% CI half-width | Old → current DTPS |','| --- | ---: | ---: | ---: | ---: |']
    for c,r in core.items():
        table.append(f"| {c} | {float(r['old_threat']):,.1f} | {float(r['new_threat']):,.1f} | {float(r['threat_mean']):+,.1f} ± {float(r['threat_ci95_half']):.1f} | {float(r['old_dtps']):.1f} → {float(r['new_dtps']):.1f} |")
    options=['| Context | Best tested TPS | Gain over current baseline | Loss recovered | DTPS / TMI | Best meeting old survival point estimates |',
             '| --- | ---: | ---: | ---: | ---: | --- |']
    for c,p in selected.items():
        s=p['best']; v=p['old_limit_candidate']; d=delta(s)
        ratio=s['point_estimate_fraction_of_threat_loss_recovered']
        safe=(f"{v['threat']:,.1f} TPS ({delta(v)['mean']:+.1f}, {v['dtps']:.1f} DTPS)" if v else 'None in shortlist')
        options.append(f"| {c} | {s['threat']:,.1f} | {d['mean']:+.1f} ± {d['ci95_half']:.1f} | {ratio:.0%} | {s['dtps']:.1f} / {s['tmi']:.2f} | {safe} |")
    catrows=[]
    for c,r in cat.items():
        catrows.append(f"- {c.removeprefix('cat/')} {r['old_dps']:.2f} → {r['new_dps']:.2f} DPS, paired difference {r['dps_mean']:+.2f} ± {r['dps_ci95_half']:.2f}.")
    ability_rows=get('benchmark-runs')
    abilities={r['state']:{(json.loads(a['action']).get('spellId'),json.loads(a['action']).get('tag')):a['tps']
                      for a in r['actions'] if a['target']==0} for r in ability_rows if r['case'].startswith('raid-mt/feralheart/holdout/')}
    ability_lines=[]
    for key,label in [((9881,1),'Maul'),((414647,0),'Lacerate direct'),((1235827,0),'Lacerate ticks'),((1238070,0),'Primal Bite')]:
        a,b=[abilities[s][key] for s in ('A','B')]
        ability_lines.append(f"| {label} | {a:.1f} | {b:.1f} | {b-a:+.1f} |")
    rel_lines=[]
    for c in ('raid-mt','dungeon-pack'):
        for r in rel:
            if r['context']==c and r['stage']=='holdout':
                rel_lines.append(f"| {c} | {r['item_id']} | {r['acquisition']} | {float(r['threat']):.1f} | {float(r['paired_tps_delta']):+.1f} ± {float(r['paired_ci95_half_tps']):.1f} | {float(r['paired_dtps_delta']):+.1f} |")
    crossover=[]
    for build in ('cat.cat','cat.bear','bear.cat','bear.bear'):
        r=cross['cross/ot-active/'+build]
        crossover.append(f"| {build} | {r['new_threat']:.1f} | {r['new_dtps']:.1f} | {r['new_death']:.3%} | {r['new_death_ci95_high']:.3%} |")
    a,b=diag['pack/3/A'],diag['pack/3/B']; i=diag['pack/3/model-reverted']
    orage=iso['paired_deltas']['raid-mt/natural-reaction']
    pmt=recovery['raid-mt']['comparison']
    pm=core['raid-mt']
    report=f"""# Mission 007 — Bear Rebalance & Threat Recovery

Pinned WoWSims master on build **1.60.1.71309** simulates the announced Druid tuning. Public December 5 combat logs support the direct Lacerate damage and the four threat coefficients for the tested ranks. Blizzard’s December 4 announcement and hotfix history do not establish the full regional rollout or verify every talent rank. State A preserves Mission 006. B uses upstream with the current values. The announced scenario C resolves to B. Diagnostic reversions are counterfactual. [Patch evidence](PATCH_IMPACT_REPORT.md)

## Before and after

{chr(10).join(table)}

All rows above are matched 20,000-iteration runs. Configuration is level-60 Night Elf, original Feralheart gear and Bear APL. Incoming damage and healer assumptions vary by row. Raid main tank uses one level-63 Demon, a 2,601 base melee roll every 2 s and 650 modeled HPS with 2 s cadence. Heavy main tank uses 4,100 damage, a 2.4 s swing and 650 HPS with 3 s cadence. The dungeon pack is three level-61 Humanoids at 1,100 base swing damage every 2 s and 650 HPS at 2.5 s cadence. Inactive off-tank is assigned no enemies. [All gear and encounter comparisons](bear-before-after.csv)

The raid reference rose from {pmt['old_dps']:.1f} to {pmt['new_dps']:.1f} DPS while losing {abs(pmt['threat_mean']):.1f} TPS ({pmt['threat_mean']/pmt['old_threat']:.1%}). Sheet Armor rose from {float(pm['old_armor']):,.1f} to {float(pm['new_armor']):,.1f}, and landed physical EHP from {float(pm['old_landed_physical_ehp']):,.0f} to {float(pm['new_landed_physical_ehp']):,.0f}. EHP excludes avoidance and healing. Damage spikes, death intervals, healing settings and individual enemy threat are archived. [Character sheets](character-sheets.json) · [Threat breakdown](threat-breakdown.csv)

| Source on raid main tank | Old TPS | Current TPS | Change |
| --- | ---: | ---: | ---: |
{chr(10).join(ability_lines)}

The combined change cannot be obtained by applying one nerf percentage to aggregate threat. Lacerate uses the number of stacks after the successful application. At zero through five existing stacks, the current direct weapon coefficients are 20%, 40%, 60%, 80%, 100%, 100%, before Rend and Tear and other damage modifiers. Periodic damage has a separate threat multiplier, keeps its three-second tick grid when refreshed and has no direct AP term. Maul and Primal Bite threat-only diagnostic toggles preserve damage samples. Swipe and Demoralizing Roar are unchanged spell controls. [Isolation records](mechanic-isolation.json) · [Upstream mechanic tests](upstream-mechanics-tests.txt)

## Threat recovery and the survival tradeoff

{chr(10).join(options)}

A recovery fraction is the gain over current original divided by the original TPS loss in that context. The candidate column uses DTPS, TMI and observed death point estimates no worse than historical original. Survival noninferiority was outside this test. The machine-readable output includes separate paired intervals for DTPS and TMI, along with Wilson death bounds for each arm. Exact gear, talents, APL and healer model follow each run reference. [Recovery stages and intervals](threat-recovery.json) · [Threat/survival frontiers](bear-gear-pareto.json)

- **Raid main tank.** Keep the Feralheart baseline and Primal Bite priority under the tested survival limits. The offensive gear and Blood Frenzy variant recovered 177.1 TPS, while raising DTPS by 130.8 relative to current original.
- **Heavy physical damage.** The Vigilance Charm and Adaptive Combat Assistant pair with the Maul-20 policy recovered 50.6 TPS, about 11% of the loss. This held DTPS and TMI below the historical reference in the tested healer model. The outright threat winner showed 7.5% simulated death probability.
- **Three-target dungeons.** Feralheart with the five-point Rend and Tear to Natural Reaction swap plus Swipe-first recovered 143.1 TPS, about 38% of the loss, with DTPS at 471.5 versus the historical 543.8. The policy keeps Demoralizing Roar ahead of Swipe. Snap-pull puts Swipe ahead of the debuff and raised DTPS in the APL-only holdout.
- **Dungeon single target.** A 40-rage Maul threshold recovered 58.3 TPS, about 19% of the loss, under the historical survival point estimates. In the explicitly rage-starved raid model, a 60-rage Maul threshold recovered 256.0 TPS but slightly exceeded historical DTPS. It is a threat option when the healer can handle that trade.
- **Inactive off-tank.** Offensive gear plus the screened Blood Frenzy variant and no Maul exceeded the old inactive threat value. The encounter assigns no enemies to the player. Keep a separate pickup setup when taking physical damage.
- The apparent gain at the three-second dungeon boundary is an engine event-order confounder. Primal Bite averaged {next(x['casts'] for x in a['actions'] if json.loads(x['action']).get('spellId')==1238070 and x['target']==0):.3f} casts on A and {next(x['casts'] for x in b['actions'] if json.loads(x['action']).get('spellId')==1238070 and x['target']==0):.3f} on B. The B engine with historical rules also includes the cast and reaches {i['threat']:.1f} TPS. Short horizons are standalone replays ending at the declared time, so boundary behavior can affect their results. [Diagnostic runs](diagnostic-runs.json)
- In the raid isolation series, applying the Natural Reaction dodge increment at the tested 3/5 build moved DTPS by {orage['dtps']['mean']:+.1f} ± {orage['dtps']['ci95_half']:.1f} and TPS by {orage['threat']['mean']:+.1f} ± {orage['threat']['ci95_half']:.1f}. The proc pays rage for dodging, but the prevented hit would have paid rage too. A max-rank Natural Reaction trade often also gives up Rend and Tear. Use the Pareto rows to see that cost rather than assigning a single talent score. [Talent candidates](bear-talent-ranking.csv) · [Raw rage by source](rage-economy.csv)

## Idols and gearing

| Context | Item ID | Acquisition | TPS | Paired delta vs optimized empty | DTPS delta |
| --- | ---: | --- | ---: | ---: | ---: |
{chr(10).join(rel_lines)}

23198 is Idol of Brutality, 272428 Enraged Idol, 279251 Idol of the Ursine Twins, 263435 Mark of Urs’endris and 263411 Idol of Shifting Tides. The published holdouts optimize within the tested policy subset for each idol. Ursine Twins stays in the raid-material pool. Mark of Urs’endris and Idol of Shifting Tides remain acquisition-unresolved. Leatherworking + Enchanting stays the planning assumption. Weapon rows compare Bonecrusher and Unyielding Maul enchant alternatives without proposing a profession change. [Relic ranking](bear-relic-ranking.csv) · [Ring, trinket, weapon and enchant screens](bear-gear-pareto.json) · [Local stat sensitivities](updated-stat-weights.json)

## Cat, crossover and Tier

{chr(10).join(catrows)}

These Cat changes fall within the specified ±0.5% DPS equivalence band on the tested references. No new Cat build ordering is implied. [Cat regression](cat-regression.json)

| 15-second pickup profile, already in Bear | Current TPS | Current DTPS | Observed death | Wilson 95% upper bound |
| --- | ---: | ---: | ---: | ---: |
{chr(10).join(crossover)}

Cat talents with Bear gear improve emergency physical durability versus Cat gear in this scenario, while full Bear talents and gear sustain more threat. The encounter starts with the tank already in Bear. Recovery of an active secondary target, form transition, lead over another player, and healer reaction are not modeled. Preserve separate Cat and Bear builds at 60. [All crossover runs](cross-spec-tanking.json) · [Leveling impact](leveling-impact.md)

Current upstream implements Grovekeeper Rage 3-piece and 5-piece modifiers. The 320-second test shows Challenging Roar casts change from {tier['challenging_roar_cooldown_probe'][0]['mean_casts']:.0f} to {tier['challenging_roar_cooldown_probe'][1]['mean_casts']:.0f} with 3-piece. There is no validated competing-threat model for Roar’s taunt, nor a legal 5-piece kit in the pinned DB to test Barkskin uptime. The 2/3/4-piece runs are labeled raid-material research. No raid BiS is inferred. [Tier interactions and blockers](tier-interactions.json)

## Validation and remaining work

- **{index['total_iterations']:,} iterations across {index['unique_runs']:,} distinct archived requests.** Seed 707101 for screening, 707203 for targeted diagnostics, and 707302 for matched finalist runs. The budget exceeded the initial target to independently test short-window engine differences and maintain separate 20,000-iteration baselines, candidate categories, crossovers and relics.
- Paired intervals use per-iteration differences under common seeds. Changes in APL and engine can alter event streams. Holdout intervals are nominal and do not adjust for multiple comparisons. Treat close rankings and factorial screen results as leads.
- Explicit rage-starvation time, modeled aggro loss, live gear acquisition for unresolved items, broad live rank confirmation and Tier 5-piece outcomes remain unavailable. Raw rage gain/spend/waste and cast counts are retained as observable proxies. No first-hand live client test was performed.
- Targeted legal swaps and gear candidates reuse Missions 005–006. Search coverage is limited to the tested shortlist. Gear swaps reuse validated source pairs. Profession switching was outside the tested scenarios.
- Run envelopes keep complete requests, CLI responses and seed notices. The FCC delta is versioned, approval-gated and independent of production. [Run index](RUN_INDEX.json) · [Tests](TEST_REPORT.md) · [FCC research delta](FCC_RESEARCH_DELTA.json)
"""
    write('MISSION_007_REPORT.md',report)
    write('SYNERGY_DISCOVERIES.md',f"""# Synergy discoveries

1. **Rage-conserving policies matter more in low-incoming-damage Bear.** Independent off-tank baseline dropped to {recovery['ot-idle']['comparison']['new_threat']:.1f} TPS. Its best confirmed tested candidate reached {selected['ot-idle']['best']['threat']:.1f} TPS. Under zero incoming damage this result speaks to resource economy and threat. [Matched stages](threat-recovery.json)
2. **Lacerate is more damage and less threat.** It can double direct damage at the same stack count and still generate about 10% less direct threat per identical attack, since `2 × 1.5 / (10/3) = 0.9`. The current periodic threat falls independently. [Mechanic isolation](mechanic-isolation.json)
3. **Avoidance does not pay for itself through rage in every encounter.** The 3/5 Natural Reaction dodge increment decreases raid DTPS in the isolation profile and also modestly lowers TPS. Screened interactions with Crit, Expertise, weapon DPS and Maul are archived with paired factorial intervals. [Factorial data](factorial-discoveries.json)
4. **The three-second pack reversal is not a buff to opening threat.** Counterfactual replay on current core retained the added Primal Bite at the horizon. Read it as an engine comparability issue. [Opening diagnostics](diagnostic-runs.json)
5. **Early Swipe and immediate damage suppression can compete.** A snap opener may delay Demoralizing Roar. Retain the lower DTPS/TMI points separately and use threat per target before judging pack coverage. [Threat breakdown](threat-breakdown.csv) · [Pareto fronts](bear-gear-pareto.json)
""")
    invalidations=[
        ('M005–006 sustained Bear threat values','SUPERSEDED','Replace numerical Bear TPS only within explicitly rerun contexts.'),
        ('M005–006 universal Bear APL default','CHANGED','Use contextual candidate results for pack and rage-starved play.'),
        ('M005–006 tested Cat single-target references','STILL_VALID','Three paired regressions meet the declared DPS band.'),
        ('Mission 003 mixed leveling path','STILL_VALID','Keep the no-respec leveling plan; available evidence is mechanical.'),
        ('Grovekeeper Rage 5-piece Barkskin ranking','BLOCKED','Pinned DB contains four gear pieces.'),
        ('Natural Reaction and Thick Hide exact live rank effects','REQUIRES_LIVE_VERIFICATION','Pinned spell data and official announcement are consistent with modeled current effects; live rank observations are incomplete.'),
        ('Historical-stats-only isolation switches','PREVIEW_ONLY','Counterfactual one-property changes. Excluded from current recommendations.'),
        ('Idol of the Ursine Twins pre-raid acquisition','BLOCKED','Raid-material pool.'),
        ('Mark of Urs’endris and Idol of Shifting Tides acquisition','REQUIRES_LIVE_VERIFICATION','No confirmed purchase/loot route in this study.'),
    ]
    dump('RESEARCH_INVALIDATION.json',{'schema_version':1,'old_engine':OLD,'new_engine':NEW,
          'findings':[{'finding':key,'status':s,'action':note} for key,s,note in invalidations]})
    rec=[]
    def record(id,status,display,source,run_ids=(),confidence='simulation context only'):
        rec.append({'id':id,'status':status,'display':display,'artifact':source,'run_ids':list(run_ids),'confidence':confidence})
    record('bear-raid-patch','CHANGED',f"Matched Feralheart raid control lost {abs(pmt['threat_mean']):.0f} TPS. Physical DTPS fell by {abs(pmt['dtps_mean']):.1f}.",
           'bear-before-after.csv',[pmt['old_run'],pmt['new_run']])
    for c in ('raid-mt','heavy-mt','ot-idle','rage-starved','dungeon-pack'):
        s=selected[c]['old_limit_candidate'] or selected[c]['best']; current=recovery[c]['comparison']
        record('bear-policy-'+c,'CHANGED',f"{s['case'].split('/')[1]} reached {s['threat']:.0f} TPS and {s['dtps']:.0f} DTPS in the tested {c} model.",
               'threat-recovery.json',[current['new_run'],s['run']])
    record('bear-talents','CHANGED','Natural Reaction adds avoidance with encounter-dependent rage and threat costs. Compare legal swaps and the separate survival frontier.', 'bear-talent-ranking.csv')
    record('bear-idols','CHANGED','Use separate relic rankings for raid and dungeon and keep raid-material and acquisition-unresolved items out of pre-raid recommendations.', 'bear-relic-ranking.csv')
    record('stat-sensitivities','PREVIEW_ONLY','Finite differences are local to the Feralheart baseline and screened at 1,000 iterations.', 'updated-stat-weights.json')
    record('cat-main','STILL_VALID','Three Cat references stayed within the predeclared ±0.5% DPS band. Keep a separate Bear build.', 'cat-regression.json',
           [r['new_run'] for r in cat.values()])
    record('emergency-tanking','CHANGED','Bear gear reduces physical damage in the tested Cat-talents pickup. Live form handoff and external threat require separate verification.',
           'cross-spec-tanking.json',[r['new_run'] for k,r in cross.items() if '/ot-active/' in k])
    record('tier-barkskin','BLOCKED','Grovekeeper Rage 5-piece exists in engine code but the catalog contains four pieces.', 'tier-interactions.json')
    dump('FCC_RESEARCH_DELTA.json',{'schema_version':1,'research_version':'mission-007.1','game_patch':'1.60.1',
          'spell_build':'1.60.1.71309','engine_commit':NEW,'previous_research':'mission-006','activate_automatically':False,
          'region_wide_rollout_confirmed':False,'recommendations':rec})

if __name__=='__main__':
    main()
