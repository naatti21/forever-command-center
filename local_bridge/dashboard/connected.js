"use strict";
const view = document.querySelector("#view");
const picker = document.querySelector("#character");
const fmt = new Intl.NumberFormat("en", {minimumFractionDigits:2, maximumFractionDigits:2});
const labels = {default_pool:"Default pool", no_darkmoon:"No Darkmoon", no_t0_5:"No T0.5",
    no_expensive_craft:"No expensive crafted gear", dungeon:"Dungeon loot only", dungeon_quest:"Dungeon + quest", quest_priority:"Quest priority"};
const base = "/research/mission-005/";
let research, catalogue, items, roadmap, paths, lock, manifest, pack, mission007, itemIcons, gearNames, status, snapshots = [];
const cache = new Map();
const stateKey = "fcc.connected.v1";
let state = {schemaVersion:1,profiles:{}};
try {
    const saved=localStorage.getItem(stateKey);
    if(saved) state=validateBackup(parseImport(saved));
} catch {
    document.addEventListener("DOMContentLoaded",()=>element(document.querySelector("main"),"p","Saved plan could not be read."));
}

function element(parent, tag, text = "", className) {
    const node = document.createElement(tag);
    node.textContent = text;
    if(className) node.className = className;
    parent.append(node);
    return node;
}
function action(parent, title, cb) {
    const b = element(parent, "button", title);
    b.addEventListener("click", async () => {
        try { await cb(); }
        catch (error) { element(parent, "p", error.message); }
    });
    return b;
}
function details(parent, title, data) {
    const box = element(parent, "details");
    element(box, "summary", title);
    element(box, "pre", JSON.stringify(data, null, 2));
}
function select(parent, label, options, changed) {
    const box = element(parent, "label", label);
    const input = element(box, "select");
    for (const [value, name] of options) element(input, "option", name).value = value;
    input.onchange = () => changed(input.value);
    return input;
}
function download(name, data) {
    const url = URL.createObjectURL(new Blob([data], {type:"application/json"}));
    const a = document.createElement("a");
    a.href = url; a.download = name; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function get(url, type = "json") {
    if (!cache.has(url)) cache.set(url, fetch(url).then(r => {
        if (!r.ok) throw new Error("Research file unavailable: " + url);
        return r[type]();
    }).catch(error => { cache.delete(url); throw error; }));
    return cache.get(url);
}
const current = () => snapshots.find(row => identity(row) === picker.value);
const identity = row => JSON.stringify([row.realm ?? null, row.firstName, row.surname]);
const legacyPlan = structuredClone(state);
const sharedBases=new Map();
let saveSequence=Promise.resolve(), sharedReady=false;
function applySharedProfiles() {
    if(!anywhere.generation()) return;
    if(!sharedReady) {
        sharedReady=true;
        state={schemaVersion:1,profiles:{}};
    }
    for(const entry of anywhere.values("profile")) {
        const base=sharedBases.get(entry.key);
        if(base && JSON.stringify(state.profiles[entry.key])!==JSON.stringify(base.value)) continue;
        state.profiles[entry.key]=structuredClone(entry.value);sharedBases.set(entry.key,entry);
    }
}
function save() {
    if(!sharedReady) throw new Error("Complete the first online sync before editing shared goals.");
    const updates=Object.entries(state.profiles).filter(([key,value])=>
        JSON.stringify(value)!==JSON.stringify(sharedBases.get(key)?.value)).map(([key,value])=>[key,structuredClone(value)]);
    saveSequence=saveSequence.then(async()=>{
        for(const [key,value] of updates) {
            const previous=sharedBases.get(key), current=anywhere.get("profile",key);
            if(previous && current && JSON.stringify(previous.value)===JSON.stringify(current.value)) sharedBases.set(key,current);
            await anywhere.enqueue("profile",key,value,sharedBases.get(key));
            sharedBases.set(key,anywhere.get("profile",key));
        }
    }).catch(error=>{document.querySelector("#offline-install").textContent=error.message;});
    return saveSequence;
}
function profile() {
    if (!current()) return {items:{}, prices:{}, decisions:{}, role:ui.role??"cat"};
    return state.profiles[identity(current())] ??= {items:{}, prices:{}, decisions:{}, role:"cat"};
}
function observation(row) {
    if (!row?.capturedAt) return "Observation time unknown";
    const age = Math.max(0, Date.now()/1000 - row.capturedAt);
    return new Date(row.capturedAt*1000).toLocaleString("en") + (age > 86400 ? " · stale" : "");
}
const obsolete = row => Boolean(row?.gameBuild && row.gameBuild !== lock.game_build);
const packLabel = () => `Research Pack ${mission007.packVersion}`;
function gearing(role, id) { return research[role].profiles.find(r => r.id === id); }
function itemTitle(id) { return items.get(Number(id))?.name ?? ("Item " + id); }
function iconFor(parent,id) {
    const slug=(packItems().get(id)?.icon??items.get(id)?.raw.icon)?.toLowerCase();
    const position=itemIcons?.[slug];
    if (!Array.isArray(position)) return;
    const icon=element(parent,"span","","item-icon");
    icon.setAttribute("aria-hidden","true");
    icon.style.backgroundPosition=`-${position[0]}px -${position[1]}px`;
    return icon;
}
function gearList(parent, gear) {
    const ul = element(parent, "ul");
    for (const [slot, entry] of (gear?.items ?? []).entries()) {
        if (!entry.id) continue;
        const enchant = catalogue.enchants.find(e => e.effectId === entry.enchant && [e.type, ...(e.extraTypes ?? [])].includes(items.get(entry.id)?.raw.type));
        element(ul, "li", itemTitle(entry.id) + (entry.randomSuffix ? " · suffix " + entry.randomSuffix : "") +
            (entry.enchant ? " · " + (enchant?.name ?? "enchant " + entry.enchant) : ""));
    }
}
function itemRoutes(parent, item) {
    if (!item) return;
    if (item.pool === "unresolved") element(parent,"p","Availability needs verification.");
    const extra = item.source_supplement;
    if (extra?.personal_acquisition_profession) element(parent,"p","Character profession required · " + extra.personal_acquisition_profession);
    for (const route of item.routes) {
        const source = Object.values(route.source)[0];
        const description = typeof source === "object" ? (source.name ?? source.otherName ?? "") : "";
        element(parent,"p",[route.category,route.zone_name,route.npc_name,description].filter(Boolean).join(" · "));
        if (route.reagents) element(parent,"p",Object.entries(route.reagents).map(([name,n])=>n+" × "+name).join(", "));
    }
}
function compareCard(parent, label, role, row) {
    const card = element(parent, "article");
    element(card, "h3", label);
    if (!row) { element(card,"p","No verified profile."); return; }
    const m = row.holdout;
    const value = role === "cat" ? m.mean : m.tps;
    const ci = role === "cat" ? m.ci95_halfwidth : m.tps_ci95_half;
    element(card,"strong",fmt.format(value)+" ± "+fmt.format(ci)+" "+(role==="cat"?"DPS":"TPS"));
    if (role === "cat") element(card,"p",fmt.format(100*value/gearing("cat",research.cat.reference_id).holdout.mean)+" % of the Cat reference");
    else bearMetrics(card,m);
    element(card,"p","Simulated loadout · "+research[role].context+" · "+manifest.researchVersion);
    element(card,"p","Talents "+row.talents+" · APL "+row.apl);
    const box = element(card,"details"); element(box,"summary","Equipment, enchants and routes");
    gearList(box,row.gear);
    for (const entry of row.gear.items.filter(e=>e.id)) {
        const item = items.get(entry.id);
        const info = element(box,"details"); element(info,"summary",itemTitle(entry.id)+(item?.raw.setName ? " · "+item.raw.setName : ""));
        itemRoutes(info,item);
    }
    details(card,"Run and sample",m);
}
function bearMetrics(parent,m) {
    const values=[["DTPS",m.dtps],["Health",m.health],["Armor",m.armor],["Effective Health",m.landed_physical_ehp],
      ["Dodge %",m.dodge_sheet_percent],["Rage",m.rage_gained],["Rage waste",m.rage_wasted],["TMI",m.tmi],["Healer HPS",m.healer_attempted_hps]];
    element(parent,"p",values.filter(([,v])=>typeof v==="number").map(([k,v])=>k+" "+fmt.format(v)).join(" · "));
    if (m.death_ci95) element(parent,"p","Simulated death probability "+fmt.format(m.death_probability*100)+" % · 95% interval "+m.death_ci95.map(x=>fmt.format(x*100)).join("–")+" %");
}
// What to do next for any class: the next pick of the saved talent plan and the biggest upgrades within reach.
function recommendations() {
    const row=current(), prefs=profile(), now=Date.now()/1000;
    if (!row?.gameBuild || obsolete(row) || status?.status!=="ready" || !row.capturedAt || now-row.capturedAt>86400 || row.capturedAt>now+300) return [];
    const found=[], trees=workingAssets.get("talentTrees")?.classes?.[row.classFile]?.trees, plan=prefs.talentPlans?.[row.classFile]?.talents;
    if (trees && plan && Array.isArray(row.talents)) {
        const want=talentPlan.decode(trees,plan), have=talentPlan.fromLearned(trees,row.talents)?.ranks;
        const order=want&&have&&talentPlan.order(trees,want,have), step=order&&!order.offPlan.length&&order.steps[0];
        if (step) found.push({id:"talent-"+step.tree+"-"+step.index,type:"talent",label:trees[step.tree].talents[step.index].name+" "+step.rank+" · level "+(order.start+10),
            reason:"Next in your talent plan",confidence:"Your plan"});
    }
    const weights=gearWeights();
    if (weights && Array.isArray(row.equipment)) for (const [,up] of [...slotUpgrades(row.equipment,weights,row.level,row)].sort((x,y)=>y[1].gain-x[1].gain)) {
        const id="item-"+up.id;
        if (prefs.items[up.id]==="Skip" || ["dismissed","later"].includes(prefs.decisions[id])) continue;
        const owned=prefs.items[up.id]==="Owned", tested=researchedFor(up.id).find(r=>r.guide===weights.guide?.id);
        found.push({id,item:up.id,type:owned?"equip":"item",role:weights.guide?.id,label:itemTitle(up.id),
            reason:[weights.name+" "+pointsText(up.gain)+" points",sourceText(packItems().get(up.id))].filter(Boolean).join(" · "),
            confidence:tested&&tested.points==null?"Simulated at level 60":"Estimate",limits:"Points use weights measured at level 60."});
        if (found.length>=3) break;
    }
    return found;
}
async function integration() {
    const row=current(), prefs=profile(), guide=currentGuide(), druid=!row||row.classFile==="DRUID";
    const card=(parent,title,intro)=>{const c=element(parent,"article","","settings-card");element(c,"h3",title);if(intro)element(c,"p",intro,"fine-print");return c;};
    // The package box: every button below fills it; copy or download from here.
    const out=card(view,"Package","Pick what to build below. The result appears here to copy, download or edit before importing.");
    out.classList.add("exchange-output");
    const text=element(out,"textarea");
    text.setAttribute("aria-label","Exchange package");
    text.placeholder="Nothing built yet.";
    const display = (value) => { text.value=typeof value==="string"?value:JSON.stringify(value,null,2); out.scrollIntoView?.({block:"nearest",behavior:"smooth"}); };
    const controls=element(out,"div","","controls action-row");
    action(controls,"Copy",()=>navigator.clipboard.writeText(text.value));
    action(controls,"Download text",()=>download("fcc-exchange.txt",text.value)).className="secondary";
    const grid=element(view,"div","","settings-grid");
    const ask=card(grid,"Ask an agent","Build a package with this character, gear, goals and research to paste into ChatGPT, Claude or another agent. Paste its AgentAnalysis reply into the box above and import it.");
    const question=element(element(ask,"label","Question for the agent"),"textarea");
    const packet=()=>({schemaVersion:1,kind:"AgentExchangePackage",characterId:row?.id??null,
        timestamp:new Date().toISOString(),gameBuild:row?.gameBuild??null,researchVersion:packLabel(),
        engineCommit:pack.manifest.engineCommit,referenceEngineCommit:manifest.engineCommit,source:"FCC Connected",dataFreshness:observation(row),
        snapshot:row?Object.fromEntries(["name","realm","level","classFile","raceFile","gameBuild","equipment","talents","talentStatus","talentConfigID","activeFormID","stats","professions","capturedAt"].map(k=>[k,row[k]??null])):null,
        goals:{role:druid?prefs.role:guide?.id??null,build:guide?.id??null,items:prefs.items},recommendations:recommendations(),
        research:{model:workingAssets.get("builds")?.model??null,engine:workingAssets.get("builds")?.engine??null,
            build:guide?{id:guide.id,label:guide.label,statWeights:guide.w,...researchBuilds()[guide.id]}:null,
            ...(druid?{cat:gearing("cat",research.cat.reference_id),bear:gearing("bear",research.bear.reference_id),
                bearStatus:"historical_missions_005_006",relics:pack.relicComparisons,relicStatus:{cat:"tested_contexts",bear:"historical_mission_006"}}:{})},
        patchStatus:obsolete(row)?"build_mismatch":row?.gameBuild?"matching_build":"unknown",
        researchGaps:["Person-specific simulation pending","Bag and bank observations unavailable"],question:question.value.slice(0,2000)});
    const askButtons=element(ask,"div","","action-row");
    action(askButtons,"Agent Exchange JSON",()=>display(packet()));
    action(askButtons,"Readable summary",()=>display([row?.name??"Unknown character",row?"Level "+row.level:"",
        "Build "+(row?.gameBuild??"unknown"),"Research "+manifest.researchVersion,
        ...recommendations().map(r=>r.label+" · "+r.reason),question.value].join("\n"))).className="secondary";
    action(askButtons,"Advisor package",()=>display(advisorPacket(row,recommendations()))).className="secondary";
    action(askButtons,"SimulationRequest",()=>display({schemaVersion:1,kind:"SimulationRequest",status:"input_review_required",
        characterId:row?.id??null,gameBuild:row?.gameBuild??null,engineCommit:manifest.engineCommit,
        source:"player_snapshot",researchVersion:manifest.researchVersion,timestamp:new Date().toISOString(),
        snapshot:row??null,role:guide?.id??prefs.role,preset:guide?.preset??null,...(druid?{referenceRun:gearing(prefs.role,research[prefs.role].reference_id)?.holdout.run}:{}),
        missingInputs:["verified talents and active spec","variant/enchant normalization","encounter, buffs and APL"]})).className="secondary";
    action(askButtons,"Download Agent Exchange JSON",()=>download("fcc-agent-exchange.json",JSON.stringify(packet(),null,2))).className="secondary";
    action(askButtons,"Import agent analysis",()=>{
        const value=parseImport(text.value);
        if(!row||value.kind!=="AgentAnalysis"||value.characterId!==row.id||typeof value.analysis!=="string"||
            !value.analysis.trim()||value.analysis.length>5000) throw new Error("AgentAnalysis does not match the character or schema.");
        prefs.agentAnalysis={analysis:value.analysis,confidence:"Estimate",receivedAt:new Date().toISOString()};
        save(); display(prefs.agentAnalysis);
    }).className="secondary";
    if(prefs.agentAnalysis) details(ask,"Saved agent analysis · Estimate",prefs.agentAnalysis);
    if(row) {
        const plan=card(grid,"Wishlist and addon targets","Move this character's wishlist between devices or tools, or send it to the in-game addon (Targets → Import Personal Plan).");
        const role=select(plan,"Role priority",[["cat","Cat"],["bear","Bear"]],v=>{prefs.role=v;delete prefs.gearSpec;save();});
        role.value=prefs.role; role.parentElement.hidden=!druid;
        const planButtons=element(plan,"div","","action-row");
        action(planButtons,"Addon targets package",()=>{
            const marks={target:"t",owned:"o",ignored:"i"};
            const entries=Object.entries(personalPlan(row,prefs).items);
            if (!entries.length) throw new Error("Mark at least one target first.");
            display("FCCPLAN1:"+entries.map(([id,mark])=>`${id}=${marks[mark]}`).join(","));
        });
        action(planButtons,"Export Personal Plan JSON",()=>display(personalPlan(row,prefs))).className="secondary";
        action(planButtons,"Import Personal Plan",()=>{
            const plan=validatePersonalPlan(parseImport(text.value),row);
            const mapped={target:"Target",owned:"Owned",ignored:"Skip"};
            for (const [id,mark] of Object.entries(plan.items)) prefs.items[id]=mapped[mark];
            prefs.role=plan.role; delete prefs.gearSpec; role.value=prefs.role;
            save(); display(plan);
        }).className="secondary";
        const prices=card(grid,"Material prices","Your own auction house prices, used when comparing crafted items.");
        const form=element(prices,"div","","form-grid");
        const material=element(element(form,"label","Item ID or material"),"input");
        const price=element(element(form,"label","Manual price, copper"),"input"); price.type="number";price.min="0";
        action(prices,"Save price",()=>{
            const key=material.value.trim(), value=Number(price.value);
            if(!key||key.length>100||!price.value||!Number.isSafeInteger(value)||value<0) throw new Error("Enter a name and a whole number.");
            prefs.prices={...prefs.prices,[key]:value};save();display(prefs.prices);
        }).className="secondary";
    }
    const backup=card(grid,"Backup","Everything FCC stores for you: goals, wishlists and history. Importing adds missing data and never overwrites.");
    const backupButtons=element(backup,"div","","action-row");
    action(backupButtons,"Download backup",()=>download("fcc-backup.json",JSON.stringify(state,null,2)));
    action(backupButtons,"Import backup without overwriting",async()=>{
        const restored=validateBackup(parseImport(text.value));
        await anywhere.api("migrate-browser",{profiles:restored.profiles,history:[]});
        await anywhere.sync(); await render();
    }).className="secondary";
    // The samples are Feral Druid files.
    if(!druid) return;
    const formats=await get("/research/mission-004/export-samples.json");
    const more=element(view,"details","","exchange-formats");
    element(more,"summary","Export formats for other tools");
    for(const [key,label] of [["talent_paths","Leveling Codex and WoWSims"],["stat_weights","Sharpie Pawn · pre-BiS Cat"],["gear","Sharpie Laboratory"]])
        details(more,label,formats[key]);
}

function personalPlan(row,prefs) {
    const marks={Target:"target","In progress":"target",Owned:"owned",Equipped:"owned",Skip:"ignored"};
    return validatePersonalPlan({schemaVersion:1,kind:"PersonalPlan",characterId:row.id,role:prefs.role,
        items:Object.fromEntries(Object.entries(prefs.items).filter(([,v])=>Object.hasOwn(marks,v)).map(([id,v])=>[id,marks[v]]))},row);
}
function validatePersonalPlan(plan,row) {
    if (plan.kind!=="PersonalPlan" || plan.characterId!==row.id || !["cat","bear"].includes(plan.role)
        || !plan.items || typeof plan.items!=="object" || Array.isArray(plan.items)
        || Object.keys(plan.items).length>200 || Object.entries(plan.items).some(([id,mark])=>
            !/^[1-9]\d{0,9}$/.test(id) || Number(id)>2147483647 || !["target","owned","ignored"].includes(mark))) {
        throw new Error("Plan does not match the selected character or schema.");
    }
    return {schemaVersion:1,kind:plan.kind,characterId:plan.characterId,role:plan.role,items:plan.items};
}

function parseImport(text) {
    if(text.length>200000) throw new Error("Import exceeds the size limit.");
    const result=JSON.parse(text);
    if(!result || result.schemaVersion!==1 || Array.isArray(result)) throw new Error("Unsupported schema version.");
    return result;
}
function validateBackup(value) {
    function object(input) { return input && typeof input==="object"&&!Array.isArray(input); }
    function map(input,check) {
        return object(input)&&Object.entries(input).every(([k,v])=>k.length<=500&&!["__proto__","constructor","prototype"].includes(k)&&check(v));
    }
    function equipment(value) {
        return value==null || (object(value)&&Array.isArray(value.items)&&value.items.length<=19&&
            value.items.every(e=>object(e)&&Number.isSafeInteger(e.slot)&&e.slot>=1&&e.slot<=19&&
                Number.isSafeInteger(e.itemID)&&e.itemID>0&&e.itemID<=2147483647&&
                (e.link==null||typeof e.link==="string"&&e.link.length<=1024)));
    }
    if(!map(value.profiles,p=>object(p)&&["cat","bear"].includes(p.role)&&
        map(p.items,v=>["Unknown","Owned","Equipped","Target","In progress","Skip"].includes(v))&&
        map(p.prices,v=>Number.isSafeInteger(v)&&v>=0)&&
        map(p.decisions,v=>["accepted","dismissed","later"].includes(v))&&
        (p.materials==null||map(p.materials,v=>Number.isSafeInteger(v)&&v>=0&&v<=1000000))&&
        equipment(p.savedEquipment)&&(p.equipmentSets==null||map(p.equipmentSets,equipment))&&
        (p.statWeights==null||map(p.statWeights,w=>object(w)&&object(w.w)&&Number.isSafeInteger(w.at)))&&
        (!p.agentAnalysis||(typeof p.agentAnalysis.analysis==="string"&&p.agentAnalysis.analysis.length<=5000))))
        throw new Error("Unknown backup format.");
    return {schemaVersion:1,profiles:value.profiles};
}
let redrawRequested=false, drawing=false, snapshotSignature, previousBridgeStatus;
async function render() {
    redrawRequested=true;
    if(drawing) return;
    drawing=true;
    try {
        while(redrawRequested) {
            redrawRequested=false;
            const [hash,target]=location.hash.slice(1).split("/");
            const selected=sections.find(([key])=>key===(hash==="session"?"command":hash))??sections[0];
            const [id,title,build]=selected;
            for(const a of document.querySelectorAll("#tabs a")) {
                if(a.hash==="#"+id) a.setAttribute("aria-current","page");
                else a.removeAttribute("aria-current");
            }
            const settings=document.querySelector("#settings-controls");
            settings.hidden=true;
            document.body.append(settings);
            view.replaceChildren();
            document.body.dataset.view=id;
            document.body.classList.toggle("not-druid",Boolean(current())&&current().classFile!=="DRUID");
            document.body.classList.toggle("phone-plan",id==="command" && target!=="pc" && Boolean(driveBackup.briefing()));
            anywhere.displayStatus();
            element(view,"h2",title);
            try { await build(target); }
            catch(error) { element(view,"p",error.message); }
        }
    } finally { drawing=false; }
}
async function refresh() {
    status=anywhere.snapshot()??{status:"offline",snapshot:{characters:snapshots}};
    const newRows=status.snapshot?.characters??[];
    const signature=JSON.stringify(newRows);
    const changed=signature!==snapshotSignature;
    if(changed) {
        snapshotSignature=signature;snapshots=newRows;
        if(anywhere.online()&&status.status==="ready") void refreshHistory();
        const prior=picker.value||ui.character;
        picker.replaceChildren();
        if (!snapshots.length) element(picker,"option","No snapshot").value="";
        for(const row of snapshots) element(picker,"option",row.name+(row.realm?" · "+row.realm:"")).value=identity(row);
        const preferred=snapshots.find(r=>identity(r)===prior)??snapshots.find(r=>r.name===preferredMain)??snapshots[0];
        if(preferred) picker.value=identity(preferred);
        anywhere.displayStatus();
        document.querySelector("#role").value=profile().role;
    }
    document.querySelector("#metadata").textContent=(anywhere.appVersion()?"FCC "+anywhere.appVersion()+" · ":"")+packLabel()+" · Bridge "+status.status+(status.loadedAt?" · "+new Date(status.loadedAt).toLocaleString("en"):"");
    const bridgeChanged=status.status!==previousBridgeStatus;
    previousBridgeStatus=status.status;
    driveBackup.refresh();
    if(changed||(bridgeChanged&&["", "#command","#session","#legacy"].includes(location.hash))) await render();
}
async function init() {
    let talents;
    [research,catalogue,lock,manifest,pack,paths,talents,mission007,itemIcons,gearNames]=await Promise.all([
        get(base+"smart-bis.json"),get(base+"gear-universe.json"),get(base+"ENGINE_LOCK.json"),
        get("/research/manifest.json"),get("/research/research-pack.json"),get("/research/mission-003/leveling-paths.json"),
        get("/research/mission-002-talent-catalog.json"),get("/research/mission-007/candidate.json"),get("/item-icons.json").catch(()=>({})),get("/gear-names.json").catch(()=>({}))]);
    const [legacyTree,legacyDungeons,legacyRoute]=await Promise.all([get("/research/legacy-tree.json").catch(()=>null),get("/research/legacy-dungeons.json").catch(()=>null),get("/research/legacy-route.json").catch(()=>null)]);
    workingAssets.set("legacyRoute",legacyRoute);workingAssets.set("legacyTree",legacyTree);workingAssets.set("legacyDungeons",legacyDungeons);
    const [builds,guides,gearCatalog,talentTrees]=await Promise.all([get("/research/builds.json").catch(()=>null),get("/spec-guides.json").catch(()=>null),get("/gear-catalog.json").catch(()=>null),get("/talent-trees.json").catch(()=>null)]);
    workingAssets.set("builds",builds);workingAssets.set("guides",guides);workingAssets.set("gearCatalog",gearCatalog);
    if(talentTrees) workingAssets.set("talentTrees",talentTrees);
    if(legacyDungeons) briefingModel.useDungeonCatalog(legacyModel.dungeonCatalog(legacyDungeons,ui.legacyBands??{}));
    items=new Map(catalogue.items.map(i=>[i.id,i]));
    roadmap=await get(base+"dungeon-roadmap.json");
    workingAssets.set("talents",talents);
    startUnified();
    renderSyncControls();
    await anywhere.load();
    document.addEventListener("visibilitychange",()=>{
        if (document.visibilityState==="visible") driveBackup.refresh();
    });
    await refresh();
    await anywhere.sync();
    await refresh();
    if(anywhere.online()) void refreshHistory();
    pollReady=true;
    setInterval(()=>{ if(document.visibilityState==="visible") void pollNow(); },20000);
    // Keep "x min ago" current between syncs.
    setInterval(()=>{
        if(document.visibilityState==="visible") {
            anywhere.displayStatus();
            if(document.body.classList.contains("phone-plan")) render();
        }
    },60000);
}
// One background sync with the PC: every 20 s while visible, and at once when the app comes back into view.
let polling=null, pollReady=false;
function pollNow() {
    if(!pollReady) return Promise.resolve();
    polling??=(async()=>{
        const before=JSON.stringify(state.profiles);
        await anywhere.sync();await refresh();
        if(before!==JSON.stringify(state.profiles)&&["", "#command","#session","#legacy"].includes(location.hash)) await render();
    })().finally(()=>{polling=null;});
    return polling;
}
document.addEventListener("DOMContentLoaded",()=>init().catch(error=>{
    document.querySelector("#metadata").textContent=error.message;
}));

function advisorPacket(row, rows, timestamp = Math.floor(Date.now()/1000)) {
    if (!row?.gameBuild || obsolete(row) || !row.realm) throw new Error("Advisor requires a realm and compatible build.");
    if (!row.capturedAt || timestamp-row.capturedAt>86400) throw new Error("Refresh observations older than 24 hours in game.");
    const hex = text => Array.from(new TextEncoder().encode(text),n=>n.toString(16).padStart(2,"0")).join("");
    const body = [hex(row.id),row.gameBuild,"M005",timestamp,...rows.slice(0,3).map(r=>
        [r.item??0,r.type,hex(r.label),hex(r.reason||"Mission 005")].join(","))].join(";");
    if (!rows.length) throw new Error("No current recommendations for this character.");
    if (body.length>3900) throw new Error("Advisor package exceeds the size limit.");
    let sum=1;
    for(const c of body) sum=(sum*33+c.charCodeAt(0))%65521;
    return "FCC1:"+sum+":"+body;
}
