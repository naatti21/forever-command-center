"""Generate legal non-automating leveling and gear advice."""
import csv
import gzip
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(LAB/"mission-002"))
from engine import LOCK, SOURCE, load, write
from talents import TREE

GUIDE="https://www.method.gg/wow-forever/wow-forever-druid-leveling-guide-and-talents"
FORMS="https://www.icy-veins.com/wow-forever/druid-shapeshift-forms"
QUESTS="https://www.icy-veins.com/wow-forever/druid-class-quests"
DB_LINK=f"https://github.com/wowsims/forever/blob/{LOCK['engine_commit']}/assets/database/db.json"
TALENTS_LINK=f"https://github.com/wowsims/forever/blob/{LOCK['engine_commit']}/ui/sim/talents/trees/druid.json"
BEST="050022-55000032023012125001-055"
BEAR="050022-5023030212310112501-055"
HYBRID="050012-50230302123110125011-055"
MILESTONES=(1,5,10,15,20,25,30,35,40,45,50,55,60)
MECHANICS={
 "ferocity":"Vähentää Clawin, Raken sekä Bear-formin hyökkäysten resurssikustannuksia.",
 "furor":"Säilyttää Cat Energyä muodonvaihtojen yli ja antaa Bear-entrylle Rage-mahdollisuuden.",
 "feralSwiftness":"Nopeuttaa Cat-kulkua ja tuo Dodgea. Arvo kasvaa siirtymissä.",
 "shreddingAttacks":"Pienentää Shredin kustannusta. Selusta tarvitaan. Käytä rankeilla 1–2 ensisijaisesti Clawia tai Clearcasting-Shrediä.",
 "savageFury":"Tukee Claw/Rake-painotteista kiertoa ennen vakaata selustapelaamista.",
 "feralCharge":"Sulkee etäisyyttä. Seuraa muotokohtaista käyttötapaa.",
 "sharpenedClaws":"Nostaa feral-critiä ja avaa Blood Frenzyn prerequisite-polun.",
 "bloodFrenzy":"Lisää Combo Point -tuottoa Cat-criteistä.",
 "predatoryStrikes":"Lisää feral Attack Poweria ja avaa Rend and Tearin prerequisite-polun.",
 "predatoryDiscipline":"Palvelee bite- ja Shifting Power -polkua.",
 "rendAndTear":"Palkitsee bleed-uptimen. Heikompi lyhyillä tai bleed-immuuneilla kohteilla.",
 "leaderOfThePack":"Lisää ryhmälle critiä. Dungeon-arvo riippuu ryhmästä.",
 "naturalInstinct":"Vahvistaa feral-kykyjä. Arvioi opittu spell-rank ja käytettävä kierto.",
 "shiftingPower":"Palauttaa Cat Energyä; tarkka arvo riippuu manasta, buffeista ja kierrosta.",
 "feralInstinct":"Swipe-painotteisen trash-tankkauksen hyöty ja Prowl-utility.",
 "thickHide":"Lisää armoria ja tukee fyysisten iskujen vastaanottamista.",
 "lacerate":"Bear-bleed ja threat-työkalu. Arvo riippuu taistelun kestosta.",
 "naturalReaction":"Bear-kestävyys ja Rage-talous.",
 "primalBite":"Bearin threat- ja Rage-päätös.",
 "heartOfTheWild":"Cat Strength, Bear Stamina ja Intellect. Arvo kasvaa varusteiden mukana.",
 "naturalist":"Nostaa tehtyä vahinkoa. Vaatii viisi aikaisempaa Restoration-pistettä.",
 "genesis":"Vahvistaa periodisia vaikutuksia; bleed-uptime määrää käytännön hyödyn.",
 "naturesMajesty":"Kasvattaa critiä.",
 "naturesReach":"Hit ja Balance-range. Hitin lisäarvo pienenee capin lähellä."
}
CAT_ORDER=("shiftingPower","feralSwiftness","ferocity","savageFury","feralCharge","leaderOfThePack",
           "sharpenedClaws","bloodFrenzy","predatoryStrikes","predatoryDiscipline","rendAndTear",
           "shreddingAttacks","naturalInstinct","furor","heartOfTheWild","naturalist","genesis","naturesMajesty","naturesReach")
