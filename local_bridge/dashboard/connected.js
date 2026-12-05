"use strict";
const view = document.querySelector("#view");
const picker = document.querySelector("#character");
const fmt = new Intl.NumberFormat("fi-FI", {minimumFractionDigits:2, maximumFractionDigits:2});
const tabNames = ["Overview", "Cat", "Bear", "Gear Intelligence", "Progression", "Talent Synergy", "Research & Patch", "Settings / Integration"];
const labels = {default_pool:"Oletushaku", no_darkmoon:"No Darkmoon", no_t0_5:"No T0.5",
    no_expensive_craft:"No expensive crafted gear", dungeon:"Dungeon loot only", dungeon_quest:"Dungeon + quest", quest_priority:"Quest-painotteinen"};
const base = "/research/mission-005/";
let research, catalogue, items, roadmap, paths, lock, manifest, pack, status, snapshots = [], tab = 0;
const cache = new Map();
const stateKey = "fcc.connected.v1";
let state = {schemaVersion:1,profiles:{}};
try {
    const saved=localStorage.getItem(stateKey);
    if(saved) state=validateBackup(parseImport(saved));
} catch {
    document.addEventListener("DOMContentLoaded",()=>element(document.querySelector("main"),"p","Tallennettua suunnitelmaa ei voitu lukea."));
}

