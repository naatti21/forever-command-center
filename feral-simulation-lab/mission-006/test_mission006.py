import unittest
from common import engine,HERE,REV,bear
from relic_lab import prepare,db
from equipment_trials import raw_trial
from profession import PROF,pair_signature
from cost import cost,model
from itertools import combinations

class MissionTests(unittest.TestCase):
    def test_patch(self):
        self.assertEqual(engine.load(HERE/'ENGINE_VALIDATION.json')['status'],'pass')
        self.assertEqual(engine.LOCK['engine_commit'],REV)
    def test_idol(self):
        r=prepare('cat','raid-rear-180',220606,'bleed-pool','base','screen')
        self.assertEqual(engine.only_player(r['raid'])['equipment']['items'][16]['id'],220606)
    def test_artisan(self):
        r=raw_trial('cat',272427,'bleed-pool',273890,'holdout')
        equipped=engine.only_player(r['raid'])['equipment']['items']
        self.assertEqual(sum(db()[i['id']].get('limitCategory')==708 for i in equipped if i),1)
    def test_cost(self):
        self.assertIsNone(cost({'Dust':2},{})['total'])
        self.assertEqual(cost({'Dust':2},{'Dust':5})['total'],10)
        self.assertIsNone(model(dict(materials={},quotes={}))['switch_gold_equivalent'])
    def test_pairs(self):
        pairs=list(combinations(PROF,2))
        self.assertEqual(len(pairs),36)
        self.assertTrue(pair_signature(('Skinning','Enchanting'))['enchanting'])
    def test_sources(self):
        self.assertEqual(db()[279251]['itemEffects'][0]['buffId'],1306483)
        self.assertEqual(db()[273889]['limitCategory'],708)
if __name__=='__main__':unittest.main()
