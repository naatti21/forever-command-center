"""APL variants derived from the validated Adaptive Cat rotation."""
from copy import deepcopy
from functools import lru_cache

from engine import ROOT, load, only_player

NAMES = ("adaptive", "shred", "claw", "clearcast-shred", "bleed", "bite")
BASE = only_player(load(ROOT / "profiles/reference-cat.json")["raid"])["rotation"]
SHRED, CLAW, RAKE, RIP, BITE, ELUNE = 9830, 9850, 9904, 9896, 22829, 1259799


def spell(row):
    return row["action"].get("castSpell", {}).get("spellId", {}).get("spellId")


def const(value):
    return {"const": {"val": str(value)}}


def variable(rotation, key, value):
    for entry in rotation["valueVariables"]:
        if entry["name"] == key:
            entry["value"] = const(value)
            return
    raise KeyError(key)


def remove_shred_requirement(row):
    values = row["action"]["condition"]["and"]["vals"]
    rows = [value for value in values if "talentIsKnown" not in value
            and "talentIsKnown" not in value.get("not", {}).get("val", {})]
    if len(rows) + 1 != len(values):
        raise ValueError(f"Unknown builder predicate in {row}")
    row["action"]["condition"]["and"]["vals"] = rows


@lru_cache(maxsize=64)
def apl(name="adaptive", elune=True, bleeds=True, bite=True):
    rotation = deepcopy(BASE)
    rows = rotation["priorityList"]
    shred_proc, shred_paid = (row for row in rows if spell(row) == SHRED)
    claw_main, claw_fallback = (row for row in rows if spell(row) == CLAW)
    if name == "shred":
        remove_shred_requirement(shred_paid)
        claw_main["hide"] = True
    if name in ("claw", "clearcast-shred"):
        remove_shred_requirement(claw_main)
        shred_paid["hide"] = True
        claw_fallback["hide"] = True
        if name == "claw":
            shred_proc["hide"] = True
    if name == "bleed":
        for key in ("Rip target CP", "Preferred Rip CP"):
            variable(rotation, key, 4)
        finishers = [row for row in rows if spell(row) in (RIP, RAKE)]
        rows[:] = [row for row in rows if row not in finishers]
        pos = next(i for i, row in enumerate(rows) if spell(row) == BITE)
        rows[pos:pos] = finishers
        variable(rotation, "Bite minimum CP with Blood Frenzy", 5)
    if name == "bite":
        variable(rotation, "Preferred Rip CP", 5)
        variable(rotation, "Bite minimum Rip remaining with Blood Frenzy", "2s")
        variable(rotation, "Bite energy target with two Blood Frenzy points", 55)
        variable(rotation, "Bite minimum CP with Blood Frenzy", 3)
    for row in rows:
        which = spell(row)
        if (which == ELUNE and not elune) or (which == BITE and not bite):
            row["action"]["condition"] = const("false")
        if which in (RAKE, RIP) and not bleeds:
            row["action"]["condition"] = const("false")
    return rotation


def scheduled_movement(rotation, start=(25, 55, 85, 115, 145, 175), seconds=5):
    out = deepcopy(rotation)
    out["priorityList"] = [row for row in out["priorityList"]
                           if not ("move" in row["action"] or "waitUntil" in row["action"])]
    for distance, times in ((25, start), (5, tuple(time + seconds for time in start))):
        out["priorityList"].insert(0, {"notes": f"Scripted movement to {distance} yd",
            "action": {"schedule": {"schedule": ", ".join(f"{time}s" for time in times),
                                   "innerAction": {"move": {"rangeFromTarget": const(distance)}}}}})
    return out


def multidot(rotation):
    out = deepcopy(rotation)
    rows = out["priorityList"]
    index = next(i for i, row in enumerate(rows) if spell(row) == RAKE)
    rows[index] = {"notes": "Maintain Rake on up to three targets",
                   "action": {"multidot": {"spellId": {"spellId": RAKE, "rank": 4},
                                           "maxDots": 3, "maxOverlap": const("0s")}}}
    return out


def tuned(name, tuning):
    rotation = deepcopy(apl(name))
    configurations = {
        "default": {},
        "cycle": {"Shifting Power energy ceiling": 60, "Paid-builder energy threshold": 54},
        "pool": {"Shifting Power energy ceiling": 48, "Paid-builder energy threshold": 65},
    }
    for key, value in configurations[tuning].items():
        variable(rotation, key, value)
    return rotation
