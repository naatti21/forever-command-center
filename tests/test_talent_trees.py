"""Talent trees for every class: generated files are current, served, and plans validate in profiles."""

import http.client
import json
import threading
import unittest
from pathlib import Path

from local_bridge.anywhere_db import valid_profile
from local_bridge.server import make_server
from tools import build_talent_trees as build

ROOT = Path(__file__).resolve().parents[1]


class GeneratedTreesTest(unittest.TestCase):
    def test_dashboard_json_matches_the_upstream_tree_files(self):
        committed = json.loads((ROOT / "local_bridge" / "dashboard" / "talent-trees.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(committed["classes"]), sorted(build.CLASSES))
        for token, (_, stem) in build.CLASSES.items():
            self.assertEqual(committed["classes"][token]["trees"], build.compact(stem), token)

    def test_addon_lua_lists_every_class(self):
        lua = (ROOT / "addon" / "ForeverCommandCenter" / "TalentTrees.lua").read_text(encoding="utf-8")
        for token in build.CLASSES:
            self.assertIn(f"    {token} = {{name = ", lua)
        toc = (ROOT / "addon" / "ForeverCommandCenter" / "ForeverCommandCenter.toc").read_text(encoding="utf-8")
        self.assertLess(toc.index("TalentTrees.lua"), toc.index("TalentPlan.lua"))
        self.assertLess(toc.index("TalentPlan.lua"), toc.index("ResearchUI.lua"))


class TalentPlanProfileTest(unittest.TestCase):
    base = {"role": "cat", "items": {}, "prices": {}, "decisions": {}}

    def test_profile_accepts_talent_plans_per_class(self):
        ok = {**self.base, "talentPlans": {"DRUID": {"talents": "050022-52200302123012125001-055", "label": "Build C", "savedAt": 1797000000},
                                           "MAGE": {"talents": "23-5-05"}}}
        self.assertTrue(valid_profile(ok))
        for bad in ({"DEATHKNIGHT": {"talents": "1"}}, {"DRUID": {"talents": "9-9-9"}}, {"DRUID": {"talents": "1-1-1-1"}},
                    {"DRUID": {}}, {"DRUID": {"talents": "1", "extra": 1}}, {"DRUID": {"talents": "1", "label": "x" * 200}}):
            self.assertFalse(valid_profile({**self.base, "talentPlans": bad}), bad)


class TalentAssetsHTTPTest(unittest.TestCase):
    def setUp(self):
        self.server = make_server(None, 0)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def test_talent_page_assets_are_served(self):
        for path in ("/talent-trees.json", "/talent-plan.js", "/talent-page.js"):
            client = http.client.HTTPConnection(*self.server.server_address, timeout=3)
            client.request("GET", path)
            response = client.getresponse()
            self.assertEqual(response.status, 200, path)
            response.read()
            client.close()
        worker = (ROOT / "local_bridge" / "dashboard" / "sw.js").read_text(encoding="utf-8")
        for path in ("/talent-trees.json", "/talent-plan.js", "/talent-page.js"):
            self.assertIn(f'"{path}"', worker)


if __name__ == "__main__":
    unittest.main()
