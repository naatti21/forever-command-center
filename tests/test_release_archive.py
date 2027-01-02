"""The release zip must run on its own: unpack it as the updater does, start the app, load everything the page needs."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from pathlib import Path

from local_bridge import updater

ROOT = Path(__file__).resolve().parents[1]


class ReleaseArchiveTest(unittest.TestCase):
    def test_app_runs_from_the_release_archive(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            tmp = Path(tmp)
            subprocess.run([sys.executable, str(ROOT / "tools" / "build_release.py"), "--out", str(tmp)],
                           check=True, stdout=subprocess.DEVNULL)
            archive, app = tmp / f"FCC-{version}.zip", tmp / "app"
            self.assertLess(archive.stat().st_size, 5 * 1024 * 1024, "large files crept into the update download")
            updater._safe_extract(archive, f"FCC-{version}", app)
            environment = {**os.environ, "LOCALAPPDATA": str(tmp), "HOME": str(tmp), "USERPROFILE": str(tmp)}
            bridge = subprocess.Popen([sys.executable, "-m", "local_bridge", "--research-only", "--port", "0",
                                       "--database", str(tmp / "test.sqlite3")], cwd=app, env=environment,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            try:
                line = bridge.stdout.readline()
                address = re.search(r"http://127\.0\.0\.1:\d+", line)
                self.assertTrue(address, line)
                worker = (app / "local_bridge" / "dashboard" / "sw.js").read_text(encoding="utf-8")
                paths = json.loads(re.search(r"const paths=(\[.*?\]);", worker, re.S).group(1))
                manifest = json.loads((app / "research" / "manifest.json").read_text(encoding="utf-8"))
                paths += ["/research/" + name for name in manifest["files"]]
                for path in paths:
                    with urllib.request.urlopen(address.group() + path, timeout=10) as response:
                        self.assertEqual(response.status, 200, path)
                        self.assertTrue(response.read(), path)
            finally:
                bridge.kill()
                bridge.wait()
                bridge.stdout.close()


if __name__ == "__main__":
    unittest.main()