function element(parent, tag, text = "") {
    const node = document.createElement(tag);
    node.textContent = text;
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
        if (!r.ok) throw new Error("Aineisto ei saatavilla: " + url);
        return r[type]();
    }).catch(error => { cache.delete(url); throw error; }));
    return cache.get(url);
}
const current = () => snapshots.find(row => identity(row) === picker.value);
const identity = row => JSON.stringify([row.realm ?? null, row.firstName, row.surname]);
const save = () => localStorage.setItem(stateKey, JSON.stringify(state));
function profile() {
    if (!current()) return {items:{}, prices:{}, decisions:{}, role:"cat"};
    return state.profiles[identity(current())] ??= {items:{}, prices:{}, decisions:{}, role:"cat"};
}
function observation(row) {
    if (!row?.capturedAt) return "Aika tuntematon";
    const age = Math.max(0, Date.now()/1000 - row.capturedAt);
    return new Date(row.capturedAt*1000).toLocaleString("fi") + (age > 86400 ? " · vanhentunut" : "");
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
function csv(text) {
    const rows = []; let row = [], field = "", quoted = false;
    for (let i=0; i<text.length; i++) {
        const c = text[i];
        if (c === '"') {
            if (quoted && text[i+1] === '"') { field += '"'; i++; }
            else quoted = !quoted;
        } else if (!quoted && (c === "," || c === "\n")) {
            row.push(field); field = "";
            if (c === "\n") { rows.push(row); row = []; }
        } else if (c !== "\r" || quoted) field += c;
    }
    if (row.length || field) rows.push([...row,field]);
    const keys = rows.shift();
    return rows.map(fields => Object.fromEntries(keys.map((key,i) => [key,fields[i]])));
}
function itemRoutes(parent, item) {
    if (!item) return;
    if (item.pool === "unresolved") element(parent,"p","Saatavuus vaatii tarkistuksen.");
    const extra = item.source_supplement;
    if (extra?.personal_acquisition_profession) element(parent,"p","Hahmon oma ammatti · " + extra.personal_acquisition_profession);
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
    if (!row) { element(card,"p","Varmistettu profiili puuttuu."); return; }
    const m = row.holdout;
    const value = role === "cat" ? m.mean : m.tps;
    const ci = role === "cat" ? m.ci95_halfwidth : m.tps_ci95_half;
    element(card,"strong",fmt.format(value)+" ± "+fmt.format(ci)+" "+(role==="cat"?"DPS":"TPS"));
    if (role === "cat") element(card,"p",fmt.format(100*value/gearing("cat",research.cat.reference_id).holdout.mean)+" % Cat-vertailusta");
    else bearMetrics(card,m);
    element(card,"p","Simuloitu kokonainen setti · "+research[role].context+" · "+manifest.researchVersion);
    element(card,"p","Talentit "+row.talents+" · APL "+row.apl);
    const box = element(card,"details"); element(box,"summary","Gear, enchantit ja reitit");
    gearList(box,row.gear);
    for (const entry of row.gear.items.filter(e=>e.id)) {
        const item = items.get(entry.id);
        const info = element(box,"details"); element(info,"summary",itemTitle(entry.id)+(item?.raw.setName ? " · "+item.raw.setName : ""));
        itemRoutes(info,item);
    }
    details(card,"Ajotunniste ja otos",m);
}
function bearMetrics(parent,m) {
    const values=[["DTPS",m.dtps],["Health",m.health],["Armor",m.armor],["Effective Health",m.landed_physical_ehp],
      ["Dodge %",m.dodge_sheet_percent],["Rage",m.rage_gained],["Rage waste",m.rage_wasted],["TMI",m.tmi],["Healer HPS",m.healer_attempted_hps]];
    element(parent,"p",values.filter(([,v])=>typeof v==="number").map(([k,v])=>k+" "+fmt.format(v)).join(" · "));
    if (m.death_ci95) element(parent,"p","Simuloitu kuolema "+fmt.format(m.death_probability*100)+" % · 95 % väli "+m.death_ci95.map(x=>fmt.format(x*100)).join("–")+" %");
}
async function rolePage(role) {
    relicCards(role);
    const grid = element(view,"div"); grid.className = "cards";
    const data = research[role];
    compareCard(grid, role==="cat"?"Maximum DPS":"Balanced · tutkimuksen selviytymisraja", role, gearing(role,data.reference_id));
    if (role==="bear") compareCard(grid,"Threat",role,gearing(role,data.max_unrestricted_confirm_id));
    for (const [pct,tier] of Object.entries(data.tiers))
        compareCard(grid,"Smart BiS "+pct+" %",role,gearing(role,tier.first_by_confirmation_within_frontier));
    for (const [key,label] of Object.entries(labels))
        compareCard(grid,label,role,gearing(role,data.restricted[key]?.winner));
    const other = await get(base+(role==="cat"?"cat-bis.json":"bear-bis.json"));
    const contexts = await get(base+"encounter-profiles.json");
    if (role==="bear") {
        for (const [name, ids] of Object.entries(other.pareto)) {
            const box = element(view,"details"); element(box,"summary",name);
            details(box,"Encounter ja healer",contexts.bear[name.split("/")[0]]);
            for (const r of other.profiles.filter(r=>ids.includes(r.run))) {
                element(box,"h3",r.family+" · "+fmt.format(r.metrics.tps)+" TPS");
                bearMetrics(box,r.metrics); gearList(box,r.equipment);
            }
        }
    } else for (const [name,ctx] of Object.entries(other.contexts)) {
        const box=element(view,"details"); element(box,"summary",name+" · situational gear");
        details(box,"Encounter",contexts.cat[name]);
        for (const r of ctx.candidates) { element(box,"p",fmt.format(r.holdout.mean)+" DPS · "+r.apl+" · "+r.build); gearList(box,r.gear); }
    }
    const slots = csv(await get(base+role+"-slot-ranking.csv","text"));
    element(view,"h3","Simuloidut slottivaihdot");
    for (const slot of new Set(slots.map(r=>r.slot))) {
        const box=element(view,"details"); element(box,"summary",slot);
        for (const r of slots.filter(r=>r.slot===slot).slice(0,12)) {
            element(box,"p",r.name+" · "+r.context+" · "+r.stage+" · Δ "+fmt.format(Number(role==="cat"?r.delta_dps:r.delta_tps))+" ± "+fmt.format(Number(role==="cat"?r.ci95_halfwidth_delta_dps:r.ci95_halfwidth_delta_tps))+(role==="cat"?" DPS":" TPS · "+fmt.format(Number(r.dtps))+" DTPS"));
            details(box,"Lähde ja asetelma",r);
        }
    }
}
function relicCards(role) {
    element(view,"h3","Idolit · Mission 006");
    element(view,"p","Level 60 -tutkimuskontekstit. Henkilökohtainen suorituskyky riippuu gearista, talenteista ja taistelusta.");
    for (const item of pack.items.filter(item=>item.finding?.role===role)) {
        const card=element(view,"article");
        element(card,"h4",item.name+" · "+item.finding.context);
        element(card,"p",item.uses[role]+" · "+pack.evidence[item.finding.evidence]);
        const locations=item.routes.map(r=>[r.zone||r.zoneId,r.npc||r.npcName,r.name,r.spellId&&`Spell #${r.spellId}`].filter(Boolean).join(" · ")).filter(Boolean);
        element(card,"p",locations.join(" / ")||"Hankintapaikka tuntematon");
        for (const comparison of pack.relicComparisons.filter(r=>r.first===item.id && r.context===item.finding.context)) {
            element(card,"p",`Δ ${fmt.format(comparison.delta)} ± ${fmt.format(comparison.ci95_half)} ${comparison.metric.toUpperCase()} verrattuna esineeseen #${comparison.second}`);
        }
    }
}
const slotNames = ["Pää","Kaula","Hartiat","Paita","Rinta","Vyö","Jalat","Jalkineet","Ranteet","Kädet",
    "Sormus 1","Sormus 2","Trinket 1","Trinket 2","Viitta","Pääkäsi","Sivukäsi","Ranged / Relic","Tabard"];
function equippedGear(parent, row) {
    const section=element(parent,"section");
    element(section,"h3","Varustetut esineet");
    const gear=row?.equipment??row?.lastKnownEquipment;
    if (!gear?.length) { element(section,"p","Varustesnapshot tuntematon."); return; }
    if (!row.equipment) element(section,"p","Viimeksi havaitut varusteet · "+observation({capturedAt:row.lastKnownEquipmentAt}));
    const list=element(section,"ul");
    for (const equipped of [...gear].sort((a,b)=>a.slot-b.slot)) {
        const name=equipped.link?.match(/\|h\[([^\]]+)\]\|h/)?.[1]??itemTitle(equipped.itemID);
        const entry=element(list,"li",`${slotNames[equipped.slot-1]} · ${name} (#${equipped.itemID})`);
        const variants=[equipped.suffixID && `Suffix #${equipped.suffixID}`, equipped.enchantID && `Enchant #${equipped.enchantID}`].filter(Boolean);
        if (variants.length) element(entry,"span"," · "+variants.join(" · "));
    }
}
function gearPage() {
    equippedGear(view,current());
    const controls=element(view,"div");controls.className="controls";
    const q=element(element(controls,"label","Item name tai ID"),"input");
    const stat=element(element(controls,"label","Stat, set tai effect"),"input");
    const slot=select(controls,"Slot",[["","Kaikki"],...Object.entries(catalogue.item_types)],filter);
    const route=select(controls,"Hankinta",["","dungeon","quest","crafted","boe","dungeon_currency","reputation","darkmoon","excluded"].map(v=>[v,v||"Oletushaku"]),filter);
    const max=element(element(controls,"label","Enintään required level"),"input");max.type="number";
    const results=element(view,"div");results.className="cards";
    function filter() {
        results.replaceChildren();
        const match=q.value.toLowerCase().trim(), statText=stat.value.toLowerCase().trim();
        const found=catalogue.items.filter(i=>(route.value==="excluded"?i.pool==="excluded":i.pool!=="excluded") &&
          (!slot.value||i.raw.type===Number(slot.value)) && (!max.value||!i.raw.reqLvl||i.raw.reqLvl<=Number(max.value)) &&
          (!match||i.name.toLowerCase().includes(match)||String(i.id)===match) &&
          (!route.value||route.value==="excluded"||i.routes.some(r=>r.category===route.value)) &&
          (!statText||JSON.stringify([i.raw.setName,i.raw.itemEffects,i.raw.scalingOptions?.["0"]?.mobTypeStats,i.source_supplement,
              Object.keys(i.raw.scalingOptions?.["0"]?.stats??{}).map(k=>catalogue.stats[k])]).toLowerCase().includes(statText)));
        element(results,"p",found.length+" osumaa · "+Math.min(32,found.length)+" näkyvissä");
        for (const i of found.slice(0,32)) {
            const c=element(results,"article");
            element(c,"h3",i.name+" · "+i.id);
            element(c,"p","Required level "+(i.raw.reqLvl ?? "tuntematon")+
              (i.raw.unique||i.raw.limitCategory?" · Unique / Unique-Equipped":"")+
              (i.raw.setName?" · "+i.raw.setName:""));
            const v=i.raw.scalingOptions?.["0"];
            if (v) element(c,"p",Object.entries(v.stats??{}).map(([k,n])=>(catalogue.stats[k]??k)+" "+n).join(" · "));
            if (v?.unroundedDps) element(c,"p","Weapon DPS "+fmt.format(v.unroundedDps)+" · Speed "+i.raw.weaponSpeed);
            if (i.feral_combat_skill) element(c,"p","Feral Combat Skill "+i.feral_combat_skill);
            itemRoutes(c,i);
            details(c,"Variantit, procit, set ja rajoitukset",i);
            action(c,"Näytä mitatut vaihdot",async()=>{
                for (const role of ["cat","bear"]) {
                    const rows=csv(await get(base+role+"-slot-ranking.csv","text")).filter(r=>Number(r.item)===i.id);
                    details(c,role+" · "+(rows.length ? "Simuloitu yksittäinen vaihto" : "Simuloimaton vaihtoehto"),rows);
                }
            });
        }
    }
    for (const input of [q,stat,max]) input.oninput=filter;
    filter();
    for (const [file,label] of [["ring-combinations","Sormusparit"],["trinket-combinations","Trinkettiparit"],["weapon-enchant-matrix","Weapon × Enchant"]])
        action(view,label,async()=>{
            const rows=csv(await get(base+file+".csv","text"));
            const box=element(view,"div");
            select(box,"Konteksti",[...new Set(rows.map(r=>r.context))].map(x=>[x,x]),show);
            const out=element(box,"div");
            function show(ctx) { out.replaceChildren(); for(const r of rows.filter(r=>r.context===ctx&&(r.phase??r.stage)==="holdout").slice(0,20))
                details(out,[r.first,r.second,r.name,r.enchant_name,fmt.format(Number(r.dps))+" DPS",fmt.format(Number(r.tps))+" TPS"].filter(Boolean).join(" · "),r); }
            show(rows[0].context);
            element(box,"a","Koko CSV, mukaan lukien seulonta").href=base+file+".csv";
        });
}
function hybrid() {
    const key=Object.keys(paths.paths).find(k=>/mixed|hybrid/.test(k));
    return paths.paths[key] ?? [];
}
function recommendations() {
    const row=current(), prefs=profile();
    if (!row || row.classFile!=="DRUID" || obsolete(row) || status?.status==="stale" || !row.capturedAt || Date.now()/1000-row.capturedAt>86400) return [];
    if (row.level<60) {
        const step=hybrid().find(r=>r.character_level>row.level);
        return step ? [{id:"level-"+step.order,type:"talent",label:step.name+" "+step.rank+" · level "+step.character_level,reason:"Feral-hybridipolku",confidence:"Estimate"}] : [];
    }
    const selected=gearing(prefs.role,research[prefs.role].restricted.default_pool?.winner) ?? gearing(prefs.role,research[prefs.role].reference_id);
    const equipped=new Set((row.equipment??[]).map(r=>r.itemID));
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
            confidence:"Simulation verified reference",limits:"Henkilökohtainen suorituskyky vaatii oman simulaation.",source:selected.holdout.run});
    }
    return found.slice(0,3);
}
function overview() {
    const row=current();
    if(!row){element(view,"p","Hahmosnapshot puuttuu. Tutkimusnäkymät ovat käytettävissä.");return;}
    element(view,"h3",row.name+" · "+row.level+" · "+(row.className??"tuntematon"));
    element(view,"p","Havaittu "+observation(row)+" · Bridge "+(status.loadedAt??"odottaa synkronointia"));
    if(obsolete(row)) element(view,"p","Game build poikkeaa lukitusta tutkimuksesta.");
    equippedGear(view,row);
    element(view,"p","Talentit · "+(row.talents?.length ?? row.talentStatus ?? "tuntematon"));
    details(view,"Diagnostiikka · hahmon raakadata", row);
    for(const r of recommendations()) {
        const box=element(view,"article"); element(box,"h3",r.label); element(box,"p",r.reason);
        for(const [label,value] of [["Hyväksy","accepted"],["Ohita","dismissed"],["Myöhemmin","later"]])
            action(box,label,()=>{profile().decisions[r.id]=value;if(value==="accepted"&&r.item) profile().items[r.item]="Target";save();render();});
    }
}
async function progression() {
    const row=current();
    element(view,"p","Feral-hybridipolku leveleille 10–60. Tavoitteellinen endgame-varustautuminen noin leveliltä 55. Levelillä 60 erilliset Cat- ja Bear-buildit.");
    const steps=element(view,"details");element(steps,"summary","Leveling talent path");
    for(const step of hybrid()) element(steps,"p",step.character_level+" · "+step.name+" "+step.rank+(step.prerequisite?" · "+JSON.stringify(step.prerequisite):""));
    for(const dungeon of roadmap.dungeons) {
        const box=element(view,"details");element(box,"summary",dungeon.dungeon);
        for(const r of dungeon.targets) {
            const i=items.get(r.item_id);
            const card=element(box,"article");
            element(card,"h3",r.name+" · "+r.roles.join(" / "));
            element(card,"p",[r.boss,r.quest,"Required level "+(i?.raw.reqLvl??"tuntematon")].filter(Boolean).join(" · "));
            itemRoutes(card,i);
            if(row) {
                const input=select(card,"Oma tila",["Unknown","Owned","Equipped","Target","In progress","Skip"].map(x=>[x,x]),
                    v=>{profile().items[r.item_id]=v;save();});
                input.value=profile().items[r.item_id]??((row.equipment??[]).some(e=>e.itemID===r.item_id)?"Equipped":"Unknown");
            }
        }
    }
    details(view,"T0.5-esivaatimukset",roadmap.t0_5_prerequisites);
    details(view,"Cat / Bear Keeper · yhteiset hankinnat",(await get(base+"dual-spec-progression.json")).practical_path);
    details(view,"Materiaalit ja hankintavaiva",await get(base+"acquisition-cost-model.json"));
}
async function synergy() {
    element(view,"p","Simulation verified · kontrolloidut referenssikokeet. Hahmokohtainen talenttimuutos edellyttää yhteensopivaa gearia, encounteria ja APL:ää.");
    const data=await get(base+"talent-gear-synergies.json");
    for(const r of data.factorial.holdout.rows) details(view,r.group+" · "+fmt.format(r.delta_dps)+" ± "+fmt.format(r.ci95_halfwidth_dps)+" DPS",r);
    for(const r of data.cat) details(view,r.description,r);
    for(const r of data.bear.filter(r=>r.stage==="holdout")) details(view,r.test,r);
    details(view,"Kontekstisidonnaiset respec-rajat",await get(base+"respec-triggers.json"));
}
async function patch() {
    element(view,"p",packLabel()+" · "+pack.manifest.gameBuild+" · "+pack.manifest.engineCommit);
    if (!current()?.gameBuild) element(view,"p","Snapshotin build tuntematon. Varmista tutkimuksen soveltuvuus.");
    if(obsolete(current())) element(view,"p","Snapshotin build "+current().gameBuild+" vaatii päivitysarvion.");
    details(view,"Patch Gate",await get(base+"ENGINE_VALIDATION.json"));
    details(view,"Kohdennettu uusinta-ajosuunnitelma",await get("/research/mission-004/patch-rerun-plan.json"));
    for (const finding of pack.findings) element(view,"p",`${pack.evidence[finding.evidence]} · Mission ${finding.mission} · ${finding.text}`);
    for (const [mission,url] of Object.entries(pack.manifest.sources)) element(view,"p").append(Object.assign(document.createElement("a"),{textContent:`Mission ${mission}`,href:url}));
}
async function integration() {
    const row=current(), prefs=profile();
    const text=element(view,"textarea");
    text.setAttribute("aria-label","Siirtopaketti");
    const display = (value) => { text.value=typeof value==="string"?value:JSON.stringify(value,null,2); };
    const controls=element(view,"div");controls.className="controls";
    action(controls,"Advisor-paketti",()=>display(advisorPacket(row,recommendations())));
    action(controls,"Kopioi",()=>navigator.clipboard.writeText(text.value));
    action(controls,"Lataa teksti",()=>download("fcc-exchange.txt",text.value));
    if(row) {
        const role=select(view,"Rooliprioriteetti",[["cat","Cat"],["bear","Bear"]],v=>{prefs.role=v;save();});
        role.value=prefs.role;
        const material=element(element(view,"label","Item ID tai materiaalin nimi"),"input");
        const price=element(element(view,"label","Oma arvio, copper"),"input"); price.type="number";price.min="0";
        action(view,"Tallenna hinta",()=>{
            const key=material.value.trim(), value=Number(price.value);
            if(!key||key.length>100||!price.value||!Number.isSafeInteger(value)||value<0) throw new Error("Anna nimi ja kokonaisluku.");
            prefs.prices={...prefs.prices,[key]:value};save();display(prefs.prices);
        });
        action(view,"Vie henkilökohtainen suunnitelma JSON",()=>display(personalPlan(row,prefs)));
        action(view,"Tuo henkilökohtainen suunnitelma",()=>{
            const plan=validatePersonalPlan(parseImport(text.value),row);
            const mapped={target:"Target",owned:"Owned",ignored:"Skip"};
            for (const [id,mark] of Object.entries(plan.items)) prefs.items[id]=mapped[mark];
            prefs.role=plan.role; role.value=prefs.role;
            save(); display(plan);
        });
        action(view,"Addonin tavoitepaketti",()=>{
            const marks={target:"t",owned:"o",ignored:"i"};
            const entries=Object.entries(personalPlan(row,prefs).items);
            if (!entries.length) throw new Error("Merkitse ensin vähintään yksi tavoite.");
            display("FCCPLAN1:"+entries.map(([id,mark])=>`${id}=${marks[mark]}`).join(","));
        });
    }
    const question=element(element(view,"label","Kysymys agentille"),"textarea");
    const packet=()=>({schemaVersion:1,kind:"AgentExchangePackage",characterId:row?.id??null,
        timestamp:new Date().toISOString(),gameBuild:row?.gameBuild??null,researchVersion:packLabel(),
        engineCommit:pack.manifest.engineCommit,referenceEngineCommit:manifest.engineCommit,source:"FCC Connected",dataFreshness:observation(row),
        snapshot:row??null,goals:prefs,recommendations:recommendations(),
        research:{cat:gearing("cat",research.cat.reference_id),bear:gearing("bear",research.bear.reference_id),relics:pack.relicComparisons},
        patchStatus:obsolete(row)?"build_mismatch":row?.gameBuild?"matching_build":"unknown",
        researchGaps:["Person-specific simulation pending","Bag and bank observations unavailable"],question:question.value.slice(0,2000)});
    action(view,"Agent Exchange JSON",()=>display(packet()));
    action(view,"Lataa Agent Exchange JSON",()=>download("fcc-agent-exchange.json",JSON.stringify(packet(),null,2)));
    action(view,"Luettava tiivistelmä",()=>display([row?.name??"Hahmo tuntematon",row?"Level "+row.level:"",
        "Build "+(row?.gameBuild??"tuntematon"),"Tutkimus "+manifest.researchVersion,
        ...recommendations().map(r=>r.label+" · "+r.reason),question.value].join("\n")));
    action(view,"SimulationRequest",()=>display({schemaVersion:1,kind:"SimulationRequest",status:"input_review_required",
        characterId:row?.id??null,gameBuild:row?.gameBuild??null,engineCommit:manifest.engineCommit,
        source:"player_snapshot",researchVersion:manifest.researchVersion,timestamp:new Date().toISOString(),
        snapshot:row??null,role:prefs.role,referenceRun:gearing(prefs.role,research[prefs.role].reference_id)?.holdout.run,
        missingInputs:["verified talents and active spec","variant/enchant normalization","encounter, buffs and APL"]}));
    action(view,"Tuo agentin analyysi",()=>{
        const value=parseImport(text.value);
        if(!row||value.kind!=="AgentAnalysis"||value.characterId!==row.id||typeof value.analysis!=="string"||
            !value.analysis.trim()||value.analysis.length>5000) throw new Error("AgentAnalysis ei vastaa hahmoa tai skeemaa.");
        prefs.agentAnalysis={analysis:value.analysis,confidence:"Estimate",receivedAt:new Date().toISOString()};
        save(); display(prefs.agentAnalysis);
    });
    if(prefs.agentAnalysis) details(view,"Tallennettu agenttianalyysi · Estimate",prefs.agentAnalysis);
    action(view,"Lataa backup",()=>download("fcc-backup.json",JSON.stringify(state,null,2)));
    action(view,"Palauta backup tekstikentästä",()=>{
        const restored=validateBackup(parseImport(text.value));
        if(!window.confirm("Korvataanko tämän selaimen FCC-suunnitelma varmuuskopiolla?")) return;
        localStorage.setItem(stateKey,JSON.stringify(restored));
        state=restored;
        render();
    });
    const formats=await get("/research/mission-004/export-samples.json");
    for(const [key,label] of [["talent_paths","Leveling Codex ja WoWSims"],["stat_weights","Sharpie Pawn · pre-BiS Cat"],["gear","Sharpie Laboratory"]])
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
        throw new Error("Henkilökohtainen suunnitelma ei vastaa valittua hahmoa tai skeemaa.");
    }
    return {schemaVersion:1,kind:plan.kind,characterId:plan.characterId,role:plan.role,items:plan.items};
}

