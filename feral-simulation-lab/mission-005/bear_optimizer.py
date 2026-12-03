"""Rajattu Bear-haku. Arkistossa ovat alkuperäinen pyyntö ja CLI:n koko JSON-tulos."""
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, replace
from functools import lru_cache
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile
import time

from runtime import engine
from talents import TREE

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
RUNS = HERE / "bear-runs"
SCREEN, CONFIRM, HOLDOUT = 168011, 268011, 368011
BASE = "050022-5023030212310112501-055"
# HPS, cadence and all enemy parameters are scenario inputs, not measured bosses.
CONTEXTS = {
    "raid-mt": dict(seconds=60, level=63, mobs=1, damage=2601, speed=2, hps=650, cadence=2, mob="Demon"),
    "heavy-mt": dict(seconds=30, level=63, mobs=1, damage=4100, speed=2.4, hps=650, cadence=3, mob="Demon"),
    "healer-gap": dict(seconds=60, level=63, mobs=1, damage=2601, speed=2, hps=500, cadence=3.5, mob="Demon"),
    "ot-idle": dict(seconds=60, level=63, mobs=1, damage=0, speed=2, hps=0, cadence=0, mob="Demon"),
    "ot-active": dict(seconds=15, level=63, mobs=1, damage=2601, speed=2, hps=650, cadence=2, mob="Demon"),
    "dungeon-st": dict(seconds=30, level=62, mobs=1, damage=1700, speed=2, hps=450, cadence=2, mob="Humanoid"),
    "dungeon-pack": dict(seconds=30, level=61, mobs=3, damage=1100, speed=2, hps=650, cadence=2.5, mob="Humanoid"),
}
ARMOR = "feralheart"
DUNGEON = "dungeon-quest"
THREAT = "offense"
SEEDS = {"screen": (1000, SCREEN), "confirm": (20000, CONFIRM), "holdout": (20000, HOLDOUT)}


@dataclass(frozen=True, order=True)
class Config:
    gear: str = ARMOR
    build: str = BASE
    enchant: int = 8721
    apl: str = "lacerate"
    bonus_stat: int = -1
    bonus_delta: int = 0


@lru_cache(maxsize=1)
def source():
    return engine.load(LAB / "mission-003/evidence/bear-sheet-inputs.json")["bear.bear"]


@lru_cache(maxsize=1)
def db():
    return {i["id"]: i for i in engine.load(engine.SOURCE / "assets/database/db.json")["items"]}


def shift(build, changes):
    ranks = list(TREE.decode(build))
    for talent, delta in changes.items():
        ranks[TREE.by_key[talent]] += delta
    assert TREE.legal(ranks, full=True), (build, changes)
    return TREE.encode(ranks)


REACTION = shift(BASE, {"rendAndTear": -5, "naturalReaction": 5})
FRENZY = shift(BASE, {"bloodFrenzy": 1, "thickHide": -1})
LOW_ARMOR = shift(BASE, {"thickHide": -3, "furor": 3})
LOW_STA = shift(BASE, {"heartOfTheWild": -1, "naturesFocus": 1})
LOW_DODGE = shift(BASE, {"feralSwiftness": -2, "furor": 2})


def set_slot(items, slot, item_id):
    orig = items[slot]
    items[slot] = {"id": item_id}
    if "enchant" in orig:
        items[slot]["enchant"] = orig["enchant"]


