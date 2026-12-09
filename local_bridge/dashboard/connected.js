"use strict";
const view = document.querySelector("#view");
const picker = document.querySelector("#character");
const fmt = new Intl.NumberFormat("en", {minimumFractionDigits:2, maximumFractionDigits:2});
const labels = {default_pool:"Default pool", no_darkmoon:"No Darkmoon", no_t0_5:"No T0.5",
    no_expensive_craft:"No expensive crafted gear", dungeon:"Dungeon loot only", dungeon_quest:"Dungeon + quest", quest_priority:"Quest priority"};
const base = "/research/mission-005/";
let research, catalogue, items, roadmap, paths, lock, manifest, pack, status, snapshots = [];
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
const packLabel = () => `Mission 006 · Research Pack ${pack.manifest.version}`;
function gearing(role, id) { return research[role].profiles.find(r => r.id === id); }
function itemTitle(id) { return items.get(Number(id))?.name ?? ("Item " + id); }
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
function relicCards(role) {
    element(view,"h3","Idols · Mission 006");
    element(view,"p","Level 60 research contexts. Performance depends on gear, talents and encounter.");
    for (const item of pack.items.filter(item=>item.finding?.role===role)) {
        const card=element(view,"article");
        element(card,"h4",item.name+" · "+item.finding.context);
        element(card,"p",item.uses[role]+" · "+pack.evidence[item.finding.evidence]);
        const locations=item.routes.map(r=>[r.zone||r.zoneId,r.npc||r.npcName,r.name,r.spellId&&`Spell #${r.spellId}`].filter(Boolean).join(" · ")).filter(Boolean);
        element(card,"p",locations.join(" / ")||"Acquisition source unknown");
        for (const comparison of pack.relicComparisons.filter(r=>r.first===item.id && r.context===item.finding.context)) {
            element(card,"p",`Δ ${fmt.format(comparison.delta)} ± ${fmt.format(comparison.ci95_half)} ${comparison.metric.toUpperCase()} versus item #${comparison.second}`);
        }
    }
}
function hybrid() {
    const key=Object.keys(paths.paths).find(k=>/mixed|hybrid/.test(k));
    return paths.paths[key] ?? [];
}
function recommendations() {
    const row=current(), prefs=profile();
    if (!row || row.classFile!=="DRUID" || !row.gameBuild || obsolete(row) || status?.status!=="ready" || !row.capturedAt || Date.now()/1000-row.capturedAt>86400 || row.capturedAt>Date.now()/1000+300) return [];
    if (row.level<60) {
        const step=hybrid().find(r=>r.character_level>row.level);
        return step ? [{id:"level-"+step.order,type:"talent",label:step.name+" "+step.rank+" · level "+step.character_level,reason:"Feral hybrid leveling plan",confidence:"Estimate"}] : [];
    }
    const selected=gearing(prefs.role,research[prefs.role].restricted.default_pool?.winner) ?? gearing(prefs.role,research[prefs.role].reference_id);
    if (!Array.isArray(row.equipment)) return [];
    const equipped=new Set(row.equipment.map(r=>r.itemID));
    const knownProfessions=new Set((row.professions??[]).map(r=>r.name.toLowerCase()));
    const found=[];
    for(const entry of selected?.gear.items??[]) {
        if(!entry.id||equipped.has(entry.id)) continue;
        const item=items.get(entry.id), reason=item?.routes.find(r=>["dungeon","quest","dungeon_currency","t0_5"].includes(r.category)&&r.status==="default");
        const profession=item?.source_supplement?.personal_acquisition_profession;
        const id="item-"+entry.id;
        if(!reason || prefs.items[entry.id]==="Skip" || ["dismissed","later"].includes(prefs.decisions[id]) ||
            (profession && !knownProfessions.has(profession.toLowerCase()))) continue;
        const owned=prefs.items[entry.id]==="Owned";
        const dungeon=roadmap.dungeons.find(d=>d.targets.some(t=>t.item_id===entry.id));
        found.push({id,item:entry.id,type:owned?"equip":"item",role:prefs.role,label:itemTitle(entry.id),
            reason:[reason.zone_name,dungeon?.dungeon,reason.npc_name,Object.values(reason.source)[0]?.name].filter(Boolean).join(" · "),
            confidence:"Simulation verified reference",limits:"Personal performance requires a matching simulation.",source:selected.holdout.run});
    }
    return found.slice(0,3);
}
const titleCase=v=>typeof v==="string"&&v?v[0].toUpperCase()+v.slice(1).toLowerCase():null;
function ago(epoch) {
    if (typeof epoch!=="number"||!Number.isFinite(epoch)||epoch<=0) return "at an unknown time";
    const seconds=Date.now()/1000-epoch;
    if (seconds<-300) return "in the future (check the PC clock)";
    if (seconds<90) return "just now";
    if (seconds<3600) return Math.round(seconds/60)+" min ago";
    if (seconds<172800) return Math.round(seconds/3600)+" h ago";
    return Math.round(seconds/86400)+" days ago";
}
const bridgeIssues={
    changed:"The game was writing its save file. FCC retries automatically.",
    invalid:"The game save could not be understood. Showing the last good data.",
    unreadable:"The game save could not be opened. Check file permissions.",
    missing:"The game save file is gone. Log in and use /reload to recreate it.",
    storage:"The latest observation could not be stored. Check free disk space.",
};
// One plain-language summary of where the game data stands, used in the header and on Home.
function gameDataState() {
    if (!status) return {state:"loading",text:"Loading…"};
    const count=snapshots.length, chars=count+" character"+(count===1?"":"s");
    const read=status.loadedAt?Date.parse(status.loadedAt)/1000:null;
    if (status.status==="offline") return {state:"offline",text:count?"Offline · showing "+chars+" saved on this device":"Offline · research only",
        help:"Reconnect to the PC running FCC to see new game data."};
    if (status.status==="ready") return {state:"ok",text:"Game data up to date · "+chars+(read?" · read "+ago(read):"")};
    if (status.status==="stale") return {state:"warn",text:"Showing the last good game data · "+chars,help:bridgeIssues[status.issue]??"FCC will retry automatically."};
    return {state:"waiting",text:"Waiting for game data",help:"Log in to WoW Forever with the FCC addon enabled, then type /reload or log out."};
}
function step(list, done, title, detail) {
    const li=element(list,"li","",done?"done":"todo");
    element(li,"span",done?"✓":"",'step-mark').setAttribute("aria-hidden","true");
    const body=element(li,"div");
    element(body,"strong",title+(done?" · done":""));
    if (detail) element(body,"p",detail);
    return body;
}
function shortcutCards(parent, entries) {
    const grid=element(parent,"div","","shortcuts");
    for (const [hash,title,text] of entries) {
        const a=linkTo(grid,"",hash);a.className="shortcut";
        element(a,"strong",title);element(a,"span",text);
    }
}
function overview() {
    const row=current(), data=gameDataState();
    if(!row){
        const start=element(view,"article","","getting-started");
        element(start,"h3","Get started");
        element(start,"p","Three steps connect your characters. Research, items and dungeons already work without them.");
        const list=element(start,"ol","","steps");
        step(list,true,"Open Command Center","You are here. Keep this window or the FCC shortcut handy.");
        step(list,status?.status!=="unavailable"&&status?.status!=="offline","Install the addon",
            "Close WoW and run INSTALL-FCC.cmd, or extract the addon ZIP from the dist folder into Interface\\AddOns. Enable “Forever Command Center” on the character screen.");
        step(list,false,"Save a character",
            "Log in and type /reload, or log out. The character appears here within a few seconds; this page updates by itself.");
        if (data.help) element(start,"p",data.help,"callout "+data.state);
        element(view,"h3","Explore while you wait");
        shortcutCards(view,[["items","Item Library","Where every researched item drops and how to get it."],
            ["dungeons","Dungeons","Bosses, loot and level ranges."],["research","Research","Simulated Cat and Bear loadouts."],
            ["legacy","Legacy","Account challenges and point planning."]]);
        return;
    }
    const hero=element(view,"article","","hero");
    element(hero,"h3",row.name+" · Level "+row.level+" · "+(row.className??titleCase(row.classFile)??"Unknown"),"class-"+String(row.classFile??"").toLowerCase());
    element(hero,"p",[row.raceName,row.realm,"Saved in game "+ago(row.capturedAt)].filter(Boolean).join(" · "));
    if (typeof row.xp==="number"&&typeof row.xpMax==="number"&&row.xpMax>0&&row.xp<=row.xpMax&&row.level<60) {
        element(hero,"p",`${new Intl.NumberFormat("en").format(row.xp)} / ${new Intl.NumberFormat("en").format(row.xpMax)} XP · ${Math.floor(100*row.xp/row.xpMax)}% to level ${row.level+1}`);
        progress(hero,"Level progress",row.xp,row.xpMax);
    }
    if (row.capturedAt && Date.now()/1000-row.capturedAt>86400)
        element(hero,"p","This snapshot is "+ago(row.capturedAt).replace(" ago"," old")+". Log in and type /reload to refresh it. Suggestions are paused until then.","callout warn");
    if(obsolete(row)) linkTo(element(hero,"p","","callout warn"),"The game build changed since the research was made. Review what still applies.","patch");
    if (data.help && data.state!=="ok") element(hero,"p",data.help,"callout "+data.state);
    element(hero,"p","Character observed "+observation(row)+" · Bridge read "+(status.loadedAt?new Date(status.loadedAt).toLocaleString("en"):"Pending"),"fine-print");

    element(view,"h3","Up next");
    const prefs=profile();
    const suggested=recommendations();
    const source=legacySource(row), openDungeons=source?legacyOpenDungeons(source):[];
    const legacyNow=openDungeons.filter(d=>legacyCandidates(source,d.low,d.high).includes(row));
    if (legacyNow.length) {
        const box=element(view,"article","","suggestion legacy-suggestion");
        element(box,"h4","Legacy dungeons "+row.name+" can run now");
        const ul=element(box,"ul","","legacy-now");
        for (const d of legacyNow) {
            const li=element(ul,"li");element(li,"strong",d.name);
            li.append(" · level "+d.low+"–"+d.high+" · missing from "+[...new Set(d.challenges)].join(", "));
        }
        element(box,"p","Challenge credit is account-wide, so one run is enough on any character. Check the group finder before queueing.","fine-print");
        linkTo(box,"See all Legacy challenges","legacy");
    }
    if (!legacyNow.length && openDungeons.length) {
        const next=openDungeons.find(d=>d.low>row.level);
        if (next) linkTo(element(view,"p","","muted"),"Next missing Legacy dungeon for "+row.name+": "+next.name+" from level "+next.low+".","legacy");
    } else if (source===undefined && row.level<60) linkTo(element(view,"p","","muted"),"Log in with the FCC addon and /reload to import Legacy challenges and get dungeon suggestions.","legacy");
    if(!suggested.length&&!legacyNow.length) element(view,"p","Nothing urgent from the research for this character. Plan your next play session or browse items to set new goals.","muted");
    for(const r of suggested) {
        const box=element(view,"article","","suggestion");element(box,"h4",r.label);element(box,"p",r.reason);
        element(box,"p",r.confidence+(r.limits?" · "+r.limits:""),"fine-print");
        if(r.item) linkTo(box,"How to get it","items/"+r.item);
        const buttons=element(box,"div","","button-row");
        for(const [label,value,cls] of [["Add to goals","accepted","primary"],["Later","later","secondary"],["Dismiss","dismissed","secondary"]]) {
            const b=action(buttons,label,()=>{prefs.decisions[r.id]=value;if(value==="accepted"&&r.item) prefs.items[r.item]="Target";save();render();});
            b.className=cls;
        }
    }
    const goals=Object.entries(prefs.items).filter(([,mark])=>mark==="Target"||mark==="In progress");
    if (goals.length) {
        element(view,"h3","Your goals");
        const ul=element(view,"ul","","goal-list");
        for(const [id,mark] of goals.slice(0,6)) linkTo(element(ul,"li"),mark+" · "+itemTitle(id),"items/"+id);
        if (goals.length>6) element(view,"p",(goals.length-6)+" more in the Item Library.","muted");
    }
    const progressRows=historyRows.filter(e=>e.id===identity(row));
    if(progressRows.length>=2) {
        const prev=progressRows.at(-2);
        if(prev.facts.level!==row.level) element(view,"p",`Recorded level change: ${prev.facts.level} → ${row.level}`);
        else if(valid(row.xp)&&valid(prev.facts.xp)&&row.xp>=prev.facts.xp)
            element(view,"p",`XP since the previous retained observation: ${number(row.xp-prev.facts.xp)}`);
    }
    element(view,"h3","Shortcuts");
    shortcutCards(view,[["session","Plan next session","Pick an objective and tasks; take them into the game."],
        ["legacy","Legacy challenges","Missing dungeon criteria and point planning."],
        ["equipment","Equipment","What you wear compared with the research."],
        ["professions","Review profession projects","Skill levels, materials and trainer checks."]]);
}

