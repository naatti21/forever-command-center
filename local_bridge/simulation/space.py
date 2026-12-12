"""Search space: legal talent builds (any class) and APL start thresholds.

Config = (talents, thresholds). Gear is context, not part of a Config.
Ported from the SimLoop prototype without third-party dependencies.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import random
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
PARAMS = DATA
POINTS = 51


@dataclass(frozen=True)
class Talent:
    key: str
    tree: int
    row: int
    max_rank: int
    prerequisite: int | None


class Trees:
    """Upstream talent trees (ui/sim/talents/trees/<class>.json) and legality rules."""

    @classmethod
    def for_class(cls, class_file: str) -> "Trees":
        from ..classes import CLASSES
        return cls(DATA / f"{CLASSES[class_file]['tree']}-talents.json")

    def __init__(self, path: Path = DATA / "druid-talents.json"):
        self.talents: list[Talent] = []
        self.splits = [0]
        for tree_index, tree in enumerate(json.loads(Path(path).read_text())):
            start = self.splits[-1]
            rows = tree["talents"]
            pos = {(t["location"]["rowIdx"], t["location"]["colIdx"]): start + i for i, t in enumerate(rows)}
            for t in rows:
                pre = t.get("prereqLocation")
                self.talents.append(Talent(t["fieldName"], tree_index, t["location"]["rowIdx"], t["maxPoints"],
                                           pos[pre["rowIdx"], pre["colIdx"]] if pre else None))
            self.splits.append(start + len(rows))
        self.by_key = {t.key: i for i, t in enumerate(self.talents)}
        self.lower = [tuple(j for j, o in enumerate(self.talents) if o.tree == t.tree and o.row < t.row)
                      for t in self.talents]

    # -- encoding ---------------------------------------------------------
    def decode(self, text: str) -> tuple[int, ...]:
        ranks: list[int] = []
        parts = text.split("-")
        if len(parts) > len(self.splits) - 1:
            raise ValueError("Too many talent trees")
        parts += [""] * (len(self.splits) - 1 - len(parts))  # WoWSims drops empty trailing trees
        for part, lo, hi in zip(parts, self.splits[:-1], self.splits[1:], strict=True):
            if len(part) > hi - lo:
                raise ValueError("A talent tree has more digits than talents")
            ranks.extend(int(c) for c in part.ljust(hi - lo, "0"))
        return tuple(ranks)

    def encode(self, build: tuple[int, ...]) -> str:
        return "-".join("".join(map(str, build[a:b])).rstrip("0") for a, b in zip(self.splits[:-1], self.splits[1:]))

    # -- legality ------------------------------------------------------
    def unlocked(self, build, i) -> bool:
        t = self.talents[i]
        return (sum(build[j] for j in self.lower[i]) >= 5 * t.row
                and (t.prerequisite is None or build[t.prerequisite] == self.talents[t.prerequisite].max_rank))

    def legal(self, build, points: int = POINTS) -> bool:
        return (sum(build) == points
                and all(0 <= r <= t.max_rank for r, t in zip(build, self.talents))
                and all(self.unlocked(build, i) for i, r in enumerate(build) if r))

    def moves(self, build, locked: frozenset[str] = frozenset()):
        """Every legal single-point move (donor -> receiver)."""
        locked_idx = {self.by_key[k] for k in locked}
        for d, rd in enumerate(build):
            if rd == 0 or d in locked_idx:
                continue
            short = build[:d] + (rd - 1,) + build[d + 1:]
            for r, t in enumerate(self.talents):
                if r == d or short[r] >= t.max_rank:
                    continue
                new = short[:r] + (short[r] + 1,) + short[r + 1:]
                if self.legal(new):
                    yield new

    def jump(self, build, steps: int, rng: random.Random, locked=frozenset()):
        """A 2-4 move jump that escapes local optima."""
        for _ in range(steps):
            options = list(self.moves(build, locked))
            if not options:
                break
            build = rng.choice(options)
        return build

    def diff(self, a, b) -> dict[str, int]:
        return {t.key: y - x for t, x, y in zip(self.talents, a, b) if x != y}


@dataclass(frozen=True)
class Threshold:
    """An APL `var ${Name} = value` threshold that is optimized."""
    name: str
    lo: float
    hi: float
    step: float
    unit: str = ""          # "", "s" (duration) or "%"

    def clip(self, v: float) -> float:
        v = min(self.hi, max(self.lo, v))
        return round(round((v - self.lo) / self.step) * self.step + self.lo, 6)

    def render(self, v: float) -> str:
        v = self.clip(v)
        text = str(int(v)) if float(v).is_integer() else f"{v:g}"
        return text + self.unit


def load_thresholds(spec: str) -> list[Threshold]:
    """Optimizable APL thresholds of a preset; presets without a threshold file optimize talents only."""
    path = PARAMS / f"{spec}.json"
    if not path.is_file():
        return []
    return [Threshold(**row) for row in json.loads(path.read_text())["thresholds"]]


@dataclass(frozen=True)
class Config:
    talents: str
    thresholds: tuple[tuple[str, float], ...] = field(default_factory=tuple)

    def with_threshold(self, name: str, value: float) -> "Config":
        d = dict(self.thresholds)
        d[name] = value
        return Config(self.talents, tuple(sorted(d.items())))

    def key(self) -> str:
        return self.talents + "|" + ",".join(f"{k}={v:g}" for k, v in self.thresholds)
