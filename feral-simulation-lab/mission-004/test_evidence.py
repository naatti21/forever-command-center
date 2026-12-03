import gzip
import hashlib
import json
import unittest

from evolution import HERE, LOCK, TREE, engine


def load(name):
    return json.loads((HERE / name).read_text())


def receipt(directory, run_id):
    return json.loads(gzip.decompress((HERE / directory / (run_id + '.json.gz')).read_bytes()))


class Evidence(unittest.TestCase):
    def test_evolution_keeps_exact_requests_and_paired_seeds(self):
        data = load('talent-evolution.json')
        self.assertEqual(data['engine_commit'], LOCK['engine_commit'])
        labelled = set()
        for context in data['contexts'].values():
            for run in context['screen']:
                self.assertTrue((HERE/'evolution-runs'/f"{run['run']}.json.gz").is_file())
            for row in context['confirmed']:
                r = receipt('evolution-runs', row['run'])
                c = receipt('evolution-runs', row['control_run'])
                self.assertEqual(r['seed'], c['seed'])
                self.assertEqual(len(r['samples']), 20000)
                self.assertAlmostEqual(r['mean']-c['mean'], row['delta_dps'], places=8)
                encoded = engine.only_player(r['request']['raid'])['talentsString']
                self.assertTrue(TREE.legal(TREE.decode(encoded), full=True))
                self.assertEqual(encoded, data['build_strings'][row['swap']])
                labelled.add(row['run'])
        self.assertEqual(len(labelled), sum(len(x['confirmed']) for x in data['contexts'].values()))

    def test_weight_runs_are_pinned_to_the_complete_request(self):
        data = load('export-stat-weights.json')
        for stat in data['statistics'].values():
            r = receipt('weight-runs', stat['run'])
            digest = hashlib.sha256(LOCK['engine_commit'].encode()+b'\0'+engine.bytes_json(r['request'])).hexdigest()
            self.assertEqual(stat['run'], digest)
            self.assertEqual(r['iterations'], 20000)
            self.assertAlmostEqual(stat['delta_dps']/stat['step'], stat['dps_per_unit'])

    def test_benchmark_and_single_change_direction(self):
        data = load('sharpie-engine-benchmark.json')
        baseline = next(row for row in data['comparisons'] if row['label']=='shared-control')
        engine_left = baseline['engines'][data['lab_commit']]['mean']
        engine_right = baseline['engines'][data['fork_commit']]['mean']
        claw = load('sharpie-claw-ablation.json')['results']['shared-control']
        self.assertGreater(engine_left, engine_right)
        self.assertLess(abs(claw['mean']-engine_left), abs(engine_right-engine_left))
        self.assertEqual(claw['iterations'], 20000)


if __name__ == '__main__':
    unittest.main()