BEAR_ORDER=("primalBite","ferocity","thickHide","feralInstinct","feralCharge","lacerate","leaderOfThePack",
            "naturalReaction","heartOfTheWild","sharpenedClaws","predatoryStrikes","naturalInstinct",
            "bloodFrenzy","predatoryDiscipline","rendAndTear","savageFury","furor","naturalist",
            "genesis","naturesReach","naturesMajesty")
CAT_END=("shiftingPower","ferocity","savageFury","sharpenedClaws","bloodFrenzy","predatoryStrikes",
         "predatoryDiscipline","rendAndTear","leaderOfThePack","shreddingAttacks","furor","naturalInstinct",
         "heartOfTheWild","naturalist","genesis","naturesMajesty","naturesReach")


def targets():
    best=TREE.decode(BEST)
    solo=TREE.changed(TREE.changed(best,TREE.by_key["furor"],3),TREE.by_key["feralSwiftness"],2)
    return {
        "solo-cat":(solo,CAT_ORDER,"Feral Cat"),
        "dungeon-bear":(TREE.decode(BEAR),BEAR_ORDER,"Feral Bear"),
        "mixed":(TREE.decode(HYBRID),("shiftingPower","feralSwiftness",*BEAR_ORDER),"Feral Hybrid"),
        "cat-endgame":(best,CAT_END,"Feral Cat"),
        "bear-endgame":(TREE.decode(BEAR),("primalBite","ferocity","feralCharge","thickHide","leaderOfThePack",
                                          *BEAR_ORDER),"Feral Bear"),
    }


def choices(current,target,priority):
    return [i for i in priority if current[i]<target[i] and TREE.unlocked(current,i)]


def next_advice(actual, level, target, preference):
    budget=max(0,min(51,level-9))
    if not TREE.legal(actual) or sum(actual)>budget:
        raise ValueError("Invalid actual talent allocation for this level")
    if not TREE.legal(target,full=True):
        raise ValueError("Target must be a legal level-60 build")
    off_path={t.key:a-b for t,a,b in zip(TREE.talents,actual,target,strict=True) if a>b}
    available=choices(actual,target,preference)
    recommendation=available[0] if available else None
    return dict(unspent=budget-sum(actual),target_difference=TREE.describe_changes(actual,target),
                off_target=off_path,exact_target_requires_respec=bool(off_path),
                next_talent=(TREE.talents[recommendation].key if recommendation is not None else None),
                can_allocate_now=bool(available and sum(actual)<budget))


def level_path(name, target, order, spec):
    if not TREE.legal(target,full=True):
        raise ValueError(name)
    preference=list(dict.fromkeys([*(TREE.by_key[key] for key in order),*range(len(target))]))
    current=(0,)*len(target)
    result=[]
    for level in range(10,61):
        eligible=choices(current,target,preference)
        node=eligible[0]
        t=TREE.talents[node]
        unofficial=[i for i,other in enumerate(TREE.talents)
                    if i!=node and i not in eligible and current[i]<other.max_rank and TREE.unlocked(current,i)]
        alternatives=[{"talent_id":TREE.talents[i].spell,"key":TREE.talents[i].key,"rank":current[i]+1,
                       "on_target_path":i in eligible} for i in (eligible[1:]+unofficial)[:3]]
        before=TREE.encode(current)
        current=TREE.changed(current,node,current[node]+1)
        if not TREE.legal(current) or sum(current)!=level-9:
            raise ValueError(f"{name} level {level}")
        result.append(dict(class_key="Druid",race="Night Elf",spec=spec,path=name,character_level=level,
                           gear_profile=f"level-{max(k for k in MILESTONES if k<=level)}",
                           talent_id=t.spell,key=t.key,name=t.name,rank=current[node],order=level-9,
                           tier_min_points=t.row*5,
                           prerequisite=(None if t.prerequisite is None else
                              {"talent_id":TREE.talents[t.prerequisite].spell,"key":TREE.talents[t.prerequisite].key,
                               "rank":TREE.talents[t.prerequisite].max_rank}),
                           before=before,after=TREE.encode(current),alternatives=alternatives,
                           rationale=MECHANICS.get(t.key,"Laillinen tier-piste kohti valittua loppubuildia."),
                           benefit={"value":None,"unit":None,"uncertainty":None,
                                    "note":"Leveling DPS- tai aikahyötyä ei ole mitattu tässä asetelmassa."},
                           evidence="game_data_and_guide" if t.key in MECHANICS else "game_data_path_heuristic",
                           patch=LOCK["game_patch"],engine_commit=LOCK["engine_commit"],sources=[TALENTS_LINK,GUIDE]))
    assert current==target
    return result


