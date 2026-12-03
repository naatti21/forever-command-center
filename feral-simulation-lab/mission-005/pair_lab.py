"""Simulate complete equipment sets with two ring or trinket slots varied."""
import csv
from copy import deepcopy
from functools import lru_cache
import gzip
import hashlib
from itertools import combinations_with_replacement
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import tempfile

from runtime import engine
from rotations import tuned
from talents import TREE

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
RUNS = HERE / "pair-runs"
BASE = "050022-55000032023012125001-055"
# Purposeful coverage of hit, expertise, haste, crit, AP, strength, armor, stamina,
# unique categories, two quest rewards, repeatable drops and optional reputation.
RINGS = (272408, 18500, 17713, 22255, 18701, 276734, 13098, 12548, 260219,
         260216, 11669, 15855, 272409, 13373)
TRINKETS = (13965, 13966, 10455, 11815, 22321, 280065, 280032, 18370,
            11810, 17774, 272437, 272440, 269741, 19289, 13209)
BASELINE = dict(cat=dict(ring=(18500,272408), trinket=(13965,280065)),
                bear=dict(ring=(15855,260216), trinket=(11810,18370)))
STAGES = dict(screen=(1000, 115005), confirm=(20000, 215005), holdout=(20000, 315005))
CONTEXTS = {
    "cat-raid": ("cat", 180, "Demon", None),
    "bear-mt": ("bear", 60, "Demon", None),
    "cat-burst": ("cat", 15, "Demon", None),
    "cat-furbolg": ("cat", 60, "Humanoid", "Furbolg"),
    "cat-dwarf": ("cat", 60, "Humanoid", "Dwarf"),
    "cat-orc": ("cat", 60, "Humanoid", "Orc"),
    "cat-undead": ("cat", 60, "Undead", None),
    "cat-dinosaur": ("cat", 60, "Beast", "Dinosaur"),
    "cat-60": ("cat", 60, "Demon", None),
}
# DB lacks binding and repeatability for quests. Only an independently
# repeatable ordinary dungeon drop with no unique flags is duplicated here.
ALLOW_DOUBLE = {13098}
QUEST_CHOICES = ({13965,13966}, {260216,260219})
SLOTS = {"ring": (10,11), "trinket": (12,13)}


@lru_cache(maxsize=1)
def db():
    return {i["id"]:i for i in engine.load(engine.SOURCE / "assets/database/db.json")["items"]}


def legal(a,b):
    if a==b and (a not in ALLOW_DOUBLE or db()[a].get("unique") or db()[a].get("limitCategory")):
        return False
    if db()[a].get("limitCategory") and db()[a]["limitCategory"]==db()[b].get("limitCategory"):
        return False
    return not any(a!=b and a in options and b in options for options in QUEST_CHOICES)


def candidates(kind):
    return [p for p in combinations_with_replacement(sorted(RINGS if kind=="ring" else TRINKETS),2)
            if legal(*p)]


def usables(items):
    return [i["id"] for i in items[12:14] if i and any("onUse" in e for e in db()[i["id"]].get("itemEffects",[]))]


def prepare(kind, pair, context, stage, reverse=False):
    role, duration, mob, family = CONTEXTS[context]
    n, seed = STAGES[stage]
    if role=="cat":
        req=deepcopy(engine.request(BASE, gear="no-pvp", apl=tuned("adaptive","default"), iterations=n, seed=seed))
    else:
        req=engine.load(LAB / "mission-003/evidence/bear-sheet-inputs.json")["bear.bear"]
        p=engine.only_player(req["raid"])
        p["equipment"]["items"][3]["id"]=13340
        p["equipment"]["items"][7]["id"]=13252
        p["healingModel"].update(hps=650,cadenceSeconds=2,burstWindow=6)
        for idx,i in zip((12,13), BASELINE["bear"]["trinket"]):
            p["equipment"]["items"][idx]={"id":i}
    p=engine.only_player(req["raid"])
    assert TREE.legal(TREE.decode(p["talentsString"]),full=True)
    items=p["equipment"]["items"]
    for idx, item in zip(SLOTS[kind],pair,strict=True):
        items[idx]={"id":item}
    use = usables(items)
    rows = p["rotation"]["priorityList"]
    pos = next(i for i,row in enumerate(rows) if "autocastOtherCooldowns" in row["action"]
               or row["action"].get("groupReference",{}).get("groupName")=="Optional on-use items")
    # Fixed first-available order before automatic CDs. spellIsKnown suppresses
    # unavailable activations. Reversed-order probes exercise shared CDs.
    if reverse:
        use.reverse()
    rows[pos:pos]=[{"action":{"condition":{"spellIsKnown":{"spellId":{"itemId":i}}},
                             "castSpell":{"spellId":{"itemId":i}}}} for i in use]
    req["encounter"]["duration"]=duration
    t=req["encounter"]["targets"][0]
    t["mobType"]="MobType"+mob
    if family:
        t["creatureFamily"]="CreatureFamily"+family
    req["simOptions"].update(iterations=n,randomSeed=str(seed),isTest=True,saveAllValues=True)
    return req


