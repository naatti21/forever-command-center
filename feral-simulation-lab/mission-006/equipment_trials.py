"""Measure personal profession effects and one legal Artisan's Tier piece at a time."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from collections import Counter
import statistics
from common import HERE, LAB, engine, bear
from relic_lab import prepare, input_id, stats, db, ci

ROLES={'cat':('raid-rear-180','bleed-pool',(22397,220606,272427)),
       'bear':('raid-mt','enrage',(23198,272428,279251))}
SLOTS={3:2,7:6,9:8,10:9}
ARTISAN={'cat':(273888,273889,273890,273891),'bear':(273896,273897,273898,273899)}
FLAGS=['base','dream','smith','smith_dream','engineer','engineer_dream','alchemy','alchemy_dream']

def raw_trial(role, relic, policy, variant, stage):
    context=ROLES[role][0]
    req=prepare(role,context,relic,policy,'base',stage)
    p=engine.only_player(req['raid'])
    gear=p['equipment']['items']
    p['profession1']='Leatherworking'
    if 'dream' in str(variant):p['profession2']='Enchanting'
    if 'smith' in str(variant):
        p['profession1']='Blacksmithing'
        gear[14]={'id':250619,'enchant':gear[14].get('enchant',1896)}
    if 'engineer' in str(variant):
        p['profession2' if 'smith' in str(variant) else 'profession1']='Engineering'
        p['consumables']['explosiveId']=10646
        if not any(r['action'].get('castSpell',{}).get('spellId',{}).get('itemId')==10646 for r in p['rotation']['priorityList']):
            p['rotation']['priorityList'].insert(7,{'action':{'castSpell':{'spellId':{'itemId':10646}}}})
    if 'alchemy' in str(variant):p['profession1']='Alchemy'
    if isinstance(variant,int):
        base=gear[SLOTS[db()[variant]['type']]]
        gear[SLOTS[db()[variant]['type']]]={**base,'id':variant}
    counts=Counter(db()[i['id']].get('limitCategory') for i in gear if i)
    assert counts[708]<=1
    return req

def cases():
    cases=[]
    for role,(_,policy,relics) in ROLES.items():
        main=relics[0]
        if role=='cat':
            for tag in FLAGS:
                for s in ('screen','holdout'):
                    cases.append((role,220606 if 'dream' in tag else main,policy,tag,s))
        else:
            for tag in ('base','smith','engineer','alchemy'):
                for s in ('screen','holdout'):
                    cases.append((role,main,policy,tag,s))
        for i in ARTISAN[role]:
            for relic in relics:
                cases.append((role,relic,policy,i,'screen'))
        for relic in relics:
            cases.append((role,relic,policy,ARTISAN[role][0],'holdout'))
    return cases

def run(case):
    role,relic,policy,variant,stage=case
    req=raw_trial(*case)
    key=input_id(req)
    archive=bear.RUNS/(key+'.json.gz')
    if not archive.exists(): bear.archive(archive,req)
    return stats(dict(run=key,case=(role,ROLES[role][0],relic,policy,variant,stage)))

def main():
    bear.RUNS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(1) as pool:
        rows=list(pool.map(run,cases()))
    for r in rows:
        metric='dps' if r['role']=='cat' else 'threat'
        control=next(x for x in rows if x['role']==r['role'] and x['stage']==r['stage'] and x['variant']=='base')
        a,b=[bear.measurements(bear.read(x['run']),metric) for x in (r,control)]
        delta=[i-j for i,j in zip(a,b,strict=True)]
        r.update(comparison_metric=metric,delta=statistics.mean(delta),paired_ci95_half=ci(delta),reference=control['run'])
    def save(name,data):engine.write(HERE/name,dict(engine=engine.LOCK['engine_commit'],rows=data))
    save('profession-trials.json',[x for x in rows if isinstance(x['variant'],str)])
    save('mixed-set-ranking.json',[x for x in rows if isinstance(x['variant'],int)])
if __name__=='__main__':main()
