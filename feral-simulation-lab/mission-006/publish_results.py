"""Combine existing trials into role dossiers and paired interaction estimates."""
from pathlib import Path
import tempfile
import subprocess
import os
import statistics
import json
from common import HERE, LAB, SOURCE, REV, engine, bear
from relic_lab import ci
from profession import write

def series(row,m):
    return bear.measurements(bear.read(row['run']),m)

def interaction(rows,metric):
    draws=[a-b-c+d for a,b,c,d in zip(*(series(r,metric) for r in rows),strict=True)]
    return dict(delta=statistics.mean(draws),ci95_half=ci(draws),metric=metric,
                runs=[r['run'] for r in rows],iterations=rows[0]['iterations'],seed=rows[0]['seed'])

def bear_sheets(rows):
    env={**os.environ,'GOCACHE':str(LAB/'.engine/cache'),'GOMODCACHE':str(LAB/'.engine/modules'),
         'GOTOOLCHAIN':'local','GOMAXPROCS':'1','GOAMD64':'v2','CGO_ENABLED':'0'}
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'sheets.json'
        requests = {}
        for r in rows:
            req = bear.read(r['run'])['request']
            p = engine.only_player(req['raid'])
            for item in p.get('database', {}).get('items', []):
                for key in ('icon','quality','phase','reqLvl','sources','factionRestriction','randomSuffixOptions','uniqueEquipped','ilvl'):
                    item.pop(key, None)
            requests[r['run']] = req
        f.write_bytes(engine.bytes_json(requests))
        return json.loads(subprocess.check_output([LAB/'.engine/go/bin/go','run','-mod=readonly','-tags=with_db',
              LAB/'mission-003/bear_sheet.go',f],cwd=SOURCE,env=env))

def summarize():
    rows=engine.load(HERE/'relic-results.json')
    hold=[r for r in rows if r['stage']=='holdout']
    b=[r for r in hold if r['role']=='bear']
    sheets=bear_sheets(b)
    for r in b:
        r['character_sheet']=sheets[r['run']]
        r['death_ci95']=bear.wilson(r['death_probability'],r['iterations'])
    def full(r):
        return {**r,'request':bear.read(r['run'])['request']}
    def best_by_context(base):
        return {ctx:[full(r) for r in base if r['context']==ctx] for ctx in sorted({r['context'] for r in base})}
    write('updated-cat-profiles',dict(status='measured',role='cat',profiles=best_by_context([r for r in hold if r['role']=='cat']),
        provenance='M006 relic co-optimization with M005 gear families. Independent holdout after screening; fixed explored APL menu.'))
    write('updated-bear-profiles',dict(status='measured',role='bear',profiles=best_by_context(b),
        pareto={ctx:[r['run'] for r in b if r['context']==ctx and not any(
          q['context']==ctx and q['threat']>=r['threat'] and q['dtps']<=r['dtps'] and q['death_probability']<=r['death_probability'] and
          (q['threat']>r['threat'] or q['dtps']<r['dtps'] or q['death_probability']<r['death_probability']) for q in b)] for ctx in sorted({r['context'] for r in b})},
        provenance='Simulated physical profiles. Armor EHP excludes avoidance and healing.'))
    def find(context,policy,item,variant,stage):
        return next(r for r in rows if (r['context'],r['apl'],r['item_id'],r['variant'],r['stage'])==(context,policy,item,variant,stage))
    synergies=[]
    for role,ctx,policy,ids,variants in (
      ('cat','raid-rear-180','bleed-pool',(220606,22397,272427),('no-four','hit-shifter','crit','weapon','expertise')),
      ('bear','raid-mt','enrage',(23198,272428,279251),('mixed','reaction'))):
        for item in ids:
            for variant in variants:
                chosen=[(item,variant),(0,variant),(item,'base'),(0,'base')]
                for stage in ('screen','holdout'):
                    try:sel=[find(ctx,policy,i,v,stage) for i,v in chosen]
                    except StopIteration:continue
                    synergies.append(dict(role=role,context=ctx,item_id=item,variant=variant,stage=stage,
                       definition='(idol−empty in variant) − (idol−empty in base); no-four also swaps neck, hit-shifter changes talent and adds Hit',
                       **interaction(sel,'dps' if role=='cat' else 'threat')))
    write('relic-talent-gear-synergies',dict(rows=synergies,screen_only='Nominal CIs; prioritization only where separate holdout pending.'))
    estimates=[]
    for v,step,unit in [('crit',56,'Crit Rating'),('weapon',12,'Weapon DPS'),('expertise',40,'Expertise Rating')]:
        for i in [0,220606,22397,272427]:
            rs=[find('raid-rear-180','bleed-pool',i,x,'screen') for x in (v,'base')]
            deltas=[a-b for a,b in zip(series(rs[0],'dps'),series(rs[1],'dps'),strict=True)]
            estimates.append(dict(relic=i,change=step,unit=unit,average_slope_dps_per_unit=statistics.mean(deltas)/step,
              ci95_half=ci(deltas)/step,runs=[r['run'] for r in rs],n=1000))
    write('updated-stat-weights',dict(status='screen_only_finite_step_sensitivity',not_local_derivatives=True,rows=estimates))
    isolated=HERE/'isolated-feralheart.json'
    set_test=(dict(name='Dream × Feralheart 4p',status='isolated_set_threshold',file=isolated.name,
                   contrast=engine.load(isolated)['contrast']) if isolated.exists() else
              dict(name='Dream × Feralheart 4p',status='measured_cross_context',
                   runs=[r for r in synergies if r['item_id']==220606 and r['variant']=='no-four']))
    write('tier-relic-synergies',dict(legality='At most one Artisan tier piece per character; verified mixing trials in mixed-set-ranking.json',
        tests=[dict(name='Howling × Grovekeeper Ferocity 5p',status='blocked_gear_availability',conditional_cooldown_seconds=6.5),
               set_test,
               dict(name='Ursine Twins × Rage tier threshold',status='blocked_mechanic_and_availability'),
               dict(name='Grovekeeper Rage Barkskin 5p',status='analytic_bound_only',base_cooldown_s=60,hotfix_cooldown_s=40,cast_duration_s=15,
                    maximum_continuous_uptime_no_delays=[.25,.375],caveat='Upper bound in long encounter. Burst requires spell alignment; fixed APL health gates and lethal hits lower uptime.'),
               dict(name='Grovekeeper Rage Challenging Roar 3p',status='analytic_bound_only',base_cooldown_s=600,hotfix_cooldown_s=300,
                    caveat='Single short pull has one use either way; benefit on recurring add waves when another use at 300–599 s is actionable. Taunt immunity and raid assignments matter.')]))
if __name__=='__main__':summarize()
