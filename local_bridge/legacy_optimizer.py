"""Deterministic, goal-specific WoW Forever Legacy estimates.

No WarCraft client writes, random roll guesses, or combined combat/Gold score.
Game tooltips are transcribed in GAME_DATA; rested baseline is an explicit model
assumption, and all sample inputs are editable scenario data, never observations.
"""

from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from itertools import product
from math import ceil, isfinite

LAUNCH_SPEND_CAP = 16
GAME_DATA = {
    "well_rested": "https://www.wowhead.com/forever/spell=1225478/well-rested",
    "thrill_of_adventure": "https://www.wowhead.com/forever/spell=1225472/thrill-of-adventure",
    "talented": "https://www.wowhead.com/forever/spell=1225474/talented",
    "diplomat": "https://www.wowhead.com/forever/spell=1225485/diplomat",
    "bountiful_harvest": "https://www.wowhead.com/forever/spell=1225435/bountiful-harvest",
    "gates": "https://theforeverlog.com/legacy-tree/",
    "legacy": "https://worldofwarcraft.blizzard.com/en-gb/news/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system",
    "talented_respec": "https://eu.forums.blizzard.com/en/wow/t/wow-forever-legacy-talent-respec-%E2%80%93-unnecessarily-punishing-gold-cost-with-dual-spec/647051",
}

# Only ranks/gates that the optimizer uses or accepts as already allocated.
# Metadata is checked against the Forever client calculator. All ranks cost 1.
# name: (tree, max rank, tree spend required before adding rank, prerequisite)
PERKS = {
    "well_rested": ("adventure", 5, 0, None),
    "thrill_of_adventure": ("adventure", 5, 0, None),
    "talented": ("adventure", 5, 5, ("well_rested", 5)),
    "high_alert": ("adventure", 2, 5, None),
    "field_guide": ("adventure", 3, 5, None),
    "field_medicine": ("adventure", 2, 5, None),
    "frequent_flier": ("adventure", 1, 10, ("field_guide", 3)),
    "working_overtime": ("professions", 5, 0, None),
    "bountiful_harvest": ("professions", 5, 0, None),
    "bartering": ("professions", 2, 5, None),
    "performance_bonus": ("professions", 3, 5, ("bountiful_harvest", 5)),
    "master_chef": ("professions", 5, 5, None),
    "luremaster": ("professions", 2, 5, None),
    "dedicated_study": ("professions", 1, 10, ("bartering", 2)),
    "gourmand": ("resourcefulness", 3, 0, None),
    "the_quick_and_the_dead": ("resourcefulness", 2, 0, None),
    "reinforce": ("resourcefulness", 5, 0, None),
    "diplomat": ("resourcefulness", 5, 5, None),
    "for_great_honor": ("resourcefulness", 5, 5, None),
    "permanence": ("resourcefulness", 2, 5, ("gourmand", 3)),
    "reagent_economy": ("resourcefulness", 1, 10, ("the_quick_and_the_dead", 2)),
}

SCENARIO_DEFAULTS = {
    "leveling": {
        "activity": "outdoor",
        "character_level": 25,
        "rest_hours": 48,
        "current_level_xp": 25_000,
        "initial_rested_xp": 0,
        "base_kill_xp": 10_000,
        "baseline_xp_per_hour": 20_000,
        "qualifying_killing_blows": 35,
        "measured_minutes_saved_per_thrill_rank": None,
        "measured_minutes_saved_per_talented_rank": None,
    },
    "reputation": {
        "remaining_reputation": 21_000,
        "reputation_per_action": 500,
        "minutes_per_action": 12,
        "payout_rounding": "unverified",
        "observed_payouts_by_rank": None,
    },
    "crafting": {
        "crafts_without_perk": None,
        "gold_per_craft": None,
        "expected_crafts_by_rank": None,
        "materials_per_attempt": None,
    },
    "gathering": {"base_scarce_materials": 20},
}
METRICS = {
    "leveling": "minutes_saved",
    "reputation": "minutes_saved",
    "crafting": "gold_saved",
    "gathering": "extra_scarce_materials",
}

