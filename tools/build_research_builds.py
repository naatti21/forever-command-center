"""Simulate the Research page for every playable build (classes.GUIDES) and write research/builds.json.

    python tools/build_research_builds.py --wowsimcli path --db path/to/forever/assets/database/db.json
        [--only shadow,warrior-arms] [--cache dir] [--engine label]

For each build, on its level 60 preset (buffs, rotation, 3 min boss; tools/build_sim_profiles.py):

- sets: the best gear found from three pools: "easy" (dungeons, quests, vendors), "noraid" (plus crafted, reputation
  and world drops) and "raid" (plus raids). Search: candidates per slot are the best by the build's gear weights and the
  strongest items with an effect the weights cannot see; slots are improved one at a time with shared random numbers
  until each has been tried. That finds a good set, not a proven best one, and the page says so.
- slots: the noraid set against its best alternatives, one swap at a time, on fresh seeds.
- talents: what the preset build loses without each talent.
- fights: the noraid set in a 3 min, 1 min and 15 s fight.

Tanks are ranked by threat plus survival, as in tools/build_spec_guides.py. Items of one faction, PvP rewards, items with
a random enchantment and later phases are left out. Builds WoWSims Forever cannot simulate properly
(build_spec_guides.ESTIMATED) get sets ranked by estimated points and no simulated numbers.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from build_spec_guides import ESTIMATED, TANK_HEALTH  # noqa: E402
from local_bridge.classes import CLASSES, GUIDES, SPECS, fights  # noqa: E402
from local_bridge.simulation.engine import WowsimsEngine, load_profile  # noqa: E402
from local_bridge.simulation.race import paired  # noqa: E402
from local_bridge.simulation.space import Config, Trees, load_thresholds  # noqa: E402

DASH = ROOT / "local_bridge" / "dashboard"
OUT = ROOT / "research" / "builds.json"
LUA = ROOT / "addon" / "FCCResearchPack" / "BuildResearch.lua"
POOLS = {"easy": {"dungeon", "quest", "soldBy"},
         "noraid": {"dungeon", "quest", "soldBy", "crafted", "reputation", "drop"},
         "raid": {"dungeon", "quest", "soldBy", "crafted", "reputation", "drop", "raid"}}
# Item type -> positions in WoWSims' 17-slot order. Weapons are handled as a pair (14, 15).
TYPE_POS = {1: [0], 2: [1], 3: [2], 4: [3], 5: [4], 6: [5], 7: [6], 8: [7], 9: [8], 10: [9], 11: [10, 11], 12: [12, 13], 14: [16]}
MAIN, OFF = 14, 15
# Everything the class can wear at 60 with its points per slot, from the rules the pages use.
CANDIDATES = r"""
const m = require("./local_bridge/dashboard/gear-model.js"), g = require("./local_bridge/dashboard/spec-guides.json").guides;
const items = [...m.unpack(require("./local_bridge/dashboard/gear-catalog.json")).values()].map(x => x.raw && {raw: x.raw, routes: x.card.routes});
// Rewards for a raid boss's head: quests by name only.
const RAID_QUESTS = ["Celebrating Good Times", "For All To See", "The Lord of Blackrock"];
// Alterac Valley's vendors and quests are battleground rewards, not dungeon or quest loot.
const battleground = r => r.zone === "Alterac Valley" || r.category === "soldBy" && r.zone === "Alterac Mountains";
const kind = r => RAID_QUESTS.includes(r.name) ? "raid" : battleground(r) ? "reputation" : r.category;
const out = {};
for (const [id, guide] of Object.entries(g)) {
    const row = {classFile: guide.class, level: 60};
    out[id] = [];
    for (const {raw, routes} of items) {
        if (raw.faction || raw.phase > 1 || raw.randomSuffix && raw.type !== 12 && !Object.keys(raw.scalingOptions["0"].stats).length || !m.canWear(raw, row)) continue;
        const points = {};
        for (const slot of m.slotsFor(raw, row)) if (m.suitsBuild(raw, slot, guide)) points[slot] = m.score(m.statsOf(raw, slot), guide);
        if (Object.keys(points).length) out[id].push({id: raw.id, type: raw.type, unique: raw.unique, hand: raw.handType, held: [5, 7].includes(raw.weaponType), points,
            name: raw.name, stamina: raw.scalingOptions["0"].stats["2"] ?? 0, ilvl: raw.scalingOptions["0"].ilvl, kinds: [...new Set(routes.map(kind))]});
    }
}
console.log(JSON.stringify(out));
"""


class Build:
    def __init__(self, guide_id, items, effects, engine_args):
        cli, version, cache = engine_args
        self.id = guide_id
        spec_id, _, _, self.preset = GUIDES[guide_id]
        self.role = SPECS[spec_id][2]
        self.items = {i["id"]: i for i in items}
        self.effects = effects
        player = load_profile(self.preset)["raid"]["parties"][0]["players"][0] if self.preset else {"equipment": {"items": []}}
        self.start = [dict(x) for x in player["equipment"]["items"]] + [{}] * (17 - len(player["equipment"]["items"]))
        self.enchants = [x.get("enchant") for x in self.start]
        self.talents = player.get("talentsString", "")
        if self.preset:
            self.fights = {f["duration"]: f for f in reversed(fights(self.preset))}
            self.metric = self.fights[180]["metric"]
            self.engine = WowsimsEngine([cli], version, cache, load_thresholds(self.preset))
            self.reference = self.sim(self.start, 701, 1000)

    def sim(self, gear, seed, iterations, duration=180, talents=None):
        return self.engine.run(self.fights[duration], Config(talents or self.talents, ()), {"equipment": {"items": gear}}, seed, iterations).metrics

    def stamina(self, gear):
        return sum(self.items.get(x.get("id"), {}).get("stamina", 0) for x in gear)

    def series(self, metrics, gear):
        """Per iteration, the share of the preset's result: 1.0 = the preset."""
        first = fmean(self.reference[self.metric])
        out = [v / first for v in metrics[self.metric]]
        if self.role == "tank":
            hurt = fmean(self.reference["dtps"])
            health = (self.stamina(gear) - self.stamina(self.start)) * 10 / TANK_HEALTH
            out = [a - d / hurt + 1 + health for a, d in zip(out, metrics["dtps"])]
        return out

    def value(self, gear, seed, iterations):
        return self.series(self.sim(gear, seed, iterations), gear)

    def fits(self, item_id, pool):
        return item_id in self.items and bool(set(self.items[item_id]["kinds"]) & POOLS[pool])

    def entry(self, item_id, pos):
        for x in self.start:
            if x.get("id") == item_id:
                return dict(x)
        out = {"id": item_id}
        item = self.items[item_id]
        old = self.items.get(self.start[pos].get("id"), {})
        # The preset's enchant moves to the new item; a weapon enchant only between like weapons.
        same = pos not in (MAIN, OFF) or (item["held"] == old.get("held") and (item["hand"] == 4) == (old.get("hand") == 4))
        if self.enchants[pos] and same:
            out["enchant"] = self.enchants[pos]
        return out

    def options(self, pos, pool, best, strange):
        """The candidates for a position: best by points, then the strongest items with an effect."""
        slot = {MAIN: 16, OFF: 17, 16: 18}.get(pos)
        rows = [i for i in self.items.values() if self.fits(i["id"], pool)
                and (str(slot) in i["points"] if i["type"] in (13, 14) else pos in TYPE_POS.get(i["type"], []))]

        def points(i):
            return i["points"][str(slot)] if slot else max(i["points"].values())
        if not self.preset or self.id in ESTIMATED:
            rows = [i for i in rows if points(i) > 0]  # an idol without stats says nothing about its worth
        rows.sort(key=lambda i: (-points(i), i["id"]))
        # Some rewards come in several strengths under one name: keep the best.
        names = set()
        rows = [i for i in rows if not (i["name"] in names or names.add(i["name"]))]
        if pos == MAIN:
            two, one = [i for i in rows if i["hand"] == 4], [i for i in rows if i["hand"] != 4]
            head = two[:best] + one[:best]
        else:
            head = rows[:best]
        rest = sorted((i for i in rows if i not in head and i["id"] in self.effects), key=lambda i: (-i["ilvl"], -points(i), i["id"]))
        out = [i["id"] for i in head + rest[:strange]]
        preset = self.start[pos].get("id")
        if preset and self.fits(preset, pool) and preset not in out:
            out.append(preset)
        return out

    def put(self, gear, pos, item_id, pool):
        """gear with the item in place, or None when it cannot go there."""
        twin = {10: 11, 11: 10, 12: 13, 13: 12, MAIN: OFF, OFF: MAIN}.get(pos)
        if twin is not None and gear[twin].get("id") == item_id:
            return None
        out = [dict(x) for x in gear]
        two = pos != OFF and pos == MAIN and self.items[item_id]["hand"] == 4
        if pos == OFF and self.items.get(gear[MAIN].get("id"), {}).get("hand") == 4:
            return None
        out[pos] = self.entry(item_id, pos)
        if two:
            out[OFF] = {}
        if self.over_limit(out):
            return None
        if pos == MAIN and not two and not out[OFF].get("id"):
            for held in self.options(OFF, pool, 3, 0):
                filled = [*out[:OFF], self.entry(held, OFF), *out[OFF + 1:]]
                if held != item_id and not self.over_limit(filled):
                    return filled
        return out

    def over_limit(self, gear):
        """More of a unique item or of a limited category than the game lets you wear (see limit() in build_gear_catalog.py)."""
        worn = [self.items[x["id"]] for x in gear if x.get("id") in self.items]
        limits = Counter(i["unique"] if i["unique"] > 1 else -i["id"] for i in worn if i["unique"])
        return any(n > (limit % 10 if limit > 0 else 1) for limit, n in limits.items())

    def positions(self):
        return [p for p in (*range(10), 10, 11, 12, 13, MAIN, OFF, 16)]

    def by_points(self, pool):
        """The set with most points, for a start or for a build that cannot be simulated."""
        gear = [{} for _ in range(17)]
        for pos in self.positions():
            for item_id in self.options(pos, pool, 3, 0):
                new = self.put(gear, pos, item_id, pool)
                if new:
                    gear = new
                    break
        return gear

    def improve(self, gear, pool, best, strange, trinkets, iterations, seed):
        now = self.value(gear, seed, iterations)
        for pos in self.positions():
            tried = fmean(now)
            for item_id in self.options(pos, pool, best, trinkets if pos in (12, 13) else strange):
                if item_id == gear[pos].get("id"):
                    continue
                new = self.put(gear, pos, item_id, pool)
                if new is None:
                    continue
                values = self.value(new, seed, iterations)
                if fmean(values) > tried:
                    tried, best_gear, best_values = fmean(values), new, values
            if tried > fmean(now):
                gear, now = best_gear, best_values
        return gear

    def allowed(self, gear, pool):
        """gear with every item from outside the pool replaced by the pool's best by points."""
        out = [x if self.fits(x.get("id"), pool) else {} for x in gear]
        assert not self.over_limit(out), self.id
        for pos in self.positions():
            if gear[pos].get("id") and not out[pos].get("id"):
                out = next(filter(None, (self.put(out, pos, i, pool) for i in self.options(pos, pool, 8, 0))), out)
        return out

    def summary(self, gear, seed=5101, iterations=5000):
        values = self.sim(gear, seed, iterations)
        out = {"items": gear, "value": round(fmean(values[self.metric]), 1)}
        if self.role == "tank":
            out["dtps"] = round(fmean(values["dtps"]), 1)
        return out

    def run(self):
        if self.id in ESTIMATED:
            return {"evidence": "estimate", "sets": {p: {"items": self.by_points(p)} for p in POOLS},
                    "slots": self.point_slots()}
        noraid = self.improve(self.allowed(self.start, "noraid"), "noraid", 5, 3, 12, 1000, 1101)
        noraid = self.improve(noraid, "noraid", 3, 1, 5, 2000, 1201)
        sets = {"noraid": noraid,
                "easy": self.improve(self.allowed(noraid, "easy"), "easy", 4, 2, 6, 1000, 1301),
                "raid": self.improve(noraid, "raid", 5, 2, 8, 1000, 1401)}
        out = {"evidence": "simulated", "metric": self.metric, "talentString": self.talents,
               "sets": {p: self.summary(sets[p]) for p in POOLS}}
        out["slots"], out["talents"] = self.slot_table(noraid), self.talent_table(noraid)
        out["fights"] = {str(d): round(fmean(self.sim(noraid, 6101, 3000, d)[self.metric]), 1) for d in self.fights}
        return out

    def point_slots(self):
        out = []
        for pos in self.positions():
            if pos in (11, 13):
                continue
            slot = {MAIN: 16, OFF: 17, 16: 18}.get(pos)
            rows = [{"id": i, "points": round(self.items[i]["points"][str(slot)] if slot else max(self.items[i]["points"].values()), 1)}
                    for i in self.options(pos, "noraid", 5, 0)]
            rows = sorted(rows, key=lambda r: -r["points"])[:5]
            if rows:
                out.append({"slot": pos, "items": rows})
        return out

    def slot_table(self, gear):
        """Per position, how much worse (or better) each alternative is than the set's own item, in percent."""
        base = [self.value(gear, s, 2000) for s in (3101, 3102)]
        base = base[0] + base[1]
        out = []
        for pos in self.positions():
            rows = []
            for item_id in self.options(pos, "noraid", 5, 6 if pos in (12, 13) else 2):
                if item_id == gear[pos].get("id"):
                    continue
                new = self.put(gear, pos, item_id, "noraid")
                if new is None:
                    continue
                values = self.value(new, 3101, 2000) + self.value(new, 3102, 2000)
                diff, error = paired(values, base)
                rows.append({"id": item_id, "diff": round(100 * diff / fmean(base), 2), "ci": round(196 * error / fmean(base), 2)})
            rows.sort(key=lambda r: -r["diff"])
            if gear[pos].get("id"):
                rows = [{"id": gear[pos]["id"], "diff": 0, "ci": 0}, *rows[:5]]
            if rows:
                out.append({"slot": pos, "items": rows[:6]})
        return out

    def talent_table(self, gear):
        trees = Trees.for_class(SPECS[GUIDES[self.id][0]][0])
        ranks = trees.decode(self.talents)
        base = self.value(gear, 4101, 3000)
        out = []
        for i, rank in enumerate(ranks):
            if not rank:
                continue
            without = [0 if j == i else r for j, r in enumerate(ranks)]
            text = "-".join("".join(map(str, without[a:b])) for a, b in zip(trees.splits[:-1], trees.splits[1:]))
            values = self.series(self.sim(gear, 4101, 3000, talents=text), gear)
            diff, error = paired(base, values)
            out.append({"tree": trees.talents[i].tree, "index": i - trees.splits[trees.talents[i].tree], "rank": rank,
                        "worth": round(100 * diff / fmean(base), 2), "ci": round(196 * error / fmean(base), 2)})
        return sorted(out, key=lambda t: -t["worth"])


