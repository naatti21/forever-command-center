import unittest
from copy import deepcopy
from runtime import engine
import pair_lab
import slot_lab

class RequestIsolationTests(unittest.TestCase):
    def test_ctrl_gear(self):
        before=deepcopy(engine.GEAR['no-pvp'])
        req=slot_lab.get_request('cat',slot_lab.PRIMARY['cat'],'off_hand',13353,0,'screen')
        self.assertEqual(slot_lab.raw_items(req)[14]['id'],18376)
        req=slot_lab.get_request('cat',slot_lab.PRIMARY['cat'],'main_hand',18420,1896,'screen')
        self.assertFalse(slot_lab.raw_items(req)[15].get('id'))
        pair_lab.prepare('trinket',(11815,13965),'cat-raid','screen')
        self.assertEqual(before,engine.GEAR['no-pvp'])

    def test_excluded_rings(self):
        self.assertTrue(all(not ({275981,275984}&set(pair)) for pair in pair_lab.candidates('ring')))
