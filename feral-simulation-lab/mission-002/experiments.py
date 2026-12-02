"""Builder, stat, encounter and controlled interaction experiments."""
import argparse
from collections import defaultdict

from engine import GEAR, HERE, LOCK, load, paired, request, verify, write
from rotations import NAMES, apl, multidot, scheduled_movement, tuned
from talent_study import build_str, csv_rows, effect, resources, run_cases
from talents import BASE, TREE, marginal_ladder, swap_ladder


def builders():
    cases = {}
    ladder = swap_ladder("shreddingAttacks")
    for gear in GEAR:
        facings = ("rear", "front") if gear == "prebis" else ("rear",)
        for facing in facings:
            for rank, build in enumerate(ladder):
                for rotation in NAMES:
                    cases[gear, facing, rank, rotation] = request(TREE.encode(build), gear, facing=facing,
                                                                  apl=apl(rotation))
    cached = run_cases(cases)
    csv_rows("builder-ranking.csv", [
        dict(gear=gear, facing=facing, shred_rank=rank, apl=rotation,
             **effect(cached((gear, facing, rank, "adaptive")), cached(label)), **resources(cached(label)))
        for label in cases for gear, facing, rank, rotation in [label]])
    groups = defaultdict(list)
    for label in cases:
        groups[label[:3]].append((cached(label)["mean"], label[3]))
    finalists = {}
    for (gear, facing, rank), candidates in groups.items():
        winner = max(candidates)[1]
        finalists[gear, facing, rank] = winner
    write(HERE / "builder-screen-winners.json", [
        dict(gear=gear, facing=facing, shred_rank=rank, apl=name)
        for (gear, facing, rank), name in finalists.items()])
    return finalists


def builder_confirm():
    results = load(HERE / "builder-screen-winners.json")
    ladder = swap_ladder("shreddingAttacks")
    configurations = {}
    for row in results:
        gear, facing, rank, name = (row[k] for k in ("gear", "facing", "shred_rank", "apl"))
        if gear == "prebis":
            for variant in ("default", "cycle", "pool"):
                configurations[gear, facing, rank, name, variant] = request(
                    TREE.encode(ladder[rank]), gear, facing=facing, apl=tuned(name, variant))
    cached = run_cases(configurations)
    winners = {}
    for label in configurations:
        key = label[:3]
        if key not in winners or cached(label)["mean"] > cached(winners[key])["mean"]:
            winners[key] = label
    confirm = {}
    for label in winners.values():
        gear, facing, rank, name, variant = label
        confirm[label] = request(TREE.encode(ladder[rank]), gear, facing=facing, apl=tuned(name, variant), iterations=20000)
    cached = run_cases(confirm)
    csv_rows("builder-confirmation.csv", [
        dict(gear=gear, facing=facing, shred_rank=rank, apl=name, tuning=variant,
             **effect(cached(winners[gear, facing, 3]), cached(label)), **resources(cached(label)))
        for label in confirm for gear, facing, rank, name, variant in [label]])


def gear_scaling():
    cases = {}
    stats = {"agility": 20, "strength": 20, "crit": 56, "hit": 30, "expertise": 40,
             "haste": 40, "weapon-dps": 5}
    low, *_, high = swap_ladder("shreddingAttacks")
    builds = {"rank0": TREE.encode(low), "rank3": TREE.encode(high)}
    perturbations = [(stat, amount) for stat, amount in stats.items()]
    perturbations += [("crit", value) for value in (112, 224, 336)]
    selectors = {(row["gear"], row["shred_rank"]): row["apl"]
                 for row in load(HERE / "builder-screen-winners.json") if row["facing"] == "rear"}
    for gear in GEAR:
        for name, build in builds.items():
            rotation = apl(selectors[gear, int(name[-1])])
            cases[gear, name, "control", 0] = request(build, gear, apl=rotation)
            for stat, amount in perturbations:
                cases[gear, name, stat, amount] = request(build, gear, apl=rotation, stats=((stat, amount),))
    cached = run_cases(cases)
    rows = []
    for gear in GEAR:
        for stat, amount in perturbations:
            a = cached((gear, "rank0", "control", 0))
            b = cached((gear, "rank3", "control", 0))
            c = cached((gear, "rank0", stat, amount))
            d = cached((gear, "rank3", stat, amount))
            differential, ci = paired([(1, d), (-1, b), (-1, c), (1, a)])
            for build, low_run, high_run in (("rank0", a, c), ("rank3", b, d)):
                rows.append(dict(gear=gear, stat=stat, stat_added=amount, build_class=build,
                                 interaction_dps=differential, interaction_ci95_halfwidth=ci,
                                 **effect(low_run, high_run), **resources(high_run)))
            rows[-1]["talent_advantage_after_dps"], rows[-1]["talent_advantage_ci95_halfwidth"] = paired([(1, d), (-1, c)])
            rows[-1]["talent_advantage_before_dps"], rows[-1]["talent_advantage_before_ci95_halfwidth"] = paired([(1, b), (-1, a)])
    csv_rows("talent-gear-scaling.csv", rows)