def lua_table(value) -> str:
    if isinstance(value, dict):
        return "{" + ",".join(f"[{k}]={lua_table(v)}" if str(k).isdigit() else f"{k}={lua_table(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "{" + ",".join(map(lua_table, value)) + "}"
    return json.dumps(value)


def write(engine: str, builds: dict) -> None:
    """research/builds.json for the app, and the same without enchants for the addon."""
    builds = {g: builds[g] for g in GUIDES if g in builds}
    data = {"source": "tools/build_research_builds.py on wowsims/forever", "engine": engine,
            "model": "Level 60, full raid buffs, 3 min raid boss", "builds": builds}
    OUT.write_text(json.dumps(data, separators=(",", ":")).replace('"},"', '"},\n"') + "\n", encoding="utf-8")
    lines = ["-- Generated by tools/build_research_builds.py. Do not edit.", f"FCCBuildResearch = {{engine={json.dumps(engine)}, builds={{"]
    for guide_id, row in builds.items():
        sets = {pool: {**{k: v for k, v in s.items() if k != "items"},
                       "items": [{"slot": i, "id": x["id"]} for i, x in enumerate(s["items"]) if x.get("id")]} for pool, s in row["sets"].items()}
        row = {**{k: v for k, v in row.items() if k != "talentString"}, "sets": sets}
        lines.append(f'["{guide_id}"]={lua_table(row)},')
    LUA.write_text("\n".join([*lines, "}}", ""]), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wowsimcli", required=True)
    parser.add_argument("--db", type=Path, required=True, help="WoWSims Forever's assets/database/db.json, for item effects")
    parser.add_argument("--cache", type=Path, required=True, help="raw runs, kept to resume")
    parser.add_argument("--only", default="", help="comma-separated guides; the others keep their committed results")
    parser.add_argument("--jobs", type=int, default=2, help="builds at a time; wowsimcli itself uses several cores")
    parser.add_argument("--engine", help="engine label, for a wowsimcli built from source")
    args = parser.parse_args()
    version = args.engine or subprocess.run([args.wowsimcli, "version"], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    effects = {i["id"] for i in json.loads(args.db.read_text(encoding="utf-8"))["items"] if i.get("itemEffects")}
    pools = json.loads(subprocess.run(["node", "-e", CANDIDATES], cwd=ROOT, capture_output=True, text=True, check=True, encoding="utf-8").stdout)
    kept = json.loads(OUT.read_text(encoding="utf-8"))["builds"] if OUT.exists() else {}
    chosen = set(filter(None, args.only.split(","))) or set(GUIDES)
    assert {SPECS[g[0]][0] for g in GUIDES.values()} == set(CLASSES)

    def run(guide_id):
        return guide_id, Build(guide_id, pools[guide_id], effects, (args.wowsimcli, version, args.cache)).run()
    pool = ThreadPoolExecutor(args.jobs)
    for done in as_completed([pool.submit(run, g) for g in GUIDES if g in chosen]):
        guide_id, kept_row = done.result()
        kept[guide_id] = kept_row
        write(version, kept)
        print(guide_id, {k: v.get("value") for k, v in kept[guide_id]["sets"].items()}, flush=True)
    write(version, kept)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
