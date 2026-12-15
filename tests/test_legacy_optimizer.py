import json
import unittest

from local_bridge.legacy_optimizer import simulate


class LegacyOptimizerTest(unittest.TestCase):
    def test_idle_alt_rest_rate_cap_and_rested_spending(self):
        inputs = {
            "current_level_xp": 10_000, "rest_hours": 240, "base_kill_xp": 20_000,
            "baseline_xp_per_hour": 20_000, "qualifying_killing_blows": 0,
        }
        no_perk = simulate("leveling", inputs, point_budget=0)
        one_rank = simulate("leveling", inputs, point_budget=1)
        full = simulate("leveling", inputs, point_budget=5)
        self.assertEqual(no_perk["details"]["rested_pool_xp"], 15_000)
        self.assertEqual(one_rank["details"]["rested_pool_xp"], 15_600)
        self.assertAlmostEqual(full["details"]["rested_pool_xp"], 18_000)
        self.assertEqual(full["recommended"], {"well_rested": 5})
        self.assertAlmostEqual(full["details"]["rested_bonus_xp_used"], 18_000)

    def test_cap_and_dungeon_do_not_sell_outdoor_recovery(self):
        for inputs in [{"character_level": 60}, {"activity": "dungeon"}]:
            result = simulate("leveling", {**inputs, "measured_minutes_saved_per_thrill_rank": 45}, point_budget=1)
            self.assertNotIn("thrill_of_adventure", result["recommended"])
            self.assertEqual(result["details"]["thrill_minutes_saved_measured_model"], 0)
            self.assertTrue(all("thrill_break_even_minutes" not in x for x in result["next_ranks"]))

    def test_reputation_distinguishes_raw_and_paid_values(self):
        result = simulate("reputation", {"remaining_reputation": 10200, "reputation_per_action": 101,
                          "payout_rounding": "floor"}, point_budget=6)
        self.assertAlmostEqual(result["details"]["reputation_per_action_unrounded"], 103.02)
        self.assertEqual(result["details"]["reputation_per_action_used"], 103)

    def test_rest_already_sufficient_for_kills(self):
        inputs = {"initial_rested_xp": 8_000, "base_kill_xp": 800}
        result = simulate("leveling", inputs, point_budget=1)
        self.assertEqual(result["value"], 0)
        self.assertEqual(result["recommended"], {})
        self.assertEqual(result["details"]["rested_bonus_xp_used"], 800)

    def test_open_world_thrill_recommendation_is_measured_estimate(self):
        inputs = {"measured_minutes_saved_per_thrill_rank": 5}
        outdoor = simulate("leveling", inputs, point_budget=1)
        instance = simulate("leveling", {**inputs, "qualifying_killing_blows": 0}, point_budget=1)
        self.assertEqual(outdoor["recommended"], {"thrill_of_adventure": 1})
        self.assertEqual(outdoor["details"]["thrill_kill_recovery_pct"], 1)
        self.assertEqual(instance["recommended"], {"well_rested": 1})
        self.assertEqual(instance["details"]["thrill_kill_recovery_pct"], 0)

    def test_talented_requires_well_rested_five_and_has_no_value_at_cap(self):
        inputs = {"measured_minutes_saved_per_talented_rank": 10}
        first = simulate("leveling", inputs, point_budget=5)
        sixth = simulate("leveling", inputs, point_budget=6)
        level_60 = simulate("leveling", {**inputs, "character_level": 60}, point_budget=10)
        self.assertNotIn("talented", first["recommended"])
        self.assertEqual(sixth["recommended"], {"well_rested": 5, "talented": 1})
        self.assertEqual(sixth["rank_path"][-1], {"perk": "talented", "rank": 1})
        self.assertIn("Blizzard support confirmed", " ".join(sixth["warnings"]))
        self.assertNotIn("talented", level_60["recommended"])
        self.assertEqual(level_60["details"]["rested_pool_xp"], 0)

    def test_shared_budget_is_total_and_no_implicit_respec(self):
        current = {"well_rested": 5}
        locked = simulate("reputation", point_budget=10, current=current)
        flex = simulate("reputation", point_budget=10, current=current, allow_respec=True)
        self.assertEqual(locked["recommended"], current)
        self.assertFalse(locked["requires_respec"])
        self.assertEqual(flex["recommended"].get("diplomat"), 4)
        self.assertTrue(flex["requires_respec"])
        full = simulate("reputation", {"remaining_reputation": 10_990, "reputation_per_action": 100}, point_budget=10)
        self.assertEqual(full["recommended"]["diplomat"], 5)
        self.assertEqual(full["details"]["actions_without_perk"], 110)
        self.assertEqual(full["details"]["actions_with_perk"], 100)
        self.assertEqual(full["rank_path"][5], {"perk": "diplomat", "rank": 1})

    def test_crafting_uses_observations_and_json_rank_strings(self):
        unknown = simulate("crafting", point_budget=5)
        self.assertIsNone(unknown["value"])
        self.assertNotIn("working_overtime", unknown["recommended"])
        inputs = json.loads('{"crafts_without_perk": 100, "gold_per_craft": 2, "expected_crafts_by_rank": {"1": 93, "2": 86}}')
        result = simulate("crafting", inputs, point_budget=2)
        self.assertEqual(result["recommended"], {"working_overtime": 2})
        self.assertEqual(result["value"], 28)
        self.assertEqual(result["details"]["expected_crafts"], 86)

    def test_scarce_only_and_input_validation(self):
        result = simulate("gathering", {"base_scarce_materials": 10}, point_budget=5)
        self.assertEqual(result["recommended"], {"bountiful_harvest": 5})
        self.assertEqual(result["value"], 10)
        self.assertIn("Scarce materials only", " ".join(result["warnings"]))
        for kwargs in (
            {"point_budget": 17},
            {"point_budget": 1.5},
            {"point_budget": True},
            {"allow_respec": "false"},
            {"point_budget": 8, "current": {"diplomat": 2, "reinforce": 4}},
            {"point_budget": 6, "current": {"talented": 1, "thrill_of_adventure": 5}},
            {"point_budget": 11, "current": {"well_rested": 5, "thrill_of_adventure": 3, "field_medicine": 1, "field_guide": 1, "frequent_flier": 1}},
            {"inputs": {"base_scarce_materials": float("nan")}},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                simulate("gathering", **kwargs)


if __name__ == "__main__":
    unittest.main()