def pairing_builds(keys):
    ids = tuple(TREE.by_key[key] for key in keys)
    zero = marginal_ladder(keys[0])[0][0] if keys else BASE
    for idx in ids:
        zero = TREE.changed(zero, idx, 0)
    zero = TREE.prune(zero)
    for idx in ids:
        talent = TREE.talents[idx]
        if talent.prerequisite is not None:
            prereq = talent.prerequisite
            zero = TREE.changed(zero, prereq, TREE.talents[prereq].max_rank)
        lower = set(TREE.lower[idx])
        deficit = max(0, 5 * talent.row - sum(zero[j] for j in lower))
        if deficit:
            zero = TREE.remove_to(zero, 51 - deficit, lower | set(ids), tuple(range(len(zero))))
            zero = TREE.fill(zero, set(range(len(zero))) - lower | set(ids), tuple(range(len(zero))),
                             sum(zero) + deficit)
    ranks = sum(TREE.talents[i].max_rank for i in ids)
    while sum(zero) + ranks > 51:
        candidates = TREE.donors(zero, set(ids), tuple(range(len(zero))))
        zero = next((value for _, value in candidates if all(TREE.unlocked(value, i) for i in ids)), None)
        if zero is None:
            raise ValueError(f"No controlled synergy context {keys}")

    def condition(levels):
        build = zero
        for idx, enabled in zip(ids, levels, strict=True):
            if enabled:
                build = TREE.changed(build, idx, TREE.talents[idx].max_rank)
        if not TREE.legal(build):
            raise ValueError(f"Bad synergy build: {keys} {levels} {TREE.encode(build)}")
        return TREE.encode(build)

    return condition


FACTORS = {
    "shreddingAttacks×bloodFrenzy": (("shreddingAttacks", "bloodFrenzy"), None, None),
    "bloodFrenzy×crit": (("bloodFrenzy",), None, ("crit", 112)),
    "furor×shiftingPower": (("furor", "shiftingPower"), None, None),
    "predatoryDiscipline×ferociousBite": (("predatoryDiscipline",), None, "bite"),
    "rendAndTear×bleedUptime": (("rendAndTear",), None, "external-bleed"),
    "naturesReach×hit": (("naturesReach",), None, ("hit", 40)),
    "naturalist×weaponDps": (("naturalist",), None, ("weapon-dps", 10)),
    "heartOfTheWild×strength": (("heartOfTheWild",), None, ("strength", 40)),
    "crit×nightElfRacial": ((), ("crit", 112), "elune"),
}


def synergies(confirm=False):
    selected = ("shreddingAttacks×bloodFrenzy", "bloodFrenzy×crit") if confirm else tuple(FACTORS)
    gears = ("prebis",) if confirm else ("fresh", "prebis")
    cases = {}
    for name in selected:
        keys, first, second = FACTORS[name]
        talent_build = pairing_builds(keys)
        for gear in gears:
            for x in (0, 1):
                for y in (0, 1):
                    levels = (x, y) if len(keys) == 2 else ((x,) if len(keys) == 1 else ())
                    stats = [factor for active, factor in ((x, first), (y, second))
                             if active and isinstance(factor, tuple)]
                    rotation = apl(elune=bool(y) if second == "elune" else True,
                                   bleeds=second != "external-bleed", bite=bool(y) if second == "bite" else True)
                    cases[name, gear, x, y] = request(talent_build(levels), gear, apl=rotation, stats=stats,
                                                      assume_bleed=bool(y) and second == "external-bleed",
                                                      iterations=20000 if confirm else 1000)
    cached = run_cases(cases)
    rows = []
    for name in selected:
        for gear in gears:
            a, b, c, d = (cached((name, gear, x, y)) for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)))
            interaction, ci = paired([(1, d), (-1, b), (-1, c), (1, a)])
            first, first_ci = paired([(1, b), (-1, a)])
            second, second_ci = paired([(1, c), (-1, a)])
            rows.append(dict(synergy=name, gear=gear, baseline_dps=a["mean"], baseline_build=build_str(a),
                             rank_x_build=build_str(b), rank_y_build=build_str(c), combined_build=build_str(d),
                             effect_x_dps=first, effect_x_ci95_halfwidth=first_ci,
                             effect_y_dps=second, effect_y_ci95_halfwidth=second_ci,
                             interaction_dps=interaction, interaction_ci95_halfwidth=ci,
                             interaction_pct=100 * interaction / a["mean"], joint_delta_dps=d["mean"] - a["mean"],
                             x0_y0_run=a["id"], x1_y0_run=b["id"], x0_y1_run=c["id"], x1_y1_run=d["id"],
                             iterations=a["iterations"], seed=a["seed"], engine_commit=LOCK["engine_commit"]))
    csv_rows("talent-synergies-confirmed.csv" if confirm else "talent-synergies.csv", rows)



