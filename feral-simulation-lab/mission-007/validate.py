"""Regression checks against archived engine output and publication manifests."""
import hashlib
import unittest
from mission007 import HERE, OLD, NEW, BUILDS, TREE, engine, load, paired, sample

def json_file(name):
    return engine.load(HERE/name)

class Mission007Tests(unittest.TestCase):
    def test_build_legality(self):
        for name,build in BUILDS.items():
            self.assertTrue(TREE.legal(TREE.decode(build),full=True),name)

    def test_lock_and_archive_provenance(self):
        pin=json_file('ENGINE_LOCK.json')
        self.assertEqual(pin['modes']['A']['commit'],OLD)
        self.assertEqual(pin['modes']['B']['commit'],NEW)
        self.assertEqual(pin['modes']['C']['alias'],'B')
        self.assertEqual(hashlib.sha256((HERE/'isolation.patch').read_bytes()).hexdigest(),
                         pin['modes']['I']['patch_sha256'])
        index=json_file('RUN_INDEX.json')
        self.assertEqual(len(list((HERE/'runs').glob('*.json.gz'))),index['unique_runs'])
        self.assertEqual(index['total_iterations'],sum(r['iterations'] for r in index['runs'].values()))
        selected={k for k in index['runs'] if k.startswith('00')}
        selected.update(r['run'] for r in json_file('ENGINE_VALIDATION.json')['golden'])
        for uid in selected:
            raw=load(uid)
            payload={k:raw[k] for k in ('engine_commit','isolation_patch_sha256','reverted','request')}
            self.assertEqual(hashlib.sha256(engine.bytes_json(payload)).hexdigest(),uid)
            self.assertEqual(raw['binary_sha256'],pin['modes'][raw['state']]['binary_sha256'])
            self.assertEqual(len(sample(uid,'threat')),raw['request']['simOptions']['iterations'])

    def test_archived_golden_and_no_double_application(self):
        results={r['case']:r for r in json_file('ENGINE_VALIDATION.json')['golden']}
        self.assertAlmostEqual(results['bear/A']['threat'],2041.8790105897433)
        for group in ('cat','bear'):
            for metric in ('threat','dps','dtps','tmi'):
                self.assertEqual(sample(results[f'{group}/B']['run'],metric),
                                 sample(results[f'{group}/I']['run'],metric))

    def test_threat_only_toggles_preserve_damage_samples(self):
        file=json_file('mechanic-isolation.json')
        rows={r['case']:r for r in file['rows']}
        for c in ('raid-mt','dungeon-pack','ot-idle'):
            b=rows[f'{c}/all-current']['run']
            for name in ('lacerate-hit','lacerate-tick','maul','primal-bite'):
                i=rows[f'{c}/{name}']['run']
                self.assertEqual(sample(b,'dps'),sample(i,'dps'))
                self.assertEqual(sample(b,'dtps'),sample(i,'dtps'))
            self.assertGreater(file['paired_deltas'][f'{c}/lacerate-damage']['dps']['mean'],0)

    def test_unsupported_level_ignored(self):
        rows={r['case']:r for r in json_file('additional-runs.json')}
        for state in ('A','B'):
            a,b=[rows[f'level-probe/{level}/{state}']['run'] for level in (20,40)]
            for k in ('dps','threat','dtps'):
                self.assertEqual(sample(a,k),sample(b,k))

    def test_research_pack_classifies_evidence(self):
        pack=json_file('FCC_RESEARCH_DELTA.json')
        self.assertEqual(pack['engine_commit'],NEW)
        self.assertFalse(pack['activate_automatically'])
        for r in pack['recommendations']:
            self.assertIn(r['status'],('STILL_VALID','CHANGED','SUPERSEDED','PREVIEW_ONLY','REQUIRES_LIVE_VERIFICATION','BLOCKED'))
            for uid in r.get('run_ids',[]):
                self.assertTrue((HERE/'runs'/(uid+'.json.gz')).is_file())

if __name__=='__main__':
    unittest.main(verbosity=2)