def equipment(config):
    gear = deepcopy(engine.only_player(source()["raid"])["equipment"])
    items = gear["items"]
    for slot, item in {3:13340, 7:13252, 12:18370, 13:11810}.items():
        set_slot(items, slot, item)
    if config.gear in (DUNGEON, "dungeon-maul", "dungeon-aggressive"):
        for slot, item in {0:13404, 2:12082, 4:14637, 5:270124, 8:11821, 9:12553}.items():
            set_slot(items, slot, item)
    if config.gear in (THREAT, "mixed", "dungeon-aggressive"):
        for slot, item in {11:17713, 12:13965, 13:280065, 14:18420}.items():
            set_slot(items, slot, item)
    if config.gear == THREAT:
        for slot, item in {0:226792, 2:226790, 6:15063, 8:15062, 9:226794}.items():
            set_slot(items, slot, item)
    if config.gear == "dungeon-maul":
        set_slot(items, 14, 18420)
    if config.gear == "balanced":
        for slot, item in {12:13965, 14:18420}.items():
            set_slot(items, slot, item)
    items[14]["enchant"] = config.enchant
    assert config.gear in {ARMOR, THREAT, DUNGEON, "mixed", "balanced", "dungeon-maul","dungeon-aggressive"}
    equipped = [i["id"] for i in items if i]
    assert len(set(equipped)) == len(equipped)
    for it in items:
        if it:
            item = db()[it["id"]]
            assert item.get("sources") and item.get("reqLvl",0)<=60 and item.get("armorType",0)<=2
            assert not item.get("classAllowlist") or 11 in item["classAllowlist"]
            assert not it.get("randomSuffix") or it["randomSuffix"] in item["randomSuffixOptions"]
    return gear


def payload(config, context, stage):
    req = deepcopy(source())
    cfg = CONTEXTS[context]
    p = engine.only_player(req["raid"])
    p.update(name="Bear", talentsString=config.build, equipment=equipment(config))
    assert TREE.legal(TREE.decode(config.build), full=True)
    p["healingModel"].update(hps=cfg["hps"], cadenceSeconds=cfg["cadence"], burstWindow=6)
    if config.bonus_stat >= 0:
        values = [0]*40
        values[config.bonus_stat] = config.bonus_delta
        p["bonusStats"] = {"stats": values}
    if context.startswith("dungeon"):
        req["raid"]["buffs"] = {"markOfTheWild": True, "powerWordFortitude": True}
        req["raid"]["debuffs"] = {}
        req["raid"]["parties"][0]["buffs"] = {}
        p["buffs"] = {}
    if config.apl in ("swipe", "maul"):
        rows = p["rotation"]["priorityList"]
        spell = 9908 if config.apl == "swipe" else 9881
        index = next(j for j,r in enumerate(rows) if r["action"].get("castSpell",{}).get("spellId",{}).get("spellId")==spell)
        moved = rows.pop(index)
        moved["action"]["condition"] = {"cmp":{"lhs":{"currentRage":{}}, "op":"OpGe", "rhs":{"const":{"val":"20"}}}}
        moved["notes"] = "Swipe each available global at 20 rage" if spell==9908 else "Queue Maul from 20 rage"
        idx = next(j for j,r in enumerate(rows) if r["action"].get("castSpell",{}).get("spellId",{}).get("spellId")==1235827)
        rows.insert(idx,moved)
    else:
        assert config.apl=="lacerate"
    n, seed = SEEDS[stage]
    req["simOptions"].update(iterations=n, randomSeed=str(seed), isTest=True, saveAllValues=True)
    t = req["encounter"]["targets"][0]
    t.update(level=cfg["level"], minBaseDamage=cfg["damage"], swingSpeed=cfg["speed"],
             canCrush=cfg["level"]>=63, parryHaste=cfg["level"]>=63, mobType="MobType"+cfg["mob"])
    if context == "ot-idle":
        t.update(tankIndex=-1, secondTankIndex=-1)
    if context.startswith("dungeon"):
        t["stats"][-1] = 3000
    req["encounter"].update(duration=cfg["seconds"], targets=[dict(deepcopy(t), name=f"{cfg['mob']}-{n+1}") for n in range(cfg["mobs"])])
    return req


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(name, data):
    engine.write(HERE / name, data)