def encounters():
    cases = {}
    ladder = swap_ladder("shreddingAttacks")
    builds = {"shred0": (TREE.encode(ladder[0]), "clearcast-shred"),
              "shred2": (TREE.encode(ladder[2]), "adaptive"),
              "shred3": (TREE.encode(BASE), "adaptive")}
    for duration in (30, 60, 180, 300):
        for buffs in ("solo", "dungeon", "raid"):
            for facing in ("rear", "front"):
                for key, (build, rotation) in builds.items():
                    cases["regular", duration, buffs, facing, key] = request(
                        build, duration=duration, facing=facing, buffs=buffs, apl=apl(rotation))
    for duration in (60, 180):
        for key, (build, rotation) in builds.items():
            cases["multidot", duration, "raid", "rear", key] = request(
                build, duration=duration, targets=3, apl=multidot(apl(rotation)))
            cases["movement", duration, "raid", "rear", key] = request(
                build, duration=duration, apl=scheduled_movement(apl(rotation), tuple(range(20, duration-5, 30))))
    cached = run_cases(cases)
    rows = []
    for label in cases:
        mode, duration, buffs, facing, build = label
        current = cached(label)
        baseline = cached((mode, duration, buffs, facing, "shred3"))
        control = cached(("regular", duration, buffs, facing, build))
        shift, shift_ci = paired([(1, current), (-1, control)])
        rows.append(dict(gear="prebis", mode=mode, duration=duration, buffs=buffs, facing=facing,
                         build_label=build, sensitivity_delta_dps=shift, sensitivity_ci95_halfwidth=shift_ci,
                         **effect(baseline, current), **resources(current)))
    csv_rows("encounter-sensitivity.csv", rows)


def encounter_talents():
    cases = {}
    choices = ("shreddingAttacks", "bloodFrenzy", "furor", "shiftingPower", "rendAndTear",
               "genesis", "naturesReach", "feralSwiftness")
    axes = [("regular", length, "raid", "rear") for length in (30, 60, 180, 300)]
    axes += [("regular", 180, "solo", "rear"), ("regular", 180, "dungeon", "rear"),
             ("regular", 180, "raid", "front"), ("movement", 180, "raid", "rear"),
             ("multidot", 180, "raid", "rear")]
    for key in choices:
        levels, _ = marginal_ladder(key)
        for mode, duration, buffs, facing in axes:
            rotation = apl()
            if mode == "movement":
                rotation = scheduled_movement(rotation, tuple(range(20, duration-5, 30)))
            if mode == "multidot":
                rotation = multidot(rotation)
            for label, build in (("low", levels[0]), ("high", levels[-1])):
                cases[key, mode, duration, buffs, facing, label] = request(
                    TREE.encode(build), duration=duration, facing=facing, buffs=buffs, apl=rotation,
                    targets=3 if mode == "multidot" else 1)
    cached = run_cases(cases)
    results = []
    for key, mode, duration, buffs, facing, label in cases:
        if label == "high":
            right = cached((key, mode, duration, buffs, facing, label))
            left = cached((key, mode, duration, buffs, facing, "low"))
            results.append(dict(gear="prebis", talent=key, mode=mode, duration=duration, buffs=buffs, facing=facing,
                                points_added=TREE.talents[TREE.by_key[key]].max_rank,
                                **effect(left, right), **resources(right)))
    csv_rows("encounter-talent-sensitivity.csv", results)


def confirm_mobility():
    alternative = TREE.changed(BASE, TREE.by_key["furor"], BASE[TREE.by_key["furor"]]-2)
    alternative = TREE.changed(alternative, TREE.by_key["feralSwiftness"], 2)
    if not TREE.legal(alternative, full=True):
        raise ValueError("Invalid Furor-to-Swiftness swap")
    cases = {}
    for mode in ("regular", "movement"):
        rotation = apl()
        if mode == "movement":
            rotation = scheduled_movement(rotation, (20, 50, 80, 110, 140, 170))
        for name, build in (("reference", BASE), ("swiftness", alternative)):
            cases[mode, name] = request(TREE.encode(build), iterations=20000, apl=rotation)
    cached = run_cases(cases)
    csv_rows("utility-confirmation.csv", [
        dict(gear="prebis", mode=mode, donor="Furor 5 → 3", recipient="Feral Swiftness 0 → 2",
             **effect(cached((mode, "reference")), cached((mode, "swiftness"))),
             **resources(cached((mode, "swiftness")))) for mode in ("regular", "movement")])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    stages = {"builders": builders, "builder-confirm": builder_confirm, "scaling": gear_scaling,
              "synergies": synergies, "synergy-confirm": lambda: synergies(True), "encounters": encounters, "encounter-talents": encounter_talents, "utility-confirm": confirm_mobility}
    parser.add_argument("stage", choices=stages)
    args = parser.parse_args()
    verify()
    if load(HERE / "patch/gate.json")["status"] != "pass":
        raise RuntimeError("Patch Gate incomplete")
    stages[args.stage]()


if __name__ == "__main__":
    main()