def spells():
    with gzip.open(SOURCE/"assets/db_inputs/spell_store_inputs.json","rt") as file:
        data=json.load(file)
    ids=(5176,5185,1126,8921,774,467,5177,339,5186,5487,6807,6795,18960,99,5229,8936,8946,5211,1066,779,770,
         768,1082,5221,1079,5215,1822,1850,8998,5209,783,22568,6785,9005,9634,29166,22812)
    out=[]
    acquisition={5487:"Darnassus Druid Trainer → Moonglade / Bear Form -ketju", 768:"Darnassus Druid Trainer → Forever Cat Form -ketju",
                 1066:"Aquatic Form -ketju",8946:"Cure Poison -luokkaketju",
                 5176:"Luomisen tai lähtöalueen trainerin yhteydessä",5185:"Luomisen tai lähtöalueen trainerin yhteydessä",
                 1126:"Level 1 trainer -tarkistus, katso aloitushahmon spellbook"}
    for id in ids:
        key=str(id)
        level=data["Levels"][key]["SpellLevel"]
        out.append(dict(id=id,name=data["Names"][key],level=level, rank=({5176:1,5185:1,5177:2,5186:2}).get(id),
                        acquisition=acquisition.get(id,"spellbook/trainer, tarkista myös muotovaatimus"),
                        evidence="spell_store_and_forever_quest_guide" if id in (5487,768,1066,8946) else "spell_store_level",
                        sources=[FORMS,QUESTS]))
    return sorted(out,key=lambda r:r["level"])


