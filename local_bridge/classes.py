"""Classes and specs FCC knows about: one registry for the bridge, the dashboard and the addon.

Spec ids are stable keys stored in profiles ("role") and stat weights. The two Feral ids stay
"cat" and "bear" so existing saved profiles keep working.

simulation:
  ready     FCC ships a base profile and fights for this spec
  upstream  WoWSims Forever has a preset rotation and gear; FCC support is planned
  limited   WoWSims Forever simulates the spec, but its presets are thin
  none      WoWSims Forever has no healing model for this spec yet (Restoration Druid)
"""
from __future__ import annotations

# classFile (WoW API token) -> display name, talent tree file stem
CLASSES = {
    "DRUID": {"name": "Druid", "tree": "druid"},
    "HUNTER": {"name": "Hunter", "tree": "hunter"},
    "MAGE": {"name": "Mage", "tree": "mage"},
    "PALADIN": {"name": "Paladin", "tree": "paladin"},
    "PRIEST": {"name": "Priest", "tree": "priest"},
    "ROGUE": {"name": "Rogue", "tree": "rogue"},
    "SHAMAN": {"name": "Shaman", "tree": "shaman"},
    "WARLOCK": {"name": "Warlock", "tree": "warlock"},
    "WARRIOR": {"name": "Warrior", "tree": "warrior"},
}

# Weapon damage is most of a weapon's worth for these specs, so weapon DPS is weighed like any other stat.
_MELEE_AGI = ("agility", "strength", "attackPower", "hit", "crit", "haste", "expertise", "armorPen", "mainHandDps", "offHandDps")
_MELEE_STR = ("strength", "agility", "attackPower", "hit", "crit", "haste", "expertise", "armorPen", "mainHandDps")
_CASTER = ("spellDamage", "intellect", "spirit", "hit", "crit", "haste", "spellPen")
_HEALER = ("healingPower", "intellect", "spirit", "mp5", "crit", "haste")
_TANK = ("stamina", "defense", "dodge", "parry", "block", "blockValue", "armor", "bonusArmor",
         "strength", "agility", "attackPower", "hit", "expertise", "mainHandDps")

# id -> class, label, role (dps|tank|healer), WoWSims Player spec field, simulation, reference stat, weight keys.
# Tank weights rank threat, so their reference is the stat that makes the most threat (Stamina adds none).
SPECS = {
    "balance": ("DRUID", "Balance", "dps", "balanceDruid", "limited", "spellDamage", _CASTER),
    "cat": ("DRUID", "Feral Cat", "dps", "feralCatDruid", "ready", "agility",
            ("agility", "strength", "attackPower", "hit", "crit", "haste", "expertise")),
    "bear": ("DRUID", "Feral Bear", "tank", "feralBearDruid", "ready", "agility",
             ("agility", "strength", "stamina", "attackPower", "hit", "crit", "expertise", "defense", "dodge", "armor", "bonusArmor")),
    "restoration-druid": ("DRUID", "Restoration", "healer", "restorationDruid", "none", "healingPower", _HEALER),
    "hunter": ("HUNTER", "Hunter", "dps", "hunter", "upstream", "agility",
               ("agility", "rangedAttackPower", "attackPower", "hit", "crit", "haste", "armorPen", "intellect", "rangedDps",
                "mainHandDps")),
    "mage": ("MAGE", "Mage", "dps", "mage", "upstream", "spellDamage", _CASTER),
    "holy-paladin": ("PALADIN", "Holy", "healer", "holyPaladin", "upstream", "healingPower", _HEALER),
    "protection-paladin": ("PALADIN", "Protection", "tank", "protectionPaladin", "upstream", "spellDamage",
                           _TANK + ("spellDamage",)),
    "retribution": ("PALADIN", "Retribution", "dps", "retributionPaladin", "upstream", "strength", _MELEE_STR + ("spellDamage",)),
    "shadow": ("PRIEST", "Shadow", "dps", "dpsPriest", "limited", "spellDamage", _CASTER),
    "healer-priest": ("PRIEST", "Discipline / Holy", "healer", "healerPriest", "upstream", "healingPower", _HEALER),
    "rogue": ("ROGUE", "Rogue", "dps", "rogue", "upstream", "agility", _MELEE_AGI),
    "elemental": ("SHAMAN", "Elemental", "dps", "elementalShaman", "limited", "spellDamage", _CASTER),
    "enhancement": ("SHAMAN", "Enhancement", "dps", "enhancementShaman", "limited", "strength", _MELEE_STR + ("intellect",)),
    "restoration-shaman": ("SHAMAN", "Restoration", "healer", "restorationShaman", "limited", "healingPower", _HEALER),
    "warlock": ("WARLOCK", "Warlock", "dps", "warlock", "upstream", "spellDamage", _CASTER),
    "dps-warrior": ("WARRIOR", "Arms / Fury", "dps", "dpsWarrior", "upstream", "strength", _MELEE_STR + ("offHandDps",)),
    "protection-warrior": ("WARRIOR", "Protection", "tank", "protectionWarrior", "upstream", "strength", _TANK),
}