# Deterministic preference order amongst equally effective modeled builds.
# Raise any pre-existing rank, never silently unlearn it unless allow_respec.
MODE_PERKS = {
    "leveling": ("well_rested", "thrill_of_adventure", "talented"),
    "reputation": ("gourmand", "reinforce", "the_quick_and_the_dead", "diplomat"),
    "crafting": ("working_overtime",),
    "gathering": ("bountiful_harvest",),
}


def _number(value, name, *, minimum=0, maximum=1e12, integer=False, nullable=False):
    if nullable and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if not minimum <= value <= maximum or not isfinite(value):
        raise ValueError(f"{name} is outside the permitted range")
    if integer and int(value) != value:
        raise ValueError(f"{name} must be a whole number")
    return int(value) if integer else value


def _allocation(value, budget):
    if not isinstance(value, dict) or set(value).difference(PERKS):
        raise ValueError("Current build contains an unknown Legacy perk")
    ranks = {
        perk: _number(rank, perk, maximum=PERKS[perk][1], integer=True)
        for perk, rank in value.items()
    }
    ranks = {perk: rank for perk, rank in ranks.items() if rank}
    if sum(ranks.values()) > budget or not _legal(ranks):
        raise ValueError("Current build violates a Legacy prerequisite or available point budget")
    return ranks


def _rank_path(target, starting=None):
    """Return one valid sequence of ranks, or None for an unreachable target."""
    spend = {}
    placed = dict(starting or {})
    path = []
    for perk, rank in placed.items():
        tree = PERKS[perk][0]
        spend[tree] = spend.get(tree, 0) + rank
    remaining = sum(target.values()) - sum(placed.values())
    while remaining:
        old = remaining
        for perk, rank in target.items():
            if placed.get(perk, 0) >= rank:
                continue
            tree, _, gate, prerequisite = PERKS[perk]
            if spend.get(tree, 0) < gate:
                continue
            if prerequisite and placed.get(prerequisite[0], 0) < prerequisite[1]:
                continue
            placed[perk] = placed.get(perk, 0) + 1
            spend[tree] = spend.get(tree, 0) + 1
            path.append({"perk": perk, "rank": placed[perk]})
            remaining -= 1
        if remaining == old:
            return None
    return path


def _legal(target):
    return _rank_path(target) is not None


def _parse_inputs(mode, inputs):
    if inputs is None:
        inputs = {}
    if not isinstance(inputs, dict) or set(inputs).difference(SCENARIO_DEFAULTS[mode]):
        raise ValueError("Unknown input for Legacy scenario")
    values = {**SCENARIO_DEFAULTS[mode], **inputs}
    for key, value in values.items():
        if key in ("activity","payout_rounding"):
            allowed = ("outdoor","dungeon","parked_alt") if key=="activity" else ("unverified","floor","nearest")
            if value not in allowed:
                raise ValueError(f"Invalid {key}")
            continue
        if key in ("expected_crafts_by_rank", "observed_payouts_by_rank"):
            if value is not None:
                ranks = {str(r) for r in range(0 if key=="observed_payouts_by_rank" else 1,6)}
                if not isinstance(value, dict) or set(value).difference(ranks):
                    raise ValueError(f"Invalid {key} rank inputs")
                values[key] = {r: _number(v, key, minimum=1 if key=="observed_payouts_by_rank" else 0) for r, v in value.items()}
            continue
        if key == "materials_per_attempt":
            if value is not None:
                if not isinstance(value,dict) or len(value)>20 or any(not isinstance(k,str) or not k.strip() or len(k)>80 for k in value):
                    raise ValueError("Invalid material requirements")
                values[key]={k:_number(v,key,maximum=1000000,integer=True) for k,v in value.items()}
            continue
        required_nonzero = {"character_level", "current_level_xp", "baseline_xp_per_hour", "reputation_per_action"}
        values[key] = _number(
            value,
            key,
            minimum=1 if key in required_nonzero else 0,
            maximum=60 if key == "character_level" else 1e12,
            integer=key in {"character_level", "qualifying_killing_blows"},
            nullable=SCENARIO_DEFAULTS[mode][key] is None,
        )
    return values


