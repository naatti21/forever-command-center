"""Export the archived RaidSimRequest for a published trial without modifying game files."""
import argparse
import gzip
import json
from pathlib import Path
import re
from runtime import HERE, engine

def extract(store, run_id):
    if store not in ('cat','bear','factorial','pair','slot','acquisition') or not re.fullmatch('[a-f0-9]{64}',run_id):
        raise ValueError('Tuntematon ajotunniste tai tutkimus')
    record=json.loads(gzip.decompress((HERE/f'{store}-runs'/f'{run_id}.json.gz').read_bytes()))
    if record.get('engine_commit') != engine.LOCK['engine_commit']: raise ValueError('Engine-lukko poikkeaa')
    req=record['request']
    player=engine.only_player(req['raid'])
    from talents import TREE
    if not TREE.legal(TREE.decode(player['talentsString']),full=True): raise ValueError('Talentit')
    return {'schema_version':1,'engine_commit':engine.LOCK['engine_commit'],'game_patch':engine.LOCK['game_patch'],
            'run_id':run_id,'store':store,'request':req}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('store');p.add_argument('run');p.add_argument('--cli-request',action='store_true')
    opt=p.parse_args()
    doc=extract(opt.store,opt.run)
    print(json.dumps(doc['request'] if opt.cli_request else doc,indent=2))
