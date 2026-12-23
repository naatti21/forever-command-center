"""Every equippable item with a known source, for all nine classes, from the WoWSims Forever item database.

    python tools/build_gear_catalog.py path/to/forever/assets/database/db.json --commit <sha>

Writes local_bridge/dashboard/gear-catalog.json (desktop and phone) and addon/FCCResearchPack/GearCatalog.lua
(in game). The research pack stays the place for FCC's own findings; this is plain item data:
stats, who can wear it and where it comes from.

Row layout (both files): see FIELDS. Sources are "kind|place|detail" with place and detail as indexes into the
string table, 0 = none. Rows without a real level requirement (quest rewards, and rows the client lists as level 1
although the item is far stronger) get item level - 5, marked estimated.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SIDES = {"Stormpike ": 1, "Insignia of the Alliance": 1, "Sentinel's Medallion": 1, "Frostwolf ": 2, "Insignia of the Horde": 2}
OUT = ROOT / "local_bridge" / "dashboard" / "gear-catalog.json"
LUA = ROOT / "addon" / "FCCResearchPack" / "GearCatalog.lua"
FIELDS = ("id", "name", "icon", "type", "armor", "weapon", "hand", "ranged", "quality", "level", "estimated", "ilvl",
          "dps", "classes", "faction", "unique", "budget", "phase", "stats", "sources")
CLASS_IDS = {1: "WARRIOR", 2: "PALADIN", 3: "HUNTER", 4: "ROGUE", 5: "PRIEST", 7: "SHAMAN", 8: "MAGE", 9: "WARLOCK", 11: "DRUID"}
# proto Profession
PROFESSIONS = {1: "Alchemy", 2: "Blacksmithing", 3: "Enchanting", 4: "Engineering", 5: "Herbalism", 6: "Inscription",
               8: "Leatherworking", 9: "Mining", 10: "Skinning", 11: "Tailoring"}
KINDS = {"dungeon": 1, "raid": 2, "quest": 3, "crafted": 4, "drop": 5, "soldBy": 6, "reputation": 7, "pvp": 8}


def sources(item: dict, zones: dict, npcs: dict, factions: dict, raids: set):
    """[(kind, place, detail)] without duplicates, most useful kinds first."""
    out = []
    # A PvP reward is also listed under its vendor and reputation; the plain facts are "PvP" once.
    pvp = any("pvp" in s for s in item["sources"])
    for source in item["sources"]:
        kind, d = next(iter(source.items()))
        zone = zones.get(d.get("zoneId"), {})
        if kind == "drop":
            place = zone.get("name", "")
            detail = d.get("category") or npcs.get(d.get("npcId")) or d.get("otherName", "")
            instance = zone.get("instanceType")
            row = ("raid" if zone.get("id") in raids else "dungeon" if instance else "drop", place, detail)
        elif kind == "quest":
            row = ("quest", zone.get("name", ""), d.get("name", ""))
        elif kind == "crafted":
            row = ("crafted", PROFESSIONS.get(d.get("profession"), ""), "")
        elif kind == "rep":
            row = ("reputation", factions.get(d.get("repFactionId"), ""), "")
        elif kind == "soldBy":
            if pvp:
                continue
            row = ("soldBy", zone.get("name", ""), d.get("npcName", ""))
        else:
            row = ("pvp", "", "")
        if row not in out:
            out.append(row)
    return sorted(out, key=lambda r: KINDS[r[0]])


def build(db: dict, commit: str) -> dict:
    zones = {z["id"]: z for z in db["zones"]}
    npcs = {n["id"]: n["name"] for n in db["npcs"]}
    factions = {f["id"]: f["name"] for f in db["factions"]}
    raids = {z["id"] for z in db["zones"] if z.get("instanceType") == 2}
    strings, index = [""], {"": 0}

    def text(value):
        if value not in index:
            index[value] = len(strings)
            strings.append(value)
        return index[value]
    rows, dropped = [], Counter()
    for item in sorted(db["items"], key=lambda i: i["id"]):
        if not item.get("type") or not item.get("sources"):
            dropped["no slot or source"] += 1
            continue
        scale = item["scalingOptions"]["0"]
        stats = {k: v for k, v in scale.get("stats", {}).items() if v}
        dps = 0
        if item.get("weaponSpeed") and scale.get("weaponDamageMax"):
            dps = round((scale.get("weaponDamageMin", 0) + scale["weaponDamageMax"]) / 2 / item["weaponSpeed"], 1)
        ilvl, required = scale.get("ilvl", 5), item.get("reqLvl", 0)
        estimated = required < 1 or (required == 1 and ilvl > 12)
        level = max(1, min(60, ilvl - 5)) if estimated else required
        # An item only one faction's quests or vendors give is that faction's item.
        sides = {next(iter(s.values())).get("faction", 0) for s in item["sources"]}
        faction = item.get("factionRestriction") or (sides.pop() if len(sides) == 1 else 0)
        # Battleground rewards whose faction the database leaves out.
        faction = faction or next((side for name, side in SIDES.items() if item["name"].startswith(name)), 0)
        if level > 60:
            dropped["above level 60"] += 1
            continue
        found = sources(item, zones, npcs, factions, raids)
        if not found:
            dropped["no usable source"] += 1
            continue
        budget = scale.get("randPropPoints", 0) if item.get("randomSuffixOptions") else 0
        rows.append([item["id"], item["name"], item.get("icon", ""), item["type"], item.get("armorType", 0), item.get("weaponType", 0),
                     item.get("handType", 0), item.get("rangedWeaponType", 0), item["quality"], level, int(estimated),
                     ilvl, dps, item.get("classAllowlist", []), faction,
                     limit(item), budget, item["phase"], stats,
                     [[KINDS[k], text(p), text(d)] for k, p, d in found]])
    print(f"{len(rows)} items, dropped {dict(dropped)}")
    return {"source": "wowsims/forever assets/database/db.json", "commit": commit, "fields": list(FIELDS),
            "kinds": {str(v): k for k, v in KINDS.items()}, "strings": strings, "rows": rows}


def limit(item: dict) -> int:
    """How many can be worn: 0 any, 1 one of this item, else limit category * 10 + how many of that category."""
    if item.get("limitCategory"):
        return item["limitCategory"] * 10 + item.get("limitQuantity", 1)
    return 1 if item.get("unique") else 0


def lua_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def write_lua(data: dict) -> None:
    """One string per item, split only for the player's own class: 6,000+ tables would cost memory for nothing.

    id~name~type~armor~weapon~hand~ranged~quality~level~estimated~dps~classes~faction~unique~suffix~stats~sources
    """
    lines = ["-- Generated by tools/build_gear_catalog.py from the WoWSims Forever database (MIT). Do not edit.",
             "FCCGearCatalog = {commit = " + lua_string(data["commit"]) + ", strings = {"]
    lines += ["    " + lua_string(s) + "," for s in data["strings"][1:]]
    lines += ["}, rows = {"]
    for r in data["rows"]:
        row = dict(zip(FIELDS, r))
        if row["phase"] > 1:
            continue
        parts = [row["id"], row["name"], row["type"], row["armor"], row["weapon"], row["hand"], row["ranged"], row["quality"], row["level"],
                 row["estimated"], row["dps"] or 0, ",".join(CLASS_IDS[c] for c in row["classes"]), row["faction"], row["unique"],
                 1 if row["budget"] else 0, ",".join(f"{k}:{v:g}" for k, v in row["stats"].items()),
                 ",".join(":".join(map(str, s)) for s in row["sources"][:3])]
        assert "~" not in row["name"]
        lines.append("    " + lua_string("~".join(str(p) for p in parts)) + ",")
    LUA.write_text("\n".join(lines + ["}}", ""]), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("db", type=Path)
    parser.add_argument("--commit", required=True, help="wowsims/forever commit the database comes from")
    args = parser.parse_args()
    data = build(json.loads(args.db.read_text(encoding="utf-8")), args.commit)
    head = {k: v for k, v in data.items() if k != "rows"}
    # One item per line keeps diffs readable when upstream changes.
    text = json.dumps(head, ensure_ascii=False)[:-1] + ', "rows": [\n' + ",\n".join(
        json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in data["rows"]) + "\n]}\n"
    OUT.write_text(text, encoding="utf-8")
    write_lua(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
