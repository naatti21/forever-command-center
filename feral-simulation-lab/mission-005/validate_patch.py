"""Cross-check release metadata, semantic DB differences and Druid spells against the lock."""
import gzip
import json
import re
import sys
from runtime import HERE, LAB, engine
sys.path.insert(0,str(LAB/'mission-004'))
from patch_scope import build_plan, diff_database
from talents import TREE
from lab import sha

def main():
    engine.verify()
    read=engine.load
    obs=read(HERE/'gate/upstream-observation.json')
    old=LAB/'.engine/mission-002'
    path='assets/database/db.json'
    events=diff_database(read(old/path),read(engine.SOURCE/path))
    previous=read(LAB/'mission-004/patch-events.json')
    previous['events']+=events+[dict(id='new-proc-rules',tags=['proc','bear','cat'],state='engine_ready',subjects=[1894,5028,'Scented Runewood Brooch'])]
    previous.update(to_commit=engine.LOCK['engine_commit'], source=obs['compare_url'])
    engine.write(HERE/'gate/patch-plan.json',build_plan(previous))
    data=json.load(gzip.open(engine.SOURCE/'assets/db_inputs/spell_store_inputs.json'))
    assert data['Builds']==engine.LOCK['data_builds']
    nodes={r['DefinitionID']:r for r in data['TraitNodes'] if r['Class']=='druid'}
    for t in TREE.talents:
        assert (nodes[t.definition]['SpellID'],nodes[t.definition]['MaxRanks'])==(t.spell,t.max_rank)
    ids=[9830,9850,9896,9904,22829,1322605,1259799,9881,9908]
    ratings=dict(re.findall(r'const (\w+RatingPer\w+) = ([.\d]+)',(engine.SOURCE/'sim/core/base_stats_auto_gen.go').read_text()))
    replay=read(HERE/'gate/replays.json')
    tests=(HERE/'gate/upstream-tests.txt').read_text().splitlines()
    assert len([r for r in tests if r.startswith('ok')])==5 and replay['status']=='pass'
    engine.write(HERE/'ENGINE_VALIDATION.json',dict(status='pass',lock='ENGINE_LOCK.json',binary_sha256=sha(engine.CLI),
        upstream=obs,semantic_db_changes=events,patch_plan='gate/patch-plan.json',golden=replay,locked_tree_talents_checked=len(TREE.talents),
        spell_ranks={i:[data['Names'][str(i)],data['Subtexts'].get(str(i))] for i in ids},rating_units=ratings,hotfix_markers=data['Hotfixes'],
        targeted_tests=tests,live_validation=False,limitations=['Icy Chill 1 PPM on upstreamin lokipohjainen estimaatti. Feral-muotojen live-proc rate avoin.','Bossin slow-immuniteetti sekä dynaaminen hyökkäyskulma edellyttävät encounter-kohtaista näyttöä.']))
if __name__=='__main__':main()
