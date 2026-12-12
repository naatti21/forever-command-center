import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LegacyTreeCatalogTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "research/legacy-tree.json").read_text(encoding="utf-8"))
        self.perks = {perk["key"]: (tree["id"], perk) for tree in self.data["trees"] for perk in tree["perks"]}

    def test_matches_the_optimizer_rules(self):
        from local_bridge.legacy_optimizer import PERKS, LAUNCH_SPEND_CAP
        self.assertEqual(self.data["pointCap"], LAUNCH_SPEND_CAP)
        self.assertEqual(set(self.perks), set(PERKS))
        for key, (tree, max_rank, gate, prerequisite) in PERKS.items():
            catalog_tree, perk = self.perks[key]
            self.assertEqual((catalog_tree, perk["maxRank"], perk["gate"]), (tree, max_rank, gate), key)
            requires = perk.get("requires")
            self.assertEqual((requires["perk"], requires["rank"]) if requires else None, prerequisite, key)

    def test_layout_has_no_overlapping_slots(self):
        for tree in self.data["trees"]:
            slots = [(perk["gate"], perk["col"]) for perk in tree["perks"]]
            self.assertEqual(len(slots), len(set(slots)), tree["id"])
            for perk in tree["perks"]:
                self.assertIn(perk["gate"], self.data["gates"])
                self.assertTrue(0 <= perk["col"] < self.data["columns"])
                self.assertTrue(perk["effect"])

    def test_app_perk_list_matches(self):
        source = (ROOT / "local_bridge/dashboard/unified.js").read_text(encoding="utf-8")
        listed = set(re.search(r'const knownPerks=new Set\("([^"]+)"', source).group(1).split())
        self.assertEqual(listed, set(self.perks))

    def test_catalog_and_model_are_served_and_cached(self):
        worker = (ROOT / "local_bridge/dashboard/sw.js").read_text()
        self.assertIn('"/research/legacy-tree.json"', worker)
        self.assertIn('"/legacy-model.js"', worker)
        from local_bridge import server
        self.assertIn("legacy-tree.json", server._RESEARCH_FILES)
        self.assertIn("/legacy-model.js", server._ASSETS)


if __name__ == "__main__":
    unittest.main()
