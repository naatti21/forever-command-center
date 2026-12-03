"""Rebuild the level-60 Night Elf equipment inventory from the locked WoWSims databases."""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent / '.engine/mission-005'
DB = ENGINE / 'assets/database'
OUT = HERE / 'gear-universe.json'
RAID_ZONES = {1977, 2159, 2677, 2717, 3428, 3429, 3456, 16076}
PVP_ZONES = {2597, 3277, 3358, 16606}
PVP_VENDORS = {
    'Sergeant Major Clate', 'Lady Palanseer', 'Samuel Hawke', 'Kelm Hargunth', 'Illiyana Moonblaze',
    'Rutherford Twing', 'Sergeant Ba\'sha', 'Master Sergeant Biggins', 'Officer Areyn', 'Grunnda Wolfheart',
    'Jekyll Flandring', 'Gaelden Hammersmith', 'Thanthaldis Snowgleam', 'Lieutenant Jackspring',
    'Sergeant Thunderhorn', 'Creeg Bothunk',
}
RAID_QUESTS = {7490, 7491, 7495, 7496, 7785, 7786, 7787, 7788}
# QuestieDB's partial objective list can link a quest outside a raid to a raid trophy.
RAID_TROPHIES = {18422, 18423, 19002, 19003, 21220, 19802, 20928, 20932}
PVP_QUESTS = {7810, 7838}
CURRENT_PHASE = 1
SLOT_TYPES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 11, 12, 12, 13, 13, 14)
SLOT_NAMES = ('head','neck','shoulder','back','chest','wrist','hands','waist','legs','feet',
              'finger1','finger2','trinket1','trinket2','main_hand','off_hand','ranged')
SAFE = {'default', 'reputation', 'darkmoon'}


def load(path):
    return json.loads(path.read_bytes())


def druidequippable(item):
    classes = item.get('classAllowlist')
    if classes and 11 not in classes:
        return False
    if item.get('armorType', 0) > 2:
        return False
    kind = item.get('type', 0)
    if kind == 13:
        return item.get('weaponType') in (2, 3, 4, 5, 6, 8) and not (
            item.get('handType') == 3 and item.get('weaponType') != 5)
    if kind == 14:
        return item.get('rangedWeaponType') == 6
    return 1 <= kind <= 12


def read_missing():
    src = (ENGINE / 'ui/sim/constants/missing_effects_auto_gen.ts').read_text()
    groups = {}
    for part in src.split('export const ')[1:]:
        name = part.split()[0]
        starts = list(re.finditer(r'^\t\t(\d+), // .*$', part, re.M))
        groups[name] = {int(m[1]): [int(x) for x in re.findall(r'// (\d+) - https:', part[m.end():starts[n+1].start() if n+1 < len(starts) else len(part)])] for n, m in enumerate(starts)}
    return groups


def enum_map(name):
    txt = (ENGINE / 'proto/common.proto').read_text()
    block = re.search(r'enum ' + name + r' \{(.*?)\n\}', txt, re.S)[1]
    return {int(i): n.removeprefix(name) for n,i in re.findall(r'^\s*(\w+)\s*=\s*(\d+);',block,re.M)}


def classify(item, source, quests, npcs, zones, extra):
    kind, s = next(iter(source.items()))
    npc = s.get('npcName') or npcs.get(s.get('npcId'),{}).get('name')
    zone = s.get('zoneId')
    q = quests.get(str(s.get('id')), {})
    f = s.get('faction', s.get('factionId', 0))
    reason = None
    status, cat = 'unresolved', kind
    if f == 2:
        status,cat = 'excluded','horde'
    elif (zone in PVP_ZONES or kind=='pvp' or npc in PVP_VENDORS or
          s.get('repFactionId') in (509,510,2798,2799) or (kind=='quest' and s.get('id') in PVP_QUESTS)):
        status,cat = 'excluded','pvp'
    elif (zone in RAID_ZONES or s.get('difficulty') == 2 or s.get('repFactionId') in (270, 910, 2819)
          or kind=='quest' and (s.get('id') in RAID_QUESTS or RAID_TROPHIES.intersection(q.get('items',[])))):
        status,cat = 'excluded','raid'
    elif kind=='quest':
        classes = q.get('classes', 0)
        if classes and not (classes & 1024):
            status,cat = 'excluded','other_class_quest'
        elif zone == -364 or 'darkmoon' in s.get('name','').lower() or 'darkmoon' in item['name'].lower():
            status,cat = 'darkmoon','darkmoon'
        else:
            status = 'default'
    elif kind=='drop' and s.get('difficulty')==1:
        status,cat = 'default','dungeon'
    elif kind=='drop' and extra.get('binding')=='BoE':
        status,cat = 'default','boe'
    elif kind=='crafted':
        status = 'default'
    elif kind=='rep':
        status,cat = 'reputation','reputation'
    elif kind=='soldBy':
        if npc in ('Deliana','Mokvar'):
            status,cat = 'default','t0_5'
        elif npc == 'Pix Xizzix':
            status,cat = 'default','dungeon_currency'
        elif npc=='Lhara':
            status,cat = 'darkmoon','darkmoon'
        else:
            reason='vendor_cost_or_currency_unverified'
    if status=='unresolved' and not reason:
        reason='binding_or_acquisition_unknown'
    route = dict(category=cat,status=status,source=source,zone_name=zones.get(zone),npc_name=npc)
    if reason:
        route['reason'] = reason
    if kind=='quest' and q.get('items'):
        route['objective_item_ids'] = q['items']
    if kind=='crafted':
        route['reagents'] = extra.get('reagents')
    return route


