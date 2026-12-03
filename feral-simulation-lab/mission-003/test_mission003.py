import csv
import gzip
import hashlib
import json
from pathlib import Path
import unittest

from progression import TREE, next_advice, targets
from simulations import LOCK, bytes_json

ROOT = Path(__file__).parent


def load(name):
    return json.loads((ROOT / name).read_bytes())


def read_csv(name):
    with (ROOT / name).open(newline='', encoding='utf-8') as file:
        return list(csv.DictReader(file))


class Mission003(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = load('leveling-paths.json')
        cls.receipts = {}
        for path in (ROOT / 'runs').glob('*.json.gz'):
            record = json.loads(gzip.decompress(path.read_bytes()))
            cls.receipts[record['id']] = (path, record)

    def test_patch_gate_replays_and_probes_level(self):
        gate = load('evidence/patch-gate.json')
        self.assertEqual(gate['commit'], LOCK['engine_commit'])
        self.assertEqual(gate['repeat_max_dps_delta'], 0)
        self.assertTrue(gate['level20_field_ignored'])
        self.assertEqual(gate['verified_player_level'], 60)

    def test_five_leveling_paths_spend_legal_points(self):
        self.assertEqual(set(self.dataset['paths']), set(targets()))
        for name, path in self.dataset['paths'].items():
            self.assertEqual(len(path), 51)
            before = '--'
            for level, row in enumerate(path, 10):
                self.assertEqual(row['before'], before)
                self.assertEqual(row['character_level'], level)
                self.assertEqual(row['order'], level - 9)
                old, new = TREE.decode(before), TREE.decode(row['after'])
                self.assertTrue(TREE.legal(new))
                node = TREE.by_key[row['key']]
                self.assertTrue(TREE.unlocked(old, node))
                self.assertEqual(TREE.changed(old, node, row['rank']), new)
                self.assertEqual(sum(new), level - 9)
                self.assertIsNone(row['benefit']['value'])
                for option in row['alternatives']:
                    alternative = TREE.by_key[option['key']]
                    self.assertTrue(TREE.legal(TREE.changed(old, alternative, option['rank'])))
                before = row['after']
            self.assertEqual(TREE.decode(before), targets()[name][0])

    def test_advice_handles_divergence_and_budget(self):
        goal, preference, _ = targets()['solo-cat']
        priority = tuple(dict.fromkeys(TREE.by_key[k] for k in preference))
        actual = TREE.changed(TREE.decode('--'), TREE.by_key['starlightWrath'], 1)
        now = next_advice(actual, 11, goal, priority)
        self.assertTrue(now['exact_target_requires_respec'])
        self.assertTrue(now['can_allocate_now'])
        self.assertEqual(now['next_talent'], 'ferocity')
        self.assertFalse(next_advice(actual, 10, goal, priority)['can_allocate_now'])
        with self.assertRaises(ValueError):
            next_advice(actual, 9, goal, priority)

    def test_level_gear_checkpoint_requirements(self):
        profiles = load('gear-progression.json')['profiles']
        self.assertEqual([p['level'] for p in profiles], [1, 5, *range(10, 61, 5)])
        for profile in profiles:
            for item in profile['recommended'] + profile['alternatives']:
                self.assertLessEqual(item['req_level'] or 0, profile['level'])
                self.assertGreater(item['id'], 0)

    def test_receipts_have_correct_digest_seed_and_legal_build(self):
        self.assertGreater(len(self.receipts), 100)
        for run_id, (path, record) in self.receipts.items():
            key = hashlib.sha256(LOCK['engine_commit'].encode() + b'\0' + bytes_json(record['request'])).hexdigest()
            self.assertEqual(path.name, key + '.json.gz')
            self.assertEqual(run_id, key)
            self.assertEqual(record['engine_commit'], LOCK['engine_commit'])
            self.assertEqual(record['game_patch'], LOCK['game_patch'])
            self.assertEqual(record['iterations'], len(record['samples']))
            self.assertEqual(record['seed'], record['request']['simOptions']['randomSeed'])
            player = record['request']['raid']['parties'][0]['players'][0]
            self.assertTrue(TREE.legal(TREE.decode(player['talentsString']), full=True))

    def test_rankings_and_breakpoint_records_reference_local_receipts(self):
        controls = json.loads(gzip.decompress((ROOT / 'evidence/mission-001-crossover.json.gz').read_bytes()))
        control_ids = {row['id'] for row in controls.values()}
        for filename in ('gear-upgrade-ranking.csv', 'bear-crossover-v2.csv', 'consumable-ranking.csv'):
            for row in read_csv(filename):
                if row['run']:
                    self.assertIn(row['run'], self.receipts)
                    self.assertIn(row['control_run'], set(self.receipts)|control_ids)
                    self.assertEqual(self.receipts[row['run']][1]['iterations'], int(row['iterations']))
        combat = load('combat-table-breakpoints.json')
        for group in combat['runs']:
            for point in group['points']:
                self.assertIn(point['run'], self.receipts)
        for point in combat['white_confirmations']:
            self.assertEqual(point['iterations'], 20000)
            self.assertIn(point['run'], self.receipts)
            self.assertEqual(point['white']['hits'], self.receipts[point['run']][1]['combat_table']['white']['hits'])

    def test_benchmarks_label_the_evidence(self):
        for filename, rows in (('feature-matrix.csv', 16), ('account-feature-matrix.csv', 17)):
            records = read_csv(filename)
            self.assertEqual(len(records), rows)
            for record in records:
                self.assertEqual(record['live_tested'], 'False')
                self.assertTrue(record['evidence'])
                self.assertTrue(record['curseforge_source'].startswith('https://www.curseforge.com/'))

    def test_schemas(self):
        from jsonschema import Draft202012Validator, FormatChecker

        schema = load('FCC_TALENT_DATA_SCHEMA.json')
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(self.dataset)
        schema = load('profession-data-schema.json')
        Draft202012Validator.check_schema(schema)
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        known = dict(state='observed', source='test-fixture', observed_at='2026-12-03T00:00:00Z')
        unknown = dict(state='unknown', source='test-fixture', observed_at=None)
        character = dict(character_key='fixture-a', realm_key=None, profession_scan=known, storage=[], professions=[
            dict(skill_line_id=165, category='primary', rank=30, cap=75, measurement=known, recipe_scan=unknown, recipes=[])
        ])
        validator.validate(dict(schema_version=1, patch='1.60.1', captured_at=known['observed_at'], characters=[character]))
        character['professions'][0]['rank'] = -1
        self.assertFalse(validator.is_valid(dict(schema_version=1, patch='1.60.1', captured_at=known['observed_at'], characters=[character])))


if __name__ == '__main__':
    unittest.main()