def _score(mode, build, x):
    if mode == "leveling":
        rank = build.get("well_rested", 0)
        thrill = build.get("thrill_of_adventure", 0)
        talented = build.get("talented", 0)
        XP = x["current_level_xp"]
        rested_rate = XP * (0.05 / 8) * (1 + 0.04 * rank)
        rested_cap = XP * 1.5 * (1 + 0.04 * rank)
        level = x["character_level"]
        pool = min(rested_cap, x["initial_rested_xp"] + x["rest_hours"] * rested_rate) if level < 60 else 0
        bonus = min(pool, x["base_kill_xp"])
        no_perk_rested_xp = min(XP * 1.5, x["initial_rested_xp"] + x["rest_hours"] * XP * 0.05 / 8)
        no_perk_bonus = min(no_perk_rested_xp, x["base_kill_xp"]) if level < 60 else 0
        qualifying = x["qualifying_killing_blows"] if level < 60 and x["activity"] != "dungeon" else 0
        # Observed time saved is input for this scenario, not inferred from spell proc/overheal rules.
        thrill_minutes = thrill * (x["measured_minutes_saved_per_thrill_rank"] or 0) if qualifying else 0
        talent_points_ahead = min(51, max(0, level - 9 + talented)) - min(51, max(0, level - 9))
        talent_minutes = talent_points_ahead * (x["measured_minutes_saved_per_talented_rank"] or 0)
        rest_minutes = (bonus - no_perk_bonus) * 60 / x["baseline_xp_per_hour"]
        return rest_minutes + thrill_minutes + talent_minutes, {
            "rested_pool_xp": pool,
            "rested_cap_xp": rested_cap if level < 60 else 0,
            "rested_xp_per_hour": rested_rate if level < 60 else 0,
            "rested_bonus_xp_used": bonus,
            "extra_rested_xp_used": bonus - no_perk_bonus,
            "rested_minutes_saved": rest_minutes,
            "thrill_kill_recovery_pct": thrill if qualifying else 0,
            "qualifying_killing_blows": qualifying,
            "thrill_minutes_saved_measured_model": thrill_minutes,
            "talent_points_ahead_at_level": talent_points_ahead,
            "talented_minutes_saved_measured_model": talent_minutes,
        }
    if mode == "reputation":
        payouts=x["observed_payouts_by_rank"] or {}
        rank=build.get("diplomat",0)
        per_action_base = Decimal(str(payouts.get("0",x["reputation_per_action"])))
        remaining = Decimal(str(x["remaining_reputation"]))
        per_action = Decimal(str(payouts[str(rank)])) if str(rank) in payouts else per_action_base*(Decimal(1)+Decimal("0.02")*rank)
        unrounded = per_action
        if rank and str(rank) not in payouts and x["payout_rounding"]!="unverified":
            rounding=ROUND_FLOOR if x["payout_rounding"]=="floor" else ROUND_HALF_UP
            per_action=max(Decimal(1),per_action.quantize(Decimal(1),rounding=rounding))
        without = ceil(remaining / per_action_base)
        actions = ceil(remaining / per_action)
        return (without - actions) * x["minutes_per_action"], {
            "reputation_per_action_unrounded": float(unrounded),
            "reputation_per_action_used": float(per_action),
            "payout_evidence": "observed" if str(rank) in payouts else x["payout_rounding"],
            "actions_without_perk": without,
            "actions_with_perk": actions,
            "actions_saved": without - actions,
        }
    if mode == "gathering":
        extra = x["base_scarce_materials"] * 0.2 * build.get("bountiful_harvest", 0)
        return extra, {
            "scarce_materials_without_perk": x["base_scarce_materials"],
            "scarce_materials_with_perk_estimate": x["base_scarce_materials"] + extra,
        }
    rank = build.get("working_overtime", 0)
    without = x["crafts_without_perk"]
    expected = (x["expected_crafts_by_rank"] or {}).get(str(rank)) if rank else without
    gold = x["gold_per_craft"]
    value = (without - expected) * gold if without is not None and expected is not None and gold is not None else None
    return value, {
        "crafts_without_perk": without,
        "expected_crafts": expected,
        "tooltip_skill_up_increase_pct": 4 * rank,
        "expected_materials": {name:amount*expected for name,amount in x["materials_per_attempt"].items()}
            if expected is not None and x["materials_per_attempt"] is not None else None,
    }