def archive(path, request):
    start = time.monotonic()
    with tempfile.TemporaryDirectory() as scratch:
        infile, outfile = Path(scratch)/"request.json", Path(scratch)/"result.json"
        infile.write_bytes(engine.bytes_json(request))
        proc = subprocess.run([engine.CLI,"sim","--infile",infile,"--outfile",outfile], check=True,
                              capture_output=True, timeout=600, env={**os.environ,"GOMAXPROCS":"1"})
        result = engine.load(outfile)
        if result.get("error") or result.get("errorResult"):
            raise ValueError(result.get("error") or result["errorResult"])
        # Encode duplicate allValues arrays once; restore exactly with expand_values.
        arrays = {}
        def pack(obj):
            if isinstance(obj, dict):
                if "allValues" in obj:
                    seq = obj["allValues"]
                    key = sha(engine.bytes_json(seq))
                    arrays.setdefault(key,seq)
                    obj["allValues"] = {"samples": key}
                for value in obj.values():
                    pack(value)
            elif isinstance(obj, list):
                for value in obj:
                    pack(value)
        pack(result)
        record = {"engine_commit":engine.LOCK["engine_commit"], "game_patch":engine.LOCK["game_patch"],
                  "request":request,"result":result,"all_values":arrays,"stderr":proc.stderr.decode(),
                  "wall_seconds":time.monotonic()-start}
        temp = path.with_suffix(".tmp")
        temp.write_bytes(gzip.compress(engine.bytes_json(record),compresslevel=2,mtime=0))
        temp.replace(path)


def read(run):
    with gzip.open(RUNS / (run+".json.gz"),"rt") as file:
        return json.load(file)


def expand_values(record):
    def walk(obj):
        if isinstance(obj, dict):
            if obj.keys()=={"samples"}:
                return record["all_values"][obj["samples"]]
            return {k:walk(v) for k,v in obj.items()}
        return [walk(x) for x in obj] if isinstance(obj,list) else obj
    return walk(record["result"])


def measurements(data, metric):
    return data["all_values"][engine.only_player(data["result"]["raidMetrics"])[metric]["allValues"]["samples"]]


def wilson(p, n):
    z=1.959963984540054
    den=1+z*z/n
    center=(p+z*z/(2*n))/den
    width=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0,center-width), min(1,center+width)]


def quantile(values, q):
    v=sorted(values)
    return v[min(len(v)-1, math.ceil(len(v)*q)-1)]


