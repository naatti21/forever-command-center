"""Audit every distinct measured EquipmentSpec against the shared acquisition catalogue."""
from collections import defaultdict
from functools import lru_cache
import gzip
import json
from runtime import HERE,engine
from universe import validate_gear
from talents import TREE

@lru_cache(maxsize=None)
def issues(gear):
    return validate_gear(json.loads(gear))

def main():
    flagged=defaultdict(list)
    total=0
    for path in sorted(HERE.glob('*-runs/*.json.gz')):
        with gzip.open(path) as stream:
            record=json.load(stream)
        p=engine.only_player(record['request']['raid'])
        assert record['engine_commit']==engine.LOCK['engine_commit']
        assert TREE.legal(TREE.decode(p['talentsString']),full=True)
        for error in issues(engine.bytes_json(p['equipment']['items'])):
            flagged[error].append(str(path.relative_to(HERE)))
        total+=1
    engine.write(HERE/'equipment-audit.json',dict(schema_version=1,requests_checked=total,distinct_sets=issues.cache_info().currsize,
                 alerts=flagged,interpretation='Hälytys rajaa hankintasuositusta. Ajot säilyvät moottorin käyttäytymisen tarkistamiseksi.'))
if __name__=='__main__':main()
