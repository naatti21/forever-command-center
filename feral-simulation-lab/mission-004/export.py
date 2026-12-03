"""Export read-only Druid talent orders, local stat weights, and equipment."""
import argparse
from itertools import groupby
import json
import math
from pathlib import Path
import re
import subprocess
import sys

from legacy import HERE, PATHS, level_of_point

LAB = HERE.parent
ENGINE_LOCK = LAB / 'mission-002' / 'ENGINE_LOCK.json'
ENGINE_TREE = LAB / '.engine/mission-002/ui/sim/talents/trees/druid.json'
PAWN = {'agility': 'Agility', 'strength': 'Strength', 'attack-power': 'Ap', 'crit': 'CritRating',
        'hit': 'HitRating', 'expertise': 'ExpertiseRating', 'haste': 'HasteRating', 'weapon-dps': 'MeleeDps'}
# SGJ stores weights for these stats per percentage point and divides gear's rating during evaluation.
RATING_PER_PERCENT = {'crit': 14, 'hit': 10, 'expertise': 10, 'haste': 10}
CODEX_LOOT = {'agility': 'agi', 'strength': 'str', 'attack-power': 'ap', 'crit': 'crit',
              'hit': 'hit', 'haste': 'haste'}
SGJ_SLOTS = ('HeadSlot', 'NeckSlot', 'ShoulderSlot', 'BackSlot', 'ChestSlot', 'WristSlot', 'HandsSlot',
             'WaistSlot', 'LegsSlot', 'FeetSlot', 'Finger0Slot', 'Finger1Slot', 'Trinket0Slot', 'Trinket1Slot',
             'MainHandSlot', 'SecondaryHandSlot', 'RangedSlot')


def roll_hash(data, modulo, start):
    for byte in data.encode():
        start = (start * 31 + byte) % modulo
    return start


def base36(value, width):
    chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    result = ''
    for _ in range(width):
        value, digit = divmod(value, 36)
        result = chars[digit] + result
    if value:
        raise ValueError('Base36 field overflow')
    return result


def read_codex_tree(checkout):
    source = json.dumps(str(checkout.resolve() / 'TalentTreeData.lua'))
    lua = f'''local ns={{}}
assert(loadfile({source}))("Offline", ns)
for _, t in ipairs(ns.talentTrees.DRUID.talents) do
  print(table.concat({{t.name,t.tab,t.row,t.col,t.max,table.concat(t.prereq, "|")}}, "\\t"))
end
'''
    rows = subprocess.run([sys.executable, HERE / 'lua_runner.py'], input=lua, capture_output=True, text=True, check=True).stdout
    return [dict(name=name, tab=int(tab), row=int(row), col=int(col), max_rank=int(rank),
                 prerequisite_names=prereq.split('|') if prereq else [])
            for name, tab, row, col, rank, prereq in (line.split('\t') for line in rows.splitlines())]


def validate_path(path, engine_tree):
    if not 1 <= len(path) <= 51:
        raise ValueError('A leveling path must contain 1–51 points')
    all_nodes = {}
    for tab, tree in enumerate(engine_tree, 1):
        nodes = tree['talents']
        cells = {(n['location']['rowIdx'], n['location']['colIdx']): n['fieldName'] for n in nodes}
        for i, t in enumerate(nodes, 1):
            pos = t['location']
            prereq = t.get('prereqLocation')
            requirement = cells[prereq['rowIdx'], prereq['colIdx']] if prereq else None
            all_nodes[t['fieldName']] = dict(name=t['fancyName'], spell=t['spellId'], definition=t['definitionId'],
                                             tab=tab, index=i, row=pos['rowIdx']+1, col=pos['colIdx']+1,
                                             max_rank=t['maxPoints'], prerequisite=requirement)
    ranks = {}
    for number, step in enumerate(path, 1):
        node = all_nodes[step['key']]
        key = step['key']
        rank = ranks.get(key, 0) + 1
        lower = sum(r for k, r in ranks.items() if all_nodes[k]['tab'] == node['tab'] and all_nodes[k]['row'] < node['row'])
        prerequisite = node['prerequisite']
        if (step['order'] != number or step['talent_id'] != node['spell'] or step['name'] != node['name']
                or step['rank'] != rank or rank > node['max_rank'] or lower < (node['row']-1)*5
                or (prerequisite and ranks.get(prerequisite, 0) < all_nodes[prerequisite]['max_rank'])):
            raise ValueError(f'Illegal or mismatched talent at point {number}: {key}')
        ranks[key] = rank
        yield dict(key=key, rank=rank, order=number, **node)


def build_string(points, engine_tree):
    ranks = {p['key']: p['rank'] for p in points}
    return '-'.join(''.join(str(ranks.get(t['fieldName'], 0)) for t in group['talents']).rstrip('0') for group in engine_tree)