def assess(config, context, stage):
    req = payload(config, context, stage)
    run = sha(engine.LOCK["engine_commit"].encode()+b"\x00"+engine.bytes_json(req))
    path = RUNS / (run+".json.gz")
    if not path.exists():
        archive(path,req)
    data = read(run)
    unit = engine.only_player(data["result"]["raidMetrics"])
    n = req["simOptions"]["iterations"]
    p = unit["chanceOfDeath"]
    vals = {"death_probability":p, "death_ci95":wilson(p,n)}
    for metric, field in (("tps","threat"), ("dps","dps"), ("dtps","dtps"), ("tmi","tmi")):
        v=unit[field]
        assert len(measurements(data,field))==n
        vals.update({metric:v["avg"], metric+"_ci95_half":1.96*v["stdev"]/math.sqrt(n)})
    vals["tps_sd"]=unit["threat"]["stdev"]
    vals["tps_p05"]=quantile(measurements(data,"threat"),.05)
    vals["tmi_p95"]=quantile(measurements(data,"tmi"),.95)
    rage=[r for r in unit["resources"] if r["type"]=="ResourceTypeRage" and r["gain"]>0]
    heals=[r for r in unit["resources"] if r["id"].get("otherId")=="OtherActionHealingModel"]
    dur=req["encounter"]["duration"]
    vals.update(rage_gained=sum(r["actualGain"] for r in rage)/n, rage_wasted=sum(r["gain"]-r["actualGain"] for r in rage)/n,
                healer_effective_hps=sum(r["actualGain"] for r in heals)/(n*dur),
                healer_attempted_hps=sum(r["gain"] for r in heals)/(n*dur))
    swings=[]
    for target in data["result"]["encounterMetrics"]["targets"]:
        for action in target["actions"]:
            if action["id"].get("otherId")=="OtherActionAttack":
                swings.extend(t for t in action["targets"] if t["unitIndex"]==unit["unitIndex"])
    outcomes=("hits","crits","crushes","glances","dodges","parries","blocks","blockedCrits","misses")
    attempts=sum(t.get(k,0) for t in swings for k in outcomes)
    avoided=sum(t.get(k,0) for t in swings for k in ("dodges","parries","misses"))
    maxima=[d["max"] for t in swings for d in t.get("ranges",{}).values() if d.get("max",0)>0]
    vals.update(enemy_swings_per_fight=attempts/n,
                observed_enemy_swing_avoidance=avoided/attempts if attempts else None,
                largest_observed_enemy_white_hit=max(maxima,default=None))
    threats=Counter()
    for action in unit["actions"]:
        for t in action["targets"]:
            if t["threat"] and t["unitIndex"]!=unit["unitIndex"]:
                threats[t["unitIndex"]] += t["threat"]/(n*dur)
    vals["tps_by_enemy_from_actions"]=dict(sorted(threats.items()))
    p = engine.only_player(req["raid"])
    uid = f"{config.gear}/{config.build}/{config.enchant}/{config.apl}"
    if config.bonus_stat >= 0:
        uid += f"/stat-{config.bonus_stat}+{config.bonus_delta}"
    return dict(configuration=uid, family=config.gear, context=context, stage=stage, equipment=p["equipment"],
                talents=config.build, apl=config.apl, enchant=config.enchant, run=run, seed=req["simOptions"]["randomSeed"],
                iterations=n, metrics=vals, wall_seconds=data["wall_seconds"])


def frontier(rows):
    # Point estimates; CI comparisons are independent outputs.
    def dominates(a,b):
        aa,bb=a["metrics"],b["metrics"]
        v=[aa["tps"]-bb["tps"], bb["dtps"]-aa["dtps"], bb["death_probability"]-aa["death_probability"]]
        return min(v)>=0 and max(v)>0
    return [r for r in rows if not any(dominates(c,r) for c in rows)]


def delta(aa,bb, metric):
    a,b=read(aa["run"]),read(bb["run"])
    assert aa["seed"]==bb["seed"] and aa["context"]==bb["context"] and aa["iterations"]==bb["iterations"]
    values=[x-y for x,y in zip(measurements(a,metric),measurements(b,metric),strict=True)]
    return dict(mean=statistics.mean(values), ci95_half=1.96*statistics.stdev(values)/math.sqrt(len(values)))


def interactions(corners,field):
    # q11 - q10 - q01 + q00, paired by iteration.
    vals=[measurements(read(x["run"]),field) for x in corners]
    assert len({(r["seed"], r["iterations"], r["context"]) for r in corners})==1
    dif=[d-c-b+a for a,b,c,d in zip(*vals,strict=True)]
    return {"mean":statistics.mean(dif),"ci95_half":1.96*statistics.stdev(dif)/math.sqrt(len(dif))}


def character_sheets(rows):
    # Compile Mission 003's ComputeStats exporter against exactly this engine.
    env={**os.environ, "GOCACHE":str(LAB/".engine/cache"),"GOMODCACHE":str(LAB/".engine/modules"),
         "GOPATH":str(LAB/".engine/gopath"),"GOTOOLCHAIN":"local","GOMAXPROCS":"1","GOAMD64":"v2","CGO_ENABLED":"0"}
    unique={}
    profiles={}
    for cfg,ctx,stage in rows:
        key=(cfg.gear, cfg.build, cfg.enchant, cfg.bonus_stat, cfg.bonus_delta, ctx)
        if key not in unique:
            i=str(len(profiles))
            unique[key]=i
            profiles[i]=payload(cfg,ctx,"screen")
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        f=tmp/"sheets.json"
        f.write_bytes(engine.bytes_json(profiles))
        out=subprocess.check_output([LAB/".engine/go/bin/go","run","-mod=readonly","-tags=with_db",
                   LAB/"mission-003/bear_sheet.go",f],cwd=engine.SOURCE,env=env)
        sheets=json.loads(out)
    for (cfg,ctx,stage),row in rows.items():
        row["metrics"].update(sheets[unique[cfg.gear,cfg.build,cfg.enchant,cfg.bonus_stat,cfg.bonus_delta,ctx]])


