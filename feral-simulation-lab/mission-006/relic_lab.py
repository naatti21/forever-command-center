"""Screen each idol and retune role policies before a separate seeded holdout."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from functools import lru_cache
import argparse
import csv
import hashlib
import math
import statistics
import time
from common import HERE, LAB, engine, cat, bear
from rotations import spell
from study import bonus
from talents import TREE

ITEMS = {'cat': (0,220606,22397,272427,263411,249396), 'bear': (0,23198,272428,279251,263411,263435,249396)}
CONTEXTS = {'cat': ('raid-rear-180','raid-front-180','raid-movement-180','raid-burst-15','dungeon-single-60','dungeon-three-30'),
            'bear':('raid-mt','ot-idle','ot-active','dungeon-pack','heavy-mt')}
STAGES = {'screen': (1000,620061), 'holdout': (20000,620062)}
RANGED = 16
APLS = {'cat': ('adaptive','bleed-pool','bite-cycle','claw','multidot'), 'bear': ('lacerate','maul','swipe','enrage')}
CAT_CAP = cat.BUILDS['capped']
TAKEN = {272427,272428,22397,220606,23198,279251}

@lru_cache(maxsize=1)
def db():
    paths=['assets/database/leftover_db.json','assets/database/db.json']
    return {i['id']:i for p in paths for i in engine.load(engine.SOURCE/p)['items']}

def prepare(role, context, item, policy, variant, stage):
    n, seed=STAGES[stage]
    if role=='cat':
        family='optional' if variant!='no-four' else 'nodmf'
        build=CAT_CAP if variant=='hit-shifter' else cat.BASE
        req=cat.make_request(cat.Candidate(family,build,policy),context,seed,n)
        p=engine.only_player(req['raid'])
        if variant in ('no-four','no-four-isolated'):
            p['equipment']['items'][5]={'id':12966,'enchant':7656}
        if variant=='hit-shifter': bonus(req,'hit',90)
        if variant=='crit': bonus(req,'crit',56)
        if variant=='weapon': bonus(req,'weapon-dps',12)
        if variant=='expertise': bonus(req,'expertise',40)
    else:
        config=bear.Config(gear='mixed' if variant=='mixed' else 'feralheart',
                           build=bear.REACTION if variant=='reaction' else bear.BASE,
                           apl='lacerate' if policy=='enrage' else policy)
        req=bear.payload(config,context,'screen')
        p=engine.only_player(req['raid'])
        if policy=='enrage':
            rows=p['rotation']['priorityList']
            index=next(i for i,row in enumerate(rows) if 'Primal Bite before' in row.get('notes',''))
            rows.insert(index,{'notes':'Enrage whenever available in melee','action':{'castSpell':{'spellId':{'spellId':5229}}}})
    p['equipment']['items'][RANGED]={'id':item} if item else {}
    if item and db()[item]['id'] not in {i['id'] for i in MAIN_RELICS}:
        req['simOptions'].update(saveAllValues=True)
        p['database']={'items':[db()[item]]}
    req['simOptions'].update(iterations=n,randomSeed=str(seed),saveAllValues=True,isTest=True)
    assert TREE.legal(TREE.decode(p['talentsString']),full=True)
    return req

MAIN_RELICS=[i for i in engine.load(engine.SOURCE/'assets/database/db.json')['items'] if i.get('rangedWeaponType')==6]

def input_id(req):
    return hashlib.sha256(engine.LOCK['engine_commit'].encode()+b'\0'+engine.bytes_json(req)).hexdigest()

def run(key):
    req=prepare(*key)
    ident=input_id(req)
    path=bear.RUNS/(ident+'.json.gz')
    if not path.exists():
        bear.archive(path,req)
    return dict(case=key,run=ident)

def rows_for(keys):
    with ThreadPoolExecutor(2) as pool:
        for i,r in enumerate(pool.map(run,dict.fromkeys(keys)),1):
            if i%20==0:print(f'{i}/{len(keys)} · {keys[0][-1]}',flush=True)
            yield r

def ci(values):
    return 1.96*statistics.stdev(values)/math.sqrt(len(values))

def stats(r):
    role,ctx,item,policy,variant,stage=r['case']
    rec=bear.read(r['run'])
    req=rec['request']
    u=engine.only_player(rec['result']['raidMetrics'])
    row=dict(role=role,context=ctx,item_id=item,item=db()[item]['name'] if item else 'Empty',apl=policy,variant=variant,stage=stage,
             seed=req['simOptions']['randomSeed'],iterations=req['simOptions']['iterations'],run=r['run'],
             death_probability=u['chanceOfDeath'],engine=engine.LOCK['engine_commit'])
    for k in ('dps','threat','dtps','tmi'):
        samples=bear.measurements(rec,k)
        row[k]=statistics.mean(samples)
        row[k+'_ci95_half']=ci(samples)
    resources={}
    for m in u['resources']:
        k=m['type']; v=resources.setdefault(k,dict(gained=0,spent=0,wasted=0))
        v['gained']+=max(0,m['actualGain'])/row['iterations']
        v['spent']+=max(0,-m['actualGain'])/row['iterations']
        v['wasted']+=max(0,m['gain']-m['actualGain'])/row['iterations']
    row['resource_stats']=resources
    row['casts']={str(a['id']):sum(t['casts'] for t in a['targets'])/row['iterations'] for a in u['actions'] if a['id'].get('spellId')}
    row['auras']=u['auras']
    row['target_auras']=[t.get('auras',[]) for t in rec['result']['encounterMetrics']['targets']]
    return row

def select(key, rs):
    role,ctx,item=key
    score='dps' if role=='cat' else 'threat'
    return max(rs,key=lambda r:r[score])['apl']

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--screen-only',action='store_true')
    args=parser.parse_args()
    engine.verify()
    assert engine.load(HERE/'ENGINE_VALIDATION.json')['status']=='pass'
    bear.RUNS.mkdir(exist_ok=True)
    keys=[]
    for role, contexts in CONTEXTS.items():
        for ctx in contexts:
            for item in ITEMS[role]:
                policies=(('adaptive','bleed-pool','bite-cycle') if ctx in ('raid-rear-180','raid-burst-15') else
                          ('claw','bite-cycle') if 'front' in ctx else ('adaptive','multidot') if 'three' in ctx else ('adaptive','bleed-pool')) if role=='cat' else (
                          ('lacerate','enrage','swipe') if ctx in ('raid-mt','dungeon-pack') else ('lacerate','enrage'))
                keys += [(role,ctx,item,p,'base','screen') for p in policies]
    factor=[
        ('cat','raid-rear-180',i,'bleed-pool',v)
        for i in (0,220606,22397,272427) for v in ('base','no-four','hit-shifter','crit','weapon','expertise')
    ]+[
        ('bear','raid-mt',i,'enrage',v) for i in (0,23198,272428,279251) for v in ('base','mixed','reaction')
    ]
    keys += [(*k,'screen') for k in factor]
    records=list(rows_for(keys))
    rows=[stats(r) for r in records]
    engine.write(HERE/'relic-screen.json',rows)
    if args.screen_only:return
    finals=[]
    for role,ctx in [('cat','raid-rear-180'),('cat','raid-front-180'),('cat','raid-burst-15'),('bear','raid-mt'),('bear','dungeon-pack'),('bear','ot-idle')]:
        rr=[r for r in rows if r['context']==ctx and r['variant']=='base']
        if ctx in ('raid-rear-180','raid-mt'):
            ids=ITEMS[role]
        else:
            decisive='dps' if role=='cat' else 'threat'
            ids=list(dict.fromkeys([0,*[r['item_id'] for r in sorted(rr,key=lambda r:-r[decisive]) if r['item_id']]]))[:3]
        for i in ids:
            finals.append((role,ctx,i,select((role,ctx,i),[r for r in rr if r['item_id']==i]),'base','holdout'))
    interactions=[k for k in factor if k[0]=='cat' and k[2] in (0,220606) and k[4] in ('base','no-four')
                  or k[0]=='bear' and k[2] in (0,279251) and k[4] in ('base','reaction')]
    records+=list(rows_for(finals+[(*k,'holdout') for k in interactions]))
    rows.extend(stats(r) for r in records if r['case'][-1]=='holdout')
    engine.write(HERE/'relic-results.json',rows)
    for role in ITEMS:
        chosen=[r for r in rows if r['role']==role and r['variant']=='base']
        for r in chosen:
            controls=[t for t in chosen if t['context']==r['context'] and t['stage']==r['stage'] and t['item_id']==0]
            m='dps' if role=='cat' else 'threat'
            ctrl=max(controls,key=lambda t:t[m])
            deltas=[a-b for a,b in zip(bear.measurements(bear.read(r['run']),m),bear.measurements(bear.read(ctrl['run']),m),strict=True)]
            r.update(reference=ctrl['run'],delta=statistics.mean(deltas),delta_ci95_half=ci(deltas))
        fields=[k for k in chosen[0] if k not in ('resource_stats','casts','auras','target_auras')]
        with (HERE/f'{role}-relic-ranking.csv').open('w',newline='') as f:
            writer=csv.DictWriter(f,fields,extrasaction='ignore')
            writer.writeheader()
            writer.writerows(sorted(chosen,key=lambda r:(r['context'],r['stage'],-r['dps' if role=='cat' else 'threat'])))

if __name__=='__main__':main()