# Playable builds: one per talent tree (two for Feral), the choice a player makes. A guide points at the
# simulation spec and the preset its built-in gear weights were measured with (tools/build_spec_guides.py).
# id -> (simulation spec id, label, talent tree index, preset or None when nothing simulates it)
GUIDES = {
    "balance": ("balance", "Balance", 0, "balance"),
    "cat": ("cat", "Feral Cat", 1, "cat"),
    "bear": ("bear", "Feral Bear", 1, "bear"),
    "restoration-druid": ("restoration-druid", "Restoration", 2, None),
    "hunter-bm": ("hunter", "Beast Mastery", 0, "hunter-turret"),
    "hunter-mm": ("hunter", "Marksmanship", 1, "hunter-mm"),
    "hunter-sv": ("hunter", "Survival", 2, "hunter-sv"),
    "mage-arcane": ("mage", "Arcane", 0, "mage-arcane"),
    "mage-fire": ("mage", "Fire", 1, "mage-fire"),
    "mage-frost": ("mage", "Frost", 2, "mage-frost"),
    "holy-paladin": ("holy-paladin", "Holy", 0, "holy-paladin"),
    "protection-paladin": ("protection-paladin", "Protection", 1, "protection-paladin"),
    "retribution": ("retribution", "Retribution", 2, "retribution"),
    "priest-disc": ("healer-priest", "Discipline", 0, "priest-disc"),
    "priest-holy": ("healer-priest", "Holy", 1, "priest-holy"),
    "shadow": ("shadow", "Shadow", 2, "shadow"),
    "rogue-assassination": ("rogue", "Assassination", 0, "rogue-assassination"),
    "rogue-combat": ("rogue", "Combat", 1, "rogue-combat"),
    "rogue-subtlety": ("rogue", "Subtlety", 2, "rogue-subtlety"),
    "elemental": ("elemental", "Elemental", 0, "elemental"),
    "enhancement": ("enhancement", "Enhancement", 1, "enhancement"),
    "restoration-shaman": ("restoration-shaman", "Restoration", 2, "restoration-shaman"),
    "warlock-affliction": ("warlock", "Affliction", 0, "warlock-wrack"),
    "warlock-demonology": ("warlock", "Demonology", 1, "warlock-demo-fire"),
    "warlock-destruction": ("warlock", "Destruction", 2, "warlock-destruction"),
    "warrior-arms": ("dps-warrior", "Arms", 0, "warrior-arms"),
    "warrior-fury": ("dps-warrior", "Fury", 1, "dps-warrior"),
    "protection-warrior": ("protection-warrior", "Protection", 2, "protection-warrior"),
}
# The build a character without talent points starts on: the common levelling choice for the class.
DEFAULT_GUIDE = {"DRUID": "cat", "HUNTER": "hunter-bm", "MAGE": "mage-frost", "PALADIN": "retribution", "PRIEST": "shadow",
                 "ROGUE": "rogue-combat", "SHAMAN": "enhancement", "WARLOCK": "warlock-affliction", "WARRIOR": "warrior-arms"}

SIMULATION_LEVELS = ("ready", "upstream", "limited", "none")

# Simulation presets: one base request each in simulation/profiles/<id>.json.
# id -> (spec id, short label). Cat and Bear are FCC's research profiles; the rest come from
# the WoWSims Forever test suites and spec presets via tools/build_sim_profiles.py.
PRESETS = {
    "cat": ("cat", "Cat"),
    "bear": ("bear", "Bear"),
    "balance": ("balance", "Balance"),
    "hunter": ("hunter", "Marksmanship (weave)"),
    "hunter-turret": ("hunter", "Beast Mastery"),
    "hunter-mm": ("hunter", "Marksmanship (ranged)"),
    "hunter-sv": ("hunter", "Survival"),
    "mage-arcane": ("mage", "Arcane"),
    "mage-fire": ("mage", "Fire"),
    "mage-frost": ("mage", "Frost"),
    "mage-ffb": ("mage", "Frostfire"),
    "holy-paladin": ("holy-paladin", "Holy Paladin"),
    "protection-paladin": ("protection-paladin", "Protection Paladin"),
    "retribution": ("retribution", "Retribution"),
    "retribution-shock": ("retribution", "Holy Shock Retribution"),
    "shadow": ("shadow", "Shadow"),
    "priest-holy": ("healer-priest", "Holy"),
    "priest-disc": ("healer-priest", "Discipline"),
    "rogue": ("rogue", "Subtlety (daggers)"),
    "rogue-assassination": ("rogue", "Assassination"),
    "rogue-combat": ("rogue", "Combat"),
    "rogue-subtlety": ("rogue", "Subtlety (Hemorrhage)"),
    "elemental": ("elemental", "Elemental"),
    "enhancement": ("enhancement", "Enhancement"),
    "restoration-shaman": ("restoration-shaman", "Restoration Shaman"),
    "warlock-affliction": ("warlock", "Affliction"),
    "warlock-wrack": ("warlock", "Affliction (Wrack)"),
    "warlock-destruction": ("warlock", "Destruction"),
    "warlock-demo-fire": ("warlock", "Demonology Fire Brand"),
    "warlock-demo-shadow": ("warlock", "Demonology Shadow Brand"),
    "dps-warrior": ("dps-warrior", "Fury"),
    "warrior-fury-2h": ("dps-warrior", "Fury (two-hander)"),
    "warrior-arms": ("dps-warrior", "Arms"),
    "protection-warrior": ("protection-warrior", "Protection Warrior"),
}
# Specs whose position behind or in front of the boss changes the result.
MELEE = frozenset({"cat", "rogue", "dps-warrior", "retribution", "enhancement"})