function parseImport(text) {
    if(text.length>200000) throw new Error("Tuonti ylittää kokorajan.");
    const result=JSON.parse(text);
    if(!result || result.schemaVersion!==1 || Array.isArray(result)) throw new Error("Skeemaversio ei kelpaa.");
    return result;
}
function validateBackup(value) {
    function object(input) { return input && typeof input==="object"&&!Array.isArray(input); }
    function map(input,check) {
        return object(input)&&Object.entries(input).every(([k,v])=>k.length<=500&&!["__proto__","constructor","prototype"].includes(k)&&check(v));
    }
    if(!map(value.profiles,p=>object(p)&&["cat","bear"].includes(p.role)&&
        map(p.items,v=>["Unknown","Owned","Equipped","Target","In progress","Skip"].includes(v))&&
        map(p.prices,v=>Number.isSafeInteger(v)&&v>=0)&&
        map(p.decisions,v=>["accepted","dismissed","later"].includes(v))&&
        (!p.agentAnalysis||(typeof p.agentAnalysis.analysis==="string"&&p.agentAnalysis.analysis.length<=5000))))
        throw new Error("Tuntematon backup-rakenne.");
    return {schemaVersion:1,profiles:value.profiles};
}
async function render() {
    view.replaceChildren();
    for(const [i,b] of [...document.querySelector("#tabs").children].entries()) b.setAttribute("aria-current",i===tab?"page":"false");
    element(view,"h2",tabNames[tab]);
    try { await [overview,()=>rolePage("cat"),()=>rolePage("bear"),gearPage,progression,synergy,patch,integration][tab](); }
    catch(error) { element(view,"p",error.message); }
}
async function refresh() {
    try { status=await fetch("/api/snapshot").then(r=>r.json()); } catch { status={status:"unavailable"}; }
    const prior=picker.value;
    snapshots=status.snapshot?.characters??[];
    picker.replaceChildren();
    if (!snapshots.length) element(picker,"option","Ei snapshotia").value="";
    for(const row of snapshots) element(picker,"option",row.name+(row.realm?" · "+row.realm:"")).value=identity(row);
    if(snapshots.some(r=>identity(r)===prior)) picker.value=prior;
    document.querySelector("#metadata").textContent=packLabel()+" · Bridge "+status.status+(status.loadedAt?" · "+new Date(status.loadedAt).toLocaleString("fi"):"");
    if(prior!==picker.value||tab===0) await render();
}
async function init() {
    [research,catalogue,roadmap,paths,lock,manifest,pack]=await Promise.all([
        get(base+"smart-bis.json"),get(base+"gear-universe.json"),get(base+"dungeon-roadmap.json"),
        get("/research/mission-003/leveling-paths.json"),get(base+"ENGINE_LOCK.json"),get("/research/manifest.json"),get("/research/research-pack.json")]);
    items=new Map(catalogue.items.map(i=>[i.id,i]));
    for(const [i,name] of tabNames.entries()) action(document.querySelector("#tabs"),name,()=>{tab=i;return render();});
    picker.onchange=render;
    await refresh();
    setInterval(refresh,5000);
}
init().catch(error=>{document.querySelector("#metadata").textContent=error.message;});

function advisorPacket(row, rows, timestamp = Math.floor(Date.now()/1000)) {
    if (!row?.gameBuild || obsolete(row) || !row.realm) throw new Error("Advisor tarvitsee snapshotin realmin ja yhteensopivan game buildin.");
    if (!row.capturedAt || timestamp-row.capturedAt>86400) throw new Error("Päivitä yli vuorokauden vanha snapshot pelissä.");
    const hex = text => Array.from(new TextEncoder().encode(text),n=>n.toString(16).padStart(2,"0")).join("");
    const body = [hex(row.id),row.gameBuild,"M005",timestamp,...rows.slice(0,3).map(r=>
        [r.item??0,r.type,hex(r.label),hex(r.reason||"Mission 005")].join(","))].join(";");
    if (!rows.length) throw new Error("Hahmolle ei ole voimassa olevia suosituksia.");
    if (body.length>3900) throw new Error("Advisor-paketti on liian pitkä.");
    let sum=1;
    for(const c of body) sum=(sum*33+c.charCodeAt(0))%65521;
    return "FCC1:"+sum+":"+body;
}
