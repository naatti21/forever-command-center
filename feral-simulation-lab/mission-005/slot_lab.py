"""Ehdollinen slot-, enchant- ja aselaboratorio. Toistettavissa engine-lockin avulla."""
from collections import Counter, defaultdict
from copy import deepcopy
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import tempfile

from runtime import engine
from universe import load_items
from rotations import tuned
from study import SLOTS
from talents import TREE

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
RUNS = HERE / 'slot-runs'
DB = engine.load(engine.SOURCE / 'assets/database/db.json')
ITEMS = {r['id']: r for r in DB['items']}
NPC = {r['id']: r['name'] for r in DB['npcs']}
ZONES = {r['id']: r['name'] for r in DB['zones']}
ENCH = {e['effectId']: e for e in DB['enchants'] if e.get('type') == 13}
BASE = '050022-55000032023012125001-055'
PRIMARY = {'cat': 'rear-180-demon', 'bear': 'front-60-demon'}
SEED = {'screen': (1000, 100501), 'validation': (20000, 700501), 'holdout': (20000, 900501)}
# Distinct acquisition and play patterns, including low-level items and set pieces.
CANDIDATES = {
    'head': [12587, 8345, 13404], 'neck': [19491, 15411, 22340, 13177],
    'shoulder': [12927, 252556, 13257], 'back': [13340, 18495, 13397],
    'chest': [252484, 13944, 15056], 'wrist': [270124, 12966, 18375],
    'hands': [15063, 19049, 18377], 'waist': [13252, 15088, 22325],
    'legs': [15065, 15062, 18736], 'feet': [12553, 252479, 22472],
    'finger1': [18500, 17713, 13098, 18522], 'finger2': [18500, 17713, 13098, 18522],
    'trinket1': [13965, 11815, 22321, 18370], 'trinket2': [11810, 11815, 22321, 18370],
    'main_hand': [18420, 18531, 11921, 12796, 9449, 22314, 18502, 13393, 13167],
    'off_hand': [11935, 13385, 13353], 'ranged': [22397, 23198, 220606, 279251, 279250],
}
WEAPON_ENCHANTS = [0, 1896, 1900, 2646, 8215, 8721, 1894]
# Other complete-set enchant swaps; the paired runs expose tradeoffs for both roles.
ARMOR_ENCHANTS = {'feet': [8490, 1887, 929], 'chest': [8490, 1891], 'legs': [8490, 1508],
                  'hands': [8490, 8206], 'wrist': [7656, 1886], 'back': [7667, 1889]}
STATS = {int(i): n for n,i in re.findall(r'\bStat(\w+) = (\d+);',(engine.SOURCE/'proto/common.proto').read_text())}


def raw_items(req):
    return engine.only_player(req['raid'])['equipment']['items']


def base(role):
    if role == 'cat':
        req = deepcopy(engine.request(BASE, gear='no-pvp', apl=tuned('adaptive', 'default')))
        # Keep the source gate independent from unverified currency-vendor stock.
        raw_items(req)[7] = {'id': 13252}
        raw_items(req)[11] = {'id': 17713}
    else:
        req = engine.load(LAB/'mission-003/evidence/bear-sheet-inputs.json')['bear.bear']
        for index, replacement in {3: {'id': 13340, 'enchant': 1889}, 7: {'id': 13252},
                                   12: {'id': 18370}, 13: {'id': 11810}}.items():
            raw_items(req)[index] = replacement
    player=engine.only_player(req['raid'])
    # Remove temporary weapon coatings to keep single/two-hand and sharp/blunt arms comparable.
    consumables=player.get('consumables', {})
    for key in ('mhImbueId', 'ohImbueId'):
        consumables.pop(key, None)
    if not TREE.legal(TREE.decode(player['talentsString']), full=True):
        raise ValueError('51 talent points required')
    req['encounter']['targets'][0]['mobType']='MobTypeDemon'
    return req


def get_request(role, context, slot, item, enchant, stage):
    req=base(role)
    req['simOptions'].update(iterations=SEED[stage][0],randomSeed=str(SEED[stage][1]),saveAllValues=True)
    target=req['encounter']['targets'][0]
    if context.endswith('undead'):
        target['mobType']='MobTypeUndead'
    if context.endswith('beast'):
        target['mobType']='MobTypeBeast'
    if context.startswith('burst'):
        req['encounter']['duration']=15
    entries=raw_items(req)
    index=SLOTS.index(slot)
    # Off-hand study exchanges the baseline 2H for the same 1H in every comparison.
    if slot=='off_hand':
        entries[14]={'id':18376, 'enchant':2564}
    if item!=entries[index].get('id'):
        entries[index]={'id':item}
    if enchant:
        entries[index]['enchant']=enchant
    else:
        entries[index].pop('enchant',None)
    return req


