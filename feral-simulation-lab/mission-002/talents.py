"""Talent trees from the pinned game data and legal rank/swap ladders."""
from dataclasses import dataclass
import gzip
import json
import random

from engine import SOURCE, REFERENCE, load, write, HERE


@dataclass(frozen=True)
class Talent:
    key: str
    name: str
    tree: str
    row: int
    max_rank: int
    prerequisite: int | None
    spell: int
    definition: int


class Trees:
    def __init__(self, path=SOURCE / "ui/sim/talents/trees/druid.json"):
        self.splits = [0]
        self.talents = []
        for tree in load(path):
            rows = tree["talents"]
            start = self.splits[-1]
            index_by_pos = {(row["location"]["rowIdx"], row["location"]["colIdx"]): start + i
                            for i, row in enumerate(rows)}
            for row in rows:
                prereq = row.get("prereqLocation")
                requirement = index_by_pos[prereq["rowIdx"], prereq["colIdx"]] if prereq else None
                self.talents.append(Talent(row["fieldName"], row["fancyName"], tree["name"],
                                           row["location"]["rowIdx"], row["maxPoints"], requirement,
                                           row["spellId"], row["definitionId"]))
            self.splits.append(start + len(rows))
        self.by_key = {talent.key: i for i, talent in enumerate(self.talents)}
        self.lower = [tuple(j for j, other in enumerate(self.talents)
                            if other.tree == t.tree and other.row < t.row) for t in self.talents]

    def decode(self, value):
        ranks = []
        for text, lo, hi in zip(value.split("-"), self.splits[:-1], self.splits[1:], strict=True):
            if len(text) > hi - lo or not all("0" <= char <= "9" for char in text):
                raise ValueError(f"Bad talent string {value}")
            ranks.extend(map(int, text.ljust(hi - lo, "0")))
        return tuple(ranks)

    def encode(self, build):
        return "-".join("".join(map(str, build[a:b])).rstrip("0")
                        for a, b in zip(self.splits[:-1], self.splits[1:]))

    @staticmethod
    def changed(build, index, rank):
        return build[:index] + (rank,) + build[index + 1:]

    def unlocked(self, build, index):
        node = self.talents[index]
        return (sum(build[j] for j in self.lower[index]) >= 5 * node.row
                and (node.prerequisite is None
                     or build[node.prerequisite] == self.talents[node.prerequisite].max_rank))

    def invalid_nodes(self, build):
        return [i for i, rank in enumerate(build) if rank and not self.unlocked(build, i)]

    def legal(self, build, full=False):
        points = sum(build)
        return (len(build) == len(self.talents)
                and (points == 51 if full else points <= 51)
                and all(0 <= rank <= t.max_rank for rank, t in zip(build, self.talents))
                and not self.invalid_nodes(build))

    def describe_changes(self, left, right):
        return {t.key: after - before for t, before, after in zip(self.talents, left, right) if before != after}

    def prune(self, build):
        while invalid := self.invalid_nodes(build):
            build = self.changed(build, max(invalid, key=lambda i: self.talents[i].row), 0)
        return build

    def fill(self, build, locked, preference, target=51):
        while sum(build) < target:
            for index in preference:
                if index not in locked and build[index] < self.talents[index].max_rank and self.unlocked(build, index):
                    build = self.changed(build, index, build[index] + 1)
                    break
            else:
                raise ValueError("No legal points remain")
        if not self.legal(build):
            raise ValueError(f"Illegal fill: {self.encode(build)}")
        return build

    def donors(self, build, locked, preference, minimum=0):
        for index in preference:
            if index not in locked and build[index] > minimum:
                new = self.changed(build, index, build[index] - 1)
                if not self.invalid_nodes(new):
                    yield index, new

    def remove_to(self, build, points, locked, preference):
        while sum(build) > points:
            choices = self.donors(build, locked, preference)
            try:
                _, build = next(choices)
            except StopIteration:
                raise ValueError("Unable to reduce tree without breaking the locked nodes") from None
        return build

    def swaps(self, build, receivers, donor_order):
        for index, short in self.donors(build, set(), donor_order):
            for recipient in receivers:
                if recipient != index and short[recipient] < self.talents[recipient].max_rank and self.unlocked(short, recipient):
                    yield self.changed(short, recipient, short[recipient] + 1)


TREE = Trees()
BASE = TREE.decode(REFERENCE)
BALANCE = ("genesis", "naturesMajesty", "naturesReach", "moonglow", "moonAndStars", "naturesSplendor",
           "starlightWrath")
RESTO = ("heartOfTheWild", "naturalist", "naturalShapeshifter", "reflection", "subtlety",
         "livingSpirit", "naturesFocus")
KEYS = (*BALANCE, *(t.key for t in TREE.talents if t.tree == "Feral Combat"), *RESTO)
PRIMARY = ("shreddingAttacks", "rendAndTear", "bloodFrenzy", "furor", "ferocity", "savageFury",
           "sharpenedClaws", "predatoryStrikes", "predatoryDiscipline", "naturalInstinct",
           "shiftingPower", "leaderOfThePack", "heartOfTheWild", "naturalist", "naturesReach",
           "naturesMajesty", "genesis")
