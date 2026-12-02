"""Bounded multi-start search over legal 51-point Cat builds."""
from collections import defaultdict
import csv
import random

from engine import GEAR, HERE, LOCK, ROOT, load, request, verify, write
from rotations import NAMES, apl, tuned
from talent_study import csv_rows, effect, resources, run_cases
from talents import BASE, DONORS, FILL, KEYS, TREE, multi_point_neighbors, swap_ladder

SHRED = TREE.by_key["shreddingAttacks"]
RECEIVERS = tuple(TREE.by_key[key] for key in KEYS)
UTILITY_TALENTS = {"mobility": ("feralSwiftness", "feralCharge"),
                   "offtank": ("thickHide", "naturalReaction", "feralInstinct", "lacerate"),
                   "sustain": ("naturalShapeshifter", "reflection")}


def utility(build, category):
    return sum(build[TREE.by_key[key]] for key in UTILITY_TALENTS[category])


def move_to(build, key, rank):
    index = TREE.by_key[key]
    candidate = TREE.changed(build, index, rank)
    candidate = TREE.prune(candidate)
    if candidate[index] != rank:
        raise ValueError(f"{key} cannot take rank {rank} in this seed")
    if sum(candidate) > 51:
        candidate = TREE.remove_to(candidate, 51, {index}, DONORS)
    return TREE.fill(candidate, {index}, FILL)


def starts():
    supplied = load(ROOT / "profiles/cat-talents.json")
    seeds = set(TREE.decode(value) for value in supplied.values())
    seeds.update(swap_ladder("shreddingAttacks"))
    for talent, rank in (("feralSwiftness", 2), ("thickHide", 3), ("naturalReaction", 3),
                         ("shiftingPower", 0), ("naturalShapeshifter", 3), ("naturesReach", 2)):
        seeds.add(move_to(BASE, talent, rank))
    return seeds


def best_builder_by_rank():
    data = load(HERE / "builder-screen-winners.json")
    return {(row["gear"], row["shred_rank"]): row["apl"] for row in data if row["facing"] == "rear"}


def estimate_point():
    ranking = HERE / "talent-rank-values.csv"
    points = {}
    if ranking.exists():
        with ranking.open(newline="") as file:
            for row in csv.DictReader(file):
                if row["gear"] not in ("prebis", "dungeon", "fresh"):
                    continue
                points[TREE.by_key[row["talent"]], int(row["rank_to"])] = float(row["delta_dps"])
    return points


def priority(old, new, weight):
    value = 0.0
    for i, (start, end) in enumerate(zip(old, new, strict=True)):
        if start < end:
            value += sum(weight.get((i, r), 0.0) for r in range(start + 1, end + 1))
        elif start > end:
            value -= sum(weight.get((i, r), 0.0) for r in range(end + 1, start + 1))
    return value


def search():
    builder = best_builder_by_rank()
    weights = estimate_point()
    labels = {}
    initial = starts()
    seen = set()
    rng = random.Random(211)
    history = []

    def screen(builds, stage):
        cases = {}
        batch = sorted(set(builds) - seen)
        for build in batch:
            if not TREE.legal(build, full=True):
                raise ValueError(TREE.encode(build))
            seen.add(build)
            name = builder["prebis", build[SHRED]]
            cases[build] = request(TREE.encode(build), apl=apl(name))
        if not cases:
            return
        cached = run_cases(cases)
        for build in batch:
            labels[build] = cached(build)["mean"]
        history.append(dict(stage=stage, simulations=len(batch), total=len(seen)))

    with (HERE / "talent-swap-values.csv").open(newline="") as file:
        by_gear = defaultdict(list)
        for row in csv.DictReader(file):
            by_gear[row["gear"]].append(row)
    for gear in ("fresh", "dungeon", "prebis"):
        candidates = sorted(by_gear[gear], key=lambda row: -float(row["candidate_dps"]))
        for build in list(dict.fromkeys(row["candidate_build"] for row in candidates))[:3]:
            initial.add(TREE.decode(build))
    screen(initial, "multi-start")
    for generation in range(2):
        incumbents = sorted(labels, key=lambda x: (-labels[x], x))[:5]
        if generation == 0:
            incumbents += [max(initial, key=lambda x: (utility(x, "offtank"), x)),
                           max(initial, key=lambda x: (utility(x, "mobility"), x))]
        next_builds = set()
        for parent in sorted(set(incumbents)):
            swaps = sorted(set(TREE.swaps(parent, RECEIVERS, DONORS)) - seen)
            high = sorted(swaps, key=lambda x: (-priority(parent, x, weights), x))[:10]
            remaining = sorted(set(swaps) - set(high))
            sampled = rng.sample(remaining, min(5, len(remaining)))
            next_builds.update(high + sampled + multi_point_neighbors(parent, 5, rng.randrange(1 << 30)))
        screen(next_builds, f"generation-{generation+1}")

    selected = set(sorted(labels, key=lambda x: (-labels[x], x))[:7])
    selected.add(BASE)
    for category in UTILITY_TALENTS:
        viable = [x for x in labels if utility(x, category) >= 2]
        if viable:
            selected.add(max(viable, key=lambda x: (labels[x], utility(x, category), x)))
    for rank in range(4):
        options = [x for x in labels if x[SHRED] == rank]
        if options:
            selected.add(max(options, key=lambda x: (labels[x], x)))
    write(HERE / "search-audit.json", dict(seed=211, history=history, fully_allocated=len(labels),
                                          evaluated=[dict(build=TREE.encode(b), dps=v) for b, v in
                                                     sorted(labels.items(), key=lambda row: -row[1])],
                                          shortlist=[TREE.encode(x) for x in sorted(selected)]))
    return selected


