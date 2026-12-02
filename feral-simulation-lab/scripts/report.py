#!/usr/bin/env python3
"""Laske tulostaulukot tallennetuista raid-simulaatioista."""
from functools import lru_cache
import csv
import math
from statistics import mean, stdev

from lab import ROOT, load, only_player, write
from study import STAT_STEPS, TIERS, SLOTS, catalog

RESULTS = ROOT / "results"
REPORTS = ROOT / "reports"
SPELLS = {"shred": 9830, "claw": 9850, "rake": 9904, "rip": 9896,
          "ferocious_bite": 22829, "shifting_power": 1322605, "cat_form": 768,
          "elunes_light": 1259799}
TABLES = {
    "baseline-screen": "baseline", "baseline-final": "baseline-confirm",
    "mechanics": "mechanics", "mechanics-confirm": "mechanics-confirm", "crit-sweep": "crit", "crit-confirm": "crit-confirm",
    "gear-screen": "gear", "gear-confirm": "gear-confirm", "bear-cat": "crossover",
    "bear-cat-screen": "crossover-screen", "tank-30s": "tank-30s", "gear-fixed-front": "gear-fixed-front",
    "gear-procs": "gear-procs", "gear-undead": "gear-undead",
    "rotation-screen": "rotation", "rotation-confirm": "rotation-confirm",
    "rotation-boundary": "rotation-boundary",
}


