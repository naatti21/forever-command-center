"""The addon's glyphs: every one the Lua asks for exists, WoW can read it, and the release zip carries it."""
import pathlib
import re
import unittest
from zipfile import ZipFile

ROOT = pathlib.Path(__file__).resolve().parents[1]
ADDON = ROOT / "addon/ForeverCommandCenter"
CALLS = (r'\bmedia\("(\w+)"', r'\b(?:glyph|iconButton)\([\w.]+, "(\w+)"', r'\bglyph="(\w+)"', r'\b(?:done|missing|unknown|off)=\{"([a-z]+)", C\.')


class AddonMediaTests(unittest.TestCase):
    def test_used_glyphs_exist(self):
        code = "".join(p.read_text(encoding="utf-8") for p in ADDON.glob("*.lua"))
        used = {name for call in CALLS for name in re.findall(call, code)}
        used |= set(re.findall(r'"(\w+)"', re.search(r"TAB_GLYPHS = \{(.*?)\}", code)[1]))
        self.assertGreater(len(used), 15)
        self.assertEqual({p.stem for p in (ADDON / "Media").glob("*.tga")}, used)

    def test_files_are_plain_32_bit_tga(self):
        for path in (ADDON / "Media").glob("*.tga"):
            head = path.read_bytes()[:18]
            width, height = int.from_bytes(head[12:14], "little"), int.from_bytes(head[14:16], "little")
            self.assertEqual((head[2], head[16]), (2, 32), path.name)
            self.assertTrue(all(n & (n - 1) == 0 for n in (width, height)), path.name)

    def test_built_zip_holds_the_whole_addon(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        with ZipFile(ROOT / f"dist/FCC-Addon-{version}.zip") as archive:
            packed = set(archive.namelist())
        self.assertEqual(packed, {p.relative_to(ROOT / "addon").as_posix() for p in ADDON.rglob("*") if p.is_file()})


if __name__ == "__main__":
    unittest.main()
