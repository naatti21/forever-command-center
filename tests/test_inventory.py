"""Bags, bank and recipe captures pass through the bridge; a malformed one is dropped, not fatal."""
import unittest

from local_bridge.saved_variables import parse_saved_variables
from local_bridge.snapshot import normalize_snapshot

ROW = ('["name:4:VanuNaatti"]={firstName="Vanu",surname="Naatti",name="Vanu Naatti",level=24,'
       'bags={capturedAt=10,used=2,slots=16,items={{id=2318,count=12,name="Light Leather"},{id=2770,count=3}}},'
       'bank=%s,'
       'recipes={Leatherworking={capturedAt=11,rank=98,maxRank=150,recipes={{name="Embossed Leather Gloves",'
       'difficulty="optimal",available=2},{name="Light Armor Kit",difficulty="trivial",available=0}}}}}')


def character(bank):
    text = "FCCDB={schemaVersion=2,characters={" + ROW % bank + "}}"
    return normalize_snapshot(parse_saved_variables(text))["characters"][0]


class InventoryTests(unittest.TestCase):
    def test_captures_pass_through(self):
        row = character('{capturedAt=9,items={}}')
        self.assertEqual(row["bags"]["items"][0], {"id": 2318, "count": 12, "name": "Light Leather"})
        self.assertEqual(row["bags"]["items"][1], {"id": 2770, "count": 3})
        self.assertEqual(row["bags"]["slots"], 16)
        self.assertEqual(row["bank"], {"items": [], "capturedAt": 9})
        lw = row["recipes"]["Leatherworking"]
        self.assertEqual(lw["rank"], 98)
        self.assertEqual(lw["recipes"][0], {"name": "Embossed Leather Gloves", "difficulty": "optimal", "available": 2})

    def test_malformed_capture_is_dropped(self):
        row = character('{items={{id=-1,count=2}}}')
        self.assertNotIn("bank", row)
        self.assertIn("bags", row)
        self.assertEqual(row["level"], 24)


if __name__ == "__main__":
    unittest.main()
