"""Saved talent plans reach the addon as AppPlans.lua, and the talent-window check reaches the app."""

import http.client
import json
import re
import threading
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from local_bridge.anywhere_db import Database
from local_bridge.game_plans import GamePlans, addon_folder, character_keys, guides_from_profiles, plans_from_profiles, render, write
from local_bridge.saved_variables import parse_saved_variables
from local_bridge.server import make_server
from local_bridge.snapshot import SnapshotStore, normalize_snapshot

ROOT = Path(__file__).resolve().parents[1]
KEY = json.dumps(["Realm", "Anna", "Bear"])


def profile(**plans):
    return {"role": "cat", "items": {}, "prices": {}, "decisions": {}, "talentPlans": plans}


class GamePlanTests(unittest.TestCase):
    def test_character_keys_match_the_addon_and_snapshot_rule(self):
        self.assertEqual(character_keys(KEY), ["realm:5:Realmname:4:AnnaBear"])  # no legacy key: another realm's namesake must not match
        self.assertEqual(character_keys(json.dumps([None, "Ægir", "Other"])), ["name:5:ÆgirOther"])
        for bad in ("[]", "nope", json.dumps(["R", "", "B"]), json.dumps([1, "A", "B"])):
            self.assertEqual(character_keys(bad), [], bad)

    def test_render_is_data_only_whatever_the_profile_holds(self):
        evil = json.dumps(["R\"]] os.exit() --", "Anna\\", "Bear\n"])
        plans = plans_from_profiles({
            evil: profile(DRUID={"talents": "-5520", "label": 'x"); os.exit() --[[', "savedAt": 1797000000}),
            KEY: profile(MAGE={"talents": "23-5-05", "label": "Frost", "savedAt": 1797000100},
                         ROGUE={"talents": "9-9", "savedAt": 1}, DEATHKNIGHT={"talents": "5", "savedAt": 1},
                         PRIEST={"talents": "--", "savedAt": 1797000000}, HUNTER={"talents": "5", "savedAt": "x"}),
        })
        self.assertEqual([(p[1], p[2]) for p in plans], [("MAGE", "23-5-05"), ("DRUID", "-5520"), ("PRIEST", "")])  # emptied plan sent as t=""
        text = render(plans)
        text.encode("ascii")
        body = text.split("ns.appPlans = {\n", 1)[1]
        # Every line is one entry of quoted strings with decimal escapes and an integer.
        entry = re.compile(r'    \{k="(?:[ !#-\[\]-~]|\\\d{3})*", c="[A-Z]+", t="[0-5-]*", l="[^"\\]*", s=\d+\},')
        lines = body.splitlines()
        self.assertEqual(lines[-1], "}")
        for line in lines[:-1]:
            self.assertRegex(line, entry)
        self.assertNotIn('");', body)
        self.assertIn(r'\034', body)  # the quote in the realm is escaped, not written

    def test_builds_chosen_in_the_app_reach_the_game(self):
        guides = guides_from_profiles({KEY: {"guide": "warrior-arms"}, json.dumps([None, "Al", "Tank"]): {"guide": "shadow"},
                                       json.dumps(["R", "No", "Choice"]): {}, json.dumps(["R", "Bad", "One"]): {"guide": '"] os.exit()'}})
        self.assertEqual(guides, [("name:2:AlTank", "shadow"), ("realm:5:Realmname:4:AnnaBear", "warrior-arms")])
        self.assertTrue(render([], guides).endswith(
            'ns.appGuides = {\n    ["name:2:AlTank"] = "shadow",\n    ["realm:5:Realmname:4:AnnaBear"] = "warrior-arms",\n}\n'))

    def test_writes_only_when_the_plans_change_and_ships_an_empty_file(self):
        shipped = (ROOT / "addon" / "ForeverCommandCenter" / "AppPlans.lua").read_text(encoding="ascii")
        self.assertEqual(shipped, render([]))
        self.assertIn("AppPlans.lua", (ROOT / "addon" / "ForeverCommandCenter" / "ForeverCommandCenter.toc").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(write(tmp, "a"))
            self.assertFalse(write(tmp, "a"))
            self.assertTrue(write(tmp, "b"))
            self.assertEqual((Path(tmp) / "AppPlans.lua").read_text(), "b")
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["AppPlans.lua"])

    def test_bridge_keeps_the_addon_file_in_step_with_saved_plans(self):
        with tempfile.TemporaryDirectory() as tmp:
            client = Path(tmp) / "_forever_"
            saved = client / "WTF" / "Account" / "ACCOUNT" / "SavedVariables" / "ForeverCommandCenter.lua"
            saved.parent.mkdir(parents=True)
            plans = GamePlans(Database(Path(tmp) / "db.sqlite3"), saved)
            self.assertEqual(plans.refresh(10)["status"], "no-addon")
            addon = client / "Interface" / "AddOns" / "ForeverCommandCenter"
            addon.mkdir(parents=True)
            (addon / "ForeverCommandCenter.toc").write_text("## Title: FCC\nTalentPlan.lua\n")
            self.assertEqual(addon_folder(saved), addon)
            # An older addon (WoW was open during the update) does not load AppPlans.lua: not ready.
            self.assertEqual(plans.refresh(15)["status"], "addon-update")
            self.assertFalse((addon / "AppPlans.lua").exists())
            (addon / "ForeverCommandCenter.toc").write_text("## Title: FCC\n## Version: 0.19.0\nAppPlans.lua\nTalentPlan.lua\n")
            db = plans.database
            with db.transaction(write=True) as conn:
                db.put(conn, "profile", KEY, profile(DRUID={"talents": "-5520", "label": "Bear", "savedAt": 1797000000}))
            state = plans.refresh(20)
            receipt = ["realm:5:Realmname:4:AnnaBear", "DRUID", "-5520", 1797000000]
            self.assertEqual(state, {"status": "ready", "plans": 1, "writtenAt": 20, "receipts": [receipt]})
            text = (addon / "AppPlans.lua").read_text(encoding="ascii")
            self.assertIn('{k="realm:5:Realmname:4:AnnaBear", c="DRUID", t="-5520", l="Bear", s=1797000000},', text)
            self.assertEqual(plans.status()["installedVersion"], "0.19.0")
            self.assertEqual(plans.refresh(30)["writtenAt"], 20)  # unchanged file is not rewritten
            self.assertNotIn(tmp, json.dumps(plans.status()))
            with db.transaction(write=True) as conn:
                db.put(conn, "profile", KEY, profile(DRUID={"talents": "-5510", "label": "Cat", "savedAt": 1797000000}))
            self.assertEqual(plans.status()["receipts"], [receipt])
            with patch("local_bridge.game_plans.write", side_effect=OSError):
                self.assertEqual(plans.refresh(31)["status"], "error")
            self.assertNotIn("receipts", plans.status())
            plans.refresh(32)
            self.assertEqual(plans.status()["receipts"], [[receipt[0], "DRUID", "-5510", receipt[3]]])

    def test_talent_window_check_is_attached_to_its_character(self):
        source = '''
FCCDB = {
    ["schemaVersion"] = 2,
    ["characters"] = {
        ["name:4:AnnaBear"] = {["name"] = "Anna Bear", ["firstName"] = "Anna", ["surname"] = "Bear", ["level"] = 20, ["capturedAt"] = 5},
        ["name:3:BobBear"] = {["name"] = "Bob Bear", ["firstName"] = "Bob", ["surname"] = "Bear", ["level"] = 20, ["capturedAt"] = 5},
    },
    ["talentWindow"] = {
        ["name:4:AnnaBear"] = {["status"] = "ok", ["seenAt"] = 1797000500, ["frame"] = true, ["buttons"] = 44,
            ["matched"] = 44, ["total"] = 44, ["marked"] = 12, ["nextShown"] = true, ["next"] = "Furor 2/5",
            ["plan"] = "-5520", ["planAt"] = 1797000000, ["offPlan"] = 0, ["class"] = "DRUID", ["gameBuild"] = "1.60.1.71346"},
        ["name:3:BobBear"] = {["status"] = "ok", ["seenAt"] = 1, ["buttons"] = "many"},
    },
}
'''
        anna, bob = sorted(normalize_snapshot(parse_saved_variables(source))["characters"], key=lambda r: r["name"])
        self.assertEqual(anna["talentWindow"]["next"], "Furor 2/5")
        self.assertIs(anna["talentWindow"]["nextShown"], True)
        self.assertEqual(anna["talentWindow"]["planAt"], 1797000000)
        self.assertEqual(anna["talentWindow"]["offPlan"], 0)
        self.assertNotIn("talentWindow", bob)  # a record that does not fit is dropped, the snapshot stays

    def test_sync_reports_the_plan_delivery_without_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "db.sqlite3")
            plans = GamePlans(db, Path(tmp) / "no" / "such" / "file.lua")
            plans.refresh(5)
            server = make_server(SnapshotStore(Path(tmp) / "missing"), 0, db, game_plans=plans)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
            client = http.client.HTTPConnection(*server.server_address, timeout=4)
            host = "127.0.0.1:%d" % server.server_address[1]
            client.request("GET", "/api/v1/sync", headers={"Host": host})
            reply = json.loads(client.getresponse().read())
            client.close()
            self.assertEqual(reply["gamePlans"], {"status": "no-addon", "plans": 0, "writtenAt": None})


if __name__ == "__main__":
    unittest.main()
