"""Re-run the same Cat and Bear inputs on both compiled engine revisions."""
import gzip
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from runtime import engine, HERE, LAB
from lab import compare, sha, verify_binary

def measured(cli, req):
    with tempfile.TemporaryDirectory() as work:
        inp, out = Path(work)/'input.json', Path(work)/'out.json'
        inp.write_bytes(engine.bytes_json(req))
        subprocess.run([cli, 'sim', '--infile', inp, '--outfile', out], check=True,
                       capture_output=True, env={**os.environ,'GOMAXPROCS':'1'})
        raw = json.loads(out.read_bytes())
        engine.validate(raw, req['simOptions']['iterations'])
        return raw

def main():
    old = engine.load(LAB/'mission-002/ENGINE_LOCK.json')
    old_cli = LAB/'.engine/bin/wowsimcli-m002'
    verify_binary(old_cli, old)
    engine.verify()
    cat = engine.load(LAB/'profiles/reference-cat.json')
    bear = engine.load(LAB/'mission-003/evidence/bear-sheet-inputs.json')['bear.bear']
    bear['simOptions'].update(iterations=1000,randomSeed='101',saveAllValues=True)
    records = []
    for label, req in [('cat', cat), ('bear', bear)]:
        results = []
        for tag, cli, lock in [('previous',old_cli,old),('current-1',engine.CLI,engine.LOCK),('current-2',engine.CLI,engine.LOCK)]:
            raw = measured(cli,req)
            results.append(raw)
            p = engine.only_player(raw['raidMetrics'])
            f = HERE/'gate'/f'{label}-{tag}.json.gz'
            f.write_bytes(gzip.compress(engine.bytes_json({'engine_commit':lock['engine_commit'],'request':req,'result':raw}),mtime=0))
            records.append(dict(role=label,run=tag,file=str(f.relative_to(HERE)),sha256=sha(f),
                                iterations=req['simOptions']['iterations'],seed=req['simOptions']['randomSeed'],
                                dps=p['dps']['avg'],tps=p['threat']['avg'],dtps=p['dtps']['avg'],death=p['chanceOfDeath']))
        compare(results[1],results[2])
        compare(results[0],results[1])
        for a,b in [(0,1),(1,2)]:
            for field in ('threat','dtps','tmi'):
                left,right=[engine.only_player(results[i]['raidMetrics'])[field]['allValues'] for i in [a,b]]
                if left!=right: raise ValueError(f'{label} {field} changed')
        if label=='cat':
            compare(engine.load(LAB/'mission-002/patch/gate-new-1/result.json'),results[1])
    engine.write(HERE/'gate/replays.json',dict(status='pass',records=records))
    for r in records: print(r['role'],r['run'],r['dps'],r['dtps'])
if __name__=='__main__': main()
