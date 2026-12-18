"""One version number: VERSION drives the addon, the bridge and the release files."""
import re
import unittest
from pathlib import Path

from local_bridge import __version__
from local_bridge.server import _RequestHandler

ROOT = Path(__file__).resolve().parents[1]


class VersionTests(unittest.TestCase):
    def test_every_component_uses_the_version_file(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        self.assertEqual(__version__, version)
        self.assertEqual(_RequestHandler.server_version, "FCCBridge/" + version)
        shell = (ROOT / "local_bridge/dashboard/connected.html").read_text(encoding="utf-8")
        self.assertIn(f'data-fcc-version="{version}"', shell)
        toc = (ROOT / "addon/ForeverCommandCenter/ForeverCommandCenter.toc").read_text(encoding="utf-8")
        self.assertIn(f"## Version: {version}", toc)
        lua = (ROOT / "addon/ForeverCommandCenter/ForeverCommandCenter.lua").read_text(encoding="utf-8")
        self.assertRegex(lua, r'local VERSION, SCHEMA = "' + re.escape(version) + '"')
        self.assertTrue((ROOT / f"dist/FCC-Addon-{version}.zip").is_file(), "run python tools/build_anywhere.py")
