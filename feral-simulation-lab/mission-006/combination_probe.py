"""Complete the Smith+Engineering interaction and compare active Shifting Power policies."""
from concurrent.futures import ThreadPoolExecutor
from common import HERE,engine,bear
from equipment_trials import run as equipment
from relic_lab import prepare,stats,input_id
from rotations import spell
from profession import write

def no_shift(item):
    args=('cat','raid-rear-180',item,'bleed-pool','base','holdout')
    req=prepare(*args)
    p=engine.only_player(req['raid'])
    p['rotation']['priorityList']=[r for r in p['rotation']['priorityList'] if spell(r)!=1322605]
    key=input_id(req)
    archive=bear.RUNS/(key+'.json.gz')
    if not archive.is_file():bear.archive(archive,req)
    return stats(dict(run=key,case=(*args[:4],'no-shifting-power',args[-1])))

if __name__=='__main__':
    cases=[(r,i,p,'smith_engineer','holdout') for r,i,p in [('cat',22397,'bleed-pool'),('bear',23198,'enrage')]]
    with ThreadPoolExecutor(1) as pool:
        paired=list(pool.map(equipment,cases))
        shifts=list(pool.map(no_shift,[0,220606,272427]))
    write('combination-probes',dict(profession=paired,cast_policy=shifts,scope='Shifting Power disabled at APL. This preserves talent and mana policy, and is not a forced powershifting rotation.'))