def collapse_arrays(node, table, keys):
    """Deduplicate repeated simulator sample series without dropping any result fields."""
    if isinstance(node,list):
        return [collapse_arrays(v,table,keys) for v in node]
    if not isinstance(node,dict):
        return node
    out={}
    for k,v in node.items():
        if k=="allValues" and v:
            key=tuple(v)
            if key not in keys:
                keys[key]=len(table)
                table.append(v)
            out[k]={"sampleSeries":keys[key]}
        else:
            out[k]=collapse_arrays(v,table,keys)
    return out


def restore_raw(node, table):
    if isinstance(node,list):
        return [restore_raw(v,table) for v in node]
    if isinstance(node,dict):
        if set(node)=={"sampleSeries"}:
            return table[node["sampleSeries"]]
        return {k:restore_raw(v,table) for k,v in node.items()}
    return node


def write_json(path,val):
    path.write_text(json.dumps(val,indent=2,ensure_ascii=False,allow_nan=False)+"\n")


def output_csv(name, rows):
    with (HERE/name).open("w",newline="") as file:
        w=csv.DictWriter(file,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(req):
    payload=engine.bytes_json(req)
    key=hashlib.sha256(engine.LOCK["engine_commit"].encode()+b"\x00"+payload).hexdigest()
    RUNS.mkdir(exist_ok=True)
    record=RUNS/(key+".json.gz")
    if not record.exists():
        with tempfile.TemporaryDirectory(dir=RUNS) as tmp:
            src,output,packed=(Path(tmp)/i for i in ("in","out","record.gz"))
            src.write_bytes(payload)
            proc=subprocess.run([engine.CLI,"sim","--infile",src,"--outfile",output],
                                check=True,capture_output=True,env={**os.environ,"GOMAXPROCS":"1"},timeout=600)
            raw=engine.load(output)
            engine.validate(raw,req["simOptions"]["iterations"])
            table=[]
            data=collapse_arrays(raw,table,{})
            bundle=dict(schema_version=1,engine_commit=engine.LOCK["engine_commit"],game_patch=engine.LOCK["game_patch"],
                        request=req,result=data,sample_series=table,stderr=proc.stderr.decode())
            packed.write_bytes(gzip.compress(engine.bytes_json(bundle),compresslevel=2,mtime=0))
            packed.replace(record)
    return key


@lru_cache(maxsize=10)
def read(run_id):
    bundle=json.loads(gzip.decompress((RUNS/(run_id+".json.gz")).read_bytes()))
    unit=engine.only_player(bundle["result"]["raidMetrics"])
    return bundle,unit


def series(run_id, key):
    b,u=read(run_id)
    return b["sample_series"][u[key]["allValues"]["sampleSeries"]]


def ci_diff(a,b, key):
    s=series(a,key)
    t=series(b,key)
    diff=[x-y for x,y in zip(s,t,strict=True)]
    return statistics.mean(diff),1.96*statistics.stdev(diff)/math.sqrt(len(diff))


def write_results(records):
    rows={"ring":[],"trinket":[]}
    cond=[]
    for (kind,context,stage), cases in records.items():
        n,seed=STAGES[stage]
        role=CONTEXTS[context][0]
        refpair=tuple(sorted(BASELINE[role][kind]))
        ctrl=cases[(*refpair,False)]
        group=[]
        for (a,b,reverse),key in cases.items():
            cache,u=read(key)
            dps=u["dps"]["avg"]
            row=dict(phase=stage,context=context,role=role,seconds=CONTEXTS[context][1],first_id=a,first=db()[a]["name"],
                     second_id=b,second=db()[b]["name"],on_use_order="second-first" if reverse else "first-second",
                     iterations=n,seed=seed,run_id=key,reference_run=ctrl,reference_first=refpair[0],
                     reference_second=refpair[1],dps=dps,tps=u["threat"]["avg"],dtps=u["dtps"]["avg"],
                     tmi=u["tmi"]["avg"],death_probability=u["chanceOfDeath"])
            for metric,label in (("dps","dps"),("threat","tps"),("dtps","dtps")):
                row["delta_"+label],row["ci95_half_"+label]=ci_diff(key,ctrl,metric)
            group.append(row)
        rank_key="dps" if role=="cat" else "tps"
        group.sort(key=lambda i:-i[rank_key])
        for k,r in enumerate(group):
            r["order_by_dps_cat_or_tps_bear"]=k+1
            r["bear_tps_dtps_pareto"]=(role=="bear" and not any(
                other["tps"]>=r["tps"] and other["dtps"]<=r["dtps"] and
                (other["tps"]>r["tps"] or other["dtps"]<r["dtps"]) for other in group))
        rows[kind].extend(group)
        if stage=="screen" and context in ("cat-raid","bear-mt"):
            for item in sorted({i for a,b,_ in cases for i in (a,b)}):
                possible=[r for r in group if item in (r["first_id"],r["second_id"])]
                top=possible[0]
                mitigation=min(possible,key=lambda i:i["dtps"]) if role=="bear" else None
                cond.append(dict(item_id=item,name=db()[item]["name"],slot_group=kind,context=context,
                                 best_partner_id=top["second_id"] if top["first_id"]==item else top["first_id"],
                                 best_pair_run=top["run_id"],pair_dps=top["dps"],pair_tps=top["tps"],pair_dtps=top["dtps"],
                                 min_dtps_pair_run=mitigation["run_id"] if mitigation else None,
                                 min_pair_dtps=mitigation["dtps"] if mitigation else None,tested_partners=len(possible)))
    for kind,values in rows.items():
        if values:output_csv(kind+"-combinations.csv",values)
    if cond:output_csv("pair-individual-ranking.csv",cond)


def metrics(key):
    _,u=read(key)
    return u["dps"]["avg"],u["threat"]["avg"],u["dtps"]["avg"]


def finalists(cases, role):
    values={pair:metrics(key) for pair,key in cases.items()}
    k=0 if role=="cat" else 1
    chosen=sorted(cases,key=lambda p:-values[p][k])[:2]
    if role=="bear":
        chosen+=sorted(cases,key=lambda p:values[p][2])[:2]
    return set(chosen)


def main():
    engine.verify()
    records={}
    def group(kind,context,stage,possibles):
        cases=records.setdefault((kind,context,stage),{})
        role=CONTEXTS[context][0]
        opts=set(possibles)|{(*sorted(BASELINE[role][kind]),False)}
        for j,(a,b,rev) in enumerate(sorted(opts),start=1):
            if not legal(a,b):raise ValueError((a,b))
            cases[a,b,rev]=run(prepare(kind,(a,b),context,stage,rev))
            if j%40==0:print(kind,context,stage,j,"/",len(opts),flush=True)
        print(kind,context,stage,len(cases),"complete",flush=True)
        return cases
    for kind in ("trinket","ring"):
        for context in ("cat-raid","bear-mt"):
            group(kind,context,"screen",[(a,b,False) for a,b in candidates(kind)])
            write_results(records)
        if kind=="trinket":
            group(kind,"cat-burst","screen",[(a,b,False) for a,b in candidates(kind)])
            write_results(records)
    for (kind,ctx,stage),screen in list(records.items()):
        role=CONTEXTS[ctx][0]
        selected=finalists(screen,role)
        if kind=="trinket":
            # Reverse priority for selected two-on-use pairs at both durations.
            extra=[(a,b,True) for a,b,r in selected if not r and all(any("onUse" in e for e in db()[i].get("itemEffects",[])) for i in (a,b))]
            if extra:
                group(kind,ctx,"screen",extra)
                selected=finalists(screen,role)|set(extra)
        for stage in ("confirm","holdout"):
            group(kind,ctx,stage,selected)
        write_results(records)
    diagnostic=[(13965,280065),(11815,13965),(13965,22321),(13965,269741),
                (13965,280032),(13965,13209)]
    for ctx in ("cat-60","cat-orc","cat-furbolg","cat-dwarf","cat-dinosaur","cat-undead"):
        group("trinket",ctx,"screen",[(*sorted(pair),False) for pair in diagnostic])
    write_results(records)
    write_json(HERE/"pair-coverage.json",dict(engine_commit=engine.LOCK["engine_commit"],stages=STAGES,
        contexts=CONTEXTS,rings=RINGS,trinkets=TRINKETS,default_pairs=BASELINE,
        valid_ring_pairs=len(candidates("ring")),valid_trinket_pairs=len(candidates("trinket")),
        groups=[dict(kind=k,context=c,phase=s,runs=len(r)) for (k,c,s),r in records.items()],
        unique_requests=len({key for group in records.values() for key in group.values()})))


if __name__=="__main__":
    main()
