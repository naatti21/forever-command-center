"""Cross legal, full point swaps with controlled stats, equipment or rotation switches."""
import argparse
from copy import deepcopy
from functools import partial
from pathlib import Path
from runtime import engine, HERE
from rotations import apl, spell
from study import replace, bonus
from talents import TREE

BASE = '050022-55000032023012125001-055'
SWAPS = {
    'reach': ('naturesReach','thickHide',1), 'frenzy': ('bloodFrenzy','thickHide',2),
    'naturalist': ('naturalist','thickHide',3), 'heart': ('heartOfTheWild','naturesFocus',3),
    'rend': ('rendAndTear','thickHide',3), 'furor': ('furor','feralSwiftness',2),
    'shifter': ('naturesReach','naturalShapeshifter',2),
}
# Explicitly chosen before results; only the cap bracket is refined after the screen.
STAGES = {'screen': (1000, 115005), 'confirm': (20000, 325005), 'holdout': (20000, 535005)}

def build(*swaps):
    b=list(TREE.decode(BASE))
    for key in swaps:
        donor, recipient, n=SWAPS[key]
        b[TREE.by_key[donor]]-=n
        b[TREE.by_key[recipient]]+=n
    if not TREE.legal(b,full=True): raise ValueError(swaps)
    return TREE.encode(b)

def request(stage, swaps=(), stats=(), items=None, own_bleeds=True, external_bleed=False, shift=True):
    n,seed=STAGES[stage]
    rotation=deepcopy(apl('adaptive',bleeds=own_bleeds))
    if not shift:
        rotation['priorityList']=[r for r in rotation['priorityList'] if spell(r)!=1322605]
    req=engine.request(build(*swaps), gear='no-pvp', apl=rotation, iterations=n, seed=seed, stats=stats)
    p=engine.only_player(req['raid'])
    p['equipment']=replace(p['equipment'],{'neck':15411,**(items or {})},keep_enchant=True)
    p['feralCatDruid']['options']['assumeBleedActive']=external_bleed
    return req

def matrix(stage):
    cells={}
    for key,stat,amount in [('frenzy','crit',56),('naturalist','weapon-dps',12),('heart','strength',40)]:
        for x in range(2):
            for y in range(2):
                cells[key,x,y]=request(stage,swaps=() if x else (key,),stats=[(stat,y*amount)] if y else [])
    for x in range(2):
        for y in range(2):
            cells['rend',x,y]=request(stage,swaps=() if x else ('rend',),own_bleeds=False,external_bleed=bool(y))
            cells['feralheart',x,y]=request(stage,items={'wrist':226788 if x else 12966,'feet':226794 if y else 12553})
            for hit in [0,90]:
                cells['devilsaur'+str(hit),x,y]=request(stage,items={'hands':15063 if x else 19049,'legs':15062 if y else 15065},
                                                      stats=[('hit',hit)] if hit else [])
            for sh in [False,True]:
                cells['power'+str(int(sh)),x,y]=request(stage,swaps=(*(() if x else ('furor',)),*(('shifter',) if y else ())),
                                                       stats=[('hit',90)],shift=sh)
    for h in ([0,20,40,50,60,70,80,90] if stage=='screen' else [0,40,60,90]):
        for x in [0,1]:
            cells['reach',x,h]=request(stage,swaps=() if x else ('reach',),stats=[('hit',h)] if h else [])
    return cells

def contrast(terms):
    delta,width=engine.paired(terms)
    resources={}
    for name in ['ResourceTypeEnergy','ResourceTypeComboPoints','ResourceTypeMana']:
        resources[name]={m:sum(k*r['resources'].get(name,{}).get(m,0) for k,r in terms)
                         for m in ['gained','wasted','spent']}
    return dict(delta_dps=delta,ci95_halfwidth_dps=width,resource_delta_per_fight=resources,
                runs=[{'coefficient':k,'id':r['id']} for k,r in terms],iterations=terms[0][1]['iterations'],seed=terms[0][1]['seed'])

def results(stage):
    jobs=matrix(stage)
    unique=engine.evaluate(jobs)
    rows=[]
    for group in dict.fromkeys(k[0] for k in jobs):
        if group=='reach':
            for h in sorted({k[2] for k in jobs if k[0]==group}):
                rr=[engine.read_cache(unique[group,i,h]) for i in [0,1]]
                rows.append(dict(group=group,added_hit_rating=h,**contrast([(1,rr[1]),(-1,rr[0])])))
            continue
        r=[engine.read_cache(unique[group,i,j]) for i,j in [(0,0),(1,0),(0,1),(1,1)]]
        single_x=contrast([(1,r[1]),(-1,r[0])])
        single_y=contrast([(1,r[2]),(-1,r[0])])
        rows.append(dict(group=group,x_at_y0=single_x,y_at_x0=single_y,
                         x_at_y1=contrast([(1,r[3]),(-1,r[2])]),
                         **contrast(list(zip([1,-1,-1,1],r)))))
    for first,second,tag in [('devilsaur0','devilsaur90','devilsaur-by-hit'),('power0','power1','furor-by-shapeshifter-by-shifting-power')]:
        terms=[]
        for group, sign in ((first,-1),(second,1)):
            for (i,j),k in zip([(0,0),(1,0),(0,1),(1,1)],[1,-1,-1,1]):
                terms.append((sign*k,engine.read_cache(unique[group,i,j])))
        rows.append(dict(group=tag,**contrast(terms)))
    engine.write(HERE/f'factorial-{stage}.json',{'schema_version':1,'engine_commit':engine.LOCK['engine_commit'],
                 'patch':engine.LOCK['game_patch'],'stage':stage,'runs':len(set(unique.values())),'rows':rows})
if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('stage',choices=[*STAGES,'all'])
    stage=args.parse_args().stage
    engine.verify()
    if engine.load(HERE/'gate/replays.json')['status']!='pass': raise ValueError('Golden gate')
    for s in STAGES if stage=='all' else [stage]: results(s)