async function integration() {
    const row=current(), prefs=profile();
    const text=element(view,"textarea");
    text.setAttribute("aria-label","Exchange package");
    const display = (value) => { text.value=typeof value==="string"?value:JSON.stringify(value,null,2); };
    const controls=element(view,"div");controls.className="controls";
    action(controls,"Advisor package",()=>display(advisorPacket(row,recommendations())));
    action(controls,"Copy",()=>navigator.clipboard.writeText(text.value));
    action(controls,"Download text",()=>download("fcc-exchange.txt",text.value));
    if(row) {
        const role=select(view,"Role priority",[["cat","Cat"],["bear","Bear"]],v=>{prefs.role=v;save();});
        role.value=prefs.role;
        const material=element(element(view,"label","Item ID or material"),"input");
        const price=element(element(view,"label","Manual price, copper"),"input"); price.type="number";price.min="0";
        action(view,"Save price",()=>{
            const key=material.value.trim(), value=Number(price.value);
            if(!key||key.length>100||!price.value||!Number.isSafeInteger(value)||value<0) throw new Error("Enter a name and a whole number.");
            prefs.prices={...prefs.prices,[key]:value};save();display(prefs.prices);
        });
        action(view,"Export Personal Plan JSON",()=>display(personalPlan(row,prefs)));
        action(view,"Import Personal Plan",()=>{
            const plan=validatePersonalPlan(parseImport(text.value),row);
            const mapped={target:"Target",owned:"Owned",ignored:"Skip"};
            for (const [id,mark] of Object.entries(plan.items)) prefs.items[id]=mapped[mark];
            prefs.role=plan.role; role.value=prefs.role;
            save(); display(plan);
        });
        action(view,"Addon targets package",()=>{
            const marks={target:"t",owned:"o",ignored:"i"};
            const entries=Object.entries(personalPlan(row,prefs).items);
            if (!entries.length) throw new Error("Mark at least one target first.");
            display("FCCPLAN1:"+entries.map(([id,mark])=>`${id}=${marks[mark]}`).join(","));
        });
    }
    const question=element(element(view,"label","Question for the agent"),"textarea");
    const packet=()=>({schemaVersion:1,kind:"AgentExchangePackage",characterId:row?.id??null,
        timestamp:new Date().toISOString(),gameBuild:row?.gameBuild??null,researchVersion:packLabel(),
        engineCommit:pack.manifest.engineCommit,referenceEngineCommit:manifest.engineCommit,source:"FCC Connected",dataFreshness:observation(row),
        snapshot:row?Object.fromEntries(["name","realm","level","classFile","raceFile","gameBuild","equipment","talents","talentStatus","talentConfigID","activeFormID","stats","professions","capturedAt"].map(k=>[k,row[k]??null])):null,
        goals:{role:prefs.role,items:prefs.items},recommendations:recommendations(),
        research:{cat:gearing("cat",research.cat.reference_id),bear:gearing("bear",research.bear.reference_id),relics:pack.relicComparisons},
        patchStatus:obsolete(row)?"build_mismatch":row?.gameBuild?"matching_build":"unknown",
        researchGaps:["Person-specific simulation pending","Bag and bank observations unavailable"],question:question.value.slice(0,2000)});
    action(view,"Agent Exchange JSON",()=>display(packet()));
    action(view,"Download Agent Exchange JSON",()=>download("fcc-agent-exchange.json",JSON.stringify(packet(),null,2)));
    action(view,"Readable summary",()=>display([row?.name??"Unknown character",row?"Level "+row.level:"",
        "Build "+(row?.gameBuild??"unknown"),"Research "+manifest.researchVersion,
        ...recommendations().map(r=>r.label+" · "+r.reason),question.value].join("\n")));
    action(view,"SimulationRequest",()=>display({schemaVersion:1,kind:"SimulationRequest",status:"input_review_required",
        characterId:row?.id??null,gameBuild:row?.gameBuild??null,engineCommit:manifest.engineCommit,
        source:"player_snapshot",researchVersion:manifest.researchVersion,timestamp:new Date().toISOString(),
        snapshot:row??null,role:prefs.role,referenceRun:gearing(prefs.role,research[prefs.role].reference_id)?.holdout.run,
        missingInputs:["verified talents and active spec","variant/enchant normalization","encounter, buffs and APL"]}));
    action(view,"Import agent analysis",()=>{
        const value=parseImport(text.value);
        if(!row||value.kind!=="AgentAnalysis"||value.characterId!==row.id||typeof value.analysis!=="string"||
            !value.analysis.trim()||value.analysis.length>5000) throw new Error("AgentAnalysis does not match the character or schema.");
        prefs.agentAnalysis={analysis:value.analysis,confidence:"Estimate",receivedAt:new Date().toISOString()};
        save(); display(prefs.agentAnalysis);
    });
    if(prefs.agentAnalysis) details(view,"Saved agent analysis · Estimate",prefs.agentAnalysis);
    action(view,"Download backup",()=>download("fcc-backup.json",JSON.stringify(state,null,2)));
    action(view,"Import backup without overwriting",async()=>{
        const restored=validateBackup(parseImport(text.value));
        await anywhere.api("migrate-browser",{profiles:restored.profiles,history:[]});
        await anywhere.sync(); await render();
    });
    const formats=await get("/research/mission-004/export-samples.json");
    for(const [key,label] of [["talent_paths","Leveling Codex and WoWSims"],["stat_weights","Sharpie Pawn · pre-BiS Cat"],["gear","Sharpie Laboratory"]])
        details(view,label,formats[key]);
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
            const selected=sections.find(([key])=>key===hash)??sections.find(([key])=>key===(location.pathname==="/"?"roster":"command"));
            const [id,title,build]=selected;
            for(const a of document.querySelectorAll("#tabs a, #quickbar a")) {
                if(a.hash==="#"+id) a.setAttribute("aria-current","page");
                else a.removeAttribute("aria-current");
            }
            view.replaceChildren();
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
        document.querySelector("#role").value=profile().role;
    }
    const health=document.querySelector("#metadata"), data=gameDataState();
    health.textContent=data.text;health.dataset.state=data.state;
    health.title=packLabel()+" · Bridge "+status.status+(status.loadedAt?" · "+new Date(status.loadedAt).toLocaleString("en"):"");
    const bridgeChanged=status.status!==previousBridgeStatus;
    previousBridgeStatus=status.status;
    if(changed||(bridgeChanged&&["","#command","#legacy"].includes(location.hash))) await render();
}
async function init() {
    let talents;
    [research,catalogue,lock,manifest,pack,paths,talents]=await Promise.all([
        get(base+"smart-bis.json"),get(base+"gear-universe.json"),get(base+"ENGINE_LOCK.json"),
        get("/research/manifest.json"),get("/research/research-pack.json"),get("/research/mission-003/leveling-paths.json"),
        get("/research/mission-002-talent-catalog.json")]);
    workingAssets.set("legacyDungeons",await get("/research/legacy-dungeons.json").catch(()=>({dungeons:[]})));
    items=new Map(catalogue.items.map(i=>[i.id,i]));
    roadmap=await get(base+"dungeon-roadmap.json");
    workingAssets.set("talents",talents);
    startUnified();
    renderSyncControls();
    await anywhere.load();
    await refresh();
    await anywhere.sync();
    await refresh();
    if(anywhere.online()) void refreshHistory();
    setInterval(async()=>{
        if(document.visibilityState==="visible") {await anywhere.sync();await refresh();}
    },20000);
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
