import unittest

from local_bridge.classes import CLASSES, SPECS, default_spec, registry, specs_for
from local_bridge.simulation.space import Trees
from local_bridge.simulation.weights import BY_SPEC, REFERENCE, STATS, pawn_string


class ClassRegistryTest(unittest.TestCase):
    def test_every_class_has_specs_and_a_loadable_talent_tree(self):
        for class_file in CLASSES:
            self.assertTrue(specs_for(class_file), class_file)
            trees = Trees.for_class(class_file)
            self.assertEqual(len(trees.splits), 4, class_file)
            empty = tuple(0 for _ in trees.talents)
            self.assertEqual(trees.encode(empty), "--")
            self.assertEqual(trees.decode("--"), empty)

    def test_spec_weights_use_known_stats_and_include_the_reference(self):
        for spec_id in SPECS:
            self.assertTrue(set(BY_SPEC[spec_id]) <= set(STATS), spec_id)
            self.assertIn(REFERENCE[spec_id], BY_SPEC[spec_id], spec_id)
            self.assertEqual(len(set(BY_SPEC[spec_id])), len(BY_SPEC[spec_id]), spec_id)

    def test_feral_stays_as_before(self):
        self.assertEqual(REFERENCE["cat"], "agility")
        self.assertEqual(BY_SPEC["cat"], ("agility", "strength", "attackPower", "hit", "crit", "haste", "expertise"))
        self.assertEqual(default_spec("DRUID"), "cat")
        self.assertEqual(default_spec(None), "cat")

    def test_tank_weights_normalise_to_a_threat_stat(self):
        self.assertEqual(REFERENCE["protection-warrior"], "strength")
        self.assertEqual(REFERENCE["protection-paladin"], "spellDamage")
        self.assertNotIn("stamina", {REFERENCE[k] for k, v in SPECS.items() if v[2] == "tank"})

    def test_default_spec_prefers_a_simulated_one(self):
        self.assertEqual(default_spec("PALADIN"), "protection-paladin")
        self.assertEqual(default_spec("PRIEST"), "shadow")
        self.assertEqual(default_spec("SHAMAN"), "elemental")

    def test_healers_simulate_healing_with_mana_stats(self):
        from local_bridge.classes import PRESETS, fights
        from local_bridge.simulation.weights import STATS
        for spec_id in ("holy-paladin", "healer-priest"):
            self.assertEqual(SPECS[spec_id][4], "upstream")
            self.assertEqual(REFERENCE[spec_id], "healingPower")
            self.assertIn("mp5", SPECS[spec_id][6])
        self.assertEqual(STATS["mp5"][1], 31)  # proto Stat MP5
        self.assertEqual(SPECS["restoration-druid"][4], "none")  # no healing spells in WoWSims Forever yet
        for preset_id in ("holy-paladin", "priest-holy", "priest-disc"):
            rows = fights(preset_id)
            self.assertEqual({r["metric"] for r in rows}, {"hps"})
            self.assertEqual([r["duration"] for r in rows], [180, 60])
            self.assertEqual(PRESETS[preset_id][0], rows[0]["specId"])

    def test_pawn_names_the_spec_class(self):
        rows = [{"pawn": "Strength", "weight": 1.0}, {"pawn": "CritRating", "weight": 0.8}]
        self.assertTrue(pawn_string("FCC Fury", rows, "dps-warrior").startswith('( Pawn: v1: "FCC Fury": Class=Warrior, Strength=1.00'))
        self.assertIn("Class=Druid", pawn_string("FCC Cat", rows))

    def test_registry_view_is_consistent(self):
        view = registry()
        for class_file, row in view["classes"].items():
            for spec_id in row["specs"]:
                self.assertEqual(view["specs"][spec_id]["classFile"], class_file)

    def test_profile_accepts_weights_for_any_spec(self):
        from local_bridge.anywhere_db import valid_profile
        base = {"role": "cat", "items": {}, "prices": {}, "decisions": {}}
        weights = {"w": {"0": 1.0}, "at": 1796900000}
        self.assertTrue(valid_profile({**base, "statWeights": {"dps-warrior": weights, "cat": weights}}))
        self.assertFalse(valid_profile({**base, "statWeights": {"tank": weights}}))
        self.assertFalse(valid_profile({**base, "role": "mage"}))


if __name__ == "__main__":
    unittest.main()