def spec(spec_id: str) -> dict:
    cls, label, role, field, simulation, reference, keys = SPECS[spec_id]
    return {"id": spec_id, "classFile": cls, "className": CLASSES[cls]["name"], "label": label, "role": role,
            "wowsimsField": field, "simulation": simulation, "reference": reference, "weightKeys": list(keys),
            "presets": [k for k, v in PRESETS.items() if v[0] == spec_id]}


def preset(preset_id: str) -> dict:
    spec_id, label = PRESETS[preset_id]
    return {"id": preset_id, "spec": spec_id, "classFile": SPECS[spec_id][0], "label": label}


def guide(guide_id: str) -> dict:
    spec_id, label, tree, preset_id = GUIDES[guide_id]
    return {"id": guide_id, "classFile": SPECS[spec_id][0], "spec": spec_id, "label": label, "tree": tree,
            "role": SPECS[spec_id][2], "preset": preset_id}


def specs_for(class_file: str) -> list[dict]:
    return [spec(k) for k, v in SPECS.items() if v[0] == class_file]


def default_spec(class_file: str | None) -> str:
    """The spec a character of this class starts on: the first simulated damage or tank spec, then healers."""
    rows = specs_for(class_file or "") or specs_for("DRUID")
    order = {level: i for i, level in enumerate(SIMULATION_LEVELS)}
    return min(rows, key=lambda r: (r["role"] == "healer", order[r["simulation"]]))["id"]


def fights(preset_id: str) -> list[dict]:
    """Simulated fights for a preset. Ids stay "cat-raid", "bear-tank" etc. for the Feral presets."""
    spec_id, label = PRESETS[preset_id]
    common = {"spec": preset_id, "specId": spec_id}
    if SPECS[spec_id][2] == "healer":
        # WoWSims' raid-healing setup: nine party and raid members take damage, the healer keeps them up.
        # A long fight is limited by mana (Intellect, Spirit, MP5); a short one by throughput.
        return [{"id": f"{preset_id}-raid", **common, "metric": "hps", "duration": 180,
                 "label": f"{label}: raid healing, 3 min"},
                {"id": f"{preset_id}-short", **common, "metric": "hps", "duration": 60,
                 "label": f"{label}: short fight, 1 min"}]
    if SPECS[spec_id][2] == "tank":
        return [{"id": f"{preset_id}-tank", **common, "metric": "tps", "duration": 60, "survival": "dtps",
                 "label": f"{label}: tanking a boss, 1 min"},
                {"id": f"{preset_id}-long", **common, "metric": "tps", "duration": 180, "survival": "dtps",
                 "label": f"{label}: long boss tank, 3 min"}]
    melee = spec_id in MELEE
    behind = {"front": False} if melee else {}
    rows = [{"id": f"{preset_id}-raid", **common, "metric": "dps", "duration": 180, **behind,
             "label": f"{label}: raid boss{' from behind' if melee else ''}, 3 min"}]
    if melee:
        rows.append({"id": f"{preset_id}-front", **common, "metric": "dps", "duration": 180, "front": True,
                     "label": f"{label}: boss facing you, 3 min"})
    rows.append({"id": f"{preset_id}-dungeon", **common, "metric": "dps", "duration": 60, **behind,
                 "label": f"{label}: dungeon boss, 1 min"})
    rows.append({"id": f"{preset_id}-burst", **common, "metric": "dps", "duration": 15, **behind,
                 "label": f"{label}: short burst, 15 s"})
    return rows


def registry() -> dict:
    """JSON view for the dashboard: {"classes": {...}, "specs": {...}}."""
    return {"classes": {k: {**v, "specs": [s["id"] for s in specs_for(k)]} for k, v in CLASSES.items()},
            "specs": {k: spec(k) for k in SPECS}, "presets": {k: preset(k) for k in PRESETS},
            "guides": {k: guide(k) for k in GUIDES}, "defaultGuide": dict(DEFAULT_GUIDE)}
