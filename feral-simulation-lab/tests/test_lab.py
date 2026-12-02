"""Laboratorion rajapinta- ja regressiotestit."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lab import ROOT, compare, load, only_player, sha, validate
from study import CAT_APL, CLI, SOURCE, parse_siml, validate_gear, validate_talents

ARCHIVE = ROOT / "results/gate1-validation"


class GateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = load(ARCHIVE / "published/result.json")
        cls.local = load(ARCHIVE / "local-1/result.json")

    def test_published_and_compiled_match(self):
        for result in (self.reference, self.local, load(ARCHIVE / "local-2/result.json")):
            validate(result, 1000)
            self.assertEqual(compare(self.reference, result), 0.0)

    def test_run_artifact_checksums(self):
        for pair in load(ARCHIVE / "comparison.json")["runs"]:
            path = ARCHIVE / pair["run_id"]
            self.assertEqual(pair["request_sha256"], sha(path / "request.json"))
            self.assertEqual(pair["result_sha256"], sha(path / "result.json"))
            self.assertEqual(sha(path / "request.json"), sha(ROOT / "profiles/reference-cat.json"))

    def test_engine_error_rejected(self):
        invalid = copy.deepcopy(self.local)
        invalid["error"] = {"message": "Test fixture"}
        with self.assertRaisesRegex(ValueError, "RaidSimResult.error"):
            validate(invalid, 1000)

    def test_incomplete_execution_rejected(self):
        with self.assertRaisesRegex(ValueError, "Vajaa"):
            validate(self.local, 1001)

    def test_missing_stdev_rejected(self):
        invalid = copy.deepcopy(self.local)
        del only_player(invalid["raidMetrics"])["dps"]["stdev"]
        with self.assertRaises(KeyError):
            validate(invalid, 1000)

    def test_reordered_iterations_rejected(self):
        changed = copy.deepcopy(self.local)
        values = only_player(changed["raidMetrics"])["dps"]["allValues"]
        values[0], values[1] = values[1], values[0]
        with self.assertRaisesRegex(ValueError, "DPS-otos"):
            compare(self.reference, changed)


@unittest.skipUnless(SOURCE.exists(), "Upstream-checkout puuttuu")
class ProfileTests(unittest.TestCase):
    @unittest.skipUnless(CLI.exists(), "Käännetty CLI puuttuu")
    def test_reference_matches_upstream_siml_exports(self):
        player = only_player(load(ROOT / "profiles/reference-cat.json")["raid"])
        self.assertEqual(player["rotation"], parse_siml(SOURCE / CAT_APL))
        self.assertEqual(player["equipment"], parse_siml(SOURCE / "ui/specs/druid/feralcat/gear_sets/cat.gear.siml"))

    def test_cat_builds_have_legal_tiers_and_prerequisites(self):
        trees = load(SOURCE / "ui/sim/talents/trees/druid.json")
        for build in load(ROOT / "profiles/cat-talents.json").values():
            validate_talents(build, trees)

    def test_gear_slots_and_items_match_pinned_database(self):
        names = ("fresh", "dungeon", "prebis", "method", "bear")
        validate_gear({name: load(ROOT / "gear" / f"{name}.json") for name in names})


if __name__ == "__main__":
    unittest.main()
