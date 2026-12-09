import unittest

from local_bridge.anywhere_db import valid_comparison
from local_bridge.legacy_optimizer import simulate
from local_bridge.snapshot import normalize_snapshot, SnapshotError


class BriefingOptimizerTests(unittest.TestCase):
    def test_outdoor_recovery_excluded_from_dungeon(self):
        evidence = {"qualifying_killing_blows": 25, "measured_minutes_saved_per_thrill_rank": 9,
                    "initial_rested_xp": 12000, "base_kill_xp": 1000}
        outside = simulate("leveling", evidence, point_budget=1)
        inside = simulate("leveling", {**evidence,"activity":"dungeon"}, point_budget=1)
        self.assertEqual(outside["next_rank"]["perk"],"thrill_of_adventure")
        self.assertEqual(inside["value"],0)
        self.assertIsNone(inside["next_rank"])
        self.assertEqual(inside["details"]["qualifying_killing_blows"],0)
        rest = next(x for x in inside["next_ranks"] if x["perk"]=="well_rested")
        self.assertEqual(rest["extra_kill_xp_used"],0)

    def test_diplomat_next_point_can_save_no_run(self):
        current = {"reinforce":5, "diplomat":2}
        result = simulate("reputation", {"remaining_reputation":9600,"reputation_per_action":1000,
                    "observed_payouts_by_rank":{"2":1040,"3":1060}}, point_budget=8,current=current)
        self.assertEqual(result["current"]["details"]["actions_with_perk"],10)
        diplomat = next(x for x in result["next_ranks"] if x["perk"]=="diplomat")
        self.assertEqual(diplomat["runs_saved"],0)
        self.assertIsNone(result["next_rank"])

    def test_paid_respec_needs_quote_and_verification(self):
        current={"well_rested":5,"talented":1}
        inputs={"crafts_without_perk":20,"expected_crafts_by_rank":{"1":19,"2":18,"3":17,"4":16,"5":15},
                "gold_per_craft":2,"materials_per_attempt":{"Cloth":3}}
        blocked=simulate("crafting",inputs,current=current,point_budget=6,allow_respec=True)
        expensive=simulate("crafting",inputs,current=current,point_budget=6,allow_respec=True,respec_gold=15,reset_verified=True)
        cheap=simulate("crafting",inputs,current=current,point_budget=6,allow_respec=True,respec_gold=4,reset_verified=True)
        self.assertEqual(blocked["paid_respec"]["status"],"keep_current")
        self.assertEqual(expensive["paid_respec"]["net_gold"],-5)
        self.assertEqual(cheap["paid_respec"]["net_gold"],6)
        self.assertEqual(cheap["details"]["expected_materials"],{"Cloth":45})

    def test_optional_quest_and_scenario_schema(self):
        row=dict(firstName="Feral",surname="Druid",name="Feral Druid",level=22,
                 quests=[dict(id=12,ready=False),dict(id=13)])
        raw=dict(schemaVersion=2,characters={"name:5:FeralDruid":row})
        self.assertEqual(normalize_snapshot(raw)["characters"][0]["quests"],row["quests"])
        row["quests"].append(dict(id=12,ready=True))
        with self.assertRaises(SnapshotError): normalize_snapshot(raw)
        self.assertTrue(valid_comparison({"dungeons":{"Shadowfang Keep":{"minutes":[25,35],"access":"confirmed"}}}))
        self.assertFalse(valid_comparison({"killXPPerHour":[1000,10]}))
