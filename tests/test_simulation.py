"""Desktop simulation: search logic, wowsimcli adapter, job service and HTTP contract."""
import http.client
import json
import random
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path

from local_bridge.server import make_server
from local_bridge.simulation.engine import Sample, WowsimsEngine, equipment_from_observation
from local_bridge.simulation.optimize import Budget, optimize, tune_thresholds
from local_bridge.simulation.race import race
from local_bridge.simulation.service import SimulationService
from local_bridge.simulation.space import Config, Trees, load_thresholds

FAKE = Path(__file__).with_name("fixtures") / "fake_wowsimcli.py"
CAT_TALENTS = "050021-53200032123012125001-055"
BEAR_TALENTS = "050022-5023030212310112501-055"
CAT = {"id": "cat-raid", "spec": "cat"}


class MockEngine:
    """Known optimum: Shifting Power ceiling 47 and Bite target 70, plus per-talent weights."""
    commit = "mock"

    def __init__(self):
        rng = random.Random(7)
        self.trees = Trees()
        self.weights = [rng.gauss(0, 3) for _ in self.trees.talents]

    def mean(self, config):
        ranks = self.trees.decode(config.talents)
        value = 900 + sum(w * r for w, r in zip(self.weights, ranks))
        th = dict(config.thresholds)
        value -= 0.08 * (th.get("Shifting Power energy ceiling", 53) - 47) ** 2
        value -= 0.05 * (th.get("Bite energy target", 75) - 70) ** 2
        return value

    def run(self, context, config, gear, seed, iterations):
        common = random.Random(seed)
        own = random.Random(seed * 7919 + zlib.crc32(config.key().encode()))
        mu = self.mean(config)
        return Sample({"dps": [mu + common.gauss(0, 40) + own.gauss(0, 3) for _ in range(iterations)]})


class SearchTests(unittest.TestCase):
    def test_talent_strings_and_moves_are_legal(self):
        trees = Trees()
        for text in (CAT_TALENTS, BEAR_TALENTS):
            build = trees.decode(text)
            self.assertTrue(trees.legal(build))
            self.assertEqual(trees.encode(build), text)
            self.assertTrue(all(trees.legal(m) for m in trees.moves(build)))

    def test_threshold_rendering_units(self):
        cat = {t.name: t for t in load_thresholds("cat")}
        self.assertEqual(cat["Bite minimum Rip remaining without Blood Frenzy"].render(4.3), "4.5s")
        self.assertEqual(cat["Shifting Power energy ceiling"].render(99), "75")
        bear = {t.name: t for t in load_thresholds("bear")}
        self.assertEqual(bear["Barkskin health threshold"].render(61), "60%")

    def test_race_drops_bad_candidates_early(self):
        engine = MockEngine()
        configs = [Config(CAT_TALENTS, (("Shifting Power energy ceiling", v),)) for v in (30, 47, 75)]
        result = race(engine, CAT, configs, {}, block=250, cap=8000)
        self.assertEqual(dict(result.best.thresholds)["Shifting Power energy ceiling"], 47)
        self.assertLess(result.iterations_spent, 3 * 8000)

    def test_threshold_tuning_finds_known_optimum(self):
        engine = MockEngine()
        thresholds = [t for t in load_thresholds("cat") if t.name in ("Shifting Power energy ceiling", "Bite energy target")]
        best, _ = tune_thresholds(engine, CAT, Config(CAT_TALENTS), {}, thresholds, "dps",
                                  Budget(block=250, cap=4000), 101)
        found = dict(best.thresholds)
        self.assertLessEqual(abs(found["Shifting Power energy ceiling"] - 47), 2)
        self.assertLessEqual(abs(found["Bite energy target"] - 70), 2)

    def test_optimizer_never_returns_a_worse_build(self):
        engine = MockEngine()
        thresholds = [t for t in load_thresholds("cat") if t.name == "Shifting Power energy ceiling"]
        start = Config(CAT_TALENTS, (("Shifting Power energy ceiling", 53.0),))
        budget = Budget(block=200, cap=1600, neighbors=8, jumps=1, generations=2, finalists=2, holdout_iterations=1600)
        out = optimize(engine, CAT, [start], {}, Trees(), thresholds, budget=budget, log=lambda _: None)
        self.assertTrue(Trees().legal(Trees().decode(out["best"].talents)))
        self.assertGreaterEqual(engine.mean(out["best"]), engine.mean(start))


