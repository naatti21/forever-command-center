import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from time import monotonic
from types import SimpleNamespace
from unittest.mock import patch

from local_bridge.__main__ import _watch
from local_bridge.discovery import DiscoveryError, discover_saved_variables
from local_bridge.saved_variables import (
    MAX_FILE_BYTES,
    MAX_TABLE_DEPTH,
    MAX_TABLE_FIELDS,
    SavedVariablesError,
    parse_saved_variables,
)
from local_bridge.server import make_server
from local_bridge.snapshot import SnapshotError, SnapshotStore, normalize_snapshot


WOW_SOURCE = r'''
--[[Written by a synthetic client.]]
FCCDB = {
    ["characters"] = {
        ["name:9:SyntheticOriginal"] = {
            ["name"] = "Synthetic Original",
            ["level"] = 20,
            ["xp"] = 0,
            ["isResting"] = false,
            ["restedXP"] = nil,
            ["line"] = "Quoted \"text\"\\Local\n\195\132",
            ["professions"] = {
                { ["name"] = "Alchémie"; ["rank"] = 42; }, -- [1]
                { ["name"] = 'Skinning', ["rank"] = 18 }, -- [2]
            },
        },
    },
    ["schemaVersion"] = 2,
}; -- valid end of assignment
'''


def source_with_level(level):
    return f'''
FCCDB = {{
    ["schemaVersion"] = 2,
    ["characters"] = {{
        ["name:9:SyntheticOriginal"] = {{
            ["name"] = "Synthetic Original",
            ["firstName"] = "Synthetic",
            ["surname"] = "Original",
            ["level"] = {level},
            ["restedXP"] = 0,
            ["isResting"] = false,
            ["capturedAt"] = 123456,
        }},
    }},
}}
'''


