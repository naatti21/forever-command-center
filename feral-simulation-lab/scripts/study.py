#!/usr/bin/env python3
"""Rakenna ja aja Cat-, stat-, gear- ja tank-vertailut."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from lab import ENGINE, ROOT, load, only_player, run, sha, verify_binary, write

SOURCE = ENGINE / "forever"
CLI = ENGINE / "bin/wowsimcli"
GEAR = ROOT / "gear"
BASE = ROOT / "profiles/reference-cat.json"
CAT_APL = "ui/specs/druid/feralcat/apls/adaptive.apl.siml"
BEAR_APL = "ui/specs/druid/feralbear/apls/adaptive.apl.siml"
SLOTS = ("head", "neck", "shoulder", "back", "chest", "wrist", "hands", "waist",
         "legs", "feet", "finger1", "finger2", "trinket1", "trinket2", "main_hand", "off_hand", "ranged")
GEAR_TYPES = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 11, 12, 12, 13, 13, 14)
TIERS = ("fresh", "dungeon", "prebis")
STAT_STEPS = {"agility": (1, 10), "strength": (0, 10), "attack-power": (14, 20),
              "crit": (18, 20), "hit": (17, 20), "expertise": (21, 20), "haste": (19, 20),
              "weapon-dps": (0, 5), "feral-skill": (37, 5)}


def parse_siml(path):
    return json.loads(subprocess.check_output([CLI, "siml", "parse", "-json", path], cwd=SOURCE))


def ranks(talents, **changes):
    tree = list(talents.split("-")[1].ljust(20, "0"))
    for index, value in changes.items():
        tree[int(index[1:])] = str(value)
    return "-".join((talents.split("-")[0], "".join(tree), talents.split("-")[2]))


def validate_talents(build, trees):
    points = 0
    for digits, tree in zip(build.split("-"), trees, strict=True):
        talents = tree["talents"]
        if len(digits) > len(talents):
            raise ValueError(f"Liikaa talent-kohtia ({build})")
        values = list(map(int, digits.ljust(len(talents), "0")))
        locations = {(x["location"]["rowIdx"], x["location"]["colIdx"]): i
                     for i, x in enumerate(talents)}
        for talent, value in zip(talents, values):
            row = talent["location"]["rowIdx"]
            prereq = talent.get("prereqLocation")
            if value and (value > talent["maxPoints"] or
                          sum(v for x, v in zip(talents, values) if x["location"]["rowIdx"] < row) < 5 * row):
                raise ValueError(f"Virheellinen talent-tier ({build}, {talent['fieldName']})")
            if value and prereq:
                index = locations[prereq["rowIdx"], prereq["colIdx"]]
                if values[index] != talents[index]["maxPoints"]:
                    raise ValueError(f"Talent-edellytys puuttuu ({build}, {talent['fieldName']})")
        points += sum(values)
    if points != 51:
        raise ValueError(f"Level 60 talent-pisteitä {points} ({build})")


def equipment(ids):
    return {"items": [{"id": item} if item else {} for item in ids]}


def catalog():
    db = load(SOURCE / "assets/database/db.json")
    return {entry["id"]: entry for entry in db["items"]}


def replace(gear, changes, keep_enchant=False):
    result = deepcopy(gear)
    for slot, item in changes.items():
        index = SLOTS.index(slot)
        previous = result["items"][index]
        result["items"][index] = {"id": item} if item else {}
        if item and keep_enchant and previous.get("enchant"):
            result["items"][index]["enchant"] = previous["enchant"]
    return result


def source_gear():
    upstream = load(GEAR / "upstream-cat.json")
    fresh = equipment((8176, 260171, 252556, 13109, 15085, 15084, 15083, 15088,
                       15087, 252479, 13096, 6693, 17774, 0, 9651, 0, 0))
    dungeon = equipment((12587, 15411, 252556, 13340, 252484, 270124, 15063, 13252,
                         15062, 12553, 18500, 17713, 13965, 22321, 18420, 0, 22397))
    prebis = deepcopy(upstream)
    method = replace(upstream, {
        "neck": 15411, "chest": 15056, "hands": 21278, "legs": 15057, "finger2": 19514,
        "trinket2": 22321}, keep_enchant=True)
    bear = parse_siml(SOURCE / "ui/specs/druid/feralbear/gear_sets/bear.gear.siml")
    return dict(fresh=fresh, dungeon=dungeon, prebis=prebis, method=method, bear=bear)


def validate_gear(configurations):
    db = catalog()
    for name, gear in configurations.items():
        ids = [row.get("id", 0) for row in gear["items"]]
        for slot, item_id, expected in zip(SLOTS, ids, GEAR_TYPES, strict=True):
            if not item_id:
                continue
            item = db[item_id]
            if item["type"] != expected or item.get("reqLvl", 0) > 60:
                raise ValueError(f"Väärä slot tai level ({name}, {slot}, {item_id})")
            if item.get("classAllowlist") and 11 not in item["classAllowlist"]:
                raise ValueError(f"Druid ei voi käyttää itemiä ({item_id})")
            if item.get("unique") and ids.count(item_id) > 1:
                raise ValueError(f"Unique-item kahdesti ({item_id})")
            if item["type"] == 13 and item.get("weaponType") not in (2, 3, 4, 6, 7, 8):
                raise ValueError(f"Druid ei voi käyttää asetta ({item_id})")


def research_request(gear, build, facing="rear", iterations=1000, seed=101):
    request = load(BASE)
    player = only_player(request["raid"])
    player["equipment"] = gear
    player["talentsString"] = build
    player["inFrontOfTarget"] = facing == "front"
    target = request["encounter"]["targets"][0]
    target["stats"] = [0] * 28
    target["stats"][27] = 3731
    request["simOptions"].update(iterations=iterations, randomSeed=str(seed))
    return request


def exclude_spell(rotation, spell_id):
    count = 0
    for row in rotation["priorityList"]:
        action = row["action"].get("castSpell", {})
        if action.get("spellId", {}).get("spellId") == spell_id:
            row["hide"] = True
            count += 1
    if not count:
        raise ValueError(f"APL:stä puuttuu spell {spell_id}")


def bonus(request, stat, amount):
    index, _ = STAT_STEPS[stat]
    field = "pseudoStats" if stat in ("weapon-dps", "feral-skill") else "stats"
    stats = only_player(request["raid"]).setdefault("bonusStats", {})
    values = stats.setdefault(field, [0] * (38 if field == "pseudoStats" else 40))
    values[index] += amount


def cat_builds():
    base = only_player(load(BASE)["raid"])["talentsString"]
    return {"shred": base,
            "shred-furor5": ranks(base, f1=5, f2=0),
            "claw-furor5": ranks(base, f1=5, f2=0, f3=3, f6=0),
            "shred-no-frenzy": ranks(base, f3=2, f13=0)}


def run_cases(output, cases, lock):
    output.mkdir(parents=True, exist_ok=True)
    configs = output / "inputs"
    configs.mkdir(exist_ok=True)
    for name, request in cases.items():
        path = configs / f"{name}.json"
        if path.exists() and load(path) != request:
            raise ValueError(f"Run ID on jo käytössä eri asetuksilla ({name})")
        write(path, request)

    def simulate(name):
        out = output / name
        path = configs / f"{name}.json"
        if (out / "summary.json").exists():
            summary = load(out / "summary.json")
            if (summary["request_sha256"] != sha(path) or summary["binary_sha256"] != sha(CLI)
                    or summary["result_sha256"] != sha(out / "result.json")):
                raise ValueError(f"Tallennetun ajon tunniste poikkeaa ({name})")
            return
        if out.exists():
            raise ValueError(f"Tuloshakemisto on vajaa ({out})")
        attempt = Path(tempfile.mkdtemp(prefix=".attempt-", dir=output))
        staging = attempt / name
        try:
            _, row = run(CLI, path, staging, lock)
            staging.rename(out)
            attempt.rmdir()
        except Exception as error:
            raise RuntimeError(f"Ajon lokit ovat hakemistossa {staging}") from error
        print(f"{name} {row['dps']:.3f} ± {row['dps_ci95_halfwidth']:.3f}", flush=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(simulate, cases))


def screen(gears, builds):
    cases = {f"{tier}.{build}.{facing}": research_request(gears[tier], talents, facing)
             for tier in TIERS for build, talents in builds.items() for facing in ("rear", "front")}
    return cases


def confirm_baseline(gears, builds):
    cases = {}
    for tier in TIERS:
        for build, facing in (("shred", "rear"), ("shred-furor5", "rear"), ("claw-furor5", "front")):
            cases[f"{tier}.{build}.{facing}"] = research_request(
                gears[tier], builds[build], facing, iterations=20000, seed=50001)
    return cases


def mechanics(gears, builds):
    gear = gears["prebis"]
    baseline = research_request(gear, builds["shred-furor5"])
    cases = {"control": baseline}
    make = lambda: deepcopy(baseline)
    no_power = make()
    exclude_spell(only_player(no_power["raid"])["rotation"], 1322605)
    cases["no-shifting-power"] = no_power

    # An explicit never-true cast reserves Elune's Light from autocast_other_cooldowns.
    no_elune = make()
    rotation = only_player(no_elune["raid"])["rotation"]
    for row in rotation["priorityList"]:
        action = row["action"]
        if action.get("castSpell", {}).get("spellId", {}).get("spellId") == 1259799:
            action["condition"] = {"const": {"val": "false"}}
            break
    else:
        raise ValueError("Elune's Light puuttuu")
    cases["no-elunes-light"] = no_elune

    prepull = make()
    only_player(prepull["raid"])["feralCatDruid"]["options"]["prepullClearcasting"] = True
    cases["prepull-clearcasting"] = prepull

    source = (SOURCE / CAT_APL).read_text()
    marker = "  cast cat_form if not aura(cat_form).is_active"
    shift = ("  cancel_aura(cat_form) if aura(cat_form).is_active and spell(cat_form).is_ready"
             " and current_energy <= 15 and current_mana >= 1600 and not aura(clearcasting).is_active")
    apl = ROOT / "profiles/reentry.apl.siml"
    apl.write_text(source.replace(marker, shift + "\n" + marker))
    reentry = make()
    only_player(reentry["raid"])["rotation"] = parse_siml(apl)
    cases["manual-cat-reentry"] = reentry
    return cases


def confirm_mechanics(gears, builds):
    cases = mechanics(gears, builds)
    for name in ("control", "prepull-clearcasting"):
        case = cases[name]
        case["simOptions"].update(iterations=20000, randomSeed="50001")
    return {name: cases[name] for name in ("control", "prepull-clearcasting")}


def stat_cases(gears, builds):
    cases = {}
    for tier in TIERS:
        build = builds["shred-furor5"]
        cases[f"{tier}.control"] = research_request(gears[tier], build)
        for stat, (_, delta) in STAT_STEPS.items():
            for scale in (1, 2):
                req = research_request(gears[tier], build)
                bonus(req, stat, delta * scale)
                cases[f"{tier}.{stat}.{delta * scale}"] = req
    for facing in ("rear", "front"):
        build = builds["shred-furor5" if facing == "rear" else "claw-furor5"]
        for amount in (0, 40, 65, 85, 110, 150):
            req = research_request(gears["prebis"], build, facing)
            bonus(req, "expertise", amount)
            cases[f"cap.expertise.{facing}.{amount}"] = req
        for amount in (0, 40, 60, 80, 100):
            req = research_request(gears["prebis"], build, facing)
            bonus(req, "hit", amount)
            cases[f"cap.hit.{facing}.{amount}"] = req
    return cases


def crit_cases(gears, builds, confirm=False):
    cases = {}
    points = (0, 100, 200, 300, 450) if not confirm else (0, 200, 450)
    for facing in ("rear", "front"):
        names = ("shred-furor5", "claw-furor5", "shred-no-frenzy") if not confirm else ("shred-furor5", "claw-furor5")
        for build in names:
            for amount in points:
                req = research_request(gears["prebis"], builds[build], facing,
                                       iterations=20000 if confirm else 1000,
                                       seed=50001 if confirm else 101)
                bonus(req, "crit", amount)
                cases[f"{facing}.{build}.{amount}"] = req
    return cases


ROTATION_VARIANTS = {
    "adaptive": {},
    "bite-at-5": {"Bite minimum CP with Blood Frenzy": "5"},
    "rip-at-4": {"Preferred Rip CP": "4"},
    "shifting-ceiling-60": {"Shifting Power energy ceiling": "60"},
}


def rotation_request(gear, build, facing, crit, variant, confirm=False):
    request = research_request(gear, build, facing, iterations=20000 if confirm else 1000,
                               seed=50001 if confirm else 101)
    bonus(request, "crit", crit)
    variables = only_player(request["raid"])["rotation"]["valueVariables"]
    overrides = ROTATION_VARIANTS[variant]
    for variable in variables:
        if variable["name"] in overrides:
            variable["value"]["const"]["val"] = overrides[variable["name"]]
    return request


def rotation_cases(gears, builds, confirm=False):
    scenarios = [(facing, amount) for facing in ("rear", "front") for amount in (0, 200, 450)]
    cases = {}
    for facing, amount in scenarios:
        names = ROTATION_VARIANTS
        if confirm:
            dps = lambda name: load(ROOT / "results/rotation" / f"{facing}.{amount}.{name}/summary.json")["dps"]
            chosen = max(ROTATION_VARIANTS, key=dps)
            names = list(dict.fromkeys(["adaptive", chosen]))
        build = builds["shred-furor5" if facing == "rear" else "claw-furor5"]
        for name in names:
            cases[f"{facing}.{amount}.{name}"] = rotation_request(
                gears["prebis"], build, facing, amount, name, confirm)
    return cases


def rotation_boundary(gears, builds):
    return {f"front.{amount}.{name}": rotation_request(
                gears["prebis"], builds["claw-furor5"], "front", amount, name, confirm=True)
            for amount in (300, 375) for name in ("adaptive", "rip-at-4")}


def gear_candidates(gears):
    seed = gears["prebis"]
    candidates = {
        "upstream": seed, "method": gears["method"],
        "dungeon": gears["dungeon"],
        "no-pvp": replace(seed, {"main_hand": 18420, "finger1": 18500}, True),
        "av-quest": replace(seed, {"main_hand": 19106, "finger1": 18500}, True),
        "easy": replace(seed, {"head": 12587, "neck": 15411, "shoulder": 252556, "wrist": 270124,
                               "feet": 12553, "main_hand": 18420, "finger1": 18500, "trinket2": 22321}, True),
        "stormshroud": replace(seed, {"chest": 15056, "hands": 21278, "legs": 15057}, True),
        "devilsaur": replace(seed, {"hands": 15063, "legs": 15062}, True),
        "unenchanted": equipment(row.get("id", 0) for row in seed["items"]),
    }
    swaps = {
        "head": (8345, 12587, 18325), "neck": (15411, 22340), "shoulder": (252556, 15058),
        "chest": (15056, 15085), "wrist": (270124, 12966), "hands": (21278, 15063),
        "waist": (13252, 15088), "legs": (15057, 15062), "feet": (12553, 252479),
        "finger1": (18500, 17713), "finger2": (19514, 17713),
        "trinket2": (22321, 11815, 17774), "main_hand": (18420, 19106, 18717),
        "ranged": (272427, 22397),
    }
    for slot, ids in swaps.items():
        for item in ids:
            candidates[f"{slot}-{item}"] = replace(seed, {slot: item}, True)
    validate_gear(candidates)
    return candidates


def gear_cases(candidates, builds, confirm=False):
    return {f"{name}.{facing}": research_request(
                gear, builds["shred-furor5" if facing == "rear" else "claw-furor5"], facing,
                iterations=20000 if confirm else 1000, seed=50001 if confirm else 101)
            for name, gear in candidates.items() for facing in ("rear", "front")}


def gear_fixed_front(gears, builds):
    candidates = gear_candidates(gears)
    return {f"{name}.front": research_request(candidates[name], builds["shred-furor5"], "front",
                                             iterations=20000, seed=50001)
            for name in ("upstream", "no-pvp", "method", "easy")}


def gear_proc_cases(gears, builds):
    candidates = gear_candidates(gears)
    names = ("trinket2-22321", "trinket2-11815")
    return gear_cases({name: candidates[name] for name in names}, builds, confirm=True)


def undead_cases(gears, builds):
    candidates = gear_candidates(gears)
    names = ("upstream", "no-pvp")
    cases = gear_cases({name: candidates[name] for name in names}, builds)
    for request in cases.values():
        request["encounter"]["targets"][0]["mobType"] = "MobTypeUndead"
    return cases


def crossover(gears, builds):
    cat = builds["shred-furor5"]
    bear = "050022-5023030212310112501-055"
    validate_talents(bear, load(SOURCE / "ui/sim/talents/trees/druid.json"))
    bear_apl = parse_siml(SOURCE / BEAR_APL)
    cases = {}
    cat_gear = load(GEAR / "optimized.json") if (GEAR / "optimized.json").exists() else gears["prebis"]
    for talent_name, talents in (("cat", cat), ("bear", bear)):
        for gear_name, gear in (("cat", cat_gear), ("bear", gears["bear"])):
            dps = research_request(gear, talents, iterations=20000, seed=50001)
            cases[f"{talent_name}.{gear_name}.cat-dps"] = dps
            tank = research_request(gear, talents, "front", iterations=20000, seed=50001)
            tank["encounter"]["duration"] = 60
            tank["raid"]["tanks"] = [{"type": "Player", "index": 0}]
            target = tank["encounter"]["targets"][0]
            target.update(tankIndex=0, swingSpeed=2, minBaseDamage=2601, damageSpread=0.5,
                          parryHaste=True, canCrush=True)
            target["stats"][14] = 320
            player = only_player(tank["raid"])
            del player["feralCatDruid"]
            player["feralBearDruid"] = {"options": {}}
            player["rotation"] = bear_apl
            player["healingModel"] = {"hps": 800, "cadenceSeconds": 2, "burstWindow": 6}
            cases[f"{talent_name}.{gear_name}.bear-tank"] = tank
    return cases


def tank_screen(gears, builds, duration=60):
    cases = {name: request for name, request in crossover(gears, builds).items()
             if name.endswith(".bear-tank")}
    for request in cases.values():
        request["simOptions"].update(iterations=1000, randomSeed="101")
        request["encounter"]["duration"] = duration
    return cases


def optimization(output, gears, builds, lock):
    candidates = gear_candidates(gears)
    run_cases(output, gear_cases(candidates, builds), lock)
    def score(name):
        return sum(fraction * load(output / f"{name}.{facing}" / "summary.json")["dps"]
                   for facing, fraction in (("rear", 0.8), ("front", 0.2)))

    # Combine the best measured single swaps per slot, then test their interactions.
    slots = {}
    for name in candidates:
        slot, separator, item = name.rpartition("-")
        if separator and item.isdigit() and score(name) > score("upstream"):
            if slot not in slots or score(name) > score(slots[slot]):
                slots[slot] = name
    changes = {slot: int(name.rsplit("-", 1)[1]) for slot, name in slots.items()}
    for finger in ("finger1", "finger2"):
        if changes.get(finger) and changes.get(finger) == changes.get("finger1" if finger == "finger2" else "finger2"):
            changes.pop(finger)
    combo = replace(gears["prebis"], changes, True)
    combo_no_pvp = replace(combo, {"main_hand": 18420, "finger1": 18500}, True)
    av_ring = 18500 if combo["items"][SLOTS.index("finger2")].get("id") == 17713 else 17713
    combo_av = replace(combo, {"main_hand": 19106, "finger1": av_ring}, True)
    bundles = {"combined": combo, "combined-no-pvp": combo_no_pvp, "combined-av": combo_av}
    validate_gear(bundles)
    run_cases(output, gear_cases(bundles, builds), lock)
    candidates.update(bundles)
    best = sorted(candidates, key=score, reverse=True)[:3]
    selected = list(dict.fromkeys([*best, "upstream", "method", "no-pvp", "combined-no-pvp", "combined-av", "easy"]))
    for name in candidates:
        write(GEAR / f"candidate-{name}.json", candidates[name])
    check = output.with_name("gear-confirm")
    run_cases(check, gear_cases({name: candidates[name] for name in selected}, builds, confirm=True), lock)
    winner = max(selected, key=lambda n: sum(f * load(check / f"{n}.{p}" / "summary.json")["dps"]
                                             for p, f in (("rear", 0.8), ("front", 0.2))))
    write(GEAR / "optimized.json", candidates[winner])
    write(ROOT / "reports/gear-selection.json", {"winner_by_mean": winner, "confirmed": selected,
                                                 "screen_score": {name: score(name) for name in candidates}})

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("baseline", "baseline-confirm", "mechanics", "mechanics-confirm", "stats", "crit", "crit-confirm", "rotation", "rotation-confirm", "rotation-boundary", "gear", "gear-fixed-front", "gear-procs", "gear-undead", "crossover", "crossover-screen", "tank-30s"))
    args = parser.parse_args()
    lock = load(ROOT / "ENGINE_LOCK.json")
    verify_binary(CLI, lock)
    if load(ROOT / "results/gate1-validation/comparison.json")["status"] != "PASS":
        raise RuntimeError("Quality Gate 1 on kesken")
    gears, builds = source_gear(), cat_builds()
    validate_gear(gears)
    trees = load(SOURCE / "ui/sim/talents/trees/druid.json")
    for build in builds.values():
        validate_talents(build, trees)
    write(ROOT / "profiles/cat-talents.json", builds)
    for name, gear in gears.items():
        write(GEAR / f"{name}.json", gear)
    output = ROOT / "results" / args.stage
    if args.stage == "gear":
        optimization(output, gears, builds, lock)
        return
    stages = {"baseline": screen, "baseline-confirm": confirm_baseline, "mechanics": mechanics,
              "mechanics-confirm": confirm_mechanics, "stats": stat_cases, "crit": crit_cases, "crit-confirm": lambda g, b: crit_cases(g, b, True),
              "rotation": rotation_cases, "rotation-confirm": lambda g, b: rotation_cases(g, b, True),
              "rotation-boundary": rotation_boundary, "gear-fixed-front": gear_fixed_front, "gear-procs": gear_proc_cases, "gear-undead": undead_cases,
              "crossover": crossover,
              "crossover-screen": tank_screen, "tank-30s": lambda g, b: tank_screen(g, b, 30)}
    run_cases(output, stages[args.stage](gears, builds), lock)


if __name__ == "__main__":
    main()