def _record(mode, build, inputs, current):
    value, details = _score(mode, build, inputs)
    return {
        "allocation": build,
        "spent": sum(build.values()),
        "value": value,
        "details": details,
        "requires_respec": any(rank > build.get(perk, 0) for perk, rank in current.items()),
    }


def simulate(mode, inputs=None, *, point_budget=1, current=None, allow_respec=False, respec_gold=None, reset_verified=False):
    """Compare legal plans for one goal, at a single point budget.

    The integer budget is total spendable per character, not unspent points.
    Omit unknown measurements or pass null, never turn them into a claimed gain.
    Alternatives are ordered by modeled benefit, ties by fewer points/respecs.
    """
    if not isinstance(mode, str) or mode not in METRICS:
        raise ValueError("Unknown Legacy optimization goal")
    if not isinstance(allow_respec, bool):
        raise ValueError("allow_respec must be true or false")
    if not isinstance(reset_verified,bool):
        raise ValueError("reset_verified must be true or false")
    quote=_number(respec_gold,"respec_gold",nullable=True)
    budget = _number(point_budget, "point_budget", maximum=LAUNCH_SPEND_CAP, integer=True)
    inputs_supplied = inputs or {}
    x = _parse_inputs(mode, inputs)
    current = _allocation({} if current is None else current, budget)
    frozen = {} if allow_respec else current
    names = MODE_PERKS[mode]
    ranges = [range(frozen.get(perk, 0), PERKS[perk][1] + 1) for perk in names]
    options = []
    for ranks in product(*ranges):
        build = {**frozen, **dict(zip(names, ranks))}
        build = {perk: rank for perk, rank in build.items() if rank}
        if sum(build.values()) <= budget and _legal(build):
            options.append(_record(mode, build, x, current))
    if allow_respec and not any(option["allocation"] == current for option in options):
        options.append(_record(mode, current, x, current))
    options.sort(key=lambda o: (
        o["value"] is None,
        -(o["value"] or 0),
        o["requires_respec"],
        o["spent"],
        tuple(-o["allocation"].get(perk, 0) for perk in names),
    ))
    best = options[0]
    baseline = _record(mode, {}, x, current)
    current_result = _record(mode, current, x, current)
    next_ranks=[]
    if current_result["spent"]<budget:
        for perk in MODE_PERKS[mode]:
            rank=current.get(perk,0)+1
            if rank>PERKS[perk][1]:
                continue
            new_build={**current,perk:rank}
            if not _rank_path(new_build,current):
                continue
            value,detail=_score(mode,new_build,x)
            delta=value-current_result["value"] if value is not None and current_result["value"] is not None else None
            option={"perk":perk,"rank":rank,"delta":delta}
            if mode=="reputation":
                option["runs_saved"]=current_result["details"]["actions_with_perk"]-detail["actions_with_perk"]
            if perk=="well_rested":
                option["extra_kill_xp_used"]=detail["rested_bonus_xp_used"]-current_result["details"]["rested_bonus_xp_used"]
                if detail["qualifying_killing_blows"]:
                    option["thrill_break_even_minutes"]=detail["rested_minutes_saved"]-current_result["details"]["rested_minutes_saved"]
            next_ranks.append(option)
    next_ranks.sort(key=lambda r:(r["delta"] is None,-(r["delta"] or 0)))
    best_next=next((r for r in next_ranks if r["delta"] is not None and r["delta"]>0),None)
    respec=None
    if best["requires_respec"]:
        net=best["value"]-current_result["value"] if best["value"] is not None and current_result["value"] is not None else None
        can_compare=quote is not None and reset_verified
        respec={"quoted_gold":quote,"verified":can_compare,"incremental_benefit":net,
                "status":"compare" if can_compare and net and net>0 else "keep_current"}
        if can_compare and mode=="crafting" and net is not None:
            respec["net_gold"]=net-quote
            if net<=quote:
                respec["status"]="keep_current"
        if can_compare and net and net>0 and mode!="crafting":
            respec["gold_per_unit_gain"]=quote/net
    warnings = []
    if mode == "reputation" and budget < 6:
        warnings.append("First Diplomat rank requires 5 other points in Resourcefulness; full rank requires at least 10 total.")
    if set(inputs_supplied) != set(SCENARIO_DEFAULTS[mode]):
        warnings.append("Omitted inputs use illustrative defaults, not observations of your character.")
    if mode == "leveling":
        warnings.append("Single-level session estimate. Rested applies to kill XP only, at 2× total; quest XP never uses the pool.")
        if x["character_level"] == 60:
            warnings.append("Level cap reached. No leveling time is credited. Compare a reputation or profession goal instead.")
        elif x["activity"] == "dungeon":
            warnings.append("Dungeon kills can use rested XP. Outdoor recovery is excluded.")
        elif x["qualifying_killing_blows"] and x["measured_minutes_saved_per_thrill_rank"] is None:
            warnings.append("Thrill restores health/mana over 10 sec per eligible outdoor killing blow. Unmeasured downtime savings are excluded.")
        if x["character_level"] < 60 and x["measured_minutes_saved_per_talented_rank"] is None:
            warnings.append("Earlier talent unlocks are shown but unmeasured speed gains are excluded; Talented does not raise the 51-point cap.")
    if mode == "reputation":
        warnings.append("Run counts are exact for the entered payout and rounding model. Unknown rounding and faction-specific restrictions may change a breakpoint.")
    if mode == "crafting":
        warnings.append("Working Overtime boosts skill-up chance, not finished item yield. Supply attempt estimates by rank; no skill-up formula is assumed.")
    if mode == "gathering":
        warnings.append("Bountiful Harvest affects Scarce materials only, not ordinary ore, skins, or herbs. Projection assumes a relative discovery chance and no saturation; yield is not guaranteed.")
    if allow_respec:
        warnings.append("A paid change needs the character's current trainer quote and verified reset availability.")
    if current.get("talented", 0) or best["allocation"].get("talented", 0):
        warnings.append("Dec 1 Blizzard support confirmed a US fix and expected an EU fix. A Dec 5 player reported success; current realm behavior and the trainer quote are not observed by FCC.")
    return {
        "mode": mode,
        "point_budget": budget,
        "recommended": best["allocation"],
        "requires_respec": best["requires_respec"],
        "metric": METRICS[mode],
        "value": best["value"],
        "details": best["details"],
        "baseline": baseline,
        "current": current_result,
        "alternatives": options[1:12],
        "rank_path": _rank_path(best["allocation"], None if best["requires_respec"] else current),
        "next_ranks":next_ranks,
        "next_rank":best_next,
        "paid_respec":respec,
        "inputs": x,
        "warnings": warnings,
    }
