"""Generate breakpoint, aggregate and integrity artifacts from measured runs."""
from collections import Counter, defaultdict
import csv
import json
import re

from engine import CACHE, HERE, LOCK, bytes_json, only_player, paired, read_cache, write, _cached_path
from talent_study import csv_rows
from talents import TREE


def rows(filename):
    with (HERE / filename).open(newline="") as stream:
        return list(csv.DictReader(stream))


def cached(row):
    return read_cache(CACHE / (row["candidate_run"] + ".json.gz"))


def ranked_bucket(candidates):
    choices = sorted(candidates, key=lambda x: (-float(x["candidate_dps"]), x["candidate_build"]))
    leader = choices[0]
    reference = cached(leader)
    options = []
    for row in choices:
        current = cached(row)
        diff, ci = paired([(1, reference), (-1, current)])
        options.append(dict(build=row["candidate_build"], dps=float(row["candidate_dps"]),
                            run=row["candidate_run"], iterations=int(row["iterations"]),
                            case={key: row[key] for key in ("apl", "tuning", "shred_rank", "build_label")
                                  if key in row},
                            loss_to_leader_dps=diff, ci95_halfwidth_dps=ci, statistically_tied=diff <= ci))
    return options


def group(source, keys):
    groups = defaultdict(list)
    for row in source:
        groups[tuple(row[key] for key in keys)].append(row)
    return [{"case": dict(zip(keys, key, strict=True)), "ranking": ranked_bucket(group_rows)}
            for key, group_rows in sorted(groups.items())]


def breakpoints():
    buckets = {}
    for key, filename, fields in (
        ("builder_screen", "builder-ranking.csv", ("gear", "facing", "shred_rank")),
        ("confirmed_shred_rank", "builder-confirmation.csv", ("gear", "facing")),
        ("encounter", "encounter-sensitivity.csv", ("mode", "duration", "buffs", "facing")),
    ):
        buckets[key] = group(rows(filename), fields)
    scales = [r for r in rows("talent-gear-scaling.csv") if r["stat"] == "crit" and r["build_class"] == "rank3"]
    crit = defaultdict(list)
    for row in scales:
        points = crit[row["gear"]]
        if not points:
            points.append(dict(added_crit_rating=0,
                               rank3_minus_rank0_dps=float(row["talent_advantage_before_dps"]),
                               ci95_halfwidth=float(row["talent_advantage_before_ci95_halfwidth"])))
        points.append(dict(added_crit_rating=int(row["stat_added"]),
                           rank3_minus_rank0_dps=float(row["talent_advantage_after_dps"]),
                           ci95_halfwidth=float(row["talent_advantage_ci95_halfwidth"])))
    for points in crit.values():
        for point in points:
            mean, half = point["rank3_minus_rank0_dps"], point["ci95_halfwidth"]
            point["signal"] = "rank3" if mean > half else ("rank0" if mean < -half else "inconclusive")
    buckets["crit"] = {}
    for gear, points in sorted(crit.items()):
        points.sort(key=lambda p: p["added_crit_rating"])
        brackets = [(a["added_crit_rating"], b["added_crit_rating"]) for a, b in zip(points, points[1:])
                    if {a["signal"], b["signal"]} == {"rank3", "rank0"}]
        buckets["crit"][gear] = dict(points=points, observed_sign_change_brackets=brackets,
                                     iterations=1000, note="rank0 and rank3 with their screened APLs")
    write(HERE / "breakpoints.json", dict(schema_version=1, engine_commit=LOCK["engine_commit"],
                                          confidence_level=0.95, outcomes=buckets))


def talent_totals():
    totals = []
    for kind, filename in (("marginal", "talent-rank-values.csv"), ("swap", "talent-swap-values.csv")):
        groups = defaultdict(list)
        for row in rows(filename):
            groups[row["gear"], row["talent"]].append(row)
        for (gear, talent), ranks in groups.items():
            first = min(ranks, key=lambda x: int(x["rank_from"]))
            last = max(ranks, key=lambda x: int(x["rank_to"]))
            low = read_cache(CACHE / (first["reference_run"] + ".json.gz"))
            high = cached(last)
            delta, ci = paired([(1, high), (-1, low)])
            totals.append(dict(kind=kind, gear=gear, talent=talent, name=first["name"],
                               max_rank=int(last["rank_to"]), reference_build=first["reference_build"],
                               candidate_build=last["candidate_build"], reference_dps=low["mean"],
                               candidate_dps=high["mean"], delta_dps=delta, ci95_halfwidth_dps=ci,
                               delta_pct=100 * delta / low["mean"],
                               ci95_halfwidth_pct=100 * ci / low["mean"],
                               reference_run=low["id"], candidate_run=high["id"]))
    csv_rows("talent-value-summary.csv", totals)


