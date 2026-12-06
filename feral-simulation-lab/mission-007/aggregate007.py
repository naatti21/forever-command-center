"""Generate versioned result tables from completed, archived simulation runs."""
from pathlib import Path
import math
import os
import subprocess
import tempfile
from mission007 import (HERE, LAB, BUILDS, STAT_STEPS, HOLDOUT, SCREEN, player, metrics, dump,
                 load, engine, paired, mean_ci, request, run, sample, csv_out, pareto)
import json

def get(name):
    return engine.load(HERE / (name+'.json'))

def case_index(rows):
    return {r['case']:r for r in rows}

def small(row):
    return {k:v for k,v in row.items() if k not in ('actions','rage_actions')}

def delta(a,b):
    return paired(a['run'],b['run'])

def sheet(rows):
    env={**os.environ,'GOCACHE':str(LAB/'.engine/cache'),'GOMODCACHE':str(LAB/'.engine/modules'),
         'GOTOOLCHAIN':'local','GOMAXPROCS':'1','GOAMD64':'v2','CGO_ENABLED':'0'}
    seen={}
    for state,tree in [('A','mission-006'),('B','mission-007-upstream')]:
        requests={}
        for row in rows:
            if row['state']!=state or row['run'] in requests:
                continue
            import copy
            req=copy.deepcopy(load(row['run'])['request'])
            for item in player(req).get('database', {}).get('items', []):
                for key in ('icon','quality','phase','reqLvl','sources','factionRestriction','randomSuffixOptions',
                            'uniqueEquipped','ilvl','requiredProfession','professionSkill','bindType'):
                    item.pop(key, None)
            requests[row['run']]=req
        if not requests:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            inp=Path(tmp)/'sheets.json'
            inp.write_bytes(engine.bytes_json(requests))
            out=subprocess.check_output([LAB/'.engine/go/bin/go','run','-mod=readonly','-tags=with_db',
                    HERE/'bear_sheet.go',inp],cwd=LAB/'.engine'/tree,env=env)
        seen.update(json.loads(out))
    return seen

def combined(pair):
    old,new=pair
    p=delta(old,new)
    return {'old_run':old['run'],'new_run':new['run'],'iterations':new['iterations'],'seed':new['seed'],
            **{f'{side}_{k}':r[k] for side,r in [('old',old),('new',new)] for k in (
                'dps','threat','dtps','tmi','death','rage_gained','rage_spent','rage_waste','dodge_rate','largest_white_hit')},
            **{f'{side}_death_ci95_{boundary}':r['death_ci95'][i] for side,r in [('old',old),('new',new)]
               for i,boundary in enumerate(('low','high'))},
            **{f'{k}_{which}':v[which] for k,v in p.items() for which in ('mean','ci95_half')}}

def pairs(rows):
    index=case_index(rows)
    return {k[:-2]:[v,index[k[:-1]+'B']] for k,v in index.items() if k.endswith('/A')}

def attach_config(row):
    req=load(row['run'])['request']
    return {**small(row),'equipment':player(req)['equipment'],'talents':player(req)['talentsString'],
            'healing_model':player(req).get('healingModel'),'encounter':req['encounter']}

def factorial(rows, keys):
    picks=[rows[k] for k in keys]
    return {k:mean_ci([a-b-c+d for a,b,c,d in zip(*(sample(r['run'],k) for r in picks),strict=True)])
            for k in ('threat','dtps','dps','tmi')} | {'runs':[r['run'] for r in picks]}

