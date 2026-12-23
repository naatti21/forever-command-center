"""Measure the Feral hybrid builds of Mission 008 again, for example after a patch.

    python tools/build_feral_hybrids.py path/to/wowsimcli --engine v1.0.134

Writes research/mission-008/feral-hybrids.json. Takes about 90 seconds on 4 cores. The file is research data: neither
the app nor the addon reads it. Simulation only, level 60, FCC's Cat and Bear profiles and rotations. The builds are the
best found in a broad search on v1.0.134, not proven best: after a talent change the search itself has to be redone.

- raid: Cat 180 s from behind, Bear 60 s against one raid boss, per gear set. "base" is the gear of the FCC
  profiles; "easy", "noraid" and "raid" are the sets in research/builds.json; "hitrings" is base with two hit rings.
- pvp: a level 60 target that stands still and does not hit back, no buffs. shift30 forces two Bear visits.
- hit: the base and raid gear with extra hit rating on top, to show where hit stops helping.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from local_bridge.simulation.engine import load_profile  # noqa: E402

OUT = ROOT / "research" / "mission-008" / "feral-hybrids.json"
BUILDS = {
    "all-round": ("All-round hybrid", "050022-50200302123112125011-055"),
    "dodge": ("Dodge 5/5, no hit talents", "0-50200332123112125511-05501"),
    "dodge-hit": ("Dodge 5/5 with hit talents", "050022-50200332123112125511-02"),
    "dodge4-hit": ("Dodge 4/5 with hit talents", "050022-50200302123112125411-051"),
    "pvp": ("PvP hybrid, Furor 5/5", "01-35202202123112125111-05503"),
    "cat": ("FCC Cat", "050021-53200032123012125001-055"),
    "bear": ("FCC Bear", "050022-5021031212310212501-055"),
}
GEAR = ("base", "easy", "noraid", "raid", "hitrings")
# Don Julio's Band and Cutthroat's Signet, 10 hit rating each. The Cat profile already wears both.
HIT_RINGS = {10: 19325, 11: 272408}
HIT_BUILDS, HIT_STEPS = ("all-round", "dodge", "dodge-hit"), (0, 20, 40, 60, 80)
STAT_HIT, STATS, BEAR_FORM, CAT_FORM = 17, 43, 5487, 768
SEED = 81224


def gear_set(role: str, name: str, base: list) -> list:
    if name == "base":
        return base
    if name == "hitrings":
        return [{"id": HIT_RINGS[i]} if i in HIT_RINGS else item for i, item in enumerate(base)]
    builds = json.loads((ROOT / "research" / "builds.json").read_text(encoding="utf-8"))["builds"]
    return builds[role]["sets"][name]["items"]


def forced_bear_visits(rotation: list) -> None:
    """Go to Bear at 6 and 17 s and stay for two seconds, as a stand-in for breaking snares."""
    def at(op, second):
        return {"cmp": {"lhs": {"currentTime": {}}, "op": op, "rhs": {"const": {"val": f"{second}s"}}}}
    window = {"or": {"vals": [{"and": {"vals": [at("OpGe", a), at("OpLt", b)]}} for a, b in ((6, 8), (17, 19))]}}
    cat = {"auraIsActive": {"auraId": {"spellId": CAT_FORM}}}
    rotation[:0] = [
        {"action": {"castSpell": {"spellId": {"spellId": BEAR_FORM}}, "condition": {"and": {"vals": [cat, window]}}}},
        {"action": {"waitUntil": {"condition": {"not": {"val": window}}},
                    "condition": {"and": {"vals": [{"not": {"val": cat}}, window]}}}},
    ]


def request(talents: str, fight: str, gear: str, hit: int, iterations: int) -> dict:
    role = "bear" if fight == "bear60" else "cat"
    req = copy.deepcopy(load_profile(role))
    player, encounter = req["raid"]["parties"][0]["players"][0], req["encounter"]
    player["talentsString"] = talents
    player["equipment"]["items"] = gear_set(role, gear, player["equipment"]["items"])
    if fight == "cat180":
        encounter["duration"], player["inFrontOfTarget"] = 180, False
    elif fight in ("pvp15", "shift30"):
        encounter["duration"], player["inFrontOfTarget"] = int(fight[-2:]), True
        req["raid"]["buffs"], req["raid"]["debuffs"], player["buffs"], player["consumables"] = {}, {}, {}, {}
        encounter["targets"][0].update(level=60, stats=[0] * 27 + [4000])
        if fight == "shift30":
            forced_bear_visits(player["rotation"]["priorityList"])
    if hit:
        stats = [0] * STATS
        stats[STAT_HIT] = hit
        player["bonusStats"] = {"apiVersion": 4, "stats": stats}
    req["simOptions"] = {"isTest": True, "iterations": iterations, "randomSeed": str(SEED)}
    return req


def simulate(engine: Path, job: tuple, iterations: int) -> dict:
    build, fight, gear, hit = job
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "request.json"
        path.write_text(json.dumps(request(BUILDS[build][1], fight, gear, hit, iterations)), encoding="utf-8")
        run = subprocess.run([str(engine), "sim", "--infile", str(path)], capture_output=True, check=True,
                             env={**os.environ, "GOMAXPROCS": "1"})
    result = json.loads(run.stdout)
    if result.get("error"):
        raise RuntimeError(f"{job}: {result['error']}")
    player = result["raidMetrics"]["parties"][0]["players"][0]
    names = {"tps": "threat", "dtps": "dtps"} if fight == "bear60" else {"dps": "dps"}
    return {short: {"mean": round(player[name]["avg"], 1), "ci95": round(1.96 * player[name]["stdev"] / iterations ** 0.5, 1)}
            for short, name in names.items()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("wowsimcli", type=Path)
    parser.add_argument("--engine", required=True, help="engine version, for example v1.0.134")
    parser.add_argument("--iterations", type=int, default=4000)
    args = parser.parse_args()
    raid = [(b, f, g, 0) for b in BUILDS for g in GEAR for f in ("bear60", "cat180")]
    pvp = [(b, f, "base", 0) for b in BUILDS for f in ("pvp15", "shift30")]
    hits = [(b, f, g, h) for b in HIT_BUILDS for g in ("base", "raid") for h in HIT_STEPS for f in ("bear60", "cat180")]
    jobs = list(dict.fromkeys(raid + pvp + hits))
    with ThreadPoolExecutor(os.cpu_count() or 1) as pool:
        done = dict(zip(jobs, pool.map(lambda job: simulate(args.wowsimcli.resolve(), job, args.iterations), jobs)))
    out = {
        "schemaVersion": 1, "mission": "008", "evidence": "simulation", "engine": args.engine,
        "measuredAt": datetime.date.today().isoformat(), "iterations": args.iterations, "level": 60, "testedInGame": False,
        "note": "Valid for this engine version only. Rerun tools/build_feral_hybrids.py after a patch.",
        "builds": {b: {
            "label": label, "talents": talents,
            "raid": {g: done[b, "bear60", g, 0] | done[b, "cat180", g, 0] for g in GEAR},
            "pvp": {f: done[b, f, "base", 0]["dps"] for f in ("pvp15", "shift30")},
        } for b, (label, talents) in BUILDS.items()},
        "extraHitRating": {b: {g: {str(h): done[b, "bear60", g, h] | done[b, "cat180", g, h] for h in HIT_STEPS}
                               for g in ("base", "raid")} for b in HIT_BUILDS},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
