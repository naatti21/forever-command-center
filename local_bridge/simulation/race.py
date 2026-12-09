"""Racing: candidates run on shared seeds in blocks, and clearly worse ones drop early.

Block b uses seed base_seed + b for every candidate (common random numbers), so
paired differences are precise at low iteration counts. The block count doubles
each round until one candidate remains or the iteration cap is reached. This is
the idea behind upstream bulk ranking (sim/core/bulk/ranking.go), extended to
talent and APL threshold candidates.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from statistics import fmean, stdev

from .space import Config


@dataclass
class Lane:
    config: Config
    blocks: list[dict[str, list[float]]] = field(default_factory=list)
    alive: bool = True
    reason: str = ""

    def series(self, metric) -> list[float]:
        return [value for block in self.blocks for value in block[metric]]


@dataclass
class RaceResult:
    ranking: list[dict]
    iterations_spent: int

    @property
    def best(self) -> Config:
        return self.ranking[0]["config"]


def paired(a: list[float], b: list[float]) -> tuple[float, float]:
    n = min(len(a), len(b))
    d = [x - y for x, y in zip(a[:n], b[:n])]
    if n < 2:
        return (d[0] if d else 0.0), 0.0
    return fmean(d), stdev(d) / math.sqrt(n)


def race(engine, context, configs, gear, *, metric="dps", base_seed=101, block=500, cap=20000,
         z=3.0, delta=0.0, reference: Config | None = None, survival_metric=None, survival_tol=0.0) -> RaceResult:
    """Return a ranking with mean, paired difference to the leader and 95% half-width.

    reference + survival_metric (for example "dtps") is the Bear constraint: a
    candidate drops when its DTPS is statistically worse than the reference.
    """
    lanes = [Lane(c) for c in dict.fromkeys(configs)]
    if reference is not None and reference not in [lane.config for lane in lanes]:
        lanes.append(Lane(reference, reason="reference"))
    spent, blocks = 0, 1
    while True:
        for lane in lanes:
            while lane.alive and len(lane.blocks) < blocks:
                b = len(lane.blocks)
                lane.blocks.append(engine.run(context, lane.config, gear, base_seed + b, block).metrics)
                spent += block
        live = [lane for lane in lanes if lane.alive]
        if survival_metric and reference is not None:
            ref = next(lane for lane in lanes if lane.config == reference)
            for lane in live:
                if lane is ref or survival_metric not in lane.blocks[0]:
                    continue
                d, se = paired(lane.series(survival_metric), ref.series(survival_metric))
                if d - z * se > survival_tol:
                    lane.alive, lane.reason = False, f"{survival_metric} +{d:.1f} above the reference"
            live = [lane for lane in lanes if lane.alive]
        leader = max(live, key=lambda lane: fmean(lane.series(metric)))
        for lane in live:
            if lane is leader:
                continue
            d, se = paired(lane.series(metric), leader.series(metric))
            if d + z * se < -delta:
                lane.alive, lane.reason = False, f"dropped at {blocks * block} iterations"
        live = [lane for lane in lanes if lane.alive]
        if len(live) <= 1 or blocks * block * 2 > cap:
            break
        blocks *= 2
    leader = max((lane for lane in lanes if lane.alive), key=lambda lane: fmean(lane.series(metric)))
    rows = []
    for lane in lanes:
        values = lane.series(metric)
        d, se = paired(values, leader.series(metric)) if lane is not leader else (0.0, 0.0)
        own = 1.96 * stdev(values) / math.sqrt(len(values)) if len(values) > 1 else 0.0
        row = {"config": lane.config, "mean": fmean(values), "diff": d, "ci95": 1.96 * se, "meanCi95": own,
               "iterations": len(values), "alive": lane.alive, "reason": lane.reason}
        if lane.blocks and "dtps" in lane.blocks[0] and metric != "dtps":
            row["dtps"] = fmean(lane.series("dtps"))
        rows.append(row)
    rows.sort(key=lambda r: (not r["alive"], -r["mean"]))
    return RaceResult(rows, spent)