def table(name, rows):
    if not rows:
        return
    write(REPORTS / f"{name}.json", rows)
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with (REPORTS / f"{name}.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


@lru_cache(maxsize=24)
def load_run(stage, run_id):
    path = RESULTS / stage / run_id
    report = load(path / "summary.json")
    unit = only_player(load(path / "result.json")["raidMetrics"])
    return report, unit


def paired(runs):
    """Use the fixed three-way split's ordered seed sequence."""
    reference = None
    samples = []
    for weight, (stage, run_id) in runs:
        summary, unit = load_run(stage, run_id)
        options = summary["request"]["simOptions"]
        signature = (summary["engine_commit"], summary["seed"], summary["iterations"],
                     options.get("isTest"), options.get("useLabeledRands"))
        if reference is None:
            reference = signature
        if signature != reference or not options.get("isTest"):
            raise ValueError(f"Otokset eivät käytä samaa seed-jakoa ({run_id})")
        samples.append([weight * x for x in unit["dps"]["allValues"]])
    values = [math.fsum(iteration) for iteration in zip(*samples, strict=True)]
    return mean(values), 1.96 * stdev(values) / math.sqrt(len(values))


def count_spell(unit, spell, field):
    return sum(target[field] for action in unit["actions"] if action["id"].get("spellId") == spell
               for target in action["targets"])


def measurements(stage, run_id):
    summary, unit = load_run(stage, run_id)
    n = summary["iterations"]
    result = {k: summary[k] for k in ("run_id", "engine_commit", "game_build", "iterations",
                                     "seed", "dps", "dps_stdev", "dps_ci95_halfwidth",
                                     "tps", "dtps", "tmi", "chance_of_death")}
    for label, spell in SPELLS.items():
        result[f"{label}_casts"] = count_spell(unit, spell, "casts") / n
    result["dtps_ci95_halfwidth"] = 1.96 * unit["dtps"]["stdev"] / math.sqrt(n)
    death = unit["chanceOfDeath"]
    z = 1.96
    center = (death + z * z / (2 * n)) / (1 + z * z / n)
    radius = z * math.sqrt(death * (1 - death) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    result["death_probability_ci95_low"] = max(0, center - radius)
    result["death_probability_ci95_high"] = min(1, center + radius)
    result["clearcasting_procs"] = sum(a["procsAvg"] for a in unit["auras"] if a["id"].get("spellId") == 16870)
    for result_key, resource, metric_key in (
        ("energy_spent", "Energy", "spent"), ("energy_wasted", "Energy", "wasted"),
        ("combo_points_gained", "ComboPoints", "gained"), ("combo_points_wasted", "ComboPoints", "wasted")):
        result[result_key] = summary["resources_per_iteration"].get("ResourceType" + resource, {}).get(metric_key, 0)
    procs = [r for r in unit["resources"] if r["id"].get("spellId") == 16958 and r["type"] == "ResourceTypeComboPoints"]
    result["frenzy_combo_points_gained"] = sum(r["actualGain"] for r in procs) / n
    for field in ("misses", "crits", "dodges", "parries", "hits", "blocks", "glances"):
        result[field] = sum(t[field] for a in unit["actions"] if a["isMelee"] for t in a["targets"]) / n
    result_path = RESULTS / stage / run_id
    result["artifacts"] = str(result_path.relative_to(ROOT))
    return result


def exists(stage, run_id):
    return (RESULTS / stage / run_id / "summary.json").exists()


def observations():
    for table_name, stage in TABLES.items():
        rows = [measurements(stage, path.parent.name) for path in sorted((RESULTS / stage).glob("*/summary.json"))]
        if stage in ("mechanics", "mechanics-confirm"):
            for row in rows:
                row["delta_dps"], row["delta_ci95_halfwidth"] = paired([
                    (1, (stage, row["run_id"])), (-1, (stage, "control"))])
        if stage == "gear-procs":
            for row in rows:
                facing = row["run_id"].rsplit(".", 1)[1]
                row["delta_dps"], row["delta_ci95_halfwidth"] = paired([
                    (1, (stage, row["run_id"])), (-1, ("gear-confirm", f"upstream.{facing}"))])
        if stage in ("rotation", "rotation-confirm", "rotation-boundary"):
            for row in rows:
                baseline = row["run_id"].rsplit(".", 1)[0] + ".adaptive"
                if exists(stage, baseline):
                    row["delta_dps"], row["delta_ci95_halfwidth"] = paired([
                        (1, (stage, row["run_id"])), (-1, (stage, baseline))])
        table(table_name, rows)


def build_comparisons():
    rows = []
    layouts = (("baseline", "rear", "shred-furor5", ("shred", "claw-furor5", "shred-no-frenzy")),
               ("baseline", "front", "claw-furor5", ("shred", "shred-furor5", "shred-no-frenzy")),
               ("baseline-confirm", "rear", "shred-furor5", ("shred",)))
    for stage, facing, build, alternatives in layouts:
        for tier in TIERS:
            left = f"{tier}.{build}.{facing}"
            for alt in alternatives:
                right = f"{tier}.{alt}.{facing}"
                if not all(exists(stage, run_id) for run_id in (left, right)):
                    continue
                delta, ci = paired([(1, (stage, left)), (-1, (stage, right))])
                rows.append({"stage": stage, "gear": tier, "facing": facing, "build": build,
                             "baseline": alt, "delta_dps": delta, "delta_ci95_halfwidth": ci})
    table("build-effects", rows)


def crit_comparisons():
    rows = []
    for stage, ratings in (("crit", (0, 100, 200, 300, 450)), ("crit-confirm", (0, 200, 450))):
        for rating in ratings:
            ids = {facing: [f"{facing}.{build}.{rating}" for build in ("shred-furor5", "claw-furor5")]
                   for facing in ("rear", "front")}
            if not all(exists(stage, name) for names in ids.values() for name in names):
                continue
            rear, rear_ci = paired([(1, (stage, ids["rear"][0])), (-1, (stage, ids["rear"][1]))])
            front, front_ci = paired([(1, (stage, ids["front"][0])), (-1, (stage, ids["front"][1]))])
            threshold = -front / (rear - front) if rear > 0 and front < 0 else None
            rows.append({"stage": stage, "added_crit_rating": rating, "shred_minus_claw_rear": rear,
                         "rear_ci95_halfwidth": rear_ci, "shred_minus_claw_front": front,
                         "front_ci95_halfwidth": front_ci, "break_even_rear_fraction": threshold})
    table("crit-build-effects", rows)


def stat_weights():
    rows = []
    for tier in TIERS:
        for stat, (_, delta) in STAT_STEPS.items():
            first = (1, ("stats", f"{tier}.{stat}.{delta}"))
            second = (1, ("stats", f"{tier}.{stat}.{delta * 2}"))
            control = (-1, ("stats", f"{tier}.control"))
            if not all(exists(*spec) for _, spec in (first, second, control)):
                continue
            near, near_ci = paired([first, control])
            far, far_ci = paired([second, (-1, first[1])])
            curve, curve_ci = paired([second, (-2, first[1]), (1, control[1])])
            rows.append({"gear": tier, "stat": stat, "step": delta, "near_dps_per_point": near / delta,
                         "near_ci95_halfwidth": near_ci / delta, "next_dps_per_point": far / delta,
                         "next_ci95_halfwidth": far_ci / delta,
                         "change_in_slope_dps_per_point": curve / delta,
                         "change_in_slope_ci95_halfwidth": curve_ci / delta})
    table("stat-weights", rows)


def caps():
    rows = []
    for stat, values in (("hit", (0, 40, 60, 80, 100)), ("expertise", (0, 40, 65, 85, 110, 150))):
        for facing in ("rear", "front"):
            previous = None
            for value in values:
                name = f"cap.{stat}.{facing}.{value}"
                if not exists("stats", name):
                    continue
                row = {"stat": stat, "facing": facing, "added_rating": value, **measurements("stats", name)}
                if previous:
                    row["delta_dps"], row["delta_ci95_halfwidth"] = paired(
                        [(1, ("stats", name)), (-1, ("stats", previous))])
                rows.append(row)
                previous = name
    table("cap-sweep", rows)


def gear_analysis():
    file = REPORTS / "gear-selection.json"
    if not file.exists():
        return
    selection = load(file)
    winner = selection["winner_by_mean"]
    stage = "gear-confirm"
    db = catalog()
    rows, items = [], []
    effort_overrides = {19323: ("AV Exalted", 5), 19325: ("AV Exalted", 5),
                        19514: ("WSG Honored", 3), 19106: ("AV quest", 2),
                        272396: ("Tarnished Undermine Reals", 3), 272427: ("Tarnished Undermine Reals", 3),
                        226792: ("T0.5 quest chain", 5), 226790: ("T0.5 quest chain", 5),
                        226788: ("T0.5 quest chain", 2), 226794: ("T0.5 quest chain", 5)}
    for name in selection["confirmed"]:
        rear, front = (load_run(stage, f"{name}.{facing}")[0] for facing in ("rear", "front"))
        observed = 0.8 * rear["dps"] + 0.2 * front["dps"]
        delta, ci = paired([(0.8, (stage, f"{name}.rear")), (-0.8, (stage, f"{winner}.rear")),
                            (0.2, (stage, f"{name}.front")), (-0.2, (stage, f"{winner}.front"))])
        gear = load(ROOT / "gear" / f"candidate-{name}.json")
        categories = {}
        for slot, info in zip(SLOTS, gear["items"], strict=True):
            if "id" not in info:
                continue
            item = db[info["id"]]
            sources = item.get("sources", [])
            source = next(iter(sources[0]), "unknown") if sources else "unknown"
            source, effort = effort_overrides.get(item["id"], (source, 2 if source in ("crafted", "quest") else 3))
            categories[source] = categories.get(source, 0) + 1
            items.append({"gear": name, "slot": slot, "item_id": item["id"], "name": item["name"],
                          "enchant": info.get("enchant"), "set_name": item.get("setName"),
                          "source_class": source, "effort_ordinal": effort, "db_sources": sources})
        rows.append({"gear": name, "mixed_dps_80_20": observed, "delta_to_top": delta,
                     "delta_ci95_halfwidth": ci, "gap_pct": 100 * -delta / (observed - delta),
                     "rear_dps": rear["dps"], "front_dps": front["dps"],
                     "av_exalted_items": categories.get("AV Exalted", 0),
                     "t0_5_items": categories.get("T0.5 quest chain", 0)})
    table("gear-ranking", sorted(rows, key=lambda row: row["mixed_dps_80_20"], reverse=True))
    table("gear-acquisition", items)


def mixed_fixed_build():
    rows = []
    a, b = "gear-confirm", "gear-fixed-front"
    for name in ("upstream", "no-pvp", "method", "easy"):
        rear, front = f"{name}.rear", f"{name}.front"
        if not all(exists(phase, run_id) for phase, run_id in ((a, rear), (b, front),
                                                              (a, "upstream.rear"), (b, "upstream.front"))):
            continue
        score, score_ci = paired([(0.8, (a, rear)), (0.2, (b, front))])
        delta, ci = paired([(0.8, (a, rear)), (-0.8, (a, "upstream.rear")),
                            (0.2, (b, front)), (-0.2, (b, "upstream.front"))])
        rows.append({"gear": name, "dps_80_20": score, "dps_ci95_halfwidth": score_ci,
                     "delta_dps": delta, "delta_ci95_halfwidth": ci})
    table("fixed-build-facing", rows)


def run_index():
    rows = []
    for path in sorted(RESULTS.glob("*/*/summary.json")):
        row = load(path)
        fields = ("run_id", "schema_version", "engine_commit", "engine_release", "game_patch",
                  "game_build", "binary_sha256", "request_sha256", "result_sha256", "iterations",
                  "seed", "dps", "dps_ci95_halfwidth")
        files = {f"{kind}_path": str((path.parent / name).relative_to(ROOT))
                 for kind, name in (("summary", "summary.json"), ("request", "request.json"), ("result", "result.json"))}
        rows.append({"stage": path.parent.parent.name, **{k: row[k] for k in fields}, **files})
    table("run-index", rows)


if __name__ == "__main__":
    observations()
    build_comparisons()
    crit_comparisons()
    stat_weights()
    caps()
    gear_analysis()
    mixed_fixed_build()
    run_index()
