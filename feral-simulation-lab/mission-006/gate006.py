from common import HERE, LAB, CLI, engine
from gate import measured
import gzip

def run():
    engine.verify()
    results=[]
    for role in ('cat','bear'):
        path=LAB/f'mission-005/gate/{role}-current-1.json.gz'
        with gzip.open(path) as f:
            import json
            previous=json.load(f)
        req=previous['request']
        first=measured(CLI,req)
        second=measured(CLI,req)
        engine.compare(first,second)
        unit=engine.only_player(first['raidMetrics'])
        old=engine.only_player(previous['result']['raidMetrics'])
        result=HERE/f'golden-{role}.json.gz'
        result.write_bytes(gzip.compress(engine.bytes_json(dict(request=req,result=first)),mtime=0))
        results.append(dict(role=role, file=result.name, repeat='pass', metrics={k:{'previous':old[k]['avg'],'current':unit[k]['avg'],'delta':unit[k]['avg']-old[k]['avg']} for k in ('dps','threat','dtps')}))
    engine.write(HERE/'ENGINE_VALIDATION.json',dict(status='pass',runs=results,lock=engine.LOCK,binary_sha256=engine.sha(CLI),latest_release='v1.0.23',upstream_master=engine.LOCK['engine_commit'],checked='2026-12-04'))
if __name__=='__main__':run()