UTILITY = ("feralSwiftness", "feralCharge", "thickHide", "naturalReaction", "feralInstinct", "lacerate",
           "brutalImpact", "primalBite", "naturalShapeshifter")
DONOR_KEYS = (*UTILITY, "naturesFocus", "subtlety", "reflection", "moonglow", "starlightWrath",
              "moonAndStars", "naturesSplendor", "livingSpirit", "furor", "naturesReach", "genesis",
              "savageFury", "ferocity", "naturalInstinct")
END = tuple(range(len(TREE.talents)))
DONORS = tuple(dict.fromkeys([*(TREE.by_key[k] for k in DONOR_KEYS), *END]))
FILL = tuple(dict.fromkeys([*(i for i in DONORS if BASE[i] == 0), *DONORS]))


def marginal_ladder(key):
    index = TREE.by_key[key]
    talent = TREE.talents[index]
    build = TREE.changed(BASE, index, 0)
    active = {j for j, rank in enumerate(build) if rank} | {index}
    removed = {index}
    for node in sorted(active, key=lambda j: TREE.talents[j].row):
        requirement = TREE.talents[node].prerequisite
        if requirement in removed:
            build = TREE.changed(build, node, 0)
            removed.add(node)
            continue
        if requirement is not None and not build[requirement]:
            build = TREE.changed(build, requirement, TREE.talents[requirement].max_rank)
        while not TREE.unlocked(build, node):
            choices = (j for j in DONORS if j in TREE.lower[node] and j != index
                       and build[j] < TREE.talents[j].max_rank and TREE.unlocked(build, j))
            filler = next(choices, None)
            if filler is None:
                raise ValueError(f"No lower-tier repair for {key}")
            build = TREE.changed(build, filler, build[filler] + 1)
    zero = build
    while sum(zero) + talent.max_rank > 51:
        options = TREE.donors(zero, {index}, DONORS)
        zero = next((candidate for _, candidate in options if TREE.unlocked(candidate, index)), None)
        if zero is None:
            raise ValueError(f"No donor for marginal ladder {key}")
    ladder = [TREE.changed(zero, index, rank) for rank in range(talent.max_rank + 1)]
    if not all(TREE.legal(row) for row in ladder):
        raise ValueError(f"Bad marginal ladder for {key}")
    removed = TREE.describe_changes(BASE, TREE.prune(TREE.changed(BASE, index, 0)))
    return ladder, {k: v for k, v in removed.items() if k != key}


def swap_ladder(key):
    index = TREE.by_key[key]
    ladder, _ = marginal_ladder(key)
    start = TREE.fill(ladder[0], {index}, FILL)
    builds = [start]
    for rank, target in enumerate(ladder[1:], start=1):
        up = TREE.changed(builds[-1], index, rank)
        donor = next(TREE.donors(up, {index}, DONORS), None)
        control = donor[1] if donor else TREE.fill(target, {index}, FILL)
        if not TREE.legal(control, full=True):
            raise ValueError(f"Bad swap ladder for {key}")
        builds.append(control)
    return builds


def multi_point_neighbors(build, count, seed):
    rng = random.Random(seed)
    receivers = [TREE.by_key[k] for k in KEYS]
    variants = set()
    for _ in range(count * 3):
        value = build
        for _ in range(rng.choice((2, 2, 3, 4))):
            moves = tuple(TREE.swaps(value, receivers, DONORS))
            if moves:
                value = rng.choice(moves)
        if value != build:
            variants.add(value)
        if len(variants) == count:
            break
    return sorted(variants)


def write_catalog():
    with gzip.open(SOURCE / "assets/db_inputs/spell_store_inputs.json", "rt") as file:
        data = json.load(file)
    nodes = {node["DefinitionID"]: node for node in data["TraitNodes"]}
    rows = []
    for t in TREE.talents:
        game = nodes[t.definition]
        if game["SpellID"] != t.spell or game["MaxRanks"] != t.max_rank:
            raise ValueError(f"Talent metadata mismatch for {t.key}")
        rows.append(dict(key=t.key, name=t.name, tree=t.tree, tier=t.row + 1, max_rank=t.max_rank,
                         prerequisite=TREE.talents[t.prerequisite].key if t.prerequisite is not None else None,
                         spell_id=t.spell, definition_id=t.definition, researched=t.key in KEYS,
                         game_tooltip=data["Descriptions"].get(str(t.spell)),
                         rank_effects=data["TraitPoints"].get(str(t.definition), {})))
    write(HERE / "talent-catalog.json", rows)


if __name__ == "__main__":
    write_catalog()
    for key in KEYS:
        isolated, bundled = marginal_ladder(key)
        swaps = swap_ladder(key)
        print(key, len(isolated) - 1, bundled, TREE.encode(swaps[-1]))
