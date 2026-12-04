"""Recheck one ranked legal single-piece swap under the same relic and APL."""
from concurrent.futures import ThreadPoolExecutor
import statistics
from common import HERE,engine,bear
from equipment_trials import run
from relic_lab import ci
from profession import write

def main():
    rows=engine.load(HERE/'mixed-set-ranking.json')['rows']
    picks=[]
    for role,metric in [('cat','dps'),('bear','threat')]:
        best=max((r for r in rows if r['role']==role and r['stage']=='screen'),key=lambda r:r[metric])
        sel=(role,best['item_id'],best['apl'])
        with ThreadPoolExecutor(2) as pool:
            variant,base=list(pool.map(run,[(*sel,best['variant'],'holdout'),(*sel,'base','holdout')]))
        results={}
        for m in ['dps','threat','dtps','tmi']:
            a,b=(bear.measurements(bear.read(r['run']),m) for r in (variant,base))
            delta=[x-y for x,y in zip(a,b,strict=True)]
            results[m]=dict(delta=statistics.mean(delta),ci95_half=ci(delta))
        picks.append(dict(role=role,screen_leader=best['run'],holdout=variant,matched_control=base,effects=results))
    write('matched-tier-holdouts',dict(picks=picks,filter='Single Artisan piece. Feralheart counts may change. Fixed relic and APL. Acquisition after launch confirmation.'))
if __name__=='__main__':main()
