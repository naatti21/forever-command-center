import csv
from itertools import product
import unittest

from engine import GEAR, HERE, LOCK, load, paired, verify
from experiments import FACTORS, pairing_builds
from optimizer import starts
from rotations import NAMES, SHRED, CLAW, apl, multidot, scheduled_movement, spell
from talents import BASE, KEYS, TREE, marginal_ladder, swap_ladder, multi_point_neighbors


class TalentTests(unittest.TestCase):
    def test_roundtrip_anchor_and_reject_bad_tier(self):
        self.assertEqual(TREE.decode(TREE.encode(BASE)), BASE)
        weak = TREE.changed(BASE, TREE.by_key["ferocity"], 0)
        self.assertFalse(TREE.legal(weak))
        with self.assertRaises(ValueError):
            TREE.decode("-abcd-")

    def test_all_rank_and_swap_ladders(self):
        for key in KEYS:
            idx = TREE.by_key[key]
            marginal, _ = marginal_ladder(key)
            swaps = swap_ladder(key)
            self.assertEqual(len(marginal), TREE.talents[idx].max_rank + 1)
            for rank, (partial, full) in enumerate(zip(marginal, swaps, strict=True)):
                self.assertEqual(partial[idx], rank)
                self.assertEqual(full[idx], rank)
                self.assertTrue(TREE.legal(partial))
                self.assertTrue(TREE.legal(full, full=True))
                if rank:
                    self.assertEqual(TREE.describe_changes(marginal[rank-1], partial), {key: 1})

    def test_factorial_cells_have_constant_background(self):
        for name, (keys, _, _) in FACTORS.items():
            make = pairing_builds(keys)
            base = TREE.decode(make([0] * len(keys)))
            for levels in product((0, 1), repeat=len(keys)):
                build = TREE.decode(make(levels))
                self.assertTrue(TREE.legal(build), name)
                self.assertEqual(TREE.describe_changes(base, build),
                                 {key: TREE.talents[TREE.by_key[key]].max_rank
                                  for key, level in zip(keys, levels) if level})

    def test_search_moves_legal_and_reproducible(self):
        self.assertTrue(all(TREE.legal(build, full=True) for build in starts()))
        a = multi_point_neighbors(BASE, 20, 23)
        b = multi_point_neighbors(BASE, 20, 23)
        self.assertEqual(a, b)
        self.assertTrue(all(TREE.legal(build, full=True) for build in a))
        self.assertTrue(any(sum(abs(x) for x in TREE.describe_changes(BASE, build).values()) >= 4 for build in a))

    def test_pairing_rejects_seed_or_sample_mismatch(self):
        left = dict(iterations=3, seed="1", samples=[20, 30, 9])
        right = dict(iterations=3, seed="1", samples=[21, 31, 10])
        self.assertEqual(paired([(1, right), (-1, left)]), (1, 0))
        with self.assertRaises(ValueError):
            paired([(1, dict(right, seed="2")), (-1, left)])
        with self.assertRaises(ValueError):
            paired([(1, dict(right, samples=[21, 31])), (-1, left)])

    def test_apl_families_and_schedules(self):
        self.assertEqual(len(NAMES), 6)
        combat = lambda key: [row for row in apl(key)["priorityList"]
                              if spell(row) in (SHRED, CLAW) and not row.get("hide", False)]
        self.assertEqual([spell(row) for row in combat("claw")], [CLAW])
        self.assertEqual([spell(row) for row in combat("clearcast-shred")], [SHRED, CLAW])
        moves = scheduled_movement(apl())["priorityList"][:2]
        self.assertTrue(all("move" in row["action"]["schedule"]["innerAction"] for row in moves))
        self.assertTrue(any("multidot" in row["action"] for row in multidot(apl())["priorityList"]))


class GateTests(unittest.TestCase):
    def test_engine_and_gate(self):
        verify()
        gate = load(HERE / "patch/gate.json")
        self.assertEqual(gate["engine_commit"], LOCK["engine_commit"])
        self.assertEqual(gate["repeat_max_sample_delta"], 0)
        self.assertEqual(gate["status"], "pass")
        with (HERE / "patch/baseline-comparison.csv").open(newline="") as stream:
            rows = {r["gear"]: r for r in csv.DictReader(stream)}
        self.assertTrue(set(GEAR) <= set(rows))

    def test_cat_stamina_comes_from_both_engines(self):
        for label, expected in (("forever", 10), ("mission-002", 15)):
            base, *other = load(HERE / f"patch/health-{label}.json")
            for row in other:
                self.assertEqual((row["health"]-base["health"]) / (row["stamina"]-base["stamina"]), expected)


if __name__ == "__main__":
    unittest.main()
