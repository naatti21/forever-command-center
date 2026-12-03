"""Puhtaan dungeon drop -profiilin kontrolliajo molemmille rooleille."""
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

import bear_optimizer as bear
import cat_optimizer as cat
from acquisition import HERE, get_universe
from acquisition_cost import save
from runtime import engine
from shared_items import measure
from universe import validate_gear


def sheet(req):
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'stats.json'
        f.write_bytes(engine.bytes_json({'x':req}))
        lab=HERE.parent
        env={**os.environ,'GOCACHE':str(lab/'.engine/cache'),'GOMODCACHE':str(lab/'.engine/modules'),
             'GOPATH':str(lab/'.engine/gopath'),'GOTOOLCHAIN':'local','GOMAXPROCS':'1','GOAMD64':'v2','CGO_ENABLED':'0'}
        return json.loads(subprocess.check_output([lab/'.engine/go/bin/go','run','-mod=readonly','-tags=with_db',
                    lab/'mission-003/bear_sheet.go',f],cwd=engine.SOURCE,env=env))['x']


def main():
    engine.verify()
    assert engine.load(HERE/'gate/replays.json')['status']=='pass'
    u=get_universe()
    out=[]
    for role in ('cat','bear'):
        rows={}
        for label in ('screen','confirm','holdout'):
            n,seed=(bear.SEEDS[label] if role=='bear' else
                    {'screen':(1000,cat.SCREEN),'confirm':(20000,cat.CONFIRM),'holdout':(20000,cat.HOLDOUT)}[label])
            if role=='cat':
                req=cat.make_request(cat.Candidate('dungeon'),cat.MAIN,seed,n)
                edits={1:22340,5:12966,12:11815,14:18717}
                apl='adaptive'
            else:
                req=bear.payload(bear.Config(gear=bear.DUNGEON,build=bear.BASE,enchant=2646),'raid-mt',label)
                edits={1:18723,2:14503,5:12966,10:11669,11:18522}
                apl='lacerate'
            p=engine.only_player(req['raid'])
            eq=p['equipment']
            for slot,item in edits.items():
                bear.set_slot(eq['items'],slot,item)
            assert all(any(r['category']=='dungeon' and r['status']=='default' for r in u[it['id']]['routes']) for it in eq['items'] if it)
            errors=validate_gear(eq['items'])
            if errors:raise ValueError(errors)
            run,death,metrics=measure(req)
            field='dps' if role=='cat' else 'threat'
            mean=statistics.fmean(metrics[field])
            a=dict(mean=mean,iterations=n,seed=seed,run=run,ci95_halfwidth=1.96*statistics.stdev(metrics[field])/math.sqrt(n))
            if role=='bear':
                for key,field in (('tps','threat'),('dtps','dtps'),('tmi','tmi')):
                    vals=metrics[field]
                    a[key]=statistics.fmean(vals)
                    a[key+'_ci95_half']=1.96*statistics.stdev(vals)/math.sqrt(n)
                a.update(sheet(req),death_probability=death,death_ci95=bear.wilson(death,n))
            rows[label]=a
        out.append(dict(id=role+'-strict-drop',role=role,family='strict-drop',gear=eq,talents=p['talentsString'],
                        apl=apl,archive='acquisition-runs',**rows))
        print(role,flush=True)
    save('dungeon-only-trials.json',dict(schema_version=1,engine_commit=engine.LOCK['engine_commit'],patch=engine.LOCK['game_patch'],profiles=out))


if __name__=='__main__':
    main()
