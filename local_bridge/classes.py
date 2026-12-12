"""Classes and specs FCC knows about: one registry for the bridge, the dashboard and the addon.

Spec ids are stable keys stored in profiles ("role") and stat weights. The two Feral ids stay
"cat" and "bear" so existing saved profiles keep working.

simulation:
  ready     FCC ships a base profile and fights for this spec
  upstream  WoWSims Forever has a preset rotation and gear; FCC support is planned
  limited   WoWSims Forever simulates the spec, but its presets are thin
  none      not simulated in a useful way (healers)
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

_MELEE_AGI = ("agility", "strength", "attackPower", "hit", "crit", "haste", "expertise", "armorPen")
_MELEE_STR = ("strength", "agility", "attackPower", "hit", "crit", "haste", "expertise", "armorPen")
_CASTER = ("spellDamage", "intellect", "spirit", "hit", "crit", "haste", "spellPen")
_HEALER = ("healingPower", "intellect", "spirit", "crit", "haste")
_TANK = ("stamina", "defense", "dodge", "parry", "block", "blockValue", "armor", "bonusArmor",
         "strength", "agility", "attackPower", "hit", "expertise")

# id -> class, label, role (dps|tank|healer), WoWSims Player spec field, simulation, reference stat, weight keys
SPECS = {
    "balance": ("DRUID", "Balance", "dps", "balanceDruid", "limited", "spellDamage", _CASTER),
    "cat": ("DRUID", "Feral Cat", "dps", "feralCatDruid", "ready", "agility",
            ("agility", "strength", "attackPower", "hit", "crit", "haste", "expertise")),
    "bear": ("DRUID", "Feral Bear", "tank", "feralBearDruid", "ready", "agility",
             ("agility", "strength", "stamina", "attackPower", "hit", "crit", "expertise", "defense", "dodge", "armor", "bonusArmor")),
    "restoration-druid": ("DRUID", "Restoration", "healer", "restorationDruid", "none", "healingPower", _HEALER),
    "hunter": ("HUNTER", "Hunter", "dps", "hunter", "upstream", "agility",
               ("agility", "rangedAttackPower", "attackPower", "hit", "crit", "haste", "armorPen", "intellect")),
    "mage": ("MAGE", "Mage", "dps", "mage", "upstream", "spellDamage", _CASTER),
    "holy-paladin": ("PALADIN", "Holy", "healer", "holyPaladin", "none", "healingPower", _HEALER),
    "protection-paladin": ("PALADIN", "Protection", "tank", "protectionPaladin", "upstream", "stamina",
                           _TANK + ("spellDamage",)),
    "retribution": ("PALADIN", "Retribution", "dps", "retributionPaladin", "upstream", "strength", _MELEE_STR + ("spellDamage",)),
    "shadow": ("PRIEST", "Shadow", "dps", "dpsPriest", "limited", "spellDamage", _CASTER),
    "healer-priest": ("PRIEST", "Discipline / Holy", "healer", "healerPriest", "none", "healingPower", _HEALER),
    "rogue": ("ROGUE", "Rogue", "dps", "rogue", "upstream", "agility", _MELEE_AGI),
    "elemental": ("SHAMAN", "Elemental", "dps", "elementalShaman", "limited", "spellDamage", _CASTER),
    "enhancement": ("SHAMAN", "Enhancement", "dps", "enhancementShaman", "limited", "strength", _MELEE_STR + ("intellect",)),
    "restoration-shaman": ("SHAMAN", "Restoration", "healer", "restorationShaman", "none", "healingPower", _HEALER),
    "warlock": ("WARLOCK", "Warlock", "dps", "warlock", "upstream", "spellDamage", _CASTER),
    "dps-warrior": ("WARRIOR", "Arms / Fury", "dps", "dpsWarrior", "upstream", "strength", _MELEE_STR),
    "protection-warrior": ("WARRIOR", "Protection", "tank", "protectionWarrior", "upstream", "stamina", _TANK),
}

SIMULATION_LEVELS = ("ready", "upstream", "limited", "none")


def spec(spec_id: str) -> dict:
    cls, label, role, field, simulation, reference, keys = SPECS[spec_id]
    return {"id": spec_id, "classFile": cls, "className": CLASSES[cls]["name"], "label": label, "role": role,
            "wowsimsField": field, "simulation": simulation, "reference": reference, "weightKeys": list(keys)}


def specs_for(class_file: str) -> list[dict]:
    return [spec(k) for k, v in SPECS.items() if v[0] == class_file]


def default_spec(class_file: str | None) -> str:
    """The spec a character of this class starts on: the first simulated one, else the first listed."""
    rows = specs_for(class_file or "") or specs_for("DRUID")
    order = {level: i for i, level in enumerate(SIMULATION_LEVELS)}
    return min(rows, key=lambda r: order[r["simulation"]])["id"]


def registry() -> dict:
    """JSON view for the dashboard: {"classes": {...}, "specs": {...}}."""
    return {"classes": {k: {**v, "specs": [s["id"] for s in specs_for(k)]} for k, v in CLASSES.items()},
            "specs": {k: spec(k) for k in SPECS}}