def initial_cases():
    for role,context in PRIMARY.items():
        template=base(role)
        full=raw_items(template)
        for slot, ids in CANDIDATES.items():
            index=SLOTS.index(slot)
            baseline=full[index]
            enc=baseline.get('enchant',0)
            for item in dict.fromkeys([baseline.get('id'),*ids]):
                if not item or (item!=baseline.get('id') and item in {v.get('id') for v in full}):
                    continue
                yield role,context,slot,item,enc,'slot'
        for slot, enchant_ids in ARMOR_ENCHANTS.items():
            entry=full[SLOTS.index(slot)]
            for enc in dict.fromkeys([entry.get('enchant',0),*enchant_ids]):
                yield role,context,slot,entry['id'],enc,'armor-enchant'
        for weapon in (18420,18531,9449):
            for enc in WEAPON_ENCHANTS:
                yield role,context,'main_hand',weapon,enc,'weapon'
        for weapon,special in ((18420,'undead'),(22314,'beast')):
            for ctx in (context,('rear-180-' if role=='cat' else 'front-60-')+special):
                yield role,ctx,'main_hand',weapon,1896,'creature'
        if role=='cat':
            for weapon in (18420,9449):
                for enc in (1896,1900):
                    yield role,'burst-15-demon','main_hand',weapon,enc,'burst'


def run(req):
    payload = engine.bytes_json(req)
    key = hashlib.sha256(engine.LOCK['engine_commit'].encode()+b'\0'+payload).hexdigest()
    filename=RUNS/(key+'.json.gz')
    if not filename.exists():
        RUNS.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=RUNS) as tmp:
            inp,out=Path(tmp)/'input.json',Path(tmp)/'out.json'
            inp.write_bytes(payload)
            proc=subprocess.run([engine.CLI,'sim','--infile',inp,'--outfile',out],check=True,
                                capture_output=True,timeout=900,env={**os.environ,'GOMAXPROCS':'1'})
            result=engine.load(out)
            unit=engine.only_player(result['raidMetrics'])
            n=req['simOptions']['iterations']
            if len(unit['dps']['allValues'])!=n or unit['dps']['avg']<=0 or result.get('error'):
                raise RuntimeError(f'Invalid result {key}')
            # Raid/party distributions repeat the solo player's samples. Store the complete
            # player result (including DPS/TPS/DTPS draws, actions/resources/auras) only once.
            data=dict(schema_version=1,id=key,request=req,engine_commit=engine.LOCK['engine_commit'],
                      patch=engine.LOCK['game_patch'],duration=result['avgIterationDuration'],unit=unit,
                      stderr=proc.stderr.decode().splitlines())
            saved=Path(tmp)/'run.gz'
            saved.write_bytes(gzip.compress(engine.bytes_json(data),compresslevel=2,mtime=0))
            saved.replace(filename)
    return key


def record(key):
    return json.loads(gzip.decompress((RUNS/(key+'.json.gz')).read_bytes()))


def prepared(rows, stage):
    result=[]
    index={}
    for role,context,slot,item,enc,group in rows:
        k=(role,context,slot,item,enc)
        if k not in index:
            index[k]=run(get_request(*k,stage))
        result.append(dict(role=role,context=context,slot=slot,item=item,enchant=enc,group=group,
                           stage=stage,iterations=SEED[stage][0],seed=SEED[stage][1],run=index[k]))
        if len(result)%40==0:
            print(stage,len(result),flush=True)
    return result


def sourced(item):
    result=[]
    for src in item.get('sources',[]):
        typ, data=next(iter(src.items()))
        if data.get('faction')==2:
            continue
        result.append(dict(type=typ,**data,zone=ZONES.get(data.get('zoneId')),
                           npc=NPC.get(data.get('npcId'),data.get('npcName'))))
    return result


def ci_delta(first,second,metric):
    a=first[metric]['allValues']
    b=second[metric]['allValues']
    if not a or len(a)!=len(b):
        return None,None
    d=[x-y for x,y in zip(a,b,strict=True)]
    return statistics.fmean(d),1.96*statistics.stdev(d)/math.sqrt(len(d))


def write_csv(name,rows):
    with (HERE/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def j(v):
    return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True)


def sets(req):
    result=Counter(ITEMS[e['id']].get('setName') for e in raw_items(req) if e)
    result.pop(None,None)
    return result


def summary(rows):
    summaries={}
    for row in rows:
        key=row['run']
        if key in summaries:
            continue
        full=record(key); unit=full['unit']
        summaries[key]={k:unit[k]['avg'] for k in ('dps','threat','dtps')}
    return summaries


def finalists(screen,avg):
    # Pre-specified role-specific finalist contrasts retain a defensive weapon for Bear
    # and choose a screen winner plus the standard Bonecrusher for Cat.
    picks=[]
    for role,ctx in PRIMARY.items():
        rows=[r for r in screen if r['role']==role and r['group']=='weapon']
        top=max(rows,key=lambda r:avg[r['run']]['dps'] if role=='cat' else avg[r['run']]['threat'])
        combos=[(top['item'],top['enchant']),(18420,1896),(18531,8721)]
        for item,enc in dict.fromkeys(combos):
            picks.append((role,ctx,'main_hand',item,enc,'weapon-finalist'))
    return picks


