"""research/builds.json covers every playable build, and the addon's copy says the same."""
import json
import re
import subprocess
import unittest
from pathlib import Path

from local_bridge.classes import GUIDES, SPECS
from tools.build_spec_guides import ESTIMATED

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "research" / "builds.json").read_text(encoding="utf-8"))
BUILDS = DATA["builds"]
RULES = r"""
const m = require("./local_bridge/dashboard/gear-model.js"), g = require("./local_bridge/dashboard/spec-guides.json").guides;
const builds = require("./research/builds.json").builds, all = m.unpack(require("./local_bridge/dashboard/gear-catalog.json"));
const bad = [], check = (id, item, slot, where) => {
    const known = all.get(item), game = {14: 16, 15: 17, 16: 18}[slot], row = {classFile: g[id].class, level: 60};
    if (!known?.raw) bad.push(`${id} ${where}: ${item} is not in the catalogue`);
    else if (!m.canWear(known.raw, row)) bad.push(`${id} ${where}: cannot wear ${known.raw.name}`);
    else if (game && !m.slotsFor(known.raw, row).includes(game)) bad.push(`${id} ${where}: ${known.raw.name} does not go in slot ${slot}`);
};
for (const [id, b] of Object.entries(builds)) {
    for (const [pool, s] of Object.entries(b.sets)) {
        s.items.forEach((x, slot) => x.id && check(id, x.id, slot, pool));
        // Nothing the game would refuse to wear together.
        s.items.forEach((x, slot) => { const raw = all.get(x.id)?.raw;
            if (raw && m.limitReached(raw, s.items.filter((y, i) => y.id && i !== slot).map(y => all.get(y.id).raw))) bad.push(`${id} ${pool}: ${raw.name} worn together with too many of its kind`); });
        if (all.get(s.items[14].id)?.raw.handType === 4 && s.items[15].id) bad.push(`${id} ${pool}: off hand beside a two-hander`);
    }
    for (const s of b.slots) for (const x of s.items) check(id, x.id, s.slot, "slots");
}
console.log(JSON.stringify(bad));
"""


class BuildResearchTests(unittest.TestCase):
    def test_every_build_is_there(self):
        self.assertEqual(list(BUILDS), list(GUIDES))
        for guide, build in BUILDS.items():
            with self.subTest(guide):
                self.assertEqual(build["evidence"], "estimate" if guide in ESTIMATED else "simulated")
                self.assertEqual(set(build["sets"]), {"easy", "noraid", "raid"})
                self.assertGreaterEqual(len(build["slots"]), 13)
                for s in build["sets"].values():
                    self.assertEqual(len(s["items"]), 17)
                    self.assertGreaterEqual(sum(1 for x in s["items"] if x.get("id")), 14)
                    self.assertEqual("value" in s, guide not in ESTIMATED)

    def test_simulated_numbers(self):
        for guide, build in BUILDS.items():
            if guide in ESTIMATED:
                continue
            with self.subTest(guide):
                role = SPECS[GUIDES[guide][0]][2]
                self.assertEqual(build["metric"], {"tank": "tps", "healer": "hps"}.get(role, "dps"))
                self.assertGreater(build["sets"]["easy"]["value"], 0)
                if role != "tank":  # tanks trade threat for survival
                    self.assertGreaterEqual(build["sets"]["raid"]["value"], 0.99 * build["sets"]["noraid"]["value"])
                    self.assertGreaterEqual(build["sets"]["noraid"]["value"], 0.99 * build["sets"]["easy"]["value"])
                self.assertIn("180", build["fights"])
                self.assertTrue(build["talents"])
                for slot in build["slots"]:
                    self.assertEqual(slot["items"][0]["id"], build["sets"]["noraid"]["items"][slot["slot"]].get("id", slot["items"][0]["id"]))

    def test_the_class_can_wear_everything(self):
        result = subprocess.run(["node", "-e", RULES], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [])

    def test_the_addon_copy_is_in_step(self):
        text = (ROOT / "addon" / "FCCResearchPack" / "BuildResearch.lua").read_text(encoding="utf-8")
        rows = dict(re.findall(r'^\["([a-z-]+)"\]=(.*),$', text, re.M))
        self.assertEqual(list(rows), list(BUILDS))
        for guide, build in BUILDS.items():
            ids = [x["id"] for s in build["sets"].values() for x in s["items"] if x.get("id")] + [x["id"] for s in build["slots"] for x in s["items"]]
            self.assertEqual([int(n) for n in re.findall(r"\bid=(\d+)", rows[guide])], ids, guide)


if __name__ == "__main__":
    unittest.main()
