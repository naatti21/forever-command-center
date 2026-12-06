"""Reproducible, content-addressed WoWSims experiments for Mission 007."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
import argparse
import csv
import gzip
import hashlib
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / 'mission-006'))
from common import bear, engine
import relic_lab
from study import bonus
from talents import TREE

OLD = 'fe67265b77c8c5ccda0ca425a96d56590222aee1'
NEW = 'd32a77a6331d7dc3ac780cf005855b4f3b7efbbe'
BIN = LAB / '.engine/bin'
RUNS = HERE / 'runs'
SAMPLES = ('dps', 'threat', 'dtps', 'tmi')
AXES = ('threat', 'dtps', 'tmi', 'death')
REVERSIONS = ('natural-reaction', 'thick-hide-level', 'thick-hide-defense', 'lacerate-damage',
              'lacerate-hit', 'lacerate-tick', 'maul', 'primal-bite')
SCREEN, HOLDOUT = (1000, 707101), (20000, 707302)
FAMILIES = ('fresh', 'dungeon', 'dungeon-quest', 'offense', 'balanced', 'feralheart', 'mixed')
CONTEXTS = ['raid-mt', 'heavy-mt', 'ot-idle', 'ot-active', 'dungeon-st', 'dungeon-pack', 'dungeon-large', 'rage-starved', 'sustain']
bear.CONTEXTS.update({
    'dungeon-large': {**bear.CONTEXTS['dungeon-pack'], 'mobs': 5},
    'rage-starved': {**bear.CONTEXTS['raid-mt'], 'damage': 450, 'speed': 3},
    'sustain': {**bear.CONTEXTS['raid-mt'], 'seconds': 180},
})
BASE = bear.BASE
BUILDS = {'base': BASE, 'reaction': bear.REACTION, 'furor': bear.LOW_ARMOR,
          'low-sta': bear.LOW_STA, 'low-dodge': bear.LOW_DODGE, 'frenzy': bear.FRENZY}
for rank in range(1, 5):
    BUILDS[f'reaction-{rank}'] = bear.shift(BASE, {'rendAndTear': -rank, 'naturalReaction': rank})
for rank in (1, 2):
    BUILDS[f'thick-{rank}'] = bear.shift(BASE, {'thickHide': rank-3, 'furor': 3-rank})
for name, changes in {
    'reaction-swap-furor': {'naturalReaction': 1, 'furor': -1},
    'reaction-swap-instinct': {'naturalReaction': 1, 'feralInstinct': -1},
    'reaction-swap-swiftness': {'naturalReaction': 1, 'feralSwiftness': -1},
    'reaction-swap-crit': {'naturalReaction': 1, 'sharpenedClaws': -1},
    'reaction-swap-ferocity': {'naturalReaction': 1, 'ferocity': -1},
    'reaction-swap-predatory': {'naturalReaction': 1, 'predatoryStrikes': -1},
    'reaction-swap-natural-instinct': {'naturalReaction': 1, 'naturalInstinct': -1},
    'reaction-swap-naturalist': {'naturalReaction': 1, 'naturalist': -1},
    'reaction-swap-heart': {'naturalReaction': 1, 'heartOfTheWild': -1},
    'reaction-swap-lacerate': {'naturalReaction': 1, 'lacerate': -1},
    'reaction-swap-bite': {'naturalReaction': 1, 'primalBite': -1},
    'reaction-no-swiftness': {'rendAndTear': -5, 'naturalReaction': 5, 'feralSwiftness': -2, 'furor': 2},
    'reaction-3-thick-2': {'rendAndTear': -2, 'naturalReaction': 3, 'thickHide': -1},
    'reaction-5-defense': {'rendAndTear': -4, 'naturalReaction': 5, 'naturalist': -1},
}.items():
    try:
        BUILDS[name] = bear.shift(BASE, changes)
    except AssertionError:
        pass

IDOLS = (0, 23198, 272428, 279251, 263435, 263411)
STAT_STEPS = {'agility':20,'strength':20,'attack-power':40,'hit':10,'expertise':10,
              'crit':14,'weapon-dps':5,'stamina':20,'armor':160,'defense':10,'dodge':10,'feral-skill':5}
POLICIES = ('prior', 'lacerate-first', 'swipe-first', 'bite-pool', 'maul-20', 'maul-40', 'maul-60',
            'no-maul', 'stack-switch', 'refresh-early', 'survival', 'snap-pull', 'no-prepull')

def dump(name, data):
    (HERE / name).write_bytes(engine.bytes_json(data))

def csv_out(name, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (HERE / name).open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)

def player(req):
    return engine.only_player(req['raid'])

def spell(row):
    return row['action'].get('castSpell',{}).get('spellId',{}).get('spellId')

def compare_value(lhs, op, rhs):
    return {'cmp': {'lhs': lhs, 'op': op, 'rhs': {'const': {'val': str(rhs)}}}}

def rage(threshold):
    return compare_value({'currentRage':{}}, 'OpGe', threshold)

def policy(p, name):
    if name == 'prior':
        return
    apl = p['rotation']
    rows = apl['priorityList']
    def row(id):
        return next(r for r in rows if spell(r) == id)
    def before(id, anchor):
        moved = row(id)
        rows.remove(moved)
        rows.insert(rows.index(row(anchor)), moved)
    lac, bite, swipe, maul = 1235827, 1238070, 9908, 9881
    if name in ('lacerate-first','snap-pull'):
        before(lac,bite)
    if name in ('swipe-first','snap-pull'):
        row(swipe)['action']['condition'] = rage(20)
        before(swipe, lac if name == 'swipe-first' else 9898)
    if name.startswith('maul-'):
        row(maul)['action']['condition'] = rage(int(name.split('-')[1]))
        before(maul,bite)
    if name == 'no-maul':
        rows.remove(row(maul))
    if name == 'bite-pool':
        action = row(lac)['action']
        action['condition'] = {'and': {'vals': [action['condition'], rage(32)]}}
        row(maul)['action']['condition'] = rage(65)
    if name in ('stack-switch','refresh-early'):
        action = row(lac)['action']
        dot = {'auraId': {'spellId': lac}, 'sourceUnit': {'type': 'CurrentTarget'}}
        below_five = compare_value({'auraNumStacks': dot}, 'OpLt', 5)
        refresh = {'auraShouldRefresh': {**dot, 'maxOverlap': {'const': {'val': '4s' if name == 'refresh-early' else '2s'}}}}
        action['condition'] = {'and': {'vals': [action['condition'], {'or': {'vals': [below_five, refresh]}}]}}
        row(swipe)['action']['condition'] = rage(28)
    if name == 'survival':
        rows.remove(row(maul))
        for v in apl['valueVariables']:
            if v['name'] == 'Barkskin health threshold':
                v['value'] = {'const': {'val': '80%'}}
    if name == 'no-prepull':
        apl['prepullActions'] = [r for r in apl['prepullActions'] if spell(r) != 5229]

def request(context, gear='feralheart', build='base', apl='prior', idol=23198, stage=SCREEN,
            duration=None, stat=None, slots=None):
    family = {'fresh':'feralheart','dungeon':'dungeon-maul'}.get(gear, gear)
    req = bear.payload(bear.Config(gear=family, build=BUILDS.get(build,build)),context,'screen')
    p = player(req)
    if gear == 'fresh':
        p['equipment'] = engine.load(LAB/'gear/fresh.json')
    if slots:
        for slot, item in slots.items():
            p['equipment']['items'][slot] = deepcopy(item)
    policy(p,apl)
    p['equipment']['items'][16] = {'id':idol} if idol else {}
    if idol in (263411,263435):
        p['database'] = {'items':[relic_lab.db()[idol]]}
    if stat:
        name, amount = stat
        if name in ('armor','defense','dodge','feral-skill','stamina'):
            values=[0]*40
            if name == 'feral-skill':
                values[37]=amount
                p['bonusStats']={'pseudoStats':values}
            else:
                values[{'stamina':2,'armor':27,'defense':22,'dodge':25}[name]]=amount
                p['bonusStats']={'stats':values}
        else:
            bonus(req,name,amount)
    if duration:
        req['encounter']['duration'] = duration
    return seeded(req, stage)

def seeded(req, stage):
    req = deepcopy(req)
    n,seed=stage
    req['simOptions'].update(iterations=n, randomSeed=str(seed), isTest=True, saveAllValues=True)
    return req

@lru_cache(maxsize=3)
def executable(state):
    name = {'A':'wowsimcli-m006','B':'wowsimcli-m007-upstream','I':'wowsimcli-m007-isolation'}[state]
    path = BIN/name
    return path, hashlib.sha256(path.read_bytes()).hexdigest()

def run(req, state, reverts=()):
    cli, digest = executable(state)
    rev = OLD if state == 'A' else NEW
    patch = hashlib.sha256((HERE/'isolation.patch').read_bytes()).hexdigest() if state == 'I' else None
    key={'engine_commit':rev,'isolation_patch_sha256':patch,'reverted':sorted(reverts),'request':req}
    uid=hashlib.sha256(engine.bytes_json(key)).hexdigest()
    dest=RUNS/(uid+'.json.gz')
    if not dest.exists():
        RUNS.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            inp,out=Path(tmp)/'input.json',Path(tmp)/'output.json'
            inp.write_bytes(engine.bytes_json(req))
            proc=subprocess.run([cli,'sim','--infile',inp,'--outfile',out],capture_output=True,check=True,
                                env={**os.environ,'GOMAXPROCS':'1','FCC_M007_REVERT':','.join(reverts)},timeout=1200)
            result=engine.load(out)
            if result.get('error') or result.get('errorResult'):
                raise ValueError(result.get('error') or result['errorResult'])
            arrays={}
            for metric in SAMPLES:
                unit=engine.only_player(result['raidMetrics'])
                seq=unit[metric]['allValues']
                assert len(seq)==req['simOptions']['iterations'],metric
                arrays[metric]=seq
            # Keep full CLI JSON, including raw per-iteration metrics, as in previous missions.
            envelope={**key,'binary_sha256':digest,'state':state,'game_build': '1.60.1.71091' if state=='A' else '1.60.1.71309',
                      'result':result,'stderr':proc.stderr.decode()}
            with tempfile.NamedTemporaryFile(dir=RUNS, delete=False) as packed:
                packed.write(gzip.compress(engine.bytes_json(envelope),compresslevel=3,mtime=0))
            Path(packed.name).replace(dest)
    return uid

@lru_cache(maxsize=12)
def load(uid):
    with gzip.open(RUNS/(uid+'.json.gz'),'rt') as f:
        return json.load(f)

def sample(uid,k):
    return engine.only_player(load(uid)['result']['raidMetrics'])[k]['allValues']

def mean_ci(values):
    return {'mean':statistics.mean(values),'ci95_half':1.959964*statistics.stdev(values)/math.sqrt(len(values))}

def paired(old,new):
    a,b=load(old)['request'],load(new)['request']
    assert a['simOptions']['randomSeed']==b['simOptions']['randomSeed']
    return {k:mean_ci([y-x for x,y in zip(sample(old,k),sample(new,k),strict=True)]) for k in SAMPLES}

def metrics(uid):
    data=load(uid)
    req=data['request']
    unit=engine.only_player(data['result']['raidMetrics'])
    n=req['simOptions']['iterations']
    duration=req['encounter']['duration']
    rage_rows=[r for r in unit.get('resources',[]) if r.get('type')=='ResourceTypeRage']
    enemy_indices={t['unitIndex'] for t in data['result']['encounterMetrics']['targets']}
    incoming=[t for enemy in data['result']['encounterMetrics']['targets'] for a in enemy.get('actions',[])
              if a['id'].get('otherId')=='OtherActionAttack' for t in a['targets'] if t['unitIndex']==unit['unitIndex']]
    attempts=sum(t.get(k,0) for t in incoming for k in ('hits','misses','dodges','parries','crits','crushes','blocks','glances','blockedCrits'))
    results={k:unit[k]['avg'] for k in SAMPLES}
    results.update({k+'_ci95_half':1.959964*unit[k]['stdev']/math.sqrt(n) for k in SAMPLES})
    death=unit.get('chanceOfDeath',0)
    results.update(death=death,death_ci95=bear.wilson(death,n),seed=req['simOptions']['randomSeed'],iterations=n,
                   duration=duration,run=uid,state=data['state'],
                   rage_gained=sum(max(r['actualGain'],0) for r in rage_rows)/n,
                   rage_spent=sum(max(-r['actualGain'],0) for r in rage_rows)/n,
                   rage_waste=sum(max(r['gain']-r['actualGain'],0) for r in rage_rows)/n,
                   dodge_rate=sum(t.get('dodges',0) for t in incoming)/attempts if attempts else None,
                   incoming_swings_per_fight=attempts/n,
                   largest_white_hit=max((v['max'] for t in incoming for v in t.get('ranges',{}).values()),default=None))
    actions=[]
    for a in unit.get('actions',[]):
        for t in a['targets']:
            if t['unitIndex'] in enemy_indices:
                actions.append(dict(action=json.dumps(a['id'],sort_keys=True),target=t['unitIndex'],casts=t.get('casts',0)/n,
                                    total_threat_per_fight=t.get('threat',0)/n,tps=t.get('threat',0)/n/duration,
                                    damage_per_fight=t.get('damage',0)/n))
    return {**results,'actions':actions,'rage_actions':[{**r, 'per_fight':r['actualGain']/n} for r in rage_rows]}

def execute(cases):
    def one(case):
        label, req, state, *reverts = case
        uid=run(req,state,reverts)
        return {'case':label,**metrics(uid)}
    with ThreadPoolExecutor(2) as pool:
        for i,result in enumerate(pool.map(one,cases),1):
            if i%10==0 or i==len(cases):
                print(f'{i}/{len(cases)} complete',flush=True)
            yield result

def golden():
    cases=[]
    refs={}
    for role in ('cat','bear'):
        with gzip.open(LAB/f'mission-006/golden-{role}.json.gz','rt') as f:
            archived=json.load(f)
        req=archived['request']
        refs[role]=archived
        for state in ('A','B','I'):
            cases.append((f'{role}/{state}',req,state))
        cases.append((f'{role}/B/alternate-seed',seeded(req,(1000,707102)),'B'))
    data=list(execute(cases))
    rows={r['case']:r for r in data}
    for role,ref in refs.items():
        a,b,i=[rows[f'{role}/{state}'] for state in ('A','B','I')]
        for k in SAMPLES:
            assert abs(a[k]-engine.only_player(ref['result']['raidMetrics'])[k]['avg']) < 1e-8,(role,k)
            assert sample(b['run'],k)==sample(i['run'],k),(role,k)
        # Re-run the exact B input outside the cache before passing the determinism gate.
        req=ref['request']
        with tempfile.TemporaryDirectory() as tmp:
            inp,out=Path(tmp)/'input.json',Path(tmp)/'output.json'
            inp.write_bytes(engine.bytes_json(req))
            subprocess.run([executable('B')[0],'sim','--infile',inp,'--outfile',out],check=True,
                           capture_output=True,env={**os.environ,'GOMAXPROCS':'1'},timeout=120)
            unit=engine.only_player(engine.load(out)['raidMetrics'])
        assert all(unit[k]['allValues']==sample(b['run'],k) for k in SAMPLES)
    dump('ENGINE_VALIDATION.json',{'status':'pass','gate':'archived A replay; B deterministic replay; I defaults to unmodified B',
                                  'golden':data,'pairs':{role:paired(rows[f'{role}/A']['run'],rows[f'{role}/B']['run']) for role in refs}})
    return rows

def isolation():
    cases=[]
    for c in ('raid-mt','ot-idle','dungeon-pack'):
        req=request(c,build='reaction-3-thick-2')
        cases.extend([(f'{c}/all-current',req,'B'),(f'{c}/all-reverted',req,'I',*REVERSIONS)])
        cases.extend((f'{c}/{change}',req,'I',change) for change in REVERSIONS)
    for build in ('base','reaction-1','reaction-2','reaction-3','reaction-4','reaction','thick-1','thick-2','furor'):
        for state in ('A','B'):
            cases.append((f'raid-mt/ranks/{build}/{state}',request('raid-mt',build=build),state))
    data=list(execute(cases))
    index={r['case']:r for r in data}
    deltas={r['case']:paired(r['run'],index[r['case'].split('/')[0]+'/all-current']['run'])
            for r in data if r['state']=='I'}
    dump('mechanic-isolation.json',{'evidence':'SIMULATION and COUNTERFACTUAL','direction':'reversion to current',
                                  'rows':data,'paired_deltas':deltas})

def benchmark():
    cases=[]
    for c in CONTEXTS:
        for gear in FAMILIES:
            req=request(c,gear)
            cases.extend((f'{c}/{gear}/screen/{s}',req,s) for s in ('A','B'))
    for c in ('raid-mt','heavy-mt','ot-idle','dungeon-st','dungeon-pack','rage-starved'):
        req=request(c,stage=HOLDOUT)
        cases.extend((f'{c}/feralheart/holdout/{s}',req,s) for s in ('A','B'))
    for ctx in ('raid-mt','dungeon-pack'):
        for seconds in (3,5,10,15):
            req=request(ctx,duration=seconds,stage=HOLDOUT)
            cases.extend((f'{ctx}/opening-{seconds}s/holdout/{s}',req,s) for s in ('A','B'))
    # Replay archived Mission 006 exact inputs and cache keys, apart from seed/iteration controls.
    base=engine.load(LAB/'mission-006/updated-bear-profiles.json')['profiles']
    for ctx in ('raid-mt','dungeon-pack','ot-idle'):
        rows=base[ctx]
        ref=next((r for r in rows if r['item_id']==23198 and r['variant']=='base'),max(rows,key=lambda r:r['threat']))
        req=seeded(ref['request'],HOLDOUT)
        cases.extend((f'{ctx}/m006-{ref["run"]}/holdout/{s}',req,s) for s in ('A','B'))
    dump('benchmark-runs.json',list(execute(cases)))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('stage', choices=['golden','isolation','benchmark','optimize','additional','tier','diagnostics','tier-check'])
    args=parser.parse_args()
    if args.stage!='golden':
        assert engine.load(HERE/'ENGINE_VALIDATION.json')['status']=='pass'
    globals()[args.stage.replace('-', '_')]()

def pareto(rows):
    def dominates(a,b):
        aa=(-a['threat'],a['dtps'],a['tmi'],a['death'])
        bb=(-b['threat'],b['dtps'],b['tmi'],b['death'])
        return all(x<=y for x,y in zip(aa,bb)) and aa!=bb
    return [r for r in rows if not any(dominates(q,r) for q in rows if q is not r)]

def gear_options():
    options={'bonecrusher':{14:{'id':18420,'enchant':1896}},'unyielding-maul':{14:{'id':18531,'enchant':2646}},
             'bonecrusher-agi':{14:{'id':18420,'enchant':2646}},'unyielding-impact':{14:{'id':18531,'enchant':1896}}}
    for path,start in [('ring-combinations.csv',10),('trinket-combinations.csv',12)]:
        with (LAB/'mission-005'/path).open() as f:
            rows=[r for r in csv.DictReader(f) if r['role']=='bear']
        plausible=[r for r in rows if r['phase'] in ('holdout','confirm')] or rows
        picked=list(dict.fromkeys((int(r['first_id']),int(r['second_id'])) for r in
                                  sorted(plausible,key=lambda r:float(r['tps']),reverse=True)[:12]+
                                  sorted(plausible,key=lambda r:float(r['dtps']))[:12]))[:8]
        for a,b in picked:
            options[f'{path.split("-")[0]}-{a}-{b}']={start:{'id':a},start+1:{'id':b}}
    return options

def optimize():
    contexts=('raid-mt','heavy-mt','ot-idle','rage-starved','dungeon-st','dungeon-pack','dungeon-large')
    a=[]
    for c in contexts:
        a.extend((f'{c}/apl/{policy_name}',request(c,apl=policy_name),'B') for policy_name in POLICIES)
        if c in ('raid-mt','heavy-mt','dungeon-pack','ot-idle','rage-starved'):
            a.extend((f'{c}/talent/{build}',request(c,build=build),'B') for build in BUILDS)
    d=list(execute(a))
    dump('optimization-screen.json',d)
    e=[]
    options=gear_options()
    selected={}
    for c in contexts:
        base=next(r for r in d if r['case']==f'{c}/apl/prior')
        ap=[r for r in d if r['case'].startswith(f'{c}/apl/')]
        ta=[r for r in d if r['case'].startswith(f'{c}/talent/')]
        best_a=sorted(ap,key=lambda r:-r['threat'])[:3]
        best_t=sorted(ta,key=lambda r:-r['threat'])[:2]
        prefix=lambda r:r['case'].split('/')[-1]
        policies=list(dict.fromkeys([*(prefix(r) for r in best_a),'prior']))
        builds=list(dict.fromkeys([*(prefix(r) for r in best_t),'base','reaction']))
        if ta:
            builds=list(dict.fromkeys([*builds,prefix(min(ta,key=lambda r:(r['death'],r['dtps'])))]))
        if c in ('raid-mt','heavy-mt','dungeon-pack','ot-idle'):
            for idol in IDOLS:
                for apl in policies[:2]+(['prior'] if 'prior' not in policies[:2] else []):
                    e.append((f'{c}/relic/{idol}/{apl}',request(c,apl=apl,idol=idol),'B'))
        for g in ('feralheart','offense','balanced','mixed','dungeon-quest'):
            for t in builds:
                for apl in policies[:2]:
                    e.append((f'{c}/joint/{g}/{t}/{apl}',request(c,gear=g,build=t,apl=apl),'B'))
        if c in ('raid-mt','heavy-mt','dungeon-pack'):
            for name,slots in options.items():
                e.append((f'{c}/swap/{name}',request(c,apl=policies[0],slots=slots),'B'))
        selected[c]={'reference':base,'policies':policies,'builds':builds}
    e_rows=list(execute(e))
    dump('gear-relic-screen.json',e_rows)
    final=[]
    for ctx in contexts:
        group=[r for r in d+e_rows if r['case'].startswith(ctx+'/')]
        ref=selected[ctx]['reference']
        keep={}
        def add(category, candidates, key):
            if candidates:
                keep[category]=min(candidates,key=key)
        target=lambda r:(-r['threat'],r['dtps'],r['tmi'])
        defensive=lambda r:(r['death'],r['dtps'],r['tmi'],-r['threat'])
        allowed=lambda r:r['death']<=ref['death'] and r['dtps']<=ref['dtps'] and r['tmi']<=ref['tmi']
        add('apl-only',[r for r in group if '/apl/' in r['case']],target)
        add('talent-only',[r for r in group if '/talent/' in r['case']],target)
        add('gear-only',[r for r in group if '/joint/' in r['case'] and r['case'].endswith('/base/prior')],target)
        add('joint-threat',[r for r in group if '/joint/' in r['case'] or '/swap/' in r['case']],target)
        add('joint-survival',group,defensive)
        add('joint-screen-constrained',[r for r in group if allowed(r)],target)
        joint=keep['joint-screen-constrained']['case'].split('/')
        if len(joint)==5 and joint[1]=='joint':
            gear, build, apl=joint[2:]
            # Complete a genuine single-factor ablation for the chosen jointly optimized frame.
            for category, fields in {
                'selected-apl-only':{'apl':apl},'selected-talent-only':{'build':build},
                'selected-gear-only':{'gear':gear},
            }.items():
                final.append((f'{ctx}/{category}/holdout',request(ctx,stage=HOLDOUT,**fields),'B'))
        if ctx in ('raid-mt','dungeon-pack'):
            for idol in IDOLS:
                add(f'relic-{idol}',[r for r in group if f'/relic/{idol}/' in r['case']],target)
        for tag,r in keep.items():
            final.append((f'{ctx}/{tag}/holdout',seeded(load(r['run'])['request'],HOLDOUT),'B'))
        if ctx in ('raid-mt','heavy-mt','dungeon-pack'):
            final.append((f'{ctx}/balanced-apl-independent/holdout',request(ctx,gear='balanced',apl=selected[ctx]['policies'][0],stage=HOLDOUT),'B'))
    dump('optimization-holdouts.json',list(execute(final)))

def additional():
    cases=[]
    for c in ('raid-mt','dungeon-pack'):
        for stat,amt in STAT_STEPS.items():
            for sign in (-1,1):
                cases.append((f'stat/{c}/{stat}/{sign}',request(c,stat=(stat,sign*amt)),'B'))
    for tag in ('raid-rear-180','raid-front-180','raid-burst-15'):
        rows=engine.load(LAB/'mission-006/updated-cat-profiles.json')['profiles'][tag]
        ref=next((r for r in rows if r['item_id']==220606 and r['variant']=='base'),max(rows,key=lambda r:r['dps']))
        req=seeded(ref['request'],HOLDOUT)
        cases.extend((f'cat/{tag}/{s}',req,s) for s in ('A','B'))
    source=engine.load(LAB/'mission-003/evidence/bear-sheet-inputs.json')
    for ts in ('cat','bear'):
        for gs in ('cat','bear'):
            key=ts+'.'+gs
            original=source.get(key)
            if original is None:
                saved=LAB/f'results/crossover/{key}.bear-tank/request.json'
                original=engine.load(saved)
            for ctx in ('ot-active','dungeon-pack','dungeon-st'):
                req=request(ctx,stage=HOLDOUT if ctx=='ot-active' else SCREEN)
                p=player(req)
                p.update({k:deepcopy(player(original)[k]) for k in ('equipment','talentsString')})
                assert TREE.legal(TREE.decode(p['talentsString']), full=True)
                cases.extend((f'cross/{ctx}/{key}/{s}',req,s) for s in ('A','B'))
    for state in ('A','B'):
        for level in (20,40):
            req=request('raid-mt')
            player(req)['level']=level
            cases.append((f'level-probe/{level}/{state}',req,state))
    # Factorial interactions that compare causal levers on one mechanical implementation.
    for c in ('raid-mt','dungeon-pack','ot-idle'):
        for tag,kwargs in {
            'reaction-crit':{'build':'reaction','stat':('crit',14)},
            'base-crit':{'stat':('crit',14)},
            'reaction-expertise':{'build':'reaction','stat':('expertise',10)},
            'reaction-weapon-dps':{'build':'reaction','stat':('weapon-dps',5)},
            'reaction-no-maul':{'build':'reaction','apl':'no-maul'},
            'base-no-maul':{'apl':'no-maul'},
            'base':{},'reaction':{'build':'reaction'},
        }.items():
            cases.append((f'factor/{c}/{tag}',request(c,**kwargs),'B'))
    dump('additional-runs.json',list(execute(cases)))

def tier():
    rage=(273897,273898,273896,273899)
    slots=(6,2,8,9)
    cases=[]
    for ctx in ('raid-mt','heavy-mt','dungeon-pack'):
        for count in (0,2,3,4):
            pieces={slot:{'id':item} for slot,item in zip(slots[:count],rage[:count])}
            for build in ('base','reaction'):
                stage=HOLDOUT if ctx=='heavy-mt' and count in (0,4) else SCREEN
                cases.append((f'{ctx}/rage-tier-{count}/{build}',request(ctx,build=build,stage=stage,slots=pieces),'B'))
    dump('tier-runs.json',list(execute(cases)))

def diagnostics():
    cases=[]
    # Matched short scenarios test whether the 3-second reversal is tuning or upstream event behavior.
    historical=tuple(k for k in REVERSIONS if k!='thick-hide-level')
    for dur in (3,5,10,15):
        req=request('dungeon-pack',duration=dur,stage=(5000,707203))
        cases.extend([(f'pack/{dur}/A',req,'A'),(f'pack/{dur}/B',req,'B'),
                      (f'pack/{dur}/model-reverted',req,'I',*historical)])
    for c in ('raid-mt','dungeon-pack','ot-idle'):
        for prefix,context in [('prior',{}),('no-prepull',{'apl':'no-prepull'})]:
            for build in ('base','reaction'):
                cases.append((f'{c}/{prefix}/{build}',request(c,build=build,stage=(5000,707203),**context),'B'))
    dump('diagnostic-runs.json',list(execute(cases)))

def tier_check():
    cases=[]
    for count in (0,3):
        slots={6:{'id':273897},2:{'id':273898},8:{'id':273896}} if count else {}
        req=request('dungeon-pack',slots=slots,duration=320,stage=(1000,707204))
        # Idle healing/attacks make this a cooldown probe, not a survivability benchmark.
        for target in req['encounter']['targets']:
            target.update(tankIndex=-1,secondTankIndex=-1)
        p=player(req)
        p['rotation']={'type':'TypeAPL','priorityList':[{'action':{'castSpell':{'spellId':{'spellId':5209}}}}]}
        cases.append((f'roar-{count}pc',req,'B'))
    dump('tier-cooldown-probe.json',list(execute(cases)))

if __name__ == "__main__":
    main()
