"""Nightly simulation watch: does the newest WoWSims engine change our recommendations?

    python -m local_bridge.simulation.watch --data /tmp/fcc-watch --out watch-report.json [--accept]

For each watched fight it runs the research build and its nearest rivals (single
talent-point moves) on the newest wowsimcli with shared seeds, then compares with
research/sim-watch/baseline.json:

  STILL_VALID  the research build is still best and its result moved less than the band
  CHANGED      numbers moved past the band, but the research build is still best
  REOPTIMIZE   a rival is now statistically ahead, or Bear damage taken got worse
  NEW_BASELINE no baseline exists yet for this fight

--accept writes the new results as the baseline. Exit code 0 always means the
watch ran; the report's "attention" flag says whether a person should look.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

from .engine import WowsimsEngine, load_profile
from .race import race
from .service import CONTEXTS, SimulationService, _profile_thresholds
from .space import Config, Trees, load_thresholds
from .weights import stat_weights

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "research" / "sim-watch" / "baseline.json"
WATCHED = ("cat-raid", "cat-dungeon", "bear-tank")
BAND = 0.01          # 1% move in the research build's result is "the same"
MIN_GAIN = 0.002     # a rival must also be 0.2% ahead to matter in play
RIVALS = 3


def rivals(trees: Trees, talents: str, count=RIVALS, seed=7) -> list[str]:
    moves = sorted({trees.encode(m) for m in trees.moves(trees.decode(talents))})
    random.Random(seed).shuffle(moves)
    return moves[:count]


def watch_context(engine, context, trees) -> dict:
    spec = context["spec"]
    start = _profile_thresholds(spec)
    research = load_profile(spec)["raid"]["parties"][0]["players"][0]["talentsString"]
    builds = [research, *rivals(trees, research)]
    configs = [Config(t, start) for t in builds]
    kw = {}
    if context.get("survival"):
        kw = {"reference": configs[0], "survival_metric": context["survival"]}
    result = race(engine, context, configs, {}, metric=context["metric"], block=1000, cap=8000, z=99.0, **kw)
    rows = {r["config"].talents: r for r in result.ranking}
    ref = rows[research]
    return {"context": context["id"], "metric": context["metric"], "research": research,
            "mean": ref["mean"], "ci95": ref["meanCi95"], "dtps": ref.get("dtps"),
            "leader": result.best.talents, "researchDiff": ref["diff"], "researchDiffCi95": ref["ci95"],
            "ranking": [{"talents": r["config"].talents, "mean": r["mean"], "diffToLeader": r["diff"],
                         "ci95": r["ci95"]} for r in result.ranking]}


def judge(now: dict, before: dict | None) -> dict:
    if not before:
        return {"status": "NEW_BASELINE", "why": "no baseline yet"}
    shift = now["mean"] / before["mean"] - 1 if before.get("mean") else 0.0
    # race() gives each row a paired difference to the leader; the research build is
    # beaten when the leader is someone else and the gap is past its 95% interval.
    behind = (now["leader"] != now["research"] and now["researchDiff"] + now["researchDiffCi95"] < 0
              and -now["researchDiff"] > MIN_GAIN * now["mean"])
    dtps_worse = (now.get("dtps") is not None and before.get("dtps")
                  and now["dtps"] > before["dtps"] * 1.01)
    if behind or dtps_worse:
        why = (f"{now['leader']} is {-now['researchDiff']:.1f} ahead (±{now['researchDiffCi95']:.1f})" if behind
               else "Bear damage taken rose over 1%")
        return {"status": "REOPTIMIZE", "why": why, "shiftPct": 100 * shift}
    if abs(shift) > BAND:
        return {"status": "CHANGED", "why": f"research build moved {100 * shift:+.2f}%", "shiftPct": 100 * shift}
    return {"status": "STILL_VALID", "why": f"moved {100 * shift:+.2f}%", "shiftPct": 100 * shift}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Nightly simulation watch")
    ap.add_argument("--data", type=Path, required=True, help="working folder for the engine and cache")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cli", type=Path, help="use this wowsimcli instead of downloading the latest")
    ap.add_argument("--baseline", type=Path, default=BASELINE)
    ap.add_argument("--accept", action="store_true", help="store these results as the new baseline")
    args = ap.parse_args(argv)
    launcher = (sys.executable,) if args.cli and args.cli.suffix == ".py" else ()
    service = SimulationService(args.data, args.cli, launcher)
    if not args.cli:
        service._download()
        if service._install.get("state") != "done":
            print(service._install.get("message"), file=sys.stderr)
            return 2
    info = service.engine_info()
    if not info.get("available"):
        print("wowsimcli is not available", file=sys.stderr)
        return 2
    baseline = json.loads(args.baseline.read_text(encoding="utf-8")) if args.baseline.exists() else {"contexts": {}}
    trees = Trees()
    report = {"checkedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "engine": info["version"],
              "baselineEngine": baseline.get("engine"), "contexts": [], "attention": False}
    for context in (c for c in CONTEXTS if c["id"] in WATCHED):
        engine = WowsimsEngine([*launcher, info["path"]], info["version"], args.data / "cache", load_thresholds(context["spec"]))
        try:
            row = watch_context(engine, context, trees)
            row.update(judge(row, baseline["contexts"].get(context["id"])))
            if engine.missing:
                row["missingThresholds"] = sorted(engine.missing)
        except Exception as error:  # an engine or format break is exactly what the watch is for
            row = {"context": context["id"], "status": "ERROR", "why": str(error)[:300]}
        report["contexts"].append(row)
        report["attention"] |= row["status"] in ("REOPTIMIZE", "CHANGED", "ERROR") or bool(row.get("missingThresholds"))
    # Stat weights for the research Cat build: shows how the newest engine values each stat,
    # and fails loudly if the engine stops reading bonus stats.
    cat = next(c for c in CONTEXTS if c["id"] == "cat-raid")
    try:
        engine = WowsimsEngine([*launcher, info["path"]], info["version"], args.data / "cache", load_thresholds("cat"))
        talents = load_profile("cat")["raid"]["parties"][0]["players"][0]["talentsString"]
        w = stat_weights(engine, cat, Config(talents, _profile_thresholds("cat")), {}, iterations=10000)
        report["weights"] = {r["label"]: round(r["weight"], 3) if r["weight"] is not None else None for r in w["rows"]}
        if not w["rows"] or not next(r for r in w["rows"] if r["key"] == "agility")["perPoint"] > 0:
            report["attention"] = True
            report["weightsError"] = "Agility adds no damage: the engine may have stopped reading bonus stats"
    except Exception as error:
        report["attention"] = True
        report["weightsError"] = str(error)[:300]
    args.out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    lines = [f"Simulation watch {report['checkedAt']} · wowsimcli {report['engine']} (baseline {report['baselineEngine']})", ""]
    lines += [f"- {r['context']}: {r['status']} · {r.get('why', '')}" for r in report["contexts"]]
    if report.get("weights"):
        lines += ["", "Cat stat weights (Agility = 1): " + ", ".join(f"{k} {v}" for k, v in report["weights"].items())]
    if report.get("weightsError"):
        lines += ["", "Stat weights: " + report["weightsError"]]
    print("\n".join(lines))
    if args.accept:
        new = {"engine": info["version"], "acceptedAt": report["checkedAt"],
               "contexts": {r["context"]: {k: r[k] for k in ("research", "mean", "ci95", "dtps", "ranking") if k in r}
                            for r in report["contexts"] if r["status"] != "ERROR"}}
        args.baseline.parent.mkdir(parents=True, exist_ok=True)
        args.baseline.write_text(json.dumps(new, indent=1) + "\n", encoding="utf-8")
        print(f"Baseline written to {args.baseline}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
