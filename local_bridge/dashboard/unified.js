"use strict";

const sections = [
    ["command","Home", overview], ["session","Next Session",sessionPageBridge], ["roster","Roster", rosterPage], ["equipment","Equipment", equipmentPage],
    ["talents","Talents", talentPage], ["items","Item Library", itemLibrary], ["dungeons","Dungeons", dungeonPage],
    ["professions","Professions", professionPage], ["legacy","Legacy", legacyPage], ["research","Research", researchPage],
    ["patch","Patch Intelligence", patchPage], ["exchange","Agent Exchange", integration], ["settings","Settings", settingsPage],
    ["search","Search", searchPage],
];
const preferredMain = "Vanu Naatti";
// Sidebar groups. Every section except search appears exactly once.
const navGroups = [
    ["Play", ["command","session","roster"]],
    ["Character", ["equipment","talents","professions","legacy"]],
    ["Explore", ["items","dungeons","research"]],
    ["Tools", ["patch","exchange","settings"]],
];
// Phone bottom bar: the most frequent destinations plus a menu for everything else.
const quickLinks = [["command","Home","⌂"],["session","Session","✓"],["roster","Roster","☰"],["items","Items","◆"]];
const workingAssets = new Map();
const packItems = () => workingAssets.get("packItems");
const ui = loadLocal("fcc.unified.ui.v1", {});
const legacyHistory = loadLocal("fcc.unified.history.v1", []);
const historyRows = [];
function sessionPageBridge() { return sessionPage(); }
async function refreshHistory() {
    try {
        const rows=await anywhere.api("history");
        const observed=rows.observed.map(row=>({id:identity(row),capturedAt:row.capturedAt,facts:{
            level:row.level,xp:row.xp,xpMax:row.xpMax,profession:row.professions,
            equipment:row.equipment?.map(({slot,itemID,enchantID,suffixID})=>[slot,itemID,enchantID,suffixID]),
            talents:row.talents?.map(({nodeID,rank})=>[nodeID,rank]),build:row.gameBuild}}));
        historyRows.splice(0,historyRows.length,...observed.reverse());
    } catch { /* The current observation remains available offline. */ }
}
const gearSlots = ["Head","Neck","Shoulders","Shirt","Chest","Waist","Legs","Feet","Wrists","Hands",
    "Ring 1","Ring 2","Trinket 1","Trinket 2","Back","Main hand","Off hand","Ranged / Relic","Tabard"];
const reviewedNames = {
    DRUID:["Vanu Naatti","Leatherworking + Enchanting","Player-confirmed. Skinning was replaced."],
    HUNTER:["Vasama Parta","Skinning + Mining","Player-confirmed and locked."],
    MAGE:["Vesi Kirnu","Tailoring + Engineering","Selected. Compare with the last observed skills."],
    SHAMAN:["Myrsky Vasara","Herbalism + Alchemy","Herbalism is player-reported. Alchemy remains planned until observed."],
    ROGUE:["Rogue","Herbalism + Skinning","Planned. Alternative: Herbalism + Leatherworking."],
    WARRIOR:["Warrior","Mining + Blacksmithing","Planned."],
    PRIEST:["Priest","Tailoring + Herbalism","Planned."],
    WARLOCK:["Warlock","Tailoring + Enchanting","Planned."],
    PALADIN:["Paladin","Blacksmithing + Engineering","Planned."],
};
function loadLocal(key, fallback) {
    try {
        const value = JSON.parse(localStorage.getItem(key));
        return value !== null && typeof value==="object" && Array.isArray(value) === Array.isArray(fallback) ? value : fallback;
    } catch { return fallback; }
}
function persistUI() { localStorage.setItem("fcc.unified.ui.v1", JSON.stringify(ui)); }
const number = value => new Intl.NumberFormat("en").format(value);
const valid = value => typeof value === "number" && Number.isFinite(value) && value>=0;

