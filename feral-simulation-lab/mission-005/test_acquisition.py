import unittest

from acquisition import admits, cheapest_front, passes_survival
from acquisition_cost import darkmoon, geometric, model


class AcquisitionTests(unittest.TestCase):
    def test_ticket_routes_no_prices(self):
        r={v['item']:v for v in darkmoon(0,{})}
        self.assertEqual(r['Thorium Widget']['raw_materials'],{'Thorium Bar':1080,'Runecloth':360})
        self.assertEqual(r['Dense Grinding Stone']['raw_materials'],{'Dense Stone':1920})
        self.assertEqual(r['Rugged Armor Kit']['raw_materials'],{'Rugged Leather':2400})
        self.assertEqual(r['Evil Bat Eye']['units_total'],600)
        self.assertIsNone(r['Dense Grinding Stone']['finished_cost_copper'])

    def test_ticket_balance_and_unit_quotes(self):
        row=darkmoon(1181,{'Dense Grinding Stone':1,'Dense Stone':2})[0]
        self.assertEqual(row['finished_cost_copper'],8)
        self.assertEqual(row['materials_cost_copper_before_craft_fee'],64)
        self.assertEqual(darkmoon(1200,{})[0]['materials_cost_copper_before_craft_fee'],0)
        with self.assertRaises(ValueError):model({'unit_prices_copper':{'Runecloth':1}})

    def test_run_distribution(self):
        self.assertEqual(geometric(1,1)['p95_kills'],1)
        self.assertEqual(geometric(.5,.5)['mean_eligible_kills'],4)
        self.assertEqual(geometric(.5,1)['p90_kills'],4)

    def test_routes_alternatives_and_partial_order(self):
        self.assertFalse(admits({'head':['quest'],'neck':['dungeon']},{'dungeon'}))
        self.assertTrue(admits({'head':['quest','dungeon'],'neck':['dungeon']},{'dungeon'}))
        a={'effort':{'crafted_slots':1,'event_slots':1}}
        b={'effort':{'crafted_slots':1,'event_slots':0}}
        c={'effort':{'crafted_slots':0,'event_slots':2}}
        self.assertEqual(cheapest_front([a,b,c]),[b,c])

    def test_death_cap_uses_interval(self):
        r=dict(iterations=20000,death_probability=0,landed_physical_ehp=24500,
               dtps=550,dtps_ci95_half=1,tmi=7,tmi_ci95_half=.2)
        self.assertTrue(passes_survival(r,3.3))
        self.assertFalse(passes_survival(dict(r,death_probability=.001),3.3))
        self.assertFalse(passes_survival(dict(r,dtps=599),3.3))
