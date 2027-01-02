"""End-to-end run of tools/windows (FCC-Launch.cmd and FCC-Launcher.py) against a fake app. Windows only."""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools" / "windows"
BRIDGE = '''
import http.server
from pathlib import Path
version = Path("VERSION").read_text().strip()
class Handler(http.server.BaseHTTPRequestHandler):
    def version_string(self): return "FCCBridge/" + version
    def log_message(self, *args): pass
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Length", "2"); self.end_headers(); self.wfile.write(b"{}")
http.server.HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
'''
# Stands in for a slow download: 9.2.0 becomes current only once the test creates the "release" file.
UPDATER = '''
import json, sys, time
from pathlib import Path
home = Path(sys.argv[sys.argv.index("--home") + 1])
(home / "updating").write_text("")
deadline = time.monotonic() + 60
while not (home / "release").exists() and time.monotonic() < deadline: time.sleep(0.05)
(home / "Apps" / "current.json").write_text(json.dumps({"version": "9.2.0", "app": "Anywhere-9.2.0"}))
'''


def served():
    connection = http.client.HTTPConnection("127.0.0.1", 8765, timeout=1)
    try:
        connection.request("GET", "/health")
        return connection.getresponse().getheader("Server")
    except OSError:
        return None
    finally:
        connection.close()


def wait_for(check, seconds=30):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(0.1)
    return False


@unittest.skipUnless(os.name == "nt", "the desktop launcher is Windows only")
class WindowsLauncherTest(unittest.TestCase):
    def setUp(self):
        if served() is not None:
            self.skipTest("port 8765 is in use")
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.home, self.launcher = self.tmp / "FCC", self.tmp / "launcher dir"
        (self.launcher / "runtime").mkdir(parents=True)
        for name in ("FCC-Launcher.py", "FCC-Launch.cmd"):
            shutil.copy2(TOOLS / name, self.launcher / name)
        self.python = self.launcher / "runtime" / "python.txt"
        self.python.write_text(sys.executable + "\n", encoding="oem")
        for version in ("9.1.0", "9.2.0"):
            self.app(version, BRIDGE)
        (self.home / "Apps" / "current.json").write_text(json.dumps({"version": "9.1.0", "app": "Anywhere-9.1.0"}))
        # No Python on PATH: FCC-Launch.cmd can only find it through runtime\python.txt.
        system = Path(os.environ["SystemRoot"]) / "System32"
        self.env = {**os.environ, "LOCALAPPDATA": str(self.tmp), "PATH": str(system)}
        self.env.pop("FCC_PYTHON", None)
        self.addCleanup(self.run_cmd, "stop")

    def app(self, version, bridge):
        package = self.home / "Apps" / f"Anywhere-{version}" / "local_bridge"
        package.mkdir(parents=True)
        (package.parent / "VERSION").write_text(version + "\n")
        (package / "__init__.py").write_text("")
        (package / "__main__.py").write_text(bridge)
        (package / "updater.py").write_text(UPDATER)

    def run_cmd(self, *args):
        # A file, not a pipe: a pipe would also wait for background processes.
        with (self.tmp / "out.txt").open("wb") as out:
            done = subprocess.run(["cmd.exe", "/d", "/c", str(self.launcher / "FCC-Launch.cmd"), *args], env=self.env,
                                  stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=90)
        return done.returncode, (self.tmp / "out.txt").read_text(errors="replace")

    def test_app_opens_before_the_update_is_downloaded(self):
        shipped = self.home / "Apps" / "Anywhere-9.2.0" / "tools" / "windows"
        shipped.mkdir(parents=True)
        newer = (TOOLS / "FCC-Launch.cmd").read_bytes() + b"rem newer\r\n"
        (shipped / "FCC-Launch.cmd").write_bytes(newer)
        code, out = self.run_cmd("alt", "--no-browser")
        self.assertEqual(code, 0, out)
        self.assertIn("Starting Forever Command Center", out)
        self.assertNotIn("looking for Python", out)
        self.assertEqual(served(), "FCCBridge/9.1.0")
        self.assertTrue(wait_for((self.home / "updating").exists), "the update did not start")
        # A second start while the download runs neither waits for it nor fails.
        self.assertEqual(self.run_cmd("alt", "--no-browser")[0], 0)
        self.assertEqual(served(), "FCCBridge/9.1.0")
        (self.home / "release").write_text("")
        self.assertTrue(wait_for(lambda: served() == "FCCBridge/9.2.0"), "the bridge did not move to the new version")
        self.assertTrue(wait_for(lambda: (self.launcher / "FCC-Launch.cmd").read_bytes() == newer), "old FCC-Launch.cmd")
        self.assertEqual(self.run_cmd("stop")[0], 0)
        self.assertIsNone(served())

    def test_stopping_during_an_update_keeps_it_stopped(self):
        self.assertEqual(self.run_cmd("alt", "--no-browser")[0], 0)
        self.assertTrue(wait_for((self.home / "updating").exists))
        self.assertEqual(self.run_cmd("stop")[0], 0)
        (self.home / "release").write_text("")
        current = self.home / "Apps" / "current.json"
        self.assertTrue(wait_for(lambda: "9.2.0" in current.read_text()))
        self.assertFalse(wait_for(lambda: served() is not None, seconds=3))

    def test_broken_release_is_repaired_by_the_newer_one(self):
        (self.home / "Apps" / "Anywhere-9.1.0" / "local_bridge" / "__main__.py").write_text("raise SystemExit(1)\n")
        (self.home / "release").write_text("")
        code, out = self.run_cmd("alt", "--no-browser")
        self.assertEqual(code, 0, out)
        self.assertEqual(served(), "FCCBridge/9.2.0")

    def test_failure_reaches_the_caller(self):
        shutil.rmtree(self.home / "Apps")
        code, out = self.run_cmd("alt", "--no-browser")
        self.assertEqual(code, 1, out)
        self.assertIn("No installed FCC app", out)


if __name__ == "__main__":
    unittest.main()
