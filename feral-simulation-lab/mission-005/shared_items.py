"""Paritetut hankintavaihtoehdot lukituissa Cat- ja Bear-varusteissa."""
import hashlib
import gzip
import json
import math
from pathlib import Path
import statistics

from runtime import engine
import bear_optimizer as bear
import cat_optimizer as cat
from universe import validate_gear

HERE = Path(__file__).resolve().parent
RUNS = HERE / 'acquisition-runs'
# Same ItemSpec, including its enchant, can be worn in either complete set.
OPTIONS = {
    'control': None,
    'mark-common': (1, 15411, 904),
    'pendant-common': (1, 22340, 904),
    'darkmoon-common': (1, 19491, 904),
    'bonecrusher-impact': (14, 18420, 1896),
    'bonecrusher-agility': (14, 18420, 2646),
}
STAGES = [('screen', 1000, 815001), ('confirm', 20000, 852001), ('holdout', 20000, 912001)]


def measure(req):
    key = hashlib.sha256(engine.LOCK['engine_commit'].encode() + b'\0' + engine.bytes_json(req)).hexdigest()
    f = RUNS / (key + '.json.gz')
    if not f.exists():
        bear.archive(f, req)
    with gzip.open(f, 'rt') as src:
        data = json.load(src)
    unit = engine.only_player(data['result']['raidMetrics'])
    metrics = {m:bear.measurements(data, m) for m in ['dps','threat','dtps','tmi']}
    return key, unit.get('chanceOfDeath'), metrics


def main():
    engine.verify()
    assert engine.load(HERE / 'gate/replays.json')['status'] == 'pass'
    RUNS.mkdir(exist_ok=True)
    records = []
    for stage, n, seed in STAGES:
        for role in ('cat', 'bear'):
            for name, item in OPTIONS.items():
                req = (cat.make_request(cat.Candidate(), cat.MAIN, seed, n) if role == 'cat' else
                       bear.payload(bear.Config(), 'raid-mt', stage))
                req['simOptions'].update(iterations=n, randomSeed=str(seed))
                if item:
                    slot, item_id, enchant = item
                    engine.only_player(req['raid'])['equipment']['items'][slot] = {'id':item_id,'enchant':enchant}
                errors = validate_gear(engine.only_player(req['raid'])['equipment']['items'])
                if errors:
                    raise ValueError(errors)
                run, death, metrics = measure(req)
                if name == 'control':
                    base_run, base = run, metrics
                diffs = {}
                for m in (('dps',) if role=='cat' else ('dps','threat','dtps','tmi')):
                    d = [v-b for v,b in zip(metrics[m],base[m],strict=True)]
                    diffs[m] = {'mean':statistics.fmean(metrics[m]), 'delta':statistics.fmean(d),
                                'paired_ci95_halfwidth':1.96*statistics.stdev(d)/math.sqrt(n)}
                records.append(dict(role=role, context=cat.MAIN if role=='cat' else 'raid-mt', option=name,
                                    trial=stage, iterations=n, seed=seed, run=run, control_run=base_run,
                                    item_spec=item, metrics=diffs, death_probability=death if role=='bear' else None))
            print(role,stage,flush=True)
    engine.write(HERE / 'shared-item-trials.json',dict(schema_version=1,engine_commit=engine.LOCK['engine_commit'],
                  game_patch=engine.LOCK['game_patch'], records=records,
                  design='Ennalta määrätyt yhden slotin vaihdot. Eri roolien täydet kontrollivarusteet ja APL on tallennettu pyyntöihin.'))
    

if __name__ == '__main__':
    main()
