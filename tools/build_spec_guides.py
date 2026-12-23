"""Measure the built-in gear weights for every playable build (classes.GUIDES) and write
local_bridge/dashboard/spec-guides.json and the addon's SpecGuides.lua.

    python tools/build_spec_guides.py --wowsimcli path [--iterations 10000] [--only warrior-arms,shadow]

Each guide is FCC's own stat-weight run on its simulation preset (level 60, pre-raid gear, 3 min boss),
scaled so the spec's reference stat = 1. What is not a plain measurement:

- Hit is measured as the loss from taking 20 rating away: the presets sit at the hit cap, where more is worth nothing.
  Survival's preset is far above the cap (its talents add hit), so it loses 80.
- Tanks add survival to threat: 1% more threat, 1% less damage taken and 1% more health count the same.
- Other roles give Stamina a fixed 0.1, so two otherwise equal items rank by health. That is FCC's choice, not a result.
- Restoration Druid has no healing model in WoWSims Forever, and Discipline's preset plays an upstream test rotation
  that heals under half of the others: both get the mean of the measured healers, marked "estimate".

A character below 60 is ranked with the same numbers. They are a rough guide there, and the UI says so.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from local_bridge.classes import CLASSES, DEFAULT_GUIDE, GUIDES, SPECS, fights  # noqa: E402
from local_bridge.simulation.engine import WowsimsEngine, load_profile  # noqa: E402
from local_bridge.simulation.race import paired  # noqa: E402
from local_bridge.simulation.space import Config, load_thresholds  # noqa: E402
from local_bridge.simulation.weights import BY_SPEC, REFERENCE, STATS, bonus_vector  # noqa: E402

OUT = ROOT / "local_bridge" / "dashboard" / "spec-guides.json"
LUA = ROOT / "addon" / "ForeverCommandCenter" / "SpecGuides.lua"
# Items of one damage school only help builds that use that school.
SCHOOLS = {"balance": ("arcaneDamage", "natureDamage"), "mage-arcane": ("arcaneDamage",), "mage-fire": ("fireDamage",),
           "mage-frost": ("frostDamage",), "shadow": ("shadowDamage",), "elemental": ("natureDamage", "fireDamage"),
           "warlock-affliction": ("shadowDamage",), "warlock-demonology": ("shadowDamage", "fireDamage"),
           "warlock-destruction": ("shadowDamage", "fireDamage"), "retribution": ("holyDamage",),
           "protection-paladin": ("holyDamage",)}
# Weapons the build is played with: "2h" two-hander, "1h" one-hander with a free off hand (shield or held item),
# "dual" two one-handers, "any". "types" limits weapon types (2 = dagger, for Mutilate).
WEAPONS = {"warrior-arms": {"hands": "2h"}, "warrior-fury": {"hands": "dual"}, "protection-warrior": {"hands": "1h", "shield": True},
           "protection-paladin": {"hands": "1h", "shield": True}, "retribution": {"hands": "2h"}, "enhancement": {"hands": "2h"},
           "rogue-assassination": {"hands": "dual", "types": [2]}, "rogue-combat": {"hands": "dual"}, "rogue-subtlety": {"hands": "dual"}}
HIT_LOSS = {"hunter-sv": -80}  # the others -20
HEALERS = ("holy-paladin", "priest-holy", "restoration-shaman")
ESTIMATED = ("restoration-druid", "priest-disc")
TANK_HEALTH = 6000  # a geared level 60 tank before raid buffs; 1 Stamina = 10 health
STAMINA = 0.1
MIN_WEIGHT = 0.01


def measure(guide_id: str, engine_args: tuple, iterations: int) -> dict:
    cli, version, cache = engine_args
    spec_id, _, _, preset = GUIDES[guide_id]
    context = next(f for f in fights(preset) if f["duration"] == 180)
    engine = WowsimsEngine([cli], version, cache, load_thresholds(preset))
    config = Config(load_profile(preset)["raid"]["parties"][0]["players"][0]["talentsString"], ())
    keys = [*BY_SPEC[spec_id], *SCHOOLS.get(guide_id, ())]
    tank = SPECS[spec_id][2] == "tank"
    blocks = max(1, round(iterations / 2500))

    def series(extra):
        out = {}
        for b in range(blocks):
            ctx = dict(context, bonusStats=extra) if extra else context
            for name, values in engine.run(ctx, config, {}, 901 + b, 2500).metrics.items():
                out.setdefault(name, []).extend(values)
        return out

    base = series(None)
    metric = context["metric"]
    mean = fmean(base[metric])
    value, error = {}, {}
    for key in keys:
        _, index, amount, _ = STATS[key]
        amount = HIT_LOSS.get(guide_id, -20) if key == "hit" else amount
        moved = series(bonus_vector(index, amount))
        d, se = paired(moved[metric], base[metric])
        gain, spread = d / amount / mean, abs(1.96 * se / amount) / mean
        if tank:
            d, se = paired(moved["dtps"], base["dtps"])
            gain -= d / amount / fmean(base["dtps"])
            spread += abs(1.96 * se / amount) / fmean(base["dtps"])
            if key == "stamina":
                gain, spread = 10 / TANK_HEALTH, 0.0
        value[index], error[index] = gain, spread
    ref = value[STATS[REFERENCE[spec_id]][1]]
    if ref <= 0:
        raise SystemExit(f"{guide_id}: the reference stat gained nothing")
    # A weight smaller than its own error is noise; so is a tiny negative one.
    weights = {i: round(v / ref, 3) for i, v in value.items() if v / ref >= MIN_WEIGHT and v > error[i]}
    if not tank:
        weights[2] = max(weights.get(2, 0), STAMINA)
    if guide_id in ("cat", "bear"):
        weights[16] = weights[14]  # feral attack power is attack power in form
    return {"w": {str(i): weights[i] for i in sorted(weights)}, "metric": metric, "base": round(mean, 1), "evidence": "simulated"}


def lua(value) -> str:
    if isinstance(value, dict):
        return "{" + ", ".join(f"[{k}]={lua(v)}" if str(k).isdigit() else f"{k}={lua(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "{" + ", ".join(map(lua, value)) + "}"
    return json.dumps(value)


def write(engine: str, weights: dict) -> None:
    guides = {}
    for guide_id, (spec_id, label, tree, preset) in GUIDES.items():
        row = {"class": SPECS[spec_id][0], "spec": spec_id, "label": label, "tree": tree, "role": SPECS[spec_id][2],
               "reference": STATS[REFERENCE[spec_id]][1], **WEAPONS.get(guide_id, {"hands": "any"}), **weights[guide_id]}
        if preset:
            row["preset"] = preset
            row["talents"] = load_profile(preset)["raid"]["parties"][0]["players"][0]["talentsString"]
        guides[guide_id] = row
    data = {"source": "tools/build_spec_guides.py on wowsims/forever", "engine": engine,
            "model": "Level 60, pre-raid preset gear, 3 min raid boss", "defaults": DEFAULT_GUIDE, "guides": guides}
    OUT.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    lines = ["-- Generated by tools/build_spec_guides.py. Built-in gear weights per build; stat indices as in ResearchUI.lua. Do not edit.",
             "local _, ns = ...", "ns.specGuideDefaults = " + lua(DEFAULT_GUIDE), "ns.specGuides = {"]
    for guide_id, row in guides.items():
        lines.append(f'    ["{guide_id}"] = ' + lua({k: v for k, v in row.items() if k not in ("metric", "base", "preset", "talents")}) + ",")
    LUA.write_text("\n".join(lines + ["}", ""]), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wowsimcli", required=True)
    parser.add_argument("--iterations", type=int, default=10000)
    parser.add_argument("--only", default="", help="comma-separated guides; the others keep their committed weights")
    parser.add_argument("--jobs", type=int, default=2, help="wowsimcli already uses every core itself")
    parser.add_argument("--cache", type=Path, help="keep raw runs here to resume")
    parser.add_argument("--engine", help="engine label, for a wowsimcli built from source")
    args = parser.parse_args()
    version = args.engine or subprocess.run([args.wowsimcli, "version"], capture_output=True, text=True, check=True).stdout.strip().splitlines()[-1]
    weights = {}
    if OUT.exists():
        kept = json.loads(OUT.read_text(encoding="utf-8"))["guides"]
        weights = {k: {f: v[f] for f in ("w", "metric", "base", "evidence") if f in v} for k, v in kept.items() if k in GUIDES}
    chosen = set(filter(None, args.only.split(","))) or set(GUIDES)
    with tempfile.TemporaryDirectory() as tmp:
        setup = (args.wowsimcli, version, args.cache or Path(tmp))
        todo = [g for g in GUIDES if g not in ESTIMATED and g in chosen]
        with ThreadPoolExecutor(args.jobs) as pool:
            for guide_id, row in zip(todo, pool.map(lambda g: measure(g, setup, args.iterations), todo)):
                weights[guide_id] = row
                print(guide_id, row["base"], row["w"], flush=True)
    healers = [weights[g]["w"] for g in HEALERS]
    mean = {k: round(fmean(h.get(k, 0) for h in healers), 3) for k in sorted(set().union(*healers), key=int)}
    for guide_id in ESTIMATED:
        weights[guide_id] = {"w": mean, "metric": "hps", "evidence": "estimate"}
    assert set(CLASSES) == set(DEFAULT_GUIDE)
    write(version, weights)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