def export(rows):
    by=defaultdict(list)
    for row in rows:
        by[row['role'],row['context'],row['slot'],row['group'],row['stage']].append(row)
    result=defaultdict(list)
    avgs=summary(rows)
    for (role,ctx,slot,group,stage),grp in by.items():
        metric='dps' if role=='cat' else 'threat'
        ranked=sorted(grp,key=lambda r:(-avgs[r['run']][metric],r['item'],r['enchant']))
        winner=record(ranked[0]['run'])
        for rank,r in enumerate(ranked,1):
            full=record(r['run']); unit=full['unit']; it=ITEMS[r['item']]
            data=it['scalingOptions']['0']
            ench=next((x for x in DB['enchants'] if x['effectId']==r['enchant'] and
                       it['type'] in (x['type'],*x.get('extraTypes',[]))),{})
            catalogue=load_items()[r['item']]
            routes=[a for a in catalogue['routes'] if a['status'] in {'default','darkmoon','reputation'}]
            materials=[a['reagents'] for a in routes if a.get('reagents')]
            gates=[a for a in routes if a['category'] in {'darkmoon','reputation','dungeon_currency'} or 'rep' in a['source']]
            source=sourced(it)
            shared=bool(next((s for s in rows if s['role']!=role and s['slot']==slot and s['item']==r['item'] and s['group']==group),None))
            row=dict(**r,rank_by_dps_or_tps=rank,name=it['name'],enchant_name=ench.get('name'),
                     build=engine.only_player(full['request']['raid'])['talentsString'],
                     paired_winner_run=ranked[0]['run'],dps=unit['dps']['avg'],tps=unit['threat']['avg'],
                     dtps=unit['dtps']['avg'],chance_of_death=unit.get('chanceOfDeath'),tmi=unit.get('tmi',{}).get('avg'),
                     paired_diff_reference='highest screened DPS' if role=='cat' else 'highest screened TPS',
                     weapon_dps=data.get('unroundedDps'),speed=it.get('weaponSpeed'),
                     feral_combat_skill=sum(v['value'] for v in data.get('weaponSkills',[]) if v['skill']==16),
                     creature_specific=j(data.get('mobTypeStats',[])),stats=j({STATS[int(k)]:v for k,v in data.get('stats',{}).items()}),
                     suffix=raw_items(full['request'])[SLOTS.index(slot)].get('randomSuffix'),sources=j(source),
                     craft_spell_ids=j([s['spellId'] for s in source if s['type']=='crafted']),
                     materials=j(materials) if materials else '',rep_or_currency=j(gates) if gates else '',drop_chance='',set_name=it.get('setName'),
                     resulting_set_counts=j(sets(full['request'])),baseline_set_counts=j(sets(base(role))),
                     coupled_swap='Timeworn Mace 18376 + Enchant Weapon - Agility 2564 fixed' if slot=='off_hand' else '',
                     talent_policy='fixed; candidate-specific respec not tested',also_simulated_other_role=shared,
                     engine_commit=engine.LOCK['engine_commit'],patch=engine.LOCK['game_patch'])
            for k,field in (('dps','dps'),('threat','tps'),('dtps','dtps')):
                delta,ci=ci_delta(unit,winner['unit'],k)
                row['delta_'+field]=delta
                row['ci95_halfwidth_delta_'+field]=ci
            if group=='slot':
                result[role+'-slot-ranking.csv'].append(row)
            if slot=='main_hand':
                result['weapon-enchant-matrix.csv'].append(row)
            if group=='armor-enchant':
                result['armor-enchant-matrix.csv'].append(row)
    for name,tab in result.items():
        write_csv(name,tab)
    unique={r['run']:r for r in rows}
    (HERE/'slot-coverage.json').write_text(json.dumps(dict(schema_version=1,engine_commit=engine.LOCK['engine_commit'],
           unique_runs=len(unique),iterations=sum(r['iterations'] for r in unique.values()),role_contexts=PRIMARY,
           conditions='Single full-set replacement, build and APL fixed; pairs in separate laboratory. Bear TPS rank requires separate survival review.',
           other_enchant_screen_slots=list(ARMOR_ENCHANTS),all_run_index=rows),indent=2)+'\n')


if __name__=='__main__':
    engine.verify()
    gate=engine.load(HERE/'gate/replays.json')
    if gate.get('status')!='pass':
        raise RuntimeError('Golden gate incomplete')
    screen=prepared(initial_cases(),'screen')
    export(screen)
    picks=finalists(screen,summary(screen))
    rows=screen
    for stage in ('validation','holdout'):
        rows=rows+prepared(picks,stage)
        export(rows)
