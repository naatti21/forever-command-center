"""Screen and confirm concrete 51-point swaps on the pinned simulator."""
from collections import defaultdict
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'mission-002'))
import engine
from engine import LOCK, evaluate, only_player, paired, read_cache, request, verify, write
from rotations import scheduled_movement, tuned
from study import SLOTS, replace
from talents import TREE

BASE = '050022-55000032023012125001-055'
SWAPS = {
    'furor-swiftness': ('furor', 'feralSwiftness', 2),
    'reach-swiftness': ('naturesReach', 'feralSwiftness', 2),
    'reach-hide-1': ('naturesReach', 'thickHide', 1),
    'reach-hide-2': ('naturesReach', 'thickHide', 2),
    'reach-shapeshifter': ('naturesReach', 'naturalShapeshifter', 2),
    'shred-hide-1': ('shreddingAttacks', 'thickHide', 1),
    'shred-hide-3': ('shreddingAttacks', 'thickHide', 3),
    'savage-hide': ('savageFury', 'thickHide', 2),
}
CONTEXTS = {
    'fresh-dungeon': dict(gear='fresh', buffs='dungeon', duration=60),
    'dungeon-short-front': dict(gear='dungeon', duration=30, buffs='dungeon', facing='front'),
    'prebis-rear': dict(),
    'prebis-front': dict(facing='front'),
    'prebis-movement': dict(movement=True),
    'prebis-hit15': dict(stats=(('hit', 15),)),
    'prebis-hit30': dict(stats=(('hit', 30),)),
    'prebis-hit45': dict(stats=(('hit', 45),)),
    'prebis-hit60': dict(stats=(('hit', 60),)),
    'prebis-hit60-crit56-exp40': dict(stats=(('hit', 60), ('crit', 56), ('expertise', 40))),
    'prebis-hit60-movement': dict(stats=(('hit', 60),), movement=True),
    'devilsaur-rear': dict(items={'hands': 15063, 'legs': 15062}),
}


def builds():
    base = TREE.decode(BASE)
    yield 'control', BASE
    for label, (old, new, quantity) in SWAPS.items():
        donor, recipient = TREE.by_key[old], TREE.by_key[new]
        draft = TREE.changed(TREE.changed(base, donor, base[donor] - quantity), recipient, base[recipient] + quantity)
        if not TREE.legal(draft, full=True):
            raise ValueError(f'Illegal talent swap: {label}')
        yield label, TREE.encode(draft)


def prepare(build, context, rotation, iterations):
    settings = CONTEXTS[context]
    opts = {key: value for key, value in settings.items() if key not in ('movement', 'items')}
    apl = tuned(rotation, 'default')
    if settings.get('movement'):
        apl = scheduled_movement(apl, (20, 50, 80, 110, 140, 170))
    req = request(build, iterations=iterations, apl=apl, **opts)
    if items := settings.get('items'):
        player = only_player(req['raid'])
        player['equipment'] = replace(player['equipment'], items, keep_enchant=True)
    return req


def choices(context, label):
    if CONTEXTS[context].get('facing') == 'front':
        return ('claw', 'bite')
    return ('adaptive', 'clearcast-shred') if label.startswith('shred') else ('adaptive', 'bite')


def effect(name, rotation, baseline, row):
    dp, ci = paired([(1, row), (-1, baseline)])
    return dict(swap=name, rotation=rotation, control_run=baseline['id'], run=row['id'],
                dps=row['mean'], control_dps=baseline['mean'], delta_dps=dp, ci95_halfwidth_dps=ci,
                delta_pct=dp / baseline['mean'] * 100, ci95_halfwidth_pct=ci / baseline['mean'] * 100,
                iterations=row['iterations'], seed=row['seed'], resources=row['resources'], oom_seconds=row['oom_seconds'])


def main():
    verify()
    engine.CACHE = HERE / 'evolution-runs'
    by_label = dict(builds())
    screened = evaluate({(context, label, name): prepare(build, context, name, 1000)
                         for context in CONTEXTS for label, build in by_label.items() for name in choices(context, label)})
    ranking = defaultdict(list)
    all_screened = defaultdict(list)
    for (context, label, rotation), result_path in screened.items():
        record = read_cache(result_path)
        all_screened[context].append(dict(build=label, rotation=rotation, dps=record['mean'], run=record['id']))
    refinements = {}
    primary = {'prebis-rear': ('reach-hide-1', 'reach-hide-2'), 'prebis-hit15': ('reach-hide-1', 'reach-hide-2'),
               'prebis-hit30': ('reach-hide-1', 'reach-hide-2'), 'prebis-hit45': ('reach-hide-2', 'reach-shapeshifter'),
               'prebis-hit60': ('reach-hide-2', 'reach-shapeshifter'),
               'prebis-movement': ('furor-swiftness',), 'prebis-hit60-movement': ('reach-swiftness',),
               'prebis-hit60-crit56-exp40': ('reach-hide-2', 'reach-shapeshifter'),
               'prebis-front': ('shred-hide-3',), 'devilsaur-rear': ('reach-hide-2',)}
    for context in CONTEXTS:
        leaders = {}
        for label in by_label:
            leaders[label] = max((read_cache(screened[context, label, r])['mean'], r) for r in choices(context, label))
        ranked = sorted(leaders, key=lambda label: (-leaders[label][0], label))
        confirmed = {'control', *ranked[:2], *primary.get(context, ())}
        ctx = all_screened[context]
        ctx.sort(key=lambda result: -result['dps'])
        for label in sorted(confirmed):
            _, rotation = leaders[label]
            refinements[context, label] = prepare(by_label[label], context, rotation, 20000)
        ranking[context] = leaders
    confirmed = evaluate(refinements)
    summaries = {}
    for context, settings in CONTEXTS.items():
        ref = read_cache(confirmed[context, 'control'])
        rows = [effect(label, ranking[context][label][1], ref, read_cache(case))
                for (other, label), case in confirmed.items() if other == context]
        summaries[context] = dict(settings=settings, screen=all_screened[context],
                                  confirmed=sorted(rows, key=lambda row: -row['dps']))
    write(HERE / 'talent-evolution.json', dict(schema_version=1, engine_commit=LOCK['engine_commit'],
          game_patch=LOCK['game_patch'], build_strings=by_label, rank_swaps=SWAPS, contexts=summaries,
          confidence_method='95% normal interval of paired per-iteration difference',
          screening_iterations=1000, confirmation_iterations=20000))


if __name__ == '__main__':
    main()
