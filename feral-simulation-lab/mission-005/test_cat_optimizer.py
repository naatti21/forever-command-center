import unittest

from cat_optimizer import BASE, BUILDS, Candidate, GEARS, HOLDOUT, MAIN, TREE, engine, legal_gear, make_request
from cat_sensitivity import effect_uncertainty


class CatTests(unittest.TestCase):
    def test_builds_and_gear(self):
        for text in BUILDS.values():
            self.assertTrue(TREE.legal(TREE.decode(text), full=True))
        for family in GEARS:
            req = make_request(Candidate(family),MAIN)
            player = engine.only_player(req['raid'])
            self.assertEqual(len(player['equipment']['items']),17)
            self.assertTrue(legal_gear(engine.bytes_json(player['equipment'])))

    def test_unique_and_pvp(self):
        for swap in (('finger1',272408), ('main_hand',19323)):
            with self.assertRaises(ValueError):
                make_request(Candidate(swaps=(swap,)),MAIN)

    def test_dungeon_encounter(self):
        request = make_request(Candidate('dungeon',BASE,'multidot'),'dungeon-three-30',HOLDOUT,20000)
        self.assertEqual(len(request['encounter']['targets']),3)
        self.assertEqual(request['encounter']['targets'][2]['level'],61)
        self.assertEqual(request['simOptions']['randomSeed'],str(HOLDOUT))

    def test_interpolation(self):
        self.assertIsNone(effect_uncertainty([2,4,3],[5,4,6]))
        answer=effect_uncertainty([-1,-2,-3],[3,6,9])
        self.assertAlmostEqual(answer['weight_of_second_context'],.25)
        self.assertAlmostEqual(answer['ci95_halfwidth'],0,places=7)
