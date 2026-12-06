import unittest

from local_bridge.snapshot import SnapshotError, normalize_snapshot
from tools.build_research_pack import ROOT, SOURCE_COMMIT, artifacts, build


class ResearchPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = build()
        cls.index = {i["id"]: i for i in cls.pack["items"]}

    def test_artifacts_match_compiler(self):
        for path, data in artifacts(self.pack).items():
            self.assertEqual(path.read_bytes(), data, str(path.relative_to(ROOT)))
        manifest = self.pack["manifest"]
        self.assertEqual(manifest["missions"], list(range(1, 7)))
        self.assertEqual(manifest["gameBuild"], "1.60.1.71139")
        for source in manifest["sources"].values():
            self.assertIn(SOURCE_COMMIT, source)

    def test_item_and_dungeon_references(self):
        self.assertEqual(len(self.index), len(self.pack["items"]))
        for item in self.index.values():
            self.assertTrue(item["id"] > 0)
            self.assertEqual(item["source"], f'https://www.wowhead.com/forever/item={item["id"]}')
            self.assertLessEqual(item["uses"].keys(), {"cat", "bear"})
            self.assertNotIn(item["id"], item["alternatives"])
            self.assertLessEqual(set(item["alternatives"]), self.index.keys())
            for rank in item["ranking"]:
                self.assertGreater(rank["rank"], 0)
                self.assertIn(rank["evidence"], self.pack["evidence"])
                self.assertRegex(rank["run"], "^[a-f0-9]{64}$")
            self.assertNotIn("dropChance", item)
        for dungeon in self.pack["dungeons"]:
            self.assertLessEqual(set(dungeon["items"]), self.index.keys())
        brd = next(d for d in self.pack["dungeons"] if d["name"] == "Blackrock Depths")
        self.assertIn(22397, brd["items"])
        self.assertTrue(any(r["npc"] == "Lord Roccor" for r in self.index[22397]["routes"]))

    def test_leveling_route_is_available_from_dungeon_and_item_lookup(self):
        hammer = self.index[7230]
        deadmines = next(d for d in self.pack["dungeons"] if d["name"] == "The Deadmines")
        self.assertEqual(deadmines["items"].count(7230), 1)
        self.assertEqual(hammer["horizon"], "leveling")
        self.assertTrue(any(r.get("npc") == "Mr. Smite" and r.get("zone") == deadmines["name"]
                            for r in hammer["routes"]))

    def test_mission_006_situational_results(self):
        contexts = {220606: "raid-rear-180", 22397: "raid-front-180", 272427: "raid-rear-180",
                    272428: "raid-mt", 23198: "dungeon-pack"}
        self.assertEqual({i: self.index[i]["finding"]["context"] for i in contexts}, contexts)
        self.assertEqual(self.index[220606]["recipe"], 249529)
        self.assertEqual(self.index[220606]["reagents"]["Illusion Dust"], 6)
        self.assertEqual(self.index[279251]["horizon"], "raid")
        rear = next(row for row in self.pack["relicComparisons"] if row["context"] == "raid-rear-180")
        self.assertEqual((rear["first"], rear["second"]), (220606, 272427))
        self.assertAlmostEqual(rear["delta"], 6.31, places=2)

    def test_old_characters_and_new_optional_data(self):
        row = dict(firstName="Test", surname="Player", name="Test Player", level=22)
        saved = {"schemaVersion": 2, "characters": {"name:4:TestPlayer": row}}
        self.assertNotIn("talents", normalize_snapshot(saved)["characters"][0])
        row.update(talents=[dict(nodeID=11, spellID=16934, rank=2)], talentStatus="ok",
                   equipment=[dict(slot=18, itemID=220606, enchantID=0, suffixID=-17)], stats={"strength": 40})
        entry = normalize_snapshot(saved)["characters"][0]
        self.assertEqual(entry["talents"], row["talents"])
        self.assertEqual(entry["equipment"], row["equipment"])
        row["lastKnownEquipment"] = row.pop("equipment")
        row["lastKnownEquipmentAt"] = 1796000000
        row["lastKnownRestedXP"] = 0
        older = normalize_snapshot(saved)["characters"][0]
        self.assertNotIn("equipment", older)
        self.assertEqual(older["lastKnownEquipment"], row["lastKnownEquipment"])
        self.assertEqual(older["lastKnownRestedXP"], 0)
        row["talents"] = {}
        self.assertEqual(normalize_snapshot(saved)["characters"][0]["talents"], [])
        row["talents"] = [dict(nodeID=11, spellID=16934, rank=True)]
        with self.assertRaises(SnapshotError):
            normalize_snapshot(saved)


if __name__ == "__main__":
    unittest.main()
