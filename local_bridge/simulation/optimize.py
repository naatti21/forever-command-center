"""Joint optimization of talents and start thresholds (block coordinate ascent).

Talents are never compared on stale thresholds. In Mission 002 Shredding Attacks
rank 1 was -29 DPS on Adaptive thresholds but neutral on its own thresholds, so
every finalist has its thresholds tuned before the final comparison.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .race import race
from .space import Config, Threshold, Trees


@dataclass(frozen=True)
class Budget:
    block: int = 500
    cap: int = 8000
    neighbors: int = 24
    jumps: int = 4
    generations: int = 6
    finalists: int = 3
    holdout_seed: int = 95001
    holdout_iterations: int = 20000


BUDGETS = {
    # Rough wall-clock times assume ~1 ms per iteration on one core.
    "quick": Budget(block=250, cap=2000, neighbors=10, jumps=2, generations=2, finalists=2, holdout_iterations=4000),
    "standard": Budget(block=500, cap=4000, neighbors=16, jumps=3, generations=4, finalists=3, holdout_iterations=10000),
    "thorough": Budget(),
}


def tune_thresholds(engine, ctx, config: Config, gear, thresholds: list[Threshold], metric, budget: Budget,
                    seed: int, coarse=True, **race_kw) -> tuple[Config, int]:
    spent = 0
    for t in thresholds:
        current = dict(config.thresholds).get(t.name)
        if current is None:
            current = (t.lo + t.hi) / 2
        if coarse:
            span = t.hi - t.lo
            values = {t.clip(t.lo + span * k / 6) for k in range(7)} | {t.clip(current)}
        else:
            values = {t.clip(current + s * t.step * m) for s in (-1, 1) for m in (1, 2, 4)} | {t.clip(current)}
        cands = [config.with_threshold(t.name, v) for v in sorted(values)]
        r = race(engine, ctx, cands, gear, metric=metric, base_seed=seed, block=budget.block, cap=budget.cap, **race_kw)
        spent += r.iterations_spent
        config = r.best
        if coarse:  # refine around the coarse optimum
            config, s = tune_thresholds(engine, ctx, config, gear, [t], metric, budget, seed, coarse=False, **race_kw)
            spent += s
    return config, spent


def optimize(engine, ctx, starts: list[Config], gear, trees: Trees, thresholds: list[Threshold], *,
             metric="dps", budget: Budget = Budget(), seed=101, locked=frozenset(), log=print, **race_kw) -> dict:
    rng = random.Random(seed)
    spent = 0
    log("Ranking the starting builds")
    r = race(engine, ctx, starts, gear, metric=metric, base_seed=seed, block=budget.block, cap=budget.cap, **race_kw)
    spent += r.iterations_spent
    log("Tuning start thresholds for the best starting build")
    current, s = tune_thresholds(engine, ctx, r.best, gear, thresholds, metric, budget, seed, **race_kw)
    spent += s
    history = [{"generation": 0, "config": current.key()}]
    for gen in range(1, budget.generations + 1):
        log(f"Generation {gen}/{budget.generations}: testing talent moves")
        build = trees.decode(current.talents)
        moves = list(trees.moves(build, locked))
        rng.shuffle(moves)
        pool = moves[: budget.neighbors] + [trees.jump(build, rng.randint(2, 4), rng, locked) for _ in range(budget.jumps)]
        cands = [Config(trees.encode(b), current.thresholds) for b in pool] + [current]
        r = race(engine, ctx, cands, gear, metric=metric, base_seed=seed + 1000 * gen, block=budget.block,
                 cap=budget.cap, **race_kw)
        spent += r.iterations_spent
        finalists = [row["config"] for row in r.ranking[: budget.finalists]]
        tuned = []
        for f in finalists:
            t, s = tune_thresholds(engine, ctx, f, gear, thresholds, metric, budget, seed + 1000 * gen,
                                   coarse=False, **race_kw)
            tuned.append(t)
            spent += s
        r = race(engine, ctx, tuned + [current], gear, metric=metric, base_seed=seed + 1000 * gen + 500,
                 block=budget.block, cap=budget.cap, **race_kw)
        spent += r.iterations_spent
        improved = r.best != current
        log(f"Generation {gen}: {'improved' if improved else 'no improvement'}")
        history.append({"generation": gen, "config": r.best.key(), "improved": improved})
        if not improved:
            break
        current = r.best
    # Holdout on fresh seeds removes selection bias around the best screening result.
    log("Confirming the finalists on fresh seeds")
    elite = list(dict.fromkeys([current, *[row["config"] for row in r.ranking[:4]]]))
    final = race(engine, ctx, elite, gear, metric=metric, base_seed=budget.holdout_seed, block=budget.block * 4,
                 cap=budget.holdout_iterations, z=99.0, **race_kw)  # z=99: no drops, full sample for everyone
    spent += final.iterations_spent
    return {"best": final.best, "holdout": final.ranking, "history": history, "iterations": spent,
            "engine": engine.commit}
