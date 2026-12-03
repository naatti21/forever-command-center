"""Re-evaluate same-seed finalists on the separately identified afternoon master."""
import gzip
import json
import subprocess
from gate import measured
from runtime import HERE,LAB,engine
from lab import sha
from bear_optimizer import expand_values
from pathlib import Path
import sys
sys.path.insert(0,str(LAB/'mission-004'))
from patch_scope import diff_database

def main():
    new=engine.load(HERE/'gate/late-master.json')['master']
    binary=LAB/'.engine/bin/m005-review'
    revision=subprocess.check_output([LAB/'.engine/go/bin/go','version','-m',binary],text=True)
    assert 'vcs.revision='+new+'\n' in revision and 'vcs.modified=false' in revision
    dest=HERE/'patch-probes'
    dest.mkdir(exist_ok=True)
    cat=engine.load(HERE/'cat-bis.json')['contexts']['raid-rear-180']['candidates']
    bear=engine.load(HERE/'bear-bis.json')
    probes=[(f'golden-{r}',HERE/f'gate/{r}-current-1.json.gz') for r in ('cat','bear')]
    probes += [('cat-'+str(i),HERE/'cat-runs'/(c['holdout']['run']+'.json.gz')) for i,c in enumerate(cat[:2])]
    for i,c in enumerate(bear['pareto']['raid-mt/holdout']):
        probes.append(('bear-'+str(i),HERE/'bear-runs'/(c+'.json.gz')))
    rows=[]
    for label,source in probes:
        old=json.load(gzip.open(source))
        req=old['request']
        f=dest/(label+'.json.gz')
        if not f.exists():
            raw=measured(binary,req)
            f.write_bytes(gzip.compress(engine.bytes_json(dict(engine_commit=new,request=req,result=raw)),compresslevel=2,mtime=0))
        else:raw=json.load(gzip.open(f))['result']
        player=engine.only_player(raw['raidMetrics'])
        if 'all_values' in old:prev=engine.only_player(expand_values(old)['raidMetrics'])
        elif 'result' in old:prev=engine.only_player(old['result']['raidMetrics'])
        else:prev={'dps':{'allValues':old['samples']}}
        import statistics,math
        changes={}
        for m in ['dps','threat','dtps']:
            if m not in prev:continue
            delta=[a-b for a,b in zip(player[m]['allValues'],prev[m]['allValues'],strict=True)]
            changes[m]={'new_mean':player[m]['avg'],'delta':statistics.mean(delta),'ci95_halfwidth':1.96*statistics.stdev(delta)/math.sqrt(len(delta))}
        rows.append(dict(label=label,old=str(source.relative_to(HERE)),new=str(f.relative_to(HERE)),changes=changes))
        engine.write(dest/'comparison.json',dict(study_engine=engine.LOCK['engine_commit'],review_engine=new,binary_sha256=sha(binary),
            db_diff=diff_database(engine.load(engine.SOURCE/'assets/database/db.json'),engine.load(LAB/'.engine/m005-review/assets/database/db.json')),rows=rows))
if __name__=='__main__':main()
