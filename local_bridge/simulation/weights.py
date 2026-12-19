"""Stat weights by paired finite differences: the build once as is and once per stat with a
bonus, all on the same seeds, so most of the noise cancels.

Weights are per point of each stat, scaled so the spec's reference stat = 1 (Agility for Feral,
Strength for plate DPS, spell damage for casters, healing power for healers), as Pawn and most players read them.
"""
from __future__ import annotations

import math
from statistics import fmean, stdev

from ..classes import CLASSES, SPECS
from .race import paired

NUM_STATS = 40  # proto Stat enum size in WoWSims Forever

# (key, label, proto Stat index, bonus added, Pawn token)
STATS = {
    "strength": ("Strength", 0, 25, "Strength"),
    "agility": ("Agility", 1, 25, "Agility"),
    "stamina": ("Stamina", 2, 25, "Stamina"),
    "intellect": ("Intellect", 3, 25, "Intellect"),
    "healingPower": ("Healing power", 4, 50, "Healing"),
    "spellDamage": ("Spell damage", 5, 25, "SpellDamage"),
    "spellPen": ("Spell penetration", 12, 25, "SpellPenetration"),
    "spirit": ("Spirit", 13, 25, "Spirit"),
    "attackPower": ("Attack power", 14, 50, "Ap"),
    "rangedAttackPower": ("Ranged attack power", 15, 50, "Rap"),
    "hit": ("Hit rating", 17, 15, "HitRating"),
    "crit": ("Crit rating", 18, 15, "CritRating"),
    "haste": ("Haste rating", 19, 15, "HasteRating"),
    "armorPen": ("Armor penetration", 20, 15, "ArmorPenetration"),
    "expertise": ("Expertise rating", 21, 15, "ExpertiseRating"),
    "defense": ("Defense rating", 22, 15, "DefenseRating"),
    "block": ("Block rating", 23, 15, "BlockRating"),
    "blockValue": ("Block value", 24, 25, "BlockValue"),
    "dodge": ("Dodge rating", 25, 15, "DodgeRating"),
    "parry": ("Parry rating", 26, 15, "ParryRating"),
    "armor": ("Armor", 27, 300, "Armor"),
    "bonusArmor": ("Bonus armor", 28, 300, "BonusArmor"),
    "mp5": ("Mana per 5 s", 31, 10, "Mp5"),
}
BY_SPEC = {k: v[6] for k, v in SPECS.items()}
REFERENCE = {k: v[5] for k, v in SPECS.items()}


def bonus_vector(index: int, amount: float) -> list[float]:
    stats = [0.0] * NUM_STATS
    stats[index] = float(amount)
    return stats


def stat_weights(engine, context, config, gear, *, iterations=20000, block=5000, base_seed=301, log=None) -> dict:
    """Return {"metric", "base", "rows": [{key,label,perPoint,ci95,weight,weightCi95,pawn}], "pawn"}.

    Each row's perPoint is the metric gained per point of the stat; ci95 is the paired 95% half-width.
    Bear contexts also report how damage taken (dtps) moves per point.
    """
    metric = context["metric"]
    spec_id = context.get("specId", context["spec"])
    keys = BY_SPEC[spec_id]
    blocks = max(1, math.ceil(iterations / block))

    def series(extra, label):
        ctx = dict(context, bonusStats=extra) if extra else context
        out = {}
        for b in range(blocks):
            if log:
                log(f"{label} · {(b + 1) * block:,} iterations")
            sample = engine.run(ctx, config, gear, base_seed + b, block)
            for name, values in sample.metrics.items():
                out.setdefault(name, []).extend(values)
        return out

    base = series(None, "Baseline")
    rows = []
    for key in keys:
        label, index, amount, pawn = STATS[key]
        moved = series(bonus_vector(index, amount), f"+{amount} {label}")
        d, se = paired(moved[metric], base[metric])
        row = {"key": key, "label": label, "index": index, "bonus": amount, "perPoint": d / amount, "ci95": 1.96 * se / amount, "pawn": pawn}
        if context.get("survival") and context["survival"] in base:
            sd, sse = paired(moved[context["survival"]], base[context["survival"]])
            row["survivalPerPoint"] = sd / amount
            row["survivalCi95"] = 1.96 * sse / amount
        rows.append(row)
    reference = REFERENCE[spec_id]
    ref = next((r["perPoint"] for r in rows if r["key"] == reference), 0.0)
    for row in rows:
        row["weight"] = row["perPoint"] / ref if ref > 0 else None
        row["weightCi95"] = row["ci95"] / ref if ref > 0 else None
    values = base[metric]
    return {"metric": metric, "base": fmean(values),
            "baseCi95": 1.96 * stdev(values) / math.sqrt(len(values)) if len(values) > 1 else 0.0,
            "iterations": len(values), "reference": reference, "rows": rows}


def pawn_string(name: str, rows: list[dict], spec: str = "cat") -> str:
    """Pawn import text, e.g. ( Pawn: v1: "FCC Cat": Class=Druid, Agility=1.00, ... )."""
    class_name = CLASSES[SPECS[spec][0]]["name"]
    safe = "".join(ch for ch in name if ch.isalnum() or ch in " -_()").strip()[:40] or "FCC"
    parts = [f"{r['pawn']}={max(r['weight'], 0):.2f}" for r in rows if r.get("weight") is not None and r["weight"] > 0.005]
    return f'( Pawn: v1: "{safe}": Class={class_name}, ' + ", ".join(parts) + " )"