def generate():
    data = load(DB/'db.json')
    leftover = load(DB/'leftover_db.json')
    lock = load(HERE/'ENGINE_LOCK.json')
    expected = lock['pinned_file_sha256']['assets/database/db.json']
    if hashlib.sha256((DB/'db.json').read_bytes()).hexdigest() != expected:
        raise ValueError('db.json checksum mismatch')
    supplement = load(HERE/'gear-source-supplement.json') if (HERE/'gear-source-supplement.json').exists() else {}
    quests = load(ENGINE/'assets/db_inputs/questie_quests.json')
    zones = {x['id']:x['name'] for x in data['zones']+leftover['zones']}
    npcs = {x['id']:x for x in data['npcs']+leftover['npcs']}
    missing = read_missing()
    rows = []
    counts = Counter()
    seen = set()
    for db_file, dataset in [('db.json', data),('leftover_db.json', leftover)]:
        for i in dataset['items']:
            if i['id'] in seen:
                continue
            seen.add(i['id'])
            if not druidequippable(i):
                counts['class_or_item_type_excluded'] += 1
                continue
            extra = supplement.get(str(i['id']),{})
            routes = [classify(i,s,quests,npcs,zones,extra) for s in i.get('sources',[])]
            if extra.get('binding')=='BoE' and not routes and extra.get('origin_verified'):
                routes.append({'category':'boe','status':'default','source':{'verified':extra['url']},'zone_name':None,'npc_name':None})
            statuses = {r['status'] for r in routes}
            blocked = []
            if i.get('phase') != CURRENT_PHASE: blocked.append('phase_unknown')
            if i.get('factionRestriction')==2: blocked.append('horde')
            if i.get('reqLvl',0)>60: blocked.append('above_level')
            if any(r['category']=='pvp' and 'pvp' in r['source'] for r in routes): blocked.append('pvp_tag')
            if any('rep' in r['source'] and r['category'] in ('raid','pvp','horde') for r in routes):
                blocked.append('excluded_required_reputation')
            if blocked: pool='excluded'
            elif 'reputation' in statuses and any('rep'in r['source'] for r in routes): pool='reputation'
            else: pool=next((x for x in ('default','darkmoon','reputation','unresolved','excluded') if x in statuses),'unresolved')
            props=i['scalingOptions'].get('0',{})
            row=dict(id=i['id'],name=i['name'],pool=pool,routes=routes,raw=i,db=db_file,
                     equip_restrictions=blocked,source_supplement=extra or None,
                     feral_combat_skill=sum(w.get('value',0) for w in props.get('weaponSkills',[]) if w['skill']==16),
                     missing_effect_spell_ids=missing['MISSING_ITEM_EFFECTS'].get(i['id'],[]),
                     missing_set_spell_ids=missing['MISSING_SET_BONUSES'].get(i.get('setId'),[]))
            rows.append(row)
    counts.update({f'pool_{k}':v for k,v in Counter(r['pool'] for r in rows).items()})
    counts.update(indexed_druid_items=len(rows),source_items=len(seen))
    nonduplicate_enchants={}
    for x in leftover['enchants']+data['enchants']:
        k=(x['effectId'],x['type'],x.get('itemId',0),x.get('spellId',0))
        if not x.get('classAllowlist') or 11 in x['classAllowlist']:
            nonduplicate_enchants[k]=x
    artifact={'schema_version':1,'engine_commit':lock['engine_commit'],'game_build':lock['game_build'],
              'phase':1,'counts':counts,'stats':enum_map('Stat'),'pseudo_stats':enum_map('PseudoStat'),
              'weapon_skills':enum_map('WeaponSkill'),'mob_types':enum_map('MobType'),
              'item_types':enum_map('ItemType'),'profession':enum_map('Profession'),'factions':data['factions']+leftover['factions'],
              'suffixes':data['randomSuffixes'],'set_proc_rates':data['setBonusProcRates'],
              'enchants':list(nonduplicate_enchants.values()),'missing_enchant_spells':missing['MISSING_ENCHANT_EFFECTS'],
              'items':sorted(rows,key=lambda x:x['id'])}
    # One item per line gives reviewable diffs without expanding stat arrays.
    items=artifact.pop('items')
    fmt=lambda value:json.dumps(value,separators=(',',':'),ensure_ascii=False)
    with OUT.open('w') as stream:
        stream.write('{\n'+',\n'.join(fmt(k)+':'+fmt(v) for k,v in artifact.items())+',\n"items":[\n')
        stream.write(',\n'.join(map(fmt,items))+'\n]}\n')
    return counts


