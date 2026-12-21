import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import local_bridge
from local_bridge import drive_upload as upload


CONFIG = dict(source="approved.lua", channel="a" * 32, webClientId="public", private="SECRET")
META = dict(id="file_1", modifiedTime="2026-01-01T00:00:00.000Z")
ROW = dict(id="name:1:AB", name="A B", classFile="MAGE", level=30, capturedAt=100,
           equipment=[dict(slot=1, itemID=99, link="SECRET")], goldCopper=123, bags="SECRET")


class DriveUploadTest(unittest.TestCase):
    def setUp(self):
        self.auth = Mock()
        self.auth.load_config.return_value = CONFIG
        self.auth.access_token.return_value = "SECRET"
        auth = patch.object(local_bridge, "drive_auth", self.auth, create=True)
        auth.start()
        self.addCleanup(auth.stop)
        request = patch.object(upload, "_request")
        self.request = request.start()
        self.addCleanup(request.stop)
        self.addCleanup(upload._publish, "disabled")
        self.view = upload._view(CONFIG["channel"], [ROW])

    def test_create_and_restart(self):
        self.request.side_effect = [{"files": []}, META, {"files": [META]}, self.view]
        first = upload._sync(CONFIG, self.view)
        self.assertEqual(first, ("file_1", 1767225600))
        self.assertEqual(upload._sync(CONFIG, self.view), first)
        self.assertEqual([call.args[1] for call in self.request.call_args_list], ["GET", "POST", "GET", "GET"])
        body = self.request.call_args_list[1].args[3]
        self.assertIn(b'appDataFolder', body)
        self.assertIn(b'fcc-' + b'a' * 32 + b'.json', body)
        self.assertNotIn(b'SECRET', body)
        self.assertNotIn(b'goldCopper', body)
        self.assertIn(b'"equipment":[{"slot":1,"itemID":99}]', body)

    def test_merge_never_rolls_back_an_alt(self):
        other = dict(ROW, id="name:1:CD", name="C D", capturedAt=99)
        new = upload._view(CONFIG["channel"], [dict(ROW, capturedAt=95), other])
        self.request.side_effect = [{"files": [META]}, self.view, META]
        upload._sync(CONFIG, new)
        self.assertEqual(self.request.call_args.args[1], "PATCH")
        self.assertEqual(json.loads(self.request.call_args.args[3]), upload._view(CONFIG["channel"], [ROW, other]))

    def test_wrong_channel_and_disconnect_do_not_write(self):
        self.request.side_effect = [{"files": [META]}, dict(self.view, channel="b" * 32), {"files": []}]
        with self.assertRaises(ValueError):
            upload._sync(CONFIG, self.view)
        self.auth.load_config.return_value = None
        with self.assertRaises(ValueError):
            upload._sync(CONFIG, self.view)
        self.assertTrue(all(c.args[1] == "GET" for c in self.request.call_args_list))

    def test_other_account_or_fixture_never_uploads(self):
        stop, store = Mock(), Mock(path=Path("fixture.lua"))
        stop.is_set.side_effect = [False, True]
        upload.run(stop, store)
        self.assertEqual(upload.status()["state"], "disabled")
        store.payload.assert_not_called()
        self.auth.access_token.assert_not_called()
        self.request.assert_not_called()

    def test_upgrade_v1_with_only_briefing_data(self):
        challenge = dict(id=62031, name="Novice Spelunker", complete=False, points=5,
                         criteria=[dict(index=1, name="Localized", assetID=4275, complete=False),
                                   dict(index=2, name="Deadmines"), dict(index=3, name="SECRET")])
        legacy = dict(capturedAt=90, hardcore=False, pointBudget=10,
                      challenges=[challenge, dict(id=2, name="SECRET")],
                      allocations=[dict(name="Well Rested", rank=2), dict(name="SECRET", rank=1)])
        row = dict(ROW, xp=0, xpMax=20, restedXP=0, isResting=False, legacy=legacy)
        view = upload._view(CONFIG["channel"], [row])
        self.request.side_effect = [{"files": [META]}, self.view, META]
        upload._sync(CONFIG, view)
        payload = json.loads(self.request.call_args.args[3])
        self.assertEqual(payload, view)
        self.assertNotIn("SECRET", repr(payload))
        actual = payload["characters"][0]
        self.assertEqual([actual[k] for k in ("xp", "xpMax", "restedXP", "isResting")], [0, 20, 0, False])
        self.assertEqual(actual["legacy"], dict(
            hardcore=False, capturedAt=90, challengeCapturedAt=90, allocationCapturedAt=90,
            allocations=[dict(spellID=1225478, rank=2)],
            challenges=[dict(id=62031, name="Novice Spelunker", complete=False, criteria=challenge["criteria"][:2])]))

    def test_partial_legacy_uses_independent_clocks_and_confirmed_rules(self):
        old = dict(ROW, legacy=upload._legacy(dict(capturedAt=90, hardcore=False, challenges=[],
                                                   allocations=[dict(spellID=1225478, rank=1)])))
        self.assertEqual(upload._merge(old, dict(ROW, capturedAt=110))["legacy"], old["legacy"])
        incoming = dict(ROW, capturedAt=95, legacy=upload._legacy(dict(
            capturedAt=105, hardcore=False, allocations=[dict(tree="Adventure", rank=2)])))
        result = upload._merge(old, incoming)
        self.assertEqual(result["capturedAt"], 100)
        self.assertEqual(result["legacy"], dict(capturedAt=105, hardcore=False, challenges=[],
                                                 challengeCapturedAt=90, allocationCapturedAt=105))
        self.assertEqual(upload._merge(result, old), result)
        for rules in (dict(hardcore=True), {}):
            changed = upload._legacy(dict(capturedAt=111, allocations=[], **rules))
            self.assertEqual(changed["allocations"], [])
            self.assertEqual(upload._merge(old, dict(ROW, legacy=changed))["legacy"], changed)

    def test_worker(self):
        store = Mock(path=Path(CONFIG["source"]))
        stop = Mock()
        tick = 0
        statuses = []

        def wait(seconds):
            nonlocal tick
            statuses.append(upload.status())
            tick += seconds

        stop.wait.side_effect = wait
        stop.is_set.side_effect = lambda: tick > 54
        self.auth.load_config.side_effect = lambda: None if tick == 0 else CONFIG
        store.payload.side_effect = lambda: dict(status="stale" if tick == 2 else "ready",
                                                 snapshot=dict(characters=[dict(ROW, capturedAt=min(tick, 8))]))
        self.request.side_effect = [{"files": []}, META, OSError("SECRET"), {"files": [META]}, upload._view(CONFIG["channel"], [dict(ROW, capturedAt=6)]), META]
        with patch.object(upload.time, "monotonic", lambda: tick):
            upload.run(stop, store)
        self.assertEqual([s["state"] for s in statuses[:3]], ["disabled", "waiting", "pending"])
        self.assertEqual(statuses[5]["state"], "uploaded")
        self.assertNotIn("SECRET", repr(statuses))
        self.assertEqual(statuses[8]["state"], "error")
        self.assertEqual(statuses[8]["fileId"], "file_1")
        self.assertEqual(statuses[-1]["state"], "uploaded")
        self.assertEqual(self.request.call_count, 6)
