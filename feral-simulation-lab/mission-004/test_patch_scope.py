import json
import unittest
from patch_scope import HERE, build_plan, diff_database, select


class PatchScope(unittest.TestCase):
    def test_hotfix_fixture_queues_no_already_validated_batch(self):
        doc = json.loads((HERE / 'patch-events.json').read_text())
        result = build_plan(doc)
        self.assertEqual(len(result['decisions']), len(doc['events']))
        by_key = {row['id']: row for row in result['decisions']}
        self.assertEqual(by_key['engine-master-spell-icons']['groups'], [])
        self.assertEqual(by_key['live-stamina-over-20']['disposition'], 'reuse_referenced_evidence')
        self.assertEqual(by_key['feral-charge-no-path']['groups'][0]['group'], 'cat-movement')
        self.assertEqual(by_key['alterac-valley-ring-unique-category']['disposition'], 'refresh_only')

    def test_combat_table_replays_controls(self):
        decision = select(dict(id='hit', state='engine_ready', tags=['combat-table']))
        self.assertEqual(decision['disposition'], 'queue_focused_checks')
        self.assertEqual({row['group'] for row in decision['groups']},
                         {'cat-stationary-and-rotation', 'attack-table', 'bear-stress-and-EHP'})

    def test_unknown_change_needs_review(self):
        self.assertEqual(select(dict(id='something', state='engine_ready', tags=['combat-table', 'unknown']))['disposition'],
                         'manual_review')
        with self.assertRaises(ValueError):
            select(dict(id='something', state='untested', tags=['icon']))

    def test_database_diff_is_semantic_and_matches_ids(self):
        old = {'items': [{'id': 5, 'stat': 14}, {'id': 8, 'stat': 1}], 'spellIcons': [{'id': 500, 'icon': 'a'}]}
        new = {'items': [{'id': 8, 'stat': 1}, {'id': 5, 'stat': 15}], 'spellIcons': [{'id': 500, 'icon': 'b'}]}
        rows = {r['id']: r for r in diff_database(old, new)}
        self.assertEqual(rows['db:items']['subjects'], [5])
        self.assertEqual(select(rows['db:items'])['disposition'], 'queue_focused_checks')
        self.assertEqual(select(rows['db:spellIcons'])['disposition'], 'unchanged_results')
        self.assertEqual(diff_database(old, {**old, 'items': list(reversed(old['items']))}), [])
