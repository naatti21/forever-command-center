"""Read locked paired holdouts for mixed-facing approximations and weapon crossovers."""
import math
import statistics
from cat_optimizer import HERE, MAIN, BASE, BUILDS, Candidate, HOLDOUT, engine, contrast


def effect_uncertainty(x, y):
    """Delta method for the zero of a line between two fixed paired encounter responses."""
    if len(x)!=len(y) or len(x)<2:
        raise ValueError('Paired endpoints required')
    d0, d1 = statistics.mean(x), statistics.mean(y)
    if d0*d1>=0:return None
    denominator=(d1-d0)
    # w = -d0/(d1-d0), derivative by each weighted end point.
    ux,uy=-d1/denominator**2,d0/denominator**2
    n=len(x)
    variance=(ux**2*statistics.variance(x)+uy**2*statistics.variance(y)
              +2*ux*uy*statistics.covariance(x,y))/n
    value=-d0/denominator
    half=1.96*math.sqrt(max(0,variance))
    return dict(weight_of_second_context=value,ci95_halfwidth=half)


def record(cat, context, candidate):
    row=next(r for r in cat['contexts'][context]['candidates'] if r['id']==candidate.key)
    return engine.read_cache(HERE/'cat-runs'/(row['holdout']['run']+'.json.gz'))


def make(cat, primary, secondary, candidate_a, candidate_b):
    recs=[record(cat,ctx,c) for ctx in (primary,secondary) for c in (candidate_a,candidate_b)]
    if not all(int(r['seed'])==HOLDOUT and r['iterations']==20000 for r in recs): raise ValueError('Incomplete holdout')
    ratios=[]
    for weight in (0,.25,.5,.75,1):
        ratios.append(dict(secondary_share=weight,**contrast(recs,[1-weight,weight-1,weight,-weight])))
    x=[a-b for a,b in zip(recs[0]['samples'],recs[1]['samples'],strict=True)]
    y=[a-b for a,b in zip(recs[2]['samples'],recs[3]['samples'],strict=True)]
    return dict(first_context=primary,second_context=secondary,candidate_a=candidate_a.key,
        candidate_b=candidate_b.key,unit='DPS A − B',fixed_duration_expected_value=ratios,
        estimated_crossing=effect_uncertainty(x,y),
        interpretation='Riippumattomien, samanpituisten kokonaistaistelujen seos. Yhden taistelun sisäistä vaihdosta ja resurssien siirtymistä ei mallinneta.')


def main():
    cat=engine.load(HERE/'cat-bis.json')
    harp, bone=Candidate(weapon=22314),Candidate(weapon=18420)
    output=[make(cat,MAIN,ctx,harp,bone) for ctx in ('raid-beast-180','raid-undead-180')]
    front, control=Candidate(build=BUILDS['front'],apl='claw'),Candidate(build=BASE,apl='claw')
    output.append(make(cat,MAIN,'raid-front-180',front,control))
    move, control=Candidate(build=BUILDS['mobility']),Candidate()
    output.append(make(cat,MAIN,'raid-movement-180',move,control))
    engine.write(HERE/'cat-mixtures.json',dict(schema_version=1,engine_commit=engine.LOCK['engine_commit'],
        patch=engine.LOCK['game_patch'],holdout_seed=HOLDOUT,estimates=output))
    ctx='dungeon-three-30'
    rows=[]
    for data in cat['contexts'][ctx]['candidates']:
        r=engine.read_cache(HERE/'cat-runs'/(data['holdout']['run']+'.json.gz'))
        by_target={}
        for action in r['actions']:
            for t in action['targets']:
                index=t['unit_index']
                by_target[index]=by_target.get(index,0)+t['damage']
        rows.append(dict(candidate=data['id'],apl=data['apl'],run=r['id'],mean_damage_per_target=by_target,
            secondary_damage=sum(damage for i,damage in by_target.items() if i!=0)))
    engine.write(HERE/'cat-cleave-check.json',dict(context=ctx,rows=rows,
        interpretation='Total DPS on kaikkien kohteiden summa. Tarkista myös toissijaisten kohteiden vahinko ja APL ennen cleave-tulkintaa.'))


if __name__=='__main__': main()
