"""Compare the published Sharpie WoWSims fork to the lab on common exact inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import hashlib
import math
import os
from pathlib import Path
import subprocess
import tempfile

from evolution import engine, HERE, TREE
from engine import CLI, LOCK, load, only_player, request, write
from study import bonus
from talents import Trees

FORK_COMMIT = '51c67d6eec05405fab3d8d2cb74615d0c8ec263d'
COMMON_ITEMS = {0: 226792, 2: 226790, 5: 226788, 9: 226794, 14: 19323}
STEPS = {'agility': 20, 'strength': 20, 'attack-power': 40, 'crit': 28, 'hit': 20,
         'expertise': 20, 'haste': 20, 'weapon-dps': 5, 'feral-skill': 5}


def run_cli(binary, payload):
    with tempfile.TemporaryDirectory() as tmp:
        src, result = Path(tmp)/'request.json', Path(tmp)/'result.json'
        data = engine.bytes_json(payload)
        src.write_bytes(data)
        proc = subprocess.run([binary, 'sim', '--infile', src, '--outfile', result], capture_output=True, text=True,
                              timeout=300, env={**os.environ, 'GOMAXPROCS': '1'})
        raw = load(result) if result.exists() and proc.returncode == 0 else None
        if not raw or raw.get('error') or not raw.get('raidMetrics'):
            return dict(status='error', exit=proc.returncode, error=(raw or {}).get('error'),
                        diagnostic=proc.stderr.splitlines()[:2])
        player = only_player(raw['raidMetrics'])
        row = engine.compact(raw, payload, hashlib.sha256(data).hexdigest())
        for field in ('warnings', 'engine_commit', 'request'):
            row.pop(field, None)
        row['tank'] = dict(death=player.get('chanceOfDeath'), dtps=player.get('dtps', {}).get('avg'))
        return dict(status='ok', **row, diagnostics=proc.stderr.splitlines()[:4])


def shared_requests():
    base = request('--', gear='fresh', buffs='solo', apl={'type': 'TypeAPL', 'priorityList': [
          {'action': {'castSpell': {'spellId': {'spellId': 9850, 'rank': 5}}}}]}, iterations=20000)
    player = only_player(base['raid'])
    player['equipment'] = {'items': [{'id': COMMON_ITEMS[i]} if i in COMMON_ITEMS else {} for i in range(17)]}
    player['consumables'] = {}
    player['feralCatDruid']['options'] = {}
    variants = {'shared-control': base}
    for key in ('attack-power', 'agility', 'strength', 'crit', 'hit', 'expertise'):
        case = deepcopy(base)
        bonus(case, key, STEPS[key])
        variants['shared-' + key] = case
    three = deepcopy(base)
    only_player(three['raid'])['equipment']['items'][9] = {}
    variants['shared-feralheart-three'] = three
    for label, slots in {'gloves': {6: 15063}, 'legs': {8: 15062}, 'pair': {6: 15063, 8: 15062}}.items():
        case = deepcopy(base)
        for i, item_id in slots.items():
            only_player(case['raid'])['equipment']['items'][i] = {'id': item_id}
        variants['shared-devilsaur-' + label] = case
    return variants


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--fork', required=True, type=Path)
    args.add_argument('--fork-cli', required=True, type=Path)
    opt = args.parse_args()
    engine.verify()
    rev = subprocess.check_output(['git', '-C', opt.fork, 'rev-parse', 'HEAD'], text=True).strip()
    if rev != FORK_COMMIT:
        raise ValueError(f'Unreviewed fork revision {rev}')
    fork_tree = Trees(opt.fork/'ui/sim/talents/trees/druid.json')
    variants = {**shared_requests(), 'mission-001-original': load(HERE.parent/'profiles/reference-cat.json')}
    by_engine = {LOCK['engine_commit']: CLI, rev: opt.fork_cli}
    with ThreadPoolExecutor(2) as pool:
        jobs = {(rev, label): pool.submit(run_cli, binary, payload)
                for rev, binary in by_engine.items() for label, payload in variants.items()}
        results = {key: job.result() for key, job in jobs.items()}
    comparisons = []
    item_audit = {}
    original_gear = only_player(variants['mission-001-original']['raid'])['equipment']['items']
    for tag, source in [('lab', engine.SOURCE), ('sharpie', opt.fork)]:
        ids = {r['id'] for r in load(source/'assets/database/db.json')['items']}
        item_audit[tag] = {str(i): i in ids for i in [*COMMON_ITEMS.values(), *(g['id'] for g in original_gear if g.get('id'))]}
    for label, req in variants.items():
        left, right = results[LOCK['engine_commit'], label], results[rev, label]
        row = dict(label=label, request=req, engines={LOCK['engine_commit']: left, rev: right})
        if left['status'] == right['status'] == 'ok':
            # RNG internals are not expected to match across these engine revisions.
            row['cross_engine_delta_dps'] = right['mean'] - left['mean']
            row['independent_ci95_halfwidth_dps'] = 1.96 * math.hypot(left['sd'], right['sd']) / math.sqrt(left['iterations'])
            if label.removeprefix('shared-') in STEPS:
                stat = label.removeprefix('shared-')
                row['dps_per_unit'] = {}
                for commit, value in ((LOCK['engine_commit'], left), (rev, right)):
                    control = results[commit, 'shared-control']
                    delta, ci = engine.paired([(1, value), (-1, control)])
                    row['dps_per_unit'][commit] = dict(value=delta/STEPS[stat], ci95_halfwidth=ci/STEPS[stat])
        comparisons.append(row)
    internal = {}
    for rev in by_engine:
        cases = [results[rev, key] for key in ('shared-devilsaur-pair', 'shared-devilsaur-gloves', 'shared-devilsaur-legs', 'shared-control')]
        if all(r['status']=='ok' for r in cases):
            value, ci = engine.paired(list(zip((1, -1, -1, 1), cases, strict=True)))
            internal[rev] = dict(devilsaur_pair_interaction_dps=value, ci95_halfwidth=ci)
    tree_delta = {t.key: {'lab_index': i, 'fork_index': fork_tree.by_key.get(t.key)} for i,t in enumerate(TREE.talents)
                  if i != fork_tree.by_key.get(t.key)}
    for row in comparisons:
        for result in row['engines'].values():
            result.pop('samples', None)
    write(HERE/'sharpie-engine-benchmark.json', dict(schema_version=1, lab_commit=LOCK['engine_commit'],
          fork_commit=FORK_COMMIT, lab_patch=LOCK['game_patch'], comparisons=comparisons,
          item_id_availability=item_audit, shifted_talent_indices=tree_delta, paired_within_engines=internal))
    for row in comparisons:
        print(row['label'], [(k[:7], v.get('mean', v.get('diagnostic'))) for k,v in row['engines'].items()], flush=True)


if __name__ == '__main__':
    main()