class AdapterTests(unittest.TestCase):
    def test_observed_equipment_maps_to_wowsims_slot_order(self):
        spec = equipment_from_observation([
            {"slot": 1, "itemID": 100, "enchantID": 5}, {"slot": 15, "itemID": 150},
            {"slot": 16, "itemID": 160, "suffixID": -7}, {"slot": 4, "itemID": 40}, {"slot": 19, "itemID": 190}])
        items = spec["items"]
        self.assertEqual(len(items), 17)
        self.assertEqual(items[0], {"id": 100, "enchant": 5})
        self.assertEqual(items[3], {"id": 150})
        self.assertEqual(items[14], {"id": 160, "randomSuffix": -7})
        self.assertNotIn({"id": 40}, items)
        with self.assertRaises(ValueError):
            equipment_from_observation([{"slot": 4, "itemID": 40}])

    def test_request_writes_talents_thresholds_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = WowsimsEngine("unused", "v", Path(tmp), load_thresholds("cat"))
            config = Config("05-5-5", (("Bite minimum Rip remaining without Blood Frenzy", 4.3),
                                       ("Not in the APL", 1.0)))
            req = engine.request({"spec": "cat", "duration": 15, "front": True}, config, {}, 9, 700)
            player = req["raid"]["parties"][0]["players"][0]
            values = {v["name"]: v["value"] for v in player["rotation"]["valueVariables"]}
            self.assertEqual(player["talentsString"], "05-5-5")
            self.assertEqual(values["Bite minimum Rip remaining without Blood Frenzy"], {"const": {"val": "4.5s"}})
            self.assertEqual(req["encounter"]["duration"], 15)
            self.assertTrue(player["inFrontOfTarget"])
            self.assertEqual(req["simOptions"]["randomSeed"], "9")
            self.assertEqual(engine.missing, {"Not in the APL"})

    def test_fake_cli_round_trip_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            engine = WowsimsEngine([sys.executable, str(FAKE)], "v-test", Path(tmp), on_run=runs.append)
            sample = engine.run({"spec": "cat"}, Config(CAT_TALENTS), {}, 5, 50)
            self.assertEqual(len(sample.metrics["dps"]), 50)
            self.assertEqual(len(sample.metrics["tps"]), 50)
            again = engine.run({"spec": "cat"}, Config(CAT_TALENTS), {}, 5, 50)
            self.assertEqual(sample.metrics, again.metrics)
            self.assertEqual(len(list(Path(tmp).glob("*.json"))), 1)
            with self.assertRaisesRegex(RuntimeError, "bad talents"):
                engine.run({"spec": "cat"}, Config("9-0-0"), {}, 5, 50)


class ServiceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.service = SimulationService(Path(tmp.name), FAKE, launcher=(sys.executable,))

    def wait(self):
        for _ in range(600):
            job = self.service.status()["job"]
            if job["state"] != "running":
                return job
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_status_reports_engine_and_contexts(self):
        status = self.service.status()
        self.assertEqual(status["engine"]["version"], "v0.0.0-test")
        self.assertIn("cat-raid", [c["id"] for c in status["contexts"]])
        self.assertEqual(status["defaults"]["cat"]["talents"], CAT_TALENTS)
        trees = status["trees"]
        self.assertEqual([len(t["talents"]) for t in trees], [16, 20, 16])
        self.assertEqual(trees[1]["talents"][0]["spellId"], 16934)

    def test_single_and_compare_jobs_save_results(self):
        self.service.start({"mode": "single", "context": "cat-burst", "talents": [CAT_TALENTS], "iterations": 600,
                            "gear": {"source": "observed", "character": "Vanu",
                                     "equipment": [{"slot": 1, "itemID": 123, "enchantID": 0}]}})
        job = self.wait()
        self.assertEqual(job["state"], "done", job)
        row = job["result"]["rows"][0]
        self.assertEqual(row["iterations"], 600)
        self.assertGreater(row["ci95"], 0)
        self.assertEqual(job["gear"], "Observed gear of Vanu")
        self.service.start({"mode": "compare", "context": "cat-raid", "talents": [CAT_TALENTS, "050021-532000321230121251-055"]})
        job = self.wait()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(len(job["result"]["rows"]), 2)
        self.assertTrue(all(r["meanCi95"] > 0 for r in job["result"]["rows"]))
        self.assertEqual(len(self.service.results()), 2)

    def test_invalid_requests_are_rejected(self):
        bad = [{"mode": "x", "context": "cat-raid", "talents": [CAT_TALENTS]},
               {"mode": "single", "context": "nope", "talents": [CAT_TALENTS]},
               {"mode": "single", "context": "cat-raid", "talents": ["not talents"]},
               {"mode": "optimize", "context": "cat-raid", "talents": ["05-5-5"]},
               {"mode": "single", "context": "cat-raid", "talents": [CAT_TALENTS], "iterations": 10},
               {"mode": "single", "context": "cat-raid", "talents": [CAT_TALENTS], "extra": 1}]
        for body in bad:
            with self.assertRaises(ValueError, msg=body):
                self.service.start(body)

    def test_missing_engine_blocks_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            service = SimulationService(Path(tmp))
            service.cli_override = None
            if service.engine_path() is None:
                with self.assertRaisesRegex(RuntimeError, "Install"):
                    service.start({"mode": "single", "context": "cat-raid", "talents": [CAT_TALENTS]})


class SimulationHTTPTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.server = make_server(None, 0, simulation=SimulationService(Path(tmp.name), FAKE, launcher=(sys.executable,)))
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request(method, path, body, headers or {})
            response = conn.getresponse()
            raw = response.read()
            is_json = response.getheader("Content-Type", "").startswith("application/json")
            return response.status, json.loads(raw or b"{}") if is_json else raw
        finally:
            conn.close()

    def test_status_start_and_write_protection(self):
        code, status = self.request("GET", "/api/v1/sim/status")
        self.assertEqual(code, 200)
        self.assertTrue(status["engine"]["available"])
        body = json.dumps({"mode": "single", "context": "cat-raid", "talents": [CAT_TALENTS], "iterations": 500})
        headers = {"Origin": self.origin, "Content-Type": "application/json", "X-FCC-Request": "1"}
        self.assertEqual(self.request("POST", "/api/v1/sim/start", body, {**headers, "Origin": "http://evil.example"})[0], 403)
        self.assertEqual(self.request("POST", "/api/v1/sim/start", body, {k: v for k, v in headers.items() if k != "X-FCC-Request"})[0], 403)
        code, job = self.request("POST", "/api/v1/sim/start", body, headers)
        self.assertEqual(code, 200, job)
        self.assertEqual(job["state"], "running")
        code, error = self.request("POST", "/api/v1/sim/start", json.dumps({"mode": "nope"}), headers)
        self.assertEqual(code, 400)
        self.assertIn("mode", error["error"])
        for _ in range(200):
            if self.request("GET", "/api/v1/sim/status")[1]["job"]["state"] != "running":
                break
            time.sleep(0.05)
        self.assertEqual(self.request("GET", "/simulation.js")[0], 200)


if __name__ == "__main__":
    unittest.main()


