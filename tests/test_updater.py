import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from unittest import mock
from pathlib import Path

from local_bridge import updater

TAG = "https://github.com/naatti21/forever-command-center/releases/download/v9.1.0/"


def archive(version="9.1.0", extra=None):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as bundle:
        root = f"FCC-{version}/"
        bundle.writestr(root + "VERSION", version + "\n")
        bundle.writestr(root + "local_bridge/updater.py", "# updater\n")
        bundle.writestr(root + "addon/ForeverCommandCenter/ForeverCommandCenter.toc", f"## Title: FCC\n## Version: {version}\n")
        bundle.writestr(root + "addon/ForeverCommandCenter/Core.lua", "-- new\n")
        bundle.writestr(root + "addon/FCCResearchPack/FCCResearchPack.toc", "## Title: Pack\n")
        for name, body in (extra or {}).items():
            bundle.writestr(name, body)
    return data.getvalue()


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def opener_for(zipped, sums=None, tag="v9.1.0", assets=None):
    release = {"tag_name": tag, "draft": False, "prerelease": False, "assets": assets if assets is not None else [
        {"name": "FCC-9.1.0.zip", "browser_download_url": TAG + "FCC-9.1.0.zip"},
        {"name": "SHA256SUMS.txt", "browser_download_url": TAG + "SHA256SUMS.txt"}]}
    sums = sums if sums is not None else f"{hashlib.sha256(zipped).hexdigest()}  FCC-9.1.0.zip\n"
    calls = []

    def opener(request, timeout):
        url = request.full_url
        calls.append(url)
        if url == updater.LATEST:
            return Response(json.dumps(release).encode())
        if url == TAG + "FCC-9.1.0.zip":
            return Response(zipped)
        if url == TAG + "SHA256SUMS.txt":
            return Response(sums.encode())
        raise OSError("unexpected " + url)
    opener.calls = calls
    return opener


def installed_app(home, version):
    folder = home / "Apps" / f"Anywhere-{version}"
    (folder / "addon" / "ForeverCommandCenter").mkdir(parents=True)
    (folder / "VERSION").write_text(version)
    (folder / "addon" / "ForeverCommandCenter" / "ForeverCommandCenter.toc").write_text(f"## Version: {version}\n")
    (folder / "addon" / "FCCResearchPack").mkdir()
    return folder


class UpdaterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "FCC"
        self.wow = Path(self.tmp.name) / "_forever_"
        (self.wow / "Interface" / "AddOns" / "ForeverCommandCenter").mkdir(parents=True)
        (self.wow / "Interface" / "AddOns" / "ForeverCommandCenter" / "ForeverCommandCenter.toc").write_text("## Version: 0.7.0\n")
        (self.wow / "Interface" / "AddOns" / "ForeverCommandCenter" / "Stale.lua").write_text("-- old\n")
        installed_app(self.home, "0.7.0")

    def tearDown(self):
        self.tmp.cleanup()

    def test_versions(self):
        self.assertEqual(updater.parse_version("v0.10.2"), (0, 10, 2))
        self.assertIsNone(updater.parse_version("v1.0"))
        self.assertGreater(updater.parse_version("0.10.0"), updater.parse_version("0.9.9"))

    def test_installed_falls_back_to_newest_folder(self):
        installed_app(self.home, "0.10.0")
        self.assertEqual(updater.installed(self.home)[0], "0.10.0")
        (self.home / "Apps" / "current.json").write_text(json.dumps({"version": "0.7.0", "app": "Anywhere-0.7.0"}))
        self.assertEqual(updater.installed(self.home)[0], "0.7.0")
        (self.home / "Apps" / "current.json").write_text(json.dumps({"version": "0.7.0", "app": "../evil"}))
        self.assertEqual(updater.installed(self.home)[0], "0.10.0")

    def test_apply_installs_app_and_addon(self):
        opener = opener_for(archive())
        result = updater.apply(self.home, self.wow, opener, running=lambda: False)
        self.assertTrue(result["changed"])
        self.assertEqual((result["version"], result["addon"]), ("9.1.0", "installed"))
        self.assertEqual(json.loads((self.home / "Apps" / "current.json").read_text())["app"], "Anywhere-9.1.0")
        addon = self.wow / "Interface" / "AddOns" / "ForeverCommandCenter"
        self.assertEqual(updater.addon_version(addon), "9.1.0")
        self.assertFalse((addon / "Stale.lua").exists(), "old files are moved out, not merged")
        backups = list((self.home / "Backups").glob("addons-*/ForeverCommandCenter/Stale.lua"))
        self.assertEqual(len(backups), 1)
        self.assertTrue((self.wow / "Interface" / "AddOns" / "FCCResearchPack" / "FCCResearchPack.toc").is_file())
        # A second run changes nothing and downloads nothing but the release info.
        again = updater.apply(self.home, self.wow, opener, running=lambda: False)
        self.assertEqual((again["changed"], again["addon"]), (False, "current"))
        self.assertEqual(sum(url.endswith(".zip") for url in opener.calls), 1)

    def test_addon_waits_while_wow_runs(self):
        result = updater.apply(self.home, self.wow, opener_for(archive()), running=lambda: True)
        self.assertEqual((result["version"], result["addon"]), ("9.1.0", "waiting-for-wow"))
        self.assertEqual(updater.addon_version(self.wow / "Interface" / "AddOns" / "ForeverCommandCenter"), "0.7.0")
        later = updater.apply(self.home, self.wow, opener_for(archive()), running=lambda: False)
        self.assertEqual(later["addon"], "installed")

    def live_pair(self):
        app = installed_app(self.home, "9.1.0")
        addons = self.wow / "Interface" / "AddOns"
        for root, version in ((addons, "0.7.0"), (app / "addon", "9.1.0")):
            for name in updater.ADDONS:
                folder = root / name
                folder.mkdir(exist_ok=True)
                (folder / (name + ".toc")).write_text(f"## Interface: 16001\n## Version: {version}\nCore.lua\n")
                (folder / "Core.lua").write_text(version)
            (root / "ForeverCommandCenter" / "AppPlans.lua").write_text(version)
        return app, addons

    def test_running_upgrade_after_previous_updater_deferred(self):
        from local_bridge import __main__ as bridge
        app, addons = self.live_pair()
        with mock.patch.object(updater, "ROOT", app), mock.patch.object(updater, "wow_running", return_value=True):
            self.assertTrue(bridge._addon_waiting(updater, self.wow))
            result = updater.apply(self.home, self.wow, opener_for(archive()), running=lambda: True)
            self.assertEqual(result["addon"], "installed")
            self.assertFalse(bridge._addon_waiting(updater, self.wow))
        for name in updater.ADDONS:
            self.assertEqual((addons / name / "Core.lua").read_text(), "9.1.0")
        self.assertEqual((addons / "ForeverCommandCenter" / "AppPlans.lua").read_text(), "0.7.0")

    def test_live_upgrade_waits_for_manifest_changes(self):
        app, addons = self.live_pair()
        for name in updater.ADDONS:
            toc = addons / name / (name + ".toc")
            original = toc.read_text()
            for change in ("## SavedVariables: NewData", "Extra.lua"):
                toc.write_text(original + change + "\n")
                self.assertEqual(updater.install_addons(app, self.wow, self.home, lambda: True), "waiting-for-wow")
                self.assertEqual(updater.addon_version(addons / "ForeverCommandCenter"), "0.7.0")
            toc.write_text(original)

    def test_interruption_between_live_swaps_is_retried(self):
        app, addons = self.live_pair()
        rename = Path.rename

        def interrupt(source, target):
            if source == addons / "ForeverCommandCenter":
                raise KeyboardInterrupt
            return rename(source, target)

        with mock.patch.object(Path, "rename", interrupt), self.assertRaises(KeyboardInterrupt):
            updater.install_addons(app, self.wow, self.home, lambda: True)
        self.assertEqual((addons / "FCCResearchPack" / "Core.lua").read_text(), "9.1.0")
        self.assertFalse(updater.addons_current(addons, "9.1.0"))
        self.assertEqual(updater.install_addons(app, self.wow, self.home, lambda: True), "installed")
        self.assertTrue(updater.addons_current(addons, "9.1.0"))

    def test_live_upgrade_rolls_back_both_on_second_swap_failure(self):
        app, addons = self.live_pair()
        rename = Path.rename

        def fail_main(source, target):
            if source.name == "ForeverCommandCenter" and source.parent.name.startswith(".fcc-stage-"):
                raise PermissionError("locked")
            return rename(source, target)

        with mock.patch.object(Path, "rename", fail_main), self.assertRaises(PermissionError):
            updater.install_addons(app, self.wow, self.home, lambda: True)
        for name in updater.ADDONS:
            self.assertEqual((addons / name / "Core.lua").read_text(), "0.7.0")

    def test_failed_backup_move_restores_moved_addons(self):
        from unittest import mock
        pack = self.wow / "Interface" / "AddOns" / "FCCResearchPack"
        pack.mkdir()
        (pack / "FCCResearchPack.toc").write_text("## Title: Original Pack\n")
        app = updater.install_app(self.home, updater.latest_release(opener_for(archive())), opener_for(archive()))
        real_move = updater.shutil.move

        def move(source, target):
            if source.endswith("ForeverCommandCenter") and "Backups" in target:
                raise PermissionError("locked")
            return real_move(source, target)
        with mock.patch.object(updater.shutil, "move", side_effect=move), self.assertRaises(PermissionError):
            updater.install_addons(app, self.wow, self.home, running=lambda: False)
        addon = self.wow / "Interface" / "AddOns" / "ForeverCommandCenter"
        self.assertEqual(updater.addon_version(addon), "0.7.0")
        self.assertTrue((addon / "Stale.lua").is_file())
        self.assertEqual((pack / "FCCResearchPack.toc").read_text(), "## Title: Original Pack\n")

    def test_checksum_mismatch_keeps_current_app(self):
        result = updater.apply(self.home, None, opener_for(archive(), sums="0" * 64 + "  FCC-9.1.0.zip\n"))
        self.assertIn("SHA256", result["error"])
        self.assertEqual(result["version"], "0.7.0")
        self.assertFalse((self.home / "Apps" / "Anywhere-9.1.0").exists())

    def test_rejects_path_traversal(self):
        bad = archive(extra={"FCC-9.1.0/../../evil.txt": "x"})
        result = updater.apply(self.home, None, opener_for(bad))
        self.assertIn("Unexpected archive entry", result["error"])
        self.assertFalse((self.home / "evil.txt").exists())
        self.assertEqual(result["version"], "0.7.0")

    def test_rejects_drive_letter_and_odd_entries(self):
        for name in ("FCC-9.1.0/C:../current.json", "FCC-9.1.0/a\\..\\b.txt"):
            result = updater.apply(self.home, None, opener_for(archive(extra={name: "x"})))
            self.assertIn("Unexpected archive entry", result.get("error", ""), name)
            self.assertEqual(result["version"], "0.7.0")

    def test_every_released_file_name_is_accepted(self):
        import subprocess
        files = subprocess.check_output(["git", "-C", str(Path(__file__).parents[1]), "ls-files", "-z"]).decode().split("\0")
        bad = [f for f in files if f and not f.startswith(("dist/", ".github/", "tests/"))
               and not all(updater.SAFE_PART.fullmatch(p) and p not in (".", "..") for p in f.split("/"))]
        self.assertEqual(bad, [], "the updater would refuse a release containing these files")

    def test_rejects_foreign_download_urls(self):
        foreign = [{"name": "FCC-9.1.0.zip", "browser_download_url": "https://example.com/FCC-9.1.0.zip"},
                   {"name": "SHA256SUMS.txt", "browser_download_url": TAG + "SHA256SUMS.txt"}]
        result = updater.apply(self.home, None, opener_for(archive(), assets=foreign))
        self.assertIn("no FCC-9.1.0.zip", result["error"])
        with self.assertRaises(ValueError):
            updater._get("https://example.com/x", opener_for(b""), 10)

    def test_output_has_no_local_paths(self):
        result = {"changed": True, "version": "9.1.0", "app": str(self.home / "Apps" / "Anywhere-9.1.0"),
                  "addon": f"failed: {self.wow / 'Interface'} locked", "error": f"no space in {self.home}"}
        clean = updater.private_free(result, self.home, self.wow)
        self.assertNotIn("app", clean)
        self.assertEqual(clean["addon"], "failed: <WoW folder>/Interface locked".replace("/", __import__("os").sep))
        self.assertEqual(clean["error"], "no space in <FCC folder>")
        self.assertNotIn(self.tmp.name, json.dumps(clean))

    def test_os_errors_are_logged_without_file_names(self):
        error = FileNotFoundError(2, "The system cannot find the file specified", "C:\\Users\\someone\\AppData\\x")
        self.assertEqual(updater.describe(error), "FileNotFoundError: The system cannot find the file specified")
        escaped = updater.private_free({"addon": "failed: 'C:\\\\Users\\\\someone\\\\FCC'"}, "C:\\Users\\someone\\FCC")
        self.assertNotIn("someone", escaped["addon"])

    def test_check_reports_newer_release(self):
        self.assertEqual(updater.check(self.home, opener_for(archive())),
                         {"installed": "0.7.0", "latest": "9.1.0", "updateAvailable": True})


