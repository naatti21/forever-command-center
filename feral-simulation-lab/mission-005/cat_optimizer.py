"""Reproducible, bounded multi-start Cat search and locked, paired holdouts."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, asdict, replace as evolve
from functools import lru_cache
import argparse
import hashlib
import json
import math
from pathlib import Path
import random

from runtime import engine
from rotations import tuned, multidot, scheduled_movement
from study import SLOTS, GEAR_TYPES, replace
from talents import TREE, multi_point_neighbors

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
BASE = '050022-55000032023012125001-055'
SCREEN, CONFIRM, HOLDOUT = 510005, 610005, 710005
MAIN = 'raid-rear-180'
CONTEXTS = {
    MAIN: dict(), 'raid-front-180': dict(facing='front'),
    'raid-movement-180': dict(movement=[20, 50, 80, 110, 140, 170]),
    'raid-burst-15': dict(duration=15), 'raid-burst-30': dict(duration=30),
    'raid-sustain-120': dict(duration=120), 'raid-sustain-300': dict(duration=300),
    'dungeon-single-60': dict(duration=60, buffs='dungeon', level=62, armor=3000, mob='Humanoid'),
    'dungeon-three-30': dict(duration=30, buffs='dungeon', level=61, armor=3000, mob='Humanoid', targets=3),
    **{f'raid-{mob.lower()}-180': dict(mob=mob) for mob in
       ('Undead', 'Beast', 'Elemental', 'Humanoid', 'Dragonkin', 'Mechanical', 'Giant')},
}


@lru_cache(maxsize=1)
def db_items():
    return {i['id']: i for i in engine.load(engine.SOURCE / 'assets/database/db.json')['items']}


def gear_roster():
    optional = engine.GEAR['no-pvp']
    nodmf = replace(optional, {'neck':15411}, keep_enchant=True)
    nohalf = engine.GEAR['easy']
    dungeon = replace(engine.GEAR['dungeon'], dict(shoulder=14503, chest=13944, hands=13957, legs=12963))
    # Dungeon-only refers to worn items, with the same external enchants in every family.
    for slot, old in zip(dungeon['items'], optional['items'], strict=True):
        if slot and 'enchant' in old:
            slot['enchant'] = old['enchant']
    hitset = replace(dungeon, dict(head=13404, shoulder=12927, wrist=12966, neck=22340,
                                    feet=22231), keep_enchant=True)
    values = dict(optional=optional, nodmf=nodmf, easy=nohalf, dungeon=dungeon,
                  hit=hitset, wolf=replace(nodmf, {'head':8345}, True),
                  devilsaur=replace(nodmf, dict(hands=15063, legs=15062), True),
                  storm=replace(nodmf, dict(chest=15056, shoulder=15058, hands=21278, legs=15057), True))
    return values


GEARS = gear_roster()


def swap(text, donor, receiver, amount):
    values = list(TREE.decode(text))
    values[TREE.by_key[donor]] -= amount
    values[TREE.by_key[receiver]] += amount
    if not TREE.legal(values, full=True):
        raise ValueError(f'Illegal swap {text}, {donor}, {receiver}, {amount}')
    return TREE.encode(values)


BUILDS = dict(control=BASE, mobility=swap(BASE,'furor','feralSwiftness',2),
              capped=swap(BASE,'naturesReach','naturalShapeshifter',2),
              front=swap(BASE,'shreddingAttacks','thickHide',3),
              guard=swap(BASE,'naturesReach','thickHide',2),
              crit=swap(BASE,'bloodFrenzy','thickHide',2))
ROTATIONS = {
    'adaptive': ('adaptive','default'), 'bleed-pool': ('bleed','pool'),
    'bite-cycle': ('bite','cycle'), 'claw': ('claw','default'),
    'multidot': ('adaptive','default'), 'clearcast': ('clearcast-shred','default'),
}


@dataclass(frozen=True, order=True)
class Candidate:
    family: str = 'optional'
    build: str = BASE
    apl: str = 'adaptive'
    weapon: int = 0  # 0 preserves the family's own weapon.
    enchant: int = 1896
    swaps: tuple = ()

    @property
    def key(self):
        return hashlib.sha256(engine.bytes_json(asdict(self))).hexdigest()[:18]

    def gear(self):
        changes = dict(self.swaps)
        if self.weapon:
            changes['main_hand'] = self.weapon
        g = replace(GEARS[self.family], changes, keep_enchant=True)
        g['items'][14]['enchant'] = self.enchant
        return g


@lru_cache(maxsize=1024)
def legal_gear(encoded):
    """The search only admits named Alliance-eligible, phase-1, source-audited rows."""
    equipment = json.loads(encoded)['items']
    ids = [row['id'] for row in equipment if row]
    quests = set()
    for slot, input_row in enumerate(equipment):
        if not input_row:
            continue
        i = db_items()[input_row['id']]
        if (i['type'] != GEAR_TYPES[slot] or i.get('armorType',0)>2 or i.get('reqLvl',0)>60
                or i.get('phase',1)>1 or i.get('classAllowlist') and 11 not in i['classAllowlist']
                or i.get('factionRestriction')==2 or i.get('unique') and ids.count(i['id'])>1):
            raise ValueError(f'Illegal equipment {i["id"]} in {SLOTS[slot]}')
        if slot == 14 and (i.get('weaponType') not in (2,3,4,6,7,8) or i.get('handType')!=4):
            raise ValueError('Search weapon is not a Druid two-hander')
        if slot == 16 and i.get('rangedWeaponType') != 6:
            raise ValueError('Non-Idol relic')
        # Whitelisted token vendors are Deliana (Alliance T0.5) and Pix Xizzix.
        sources = [x for x in i.get('sources',[]) if next(iter(x.values())).get('faction')!=2]
        if not any('crafted' in x or 'quest' in x or x.get('drop',{}).get('difficulty')==1 or
                   x.get('soldBy',{}).get('npcId') in (230319,227853) for x in sources):
            raise ValueError(f'No eligible source {i["id"]}')
        quest_ids = {x['quest']['id'] for x in sources if 'quest' in x}
        if quest_ids and len(quest_ids) == len(sources):
            if quests.intersection(quest_ids):
                raise ValueError(f'Possible mutually exclusive quest rewards {i["id"]}')
            quests.update(quest_ids)
    return True


def make_request(c, context, seed=SCREEN, iterations=1000):
    if not TREE.legal(TREE.decode(c.build), full=True):
        raise ValueError(c.build)
    gear = c.gear()
    legal_gear(engine.bytes_json(gear))
    e = CONTEXTS[context]
    rotation = tuned(*ROTATIONS[c.apl])
    if c.apl == 'multidot':
        rotation = multidot(rotation)
    if 'movement' in e:
        rotation = scheduled_movement(rotation,e['movement'],5)
    req = engine.request(c.build, gear='no-pvp', duration=e.get('duration',180),
                         facing=e.get('facing','rear'), buffs=e.get('buffs','raid'), apl=rotation,
                         targets=e.get('targets',1), iterations=iterations, seed=seed)
    engine.only_player(req['raid'])['equipment'] = gear
    for target in req['encounter']['targets']:
        target['level'] = e.get('level',63)
        target['mobType'] = 'MobType' + e.get('mob','Demon')
        target['stats'][27] = e.get('armor',3731)
    return req


def ci(record):
    return dict(run=record['id'], mean=record['mean'], ci95_halfwidth=1.96*record['sd']/math.sqrt(record['iterations']),
                seed=int(record['seed']), iterations=record['iterations'])


def contrast(records, coefficients):
    value, half = engine.paired(list(zip(coefficients, records, strict=True)))
    return dict(delta_dps=value, ci95_halfwidth=half, ci95=[value-half,value+half],
                runs=[r['id'] for r in records], coefficients=coefficients, seed=int(records[0]['seed']))


class Search:
    def __init__(self):
        self.runs = {}
        self.log = []
        self.saved = {}
        self.provenance = []

    def evaluate(self, cases, stage, seed=SCREEN, n=1000):
        batch = sorted(set(cases))
        inputs = {(ctx,c):make_request(c,ctx,seed,n) for ctx,c in batch
                  if (ctx,c,seed,n) not in self.runs}
        if inputs:
            print(stage, len(inputs), flush=True)
            result = engine.evaluate(inputs)
            for (ctx,c),path in result.items():
                self.runs[ctx,c,seed,n] = path
            self.log.append(dict(stage=stage,requested=len(inputs),seed=seed,iterations=n))
        return sorted(batch,key=lambda x:(-self.record(*x,seed,n)['mean'], x))

    def record(self, ctx, c, seed=SCREEN, n=1000):
        return engine.read_cache(self.runs[ctx,c,seed,n])

    def freeze(self, ctx, candidates):
        self.saved.setdefault(ctx,set()).update(candidates)

    def main_search(self):
        families = sorted(GEARS)
        initial = [Candidate(f,BUILDS[b],rotation) for f in families for b in
                   ('control','mobility','capped','crit') for rotation in ('adaptive','bleed-pool')]
        ranked = self.evaluate([(MAIN,c) for c in initial],'multi-start')
        best_by_family = {f:next(c for _,c in ranked if c.family==f) for f in families}
        # Preserve Feralheart, Wolfshead, Devilsaur, Stormshroud and Hit-cap parents regardless of rank.
        variants = []
        for j,(f,parent) in enumerate(best_by_family.items()):
            for rot in ('bite-cycle','clearcast'):
                variants.append(evolve(parent,apl=rot))
            for enchant in (1900,2646,8215,8721):
                variants.append(evolve(parent,enchant=enchant))
            for weap in (22314,18725,12776):
                variants.append(evolve(parent,weapon=weap))
            for build in multi_point_neighbors(TREE.decode(parent.build),2,551+j):
                variants.append(evolve(parent,build=TREE.encode(build),apl='bleed-pool'))
            variants.extend([evolve(parent,build=BUILDS['guard']),evolve(parent,build=BUILDS['front'],apl='claw')])
        self.evaluate([(MAIN,c) for c in variants],'protected-parents')
        beam = self.evaluate([(MAIN,c) for c in initial+variants],'merge')
        for f,parent in best_by_family.items():
            family = [c for _,c in beam if c.family==f]
            # Recombine independently screened weapon, enchant and talent/APL mutations.
            best_weapon = next(c.weapon for c in family if c.weapon or c == parent)
            best_enchant = next(c.enchant for c in family if c.enchant!=1896 or c==parent)
            base = evolve(family[0],weapon=best_weapon,enchant=best_enchant)
            extension = [evolve(base,apl=apl) for apl in ('adaptive','bleed-pool','bite-cycle')]
            extension += [evolve(base,build=build) for build in (BASE,BUILDS['capped'],BUILDS['mobility'])]
            self.evaluate([(MAIN,c) for c in extension],'recombine-'+f)
        allmain = [(ctx,c) for ctx,c,seed,n in self.runs if ctx==MAIN and n==1000 and seed==SCREEN]
        leaders = self.evaluate(allmain,'final-rank')
        must = {leaders[0][1],leaders[1][1],Candidate(),Candidate('dungeon'),Candidate('hit')}
        # Include one representative for acquisition routes even when the unconstrained optimum differs.
        for f in ('optional','nodmf','easy','dungeon','hit','devilsaur'):
            pool = [c for _,c in leaders if c.family==f and
                    (f!='dungeon' or c.weapon!=12776)]  # crafted weapon disqualifies dungeon-only route
            must.add(pool[0])
        self.freeze(MAIN,must)
        return leaders[0][1]

    def secondary(self, rear):
        for ctx in CONTEXTS:
            if ctx==MAIN: continue
            candidates = {rear, Candidate(), evolve(rear,apl='bleed-pool')}
            if ctx=='raid-front-180':
                candidates.update(evolve(rear,build=b,apl=r) for b in (BASE,BUILDS['front'],BUILDS['capped'])
                                  for r in ('claw','adaptive','bite-cycle'))
            elif 'movement' in ctx:
                candidates.update(evolve(rear,build=b,apl=r) for b in (BASE,BUILDS['mobility'])
                                  for r in ('adaptive','bleed-pool','bite-cycle'))
            elif ctx.startswith('dungeon'):
                candidates.update(Candidate('dungeon',b,r) for b in (BASE,BUILDS['mobility'],BUILDS['capped'])
                                  for r in ('adaptive','bleed-pool','multidot') if r!='multidot' or 'three' in ctx)
            elif any(s in ctx for s in ('burst','sustain')):
                candidates.update(evolve(rear,apl=r,enchant=e) for r in ('adaptive','bleed-pool','bite-cycle')
                                  for e in (1896,1900))
            else:
                candidates.update(evolve(rear,weapon=w) for w in (18420,22314,18502))
            ranks = self.evaluate([(ctx,c) for c in candidates],ctx)
            # Secondary contexts have a smaller budget. Lock a subset to independent validation.
            if ctx in ('raid-front-180','raid-movement-180','dungeon-three-30','raid-burst-15','dungeon-single-60'):
                self.freeze(ctx,[ranks[0][1],rear])

    def experiments(self):
        # Prospectively fixed comparisons. Gear, enchant and APL identical between contexts.
        for ctx in (MAIN,'raid-beast-180','raid-undead-180'):
            self.freeze(ctx,[Candidate(weapon=w) for w in (18420,22314)])
        for f in ('optional','hit'):
            self.freeze(MAIN,[Candidate(f,b) for b in (BASE,BUILDS['guard'],BUILDS['capped'])])
        for ctx in (MAIN,'raid-movement-180'):
            self.freeze(ctx,[Candidate(build=b) for b in (BASE,BUILDS['mobility'])])
        for ctx in (MAIN,'raid-front-180'):
            self.freeze(ctx,[Candidate(build=b,apl='claw') for b in (BASE,BUILDS['front'])])

    def archive(self, final=False):
        index=[]
        for (ctx,c,seed,n),path in sorted(self.runs.items()):
            record=engine.read_cache(path)
            index.append(dict(context=ctx,candidate=c.key,**ci(record)))
        engine.write(HERE/'cat-trials.json',dict(schema_version=1, runs=index,
                     candidates={c.key:asdict(c) for _,c,_,_ in self.runs}))
        unique={r['run']:r for r in index}
        engine.write(HERE/'cat-coverage.json',dict(schema_version=1, engine=engine.LOCK['engine_commit'],
                     final=final, stage_counts=self.log, distinct_requests=len(unique),
                     total_iterations=sum(r['iterations'] for r in unique.values()),
                     builds=len({c.build for _,c,_,_ in self.runs}),
                     gear_enchant_combinations=len({engine.bytes_json(c.gear()) for _,c,_,_ in self.runs}),
                     context_counts=dict(Counter(r['context'] for r in index)),
                     seeds=dict(screen=SCREEN,confirm=CONFIRM,holdout=HOLDOUT),
                     coverage='Rajattu monialoitushaku, suojatut setit ja Hit-varusteperhe. Seulonta ei kata gear-universumin karteesista tuloa.'))
        engine.write(HERE/'cat-frozen.json',{ctx:[asdict(c) for c in sorted(rows)] for ctx,rows in self.saved.items()})

    def output(self):
        confirmed={}
        for ctx,candidates in self.saved.items():
            # freeze order by first confirmation; do not reselect based on final holdout.
            ordered=sorted(candidates,key=lambda c:(-self.record(ctx,c,CONFIRM,20000)['mean'],c))
            best=ordered[0]
            rows=[]
            for c in ordered:
                rec=self.record(ctx,c,HOLDOUT,20000)
                rows.append(dict(id=c.key,family=c.family,gear=c.gear(),build=c.build,apl=c.apl,
                    holdout=ci(rec),confirmation=ci(self.record(ctx,c,CONFIRM,20000)),
                    versus_locked_leader=contrast([rec,self.record(ctx,best,HOLDOUT,20000)],[1,-1]),
                    resources=rec['resources'],oom_seconds=rec['oom_seconds']))
            confirmed[ctx]=dict(locked_leader=best.key,candidates=rows)
        output=dict(schema_version=1,spec='Cat',character='Night Elf Druid 60',
              engine_commit=engine.LOCK['engine_commit'],patch=engine.LOCK['game_patch'],
              contexts=confirmed,screen_only_contexts=sorted(set(CONTEXTS)-set(confirmed)),
              run_store='cat-runs/{run}.json.gz',
              confidence='95 % normaalivälit iteraatioparien DPS-eroista. Monen vertailun perhekorjausta ei käytetä.',
              scope='Ehdokasjoukon paras varmistusajossa. Lukittu järjestys, erillinen holdout. Demon oletuskohteena.')
        engine.write(HERE/'cat-bis.json',output)
        events=[]
        def observation(code,title,ctx_l,cat_l,coef,cls):
            records=[self.record(ctx,c,HOLDOUT,20000) for ctx,c in zip(ctx_l,cat_l,strict=True)]
            confirm=[self.record(ctx,c,CONFIRM,20000) for ctx,c in zip(ctx_l,cat_l,strict=True)]
            data=dict(id=code,description=title,kind=cls,contexts=ctx_l,
                candidates=[dict(id=c.key,gear=c.gear(),build=c.build,apl=c.apl) for c in cat_l],
                holdout=contrast(records,coef),confirmation=contrast(confirm,coef),
                engine_commit=engine.LOCK['engine_commit'],patch=engine.LOCK['game_patch'],
                resources=[r['resources'] for r in records])
            events.append(data)
        for ctx in (MAIN,'raid-beast-180','raid-undead-180'):
            observation('harpoon-'+ctx,"Huntsman's Harpoon − Bonecrusher", [ctx]*2,
                [Candidate(weapon=w) for w in (22314,18420)],[1,-1],'within_context_difference')
        for ctx in ('raid-beast-180','raid-undead-180'):
            observation('weapon-by-'+ctx,"Kohdeluokan vaikutus Huntsman's Harpoonin ja Bonecrusherin eroon",
                [ctx,ctx,MAIN,MAIN],[Candidate(weapon=w) for w in (22314,18420,22314,18420)],
                [1,-1,-1,1],'interaction')
        for fam in ('hit','optional'):
            for tag in ('guard','capped'):
                observation(f'natures-reach-{fam}-{tag}',"Nature’s Reach 2/2 → "+('Thick Hide 2/3' if tag=='guard' else 'Natural Shapeshifter 2/3'),
                            [MAIN]*2,[Candidate(fam,BUILDS[tag]),Candidate(fam)],[1,-1],'gear_conditional_swap')
        for ctx in (MAIN,'raid-movement-180'):
            observation('furor-swiftness-'+ctx,'Furor 5/5 → 3/5 + Feral Swiftness 2/2',[ctx]*2,
                        [Candidate(build=BUILDS['mobility']),Candidate()],[1,-1],'encounter_conditional_swap')
        for ctx in (MAIN,'raid-front-180'):
            observation('shred-hide-claw-'+ctx,'Claw APL: Shredding Attacks 3/3 → Thick Hide 3/3',
                       [ctx]*2,[Candidate(build=b,apl='claw') for b in (BUILDS['front'],BASE)],
                       [1,-1],'apl_conditional_swap')
        engine.write(HERE/'cat-findings.json',events)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--screen-only',action='store_true')
    args=parser.parse_args()
    engine.verify()
    if engine.load(HERE/'gate/replays.json')['status'] != 'pass':
        raise RuntimeError('Mission 005 golden gate must pass')
    engine.CACHE=HERE/'cat-runs'
    search=Search()
    rear=search.main_search()
    search.secondary(rear)
    search.experiments()
    search.archive()
    engine.write(HERE/'cat-contexts.json',{ctx:dict(level=e.get('level',63),armor=e.get('armor',3731),
        duration=e.get('duration',180),targets=e.get('targets',1),mob=e.get('mob','Demon'),facing=e.get('facing','rear'),
        buffs=e.get('buffs','raid'),move_start_seconds=e.get('movement',[]),move_away_and_back_yards=[25,5] if 'movement' in e else [],
        move_back_delay_seconds=5 if 'movement' in e else 0,template='Mission 001 reference-cat.json → Mission 002 engine.request') for ctx,e in CONTEXTS.items()})
    if args.screen_only:return
    finals=[(ctx,c) for ctx,cs in search.saved.items() for c in cs]
    search.evaluate(finals,'confirmation',CONFIRM,20000)
    search.evaluate(finals,'locked-holdout',HOLDOUT,20000)
    search.output()
    search.archive(True)


if __name__=='__main__':main()