class FreshnessTest(unittest.TestCase):
    def test_reads_latest_engine_and_watch_issue_and_stays_offline_by_default(self):
        import io as _io
        from unittest import mock
        from local_bridge.simulation import service as svc
        with tempfile.TemporaryDirectory() as tmp:
            offline = SimulationService(Path(tmp))
            self.assertEqual(offline.freshness(), {})
            answers = {svc.LATEST_RELEASE: {"tag_name": "v1.0.36"},
                       svc.WATCH_ISSUES: [{"html_url": "https://github.com/x/y/issues/3", "updated_at": "2026-12-10T03:40:00Z"}]}

            def fake(request, timeout):
                return _io.BytesIO(json.dumps(answers[request.full_url]).encode())
            with mock.patch.object(svc.urllib.request, "urlopen", fake):
                offline._check_freshness()
            fresh = offline.freshness()
            self.assertEqual(fresh["latestEngine"], "v1.0.36")
            self.assertEqual(fresh["watch"], {"open": True, "url": "https://github.com/x/y/issues/3",
                                              "updatedAt": "2026-12-10T03:40:00Z"})


class StatWeightsTest(unittest.TestCase):
    def test_weights_follow_the_engine_and_make_a_pawn_string(self):
        from local_bridge.simulation.weights import pawn_string, stat_weights
        from local_bridge.simulation.service import CONTEXTS
        with tempfile.TemporaryDirectory() as tmp:
            engine = WowsimsEngine([sys.executable, str(FAKE)], "v-test", Path(tmp))
            cat = next(c for c in CONTEXTS if c["id"] == "cat-raid")
            out = stat_weights(engine, cat, Config("050021-53200032123012125001-055"), {}, iterations=1000, block=500)
            rows = {r["key"]: r for r in out["rows"]}
            self.assertAlmostEqual(rows["agility"]["perPoint"], 0.5, places=6)
            self.assertAlmostEqual(rows["crit"]["weight"], 1.6, places=6)
            self.assertAlmostEqual(rows["haste"]["weight"], 0.0, places=6)
            self.assertEqual(out["iterations"], 1000)
            pawn = pawn_string("FCC Cat raid", out["rows"])
            self.assertTrue(pawn.startswith('( Pawn: v1: "FCC Cat raid": Class=Druid, Agility=1.00'))
            self.assertIn("CritRating=1.60", pawn)
            self.assertNotIn("HasteRating", pawn)
            bear = next(c for c in CONTEXTS if c["id"] == "bear-tank")
            out = stat_weights(engine, bear, Config("050022-5023030212310112501-055"), {}, iterations=500, block=500)
            armor = next(r for r in out["rows"] if r["key"] == "armor")
            self.assertAlmostEqual(armor["survivalPerPoint"], -0.02, places=6)


class StatWeightsProfileTest(unittest.TestCase):
    def test_profile_accepts_only_bounded_stat_weights(self):
        from local_bridge.anywhere_db import valid_profile
        base = {"role": "cat", "items": {}, "prices": {}, "decisions": {}}
        ok = {**base, "statWeights": {"cat": {"w": {"1": 1.0, "18": 0.79}, "at": 1796900000, "label": "Cat raid"}}}
        self.assertTrue(valid_profile(ok))
        for bad in ({"tank": {"w": {}, "at": 1}}, {"cat": {"w": {"99": 1}, "at": 1}}, {"cat": {"w": {"1": 1e9}, "at": 1}},
                    {"cat": {"w": {"1": float("nan")}, "at": 1}}, {"cat": {"w": {"1": 1}}}):
            self.assertFalse(valid_profile({**base, "statWeights": bad}), bad)