def codex_code(points, tree):
    by_name = {row['name']: (index, row) for index, row in enumerate(tree, 1)}
    slots = []
    for p in points:
        if p['name'] not in by_name:
            raise ValueError(f"Talent missing from installed Codex source tree: {p['name']}")
        index, node = by_name[p['name']]
        if any(node[key] != p[key] for key in ('tab', 'row', 'col', 'max_rank')):
            raise ValueError(f"Codex coordinate or rank mismatch: {p['name']}")
        slots.append(index)
    seal = base36(roll_hash(''.join(t['name'] for t in tree), 36**4, 0), 4)
    runs = ''.join(base36(i, 2) + base36(len(list(group)), 1) for i, group in groupby(slots))
    return f'LC1-DRUID-{seal}-{runs}'


def weights_payload(path):
    record = json.loads(path.read_text())
    engine = json.loads(ENGINE_LOCK.read_text())
    if record.get('engine_commit') != engine['engine_commit'] or record.get('game_patch') != engine['game_patch']:
        raise ValueError('Stat weights must match current pinned engine and patch')
    weights = record['dps_per_unit']
    if set(weights) - (PAWN.keys() | {'feral-skill'}):
        raise ValueError('Unknown stat in weights')
    if any(type(n) not in (int, float) or not math.isfinite(n) for n in weights.values()):
        raise ValueError('Weights must be finite numbers')
    return weights


def pawn_string(name, weights, sgj=False):
    if not re.fullmatch(r'[A-Za-z0-9 _-]{1,60}', name):
        raise ValueError('Use a profile name with simple ASCII letters, numbers, spaces, underscores or hyphens')
    fields = [f'{token}={weights[key] * (RATING_PER_PERCENT.get(key, 1) if sgj else 1):.8f}'
              for key, token in PAWN.items() if weights.get(key)]
    if not fields:
        raise ValueError('No supported nonzero Pawn coefficients')
    return f'( Pawn: v1: "{name}": ' + ', '.join(fields) + ' )'


def codex_loot_code(name, weights):
    if not re.fullmatch(r'[A-Za-z0-9 _]{1,32}', name):
        raise ValueError('Use ASCII letters, numbers, spaces or underscores in the Codex label')
    fields = []
    for key, token in CODEX_LOOT.items():
        if key in weights:
            value = weights[key]
            if not 0 <= value <= 10000:
                raise ValueError(f'Codex cannot store {key} weight {value}')
            fields.append(f'{token}={value:.8f}')
    payload = ';'.join([name, *fields, 'feral=1'])
    return f'LCL1-DRUID-{payload}-{roll_hash(payload, 65521, 1)}'


def gear_links(items, link_fields):
    if len(items) != len(SGJ_SLOTS):
        raise ValueError('Expected exactly 17 WoWSims slots')
    fields = []
    for slot, item in zip(SGJ_SLOTS, items, strict=True):
        if not item:
            continue
        if not item.get('id') or set(item) - {'id', 'enchant', 'randomSuffix'}:
            raise ValueError(f'Unsupported item representation in {slot}')
        values = [item['id']]
        if link_fields:
            values.extend([item.get('enchant') or 0, 0, 0, 0, 0, item.get('randomSuffix') or 0])
        elif item.get('enchant') or item.get('randomSuffix'):
            raise ValueError('Gear includes enchants or suffixes; inspect or opt in to unverified item-link fields')
        if any(type(v) is not int or v < 0 for v in values):
            raise ValueError(f'Invalid item link field in {slot}')
        fields.append(f'{slot}=item:' + ':'.join(str(v) for v in values))
    return '&'.join(['SGJ:1', *fields])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    talent = sub.add_parser('talent')
    talent.add_argument('path')
    talent.add_argument('--format', choices=('wowsims', 'order', 'names', 'codex'), default='wowsims')
    talent.add_argument('--talented', type=int, default=0)
    talent.add_argument('--codex-source', type=Path)
    weights = sub.add_parser('weights')
    weights.add_argument('source', type=Path)
    weights.add_argument('--format', choices=('pawn', 'sgj', 'codex'), default='pawn')
    weights.add_argument('--name', default='FCC Feral 60')
    gear = sub.add_parser('gear')
    gear.add_argument('source', type=Path)
    gear.add_argument('--format', choices=('wowsims', 'sgj-lab'), default='wowsims')
    gear.add_argument('--item-link-fields', action='store_true')
    args = parser.parse_args()
    if args.operation == 'talent':
        engine_tree = json.loads(ENGINE_TREE.read_text())
        path = json.loads(PATHS.read_text())['paths'][args.path]
        points = list(validate_path(path, engine_tree))
        if args.format == 'wowsims':
            print(build_string(points, engine_tree))
        elif args.format == 'names':
            print('\n'.join(p['name'] for p in points))
        elif args.format == 'order':
            print(json.dumps([dict(p, level=level_of_point(p['order'], args.talented)) for p in points], indent=2))
        else:
            if args.codex_source is None:
                parser.error('--codex-source is required')
            print(codex_code(points, read_codex_tree(args.codex_source)))
    elif args.operation == 'weights':
        values = weights_payload(args.source)
        print(codex_loot_code(args.name, values) if args.format == 'codex' else pawn_string(args.name, values, sgj=args.format == 'sgj'))
    else:
        profile = json.loads(args.source.read_text())
        if args.format == 'wowsims':
            print(json.dumps(profile, indent=2))
        else:
            print(gear_links(profile['items'], args.item_link_fields))


if __name__ == '__main__':
    main()