def run():
    assert engine.load(HERE/"gate/replays.json")["status"]=="pass"
    engine.verify()
    RUNS.mkdir(exist_ok=True)
    rows={}
    def test(cfg,ctx="raid-mt",stage="screen"):
        key=cfg,ctx,stage
        if key not in rows:
            rows[key]=assess(*key)
            if len(rows)%15==0:
                print(len(rows),ctx,stage,flush=True)
        return rows[key]
    # Keep resource, mitigation and threat alternatives through each stage.
    seeds=[Config(gear=g, build=b, enchant=e, apl=a) for g in (ARMOR,DUNGEON,THREAT,"mixed")
           for b in (BASE,REACTION,FRENZY) for e,a in ((8721,"lacerate"),(2646,"maul"))]
    for cfg in seeds:
        test(cfg)
    # Beam from each independent family; optimize armor/trinket/weapon packages and spell priority jointly.
    beam=[]
    for g in (ARMOR,DUNGEON,THREAT,"mixed"):
        group=[cfg for cfg in seeds if cfg.gear==g]
        beam += [max(group,key=lambda c:test(c)["metrics"]["tps"]), min(group,key=lambda c:test(c)["metrics"]["dtps"])]
    for cfg in sorted(set(beam)):
        gnext={ARMOR:"balanced",DUNGEON:"dungeon-maul",THREAT:"mixed","mixed":"dungeon-aggressive"}[cfg.gear]
        for g in (cfg.gear,gnext):
            for e in (1896,1900,8215):
                test(replace(cfg,gear=g,enchant=e,apl="lacerate" if cfg.apl=="maul" else "maul"))
    # Select once from the screen, including an independently reachable dungeons+quests anchor.
    screen=[(c,r) for (c,x,s),r in rows.items() if x=="raid-mt" and s=="screen"]
    choices=[Config(), min(screen,key=lambda v:v[1]["metrics"]["dtps"])[0],
             max(screen,key=lambda v:v[1]["metrics"]["tps"])[0]]
    choices.append(max(((c,r) for c,r in screen if c.gear==DUNGEON),key=lambda v:v[1]["metrics"]["tps"])[0])
    choices.append(max(((c,r) for c,r in screen if c.gear in ("mixed","balanced")),key=lambda v:v[1]["metrics"]["tps"])[0])
    choices=list(dict.fromkeys(choices))
    for cfg in choices:
        for stage in ("confirm","holdout"):
            test(cfg,stage=stage)
    for ctx in (k for k in CONTEXTS if k!="raid-mt"):
        for cfg in choices:
            test(cfg,ctx)
        if ctx=="dungeon-pack":
            for cfg in choices:
                test(replace(cfg,apl="swipe"),ctx)
        if ctx in ("dungeon-pack","heavy-mt"):
            local=[(c,r) for (c,x,s),r in rows.items() if x==ctx and s=="screen"]
            for cfg in sorted(set([max(local,key=lambda v:v[1]["metrics"]["tps"])[0], min(local,key=lambda v:v[1]["metrics"]["dtps"])[0]])):
                for stage in ("confirm","holdout"):
                    test(cfg,ctx,stage)
    # Pre-specified factorial tests on the same baseline, including stat probes with no invented gear.
    designs=[("Thick Hide × base Armor",LOW_ARMOR,BASE,27,600),("Heart of the Wild × Stamina",LOW_STA,BASE,2,40),
             ("Feral Swiftness × Expertise",LOW_DODGE,BASE,21,30)]
    findings=[]
    for title,b0,b1,idx,amount in designs:
        for stage in ("screen","holdout"):
            quad=[test(Config(build=b,bonus_stat=(idx if d else -1),bonus_delta=d),stage=stage)
                  for b,d in ((b0,0),(b1,0),(b0,amount),(b1,amount))]
            findings.append(dict(test=title, stage=stage, kind="factorial_interaction", gear=ARMOR, context="raid-mt",
                       old_build=b0,new_build=b1,bonus_stat_index=idx,bonus_delta=amount,
                       order=["low_base","high_base","low_added","high_added"], runs=[v["run"] for v in quad],
                       paired_effect={m:interactions(quad,m) for m in ("threat","dtps","dps","tmi")},
                       baseline_talent_delta={m:delta(quad[1],quad[0],m) for m in ("threat","dtps")},
                       added_talent_delta={m:delta(quad[3],quad[2],m) for m in ("threat","dtps")},
                       rage_gained_per_fight=[r["metrics"]["rage_gained"] for r in quad],
                       rage_wasted_per_fight=[r["metrics"]["rage_wasted"] for r in quad]))
    character_sheets(rows)
    byrun={r["run"]:r for r in rows.values()}
    for f in findings:
        r=[byrun[i]["metrics"] for i in f["runs"]]
        f["engine_commit"]=engine.LOCK["engine_commit"]
        f["patch"]=engine.LOCK["game_patch"]
        f["landed_physical_ehp_by_corner"]=[x["landed_physical_ehp"] for x in r]
        f["respec_trigger"]=None
    # Return measured models as well as Pareto membership; keep all scores in user units.
    eligible=[r for (c,x,s),r in rows.items() if c.bonus_stat==-1 and c.build not in (LOW_ARMOR,LOW_DODGE,LOW_STA)]
    frontiers={}
    for ctx in CONTEXTS:
        for stage in SEEDS:
            group=[r for r in eligible if r["context"]==ctx and r["stage"]==stage]
            if group:
                frontiers[f"{ctx}/{stage}"]=[r["run"] for r in frontier(group)]
    deltas=[]
    for cfg in choices:
        for stage in ("confirm","holdout"):
            a,b=test(cfg,stage=stage),test(Config(),stage=stage)
            deltas.append({"configuration":a["configuration"],"stage":stage,"against":b["run"],"run":a["run"],
                           "paired_delta":{m:delta(a,b,m) for m in ("threat","dtps","tmi","dps")}})
    write("bear-bis.json",dict(schema_version=1,engine_commit=engine.LOCK["engine_commit"],game_patch=engine.LOCK["game_patch"],
          pareto_axes={"maximize":["tps"],"minimize":["dtps","death_probability"]},pareto=frontiers,
          profiles=eligible,raid_reference_differences=deltas))
    write("bear-contexts.json",CONTEXTS)
    write("bear-findings.json",findings)
    write("bear-coverage.json",dict(by_stage=dict(Counter(r["stage"] for r in rows.values())), runs=len(rows),
          iterations=sum(r["iterations"] for r in rows.values()),elapsed_process_seconds=sum(r["wall_seconds"] for r in rows.values()),
          seeds=SEEDS, gear_families=sorted({c.gear for c,_,_ in rows}), tested_talents=sorted({c.build for c,_,_ in rows}),
          selected_main_configurations=[test(c)["configuration"] for c in choices],
          archive="bear-runs/{sha256}.json.gz", all_run_ids=sorted(byrun),distinct_requests=len(byrun)))
    print("Bear complete",len(rows),flush=True)


if __name__=="__main__":
    run()