class SavedVariablesParserTests(unittest.TestCase):
    def test_reads_wow_syntax_preserving_optional_scalar_values(self):
        root = parse_saved_variables(WOW_SOURCE)
        row = root["characters"]["name:9:SyntheticOriginal"]

        self.assertEqual(root["schemaVersion"], 2)
        self.assertEqual(row["name"], "Synthetic Original")
        self.assertEqual(row["level"], 20)
        self.assertEqual(row["xp"], 0)
        self.assertIs(row["isResting"], False)
        self.assertIsNone(row.get("restedXP"))
        self.assertEqual(row["line"], 'Quoted "text"\\Local\nÄ')
        self.assertEqual(
            row["professions"],
            [{"name": "Alchémie", "rank": 42}, {"name": "Skinning", "rank": 18}],
        )

    def test_reads_explicit_array_indices_and_extended_comments(self):
        root = parse_saved_variables(
            "\ufeff--[=[ This is a --[[nested-looking]] comment. ]=]\r\n"
            'FCCDB = {["ordered"] = {[2] = true; [1] = -2.5e+1}, ["empty"] = {}}'
        )

        self.assertEqual(root, {"ordered": [-25, True], "empty": {}})

    def test_rejects_non_data_and_extra_statements(self):
        cases = {
            "wrong assignment": "OtherDB = {}",
            "extra assignment": "FCCDB = {}; OtherDB = {}",
            "trailing expression": "FCCDB = {} 0",
            "nested call": 'FCCDB = {["value"] = print("LOCAL_MARKER")}',
            "trailing call": 'FCCDB = {}; print("LOCAL_MARKER")',
            "table expression key": 'FCCDB = {[1 + 1] = "value"}',
            "unknown bare value": 'FCCDB = {["value"] = LOCAL_MARKER}',
            "unterminated table": 'FCCDB = {["value"] = true',
            "unterminated quoted string": 'FCCDB = {["value"] = "LOCAL_MARKER}',
            "overflowing number": 'FCCDB = {["value"] = 1e309}',
        }
        for expected, source in cases.items():
            with self.subTest(case=expected):
                with self.assertRaises(SavedVariablesError) as caught:
                    parse_saved_variables(source)
                self.assertNotIn("LOCAL_MARKER", str(caught.exception))

    def test_rejects_ambiguous_table_shapes_and_duplicate_keys(self):
        cases = {
            "repeated field": 'FCCDB = {["level"] = 1, ["level"] = 2}',
            "escaped duplicate": r'FCCDB = {["level"] = 1, ["\108evel"] = 2}',
            "duplicate with nil": 'FCCDB = {["level"] = nil, ["level"] = 2}',
            "array collision": "FCCDB = {20, [1] = 30}",
            "sparse array": "FCCDB = {[2] = 20}",
            "mixed table": 'FCCDB = {1, ["a"] = 1}',
        }
        for expected, source in cases.items():
            with self.subTest(case=expected):
                with self.assertRaises(SavedVariablesError):
                    parse_saved_variables(source)

    def test_enforces_source_size_depth_and_field_bounds(self):
        cases = {
            "UTF-8 source bytes": "FCCDB = {} -- " + "Ä" * (MAX_FILE_BYTES // 2),
            "table depth": "FCCDB = " + "{" * (MAX_TABLE_DEPTH + 1) + "}" * (MAX_TABLE_DEPTH + 1),
            "total fields": 'FCCDB = {["large"] = {' + "0," * MAX_TABLE_FIELDS + "}}",
        }
        for expected, source in cases.items():
            with self.subTest(case=expected):
                with self.assertRaises(SavedVariablesError):
                    parse_saved_variables(source)


class SnapshotNormalizationTests(unittest.TestCase):
    def test_normalizes_whitelisted_fields_and_sorts_character_ids(self):
        parsed = parse_saved_variables(source_with_level(20))
        parsed["legacyCharacters"] = {"LOCAL_LEGACY_MARKER": {"name": "Legacy Synthetic"}}
        original = parsed["characters"]["name:9:SyntheticOriginal"]
        original["unknown"] = "LOCAL_FIELD_MARKER"
        original["professions"] = {}
        parsed["characters"]["name:5:ÆgirOther"] = {
            "firstName": "Ægir",
            "surname": "Other",
            "name": "Ægir Other",
            "level": 1,
            "lastKnownProfessions": [{"name": "Skinning", "rank": 4, "maxRank": 75}],
        }

        payload = normalize_snapshot(parsed)

        self.assertEqual(payload["schemaVersion"], 2)
        first, second = payload["characters"]
        self.assertEqual(first["id"], "name:5:ÆgirOther")
        self.assertEqual(first["name"], "Ægir Other")
        self.assertIsNone(first["professions"])
        self.assertEqual(
            first["lastKnownProfessions"],
            [{"name": "Skinning", "rank": 4, "maxRank": 75, "skillLineID": None}],
        )
        self.assertEqual(second["id"], "name:9:SyntheticOriginal")
        self.assertEqual(second["restedXP"], 0)
        self.assertIs(second["isResting"], False)
        self.assertIsNone(second["xp"])
        self.assertEqual(second["professions"], [])
        self.assertNotIn("legacyCharacters", payload)
        self.assertNotIn("unknown", second)

    def test_accepts_an_empty_schema_2_roster(self):
        self.assertEqual(
            normalize_snapshot({"schemaVersion": 2, "characters": {}}),
            {"schemaVersion": 2, "characters": []},
        )

    def test_rejects_unsupported_schemas_and_invalid_known_fields(self):
        for schema in (1, 3, "2", None):
            with self.subTest(schema=schema):
                with self.assertRaises(SnapshotError):
                    normalize_snapshot({"schemaVersion": schema, "characters": {}})

        cases = (
            ("name:8:SyntheticOriginal", {}),
            ("name:9:SyntheticOriginal", {"name": "LOCAL_INVALID_MARKER"}),
            ("name:9:SyntheticOriginal", {"firstName": ""}),
            ("name:9:SyntheticOriginal", {"level": False}),
            ("name:9:SyntheticOriginal", {"level": 2.5}),
            ("name:9:SyntheticOriginal", {"level": 0}),
            ("name:9:SyntheticOriginal", {"restedXP": -1}),
            ("name:9:SyntheticOriginal", {"isResting": 0}),
            ("name:9:SyntheticOriginal", {"goldCopper": "LOCAL_INVALID_MARKER"}),
            (
                "name:9:SyntheticOriginal",
                {"professions": [{"name": "Skinning", "rank": 4}]},
            ),
        )
        for key, update in cases:
            with self.subTest(key=key, update=update):
                parsed = parse_saved_variables(source_with_level(20))
                row = parsed["characters"].pop("name:9:SyntheticOriginal")
                row.update(update)
                parsed["characters"][key] = row
                with self.assertRaises(SnapshotError) as caught:
                    normalize_snapshot(parsed)
                self.assertNotIn("LOCAL_INVALID_MARKER", str(caught.exception))


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.install = Path(temp.name) / "World of Warcraft"
        self.forever = self.install / "_forever_"

    def create_account_file(self, account, product=None):
        root = product if product is not None else self.forever
        path = root / "WTF" / "Account" / account / "SavedVariables" / "ForeverCommandCenter.lua"
        path.parent.mkdir(parents=True)
        path.write_text(source_with_level(20), encoding="utf-8")
        return path

    def test_discovers_only_the_forever_account_wide_file(self):
        expected = self.create_account_file("SYNTHETIC_1")
        self.create_account_file("SYNTHETIC_RETAIL", self.install / "_retail_")
        character_only = (
            self.forever / "WTF" / "Account" / "SYNTHETIC_2" / "SyntheticRealm"
            / "SyntheticAlt" / "SavedVariables" / "ForeverCommandCenter.lua"
        )
        character_only.parent.mkdir(parents=True)
        character_only.write_text(source_with_level(10), encoding="utf-8")

        self.assertEqual(discover_saved_variables(wow_root=self.install), expected.resolve())
        self.assertEqual(discover_saved_variables(wow_root=self.forever), expected.resolve())

    def test_multiple_candidates_require_explicit_selection_without_disclosing_accounts(self):
        chosen = self.create_account_file("SYNTHETIC_ACCOUNT_LOCAL_A")
        self.create_account_file("SYNTHETIC_ACCOUNT_LOCAL_B")

        with self.assertRaises(DiscoveryError) as caught:
            discover_saved_variables(wow_root=self.install)
        self.assertNotIn("SYNTHETIC_ACCOUNT_LOCAL_", str(caught.exception))
        self.assertEqual(
            discover_saved_variables(explicit_path=chosen, wow_root=self.install),
            chosen.resolve(),
        )

    def test_allows_an_explicit_file_before_its_first_write(self):
        self.forever.mkdir(parents=True)
        future_source = self.forever / "future-addon-source.lua"

        self.assertEqual(discover_saved_variables(explicit_path=future_source), future_source.resolve())
        with self.assertRaises(DiscoveryError):
            discover_saved_variables(wow_root=self.install)

    def test_auto_discovery_can_resolve_a_registry_hint_for_another_client(self):
        expected = self.create_account_file("SYNTHETIC_1")
        with (
            patch("local_bridge.discovery._registry_install_paths", return_value={self.install / "_retail_"}),
            patch("local_bridge.discovery._standard_install_paths", return_value={self.install}),
        ):
            self.assertEqual(discover_saved_variables(), expected.resolve())


class SnapshotStoreTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "ForeverCommandCenter.lua"
        self.store = SnapshotStore(self.source)

    def test_preserves_last_good_snapshot_across_partial_writes_then_recovers(self):
        self.store.refresh()
        self.assertEqual(self.store.payload()["status"], "unavailable")
        self.assertEqual(self.store.payload()["issue"], "missing")
        self.assertIsNone(self.store.payload()["snapshot"])

        original_saved_text = source_with_level(20)
        self.source.write_text(original_saved_text, encoding="utf-8")
        self.store.refresh()
        original = self.store.payload()
        self.assertEqual(original["status"], "ready")
        self.assertIsNone(original["issue"])
        self.assertEqual(original["snapshot"]["characters"][0]["level"], 20)
        self.assertIsNotNone(original["loadedAt"])
        self.assertIsNotNone(original["sourceModifiedAt"])
        self.assertEqual(self.source.read_text(encoding="utf-8"), original_saved_text)

        self.source.write_text('FCCDB = {["schemaVersion"] = 2,', encoding="utf-8")
        self.store.refresh()
        stale = self.store.payload()
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["issue"], "invalid")
        self.assertEqual(stale["snapshot"], original["snapshot"])

        self.source.unlink()
        self.store.refresh()
        self.assertEqual(self.store.payload()["status"], "stale")
        self.assertEqual(self.store.payload()["issue"], "missing")
        self.assertEqual(self.store.payload()["snapshot"], original["snapshot"])

        self.source.write_text(source_with_level(21), encoding="utf-8")
        self.store.refresh()
        updated = self.store.payload()
        self.assertEqual(updated["status"], "ready")
        self.assertIsNone(updated["issue"])
        self.assertEqual(updated["snapshot"]["characters"][0]["level"], 21)

    def test_rejects_a_read_whose_open_descriptor_changes(self):
        self.source.write_text(source_with_level(20), encoding="utf-8")
        self.store.refresh()
        original = self.store.payload()
        self.source.write_text(source_with_level(21) + "\n", encoding="utf-8")
        before = self.source.stat()
        after = SimpleNamespace(
            st_dev=before.st_dev,
            st_ino=before.st_ino,
            st_size=before.st_size,
            st_mtime_ns=before.st_mtime_ns + 1,
            st_ctime_ns=before.st_ctime_ns,
        )

        with patch("local_bridge.snapshot.os.fstat", side_effect=[before, after]) as fstat:
            self.store.refresh()

        self.assertEqual(fstat.call_count, 2)
        stale = self.store.payload()
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["issue"], "changed")
        self.assertEqual(stale["snapshot"], original["snapshot"])
        self.assertEqual(stale["loadedAt"], original["loadedAt"])
        self.assertEqual(stale["sourceModifiedAt"], original["sourceModifiedAt"])

        self.store.refresh()
        self.assertEqual(self.store.payload()["status"], "ready")
        self.assertEqual(self.store.payload()["snapshot"]["characters"][0]["level"], 21)

    def test_background_watcher_publishes_changes_without_manual_refresh(self):
        stop = threading.Event()
        watcher = threading.Thread(target=_watch, args=(self.store, 0.05, stop), daemon=True)

        def wait_for_level(level):
            deadline = monotonic() + 5
            while monotonic() < deadline:
                payload = self.store.payload()
                if (
                    payload["status"] == "ready"
                    and payload["snapshot"]["characters"][0]["level"] == level
                ):
                    return
                stop.wait(0.01)
            self.fail(f"Watcher did not publish synthetic level {level}")

        self.source.write_text(source_with_level(20), encoding="utf-8")
        watcher.start()
        try:
            wait_for_level(20)
            self.source.write_text(source_with_level(21) + "\n", encoding="utf-8")
            wait_for_level(21)
        finally:
            stop.set()
            watcher.join(timeout=2)
            self.assertFalse(watcher.is_alive())


class LocalHTTPTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "private_test_directory" / "ForeverCommandCenter.lua"
        self.source.parent.mkdir()
        self.store = SnapshotStore(self.source)
        self.server = make_server(self.store, 0)
        self.addCleanup(self.server.server_close)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            kwargs={"poll_interval": 0.01},
            daemon=True,
        )
        self.thread.start()
        self.addCleanup(self.stop_server)

    def stop_server(self):
        self.server.shutdown()
        self.thread.join(timeout=2)
        self.assertFalse(self.thread.is_alive())

    def request(self, route, headers=None, *, method="GET"):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
        try:
            client.request(method, route, headers=headers or {})
            response = client.getresponse()
            return response.status, response.headers, response.read()
        finally:
            client.close()

    def test_serves_fresh_and_stale_snapshots_on_loopback(self):
        self.store.refresh()
        for route in ("/health", "/api/snapshot"):
            status, headers, body = self.request(route)
            self.assertEqual(status, 503)
            self.assertEqual(headers["Cache-Control"], "no-store")
            self.assertEqual(json.loads(body)["status"], "unavailable")

        self.source.write_text(source_with_level(20), encoding="utf-8")
        self.store.refresh()
        status, headers, body = self.request(
            "/api/snapshot", {"Origin": f"http://127.0.0.1:{self.port}"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
        self.assertNotIn(b"private_test_directory", body)
        ready = json.loads(body)
        self.assertEqual(ready["status"], "ready")
        self.assertEqual(ready["snapshot"]["characters"][0]["name"], "Synthetic Original")

        self.source.write_text("FCCDB = {", encoding="utf-8")
        self.store.refresh()
        status, headers, body = self.request("/api/snapshot")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        stale = json.loads(body)
        self.assertEqual(stale["status"], "stale")
        self.assertEqual(stale["snapshot"], ready["snapshot"])
        status, _, body = self.request("/health")
        self.assertEqual(status, 200)
        health = json.loads(body)
        self.assertEqual(health["status"], "stale")
        self.assertNotIn("snapshot", health)
        self.assertNotIn(b"Synthetic Original", body)
        self.assertNotIn(b"private_test_directory", body)

    def test_rejects_nonlocal_hosts_cross_origin_reads_and_unknown_routes(self):
        cases = (
            ("/health", {"Host": "not-local.example"}, 403),
            ("/api/snapshot", {"Origin": "http://not-local.example"}, 403),
            ("/api/snapshot", {"Origin": f"https://127.0.0.1:{self.port}"}, 403),
            ("/api/snapshot", {"Origin": "http://127.0.0.1:1"}, 403),
            ("/api/snapshot", {"Origin": "null"}, 403),
            ("/missing", {}, 404),
        )
        for route, headers_in, expected in cases:
            with self.subTest(route=route, headers=headers_in):
                status, headers, body = self.request(route, headers_in)
                self.assertEqual(status, expected)
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
                self.assertNotIn(b"private_test_directory", body)

    def test_unsupported_method_also_disables_caching(self):
        status, headers, _ = self.request("/api/snapshot", method="POST")

        self.assertIn(status, (405, 501))
        self.assertEqual(headers["Cache-Control"], "no-store")
