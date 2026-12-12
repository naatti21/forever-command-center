"""The game's font draws a box for characters it lacks (arrows, minus sign, check marks).

Addon text may use Latin-1 and the Windows-1252 punctuation the font has (en dash, curly quotes,
ellipsis, bullet); anything else must be written in plain ASCII.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
ALLOWED = {chr(c) for c in range(256)} | set(bytes(range(0x80, 0xA0)).decode("cp1252", errors="ignore"))


class AddonGlyphTests(unittest.TestCase):
    def test_addon_text_has_only_font_glyphs(self):
        bad = []
        for path in sorted((ROOT / "addon").rglob("*.lua")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                missing = sorted({c for c in line if c not in ALLOWED})
                if missing:
                    bad.append(f"{path.relative_to(ROOT)}:{number}: {' '.join(missing)}")
        self.assertEqual(bad, [], "characters the game font cannot draw:\n" + "\n".join(bad[:20]))


if __name__ == "__main__":
    unittest.main()