def optimize():
    selected = search()
    builder = best_builder_by_rank()
    trials = {}
    for gear in GEAR:
        for build in selected:
            recommended = builder[gear, build[SHRED]]
            for rotation in sorted({recommended, "adaptive"}):
                for tuning in ("default", "cycle", "pool") if gear == "prebis" else ("default",):
                    trials[gear, build, rotation, tuning] = request(TREE.encode(build), gear, apl=tuned(rotation, tuning))
    screened = run_cases(trials)
    refinements = {}
    for gear in GEAR:
        scores = {build: max(screened(label)["mean"] for label in trials
                             if label[0] == gear and label[1] == build) for build in selected}
        leading = sorted(selected, key=lambda x: (-scores[x], x))[:2]
        for build in leading:
            for rotation in NAMES:
                label = (gear, build, rotation, "default")
                if label not in trials:
                    refinements[label] = request(TREE.encode(build), gear, apl=apl(rotation))
    refined = run_cases(refinements) if refinements else screened
    cached = lambda label: refined(label) if label in refinements else screened(label)
    trials.update(refinements)
    shortlist = defaultdict(list)
    for gear in GEAR:
        by_build = {}
        for label in trials:
            if label[0] != gear:
                continue
            b = label[1]
            if b not in by_build or cached(label)["mean"] > cached(by_build[b])["mean"]:
                by_build[b] = label
        leaders = sorted(by_build.values(), key=lambda key: (-cached(key)["mean"], key))
        finalists = set(leaders[:2])
        finalists.add((gear, BASE, "adaptive", "default"))
        if gear == "prebis":
            for category in UTILITY_TALENTS:
                choice = next((label for label in leaders if utility(label[1], category) >= 2), None)
                if choice:
                    finalists.add(choice)
        shortlist[gear] = sorted(finalists)
    confirmation = {label: request(TREE.encode(label[1]), gear, apl=tuned(label[2], label[3]), iterations=20000)
                    for gear, labels in shortlist.items() for label in labels}
    verified = run_cases(confirmation)
    rows, output = [], {}
    for gear, labels in shortlist.items():
        control = verified((gear, BASE, "adaptive", "default"))
        winner = max(labels, key=lambda label: verified(label)["mean"])
        highest = verified(winner)
        results = []
        for label in sorted(labels, key=lambda label: -verified(label)["mean"]):
            current = verified(label)
            _, build, rotation, tuning = label
            vs_control = effect(control, current)
            vs_winner = effect(highest, current)
            tags = {category: utility(build, category) for category in UTILITY_TALENTS}
            significant = vs_winner["delta_dps"] < -vs_winner["ci95_halfwidth_dps"]
            data = dict(gear=gear, apl=rotation, tuning=tuning, shred_rank=build[SHRED],
                        is_highest_observed=label == winner, tied_with_highest=not significant,
                        near_within_one_percent=vs_winner["delta_pct"] >= -1,
                        relative_to_highest_dps=vs_winner["delta_dps"],
                        relative_to_highest_ci95_halfwidth=vs_winner["ci95_halfwidth_dps"],
                        **tags, **vs_control, **resources(current))
            rows.append(data)
            results.append({**data, "ranks": {talent.key: rank for talent, rank in zip(TREE.talents, build) if rank},
                            "rotation": current["request"]["raid"]["parties"][0]["players"][0]["rotation"]})
        output[gear] = results
    csv_rows("build-ranking.csv", rows)
    write(HERE / "optimized-builds.json", dict(schema_version=1, engine_commit=LOCK["engine_commit"],
                                                scope="bounded multi-start search, raid 180s rear",
                                                confirmed_builds=output))


if __name__ == "__main__":
    verify()
    if load(HERE / "patch/gate.json")["status"] != "pass":
        raise RuntimeError("Patch Gate incomplete")
    optimize()