def main():
    benchmark=get('benchmark-runs')
    core=pairs(benchmark)
    optimize=get('optimization-screen')
    gear=get('gear-relic-screen')
    holds=get('optimization-holdouts')
    extra=get('additional-runs')
    tier=get('tier-runs')
    diag=get('diagnostic-runs')
    roar=get('tier-cooldown-probe')
    sheets=sheet(benchmark+holds+tier)
    dump('character-sheets.json',sheets)
    before=[]
    for name,pair in core.items():
        row={'case':name,**combined(pair)}
        original=load(pair[0]['run'])['request']
        assert load(pair[1]['run'])['request']==original
        row.update(target_count=len(original['encounter']['targets']),duration_seconds=original['encounter']['duration'],
                   healer_hps=player(original)['healingModel'].get('hps',0),
                   heal_cadence_seconds=player(original)['healingModel'].get('cadenceSeconds',0))
        for side,r in zip(('old','new'),pair):
            row.update({f'{side}_{k}':v for k,v in sheets[r['run']].items()})
            if '/opening-' in name:
                row[f'{side}_threat_over_window']=r['threat']*r['duration']
        if '/opening-' in name:
            row['delta_window_threat_ci95_half']=row['threat_ci95_half']*pair[1]['duration']
        before.append(row)
    csv_out('bear-before-after.csv',before)
    iso=get('mechanic-isolation')['rows']
    breakdown=[]
    resources=[]
    for r in benchmark+holds+iso:
        for a in r['actions']:
            breakdown.append({'case':r['case'],'run':r['run'],'engine_state':r['state'],'iterations':r['iterations'],
                              'duration':r['duration'],**a})
        for a in r['rage_actions']:
            resources.append({'case':r['case'],'run':r['run'],'engine_state':r['state'],'iterations':r['iterations'],
                              'duration':r['duration'],'action':json.dumps(a['id'],sort_keys=True),
                              'events_per_fight':a['events']/r['iterations'],'actual_rage_per_fight':a['per_fight'],
                              'uncapped_gain_per_fight':a['gain']/r['iterations'],
                              'raw_gain_minus_actual_per_fight':(a['gain']-a['actualGain'])/r['iterations'],
                              'rage_starvation_time':None})
    csv_out('threat-breakdown.csv',breakdown)
    csv_out('rage-economy.csv',resources)
    index=case_index(optimize)
    apl=[]
    talents=[]
    for r in optimize:
        context,kind,name=r['case'].split('/')
        baseline=index[f'{context}/apl/prior']
        change=delta(baseline,r)
        row={'context':context,'candidate':name,'stage':'screen',**small(r),
             'control_run':baseline['run'],'delta_tps':change['threat']['mean'],'paired_tps_ci95_half':change['threat']['ci95_half']}
        if kind=='talent':
            talents.append({**row,'talents':BUILDS[name]})
        else:
            apl.append(row)
    csv_out('bear-talent-ranking.csv',sorted(talents,key=lambda r:(r['context'],-r['threat'])))
    dump('bear-apl-ranking.json',{'schema_version':1,'screen':sorted(apl,key=lambda r:(r['context'],-r['threat'])),
          'holdout':[attach_config(r) for r in holds if '/apl-only/' in r['case']],
          'policy_source':'mission007.py', 'opener_note':'3/5/10/15-second scenario replays; independently truncated contexts, no competing raid threat.'})
    holdindex=case_index(holds)
    relics=[]
    acquisitions={0:'Empty',23198:'Pre-Raid: dungeon',272428:'Pre-Raid: vendor',279251:'Raid-material pool',
                  263435:'Unresolved acquisition',263411:'Unresolved acquisition'}
    for r in gear+holds:
        if '/relic/' in r['case']:
            context,_,id,apl_name=r['case'].split('/')
            stage='screen'
            base=next(q for q in gear if q['case']==f'{context}/relic/0/{apl_name}')
        elif '/relic-' in r['case']:
            context, name, stage=r['case'].split('/')
            id=name.removeprefix('relic-')
            base=holdindex[f'{context}/relic-0/holdout']
            apl_name='optimized per relic'
        else:
            continue
        d=delta(base,r)
        relics.append({'context':context,'item_id':int(id),'apl':apl_name,'stage':stage,
                       'acquisition':acquisitions[int(id)],**small(r),'control_run':base['run'],
                       'paired_tps_delta':d['threat']['mean'],'paired_ci95_half_tps':d['threat']['ci95_half'],
                       'paired_dtps_delta':d['dtps']['mean'],'paired_ci95_half_dtps':d['dtps']['ci95_half']})
    csv_out('bear-relic-ranking.csv',sorted(relics,key=lambda r:(r['context'],r['stage'],-r['threat'])))
    baselines=case_index(benchmark)
    recovery={}
    front={}
    for ctx in sorted({r['case'].split('/')[0] for r in holds}):
        rr=[r for r in holds if r['case'].startswith(ctx+'/') and '/relic-' not in r['case']]
        old=baselines.get(f'{ctx}/feralheart/holdout/A')
        new=baselines.get(f'{ctx}/feralheart/holdout/B')
        if not old:
            # Off-tank pickup and larger-pack holds use matched old/new references on the same independent seed.
            req=request(ctx,stage=HOLDOUT)
            old,new=[{'case':f'{ctx}/baseline/holdout/{s}',**metrics(run(req,s))} for s in ('A','B')]
        reference_loss=delta(old,new)['threat']
        stages={}
        for r in rr:
            improvement=delta(new,r)
            direct=delta(old,r)
            stages[r['case'].split('/')[1]]={
                **attach_config(r),'paired_improvement_over_new_baseline':improvement,
                'paired_change_vs_old_baseline':direct,
                'point_estimate_fraction_of_threat_loss_recovered': improvement['threat']['mean']/-reference_loss['mean'] if reference_loss['mean']<0 else None,
                'point_estimates_no_worse_than_old_baseline_dtps_tmi_death':
                    r['death']<=old['death'] and direct['dtps']['mean']<=0 and direct['tmi']['mean']<=0,
                'confirmed_lower_dtps_and_tmi_than_old_baseline':
                    all(direct[k]['mean']+direct[k]['ci95_half']<=0 for k in ('dtps','tmi')),
            }
        recovery[ctx]={'comparison':combined([old,new]),'stages':stages}
        front[ctx]=[attach_config(r) for r in pareto([new,*rr])]
    dump('threat-recovery.json',{'schema_version':1,'confidence':'Nominal paired 95% intervals; death Wilson per arm. Recovery fraction is a descriptive ratio.',
                                 'contexts':recovery})
    dump('bear-gear-pareto.json',{'schema_version':1,'objectives':{'maximize':['threat'],'minimize':['dtps','tmi','death']},
         'method':'Point-estimate frontier of independently replayed shortlist, conditional on encounter and tested equipment; no universal scalar score.',
         'holdout_fronts':front,'gear_pair_and_weapon_screens':[attach_config(r) for r in gear if '/swap/' in r['case']]})
    e=case_index(extra)
    stats=[]
    for c in ('raid-mt','dungeon-pack'):
        base=e[f'factor/{c}/base']
        for k,step in STAT_STEPS.items():
            low,high=[e[f'stat/{c}/{k}/{s}'] for s in (-1,1)]
            d=delta(low,high)
            stats.append({'stat':k,'context':c,'step':step,'units':'native rating, attribute points, or weapon DPS as named',
                          'base_run':base['run'],'low_run':low['run'],'high_run':high['run'],
                          'minus_step_to_base':delta(low,base),'base_to_plus_step':delta(base,high),
                          'slope_per_unit':{k2:{z:v/(2*step) for z,v in vals.items()} for k2,vals in d.items()}})
    dump('updated-stat-weights.json',{'schema_version':1,'status':'SCREEN_ONLY','scope':'central finite differences on Feralheart, prior APL; no normalized gear score','rows':stats})
    dump('cat-regression.json',{'schema_version':1,'dps_relative_equivalence_band_pct':0.5,
          'comparisons':{k:combined(p) for k,p in pairs(extra).items() if k.startswith('cat/')},
          'golden':get('ENGINE_VALIDATION')['pairs']['cat']})
    dump('cross-spec-tanking.json',{'schema_version':1,'cases':{k:combined(p) for k,p in pairs(extra).items() if k.startswith('cross/')},
         'scope':'Tank-from-start fixed role and healing; no modeled mid-fight form handoff or competing threat',
         'caveat':'Cat and Bear remain separate endgame talent builds.'})
    f={}
    for c in ('raid-mt','dungeon-pack','ot-idle'):
        def fac(key,variants):
            f[f'{c}/{key}']=factorial(e,[f'factor/{c}/{v}' for v in variants])
        fac('natural-reaction-rend-and-tear-swap-x-crit',('reaction-crit','reaction','base-crit','base'))
        fac('natural-reaction-rend-and-tear-swap-x-no-maul',('reaction-no-maul','reaction','base-no-maul','base'))
        if c!='ot-idle':
            for key,stat in [('weapon-dps','weapon-dps'),('expertise','expertise')]:
                f[f'{c}/natural-reaction-rend-and-tear-swap-x-{key}']=factorial(e,[
                    f'factor/{c}/reaction-{key}','factor/'+c+'/reaction',f'stat/{c}/{stat}/1',f'factor/{c}/base'])
    dump('factorial-discoveries.json',{'stage':'screen','interactions':f})
    dump('tier-interactions.json',{'schema_version':1,'acquisition_pool':'raid-material horizon only',
        'rows':[{**attach_config(r),'sheet':sheets[r['run']]} for r in tier],
        'challenging_roar_cooldown_probe':[{**small(r),'mean_casts':sum(a['casts'] for a in r['actions'] if json.loads(a['action']).get('spellId')==5209)} for r in roar],
        'blocked':{'grovekeeper_rage_5pc':'Only four item rows available in pinned database.',
                   'challenging_roar':'3pc parsed; encounter cannot validate taunt/aggro against competing raid threat.',
                   'grovekeeper_ferocity':'Shared Cat baseline tested separately; dedicated raid-tier Cat conclusions pending.'},
        'implemented_rage_thresholds':{'2':'7 Defense skill','3':'Challenging Roar cooldown -300 seconds',
                '4':'12 Expertise Rating','5':'Barkskin cooldown -20 seconds (no five-piece in catalog)'}})
    allrows=get('ENGINE_VALIDATION')['golden']+iso+benchmark+optimize+gear+holds+extra+tier+diag+roar
    archive={r['run']:{'iterations':r['iterations'],'seed':r['seed'],'state':r['state']} for r in allrows}
    for path in (HERE/'runs').glob('*.json.gz'):
        if path.name.removesuffix('.json.gz') not in archive:
            uid=path.name.removesuffix('.json.gz')
            raw=load(uid)
            options=raw['request']['simOptions']
            archive[uid]={'iterations':options['iterations'],'seed':options['randomSeed'],'state':raw['state']}
    dump('RUN_INDEX.json',{'schema_version':1,'unique_runs':len(archive),'total_iterations':sum(r['iterations'] for r in archive.values()),
      'stages':{stage:sum(r['iterations']==stage for r in archive.values()) for stage in (1000,5000,20000)},
      'archive_path':'runs/<id>.json.gz','engine_lock':'ENGINE_LOCK.json','runs':archive})

if __name__=='__main__':
    main()
