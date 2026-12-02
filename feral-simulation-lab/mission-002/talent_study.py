"""Reproducible Dynamic Talent Value Engine experiment stages."""
import argparse
import csv
import json

from engine import GEAR, HERE, LOCK, ROOT, compact, evaluate, load, only_player, paired, read_cache, request, verify
from talents import BASE, KEYS, PRIMARY, TREE, marginal_ladder, swap_ladder, write_catalog


def csv_rows(name, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with (HERE / name).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_cases(cases):
    for name, run in cases.items():
        build = TREE.decode(only_player(run["raid"])["talentsString"])
        if not TREE.legal(build):
            raise ValueError(f"{name}: illegal talent build")
    result = evaluate(cases)
    return lambda label: read_cache(result[label])


def build_str(run):
    return only_player(run["request"]["raid"])["talentsString"]


def effect(left, right):
    delta, ci = paired([(1, right), (-1, left)])
    base = left["mean"]
    return dict(reference_build=build_str(left), candidate_build=build_str(right), reference_dps=base,
                candidate_dps=right["mean"], delta_dps=delta, ci95_halfwidth_dps=ci,
                delta_pct=100 * delta / base, ci95_halfwidth_pct=100 * ci / base,
                qualified=abs(delta) > ci, iterations=right["iterations"], seed=right["seed"],
                reference_run=left["id"], candidate_run=right["id"], engine_commit=right["engine_commit"])


def resources(run):
    unit = run["resources"]
    energy = unit.get("ResourceTypeEnergy", {})
    combo = unit.get("ResourceTypeComboPoints", {})
    return dict(energy_waste=energy.get("wasted", 0), combo_point_waste=combo.get("wasted", 0),
                energy_used=energy.get("spent", 0), combo_points_gained=combo.get("gained", 0),
                oom_seconds=run["oom_seconds"])


def rank_experiments():
    write_catalog()
    jobs = {"marginal": [], "swap": []}
    buckets = []
    for key in KEYS:
        isolated, bundled = marginal_ladder(key)
        buckets.append((key, "marginal", isolated, bundled))
        buckets.append((key, "swap", swap_ladder(key), {}))
    for gear in GEAR:
        stage_jobs = {"marginal": [], "swap": []}
        stage_cases = {}
        for key, kind, ladder, bundled in buckets:
            labels = []
            for rank, build in enumerate(ladder):
                label = (gear, kind, key, rank)
                if kind == "swap" and not TREE.legal(build, full=True):
                    raise AssertionError(label)
                stage_cases[label] = request(TREE.encode(build), gear)
                labels.append(label)
            stage_jobs[kind].extend((left, right, bundled) for left, right in zip(labels, labels[1:]))
        cached = run_cases(stage_cases)
        for kind, pairs in stage_jobs.items():
            for left, right, bundled in pairs:
                _, _, key, rank = right
                a, b = cached(left), cached(right)
                changes = TREE.describe_changes(TREE.decode(build_str(a)), TREE.decode(build_str(b)))
                row = dict(talent=key, name=TREE.talents[TREE.by_key[key]].name, gear=gear,
                           rank_from=rank - 1, rank_to=rank, dps_per_added_talent_point=b["mean"]-a["mean"],
                           allocated_points_from=sum(TREE.decode(build_str(a))), allocated_points_to=sum(TREE.decode(build_str(b))),
                           changes=json.dumps(changes, sort_keys=True),
                           removal_bundle_if_no_tier_repair=json.dumps(bundled, sort_keys=True),
                           **effect(a, b), **resources(b))
                jobs[kind].append(row)
        csv_rows("talent-rank-values.csv", jobs["marginal"])
        csv_rows("talent-swap-values.csv", jobs["swap"])

    comparison_cases = {}
    bundle_jobs = []
    for key in PRIMARY:
        idx = TREE.by_key[key]
        if not BASE[idx]:
            continue
        pruned = TREE.prune(TREE.changed(BASE, idx, 0))
        changes = TREE.describe_changes(BASE, pruned)
        if len(changes) <= 1:
            continue
        for gear in GEAR:
            comparison_cases[gear, "base"] = request(TREE.encode(BASE), gear)
            comparison_cases[gear, key] = request(TREE.encode(pruned), gear)
            bundle_jobs.append((gear, key, changes))
    if comparison_cases:
        cached = run_cases(comparison_cases)
        csv_rows("talent-dependency-bundles.csv", [
            dict(gear=gear, talent=key, removed_points=-sum(changes.values()), changes=json.dumps(changes),
                 **effect(cached((gear, "base")), cached((gear, key)))) for gear, key, changes in bundle_jobs])


def baseline_comparison():
    archive = ROOT / "results"
    old = {"fresh": archive / "baseline/fresh.shred-furor5.rear",
           "dungeon": archive / "baseline/dungeon.shred-furor5.rear",
           "easy": archive / "gear/easy.rear",
           "no-pvp": archive / "gear/no-pvp.rear",
           "prebis": archive / "baseline/prebis.shred-furor5.rear",
           "prebis-confirm": archive / "baseline-confirm/prebis.shred-furor5.rear"}
    cases = {gear: load(path / "request.json") for gear, path in old.items()}
    new = run_cases(cases)
    csv_rows("patch/baseline-comparison.csv", [
        dict(gear=gear, old_engine=LOCK["prior_engine"],
             **effect(compact(load(path / "result.json"), cases[gear], "mission-001/" + str(path.relative_to(archive))),
                      new(gear))) for gear, path in old.items()])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("baseline", "ranks"))
    args = parser.parse_args()
    verify()
    if load(HERE / "patch/gate.json")["status"] != "pass":
        raise RuntimeError("Patch Gate is incomplete")
    {"baseline": baseline_comparison, "ranks": rank_experiments}[args.stage]()


if __name__ == "__main__":
    main()