class AllClassesTest(unittest.TestCase):
    """Every preset in the class registry has a working base profile, fights and talent checks."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.service = SimulationService(Path(tmp.name), FAKE, launcher=(sys.executable,))

    def wait(self):
        for _ in range(600):
            job = self.service.status()["job"]
            if job["state"] != "running":
                return job
            time.sleep(0.05)
        self.fail("job did not finish")

    def test_every_preset_profile_matches_its_class_and_spec(self):
        from local_bridge.classes import CLASSES, PRESETS, SPECS
        from local_bridge.simulation.engine import load_profile
        for preset_id, (spec_id, _) in PRESETS.items():
            class_file, field = SPECS[spec_id][0], SPECS[spec_id][3]
            player = load_profile(preset_id)["raid"]["parties"][0]["players"][0]
            self.assertEqual(player["class"], "Class" + CLASSES[class_file]["name"], preset_id)
            self.assertIn(field, player, preset_id)
            trees = Trees.for_class(class_file)
            build = trees.decode(player["talentsString"])
            self.assertTrue(trees.legal(build, sum(build)), preset_id)
            self.assertLessEqual(sum(build), 51, preset_id)

    def test_status_lists_fights_and_trees_for_every_preset(self):
        from local_bridge.classes import CLASSES, PRESETS
        status = self.service.status()
        ids = [c["id"] for c in status["contexts"]]
        self.assertEqual(ids[:6], ["cat-raid", "cat-front", "cat-dungeon", "cat-burst", "bear-tank", "bear-long"])
        for preset_id in PRESETS:
            self.assertTrue(any(c["spec"] == preset_id for c in status["contexts"]), preset_id)
            self.assertIn(preset_id, status["defaults"])
        self.assertIn("mage-fire-raid", ids)
        self.assertNotIn("mage-fire-front", ids)  # casters have no positional fight
        self.assertIn("protection-warrior-tank", ids)
        self.assertEqual(set(status["treesByClass"]), set(CLASSES))
        self.assertEqual(status["registry"]["presets"]["mage-fire"]["classFile"], "MAGE")

    def test_a_mage_job_runs_and_warrior_weights_name_the_class(self):
        talents = self.service.status()["defaults"]["mage-fire"]["talents"]
        self.service.start({"mode": "single", "context": "mage-fire-raid", "talents": [talents], "iterations": 500})
        job = self.wait()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual((job["classFile"], job["specId"]), ("MAGE", "mage"))
        fury = self.service.status()["defaults"]["dps-warrior"]["talents"]
        self.assertEqual(fury.count("-"), 1)  # WoWSims leaves out an empty last tree
        self.service.start({"mode": "weights", "context": "dps-warrior-raid", "talents": [fury], "iterations": 500})
        job = self.wait()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual(job["result"]["reference"], "strength")
        self.assertIn("Class=Warrior, Strength=1.00", job["result"]["pawn"])

    def test_healer_weights_rank_healing_power_and_mana(self):
        holy = self.service.status()["defaults"]["priest-holy"]["talents"]
        self.service.start({"mode": "weights", "context": "priest-holy-raid", "talents": [holy], "iterations": 500})
        job = self.wait()
        self.assertEqual(job["state"], "done", job)
        self.assertEqual((job["classFile"], job["specId"], job["metric"]), ("PRIEST", "healer-priest", "hps"))
        result = job["result"]
        self.assertEqual(result["reference"], "healingPower")
        rows = {r["key"]: r for r in result["rows"]}
        self.assertAlmostEqual(rows["healingPower"]["weight"], 1.0, places=6)
        self.assertAlmostEqual(rows["mp5"]["weight"], 2.5, places=6)
        self.assertEqual(rows["mp5"]["index"], 31)
        self.assertIn("Class=Priest, Healing=1.00", result["pawn"])
        self.assertIn("Mp5=2.50", result["pawn"])

    def test_talents_are_checked_against_the_fight_class(self):
        with self.assertRaisesRegex(ValueError, "Mage talent trees|not legal|maximum rank"):
            self.service._check_talents("5" * 30 + "--", False, "MAGE")
        self.assertEqual(self.service._check_talents("30303213002-050530045122100231", False, "WARRIOR"),
                         "30303213002-050530045122100231-")