@lru_cache(maxsize=1)
def document():
    return load(OUT)


@lru_cache(maxsize=1)
def load_items():
    return {r['id']:r for r in document()['items']}


def enchant_ok(e,i):
    if i['type'] not in [e['type'], *e.get('extraTypes',[])] or e['phase']!=1:
        return False
    kind = e.get('enchantType',0)
    if kind==1 and i.get('handType')!=4 or kind==4 and i.get('weaponType')!=8:
        return False
    if kind==2 or ((kind==5) != (i.get('weaponType')==5)) or i['type']==14:
        return False
    return True


@lru_cache(maxsize=None)
def enchants_for(iid):
    i=load_items()[iid]['raw']
    return {e['effectId'] for e in document()['enchants'] if enchant_ok(e,i)}


def validate_gear(items, include_optional=True):
    """A complete WoWSims EquipmentSpec.items list, ending empty slots may be omitted."""
    if len(items)>17:
        return ['too many slots']
    errors=[]
    unique=set()
    cats=set()
    choices=[]
    lookup=load_items()
    allowed=SAFE if include_optional else {'default'}
    for idx, spec in enumerate(items):
        iid=spec.get('id')
        if not iid:
            continue
        r=lookup.get(iid)
        if not r:
            errors.append(f'{iid}: not a Druid item')
            continue
        i=r['raw']
        if r['pool'] not in allowed:
            errors.append(f"{iid}: {r['pool']}")
        if SLOT_TYPES[idx]!=i.get('type') or idx==14 and i.get('handType')==3 or idx==15 and i.get('weaponType')!=5:
            errors.append(f'{iid}: invalid slot {idx}')
        if i.get('unique') and iid in unique:
            errors.append(f'{iid}: unique')
        unique.add(iid)
        c=i.get('limitCategory')
        if c and c in cats:
            errors.append(f'{iid}: limit category {c}')
        cats.add(c)
        suffix=spec.get('randomSuffix',0)
        if suffix and suffix not in i.get('randomSuffixOptions',[]):
            errors.append(f'{iid}: invalid suffix {suffix}')
        if not suffix and i.get('randomSuffixOptions'):
            errors.append(f'{iid}: suffix selection required')
        if spec.get('enchant') and spec['enchant'] not in enchants_for(iid):
            errors.append(f"{iid}: invalid enchant {spec['enchant']}")
        if spec.get('upgradeStep') or spec.get('reforging'):
            errors.append(f'{iid}: unvalidated item variant')
        routes=[a for a in r['routes'] if a['status'] in allowed]
        if routes and all('quest' in a['source'] for a in routes):
            choices.append((iid,{a['source']['quest']['id'] for a in routes}))
    if len(items)>15 and items[15].get('id') and lookup.get(items[14].get('id'),{}).get('raw',{}).get('handType')==4:
        errors.append('two-handed weapon with off-hand')
    # Distinct eligible quest per one-time choice. A repeatable or multi-reward quest requires new evidence.
    def assign(n,used):
        if n==len(choices):
            return True
        return any(assign(n+1,used|{q}) for q in choices[n][1]-used)
    if not assign(0,set()):
        errors.append('mutually exclusive or duplicate one-time quest rewards')
    return errors


if __name__ == '__main__':
    print(json.dumps(generate(),indent=2))
