"""Measure exportable local weights with paired level-60 perturbations."""
from copy import deepcopy

from benchmark import STEPS
from evolution import BASE, HERE, engine
from engine import LOCK, evaluate, paired, read_cache, request, write
from rotations import apl
from study import bonus


def main():
    engine.verify()
    engine.CACHE = HERE / 'weight-runs'
    control = request(BASE, gear='prebis', apl=apl(), iterations=20000)
    cases = {'control': control}
    for key, step in STEPS.items():
        candidate = deepcopy(control)
        bonus(candidate, key, step)
        cases[key] = candidate
    results = evaluate(cases)
    baseline = read_cache(results.pop('control'))
    rows = {}
    for stat, path in results.items():
        result = read_cache(path)
        value, ci = paired([(1, result), (-1, baseline)])
        rows[stat] = dict(dps_per_unit=value/STEPS[stat], ci95_halfwidth=ci/STEPS[stat],
                          delta_dps=value, step=STEPS[stat], run=result['id'])
    write(HERE/'export-stat-weights.json', dict(schema_version=1, engine_commit=LOCK['engine_commit'],
        game_patch=LOCK['game_patch'], context='Mission 003 prebis raid rear 180s Adaptive',
        units='DPS per stat point, per rating point (Crit/Hit/Expertise/Haste), per equipped weapon DPS, per Feral skill',
        iterations=baseline['iterations'], seed=baseline['seed'], control_run=baseline['id'], control_dps=baseline['mean'],
        dps_per_unit={name: row['dps_per_unit'] for name, row in rows.items()}, statistics=rows))


if __name__ == '__main__':
    main()