def validate_tables():
    expected = {"talent-rank-values.csv": 485, "talent-swap-values.csv": 485,
                "talent-synergies.csv": 18, "talent-synergies-confirmed.csv": 2,
                "talent-gear-scaling.csv": 100, "builder-ranking.csv": 144,
                "builder-confirmation.csv": 8, "encounter-sensitivity.csv": 84,
                "encounter-talent-sensitivity.csv": 72, "utility-confirmation.csv": 2}
    for name, count in expected.items():
        table = rows(name)
        if len(table) != count:
            raise ValueError(f"{name}: {len(table)} rows, expected {count}")
        for row in table:
            for field, value in row.items():
                if field.endswith("_run") and value and not (CACHE / f"{value}.json.gz").is_file():
                    raise ValueError(f"{name}: missing run {value}")
    for row in rows("talent-swap-values.csv") + rows("build-ranking.csv"):
        for field in ("reference_build", "candidate_build"):
            if not TREE.legal(TREE.decode(row[field]), full=True):
                raise ValueError(f"Invalid fully allocated build {row[field]}")
    for row in rows("build-ranking.csv"):
        if int(row["iterations"]) < 20000:
            raise ValueError("Build ranking must use confirmation runs")
    return expected


def evaluate_records():
    tables = validate_tables()
    index = []
    files = sorted(CACHE.glob("*.json.gz"))
    selected = {row["candidate_run"] for row in rows("build-ranking.csv")}
    selected |= {row["candidate_run"] for row in rows("builder-confirmation.csv")}
    selected |= {row["candidate_run"] for row in rows("utility-confirmation.csv")}
    abilities = []
    counts = Counter()
    warned = []
    timing_runs = 0
    for file in files:
        run = read_cache(file)
        request = run["request"]
        player = only_player(request["raid"])
        build = player["talentsString"]
        assert TREE.legal(TREE.decode(build)), f"Illegal cached build {build}"
        assert _cached_path(bytes_json(request)).name == file.name
        assert run["engine_commit"] == LOCK["engine_commit"]
        assert len(run["samples"]) == run["iterations"]
        assert abs(sum(run["samples"]) / run["iterations"] - run["mean"]) < 1e-8
        messages = run["warnings"]
        timing = re.compile(r"^\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2} running \d+ iterations took \S+$")
        warnings = [message for message in messages if not timing.fullmatch(message)]
        timing_runs += bool(len(warnings) < len(messages))
        if warnings:
            warned.append({"run": run["id"], "warnings": warnings})
        counts[run["iterations"]] += 1
        index.append(dict(id=run["id"], path=f"runs/{file.name}", engine_commit=run["engine_commit"],
                          talents=build, points=sum(TREE.decode(build)), iterations=run["iterations"],
                          seed=run["seed"], mean_dps=run["mean"], duration=run["duration"],
                          n_targets=len(request["encounter"]["targets"]), front=player.get("inFrontOfTarget", False)))
        if run["id"] in selected:
            for action in run["actions"]:
                ability = {k: v for k, v in action.items() if k not in ("id", "targets")}
                abilities.append(dict(run=run["id"], spell_id=action["id"].get("spellId", ""),
                                      action_id=json.dumps(action["id"], sort_keys=True),
                                      dps=ability["damage"] / run["duration"], **ability))
    csv_rows("run-index.csv", index)
    csv_rows("ability-breakdown.csv", abilities)
    write(HERE / "validation.json", dict(schema_version=1, status="pass", stage="artifact-integrity",
                                          runs=sum(counts.values()), iterations=sum(k*v for k,v in counts.items()),
                                          count_by_iterations=counts, table_row_counts=tables, timing_log_runs=timing_runs, warnings=warned))


if __name__ == "__main__":
    breakpoints()
    talent_totals()
    evaluate_records()