def gear_profiles():
    catalog={}
    for file in ("leftover_db.json","db.json"):
        for record in load(SOURCE/"assets/database"/file)["items"]:
            catalog[record["id"]]=record
    plans={
        1:([2570],[],"Aloitusase ja quest-upgradet. Linen Cloak on valinnainen craft."),
        5:([5957,2302,7277],[],"Halpa crafted-pohja, pidä mana-/healing-gear jos se on saatavilla."),
        10:([2300,2312,252427],[252424,4242],"Bear-unlock. Stamina ja Leather Armor, soolossa mana- tai damage-päivitys."),
        15:([252434,252496,10402],[252490,5781],"Leatherworking tai Deadmines, jos ryhmä on saatavilla."),
        20:([7230,10399],[5201,2041],"Deadmines-vaihtoehdot. Opettele vaadittu weapon skill. Tunic of Westfall on Alliance-quest."),
        25:([7230,2264],[2041,10402],"Pidä hyvä ase, vaihda yksittäinen slot. Mantle of Thieves on dungeon-trash-drop."),
        30:([9624,252460,6693],[2264,7230],"Gnomeregan-quest ja RFK vaihtoehtoina. Aloita Cat/Bear-varusteiden erottelu."),
        35:([9624,7390,252527],[6693,252460],"Crafted Boots ja Gloves, ryhmävarusteiden pidentäminen."),
        40:([8176,8175,252466],[9624,8192],"Nightscape Catille, Warden’s vaihtoehdoksi Bearille."),
        45:([8193,8197,252541],[943,9651],"Leatherworking; Warden Staff on erillinen AH-ehdokas (DB-lähde auki)."),
        50:([15064,15083,17713],[252549,252475],"Bearille Armor/Stamina, Catille Blackstone Ring ja crafted-vaihdot."),
        55:([15065,15086,252556],[15087,15088],"Catille Agility/weapon DPS, Bearille Armor ja Health. Päivitys riippuu gearista."),
        60:([18420,18500,252484,272408],[19323,19325],"No-PvP-paketti vastaan korkeamman hankintavaivan AV-reputation-reitti."),
    }
    def item(identifier,level):
        row=catalog[identifier]
        if row.get("reqLvl",0)>level:
            raise ValueError((identifier,level,row["reqLvl"]))
        scaling=row.get("scalingOptions",{}).get("0",{})
        return dict(id=identifier,name=row["name"],req_level=row.get("reqLvl"),phase=row.get("phase"),
                    slot_type=row.get("type"),weapon_type=row.get("weaponType"),stats=scaling.get("stats",{}),
                    weapon_dps=scaling.get("unroundedDps"),set_name=row.get("setName"),has_proc=bool(row.get("procRate")),
                    db_sources=row.get("sources",[]),
                    evidence="game_data_candidate",availability="quest_min_or_live_availability_separately_check" if not row.get("reqLvl") else "equip_level_checked",source=DB_LINK)
    return [dict(id=f"level-{level}",level=level,recommended=[item(i,level) for i in primary],
                 alternatives=[item(i,level) for i in alternatives],rationale=why,price=None)
            for level,(primary,alternatives,why) in plans.items()]


def generate():
    paths={name:level_path(name,*value) for name,value in targets().items()}
    early=spells()
    write(HERE/"leveling-paths.json", dict(schema_version=1,patch=LOCK["game_patch"],
        engine_commit=LOCK["engine_commit"],character_level_simulation_min=60,
        early_abilities=[row for row in early if row["level"]<10],
        milestone_abilities=[row for row in early if row["level"]>=10],
        forms={ "caster":{"level":1},"bear":{"level":10,"quest":True},"aquatic":{"level":16,"quest":True},
                "cat":{"level":20,"quest":True},"travel":{"level":30,"quest":False},"dire_bear":{"level":40,"quest":False}},
        paths=paths, respec_scenarios=[
            dict(level=20,trigger="Cat Form quest completed",alternative="Early caster optional 5/5 Starlight Wrath; rebuild first eleven legal points from solo-cat if previously caster"),
            dict(level=40,trigger="Dire Bear Form and sustained dungeon tank role",alternative="Move to dungeon-bear if mostly tanking"),
            dict(level=60,trigger="Chosen endgame role",alternative="Choose cat-endgame or bear-endgame, account for Hit and facing")]))
    write(HERE/"gear-progression.json",dict(schema_version=1,patch=LOCK["game_patch"],
        engine_commit=LOCK["engine_commit"],pricing=None,profile_type="item checkpoints, gear slots not listed keep usable drops",
        profiles=gear_profiles(), endgame_loadouts={key:load(LAB/"gear"/(f+".json")) for key,f in
           (("fresh","fresh"),("dungeon","dungeon"),("easy","candidate-easy"),("no-pvp","candidate-no-pvp"),
            ("optimized","optimized"),("bear","bear"))}))
    with (HERE/"leveling-talent-values.csv").open("w",newline="") as file:
        columns=("path","character_level","gear_profile","talent_id","key","rank","order","rationale","before","after","evidence","benefit","uncertainty")
        writer=csv.DictWriter(file,fieldnames=columns,extrasaction="ignore",lineterminator="\n")
        writer.writeheader()
        for path in paths.values():
            writer.writerows(dict(step,benefit="",uncertainty="") for step in path)


if __name__=="__main__":
    generate()
