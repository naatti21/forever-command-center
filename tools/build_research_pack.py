"""Compile reviewed Forever research to matching JSON and Lua data tables."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
SOURCE_COMMIT = "73c7be6725ce2e1dceea74a780b2e415022f8f64"
SOURCE = f"https://github.com/naatti21/forever-command-center/blob/{SOURCE_COMMIT}/feral-simulation-lab/"
BUILD = "1.60.1.71139"
VERSION = "2026.12.05.1"
EVIDENCE = {
    "confirmed_sim": "Vahvistettu simulaatiotulos", "screen": "Alustava seulonta",
    "theory": "Teoreettinen arvio", "live": "Live-varmennettu tieto",
    "unknown": "Tuntematon", "stale": "Mahdollisesti vanhentunut tieto",
}
RELICS = {
    220606: ("cat", "raid-rear-180", "Pitkä selustataistelu, bleed-pool APL. Dream oli Howlingia edellä tässä vertaillussa kokonaisuudessa.", "confirmed_sim"),
    22397: ("cat", "raid-front-180", "Etupuolen Claw-APL:n pieni etu Dreamiin. Johti myös erillisessä 15 s adaptive-burst-vertailussa.", "confirmed_sim"),
    272427: ("cat", "raid-rear-180", "Kilpailukykyinen Shifting Power -vaihtoehto. Dungeon-käyttö on alustava.", "confirmed_sim"),
    272428: ("bear", "raid-mt", "Raid MT: Enraged ja Ursine Twins olivat TPS:ssä käytännössä tasoissa.", "confirmed_sim"),
    23198: ("bear", "dungeon-pack", "Johti Mission 006:n simuloidussa dungeon-packissa.", "confirmed_sim"),
    279251: ("bear", "raid-mt", "Raidimateriaalia vaativa vaihtoehto Enraged Idolille.", "confirmed_sim"),
}
MATERIAL_IDS = {
    "Large Brilliant Shard": 14344, "Greater Eternal Essence": 16203, "Illusion Dust": 16204,
    "Star Wood": 11291,
}


def load(name):
    return json.loads((RESEARCH / name).read_bytes())


def compact(row, keys):
    return {key: row[key] for key in keys if row.get(key) is not None}


def route(source, category, zone=None, npc=None):
    kind, detail = next(iter(source.items()))
    keys = ("id", "name", "npcId", "npcName", "zoneId", "spellId", "profession", "faction", "difficulty",
            "repLevel", "repFactionId", "rank", "currencyId", "currencyCount", "requiresProfession")
    fields = compact(detail, keys) if isinstance(detail, dict) else {}
    return {"category": category, "kind": kind, **fields,
            **({"zone": zone} if zone else {}), **({"npc": npc} if npc else {})}


def build():
    catalog = load("mission-005/gear-universe.json")
    smart = load("mission-005/smart-bis.json")
    relics = load("mission-006/relic-universe.json")
    lock = load("mission-006/ENGINE_LOCK.json")
    assert lock["game_build"] == relics["client_item_build"] == catalog["game_build"] == BUILD
    gear = {row["id"]: row for row in catalog["items"]}
    items, indexes = {}, defaultdict(list)

    def card(item_id, mission, raw=None):
        if item_id in items:
            return items[item_id]
        source = gear.get(item_id, {})
        raw = raw or source["raw"]
        routes = [route(r["source"], r["category"], r.get("zone_name"), r.get("npc_name"))
                  for r in source.get("routes", []) if isinstance(r.get("source"), dict) and r["source"]]
        if not routes:
            routes = [route(r, next(iter(r))) for r in raw.get("sources", []) if r]
        supplemental = source.get("source_supplement") or {}
        entry = {"id": item_id, "name": raw["name"], "mission": mission,
                 "slot": catalog["item_types"].get(str(raw.get("type")), "Unknown"),
                 "routes": routes, "uses": {}, "ranking": [],
                 **compact(raw, ("icon", "quality", "reqLvl", "setName", "unique", "limitCategory")),
                 **compact(supplemental, ("binding", "reagents")),
                 "source": f"https://www.wowhead.com/forever/item={item_id}"}
        items[item_id] = entry
        return entry

    progression = load("mission-003/gear-progression.json")
    for level in progression["profiles"]:
        for item in level["recommended"]:
            if item["id"] in gear:
                entry = card(item["id"], 3)
                entry.setdefault("leveling", level["level"])
                for acquisition in entry["routes"]:
                    if acquisition.get("zone") and acquisition["category"] == "dungeon":
                        indexes[acquisition["zone"]].append(entry["id"])

    for role in ("cat", "bear"):
        for profile in smart[role]["profiles"]:
            for item in profile["gear"]["items"]:
                if item.get("id") in gear:
                    entry = card(item["id"], 5)
                    entry["uses"][role] = "Mission 005:n verratun level 60 -kokonaisuuden osa."
        with (RESEARCH / f"mission-005/{role}-slot-ranking.csv").open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source):
                if not row["item"].isdigit() or int(row["item"]) not in gear:
                    continue
                entry = card(int(row["item"]), 5)
                entry["uses"].setdefault(role, "Mission 005:n testattu level 60 -slottiehdokas.")
                entry["ranking"].append({"role": role, "context": row["context"], "slot": row["slot"],
                    "rank": int(row["rank_by_dps_or_tps"]), "metric": "DPS" if role == "cat" else "TPS",
                    "evidence": "confirmed_sim" if row["stage"] == "holdout" else "screen",
                    "run": row["run"], "enchantID": int(row["enchant"]) if row["enchant"] else 0,
                    "suffixID": int(row["suffix"]) if row["suffix"] else 0})

    for dungeon in load("mission-005/dungeon-roadmap.json")["dungeons"]:
        for target in dungeon["targets"]:
            entry = card(target["item_id"], 5)
            indexes[dungeon["dungeon"]].append(entry["id"])
            for role in target["roles"]:
                entry["uses"].setdefault(role, "Missio 005:n dungeon-hankintakohde.")

    for relic in relics["items"]:
        raw = relic["item"]
        entry = card(raw["id"], 6, raw)
        entry.update(compact(relic["review"], ("binding", "skill_to_craft", "recipe", "price_real", "effect", "skill_to_equip", "mechanism", "when")))
        if relic["review"].get("materials"):
            entry["reagents"] = relic["review"]["materials"]
        entry["mission"] = 6
        if raw["id"] in RELICS:
            role, context, use, evidence = RELICS[raw["id"]]
            entry["uses"] = {role: use}
            entry["finding"] = {"role": role, "context": context, "evidence": evidence}
        if raw["id"] == 220606:
            entry["recipeSource"] = "Alynsia; reseptin saatavuus, maine- ja Favor-vaatimukset tarkistettava."
        for r in entry["routes"]:
            if r.get("zone") and r["category"] == "dungeon":
                indexes[r["zone"]].append(entry["id"])

    for role, metric in (("cat", "DPS"), ("bear", "TPS")):
        with (RESEARCH / f"mission-006/{role}-relic-ranking.csv").open(encoding="utf-8", newline="") as source:
            for row in csv.DictReader(source):
                if not row["item_id"].isdigit() or int(row["item_id"]) not in items:
                    continue
                if row["stage"] != "holdout" and row["context"] not in ("dungeon-single-60", "dungeon-three-30"):
                    continue
                item = items[int(row["item_id"])]
                item.setdefault("relicTrials", []).append({"role": role, "context": row["context"], "apl": row["apl"],
                    "metric": metric, "value": round(float(row["dps" if role == "cat" else "threat"]), 2),
                    "evidence": "confirmed_sim" if row["stage"] == "holdout" else "screen", "run": row["run"]})

    for item in items.values():
        roles = set(item["uses"])
        item["keeper"] = "SHARED TARGET" if len(roles) == 2 else next(iter(roles)).upper()+" TARGET" if roles else "UNKNOWN"
        item["horizon"] = ("raid" if item.get("when") in ("raid_boE", "raid_craft") or item["id"] == 279251
                           else "leveling" if "leveling" in item and not roles else "pre-raid")
    for item in items.values():
        roles = set(item["uses"])
        peers = {other["id"] for other in items.values() if other["id"] != item["id"] and other["slot"] == item["slot"]
                 and roles and roles == set(other["uses"]) and item["horizon"] == other["horizon"]}
        item["alternatives"] = sorted(peers)[:4]
    for name, item_id in MATERIAL_IDS.items():
        items[item_id] = {"id": item_id, "name": name, "mission": 6, "slot": "Material", "keeper": "PROFESSION MATERIAL",
                          "uses": {}, "horizon": "pre-raid", "routes": [], "alternatives": [], "ranking": [],
                          "source": f"https://www.wowhead.com/forever/item={item_id}"}

    paths = {key: [compact(step, ("character_level", "talent_id", "name", "rank", "after")) for step in path]
             for key, path in load("mission-003/leveling-paths.json")["paths"].items()
             if key in ("mixed", "cat-endgame", "bear-endgame")}
    comparisons = load("mission-006/relic-head-to-head.json")["rows"]
    sources = {"1": "RESEARCH_LOG.md", "2": "mission-002/TALENT_RESEARCH.md",
               "3": "mission-003/", "4": "mission-004/", "5": "mission-005/",
               "6": "mission-006/MISSION_006_REPORT.md"}
    manifest = {"schemaVersion": 1, "version": VERSION, "gameBuild": BUILD, "engineCommit": lock["engine_commit"],
                "mission005Engine": smart["engine_commit"], "sourceCommit": SOURCE_COMMIT,
                "updatedAt": "2026-12-05", "missions": [1, 2, 3, 4, 5, 6],
                "sources": {m: (SOURCE.replace("/blob/", "/tree/") if path.endswith("/") else SOURCE) + path for m, path in sources.items()}}
    findings = [
        {"mission": 1, "evidence": "confirmed_sim", "role": "cat", "text": "Furor 5 / Shred voitti selustavertailussa Furor 3:n kolmella gear-profiililla. Facing muuttaa buildien järjestystä."},
        {"mission": 2, "evidence": "confirmed_sim", "role": "cat", "text": "Talenttiarvo riippuu rotaatiosta, hyökkäyskulmasta ja muista pisteistä. Staattinen painotaulukko ei kuvaa kaikkia profiileja."},
        {"mission": 3, "evidence": "theory", "text": "Feral Hybrid -levutuspolku on pelidataan perustuva reitti. Leveling-DPS:ää ei mitattu."},
        {"mission": 4, "evidence": "stale", "text": "Patchin jälkeen talentti-, esine- ja moottorierot on tarkistettava ennen vanhan tuloksen soveltamista."},
        {"mission": 5, "evidence": "screen", "text": "Slot-ranking koskee kontekstia, enchantia, suffixin variaatiota ja vertailusettiä. Bearin TPS-järjestys ei ole survivability-ranking."},
        {"mission": 6, "evidence": "screen", "role": "cat", "text": "Howling on alustava dungeon-vaihtoehto. Etu edellyttää Shifting Powerin käyttöä."},
        {"mission": 6, "evidence": "confirmed_sim", "role": "cat", "text": "Feralheart 4p -kontekstissa Dreamin lisähyöty muuttui −0,87 ± 0,30 DPS verrattuna 3p-kontekstiin. Bracer-vaihto muuttaa myös statseja."},
        {"mission": 6, "evidence": "unknown", "text": "Tier 1:n kokonaisjärjestys, Grovekeeper Rage 3p/5p ja Dreamin equip professionin poistamisen jälkeen odottavat varmennusta."},
    ]
    return {"manifest": manifest, "evidence": EVIDENCE, "items": [items[k] for k in sorted(items)],
            "dungeons": [{"name": name, "items": sorted(set(ids))} for name, ids in sorted(indexes.items())],
            "talentPaths": paths, "relicComparisons": comparisons, "findings": findings}


def lua(value):
    if isinstance(value, dict):
        return "{" + ",".join(f"[{lua(key)}]={lua(val)}" for key, val in sorted(value.items()) if val is not None) + "}"
    if isinstance(value, list):
        return "{" + ",".join(map(lua, value)) + "}"
    if value is None:
        return "nil"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def artifacts(pack):
    def encoded(obj):
        return (json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2) + "\n").encode()

    data = b"-- Generated by tools/build_research_pack.py\nFCCResearchPackData = " + lua(pack).encode() + b"\n"
    manifest = {**pack["manifest"], "itemCount": len(pack["items"]), "dungeonCount": len(pack["dungeons"]),
                "dataSha256": hashlib.sha256(data).hexdigest()}
    return {ROOT / "RESEARCH_PACK_MANIFEST.json": encoded(manifest),
            RESEARCH / "research-pack.json": encoded(pack),
            ROOT / "addon/FCCResearchPack/ResearchData.lua": data}


def zip_addons(filename, directories):
    with ZipFile(filename, "w") as archive:
        for directory in directories:
            for file in sorted(directory.iterdir()):
                entry = ZipInfo(f"{directory.name}/{file.name}", (2026, 12, 5, 0, 0, 0))
                archive.writestr(entry, file.read_bytes(), compress_type=ZIP_DEFLATED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--zip", action="store_true")
    args = parser.parse_args()
    for path, data in artifacts(build()).items():
        if args.check:
            if not path.exists() or path.read_bytes() != data:
                parser.exit(1, f"Out of date: {path.name}\n")
        else:
            path.write_bytes(data)
    if args.zip:
        pack = ROOT / "addon/FCCResearchPack"
        zip_addons(ROOT / "dist/FCC-Addon-0.2.0.zip", [ROOT / "addon/ForeverCommandCenter", pack])
        zip_addons(ROOT / f"dist/FCC-Research-Pack-{VERSION}.zip", [pack])


if __name__ == "__main__":
    main()
