import copy
import unittest

from local_bridge.snapshot import SnapshotError, normalize_snapshot


class LegacyTrackerTest(unittest.TestCase):
    def setUp(self):
        self.row = dict(name="Feral Druid", firstName="Feral", surname="Druid", level=27)
        self.snapshot = {"schemaVersion": 2, "characters": {"name:5:FeralDruid": self.row}}
        self.tracker = {
            "capturedAt": 99,
            "challengeCapturedAt": 97,
            "allocationCapturedAt": 99,
            "hardcore": False,
            "challenges": [
                {"id": 62031, "name": "Novice Spelunker", "points": 1, "criteria": [
                    {"index": 1, "name": "Shadowfang Keep", "assetID": 4275, "complete": False},
                    {"index": 2, "name": "The Deadmines", "complete": True},
                    {"index": 3},
                ]},
            ],
            "allocations": {},
        }

    def normalized(self):
        return normalize_snapshot(self.snapshot)["characters"][0]

    def test_existing_rows_need_no_legacy(self):
        self.assertNotIn("legacy", self.normalized())

    def test_unknown_false_true_remain_distinct(self):
        self.row["legacy"] = copy.deepcopy(self.tracker)
        actual = self.normalized()["legacy"]
        missing, complete, unknown = actual["challenges"][0]["criteria"]
        self.assertIs(missing["complete"], False)
        self.assertIs(complete["complete"], True)
        self.assertNotIn("complete", unknown)
        self.assertEqual(actual["allocations"], [])
        self.assertIs(actual["hardcore"], False)
        self.assertEqual(actual["challengeCapturedAt"], 97)

    def test_rejects_duplicate_criterion_id(self):
        self.row["legacy"] = copy.deepcopy(self.tracker)
        self.row["legacy"]["challenges"][0]["criteria"].append({"index": 1})
        with self.assertRaises(SnapshotError):
            self.normalized()

    def test_rejects_numeric_completion_and_future_sub_capture(self):
        self.row["legacy"] = copy.deepcopy(self.tracker)
        self.row["legacy"]["challenges"][0]["criteria"][0]["complete"] = 0
        with self.assertRaises(SnapshotError):
            self.normalized()
        self.row["legacy"] = copy.deepcopy(self.tracker)
        self.row["legacy"]["challengeCapturedAt"] = 100
        with self.assertRaises(SnapshotError):
            self.normalized()
