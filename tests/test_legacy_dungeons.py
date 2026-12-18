import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_anywhere  # noqa: E402


class LegacyDungeonCatalogTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "research/legacy-dungeons.json").read_text(encoding="utf-8"))

    def test_bands_are_valid_and_names_unique(self):
        seen = set()
        for row in self.data["dungeons"]:
            self.assertTrue(1 <= row["low"] <= row["high"] <= 60, row["name"])
            self.assertIn(row["source"], self.data["sources"])
            for name in [row["name"], *row.get("aliases", [])]:
                key = name.lower()
                self.assertNotIn(key, seen, name)
                seen.add(key)

    def test_every_spelunker_criterion_has_a_band(self):
        names = {row["name"] for row in self.data["dungeons"]}
        counts = {c["name"]: len(c["criteria"]) for c in self.data["challenges"]}
        self.assertEqual(counts, {"Novice Spelunker": 6, "Experienced Spelunker": 10, "Master Spelunker": 17})
        for challenge in self.data["challenges"]:
            for criterion in challenge["criteria"]:
                self.assertIn(criterion, names, challenge["name"])

    def test_addon_copy_matches_catalog(self):
        source = (ROOT / "addon/ForeverCommandCenter/Legacy.lua").read_text(encoding="utf-8")
        self.assertEqual(source, build_anywhere.with_legacy_dungeons(source),
                         "Run python tools/build_anywhere.py after editing research/legacy-dungeons.json")

    def test_catalog_is_served_and_cached(self):
        self.assertIn('"/research/legacy-dungeons.json"', (ROOT / "local_bridge/dashboard/sw.js").read_text())
        from local_bridge import server
        self.assertIn("legacy-dungeons.json", server._RESEARCH_FILES)


if __name__ == "__main__":
    unittest.main()