if __name__ == "__main__":
    unittest.main()


class BridgeAutoUpdateTest(unittest.TestCase):
    def test_research_fallback_without_game_data(self):
        from unittest import mock
        from local_bridge import __main__ as bridge
        import contextlib
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(bridge, "make_server", side_effect=OSError("stop here")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as stopped:
                bridge.main(["--research-fallback", "--wow-root", tmp, "--database", str(Path(tmp) / "db.sqlite3"), "--port", "0"])
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn("Starting research mode", out.getvalue())


    def test_bridge_asks_launcher_only_for_newer_release(self):
        import os
        import threading
        from unittest import mock
        from local_bridge import __main__ as bridge
        with tempfile.TemporaryDirectory() as tmp:
            launcher = Path(tmp) / "FCC-Launcher.py"
            launcher.write_text("")
            for latest, expected in (("0.0.1", 0), ("99.0.0", 1)):
                stop = threading.Event()
                with mock.patch.dict(os.environ, {"FCC_LAUNCHER_SCRIPT": str(launcher), "FCC_AUTO_UPDATE": "1"}), \
                        mock.patch.object(updater, "latest_release", return_value={"version": latest}), \
                        mock.patch.object(bridge.subprocess, "Popen") as popen, \
                        mock.patch.object(stop, "wait", side_effect=[False, True]), mock.patch("builtins.print"):
                    bridge._auto_update(stop, first=0)
                self.assertEqual(popen.call_count, expected)
                if expected:
                    self.assertEqual(popen.call_args.args[0][1:], [str(launcher), "update", "--no-browser"])
            # An addon that waited for WoW is finished once the game is closed, even with the app current.
            wow = Path(tmp) / "_forever_"
            (wow / "Interface" / "AddOns" / "ForeverCommandCenter").mkdir(parents=True)
            (wow / "Interface" / "AddOns" / "ForeverCommandCenter" / "ForeverCommandCenter.toc").write_text("## Version: 0.0.1\n")
            for running, expected in ((True, 0), (False, 1)):
                stop = threading.Event()
                with mock.patch.dict(os.environ, {"FCC_LAUNCHER_SCRIPT": str(launcher)}), \
                        mock.patch.object(updater, "latest_release", return_value={"version": "0.0.1"}), \
                        mock.patch.object(updater, "wow_running", return_value=running), \
                        mock.patch.object(bridge.subprocess, "Popen") as popen, \
                        mock.patch.object(stop, "wait", side_effect=[False, False, True]), mock.patch("builtins.print"):
                    bridge._auto_update(stop, wow, first=0)
                self.assertEqual(popen.call_count, expected)
            with mock.patch.dict(os.environ, {"FCC_LAUNCHER_SCRIPT": ""}), mock.patch.object(updater, "latest_release") as latest:
                bridge._auto_update(threading.Event(), first=0)
                latest.assert_not_called()