function restedEstimate(row, now = Date.now()/1000, model = ui.rested ?? {}) {
    const measured = row.restedXP;
    if (row.level>=60) return {reason:"Maximum level"};
    if (row.xpStatus==="inconsistent") return {reason:"XP and the level requirement are inconsistent"};
    if (!valid(measured) || !valid(row.xpMax) || row.xpMax===0) return {reason:"Current rested measurement or level XP requirement is unavailable"};
    const at=row.capturedAt;
    if (!valid(at)||at===0||at>now) return {reason:"Invalid or future observation time"};
    if (typeof row.isResting!=="boolean") return {reason:"Rest area was not observed"};
    const rate = row.isResting ? (model.inn ?? 0.05/8) : model.outdoors;
    const capRatio = model.cap ?? 1.5;
    if (!valid(rate)||rate===0||!valid(capRatio)||capRatio===0) return {reason:"No rate model is configured for this rest area"};
    const cap=capRatio*row.xpMax;
    if (measured>cap) return {reason:"Measurement exceeds the assumed cap"};
    const xp=Math.min(cap, measured+(now-at)/3600*rate*row.xpMax);
    return {xp, fullness:xp/cap, fraction:xp/row.xpMax, hours:(cap-xp)/(rate*row.xpMax)};
}
function shownTime(epoch) {
    if (!valid(epoch) || epoch===0) return "Unknown";
    const date=new Date(epoch*1000);
    return Number.isNaN(date.valueOf()) ? "Unknown" : date.toLocaleString("en");
}
function progress(parent,label,value,max) {
    const bar=element(parent,"progress");
    bar.setAttribute("aria-label",label);bar.max=max;bar.value=value;
}
function characterCard(parent,row) {
    const c=element(parent,"article");
    element(c,"h3",row.name+(row.name===preferredMain?" · Main":""),
        "class-"+String(row.classFile??"").toLowerCase());
    element(c,"p",["Level "+row.level,row.className??row.classFile,row.raceName,row.realm].filter(Boolean).join(" · "));
    const validXP=valid(row.xp)&&valid(row.xpMax)&&row.xpMax>0&&row.xp<row.xpMax;
    if (validXP) {
        element(c,"p","Observed XP "+number(row.xp)+" / "+number(row.xpMax));
        progress(c,"Level progress",row.xp,row.xpMax);
    } else element(c,"p","Level progress unavailable");
    const measured=row.restedXP??row.lastKnownRestedXP;
    const measuredAt=row.restedXP==null?row.lastKnownRestedXPAt:row.capturedAt;
    element(c,"p","Measured rested XP: "+(valid(measured)?number(measured)+" · "+shownTime(measuredAt):"Unknown"));
    const rest=restedEstimate(row);
    element(c,"p",row.isResting===true?"Rest area at observation":row.isResting===false?"Outside rest area at observation":"Resting status unknown");
    if (rest.reason) element(c,"p","Estimate unavailable. "+rest.reason+".");
    else {
        element(c,"p",`Conditional estimate: ${number(Math.round(rest.xp))} XP · ${fmt.format(rest.fraction*100)}% of level · ${fmt.format(rest.fullness*100)}% of pool · ${fmt.format(rest.hours)} h to cap`);
        progress(c,"Estimated rested pool fullness",rest.fullness,1);
    }
    showProfessions(c,row);
    element(c,"p","Last observed "+shownTime(row.capturedAt));
    const prior=historyRows.filter(e=>e.id===identity(row));
    if(prior.length) {
        const panel=element(c,"details");element(panel,"summary","Observation history");
        for (const e of [...prior].reverse().slice(0,8))
            element(panel,"p",shownTime(e.capturedAt)+" · Level "+e.facts.level+(valid(e.facts.xp)?" · "+number(e.facts.xp)+" XP":""));
    }
    action(c,"View equipment",()=>{picker.value=identity(row);chooseCharacter();location.hash="#equipment";});
}
function showProfessions(parent,row) {
    const observed=row?.professions??row?.lastKnownProfessions;
    if (!observed?.length) { element(parent,"p","Profession skills unavailable");return; }
    if(!row.professions) element(parent,"p","Previously observed "+shownTime(row.lastKnownProfessionsAt));
    for (const p of observed) {
        element(parent,"p",`${p.name} · ${p.rank}/${p.maxRank}${p.rank===p.maxRank&&p.maxRank<300?" · Check trainer":""}`);
        if (p.maxRank>0 && p.rank<=p.maxRank) progress(parent,p.name+" skill",p.rank,p.maxRank);
    }
}
function rosterPage() {
    sharedAccountPlan(view);
    const grid=element(view,"div");grid.className="cards";
    const renderCards=mode=>{
        ui.rosterSort=mode;persistUI();
        const priority = row => mode==="level"?row.level:mode==="rested"?(restedEstimate(row).fullness??-1):
            mode==="profession"?(Math.max(-1,...(row.professions??[]).map(p=>p.rank))):row.capturedAt??0;
        const ranked=[...snapshots].sort((a,b)=>
            Number(b.name===preferredMain)-Number(a.name===preferredMain)||priority(b)-priority(a)||a.name.localeCompare(b.name));
        grid.replaceChildren();
        for (const row of ranked) characterCard(grid,row);
        if (!ranked.length) element(grid,"p","No character observations. Save a snapshot with /reload or log out in Forever.");
    };
    const mode=select(view,"Sort roster",[["rested","Estimated rested fullness"],["level","Level"],["recent","Last observed"],["profession","Profession skill"]],renderCards);
    mode.value=ui.rosterSort??"recent";
    view.insertBefore(mode.parentNode,grid);renderCards(mode.value||"recent");
    element(view,"p","Rested estimates use an unverified model. The default assumes 5% of level XP per eight hours in a rest area and a 150% cap, with no Legacy modifier. An outdoor rate is optional.").className="muted";
}
function linkTo(parent,label,hash) {
    const a=element(parent,"a",label);a.href="#"+hash;return a;
}
function equipmentPage() {
    const row=current();
    const gear=row?.equipment??row?.lastKnownEquipment;
    element(view,"p",row?.equipment?"Observed equipment":gear?"Previously observed "+shownTime(row.lastKnownEquipmentAt):"Equipment snapshot unavailable");
    const grid=element(view,"div");grid.className="equipment-grid";
    for (const [index,slot] of gearSlots.entries()) {
        const c=element(grid,"article");element(c,"h3",slot);
        const worn=gear?.find(e=>e.slot===index+1);
        if (!worn) { element(c,"p",gear?"No item reported":"Unknown");continue; }
        const label=worn.link?.match(/\|h\[([^\]]+)\]\|h/)?.[1]??itemTitle(worn.itemID);
        const a=linkTo(c,label,"items/"+worn.itemID);
        a.className="quality-"+(items.get(worn.itemID)?.raw.quality??"");
        if(worn.enchantID) element(c,"p","Observed enchant #"+worn.enchantID);
        if(worn.suffixID) element(c,"p","Observed suffix #"+worn.suffixID+" · Variant stats unresolved");
    }
    const p=profile();
    if (row && gear) action(view,"Save observed equipment set",()=>{
        p.savedEquipment={items:gear,observedAt:row.equipment?row.capturedAt:row.lastKnownEquipmentAt};save();render();
    });
    if (p.savedEquipment) {
        const box=element(view,"details");element(box,"summary","Saved equipment set · "+shownTime(p.savedEquipment.observedAt));
        for(const e of p.savedEquipment.items) element(box,"p",gearSlots[e.slot-1]+" · "+itemTitle(e.itemID));
    }
    if(gear) {
        const name=element(element(view,"label","Equipment set name"),"input");name.maxLength=50;
        action(view,"Save named equipment set",async()=>{
            const key=name.value.trim();
            if(!key||["__proto__","constructor","prototype"].includes(key)) throw new Error("Enter a set name.");
            p.equipmentSets??={};
            if(!Object.hasOwn(p.equipmentSets,key)&&Object.keys(p.equipmentSets).length>=12) throw new Error("Keep up to 12 named sets.");
            p.equipmentSets[key]={items:gear,observedAt:row.equipment?row.capturedAt:row.lastKnownEquipmentAt};
            await save();await render();
        });
        for(const [key,set] of Object.entries(p.equipmentSets??{})) details(view,key+" · saved equipment",set);
    }
    const target=gearing(p.role,research[p.role].reference_id);
    if(target) compareCard(view,p.role==="cat"?"Cat reference target":"Bear reference target",p.role,target);
}
function acquisition(parent,id) {
    const raw=items.get(id), card=packItems().get(id);
    const title=raw?.name??card?.name??"Item #"+id;
    const section=element(parent,"article");
    element(section,"h3",title,"quality-"+(raw?.raw.quality??card?.quality??""));
    const variant=(current()?.equipment??[]).find(e=>e.itemID===id&&e.suffixID);
    if (variant) element(section,"p","An equipped variant is present. The suffix is unresolved, so base stats are withheld.");
    const v=raw?.raw.scalingOptions?.["0"];
    element(section,"p",`Item level ${v?.ilvl??"Unknown"} · Required level ${raw?.raw.reqLvl??card?.reqLvl??"Unknown"} · ${card?.slot??catalogue.item_types[raw?.raw.type]??"Unknown slot"}`);
    if (raw?.source_supplement?.personal_acquisition_profession)
        element(section,"p","Personal craft: "+raw.source_supplement.personal_acquisition_profession);
    if(card?.recipeSource) element(section,"p",card.recipeSource);
    if(card?.skill_to_craft!=null) element(section,"p","Craft skill: "+card.skill_to_craft);
    if(card?.effect) element(section,"p",card.effect);
    if (v&&!variant) {
        element(section,"p",Object.entries(v.stats??{}).map(([k,n])=>(catalogue.stats[k]??k)+" "+n).join(" · "));
        if(v.weaponDamageMin!=null) element(section,"p",`Weapon ${v.weaponDamageMin}–${v.weaponDamageMax} · Speed ${raw.raw.weaponSpeed??"Unknown"}`);
    }
    if(variant?.link) details(section,"Observed item link",variant.link);
    if (raw?.raw.setName) element(section,"p","Set: "+raw.raw.setName);
    if ((raw?.raw.unique||card?.unique)||(raw?.raw.limitCategory||card?.limitCategory)) element(section,"p","Unique or shared equip limit");
    if(card?.binding||raw?.source_supplement?.binding) element(section,"p","Binding: "+(card?.binding??raw?.source_supplement.binding));
    for(const effect of raw?.raw.itemEffects??[]) element(section,"p",[effect.buffName,effect.onUse?"On use":effect.proc?"Proc":"Equip"].filter(Boolean).join(" · "));
    if(raw) itemRoutes(section,raw);
    if(card) for(const r of card.routes) element(section,"p",[r.category,r.zone,r.npc,r.npcName,r.name,r.currencyCount&&`Currency ${r.currencyCount}`].filter(Boolean).join(" · "));
    if(card?.reagents) element(section,"p","Materials: "+Object.entries(card.reagents).map(([k,v])=>v+" × "+k).join(", "));
    if(current()) {
        const s=select(section,"Wishlist status",["Unknown","Target","Owned","In progress","Skip"].map(x=>[x,x]),v=>{profile().items[id]=v;save();});
        s.value=profile().items[id]??"Unknown";
    }
    element(section,"a","Forever item database").href="https://www.wowhead.com/forever/item="+id;
    if(card?.ranking?.length) {
        const box=element(section,"details");element(box,"summary","Contextual research");
        for (const r of card.ranking.slice(0,20)) researchEntry(box,r);
    }
}
function researchEntry(parent,row) {
    const article=element(parent,"article");
    const entries=Object.entries(row).filter(([k,v])=>!["items","gear","actions"].includes(k)&&["string","number","boolean"].includes(typeof v));
    const dl=element(article,"dl");
    for (const [key,value] of entries) {
        element(dl,"dt",key.replaceAll("_"," "));
        element(dl,"dd",typeof value==="number"?number(value):value);
    }
}
function itemLibrary(target) {
    if (/^[1-9]\d{0,9}$/.test(target??"")) { acquisition(view,Number(target));return; }
    const filters=element(view,"div");filters.className="controls";
    const text=element(element(filters,"label","Name or item ID"),"input");
    const level=element(element(filters,"label","Maximum required level"),"input");level.type="number";level.min="1";
    const results=element(view,"section");
    const options=(label,values)=>select(filters,label,[["","All"],...values.map(v=>[v,v])],run);
    const slot=options("Slot",[...new Set(pack.items.map(i=>i.slot))].sort());
    const dungeon=options("Dungeon",pack.dungeons.map(d=>d.name));
    const route=options("Acquisition",[...new Set(pack.items.flatMap(i=>i.routes.map(r=>r.category)))].sort());
    const phase=options("Availability",["leveling","pre-raid","raid"]);
    const evidence=options("Research evidence",["Confirmed simulation","Screened"]);
    const role=options("Role",["cat","bear"]);
    const profession=element(element(filters,"label","Profession requirement"),"input");
    text.value=ui.itemFilter??"";
    function run() {
        ui.itemFilter=text.value;persistUI();
        const q=text.value.toLowerCase().trim();
        const craft=profession.value.toLowerCase().trim();
        const found=pack.items.filter(i=>(!q||i.name.toLowerCase().includes(q)||String(i.id)===q)
            &&(!slot.value||i.slot===slot.value)&&(!level.value||i.reqLvl!=null&&i.reqLvl<=Number(level.value))
            &&(!dungeon.value||i.routes.some(r=>r.zone===dungeon.value))
            &&(!route.value||i.routes.some(r=>r.category===route.value))
            &&(!phase.value||i.horizon===phase.value)
            &&(!role.value||i.uses[role.value])
            &&(!evidence.value||(evidence.value==="Confirmed simulation"?i.ranking.some(r=>r.evidence==="confirmed_sim"):i.ranking.some(r=>r.evidence==="screen")))
            &&(!craft||String(items.get(i.id)?.source_supplement?.personal_acquisition_profession??i.requiresProfession??"").toLowerCase().includes(craft)));
        results.replaceChildren();
        element(results,"p",`${found.length} researched items · showing up to 60`);
        for(const i of found.slice(0,60)) {
            const row=element(results,"p");
            linkTo(row,i.name,"items/"+i.id).className="quality-"+(i.quality??"");
            row.append(" · "+i.slot+" · "+i.horizon);
        }
        if (/^[1-9]\d{0,9}$/.test(q)&&!found.length&&items.has(Number(q))) linkTo(results,itemTitle(q),"items/"+q);
    }
    for(const input of [text,level,profession]) input.oninput=run;
    run();
}
function dungeonPage(target) {
    const name=target?decodeRoute(target):"";
    const list=name?pack.dungeons.filter(d=>d.name===name):pack.dungeons;
    for(const d of list) {
        const card=element(view,"article");
        if (!name) { linkTo(card,d.name,"dungeons/"+encodeURIComponent(d.name));continue; }
        element(card,"h3",d.name);
        const itemsInDungeon=d.items.map(id=>packItems().get(id)).filter(Boolean);
        const targetFirst=i=>profile().items[i.id]==="Target"?0:1;
        itemsInDungeon.sort((a,b)=>targetFirst(a)-targetFirst(b)||a.name.localeCompare(b.name));
        for(const i of itemsInDungeon) {
            const row=element(card,"p");
            linkTo(row,i.name,"items/"+i.id);
            row.append(" · "+(Object.keys(i.uses).join(" / ")||"Leveling or general")+" · "+(profile().items[i.id]??"Ownership unknown"));
            for(const r of i.routes.filter(r=>r.zone===d.name)) element(row,"small"," · "+[r.npc,r.npcName,r.name,r.category,i.reqLvl&&"Level "+i.reqLvl].filter(Boolean).join(" · "));
        }
    }
    if(!list.length) element(view,"p","Dungeon not found.");
}
function talentPage() {
    const row=current();
    element(view,"p","Level with one Feral hybrid build. Separate Cat and Bear at level 60. Cat is the primary endgame role.");
    const observed=row?.talentStatus==="ok"&&Array.isArray(row.talents)?row.talents:null;
    if (row?.talentConfigID!=null) element(view,"p","Observed talent configuration #"+row.talentConfigID);
    if (!observed) element(view,"p","Learned talent ranks are unknown.");
    else {
        const sum=observed.reduce((n,x)=>n+x.rank,0);
        element(view,"p",`Observed learned ranks: ${sum} across ${observed.length} nodes. Spent and available points are unverified.`);
    }
    const talents=workingAssets.get("talents");
    if (row && row.classFile!=="DRUID") { element(view,"p","The research tree covers Druid.");return; }
    const planned=hybrid().filter(t=>t.character_level<=(row?.level??0));
    const groups=element(view,"div");groups.className="cards";
    for (const tree of new Set(talents.map(t=>t.tree))) {
        const c=element(groups,"article");element(c,"h3",tree);
        for(const node of talents.filter(t=>t.tree===tree)) {
            const detailsNode=element(c,"details");
            const actual=observed?.find(t=>t.spellID===node.spell_id||t.name===node.name);
            const goal=planned.filter(t=>t.talent_id===node.spell_id).at(-1)?.rank;
            element(detailsNode,"summary",`Tier ${node.tier} · ${node.name} · ${actual?actual.rank+"/"+node.max_rank:"Rank unknown"}${goal?" · Plan "+goal:""}`);
            const tooltip=String(node.game_tooltip??"").replace(/\$[^\s,.]+/g,"[rank-scaled]");
            if(tooltip) element(detailsNode,"p",tooltip);
        }
    }
    for(const [key,title] of [["mixed","Feral hybrid leveling"],["cat-endgame","Cat endgame"],["bear-endgame","Bear endgame"]]) {
        const box=element(view,"details");element(box,"summary",title);
        for (const t of paths.paths[key]??[]) element(box,"p",`Level ${t.character_level} · ${t.name} · rank ${t.rank}`);
    }
}
function professionPage() {
    sharedProjects(view);
    const grid=element(view,"div");grid.className="cards";
    for(const [classID,[name,plan,note]] of Object.entries(reviewedNames)) {
        const card=element(grid,"article");
        element(card,"h3",name,"class-"+classID.toLowerCase());
        element(card,"p",plan+" · "+note);
        const observed=snapshots.find(r=>r.name===name);
        if(observed) { element(card,"p",["Level "+observed.level,observed.raceName,shownTime(observed.capturedAt)].filter(Boolean).join(" · "));showProfessions(card,observed); }
        else element(card,"p","No matching live snapshot.");
    }
    element(view,"p","Planned coverage: 9/9 primary professions. Tailoring and Herbalism ×3; Mining, Skinning, Enchanting, Engineering and Blacksmithing ×2; Leatherworking and Alchemy ×1.");
    element(view,"p","Leather and hides: Hunter → Druid. Ore and stone: Hunter and Warrior → Engineering and Blacksmithing. Herbs: Shaman, Rogue and Priest → Shaman. Cloth: Mage, Priest and Warlock. Enchanting materials: Druid and Warlock.");
    const dream=packItems().get(220606);
    const project=element(view,"article");element(project,"h3","Idol of the Dream project");
    linkTo(project,dream.name,"items/220606");
    if (current()) {
        const p=profile();p.materials??={};
        for(const [name,count] of Object.entries(dream.reagents??{})) {
            const field=element(element(project,"label",name+" / "+count),"input");
            field.type="number";field.min="0";field.max="1000000";field.value=p.materials[name]??"";
            field.onchange=()=>{
                if(field.value==="") { delete p.materials[name]; save(); }
                else if(Number.isSafeInteger(Number(field.value))&&Number(field.value)>=0&&Number(field.value)<=1000000) {p.materials[name]=Number(field.value);save();}
            };
        }
    }
    element(project,"p","Blizzard describes account-wide Legacy challenges at skill 150, 225 and 300 for each non-gathering primary profession. Check achieved milestones in game.");
}
async function researchPage() {
    const p=profile();
    const selected=research[p.role];
    const loadouts=[["Maximum",selected.reference_id],
        ...Object.entries(selected.tiers).map(([pct,t])=>["Smart BiS "+pct+"%",t.first_by_confirmation_within_frontier]),
        ...Object.entries(labels).map(([rule,label])=>[label,selected.restricted[rule]?.winner])];
    const loadoutHost=element(view,"section");
    const showLoadout=i=>{loadoutHost.replaceChildren();const [label,id]=loadouts[Number(i)];compareCard(loadoutHost,label,p.role,gearing(p.role,id));};
    const choice=select(view,"Research profile",loadouts.map(([label],i)=>[String(i),label]),showLoadout);
    view.insertBefore(choice.parentNode,loadoutHost);
    showLoadout("0");
    element(view,"h3","Idol comparisons");
    relicCards(p.role);
    for(const finding of pack.findings) if(!finding.role||finding.role===p.role) {
        const c=element(view,"article");element(c,"h3",`Mission ${finding.mission} · ${evidenceName(finding.evidence)}`);
        element(c,"p",finding.text);
        element(c,"a","Research source").href=pack.manifest.sources[String(finding.mission)];
    }
    for(const [label,file] of [["Talent synergies","talent-gear-synergies.json"],["Weapon enchants","weapon-enchant-matrix.csv"],["Cat slot rankings","cat-slot-ranking.csv"],["Bear slot rankings","bear-slot-ranking.csv"]])
        element(element(view,"p"),"a",label).href=base+file;
}
function evidenceName(key) {
    return ({confirmed_sim:"Confirmed simulation",screen:"Screening",theory:"Theory",live:"Live observation",unknown:"Unknown",stale:"Review required"})[key]??"Unknown";
}
async function patchPage() {
    const observed=current()?.gameBuild;
    const locked=pack.manifest.gameBuild;
    const state=observed==null?"Unknown":observed===locked?"Build match":"Build differs · applicability needs review";
    element(view,"h3",state);
    element(view,"p",`Observed build: ${observed??"Unknown"} · Research build: ${locked}`);
    element(view,"p",`Research Pack ${pack.manifest.version} · Last verification ${pack.manifest.updatedAt} · Engine ${pack.manifest.engineCommit}`);
    element(view,"p","Client builds, server hotfixes and simulation updates are separate evidence. A build match alone cannot verify a live mechanic.");
    const candidate=await get("/research/mission-007/candidate.json");
    const briefing=element(view,"article");
    element(briefing,"h3","Mission 007 · Candidate research");
    element(briefing,"p","Simulation evidence and partial combat-log verification. Regional rollout remains unverified. Active recommendations use the previous research pack.");
    for(const finding of candidate.findings) element(briefing,"p",finding.display+" · "+finding.status.replaceAll("_"," ").toLowerCase());
    element(briefing,"a","Mission 007 evidence and archived comparisons").href=candidate.source;
    const plan=await get("/research/mission-004/patch-rerun-plan.json");
    for(const d of plan.decisions??[]) {
        const card=element(view,"article");
        element(card,"h3",d.id.replaceAll("-"," "));
        element(card,"p",d.disposition.replaceAll("_"," "));
        if(d.groups?.length) element(card,"p","Affected groups: "+d.groups.map(g=>String(g.group??g)).join(", "));
        if(d.subjects?.length) element(card,"p","Evidence: "+d.subjects.join(", "));
    }
    for (const [mission,url] of Object.entries(pack.manifest.sources)) element(element(view,"p"),"a","Mission "+mission).href=url;
}
function settingsPage() {
    const display=element(view,"article","","settings-block");
    element(display,"h3","Display");
    const compactLabel=element(display,"label","","check");
    const compact=element(compactLabel,"input");compact.type="checkbox";compact.checked=Boolean(ui.compact);
    compactLabel.append(" Compact layout (denser cards for small windows)");
    compact.onchange=()=>{ui.compact=compact.checked;persistUI();applyCompact();};
    element(display,"p","Keyboard: press / to search. Esc closes the phone menu.","muted");
    const about=element(view,"article","","settings-block");
    element(about,"h3","About this data");
    const facts=element(about,"dl");
    for(const [k,v] of [["Research pack",pack.manifest.version],["Research version",manifest.researchVersion],
        ["Game build in research",lock.game_build],["Bridge status",status?.status??"unknown"],
        ["Last Bridge read",status?.loadedAt?new Date(status.loadedAt).toLocaleString("en"):"Not yet"]]) {
        element(facts,"dt",k);element(facts,"dd",String(v??"Unknown"));
    }
    element(view,"h3","Rested XP model");
    element(view,"p","The estimate is a historical hypothesis. Use rates measured for the relevant character and Legacy ranks when available.");
    for(const [key,label,placeholder] of [["inn","Rest-area fraction of level XP per hour","0.00625"],["outdoors","Outdoor fraction of level XP per hour","Unknown"],["cap","Pool cap in levels of XP","1.5"]]) {
        const field=element(element(view,"label",label),"input");field.type="number";field.min="0";field.step="any";field.placeholder=placeholder;
        field.value=ui.rested?.[key]??"";
        field.onchange=()=>{
            ui.rested??={};
            if (field.value==="") delete ui.rested[key];
            else if(Number(field.value)>0&&Number(field.value)<=10) ui.rested[key]=Number(field.value);
            else {field.value=ui.rested[key]??"";return;}
            persistUI();
        };
    }
    element(view,"h3","Data from older versions");
    const importBox=element(element(view,"label","Legacy browser migration JSON"),"textarea");
    action(view,"Verify and import migration JSON",async()=>{
        if(importBox.value.length>250000) throw new Error("Migration file exceeds the size limit.");
        const payload=JSON.parse(importBox.value);
        if(!confirm("Copy these legacy profiles and history into SQLite without overwriting existing profiles?")) return;
        const result=await anywhere.api("migrate-browser",payload);
        await anywhere.sync();
        element(view,"p",result.profiles+" profiles and "+result.history+" history entries verified.");
    });
    action(view,"Download observed history",()=>download("fcc-observed-history.json",JSON.stringify({schemaVersion:1,observations:historyRows},null,2)));
    element(view,"p","The Bridge records game observations even when this browser is closed. Migration keeps old browser history separate from verified game observations.");
    const legacy={profiles:legacyPlan.profiles,history:legacyHistory};
    if(Object.keys(legacy.profiles).length||legacy.history.length) {
        action(view,"Download legacy browser data",()=>download("fcc-legacy-browser-data.json",JSON.stringify(legacy,null,2)));
        action(view,"Migrate this browser's v0.3 data",async()=>{
            if(!confirm("Copy saved browser goals and legacy history into the shared database? Existing server edits are protected.")) return;
            const result=await anywhere.api("migrate-browser",legacy);
            await anywhere.sync();
            element(view,"p",result.profiles+" profiles and "+result.history+" historical entries verified. Original browser data retained.");
        });
    }
    syncConflicts(view);
    linkTo(element(view,"p"),"Agent Exchange and goals backup","exchange");
}
function searchPage() {
    const q=(document.querySelector("#query").value??"").trim().toLowerCase();
    if(!q) {element(view,"p","Enter an item, boss, quest, recipe or talent.");return;}
    const fs=pack.items.filter(i=>[i.name,String(i.id),...i.routes.flatMap(r=>[r.npc,r.npcName,r.name,r.zone,r.spellId&&String(r.spellId)])].some(x=>x?.toLowerCase().includes(q)));
    for(const item of fs.slice(0,45)) {
        const row=element(view,"p");linkTo(row,item.name,"items/"+item.id);
        const matches=item.routes.flatMap(r=>[r.npc,r.npcName,r.name,r.zone]).filter(x=>x?.toLowerCase().includes(q));
        if(matches.length) row.append(" · "+[...new Set(matches)].join(" · "));
    }
    for(const d of pack.dungeons.filter(d=>d.name.toLowerCase().includes(q))) linkTo(element(view,"p"),d.name,"dungeons/"+encodeURIComponent(d.name));
    for(const t of workingAssets.get("talents").filter(t=>t.name.toLowerCase().includes(q))) linkTo(element(view,"p"),t.name+" · "+t.tree,"talents");
    if(!view.querySelector("a")) element(view,"p","No research matches.");
}
// Planning bands are not instance entry restrictions or criteria completion rules.
// Defaults come from research/legacy-dungeons.json; ranges the player adjusts are kept in ui.legacyBands.
function dungeonKey(name) {
    if (typeof name!=="string"||!name) return null;
    return name.toLowerCase().replace(/[’']/g,"").replace(/[^\p{L}\p{N}]+/gu," ").trim().replace(/^the /,"");
}
function legacyCatalog() {
    const byKey=new Map(), byAsset=new Map(), rows=[];
    for (const base of workingAssets.get("legacyDungeons")?.dungeons??[]) {
        const own=ui.legacyBands?.[dungeonKey(base.name)];
        const row={...base,defaultSource:base.source,...(own?{low:own.low,high:own.high,source:"you"}:{})};
        rows.push(row);
        for (const name of [row.name,...(row.aliases??[])]) if(!byKey.has(dungeonKey(name))) byKey.set(dungeonKey(name),row);
        for (const id of row.assetIDs??[]) byAsset.set(id,row);
    }
    for (const [key,own] of Object.entries(ui.legacyBands??{})) if(!byKey.has(key)) {
        const row={name:own.name,low:own.low,high:own.high,source:"you"};rows.push(row);byKey.set(key,row);
    }
    return {rows,find:criterion=>byAsset.get(criterion?.assetID)??byKey.get(dungeonKey(criterion?.name))};
}
function setLegacyBand(name,low,high) {
    ui.legacyBands??={};
    if (low==null) delete ui.legacyBands[dungeonKey(name)];
    else ui.legacyBands[dungeonKey(name)]={name,low,high};
    persistUI();
}
const legacyChallengeTime=r=>r.legacy.challengeCapturedAt??r.legacy.capturedAt;
// Latest challenge import that applies to the selected character's ruleset (Hardcore or not).
function legacySource(selected) {
    const knownRules=typeof selected?.legacy?.hardcore==="boolean";
    return snapshots.filter(r=>r.legacy?.challenges?.length &&
        (knownRules ? r.legacy.hardcore===selected.legacy.hardcore : selected ? r.id===selected.id : true))
        .sort((a,b)=>legacyChallengeTime(b)-legacyChallengeTime(a))[0];
}
function legacyCandidates(source,low,high) {
    return snapshots.filter(r=>r.level>=low && r.level<=high
        && (typeof source?.legacy?.hardcore!=="boolean" ||
            typeof r.legacy?.hardcore!=="boolean" || r.legacy.hardcore===source.legacy.hardcore));
}
// Confirmed missing dungeon criteria of unfinished challenges, with their planning band.
function legacyOpenDungeons(source) {
    const catalog=legacyCatalog(), found=new Map();
    for (const challenge of source?.legacy?.challenges??[]) {
        if (challenge.complete===true) continue;
        for (const criterion of challenge.criteria??[]) {
            const dungeon=catalog.find(criterion);
            if (!dungeon || criterion.complete!==false) continue;
            const entry=found.get(dungeon.name)??{...dungeon,challenges:[]};
            entry.challenges.push(challenge.name);found.set(dungeon.name,entry);
        }
    }
    return [...found.values()].sort((a,b)=>a.low-b.low||a.name.localeCompare(b.name));
}
function bandEditor(parent,name,band) {
    const box=element(parent,"details","","band-editor");
    element(box,"summary",band?"Adjust level range":"Set a level range to get suggestions");
    const low=element(element(box,"label","From level"),"input"), high=element(element(box,"label","To level"),"input");
    for (const input of [low,high]) {input.type="number";input.min="1";input.max="60";input.inputMode="numeric";}
    low.value=band?.low??"";high.value=band?.high??"";
    action(box,"Save range",()=>{
        const l=Number(low.value),h=Number(high.value);
        if(!Number.isInteger(l)||!Number.isInteger(h)||l<1||h>60||l>h) throw new Error("Enter whole levels from 1 to 60, lowest first.");
        setLegacyBand(name,l,h);render();
    });
    if (band?.source==="you") action(box,"Use default",()=>{setLegacyBand(name,null);render();});
}
function legacyStatus(value) {
    return value===true?"Complete":value===false?"Missing":"Not observed";
}
function legacyPage() {
    const intro=element(view,"article");
    element(intro,"h3","Account challenge tracker");
    element(intro,"p","Points are earned by account and allocated separately by character. A dungeon can be missing on the account even when it is no longer a useful run for your main.");
    const selected=current(), planner=new URLSearchParams();
    if (Number.isInteger(selected?.level) && selected.level>=1 && selected.level<=60) planner.set("level",selected.level);
    if (Number.isInteger(selected?.legacy?.pointBudget) && selected.legacy.pointBudget>=0) planner.set("points",selected.legacy.pointBudget);
    element(intro,"a","Open the Legacy simulation and planner").href="/legacy-planner"+(planner.size?"#"+planner:"");
    const source=legacySource(selected), catalog=legacyCatalog();
    const challengeTime=legacyChallengeTime;
    element(intro,"p",source?
        "Last challenge import: "+shownTime(challengeTime(source))+" · "+source.name+
            (source.legacy.hardcore===true?" · Hardcore":source.legacy.hardcore===false?" · Non-Hardcore":" · Ruleset not observed"):
        "No challenge import for this selection yet. Log in with the updated FCC addon, then /reload or log out and sync. Not observed is not the same as missing.");
    if (status?.status==="stale") {
        element(intro,"p","Showing saved observations. Game completions since the last import may be missing.");
    }
    if (source) {
        const open=legacyOpenDungeons(source);
        const ready=element(view,"article","","ready-now");
        element(ready,"h3","Dungeons to run now");
        const roster=[...snapshots].sort((a,b)=>Number(b.name===preferredMain)-Number(a.name===preferredMain)||b.level-a.level);
        let any=false;
        for (const row of roster) {
            const fits=open.filter(d=>legacyCandidates(source,d.low,d.high).includes(row));
            if (!fits.length) continue;
            any=true;
            const line=element(ready,"p");
            element(line,"strong",row.name+" L"+row.level,"class-"+String(row.classFile??"").toLowerCase());
            line.append(" · "+fits.map(d=>d.name).join(", "));
        }
        if (!any) element(ready,"p",open.length?"No character is in range of a missing dungeon right now.":"No confirmed missing dungeon criterion in this import.");
        const soon=open.filter(d=>!legacyCandidates(source,d.low,d.high).length);
        if (soon.length) element(ready,"p","Later: "+soon.map(d=>d.name+" ("+d.low+"–"+d.high+")").join(" · "),"muted");
        element(ready,"p","Only criteria the game reports as missing are suggested. Levels are from each character's last save.","fine-print");
    }
    const allocations=element(view,"article");
    element(allocations,"h3","Current allocation"+(selected?" · "+selected.name:""));
    if (!Array.isArray(selected?.legacy?.allocations)) element(allocations,"p","Committed Legacy allocations not observed.");
    else {
        const perks=selected.legacy.allocations.map(r=>(r.name??"Node #"+r.nodeID)+" "+r.rank+" ("+r.tree+")");
        element(allocations,"p",(perks.join(" · ")||"No points spent")+" · "+shownTime(selected.legacy.allocationCapturedAt??selected.legacy.capturedAt));
    }
    let groupName="";
    function addCriterion(list, criterion, groupComplete) {
        const item=element(list,"li");
        const band=catalog.find(criterion);
        const name=band?.assetIDs?.includes(criterion.assetID)?band.name:criterion.name??band?.name??"Criterion "+criterion.index;
        element(item,"strong",name);
        element(item,"span"," · "+legacyStatus(criterion.complete));
        if (groupComplete===true || criterion.complete!==false) return;
        if (!band) {
            if (criterion.name && /dungeon|spelunk/i.test(String(groupName))) bandEditor(item,criterion.name,null);
            return;
        }
        const {low,high}=band;
        element(item,"p","Suggested level "+low+"–"+high+(band.source==="you"?" (your range)":band.source==="classic"?" (Classic range, unverified)":""));
        if (band.note) element(item,"p",band.note,"fine-print");
        const candidates=legacyCandidates(source,low,high);
        if (!candidates.length) element(item,"p","No roster character observed in range.");
        else element(item,"p","In range from last logged levels: "+candidates.map(r=>
            r.name+" L"+r.level+" ("+shownTime(r.capturedAt)+
            (typeof r.legacy?.hardcore!=="boolean"||typeof source?.legacy?.hardcore!=="boolean"?", verify ruleset":"")+")").join(" · "));
        bandEditor(item,band.name,band);
    }
    const challenges=source?.legacy.challenges??[];
    // The three Spelunker challenges are always shown, with "Not observed" criteria until the game reports them.
    const pinnedRows=new Set();
    for (const known of workingAssets.get("legacyDungeons")?.challenges??[]) {
        const ids=[known.id,...(known.altIds??[])];
        const pinned=challenges.find(c=>ids.includes(c.id)||c.name===known.name);
        if (pinned) pinnedRows.add(pinned);
        const dungeon=element(view,"article","","spelunker");
        element(dungeon,"h3",pinned?.name??known.name);
        element(dungeon,"p",legacyStatus(pinned?.complete)+" · +"+(pinned?.points??1)+" Legacy Point for the whole challenge, not per dungeon · "+
            "intended for levels "+known.levels[0]+"–"+known.levels[1]+".");
        const list=element(dungeon,"ul");
        groupName="Dungeons";
        if (pinned?.criteria?.length) for (const criterion of pinned.criteria) addCriterion(list,criterion,pinned.complete);
        else for (const name of known.criteria) addCriterion(list,{name},pinned?.complete);
    }
    if (!challenges.length) return;
    const groups=new Map();
    for (const row of challenges) {
        if (pinnedRows.has(row)) continue;
        const group=row.category??"Other challenges";
        if (!groups.has(group)) groups.set(group,[]);
        groups.get(group).push(row);
    }
    for (const [category,rows] of groups) {
        const details=element(view,"details");
        const completed=rows.filter(r=>r.complete===true).length;
        element(details,"summary",category+" · "+completed+"/"+rows.length+" confirmed");
        details.open=Boolean(ui.legacyOpen?.includes(category));
        details.ontoggle=()=>{
            const open=new Set(ui.legacyOpen??[]);
            if(details.open) open.add(category); else open.delete(category);
            ui.legacyOpen=[...open];persistUI();
        };
        const sorted=[...rows].sort((a,b)=>Number(a.complete===true)-Number(b.complete===true) || a.name.localeCompare(b.name));
        for (const challenge of sorted) {
            const row=element(details,"article");
            element(row,"h3",challenge.name);
            element(row,"p",legacyStatus(challenge.complete)+" · +"+challenge.points+" Legacy "+(challenge.points===1?"Point":"Points")+
                (challenge.earnedHere===true?" · Earned on "+source.name:""));
            if (challenge.criteria?.length) {
                const criteria=element(row,"ul");
                groupName=category+" "+challenge.name;
                for (const criterion of challenge.criteria) addCriterion(criteria,criterion,challenge.complete);
            }
        }
    }
}

function decodeRoute(fragment) {try{return decodeURIComponent(fragment)}catch{return fragment}}
function chooseCharacter() {
    if(picker.value) ui.character=picker.value;
    persistUI();
    document.querySelector("#role").value=profile().role;
    render();
}
function startUnified() {
    workingAssets.set("packItems",new Map(pack.items.map(i=>[i.id,i])));
    const nav=document.querySelector("#tabs");
    const titles=new Map(sections.map(([id,title])=>[id,title]));
    for(const [group,ids] of navGroups) {
        const box=element(nav,"div","", "nav-group");
        element(box,"p",group,"nav-heading");
        for(const id of ids) linkTo(box,titles.get(id),id);
    }
    const bar=document.querySelector("#quickbar");
    for(const [id,title,icon] of quickLinks) {
        const a=linkTo(bar,"",id);
        element(a,"span",icon,"quick-icon").setAttribute("aria-hidden","true");
        element(a,"span",title);
    }
    const more=element(bar,"button","","quick-more");
    more.type="button";more.setAttribute("aria-expanded","false");more.setAttribute("aria-controls","tabs");
    element(more,"span","⋯","quick-icon").setAttribute("aria-hidden","true");
    element(more,"span","More");
    const closeMenu=()=>{document.body.classList.remove("menu-open");more.setAttribute("aria-expanded","false");};
    more.onclick=()=>{
        const open=document.body.classList.toggle("menu-open");
        more.setAttribute("aria-expanded",String(open));
        if(open) nav.querySelector("a")?.focus();
    };
    nav.addEventListener("click",e=>{if(e.target.closest("a")) closeMenu();});
    document.addEventListener("keydown",e=>{
        if(e.key==="Escape") closeMenu();
        const typing=/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
        if(e.key==="/"&&!typing&&!e.ctrlKey&&!e.metaKey&&!e.altKey) {e.preventDefault();document.querySelector("#query").focus();}
    });
    picker.onchange=chooseCharacter;
    document.querySelector("#role").onchange=e=>{ if(current()){profile().role=e.target.value;save();} else {ui.role=e.target.value;persistUI();} render(); };
    const q=document.querySelector("#query");q.value=ui.query??"";
    q.oninput=()=>{ui.query=q.value;persistUI();if(location.hash==="#search")render();};
    document.querySelector("#global-search").onsubmit=e=>{e.preventDefault();if(location.hash==="#search")render();else location.hash="#search";};
    applyCompact();
    window.addEventListener("hashchange",()=>{closeMenu();render();});
}
function applyCompact() { document.body.classList.toggle("compact",Boolean(ui.compact)); }
