"""Re-run the validated level-60 engine for Mission 003 studies."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / "mission-002"))
from engine import CLI, LOCK, SOURCE, bytes_json, compact, load, only_player, paired, request, verify, write
from rotations import apl
from talents import BASE, TREE
from study import SLOTS, replace

CACHE = HERE / "runs"
BEST = "050022-55000032023012125001-055"
LEGACY_CROSSOVER = HERE / "evidence/mission-001-crossover.json.gz"


def csv_output(name, records):
    with (HERE / name).open("w", newline="") as file:
        fields = list(dict.fromkeys(k for row in records for k in row))
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def sim(payload):
    key = hashlib.sha256(LOCK["engine_commit"].encode() + b"\0" + payload).hexdigest()
    path = CACHE / (key + ".json.gz")
    if path.exists():
        return json.loads(gzip.decompress(path.read_bytes()))
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        inputfile, resultfile = Path(tmp)/"input.json", Path(tmp)/"result.json"
        inputfile.write_bytes(payload)
        proc = subprocess.run([CLI, "sim", "--infile", inputfile, "--outfile", resultfile],
                              check=True, capture_output=True, timeout=600, env={**os.environ,"GOMAXPROCS":"1"})
        raw, req = load(resultfile), json.loads(payload)
        record = compact(raw, req, key)
        record["game_patch"] = LOCK["game_patch"]
        player = only_player(raw["raidMetrics"])
        record["tank"] = {name: player.get(name) for name in ("chanceOfDeath", "deathSeeds", "dtps", "tmi", "threat", "hps")}
        for name in ("dtps", "tmi", "threat", "hps"):
            if record["tank"][name]:
                record["tank"][name].pop("allValues", None)
        groups = defaultdict(lambda: defaultdict(int))
        for action in player["actions"]:
            aid = action["id"]
            group = ("white" if aid.get("otherId")=="OtherActionAttack" and aid.get("tag")==14
                     else {9830:"shred",9850:"claw",22829:"bite"}.get(aid.get("spellId")))
            if group:
                for target in action["targets"]:
                    for metric in ("hits","crits","misses","dodges","parries","blocks","glances","casts"):
                        groups[group][metric] += target.get(metric, 0)
        record["combat_table"] = groups
        record["stderr"] = proc.stderr.decode().splitlines()
        tmprecord = Path(tmp)/"record.gz"
        tmprecord.write_bytes(gzip.compress(bytes_json(record), compresslevel=3, mtime=0))
        tmprecord.replace(path)
        return record


def evaluate(cases):
    CACHE.mkdir(exist_ok=True)
    for name, req in cases.items():
        build = TREE.decode(only_player(req["raid"])["talentsString"])
        if not TREE.legal(build, full=True):
            raise ValueError(f"{name}: illegal 51 talent point build")
    distinct = {name:bytes_json(req) for name,req in cases.items()}
    keys = list(dict.fromkeys(distinct.values()))
    unique = {}
    workers = int(os.getenv("FCC_M3_WORKERS","2"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i,(payload, result) in enumerate(zip(keys,pool.map(sim, keys),strict=True),start=1):
            unique[payload] = result
            if i%10==0 or i==len(keys):
                print(f"{i}/{len(keys)} · {result['iterations']}", flush=True)
    return {name:unique[key] for name,key in distinct.items()}


def effect(control, candidate):
    delta, ci = paired([(1,candidate),(-1,control)])
    return dict(control_run=control["id"], run=candidate["id"], control_dps=control["mean"],
                dps=candidate["mean"], delta_dps=delta, ci95_halfwidth_dps=ci,
                seed=candidate["seed"], iterations=candidate["iterations"], engine_commit=LOCK["engine_commit"])


def patch_gate():
    verify()
    old = load(LAB/"mission-002/patch/gate-new-1/result.json")
    req = load(LAB/"profiles/reference-cat.json")
    with tempfile.TemporaryDirectory() as tmp:
        source, result = Path(tmp)/"input.json", Path(tmp)/"out.json"
        write(source, req)
        subprocess.run([CLI,"sim","--infile",source,"--outfile",result],check=True,capture_output=True)
        from lab import compare
        exact=compare(old,load(result))
        only_player(req["raid"])["level"]=20
        write(source,req)
        unsupported=subprocess.run([CLI,"sim","--infile",source,"--outfile",result],capture_output=True,text=True)
        ignored = None
        if unsupported.returncode == 0:
            ignored = compare(old,load(result)) == 0
            if not ignored:
                raise ValueError("Reconsider sub-60 support: player level changes the result")
        write(HERE/"evidence/patch-gate.json", dict(status="pass",commit=LOCK["engine_commit"],
              baseline_dps=only_player(old["raidMetrics"])["dps"]["avg"],repeat_max_dps_delta=exact,
              level20_player_probe=unsupported.stderr.strip(), probe_return_code=unsupported.returncode,
              level20_field_ignored=ignored, verified_player_level=60))



def bear():
    old = json.loads(gzip.decompress(LEGACY_CROSSOVER.read_bytes()))
    types = ("cat.cat","cat.bear","bear.cat","bear.bear")
    baseline = {name:r["request"] for name,r in old.items()}
    result = evaluate(baseline)
    rows=[]
    for name,r in result.items():
        rows.append(tank_row(name,"mission-001-replay",r,old[name],old[name]["chance_of_death"]))
    stress={}
    m2 = load(LAB/"mission-002/optimized-builds.json")["confirmed_builds"]["prebis"]
    thick=next(r["candidate_build"] for r in m2 if TREE.decode(r["candidate_build"])[TREE.by_key["thickHide"]]==2)
    specs={kind:baseline[kind+".bear-tank"] for kind in types}
    specs.update({"thick-hide-2.bear":deepcopy(specs["cat.bear"]),
                  "swiftness.bear":deepcopy(specs["cat.bear"])})
    only_player(specs["thick-hide-2.bear"]["raid"])["talentsString"]=thick
    only_player(specs["swiftness.bear"]["raid"])["talentsString"]=load(LAB/"profiles/cat-talents.json")["shred"]
    for name,source in specs.items():
        for label,seconds,hps,count,level,damage,speed in (
             ("boss-weak-heal",60,450,1,63,2601,2),("boss-heavy",60,800,1,63,3500,2.4),
             ("brief-boss",15,800,1,63,2601,2),("trash-single",30,450,1,61,1250,1.8),
             ("trash-three",30,650,3,61,1100,2),("boss-reference",60,800,1,63,2601,2)):
            req=deepcopy(source)
            req["simOptions"].update(iterations=1000,randomSeed="101")
            req["encounter"]["duration"]=seconds
            t=req["encounter"]["targets"][0]
            t.update(level=level,minBaseDamage=damage,swingSpeed=speed,canCrush=level>=63,parryHaste=level>=63)
            req["encounter"]["targets"]=[deepcopy(t) for _ in range(count)]
            only_player(req["raid"])["healingModel"]["hps"]=hps
            stress[name,label]=req
    result=evaluate(stress)
    for (name,scenario),r in result.items():
        rows.append(tank_row(name,scenario,r,result["bear.bear",scenario]))
    csv_output("bear-crossover-v2.csv",rows)
    write(HERE/"evidence/bear-sheet-inputs.json",specs)


def tank_row(name,scenario,r,control,old_death=None):
    tank=r["tank"]
    n=r["iterations"]
    survival=tank.get("chanceOfDeath")
    death_lo,death_hi=None,None
    if survival is not None:
        z=1.96
        midpoint=(survival+z*z/(2*n))/(1+z*z/n)
        radius=z*math.sqrt(survival*(1-survival)/n+z*z/(4*n*n))/(1+z*z/n)
        death_lo,death_hi=max(0,midpoint-radius),min(1,midpoint+radius)
    target=r["request"]["encounter"]["targets"][0]
    return dict(case=name,scenario=scenario,seconds=r["duration"],target_level=target["level"],
                targets=len(r["request"]["encounter"]["targets"]), healer_hps=only_player(r["request"]["raid"]).get("healingModel",{}).get("hps"),
                min_base_damage=target.get("minBaseDamage"),death_probability=survival,death_ci95_low=death_lo,
                death_ci95_high=death_hi,old_death_probability=old_death, tps=(tank.get("threat") or {}).get("avg"),
                dtps=(tank.get("dtps") or {}).get("avg"),tmi=(tank.get("tmi") or {}).get("avg"),
                rage_gained_per_fight=r["resources"].get("ResourceTypeRage",{}).get("gained",0),
                rage_waste_per_fight=r["resources"].get("ResourceTypeRage",{}).get("wasted",0),
                **effect(control,r))


def gear():
    cases={}
    step_labels=("fresh","dungeon","easy","no-pvp","prebis")
    for gearname in step_labels:
        cases[gearname]=request(BEST,gearname,apl=apl("adaptive"))
    core=cases["prebis"]
    base=only_player(core["raid"])["equipment"]
    for name,changes in {
        "bonecrusher":{"main_hand":18420}, "tarnished-ring":{"finger1":18500},
        "no-pvp-pair":{"main_hand":18420,"finger1":18500}, "wyrmthalak":{"trinket2":22321},
        "hand-of-justice":{"trinket2":11815}, "pants":{"legs":15062},
        "gloves":{"hands":15063},"devilsaur-pair":{"hands":15063,"legs":15062},
        "howling-idol":{"ranged":272427}, "ice-barbed":{"main_hand":19106},
        "cape-enchant-removed":{}, "weapon-enchant-removed":{},
    }.items():
        req=deepcopy(core)
        spec=replace(base,changes,True)
        if name.endswith("enchant-removed"):
            slot="back" if name.startswith("cape") else "main_hand"
            spec["items"][SLOTS.index(slot)].pop("enchant",None)
        only_player(req["raid"])["equipment"]=spec
        cases[name]=req
    for target in ("prebis","no-pvp-pair","wyrmthalak"):
        req=deepcopy(cases[target]); req["simOptions"].update(iterations=20000,randomSeed="95001")
        cases[target+"-confirm"]=req
    runs=evaluate(cases)
    out=[]
    for name,r in runs.items():
        ref="prebis-confirm" if name.endswith("-confirm") else "prebis"
        row=dict(case=name,gear=only_player(r["request"]["raid"])["equipment"],
                 evidence="simulation_level_60",**effect(runs[ref],r))
        if name in ("no-pvp-pair","devilsaur-pair"):
            left,right=("bonecrusher","tarnished-ring") if name=="no-pvp-pair" else ("pants","gloves")
            val,ci=paired([(1,r),(-1,runs[left]),(-1,runs[right]),(1,runs["prebis"])])
            row.update(interaction_dps=val,interaction_ci95_halfwidth=ci)
        out.append(row)
    csv_output("gear-upgrade-ranking.csv",[dict(r,gear=json.dumps(r["gear"],separators=(",",":"))) for r in out])


def combat():
    cases={}
    for facing in ("rear","front"):
        for context,base_stats in (("current",()),("hit-exp",(("hit",80),("expertise",150))),
                                   ("skill+10",(("feral-skill",10),))):
            for amount in (0,140,280,420,560,700,840,980,1120,1260,1400):
                cases[facing,context,amount,"standard"]=request(BEST,facing=facing,stats=(*base_stats,("crit",amount)))
        for amount in (0,140,280,420,560,700,840):
            cases[facing,"current",amount,"no-elune"]=request(BEST,facing=facing,apl=apl(elune=False),stats=(("crit",amount),))
            no_frenzy=TREE.changed(TREE.decode(BEST),TREE.by_key["bloodFrenzy"],0)
            from talents import DONORS
            no_frenzy=TREE.fill(no_frenzy,{TREE.by_key["bloodFrenzy"]},(TREE.by_key["feralSwiftness"],*DONORS))
            cases[facing,"current",amount,"no-frenzy"]=request(TREE.encode(no_frenzy),facing=facing,stats=(("crit",amount),))
    res=evaluate(cases)
    groups=defaultdict(list)
    for (facing,context,crit,variant),r in res.items():
        white=r["combat_table"].get("white",{})
        yellow=r["combat_table"].get("shred" if facing=="rear" else "claw",{})
        comparison=effect(res[facing,"current",crit,"standard"],r)
        groups[facing,context,variant].append(dict(added_crit_rating=crit, white=white,yellow=yellow,dps=r["mean"],
                cp=r["resources"].get("ResourceTypeComboPoints",{}), comparison=comparison,
                run=r["id"],iterations=r["iterations"]))
    tables=[]
    for (facing,context,variant),points in groups.items():
        points.sort(key=lambda p:p["added_crit_rating"])
        brackets={}
        for family in ("white","yellow"):
            brackets[family]=next(([a["added_crit_rating"],b["added_crit_rating"]]
                 for a,b in zip(points,points[1:]) if a[family].get("hits",0)>0 and b[family].get("crits",0)>0
                 and not b[family].get("hits",0)),None)
        tables.append(dict(facing=facing,context=context,variant=variant,normal_hit_extinction_bracket=brackets,points=points))
    confirmation={}
    for facing, ratings in (("rear",(280,420)),("front",(0,140))):
        for amount in ratings:
            confirmation[facing,amount]=request(BEST,facing=facing,stats=(("crit",amount),),iterations=20000)
    confirmed=evaluate(confirmation)
    checks=[dict(facing=facing,added_crit_rating=amount,run=r["id"],iterations=r["iterations"],
                 white=r["combat_table"]["white"]) for (facing,amount),r in confirmed.items()]
    write(HERE/"combat-table-breakpoints.json",dict(schema_version=1,engine_commit=LOCK["engine_commit"],
          runs=tables,white_confirmations=checks,
          metric="added Crit Rating bracket in pooled Elune windows; observed normal hit extinction, not a live cap"))


def consumables():
    selected={
      "cat":{"flask":{"flaskId":274274},"mongoose":{"elixirIds":[13452]},"phalanx":{"elixirIds":[250329]},
             "steak":{"foodId":250072},"weightstone":{"mhImbueId":12643},"mana-potion":{"resourcePotId":13444},
             "rage-potion":{"offensivePotId":13442},"two-elixirs":{"elixirIds":[13452,250329]},
             "flask-and-elixirs":{"flaskId":274274,"elixirIds":[13452,250329]},
             "flask-food-stone":{"flaskId":274274,"foodId":250072,"mhImbueId":12643}},
      "bear":{"titans":{"flaskId":13510},"mongoose":{"elixirIds":[13452]},"phalanx":{"elixirIds":[250329]},
              "stamina-food":{"foodId":21151},"weightstone":{"mhImbueId":12643},"stoneshield":{"defensivePotId":13455},
              "rage-potion":{"offensivePotId":13442},"two-elixirs":{"elixirIds":[13452,250329]},
              "flask-and-elixirs":{"flaskId":13510,"elixirIds":[13452,250329]},
              "titans-food-potion":{"flaskId":13510,"foodId":21151,"defensivePotId":13455}}}
    gear_data=load(SOURCE/"assets/database/db.json")
    catalog={r["id"]:r["name"] for r in gear_data["consumables"]}
    legacy = json.loads(gzip.decompress(LEGACY_CROSSOVER.read_bytes()))
    templates={"cat":request(BEST),"bear":legacy["bear.bear.bear-tank"]["request"]}
    cases={}
    for role,base in templates.items():
        for name,ids in {"baseline":{}, **selected[role], "weapon-unenchanted":{}}.items():
            req=deepcopy(base)
            req["simOptions"].update(iterations=1000,randomSeed="101")
            player=only_player(req["raid"])
            player["consumables"]=ids
            if name=="weapon-unenchanted":
                player["equipment"]["items"][SLOTS.index("main_hand")].pop("enchant",None)
            cases[role,name]=req
    wins=evaluate(cases)
    follow={}
    for role,names in {"cat":("baseline","flask-food-stone"),"bear":("baseline","titans-food-potion")}.items():
        for name in names:
            req=deepcopy(cases[role,name])
            req["simOptions"].update(iterations=20000,randomSeed="95001")
            follow[role,name+"-confirm"]=req
    wins.update(evaluate(follow))
    rows=[]
    for (role,name),record in wins.items():
        reference=wins[role,"baseline-confirm" if name.endswith("-confirm") else "baseline"]
        val=only_player(record["request"]["raid"])["consumables"]
        ids=[i for v in val.values() for i in (v if isinstance(v,list) else [v])]
        rows.append(dict(role=role,scenario=name,items=json.dumps([catalog[i] for i in ids]),
                         price=None,evidence="simulation_level_60",
                         death_probability=record["tank"]["chanceOfDeath"],tmi=(record["tank"]["tmi"] or {}).get("avg"),
                         dtps=(record["tank"]["dtps"] or {}).get("avg"),tps=(record["tank"]["threat"] or {}).get("avg"),
                         action_casts=json.dumps([{"id":r["id"],"casts":r["casts"]} for r in record["actions"] if r["casts"]>0]),
                         **effect(reference,record)))
    for role in templates:
        rows.append(dict(role=role,scenario="world-buffs",evidence="not_exercised_unmapped_world_buff_inputs"))
    csv_output("consumable-ranking.csv",rows)


if __name__=="__main__":
    verify()
    stage=sys.argv[1]
    if stage!="gate" and load(HERE/"evidence/patch-gate.json")["status"]!="pass":
        raise RuntimeError("Patch Gate incomplete")
    {"gate":patch_gate,"bear":bear,"gear":gear,"combat":combat,"consumables":consumables}[stage]()
