"use strict";

const sections = [
    ["command","Character Briefing", characterBriefing], ["roster","Roster", rosterPage], ["equipment","Equipment", equipmentPage],
    ["talents","Talents", talentPage], ["simulation","Simulation", simulationPage], ["items","Item Library", itemLibrary], ["dungeons","Dungeons", dungeonPage],
    ["professions","Professions", professionPage], ["legacy","Legacy", legacyPage], ["research","Research", researchPage],
    ["patch","Patch Intelligence", patchPage], ["exchange","Agent Exchange", integration], ["settings","Settings", settingsPage],
    ["search","Search", searchPage],
];
const preferredMain = "Vanu Naatti";
const workingAssets = new Map();
const packItems = () => workingAssets.get("packItems");
const ui = loadLocal("fcc.unified.ui.v1", {});
const legacyHistory = loadLocal("fcc.unified.history.v1", []);
const historyRows = [];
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
    // The game reports no rested pool (nil) when it is empty, and also for a moment at login,
    // so a missing value is estimated from zero: a lower bound that is never too high.
    const missing = row.restedXP == null;
    const measured = missing ? 0 : row.restedXP;
    if (row.level>=60) return {reason:"Maximum level"};
    if (row.xpStatus==="inconsistent") return {reason:"XP and the level requirement are inconsistent"};
    if (row.xpMax===0) return {reason:"The last save came from logging out, which blanks XP. Log in with this character once to refresh it"};
    if (!valid(measured) || !valid(row.xpMax)) return {reason:"Current rested measurement or level XP requirement is unavailable"};
    const at=row.capturedAt;
    if (!valid(at)||at===0||at>now) return {reason:"Invalid or future observation time"};
    // Rested grows only while the character is in a rest area (an inn, a city or a sleeping bag);
    // logged out elsewhere it stays as it was. Without an observed rest state the measurement is a lower bound.
    const resting = row.isResting;
    const rate = resting===true ? (model.inn ?? 0.05/8) : (model.outdoors ?? 0);
    const capRatio = model.cap ?? 1.5;
    if (!valid(capRatio)||capRatio===0) return {reason:"No pool cap is configured"};
    if (resting===true && (!valid(rate)||rate===0)) return {reason:"No rate model is configured for this rest area"};
    const growing = valid(rate) && rate>0 && typeof resting==="boolean";
    // The game's own pool is the truth: a measurement above the modeled cap means the real cap
    // (Legacy perks, a server change) is higher, so it becomes the cap and a lower bound.
    const capRaised = measured > capRatio*row.xpMax;
    const cap = capRaised ? measured : capRatio*row.xpMax;
    const xp=growing && !capRaised ? Math.min(cap, measured+(now-at)/3600*rate*row.xpMax) : measured;
    const estimate = {xp, fullness:xp/cap, fraction:xp/row.xpMax, capFraction:cap/row.xpMax, resting,
        growing: growing && !capRaised && xp<cap, hours:growing && !capRaised ? (cap-xp)/(rate*row.xpMax) : null};
    if (capRaised) estimate.assumed = estimate.capRaised = true;
    if (missing) {
        if (xp < 1) return {reason:"Rested XP was not reported. Click Sync in WoW to check again"};
        estimate.assumed = estimate.fromEmpty = true;
    }
    if (typeof resting!=="boolean") estimate.assumed = true;
    return estimate;
}
function restLabel(r) {
    if (r.reason) return "Rested not reported";
    // Percent of the current level's XP, as WoW players count rested: a full pool is 150%
    // (more with Legacy Well Rested), not 100%.
    const percent = r.fraction * 100;
    if (r.fromEmpty && percent < 1) return "Resting · unmeasured";
    const value = percent > 0 && percent < 1 ? "<1" : Math.floor(percent);
    const full = r.fullness >= 0.999 && !r.rankAssumed && !r.capRaised;
    return (r.assumed && percent >= 1 ? "≥ " : "") + value + "% rested" + (full ? " · full" : r.growing ? " ↑" : "");
}
// The local time when a growing pool is full.
function fullTime(r) {
    return new Date(Date.now()+r.hours*3600000).toLocaleString("en",{weekday:"short",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hourCycle:"h23"});
}
// Where the pool is full, as a share of the level. Only certain when the Well Rested rank is known
// and the game's measurement stayed under the model; otherwise the real cap is at least this.
function capText(r) {
    const percent = Math.round(r.capFraction * 100);
    if (r.capRaised) return `pool cap above ${percent}%`;
    return r.rankAssumed ? `pool full at ≥ ${percent}%` : `pool full at ${percent}%`;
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
    element(c,"p",["Level "+row.level,row.className??altsModel.CLASS_NAMES[row.classFile]??row.classFile,row.raceName,row.realm].filter(Boolean).join(" · "));
    const validXP=valid(row.xp)&&valid(row.xpMax)&&row.xpMax>0&&row.xp<row.xpMax;
    if (validXP) {
        element(c,"p","Observed XP "+number(row.xp)+" / "+number(row.xpMax));
        progress(c,"Level progress",row.xp,row.xpMax);
    } else element(c,"p","Level progress unavailable");
    const measured=row.restedXP??row.lastKnownRestedXP;
    const measuredAt=row.restedXP==null?row.lastKnownRestedXPAt:row.capturedAt;
    element(c,"p","Measured rested XP: "+(valid(measured)?number(measured)+" · "+shownTime(measuredAt):"Unknown"));
    const rest=briefRest(row, Date.now()/1000);
    element(c,"p",row.isResting===true?"Rest area at observation":row.isResting===false?"Outside rest area at observation":"Resting status unknown");
    if (rest.reason) element(c,"p","Estimate unavailable. "+rest.reason+".");
    else {
        element(c,"p",`Conditional estimate: ${rest.assumed?"at least ":""}${number(Math.round(rest.xp))} XP · ${fmt.format(rest.fraction*100)}% of level · ${capText(rest)} · ${rest.capRaised?"time to full unknown, above the modeled cap":rest.hours==null?"not growing outside a rest area":"full in "+altsModel.durationText(rest.hours)+(rest.growing?" ("+fullTime(rest)+")":"")}`);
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
// The planned professions of a class: the account plan if saved, else the reviewed default.
function classPlan(classFile) {
    const saved=typeof anywhere!=="undefined"?anywhere.get("account","personal")?.value?.professions?.[classFile]:null;
    return saved||reviewedNames[classFile]?.[1]||"";
}
function openBriefing(row) { picker.value=identity(row); chooseCharacter(); location.hash="#command"; }
function professionChips(parent,row) {
    const {list,stale,known}=altsModel.professions(row);
    const box=element(parent,"div","","alt-profs");
    if(!list.length) { element(box,"span",known?"None learned":"Not observed yet","muted"); return; }
    for(const p of list) {
        const step=altsModel.nextStep(p);
        const chip=element(box,"span","","alt-prof"+(step.kind==="train"?" train":"")+(stale?" stale":""));
        chip.title=`${p.name} ${p.rank}/${p.maxRank} · ${step.text}`+(stale?" · previously observed":"");
        element(chip,"b",p.name);
        element(chip,"span",`${p.rank}/${p.maxRank}`);
        if(step.kind==="train") element(chip,"em","Train");
    }
}
// "Play next": up to three characters worth logging in now, each with its reasons.
function playNext(parent,now) {
    const options=briefingModel.dungeonOptions(snapshots,briefingProfile,opportunity,briefEvidence);
    const dungeons=row=>options.filter(option=>option.character.id===row.id).map(option=>option.title);
    const legacy=new Map(legacyModel.characters(workingAssets.get("legacyTree"),snapshots).map(p=>[p.row.id,p]));
    const list=altsModel.rotation(snapshots,{rest:row=>briefRest(row,now),dungeons,legacyFree:row=>legacy.get(row.id)?.free,
        legacySuggest:row=>legacy.get(row.id)?.next?.name,milestoneOpen:(row,name,skill)=>craftingMilestoneOpen(row,name,skill)}).slice(0,3);
    const box=element(parent,"section","","play-next");
    element(box,"h3","Play next");
    if(!list.length) { element(box,"p","Nothing urgent: no full rested pool, Legacy dungeon or profession training waiting.","muted"); return; }
    const cards=element(box,"div","","play-next-cards");
    for(const {row,reasons} of list) {
        const card=element(cards,"article","","play-next-card");
        const name=element(card,"button","","alt-name");
        element(name,"span",row.name,"class-"+String(row.classFile??"").toLowerCase());
        name.type="button"; name.title="Open "+row.name+"'s briefing"; name.onclick=()=>openBriefing(row);
        element(card,"small",["Level "+row.level,row.className??altsModel.CLASS_NAMES[row.classFile]].filter(Boolean).join(" · "),"muted");
        const ul=element(card,"ul");
        for(const r of reasons) element(ul,"li",r.text,"play-"+r.kind);
    }
}
function rosterPage() {
    const now=Date.now()/1000, sum=altsModel.summary(snapshots), cover=altsModel.coverage(snapshots);
    const tiles=element(view,"div","","legacy-tiles alt-tiles");
    const tile=(label,value,note)=>{const box=element(tiles,"div","","legacy-tile");element(box,"span",label);element(box,"strong",value);if(note) element(box,"small",note);};
    tile("Classes",`${sum.classes} / 9`,sum.missingClasses.length?"Missing: "+sum.missingClasses.join(", "):"Every class has a character");
    tile("Gold",sum.gold==null?"Unknown":altsModel.gold(sum.gold),`${sum.characters} character${sum.characters===1?"":"s"}`);
    tile("Professions",`${cover.covered} / 9`,cover.missing.length?"Missing: "+cover.missing.join(", "):"All primary professions covered");
    playNext(view,now);

    const mode=select(view,"Sort roster",[["rested","Estimated rested fullness"],["level","Level"],["recent","Last observed"],["profession","Profession skill"]],v=>{ui.rosterSort=v;persistUI();render();});
    mode.value=ui.rosterSort??"recent";
    mode.parentNode.className="alt-sort";
    const priority=row=>mode.value==="level"?row.level:mode.value==="rested"?(briefRest(row,now).fullness??-1):
        mode.value==="profession"?Math.max(-1,...altsModel.professions(row).list.map(p=>p.rank)):row.capturedAt??0;
    const ranked=[...snapshots].sort((a,b)=>Number(b.name===preferredMain)-Number(a.name===preferredMain)||priority(b)-priority(a)||a.name.localeCompare(b.name));
    if(!ranked.length) { element(view,"p","No character observations. Save a snapshot with /reload or log out in Forever."); return; }

    const table=element(view,"table","","alt-table");
    const head=element(element(table,"thead"),"tr");
    for(const h of ["Character","Level","Rested","Professions","Gold","Seen"]) element(head,"th",h);
    const body=element(table,"tbody");
    for(const row of ranked) {
        const tr=element(body,"tr");
        const who=element(tr,"td","","alt-who");
        const name=element(who,"button","","alt-name");
        element(name,"span",row.name,"class-"+String(row.classFile??"").toLowerCase());
        name.type="button"; name.title="Open "+row.name+"'s briefing"; name.onclick=()=>openBriefing(row);
        element(who,"small",[row.raceName,row.className??altsModel.CLASS_NAMES[row.classFile]??row.classFile,row.name===preferredMain?"Main":null].filter(Boolean).join(" · "),"muted");
        const lvl=element(tr,"td","","alt-level"); lvl.dataset.label="Level";
        element(lvl,"strong",valid(row.level)?String(row.level):"?");
        const validXP=valid(row.xp)&&valid(row.xpMax)&&row.xpMax>0&&row.xp<row.xpMax;
        if(validXP) { progress(lvl,"Level progress",row.xp,row.xpMax); element(lvl,"small",Math.floor(100*row.xp/row.xpMax)+"%","muted"); }
        else if(row.level>=60) element(lvl,"small","Max level","muted");
        const rest=element(tr,"td","","alt-rest"); rest.dataset.label="Rested";
        const r=briefRest(row,now);
        if(r.reason) element(rest,"small",row.level>=60?"–":"Not reported","muted");
        else {
            progress(rest,"Estimated rested pool fullness",r.fullness,1);
            element(rest,"small",r.growing?restLabel(r).replace(" ↑",""):restLabel(r),"muted");
            if(r.growing) element(rest,"small","Full in "+altsModel.durationText(r.hours),"muted alt-full").title="About "+fullTime(r);
        }
        const profs=element(tr,"td"); profs.dataset.label="Professions"; professionChips(profs,row);
        const gold=element(tr,"td",altsModel.gold(row.goldCopper),"alt-gold"); gold.dataset.label="Gold";
        const seen=element(tr,"td",altsModel.ago(row.capturedAt,now),"alt-seen"); seen.dataset.label="Seen"; seen.title=shownTime(row.capturedAt);
    }
    element(view,"p","Rested shows the estimated rested XP as a share of the level: a full pool is 150% (more with Legacy Well Rested). Full in tells when a character that rests in an inn or city reaches it. Train means the skill has reached the cap of the current trainer rank.","fine-print");
    const more=element(view,"details","","alt-details");
    element(more,"summary","Detailed cards: XP, rested estimate and observation history");
    const grid=element(more,"div","","cards");
    for(const row of ranked) characterCard(grid,row);
}
function linkTo(parent,label,hash) {
    const a=element(parent,"a",label);a.href="#"+hash;return a;
}
function equipmentPage() {
    const row=current();
    const gear=row?.equipment??row?.lastKnownEquipment;
    if(gear) {
        const captured=row.equipment?row.capturedAt:row.lastKnownEquipmentAt;
        const bar=element(view,"div","","doll-capture");
        const label=row.equipment?"Observed equipment":"Last known equipment";
        element(bar,"span",label+" · "+(captured>0?shownTime(captured):"time missing"));
        const weapons=equipmentGrid(row,gear);
        action(bar,"Weapons",()=>{
            weapons.tabIndex=-1;
            weapons.focus({preventScroll:true});
            weapons.scrollIntoView({block:"start"});
        }).className="secondary doll-jump";
    } else {
        element(view,"p","No equipment captured. Log in"+(row?" as "+row.name:"")+" and click Sync in the FCC window in WoW.");
    }
    if(row&&gear) upgradeList(row,gear);
    if(row) savedEquipmentPanel(row,gear);
}
function equipmentGrid(row,gear) {
    // Paperdoll in the Armory's order: left and right columns around the character, weapons below.
    const doll=element(view,"div","","equipment-grid paperdoll");
    const columns={left:element(doll,"div","","doll-col doll-left"),right:element(doll,"div","","doll-col doll-right")};
    const center=element(doll,"section","","doll-center");
    center.setAttribute("aria-label","Equipment details");
    const weapons=element(doll,"section","","doll-weapons");
    weapons.setAttribute("aria-label","Weapons");
    if(row) {
        const head=element(center,"div","","doll-character");
        element(head,"h3",row.name,"class-"+String(row.classFile??"").toLowerCase());
        element(head,"p",["Level "+row.level,row.raceName,row.className??altsModel.CLASS_NAMES[row.classFile]??row.classFile].filter(Boolean).join(" "));
        const st=row.stats??{}, shown=[["Health",st.health],["Strength",st.strength],["Agility",st.agility],["Stamina",st.stamina],
            ["Intellect",st.intellect],["Spirit",st.spirit],["Crit",st.crit!=null?st.crit.toFixed(2)+"%":null],["Dodge",st.dodge!=null?st.dodge.toFixed(2)+"%":null]]
            .filter(([,v])=>v!=null);
        if(shown.length) {
            const dl=element(head,"dl","","doll-stats");
            for(const [k,v] of shown) { element(dl,"dt",k);element(dl,"dd",String(v)); }
        }
        const weights=gearWeights();
        guidePicker(head);
        if(weights&&gear) {
            const scores=gear.map(worn=>wornScore(worn,weights)).filter(Number.isFinite);
            const total=scores.reduce((sum,n)=>sum+n,0);
            const score=element(head,"p","","doll-score");
            if (scores.length) {
                element(score,"strong",total.toFixed(0));
                score.append(` gear points · ${weights.name}`);
                if (scores.length < gear.length) score.append(` · partial (${scores.length}/${gear.length} items)`);
            } else score.append("No scorable items");
            element(head,"small",weightsLabel(weights),"muted");
            if (profile().gearSpec && row.classFile === "DRUID") {
                action(head, "Return to " + profile().role + " comparisons", async () => {
                    const next = {...profile()};
                    delete next.gearSpec;
                    await anywhere.confirmProfile(identity(row), next, sharedBases.get(identity(row)));
                    await render();
                });
            }
            if(!weights.personal && row.level === 60) {
                const hint=element(head,"p","For your own numbers: ","fine-print");
                linkTo(hint,"Simulation → Stat weights","simulation");
            }
        }
    }
    const inspector=element(center,"div","","doll-inspector");
    const weightsNow=gearWeights();
    const upgrades=weightsNow&&gear?slotUpgrades(gear,weightsNow,row?.level??60,row):new Map();
    let chosen;
    function inspect(worn,button,picked=true) {
        chosen?.setAttribute("aria-pressed","false");
        chosen=button;
        chosen.setAttribute("aria-pressed","true");
        inspector.replaceChildren();
        const best=upgrades.get(worn.slot);
        if(best) {
            const box=element(inspector,"div","","upgrade-callout");
            element(box,"span","Best upgrade within reach","slot-name");
            itemChip(box,best.id);
            element(box,"strong",pointsText(best.gain)+" points","gain");
        }
        acquisition(inspector,worn.itemID,{observed:worn});
        const back=action(inspector,"Back to slots",()=>button.focus());
        back.className="secondary doll-back";
        if(picked&&matchMedia("(max-width:850px)").matches) {
            inspector.scrollIntoView({block:"start"});
            inspector.tabIndex=-1;
            inspector.focus({preventScroll:true});
        }
    }
    const placement=[[columns.left,[1,2,3,15,5,4,19,9]],[columns.right,[10,6,7,8,11,12,13,14]],[weapons,[16,17,18]]];
    for (const [parent,slots] of placement) for (const slotID of slots) {
        const slot=gearSlots[slotID-1];
        const c=element(parent,"article","","doll-slot");
        const worn=gear?.find(e=>e.slot===slotID);
        const quality=worn?items.get(worn.itemID)?.raw.quality??packItems().get(worn.itemID)?.quality??"":"";
        if (!worn) {
            c.classList.add("doll-empty");
            element(c,"span","","item-icon doll-placeholder").setAttribute("aria-hidden","true");
            const text=element(c,"div","","doll-text");
            element(text,"h3",slot);element(text,"p","Empty");
            const best=upgrades.get(slotID);
            if(best) { const up=linkTo(text,"↑ "+pointsText(best.gain)+" · "+itemTitle(best.id),"items/"+best.id); up.className="doll-upgrade"; c.classList.add("doll-has-upgrade"); }
            continue;
        }
        const suffix=worn.suffixID?gearNames?.suffixes?.[worn.suffixID]:null;
        let label=worn.link?.match(/\|h\[([^\]]+)\]\|h/)?.[1]??itemTitle(worn.itemID);
        if(suffix&&!label.endsWith(suffix)) label+=" "+suffix;
        const button=action(c,"",()=>inspect(worn,button));
        button.className="doll-button q-"+quality;
        button.setAttribute("aria-pressed","false");
        button.dataset.itemId=worn.itemID;button.dataset.slot=slotID;
        if(!iconFor(button,worn.itemID)) element(button,"span","","item-icon doll-placeholder").setAttribute("aria-hidden","true");
        const text=element(button,"span","","doll-text");
        element(text,"h3",slot);
        element(text,"span",label,"doll-name quality-"+quality);
        if(worn.enchantID) element(text,"small",gearNames?.enchants?.[worn.enchantID]??catalogue.enchants.find(e=>e.effectId===worn.enchantID)?.name??"Enchanted","doll-enchant").title="Enchant "+worn.enchantID;
        const weights=weightsNow;
        const points=weights && wornScore(worn,weights);
        if(Number.isFinite(points)) element(button,"span",points.toFixed(1),"doll-points").title="Estimated points with the selected spec’s reference stat";
        const best=upgrades.get(slotID);
        if(best) { const up=element(text,"small","↑ "+pointsText(best.gain)+" · "+itemTitle(best.id),"doll-upgrade"); up.dataset.itemId=best.id; }
        if(!chosen) inspect(worn,button,false);
    }
    return weapons;
}
// The biggest gains across all slots with where to go for each: a shopping list for the character's build.
function upgradeList(row,gear) {
    const weights=gearWeights();
    if(!weights) return;
    const ups=[...slotUpgrades(gear,weights,row.level??60,row)].map(([slot,up])=>({slot,...up})).sort((a,b)=>b.gain-a.gain);
    const box=element(view,"section","","next-upgrades");
    element(box,"h3","Next upgrades for "+weights.name);
    if(!ups.length) { element(box,"p",row.level<12?"Item data starts around level 12. Until then, wear what quests give you.":"Nothing better within reach at this level.","muted");return; }
    const grid=element(box,"div","","lib-grid");
    for(const up of ups.slice(0,9)) {
        const card=packItems().get(up.id), el=element(grid,"a","","lib-card q-"+(card.quality??""));
        el.href="#items/"+up.id;
        if(!iconFor(el,up.id)) element(el,"span","","item-icon doll-placeholder").setAttribute("aria-hidden","true");
        const body=element(el,"span","","doll-text");
        element(body,"span",card.name,"doll-name quality-"+(card.quality??""));
        element(body,"small",[gearSlots[up.slot-1],sourceText(card)].filter(Boolean).join(" · "),"muted");
        element(element(el,"span","","lib-marks"),"span",pointsText(up.gain),"upgrade-chip gain");
    }
    element(box,"p",weightsLabel(weights)+". World drops are left out: open Item Library to see them.","fine-print");
}
// The catalogue's sources where it has them: a researched card may name only the route FCC tested.
const sources=card=>card.sources?.length?card.sources:card.routes;
const routeName=r=>r.category==="drop"&&(r.zone||r.npc)?"Drop":ROUTE_NAMES[r.category]??r.category;
function sourceText(card) {
    const list=sources(card), r=list.find(r=>r.zone)??list[0];
    if(!r) return "";
    const what=r.professionName??(typeof r.faction==="string"?r.faction:null)??r.zone, who=r.category==="quest"?r.name:r.npc??r.npcName;
    return [routeName(r),what,who].filter(Boolean).join(" · ");
}
function savedEquipmentPanel(row,gear) {
    const p=profile();
    const target=row.level===60 && row.classFile==="DRUID" && !p.gearSpec && ["cat","bear"].includes(currentGuide(row)?.id) && gearing(p.role,research[p.role].reference_id);
    if(!gear&&!target&&!p.savedEquipment&&!Object.keys(p.equipmentSets??{}).length) return;
    const saved=element(view,"details");
    element(saved,"summary","Saved equipment and reference");
    if (gear) action(saved,"Save observed equipment set",()=>{
        p.savedEquipment={items:gear,observedAt:row.equipment?row.capturedAt:row.lastKnownEquipmentAt};save();render();
    });
    if (p.savedEquipment) {
        const box=element(saved,"details");element(box,"summary","Saved equipment set · "+shownTime(p.savedEquipment.observedAt));
        for(const e of p.savedEquipment.items) element(box,"p",gearSlots[e.slot-1]+" · "+itemTitle(e.itemID));
    }
    if(gear) {
        const name=element(element(saved,"label","Equipment set name"),"input");name.maxLength=50;
        action(saved,"Save named equipment set",async()=>{
            const key=name.value.trim();
            if(!key||["__proto__","constructor","prototype"].includes(key)) throw new Error("Enter a set name.");
            p.equipmentSets??={};
            if(!Object.hasOwn(p.equipmentSets,key)&&Object.keys(p.equipmentSets).length>=12) throw new Error("Keep up to 12 named sets.");
            p.equipmentSets[key]={items:gear,observedAt:row.equipment?row.capturedAt:row.lastKnownEquipmentAt};
            await save();await render();
        });
    }
    for(const [key,set] of Object.entries(p.equipmentSets??{})) details(saved,key+" · saved equipment",set);
    if(target) compareCard(saved,p.role==="cat"?"Cat reference target":"Historical Bear reference · Missions 005–006",p.role,target);
    if(target && p.role==="bear") linkTo(saved,"Latest Bear simulations","research");
}
// ---- Item card --------------------------------------------------------------
// Reads like the game tooltip first (name in quality colour, binding, slot and armour type, white stats,
// green equip effects, required level), then "How to get" and "Your plan" with the wishlist as buttons.
const ARMOR_TYPES = {1:"Cloth",2:"Leather",3:"Mail",4:"Plate"};
const ROUTE_NAMES = {dungeon:"Dungeon",raid:"Raid",quest:"Quest",crafted:"Crafted",drop:"World drop",soldBy:"Vendor",horde:"Horde",
    t0_5:"Tier 0.5 quest",dungeon_currency:"Dungeon currency",reputation:"Reputation",darkmoon:"Darkmoon Faire",pvp:"PvP",boe:"Auction house"};
const WISH_STATES = [["Target","Want"],["In progress","Working on it"],["Owned","Have it"],["Skip","Skip"]];
const statName = key => String(catalogue.stats[key] ?? {40:"Main hand DPS",41:"Off hand DPS",42:"Ranged DPS"}[key] ?? key).replace(/([a-z])([A-Z])/g, "$1 $2").replace(" Rating", "");
function statLine(key, n) {
    const name = statName(key);
    return key === "27" || name === "Armor" ? `${n} Armor` : `${n > 0 ? "+" : ""}${n} ${name}`;
}
function acquisitionRoutes(raw, card) {
    const lines = new Map();
    const add = (kind, text, extra) => { const key = kind + "|" + text; if (!lines.has(key)) lines.set(key, {kind, text, extra}); };
    for (const r of card?.routes ?? []) {
        const profession = r.profession != null ? catalogue.profession?.[r.profession] : null;
        add(r.category, [r.zone, r.npc || r.npcName, r.name, profession ?? r.professionName, typeof r.faction === "string" ? r.faction : null, r.currencyCount && `${r.currencyCount} currency`].filter(Boolean).join(" · "));
    }
    for (const route of raw?.routes ?? []) {
        const source = Object.values(route.source ?? {})[0];
        const profession = source?.profession != null ? catalogue.profession?.[source.profession] : null;
        const text = [route.zone_name, route.npc_name, typeof source === "object" ? (source.name ?? source.otherName) : "", profession].filter(Boolean).join(" · ");
        const same = [...lines.values()].find(l => l.kind === route.category && (!text || l.text.includes(text) || text.includes(l.text)));
        if (!same) add(route.category, text);
        else if (text.length > same.text.length) same.text = text; // keep the richer description, e.g. "Razorfen Kraul · Trash"
    }
    return [...lines.values()];
}
// The part that reads like the game's tooltip. The item card and the hover card (item-hover.js) share it.
function itemTooltip(section,id,{observed}={}) {
    const raw=items.get(id), card=packItems().get(id);
    const quality=raw?.raw.quality??card?.quality??"";
    const title=observed?.link?.match(/\|h\[([^\]]+)\]\|h/)?.[1]??raw?.name??card?.name??"Item #"+id;
    const tip=element(section,"div","","item-tooltip q-"+quality);
    const heading=element(tip,"div","","item-label");
    iconFor(heading,id);
    element(heading,"h3",title,"quality-"+quality);
    const binding=card?.binding??raw?.source_supplement?.binding;
    if(binding) element(tip,"p",{BoE:"Binds when equipped",BoP:"Binds when picked up",BoU:"Binds when used"}[binding]??binding,"tip-line");
    if((raw?.raw.unique||card?.unique)||(raw?.raw.limitCategory||card?.limitCategory)) element(tip,"p","Unique","tip-line");
    const slotRow=element(tip,"p","","tip-line tip-split");
    element(slotRow,"span",card?.slot??catalogue.item_types[raw?.raw.type]??"Unknown slot");
    element(slotRow,"span",ARMOR_TYPES[raw?.raw.armorType]??"");
    const v=raw?.raw.scalingOptions?.["0"];
    const variant=observed?.suffixID?observed:(current()?.equipment??[]).find(e=>e.itemID===id&&e.suffixID);
    const suffixKnown=variant&&gearNames?.suffixStats?.[variant.suffixID]&&v?.randPropPoints;
    if(v?.weaponDamageMin==null&&raw?.raw.dps) element(tip,"p",`${raw.raw.dps} damage per second`,"tip-line");
    if(v?.weaponDamageMin!=null) {
        const w=element(tip,"p","","tip-line tip-split");
        element(w,"span",`${v.weaponDamageMin} – ${v.weaponDamageMax} Damage`);element(w,"span",`Speed ${raw.raw.weaponSpeed??"?"}`);
    }
    if (variant&&!suffixKnown) element(tip,"p","An equipped variant is present. Its random suffix is unresolved, so stats are withheld.","tip-line muted");
    else if (v) for(const [k,n] of Object.entries(variant?itemStats(id,variant.suffixID):(v.stats??{}))) element(tip,"p",statLine(k,n),"tip-line tip-stat");
    if(observed?.enchantID) element(tip,"p",gearNames?.enchants?.[observed.enchantID]??catalogue.enchants.find(e=>e.effectId===observed.enchantID)?.name??"Enchanted","tip-line tip-green");
    if(raw?.feral_combat_skill) element(tip,"p",`Equip: Increased Feral Combat +${raw.feral_combat_skill}.`,"tip-line tip-green");
    for(const effect of raw?.raw.itemEffects??[]) {
        const name=String(effect.buffName??"").replace(/\s*\(\d+\)$/,"");
        element(tip,"p",`${effect.onUse?"Use":effect.proc?"Chance on hit":"Equip"}: ${name&&name!==title?name:"special effect (see the item database)"}`,"tip-line tip-green");
    }
    if(raw?.raw.randomSuffix&&!variant) element(tip,"p","Random enchantment: the stats vary","tip-line tip-green");
    if(card?.effect) element(tip,"p",card.effect,"tip-line tip-green");
    if (raw?.raw.setName) element(tip,"p",raw.raw.setName,"tip-line tip-set");
    const req=raw?.raw.reqLvl??card?.reqLvl;
    if(req) element(tip,"p",(raw?.raw.estimatedLevel?"About level ":"Requires Level ")+req,"tip-line"+(current()&&current().level<req?" loss":""));
    if(v?.ilvl) element(tip,"p","Item Level "+v.ilvl,"tip-line tip-ilvl");
    return {raw,card,variant};
}
function acquisition(parent,id,{observed}={}) {
    const section=element(parent,"article","","item-card");
    const {raw,card,variant}=itemTooltip(section,id,{observed});
    const weights=gearWeights(), gear=current()?.equipment??current()?.lastKnownEquipment;
    if(weights && canScore(id,variant?.suffixID)) {
        const worn=observed??variant;
        const slot=observed?.slot??gearModel.slotsFor(raw.raw,current())[0];
        const own=statScore(itemStats(id,worn?.suffixID,worn?.enchantID,slot),weights);
        const box=element(section,"p","","item-worth");
        element(box,"strong",own.toFixed(1)+" points");
        const up=observed?null:upgradeFor(id,weights,gear,variant?.suffixID);
        if(up&&!up.same) {
            box.append(" · ");
            element(box,"span",`${pointsText(up.gain)} vs ${up.replaced?itemTitle(up.replaced.itemID):"an empty slot"}`,up.gain>0.05?"gain":up.gain<-0.05?"loss":"muted");
        } else if(up?.same) box.append(" · equipped");
        element(section,"small",weightsLabel(weights),"muted");
    } else if (weights) element(section,"p","Score unavailable · incomplete item stats.","fine-print");
    const routes=acquisitionRoutes(raw,card);
    const reagents=card?.reagents??raw?.source_supplement?.reagents??raw?.routes?.find(r=>r.reagents)?.reagents;
    if(!routes.length&&!reagents&&raw?.pool!=="unresolved") element(section,"p","Acquisition source not recorded.","fine-print");
    if(routes.length||reagents||raw?.pool==="unresolved") {
        const how=element(section,"div","","item-how");
        element(how,"h4","How to get");
        if(raw?.pool==="unresolved") element(how,"p","Availability needs verification.","fine-print");
        const ul=element(how,"ul","","route-list");
        for(const r of routes) {
            const li=element(ul,"li");
            element(li,"span",routeName({category:r.kind,zone:r.text}),"chip");
            element(li,"span",r.text||"");
        }
        const personal=raw?.source_supplement?.personal_acquisition_profession;
        if(personal) element(how,"p","Needs your own "+personal,"fine-print");
        if(card?.recipeSource) element(how,"p","Recipe: "+card.recipeSource,"fine-print");
        if(card?.skill_to_craft!=null) element(how,"p","Craft skill "+card.skill_to_craft,"fine-print");
        if(reagents) element(how,"p","Materials: "+Object.entries(reagents).map(([k,n])=>n+" × "+k).join(", "),"fine-print");
    }
    const plan=element(section,"div","","item-plan");
    if(current()) {
        element(plan,"h4","Your plan");
        const group=element(plan,"div","","segmented");
        group.setAttribute("role","group");group.setAttribute("aria-label","Wishlist status");
        const draw=()=>{for(const b of group.children) b.setAttribute("aria-pressed",String(b.dataset.state===(profile().items[id]??"")));};
        for(const [state,label] of WISH_STATES) {
            const b=element(group,"button",label);b.type="button";b.dataset.state=state;
            b.onclick=async()=>{const p=profile();p.items[id]=p.items[id]===state?"Unknown":state;await save();draw();};
        }
        draw();
    }
    researchItemBox(section,id);
    const db=element(plan,"a","Open in the Forever item database","source-link");db.href="https://www.wowhead.com/forever/item="+id;db.target="_blank";db.rel="noopener";
    if(variant?.link) details(section,"Observed item link",variant.link);
    if(card?.ranking?.length) {
        const box=element(section,"details");element(box,"summary","Earlier Feral rankings for this item"+(profile().role==="bear"?" · Bear results from Missions 005–006 are historical":""));
        for (const r of card.ranking.slice(0,20)) researchEntry(box,r);
    }
    const latest=mission007?.bearRelicHighlights?.[id];
    if(latest) element(section,"p","Latest Bear simulation: "+latest,"fine-print");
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
    const text=element(element(view,"label","Item, boss, zone or source","lib-search"),"input");
    text.type="search";text.placeholder="e.g. Devilsaur, Stratholme, Baron";
    // Quick picks, as in the game's filters: slot and when you can use it. The dropdowns below stay for power use.
    const quick=element(view,"div","","lib-quick");
    const slotChips=element(quick,"div","","chip-row");slotChips.setAttribute("role","group");slotChips.setAttribute("aria-label","Slot");
    const phaseChips=element(quick,"div","","chip-row");phaseChips.setAttribute("role","group");phaseChips.setAttribute("aria-label","Availability");
    const optionsBox=element(view,"details");
    element(optionsBox,"summary","Filters");
    const filters=element(optionsBox,"div","","controls");
    const level=element(element(filters,"label","Maximum required level"),"input");level.type="number";level.min="1";
    const results=element(view,"section");
    const options=(label,values)=>select(filters,label,[["","All"],...values.map(v=>[v,v])],run);
    const slotOrder=["Head","Neck","Shoulder","Back","Chest","Wrist","Hands","Waist","Legs","Feet","Finger","Trinket","Weapon","Ranged","Relic"];
    const slotValues=[...new Set(pack.items.map(i=>i.slot))].filter(x=>x&&!["Material"].includes(x)).sort((a,b)=>(slotOrder.indexOf(a)+99)%99-(slotOrder.indexOf(b)+99)%99||a.localeCompare(b));
    const slot=options("Slot",slotValues);
    const chipButtons=(host,control,values)=>{
        const draw=()=>{for(const b of host.children) b.setAttribute("aria-pressed",String(b.dataset.value===control.value));};
        for(const [value,label] of values) {
            const b=element(host,"button",label,"chip-button");b.type="button";b.dataset.value=value;
            b.onclick=()=>{control.value=control.value===value&&value?"":value;draw();run();};
        }
        control.addEventListener("change",draw);
        return draw;
    };
    const dungeon=options("Dungeon",pack.dungeons.map(d=>d.name));
    const route=options("Acquisition",[...new Set(pack.items.flatMap(i=>sources(i).map(r=>r.category)))].sort());
    const phase=options("Availability",["leveling","pre-raid","raid"]);
    const drawSlots=chipButtons(slotChips,slot,[["","All slots"],...slotValues.map(v=>[v,v])]);
    const drawPhase=chipButtons(phaseChips,phase,[["","Any time"],["leveling","Leveling"],["pre-raid","Pre-raid"],["raid","Raid"]]);
    const evidence=options("Earlier Feral studies",["Confirmed simulation","Screened"]);
    const guides=researchGuides(), ownGuide=currentGuide()?.id;
    const tested=select(filters,"Simulated for",[["","Any item"],...Object.entries(guides).filter(([,g])=>!current()||g.class===current().classFile)
        .map(([key,g])=>[key,(current()?"":altsModel.CLASS_NAMES[g.class]+" ")+g.label+(key===ownGuide?" (your build)":"")])],()=>run());
    const role=options("Feral research",["cat","bear"]);
    if(current()&&current().classFile!=="DRUID") role.parentElement.hidden=evidence.parentElement.hidden=true;
    const mine=select(filters,"Items for",[["mine","My class"],["","Every class"]],()=>run());
    if(!current()) { mine.value=""; mine.parentElement.hidden=true; }
    const profession=element(element(filters,"label","Profession requirement"),"input");
    const sort=select(filters,"Sort",[["","Default"],["upgrade-now","Biggest upgrade I can wear now"],["upgrade","Biggest upgrade at any level"]],run);
    if(gearWeights()&&(current()?.equipment??current()?.lastKnownEquipment)) sort.value="upgrade-now";
    else {
        sort.disabled=true;
        element(filters,"small","Upgrade sorting needs this character's gear: log in and click Sync in the FCC window.","fine-print");
    }
    text.value=ui.itemFilter??"";
    let shown=60;
    function run(reset=true) {
        if(reset!==false) shown=60;
        ui.itemFilter=text.value;persistUI();
        const q=text.value.toLowerCase().trim();
        const craft=profession.value.toLowerCase().trim();
        const found=pack.items.filter(i=>(!q||i.name.toLowerCase().includes(q)||String(i.id)===q
            ||i.routes.some(r=>[r.zone,r.npc,r.npcName,r.name].some(v=>typeof v==="string"&&v.toLowerCase().includes(q))))
            &&(!slot.value||i.slot===slot.value)&&(!level.value||i.reqLvl!=null&&i.reqLvl<=Number(level.value))
            &&(!dungeon.value||sources(i).some(r=>r.zone===dungeon.value))
            &&(!route.value||sources(i).some(r=>r.category===route.value))
            &&(!phase.value||i.horizon===phase.value)
            &&(mine.value!=="mine"||canWear(items.get(i.id)?.raw,{...current(),level:60}))
            &&(!role.value||i.uses[role.value])
            &&(!tested.value||researchedFor(i.id).some(r=>r.guide===tested.value))
            &&(!evidence.value||(evidence.value==="Confirmed simulation"?i.ranking.some(r=>r.evidence==="confirmed_sim"):i.ranking.some(r=>r.evidence==="screen")))
            &&(!craft||String(items.get(i.id)?.source_supplement?.personal_acquisition_profession??i.requiresProfession??"").toLowerCase().includes(craft)));
        const weights=gearWeights(), gear=current()?.equipment??current()?.lastKnownEquipment;
        const upgrades=new Map();
        if(weights&&gear) for(const i of found) { if(i.phase>1) continue; const up=upgradeFor(i.id,weights,gear); if(up) upgrades.set(i.id,up); }
        const myLevel=current()?.level??60;
        if(sort.value==="upgrade-now") found.splice(0,found.length,...found.filter(i=>(i.reqLvl??items.get(i.id)?.raw.reqLvl??1)<=myLevel));
        if(sort.value.startsWith("upgrade")) found.sort((a,b)=>(upgrades.get(b.id)?.gain??-1e9)-(upgrades.get(a.id)?.gain??-1e9));
        results.replaceChildren();
        drawSlots();drawPhase();
        element(results,"p",`${found.length} items`+(found.length>shown?` · showing ${shown}`:"")+(weights&&gear?" · points for "+weights.name:""),"fine-print");
        const grid=element(results,"div","","lib-grid");
        for(const i of found.slice(0,shown)) {
            const cardEl=element(grid,"a","","lib-card q-"+(i.quality??""));
            cardEl.href="#items/"+i.id;
            if(!iconFor(cardEl,i.id)) element(cardEl,"span","","item-icon doll-placeholder").setAttribute("aria-hidden","true");
            const body=element(cardEl,"span","","doll-text");
            element(body,"span",i.name,"doll-name quality-"+(i.quality??""));
            const req=i.reqLvl??items.get(i.id)?.raw.reqLvl;
            const where=sources(i).find(r=>r.zone)??sources(i)[0];
            element(body,"small",[i.slot,req?"Level "+req:null,i.phase>1?"Not out yet":null,where?routeName(where)+(where.zone?" · "+where.zone:""):null].filter(Boolean).join(" · "),"muted");
            const marks=element(cardEl,"span","","lib-marks");
            const wish=profile().items?.[i.id];
            if(current()&&["Target","In progress","Owned"].includes(wish)) element(marks,"span",{Target:"★ Want","In progress":"★ Working",Owned:"✓ Have"}[wish],"chip "+(wish==="Owned"?"evidence-confirmed_sim":"evidence-stale"));
            if(req&&req>myLevel) element(marks,"span","Level "+req,"chip");
            if(upgrades.has(i.id)) {
                const up=upgrades.get(i.id);
                element(marks,"span",up.same?"equipped":pointsText(up.gain),"upgrade-chip "+(up.same?"muted":up.gain>0.05?"gain":up.gain<-0.05?"loss":"muted"));
            }
        }
        if(found.length>shown) { const more=element(results,"button",`Show ${Math.min(60,found.length-shown)} more`,"secondary"); more.type="button"; more.onclick=()=>{shown+=60;run(false);}; }
        if (/^[1-9]\d{0,9}$/.test(q)&&!found.length&&items.has(Number(q))) linkTo(results,itemTitle(q),"items/"+q);
    }
    for(const input of [text,level,profession]) input.oninput=()=>run();
    run();
}
// ---- Dungeons --------------------------------------------------------------
// Index: a card per dungeon with its level band, loot icons and what is in it for the selected character.
// Detail: loot grouped by boss as item cards, upgrades and wishlist marks first.
function dungeonBand(name) {
    const rows = workingAssets.get("legacyDungeons")?.dungeons ?? [];
    if (name === "Scarlet Monastery") {
        const wings = rows.filter(d => d.name.startsWith("Scarlet Monastery"));
        if (wings.length) return [Math.min(...wings.map(d => d.low)), Math.max(...wings.map(d => d.high))];
    }
    name = {"The Temple of Atal'Hakkar":"Sunken Temple", "The Hall of Thanes":"Hall of Thanes"}[name] ?? name;
    const hit = rows.find(d => d.name === name || d.aliases?.includes(name)) ??
        rows.find(d => d.name.startsWith(name) || name.startsWith(d.name.split(":")[0]));
    if (!hit && name === "Blackrock Spire") {
        const lower = rows.find(d => d.name === "Lower Blackrock Spire"), upper = rows.find(d => d.name === "Upper Blackrock Spire");
        if (lower && upper) return [lower.low, upper.high];
    }
    return hit ? [hit.low, hit.high] : null;
}
function dungeonLoot(d) {
    const row = current(), gear = row?.equipment ?? row?.lastKnownEquipment, weights = gearWeights();
    const ups = weights && gear ? slotUpgradesAll(gear, weights, row) : new Map();
    // Another class's armour says nothing to this character; without a character everything is listed.
    const useful = card => !row || !items.get(card.id)?.raw || canWear(items.get(card.id).raw, {...row, level: 60});
    return d.items.map(id => packItems().get(id)).filter(card => card && useful(card)).map(card => {
        const wish = profile().items?.[card.id];
        return {card, wish, gain: ups.get(card.id) ?? null};
    });
}
// Points each researched item would add for this character (wearable now or later), keyed by item id.
let allUpgrades = {};
function slotUpgradesAll(gear, weights, row) {
    // Every dungeon card asks for the same answer, over thousands of items.
    const key = JSON.stringify([row?.id, row?.level, gear, weights.w, weights.guide?.id]);
    if (allUpgrades.key === key) return allUpgrades.out;
    const out = new Map();
    allUpgrades = {key, out};
    for (const card of pack.items) {
        const raw = items.get(card.id)?.raw;
        if (!raw || !canWear(raw, {...row, level: 60})) continue;
        // Best slot for the item, with the same two-hand and off-hand rules as slotUpgrades.
        const gain = Math.max(-Infinity, ...itemSlotGains(card.id, raw, gear, weights, null, {...row, level: 60}).map(g => g.gain));
        if (gain > 0.05) out.set(card.id, gain);
    }
    return out;
}
function lootCard(parent, {card, wish, gain}, zone) {
    const el = element(parent, "a", "", "lib-card q-" + (card.quality ?? ""));
    el.href = "#items/" + card.id;
    if (!iconFor(el, card.id)) element(el, "span", "", "item-icon doll-placeholder").setAttribute("aria-hidden", "true");
    const body = element(el, "span", "", "doll-text");
    element(body, "span", card.name, "doll-name quality-" + (card.quality ?? ""));
    const req = card.reqLvl ?? items.get(card.id)?.raw.reqLvl;
    const route = card.routes.find(r => r.zone === zone) ?? card.routes[0];
    element(body, "small", [card.slot, req ? "Level " + req : null, route?.category === "quest" ? "Quest reward" : null].filter(Boolean).join(" · "), "muted");
    const marks = element(el, "span", "", "lib-marks");
    if (current() && ["Target", "In progress", "Owned"].includes(wish))
        element(marks, "span", {Target: "★ Want", "In progress": "★ Working", Owned: "✓ Have"}[wish], "chip " + (wish === "Owned" ? "evidence-confirmed_sim" : "evidence-stale"));
    if (gain != null) element(marks, "span", pointsText(gain), "upgrade-chip gain");
}
function dungeonPage(target) {
    const name = target ? decodeRoute(target) : "";
    if (name) {
        const d = pack.dungeons.find(x => x.name === name);
        if (!d) { element(view, "p", "Dungeon not found."); return; }
        const head = element(view, "div", "", "dungeon-head");
        element(head, "h3", d.name);
        const band = dungeonBand(d.name);
        if (band) element(head, "span", `Levels ${band[0]}–${band[1]}`, "chip");
        linkTo(head, "All dungeons", "dungeons").className = "source-link";
        const loot = dungeonLoot(d);
        const groups = new Map();
        for (const entry of loot) {
            // An item can drop from several bosses of the same dungeon: list it under each of them.
            const routes = entry.card.routes.filter(r => r.zone === d.name);
            const bosses = new Set((routes.length ? routes : [null]).map(route =>
                route?.npc || route?.npcName || (route?.category === "quest" ? "Quests" : route?.name || "Other drops")));
            for (const boss of bosses) {
                if (!groups.has(boss)) groups.set(boss, []);
                groups.get(boss).push(entry);
            }
        }
        const score = e => (e.wish === "Target" || e.wish === "In progress" ? 1000 : 0) + (e.gain ?? 0);
        const ordered = [...groups.entries()].sort((a, b) => Math.max(...b[1].map(score)) - Math.max(...a[1].map(score)) || a[0].localeCompare(b[0]));
        const bosses = element(view, "div", "", "dungeon-bosses");
        for (const [boss, entries] of ordered) {
            const box = element(bosses, "article", "", "dungeon-boss");
            element(box, "h4", boss);
            const grid = element(box, "div", "", "lib-grid");
            for (const e of entries.sort((a, b) => score(b) - score(a))) lootCard(grid, e, d.name);
        }
        const weights = gearWeights();
        if (weights) element(view, "p", `Points for ${weights.name}. ${weightsLabel(weights)}.`, "fine-print");
        return;
    }
    element(view, "p", "Loot by dungeon" + (current() ? " that " + (altsModel.CLASS_NAMES[current().classFile] ?? "your class") + " can wear" : "") + ". Dungeons with items on your wishlist or upgrades for you come first.", "fine-print");
    const grid = element(view, "div", "", "dungeon-grid"), myLevel = current()?.level ?? 60;
    // While leveling, the dungeons you can enter now come before the ones that only have better loot.
    const reach = x => myLevel >= 60 ? 0 : x.d.raid ? 0 : x.band && x.band[0] <= myLevel + 2 && x.band[1] >= myLevel - 3 ? 2 : 1;
    const rows = pack.dungeons.map(d => {
        const loot = dungeonLoot(d);
        return {d, loot, band: dungeonBand(d.name), wants: loot.filter(e => e.wish === "Target" || e.wish === "In progress").length,
            ups: loot.filter(e => e.gain != null).length};
    }).sort((a, b) => b.wants - a.wants || reach(b) - reach(a) || b.ups - a.ups || (a.band?.[0] ?? 99) - (b.band?.[0] ?? 99));
    for (const {d, loot, band, wants, ups} of rows) {
        const card = element(grid, "a", "", "dungeon-card");
        card.href = "#dungeons/" + encodeURIComponent(d.name);
        const top = element(card, "span", "", "dungeon-card-top");
        element(top, "strong", d.name);
        if (band || d.raid) element(top, "span", d.raid ? "Raid" : `${band[0]}–${band[1]}`, "chip");
        const icons = element(card, "span", "", "dungeon-icons");
        for (const e of loot.sort((a, b) => (b.card.quality ?? 0) - (a.card.quality ?? 0)).slice(0, 7)) {
            const holder = element(icons, "span", "", "q-" + (e.card.quality ?? ""));
            holder.title = e.card.name;
            if (!iconFor(holder, e.card.id)) element(holder, "span", "", "item-icon doll-placeholder");
        }
        const foot = element(card, "span", "", "dungeon-card-foot");
        element(foot, "span", `${loot.length} item${loot.length === 1 ? "" : "s"}`, "muted");
        if (wants) element(foot, "span", `★ ${wants} on wishlist`, "chip evidence-stale");
        if (ups) element(foot, "span", `↑ ${ups} upgrade${ups === 1 ? "" : "s"}`, "chip evidence-confirmed_sim");
    }
}
// Recipes that still give skill, from the last time each profession window was open in game.
function professionSkillUps(parent) {
    const list=altsModel.skillUps(snapshots), box=element(parent,"article","","alt-skillups");
    element(box,"h3","Skill-ups");
    if(!list.length) { element(box,"p","Open a profession window in game, then Sync: the recipes that still give skill appear here.","muted"); return; }
    const grid=element(box,"div","","alt-skillup-grid");
    for(const p of list) {
        const card=element(grid,"div","","alt-skillup");
        const head=element(card,"div");
        element(head,"span",p.row.firstName??p.row.name,"class-"+String(p.row.classFile??"").toLowerCase());
        head.append(" · "+p.profession+(Number.isInteger(p.rank)?` ${p.rank}/${p.maxRank??"?"}`:""));
        if(!p.optimal.length&&!p.medium.length) element(card,"small",`No orange or yellow recipes among ${p.known} known. Train or learn new recipes.`,"muted");
        const ul=element(card,"ul");
        for(const r of p.optimal) element(ul,"li",r.name+(r.available?` · can make ${r.available}`:""),"skill-optimal");
        for(const r of p.medium) element(ul,"li",r.name+(r.available?` · can make ${r.available}`:""),"skill-medium");
        if(p.more) element(card,"small",`+${p.more} more`,"muted");
        element(card,"small","Seen "+altsModel.ago(p.capturedAt,Date.now()/1000)+" · orange always gives skill, yellow usually","muted");
    }
}
// Every item in every character's bags and bank: who has the leather, ore or herbs.
function materialsFinder(parent) {
    const box=element(parent,"article","","alt-materials");
    element(box,"h3","Bags and bank across characters");
    const seen=snapshots.filter(row=>row.bags||row.bank);
    if(!seen.length) { element(box,"p","Bags appear after the next Sync in game; the bank after you open it once.","muted"); return; }
    const label=element(box,"label","Find an item");
    const input=element(label,"input"); input.type="search"; input.placeholder="Leather, ore, herb…"; input.value=ui.materialQuery??"";
    const out=element(box,"div","","alt-material-list");
    const name=e=>e.name??itemTitle(e.id);
    const draw=()=>{
        out.replaceChildren();
        const rows=altsModel.materials(snapshots,input.value).slice(0,40);
        if(!rows.length) { element(out,"p","No match in the saved bags and banks.","muted"); return; }
        for(const e of rows) {
            const line=element(out,"div","","alt-material");
            element(line,"b",name(e)); element(line,"strong","× "+e.total);
            element(line,"small",e.holders.map(h=>(h.row.firstName??h.row.name)+" "+[h.bags?h.bags+" bags":"",h.bank?h.bank+" bank":""].filter(Boolean).join(", ")).join(" · "),"muted");
        }
    };
    input.oninput=()=>{ui.materialQuery=input.value;persistUI();draw();};
    draw();
    element(box,"small",seen.map(row=>(row.firstName??row.name)+": bags "+altsModel.ago(row.bags?.capturedAt,Date.now()/1000)+
        ", bank "+(row.bank?altsModel.ago(row.bank.capturedAt,Date.now()/1000):"not opened yet")).join(" · "),"fine-print");
}
function professionPage() {
    const cover=altsModel.coverage(snapshots), classes=altsModel.byClass(snapshots);
    // What to craft for skill and where the materials are come first: that is what you need while levelling a profession.
    professionSkillUps(view);
    materialsFinder(view);
    // Account coverage: every primary profession, who has it and what to do next.
    const box=element(view,"article","","alt-coverage");
    element(box,"h3",`Account coverage · ${cover.covered} / 9 primary professions`);
    const list=element(box,"div","","alt-cover-grid");
    for(const prof of cover.list.filter(p=>p.primary||p.holders.length)) {
        const cell=element(list,"div","","alt-cover"+(prof.holders.length?"":" missing"));
        element(cell,"b",prof.name);
        element(cell,"small",prof.crafting?"Crafting":"Gathering","muted");
        if(!prof.holders.length) { element(cell,"span","Nobody yet","muted"); continue; }
        for(const h of prof.holders) {
            const line=element(cell,"div","","alt-cover-line");
            element(line,"span",h.row.firstName??h.row.name,"class-"+String(h.row.classFile??"").toLowerCase());
            element(line,"span",`${h.rank}/${h.maxRank}`);
            const step=altsModel.nextStep(h);
            element(line,"small",step.text,step.kind==="train"?"alt-train":"muted");
        }
    }
    // Each class's plan against the newest character of that class.
    element(view,"h3","Plan by class");
    const grid=element(view,"div","","cards");
    for(const classFile of altsModel.CLASSES) {
        const plan=classPlan(classFile), row=classes[classFile];
        const card=element(grid,"article");
        element(card,"h3",altsModel.CLASS_NAMES[classFile]+(row?" · "+row.name:""),"class-"+classFile.toLowerCase());
        if(!row) { element(card,"p",`No character yet. Plan: ${plan||"none"}.`,"muted"); if(reviewedNames[classFile]?.[2]) element(card,"small",reviewedNames[classFile][2],"muted"); continue; }
        element(card,"p",["Level "+row.level,row.raceName,"seen "+altsModel.ago(row.capturedAt,Date.now()/1000)].filter(Boolean).join(" · "),"muted");
        const status=altsModel.planStatus(plan,row);
        for(const p of [...status.rows,...status.extra]) {
            const line=element(card,"div","","alt-plan "+p.state);
            element(line,"span",p.name+(p.state==="unplanned"?" (not in plan)":""));
            if(p.state==="missing") { element(line,"strong","Not learned"); continue; }
            if(p.state==="unknown") { element(line,"span","Not observed yet","muted"); continue; }
            element(line,"strong",`${p.rank}/${p.maxRank}`);
            progress(card,p.name+" skill",p.rank,p.maxRank||1);
            element(card,"small",altsModel.nextStep(p).text,"muted");
        }
        if(!status.rows.length&&!status.extra.length) element(card,"p","No plan and no professions observed.","muted");
        if(altsModel.professions(row).stale) element(card,"small","Skills previously observed "+shownTime(row.lastKnownProfessionsAt),"muted");
    }
    element(view,"p","Change a class's plan in Settings → Optional account plan. Leather and hides: Hunter → Druid. Ore and stone: Hunter and Warrior → Engineering and Blacksmithing. Herbs: Shaman, Rogue and Priest. Cloth: Mage, Priest and Warlock. Enchanting materials: Druid and Warlock.","fine-print");
    sharedProjects(view);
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
// ---- Research ------------------------------------------------------------
// One glance answers "which gear and talents, how much better, and what do I do now":
// a bar per gear budget, the chosen loadout as a game-like gear grid with ✓ for what you wear,
// and buttons that hand the build to Simulation, the addon or the wishlist.
const CONTEXT_NAMES = {"raid-rear-180":"Raid boss · behind · 3 min","raid-front-180":"Raid boss · in front · 3 min",
    "dungeon-pack":"Dungeon packs","raid-mt":"Raid main tank","raid-ot":"Raid off-tank"};
const contextName = key => CONTEXT_NAMES[key] ?? String(key ?? "").replaceAll("-"," ");
const WOWSIMS_SLOTS = ["Head","Neck","Shoulders","Back","Chest","Wrists","Hands","Waist","Legs","Feet",
    "Ring 1","Ring 2","Trinket 1","Trinket 2","Main hand","Off hand","Ranged / Relic"];
// Worn check that respects random suffixes: "of the Bear" is not the same item as "of the Monkey".
function wornMatcher() {
    const worn = current()?.equipment ?? current()?.lastKnownEquipment ?? [];
    return entry => worn.some(w => w.itemID === entry.id && (!entry.randomSuffix || w.suffixID === entry.randomSuffix));
}
const itemQuality = id => items.get(Number(id))?.raw.quality ?? packItems().get(Number(id))?.quality ?? "";
function evidenceChip(parent, key) {
    return element(parent, "span", evidenceName(key), "chip evidence-" + String(key ?? "unknown").replace(/[^a-z_]/g, ""));
}
function itemChip(parent, id, {link=true}={}) {
    const box = element(parent, link ? "a" : "span", "", "item-chip q-" + itemQuality(id));
    if (link) box.href = "#items/" + id;
    if (!iconFor(box, Number(id))) element(box, "span", "", "item-icon doll-placeholder").setAttribute("aria-hidden", "true");
    element(box, "span", itemTitle(id), "quality-" + itemQuality(id));
    return box;
}
function researchLoadouts(role) {
    const selected = research[role], merged = new Map();
    const add = (label, id) => {
        const row = id && gearing(role, id);
        if (!row) return;
        if (!merged.has(id)) merged.set(id, {id, row, labels: []});
        merged.get(id).labels.push(label);
    };
    add("Best possible", selected.reference_id);
    for (const [pct, tier] of Object.entries(selected.tiers)) add(`Within ${pct}% of best`, tier.first_by_confirmation_within_frontier);
    for (const [rule, label] of Object.entries(labels)) add(label, selected.restricted[rule]?.winner);
    const metric = row => role === "cat" ? row.holdout.mean : row.holdout.tps;
    return [...merged.values()].map(x => ({...x, value: metric(x.row),
        ci: role === "cat" ? x.row.holdout.ci95_halfwidth : x.row.holdout.tps_ci95_half})).sort((a, b) => b.value - a.value);
}
function researchSimulate(guide, talents) {
    // The form starts over when it was made for another character or preset, so name both.
    simState.form = {mode: "single", budget: "standard", iterations: 5000, character: current()?.id ?? null, preset: researchGuides()[guide]?.preset ?? guide,
        spec: researchGuides()[guide]?.preset ?? guide, talents, compare: talents};
    location.hash = "#simulation";
}
function researchBuildActions(parent, guide, row) {
    const bar = element(parent, "div", "", "action-row"), cls = researchGuides()[guide]?.class;
    if (row.talents) {
        const sim = element(bar, "button", "Simulate with my gear", "primary");
        sim.type = "button";
        sim.onclick = () => researchSimulate(guide, row.talents);
        const plan = element(bar, "button", "Use as my talent plan", "secondary");
        plan.type = "button";
        plan.onclick = () => { ui.talentLoad = {cls, talents: row.talents, label: researchGuides()[guide].label + " research build"}; location.hash = "#talents/" + cls; };
    }
    if (current()?.classFile === cls) {
        const wears = wornMatcher();
        const missing = [...new Set(row.gear.items.filter(e => e.id && !wears(e)).map(e => e.id))];
        const wish = action(bar, missing.length ? `Add ${missing.length} missing to wishlist` : "All items worn", async () => {
            const p = profile();
            for (const id of missing) if (!["Owned", "Skip"].includes(p.items[id])) p.items[id] = "Target";
            await save();
            wish.textContent = "Added to wishlist";
            wish.disabled = true;
        });
        wish.disabled = !missing.length;
    }
    element(parent, "small", "Wishlist items show in the addon under Gear > Targets after you send them with Agent Exchange → Addon targets package. A talent plan goes there by itself.", "fine-print");
}
function researchGearGrid(parent, row) {
    const grid = element(parent, "div", "", "research-gear");
    const wears = wornMatcher();
    let have = 0;
    row.gear.items.forEach((entry, i) => {
        if (!entry.id) return;
        const raw = items.get(entry.id);
        const enchant = entry.enchant && (catalogue.enchants.find(e => e.effectId === entry.enchant && [e.type, ...(e.extraTypes ?? [])].includes(raw?.raw.type))?.name
            ?? gearNames?.enchants?.[entry.enchant]);
        const cell = element(grid, "a", "", "research-slot q-" + itemQuality(entry.id));
        cell.href = "#items/" + entry.id;
        if (entry.randomSuffix) cell.dataset.suffix = entry.randomSuffix;
        if (!iconFor(cell, entry.id)) element(cell, "span", "", "item-icon doll-placeholder").setAttribute("aria-hidden", "true");
        const text = element(cell, "span", "", "doll-text");
        element(text, "small", WOWSIMS_SLOTS[i] ?? "", "slot-name");
        element(text, "span", itemTitle(entry.id) + (entry.randomSuffix ? " " + (gearNames?.suffixes?.[entry.randomSuffix] ?? "") : ""), "doll-name quality-" + itemQuality(entry.id));
        if (enchant) element(text, "small", enchant, "doll-enchant");
        if (wears(entry)) { have++; element(cell, "span", "✓", "worn-mark").title = "You wear this"; }
    });
    return have;
}
function researchHero(parent, role) {
    const loadouts = researchLoadouts(role);
    const unit = role === "cat" ? "DPS" : "TPS";
    const top = loadouts[0]?.value ?? 1;
    const card = element(parent, "article", "", "research-hero");
    const head0 = element(card, "div", "", "idol-head");
    element(head0, "h3", role === "cat" ? "Best Cat setup by gear budget" : "Older Bear setups by gear budget · Missions 005–006");
    if (role === "bear") {
        element(head0, "span", "Historical", "chip evidence-stale");
        element(card, "p", "Mission 007 changed Bear threat and relic results. Treat these sets as a starting point and check them with a fresh simulation before buying or respeccing.", "callout warn");
    }
    element(card, "p", `${contextName(research[role].context)} · simulated ${unit} · pick a row to see its gear`, "fine-print");
    const chart = element(card, "div", "", "budget-chart");
    chart.setAttribute("role", "radiogroup");
    chart.setAttribute("aria-label", "Gear budget");
    const detail = element(card, "div", "", "research-detail");
    ui.researchLoadout ??= {};
    const show = id => {
        const pick = loadouts.find(l => l.id === id) ?? loadouts[0];
        ui.researchLoadout[role] = pick.id; persistUI();
        for (const b of chart.children) b.setAttribute("aria-checked", String(b.dataset.id === pick.id));
        detail.replaceChildren();
        const head = element(detail, "div", "", "research-detail-head");
        const big = element(head, "p", "", "big-number");
        element(big, "strong", simNumber.format(pick.value));
        big.append(` ${unit}`);
        element(big, "small", ` ± ${fmt.format(pick.ci)}`, "muted");
        element(head, "p", pick.labels.join(" · "), "muted");
        const gearBox = element(detail, "div");
        const have = researchGearGrid(gearBox, pick.row);
        if (current()) element(detail, "p", `You wear ${have} of ${pick.row.gear.items.filter(e => e.id).length} items in this set.`, have ? "fine-print gain" : "fine-print");
        const talents = element(detail, "p", "", "talent-line");
        talents.append("Talents ");
        element(talents, "code", pick.row.talents);
        element(talents, "span", ` · rotation ${pick.row.apl}`, "muted");
        researchBuildActions(detail, role, pick.row);
        if (role === "bear") bearMetrics(detail, pick.row.holdout);
        details(detail, "Run and sample", pick.row.holdout);
    };
    for (const l of loadouts) {
        const b = element(chart, "button", "", "budget-row");
        b.type = "button"; b.dataset.id = l.id;
        b.setAttribute("role", "radio");
        element(b, "span", l.labels[0], "budget-label").title = l.labels.join(" · ");
        const track = element(b, "span", "", "budget-track");
        element(track, "span", "", "budget-fill").style.width = Math.max(4, 100 * l.value / top).toFixed(1) + "%";
        element(b, "span", simNumber.format(l.value), "budget-value");
        element(b, "span", l === loadouts[0] ? "best" : (100 * l.value / top - 100).toFixed(1) + "%", "budget-delta");
        b.onclick = () => show(l.id);
    }
    show(ui.researchLoadout[role]);
}
function researchIdols(parent, role) {
    const rows = pack.items.filter(item => item.finding?.role === role);
    if (!rows.length) return;
    const box = element(parent, "article", "", "research-idols");
    const top = element(box, "div", "", "idol-head");
    element(top, "h3", role === "bear" ? "Idols · Mission 006" : "Idols");
    if (role === "bear") element(top, "span", "Historical", "chip evidence-stale");
    element(box, "p", role === "bear" ? "Older level 60 simulations. For current Bear relic results see Latest Bear simulations above." :
        "Level 60 simulations. The bar shows how far ahead each idol was in its fight.", "fine-print");
    const comparisons = pack.relicComparisons.filter(c => rows.some(r => r.id === c.first));
    const widest = Math.max(1, ...comparisons.map(c => Math.abs(c.delta) + c.ci95_half));
    for (const item of rows) {
        const line = element(box, "div", "", "idol-row");
        const head = element(line, "div", "", "idol-head");
        itemChip(head, item.id);
        element(head, "span", contextName(item.finding.context), "chip");
        evidenceChip(head, item.finding.evidence);
        element(line, "p", item.uses[role]);
        for (const c of comparisons.filter(r => r.first === item.id && r.context === item.finding.context)) {
            const cmp = element(line, "div", "", "idol-compare");
            const track = element(cmp, "span", "", "budget-track");
            element(track, "span", "", "budget-fill" + (c.delta < 0 ? " loss" : "")).style.width = (100 * Math.abs(c.delta) / widest).toFixed(1) + "%";
            element(cmp, "strong", `${c.delta >= 0 ? "+" : "−"}${fmt.format(Math.abs(c.delta))} ${c.metric.toUpperCase()}`, c.delta >= 0 ? "gain" : "loss");
            element(cmp, "span", `± ${fmt.format(c.ci95_half)} vs`, "muted");
            itemChip(cmp, c.second);
        }
        const where = item.routes.map(r => [r.zone, r.npc || r.npcName, r.name].filter(Boolean).join(" · ")).filter(Boolean);
        if (where.length) element(line, "small", "Where: " + where.join(" / "), "muted");
    }
}
function researchFindings(parent, role) {
    const rows = pack.findings.filter(f => !f.role || f.role === role);
    if (!rows.length) return;
    const box = element(parent, "article", "", "research-findings");
    element(box, "h3", "What the research found");
    const list = element(box, "ul", "", "finding-list");
    for (const f of rows) {
        const li = element(list, "li");
        evidenceChip(li, f.evidence);
        element(li, "span", f.text);
        const src = pack.manifest.sources[String(f.mission)];
        if (src) { const a = element(li, "a", "Study " + f.mission, "source-link"); a.href = src; a.target = "_blank"; a.rel = "noopener"; }
    }
}
async function feralStudies(view, role) {
    if (role === "bear") {
        const candidate = mission007;
        const latest = element(view, "article", "", "research-latest");
        const head = element(latest, "div", "", "idol-head");
        element(head, "h3", "Latest Bear simulations");
        evidenceChip(head, "confirmed_sim");
        element(latest, "p", "Newest evidence for tanking. Your own client and region are not verified yet.", "fine-print");
        const list = element(latest, "ul", "", "finding-list");
        for (const finding of candidate.findings.filter(row => row.status === "CHANGED")) {
            const li = element(list, "li");
            element(li, "span", "Changed", "chip evidence-stale");
            element(li, "span", finding.display);
        }
        element(latest, "h4", "Relics against an empty slot");
        const relics = element(latest, "ul", "", "finding-list");
        for (const [id, label] of Object.entries(candidate.bearRelicHighlights)) {
            const li = element(relics, "li");
            itemChip(li, id);
            const plain = t => t.replace(/[’‘]/g, "'");
            element(li, "span", plain(label).replace(plain(itemTitle(id)), "").replace(/^[\s·:–-]+/, "").replace(/^./, c => c.toUpperCase()));
        }
        const a = element(latest, "a", "Sources", "source-link"); a.href = candidate.source; a.target = "_blank"; a.rel = "noopener";
    }
    researchHero(view, role);
    researchIdols(view, role);
    researchFindings(view, role);
    const more = element(view, "details", "", "research-more");
    element(more, "summary", "Data files and exports");
    const files = element(more, "p", "", "action-row");
    for (const [label, file] of [["Talent synergies","talent-gear-synergies.json"],["Weapon enchants","weapon-enchant-matrix.csv"],["Cat slot rankings","cat-slot-ranking.csv"],["Bear slot rankings","bear-slot-ranking.csv"]])
        element(files, "a", label).href = base + file;
    if (role === "cat") {
        const exportBox = element(more, "details");
        element(exportBox, "summary", "Export Cat research weights for FLB");
        element(exportBox, "p", "Historical Mission 004 level-60 pre-raid Cat model, rear, 180 seconds. Import as Druid / Feral / two-handed in FLB v1.14.0.");
        element(exportBox, "p", "Partial export: FLB does not support bonus Feral Combat Skill. FCC’s research weight refers to a gear bonus; normal trained weapon skill is separate.");
        element(exportBox, "p", "FLB values Expertise linearly and cannot apply encounter-facing dodge or parry limits.");
        const output = element(element(exportBox, "label", "FLB-targeted Pawn"), "textarea");
        output.readOnly = true;
        action(exportBox, "Generate export", async () => {
            const study = await get("/research/mission-004/export-stat-weights.json");
            output.value = flbCatPawn(study.dps_per_unit);
            output.focus();
            output.select();
        });
        const skill = element(more, "details");
        element(skill, "summary", "Bonus Feral Combat Skill research");
        element(skill, "p", "Mission 004 tested five additional points of gear bonus in a level-60 pre-raid Cat profile attacking from behind for 180 seconds. That step added 25.33 DPS in the simulation. The result depends on the baseline, facing and distance to caps.");
        element(skill, "p", "Normal trained weapon skill and the equipment bonus are separate. FCC keeps the bonus in its endgame research.");
    }
}
function evidenceName(key) {
    return ({confirmed_sim:"Confirmed simulation",screen:"Screening",theory:"Theory",live:"Live observation",unknown:"Unknown",stale:"Review required"})[key]??"Unknown";
}
// ---- Patch Intelligence ----------------------------------------------------
// Answers "does a game update change my research?" first; raw evidence stays one tap away.
const FINDING_STATUS = {
    CHANGED: ["Changed", "evidence-stale"], STILL_VALID: ["Still valid", "evidence-confirmed_sim"],
    PREVIEW_ONLY: ["Preview only", "evidence-theory"], BLOCKED: ["Blocked", "status-blocked"],
};
const DISPOSITION = {
    unchanged_results: ["No change", "evidence-confirmed_sim"], reuse_referenced_evidence: ["Earlier evidence holds", "evidence-confirmed_sim"],
    refresh_only: ["Data refresh only", "evidence-theory"], live_validation_or_engine_parity_pending: ["Needs live check", "evidence-stale"],
};
function statusChip(parent, [label, cls]) { return element(parent, "span", label, "chip " + cls); }
function humanize(id) { const t = String(id).replaceAll("-", " ").replaceAll("_", " "); return t[0].toUpperCase() + t.slice(1); }
async function patchPage() {
    const row = current(), observed = row?.gameBuild, locked = pack.manifest.gameBuild;
    const match = observed != null && observed === locked;
    // Order builds like 1.60.1.71139 part by part; anything unparseable is just "different".
    const parts = b => String(b).split(".").map(Number);
    const order = observed == null || match || [observed, locked].some(b => parts(b).some(Number.isNaN)) ? 0
        : (() => { const a = parts(observed), b = parts(locked); for (let i = 0; i < Math.max(a.length, b.length); i++) if ((a[i] ?? 0) !== (b[i] ?? 0)) return (a[i] ?? 0) > (b[i] ?? 0) ? 1 : -1; return 0; })();
    const hero = element(view, "article", "", "patch-hero " + (observed == null ? "patch-unknown" : match ? "patch-ok" : "patch-warn"));
    element(hero, "span", "Research and your game client", "brief-kicker");
    element(hero, "h3", observed == null ? "Game build not seen yet" : match ? "Research matches your game build" : order > 0 ? "Your game build is newer than the research"
        : order < 0 ? "Last seen game build is older than the research" : "Your game build differs from the research");
    element(hero, "p", observed == null ? "Log in or click Sync in the FCC window so the addon reports the client build."
        : match ? "Simulation results were made for the build you play. Server hotfixes can still change live mechanics."
        : order < 0 ? "This character's data is from an older client. Log in with it (or click Sync in the FCC window) to refresh it."
        : "Results may still hold, but check the items marked “Changed” and “Needs live check” below.", "fine-print");
    const tiles = element(hero, "div", "", "patch-tiles");
    for (const [label, value] of [["Your build", observed ?? "Unknown"], ["Research build", locked], ["Research pack", pack.manifest.version], ["Last verified", pack.manifest.updatedAt]]) {
        const t = element(tiles, "div", "", "patch-tile");
        element(t, "small", label, "muted"); element(t, "strong", value);
    }
    const findings = mission007.findings ?? [], druid = !row || row.classFile === "DRUID";
    if (row) {
        const mine = element(view, "article", "", "patch-class"), builds = workingAssets.get("builds");
        element(mine, "h3", altsModel.CLASS_NAMES[row.classFile] ?? "Your class");
        const hotfix = element(mine, "p", classPatch[row.classFile] ? classPatch[row.classFile] + " " : "No hotfix in the December 3 list changes this class. ");
        element(hotfix, "a", "Hotfix list", "source-link").href = classPatchSource;
        if (builds) element(mine, "p", `Gear weights and research for all builds were simulated with ${builds.engine}.`, "fine-print");
        linkTo(mine, "Open Research", "research").className = "source-link";
    }
    // The archived findings are about Cat and Bear, so other classes get them folded away.
    const findingsHost = druid ? view : element(view, "details", "", "patch-feral");
    if (!druid) element(findingsHost, "summary", "Feral Druid findings and earlier engine changes");
    const box = element(findingsHost, "article", "", "patch-findings");
    element(box, "h3", "What the latest Feral research changed");
    const counts = element(box, "div", "", "chip-row");
    for (const [key, status] of Object.entries(FINDING_STATUS)) {
        const n = findings.filter(f => f.status === key).length;
        if (n) { const c = statusChip(counts, status); c.textContent = `${status[0]} · ${n}`; }
    }
    const statusOrder = ["CHANGED", "BLOCKED", "PREVIEW_ONLY", "STILL_VALID"];
    const list = element(box, "ul", "", "patch-list");
    for (const f of [...findings].sort((x, y) => statusOrder.indexOf(x.status) - statusOrder.indexOf(y.status))) {
        const li = element(list, "li");
        statusChip(li, FINDING_STATUS[f.status] ?? [humanize(f.status ?? "unknown"), "evidence-unknown"]);
        element(li, "span", f.display);
    }
    const src = element(box, "a", "Mission 007 evidence and archived comparisons", "source-link");
    src.href = mission007.source;
    const plan = await get("/research/mission-004/patch-rerun-plan.json");
    const decisions = element(findingsHost, "article", "", "patch-decisions");
    element(decisions, "h3", "Earlier game changes and what FCC did");
    element(decisions, "p", "Each change in the game data or engine, and whether the research had to be re-run.", "fine-print");
    for (const d of plan.decisions ?? []) {
        const rowEl = element(decisions, "div", "", "patch-decision");
        const head = element(rowEl, "div", "", "patch-decision-head");
        element(head, "strong", humanize(d.id));
        statusChip(head, DISPOSITION[d.disposition] ?? [humanize(d.disposition), "evidence-unknown"]);
        if (d.groups?.length) {
            const g = element(rowEl, "div", "", "chip-row");
            for (const group of d.groups) element(g, "span", humanize(group.group ?? group), "chip");
        }
        const evidence = (d.subjects ?? []).join(", ");
        if (evidence.length > 140) { const more = element(rowEl, "details", "", "patch-evidence"); element(more, "summary", "Evidence"); element(more, "p", evidence, "fine-print"); }
        else if (evidence) element(rowEl, "p", evidence, "fine-print");
    }
    const sources = element(view, "details", "", "patch-sources");
    element(sources, "summary", "Research sources by mission");
    const links = element(sources, "p", "", "action-row");
    for (const [mission, url] of Object.entries(pack.manifest.sources)) element(links, "a", "Mission " + mission, "source-link").href = url;
    element(sources, "p", `Engine ${pack.manifest.engineCommit}. Client builds, server hotfixes and simulation updates are separate evidence: a build match alone does not verify a live mechanic.`, "fine-print");
}
// ---- Settings ----------------------------------------------------------------
function settingsCard(parent, title, intro) {
    const c = element(parent, "article", "", "settings-card");
    element(c, "h3", title);
    if (intro) element(c, "p", intro, "fine-print");
    return c;
}
function settingsPage() {
    syncConflicts(view);
    const grid = element(view, "div", "", "settings-grid");
    const app = settingsCard(grid, "This app");
    const controls = document.querySelector("#settings-controls");
    controls.hidden = false;
    app.append(controls);
    const rested = settingsCard(grid, "Rested XP estimate",
        "Leave empty to use the defaults. Enter rates you have measured for your characters and Legacy ranks to make the estimate closer.");
    const form = element(rested, "div", "", "form-grid");
    for (const [key, label, placeholder] of [["inn", "In a rest area · share of a level per hour, before Well Rested", "0.00625"], ["outdoors", "Outdoors · share of a level per hour", "0"], ["cap", "Pool cap · levels of XP, before Well Rested", "1.5"]]) {
        const field = element(element(form, "label", label), "input"); field.type = "number"; field.min = "0"; field.step = "any"; field.placeholder = placeholder;
        // A value saved before 0.16.2 is a final number (Well Rested not added) and stays so until edited.
        field.value = ui.restedBase?.[key] ?? ui.rested?.[key] ?? "";
        field.onchange = () => {
            ui.restedBase ??= {};
            if (field.value === "") delete ui.restedBase[key];
            else if (Number(field.value) > 0 && Number(field.value) <= 10) ui.restedBase[key] = Number(field.value);
            else { field.value = ui.restedBase[key] ?? ui.rested?.[key] ?? ""; return; }
            if (ui.rested) delete ui.rested[key];
            persistUI();
        };
    }
    const planning = settingsCard(view, "Planning (optional)", "Which class each alt is for and which professions they take, and measured inputs for comparisons.");
    sharedAccountPlan(planning);
    comparisonSettings(planning, current());
    const data = settingsCard(view, "Your data", "The desktop app records game observations even when this page is closed. Wishlists, goals and the full backup are under Agent Exchange.");
    const buttons = element(data, "div", "", "action-row");
    action(buttons, "Download observed history", () => download("fcc-observed-history.json", JSON.stringify({schemaVersion: 1, observations: historyRows}, null, 2))).className = "secondary";
    if (anywhere.archivedSessions()) action(buttons, "Download archived browser sessions", () =>
        download("fcc-archived-browser-sessions.json", JSON.stringify(anywhere.archivedSessions(), null, 2))).className = "secondary";
    if (location.hostname === "127.0.0.1" || location.hostname === "localhost") action(buttons, "Download archived server sessions", async () =>
        download("fcc-archived-server-sessions.json", JSON.stringify(await anywhere.api("retired-sessions"), null, 2))).className = "secondary";
    linkTo(data, "Agent Exchange and goals backup", "exchange").className = "source-link";
    const migrate = element(data, "details", "", "settings-migrate");
    element(migrate, "summary", "Move data from an old FCC browser version");
    element(migrate, "p", "Old browser history is kept apart from verified game observations, and nothing existing is overwritten.", "fine-print");
    const importBox = element(element(migrate, "label", "Legacy browser migration JSON"), "textarea");
    const status = element(migrate, "p", "", "fine-print");
    action(migrate, "Verify and import migration JSON", async () => {
        if (importBox.value.length > 250000) throw new Error("Migration file exceeds the size limit.");
        const payload = JSON.parse(importBox.value);
        if (!confirm("Copy these legacy profiles and history into SQLite without overwriting existing profiles?")) return;
        const result = await anywhere.api("migrate-browser", payload);
        await anywhere.sync();
        status.textContent = result.profiles + " profiles and " + result.history + " history entries verified.";
    });
    const legacy = {profiles: legacyPlan.profiles, history: legacyHistory};
    if (Object.keys(legacy.profiles).length || legacy.history.length) {
        action(migrate, "Download legacy browser data", () => download("fcc-legacy-browser-data.json", JSON.stringify(legacy, null, 2)));
        action(migrate, "Migrate this browser's v0.3 data", async () => {
            if (!confirm("Copy saved browser goals and legacy history into the shared database? Existing server edits are protected.")) return;
            const result = await anywhere.api("migrate-browser", legacy);
            await anywhere.sync();
            status.textContent = result.profiles + " profiles and " + result.history + " historical entries verified. Original browser data retained.";
        });
    }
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
    for(const [cls,c] of Object.entries(workingAssets.get("talentTrees")?.classes??{})) for(const tree of c.trees) for(const t of tree.talents)
        if(t.name.toLowerCase().includes(q)) linkTo(element(view,"p"),`${t.name} · ${c.name} ${tree.name}`,"talents/"+cls);
    if(!view.querySelector("a")) element(view,"p","Nothing matches.");
}
const legacyStatus = value => value===true?"Complete":value===false?"Missing":"Unknown";
const perkKey = row => ({1225478:"well_rested",1225472:"thrill_of_adventure",1225474:"talented",1225485:"diplomat",1225435:"bountiful_harvest"})[row.spellID]
    ?? row.name?.toLowerCase().replace(/[^a-z]+/g,"_").replace(/^_|_$/g,"");
// Decode once on the first Legacy visit. Leave the CSS rune in place on failure.
function legacyAtlas() {
    if(!workingAssets.has("legacyAtlas")) {
        const image=new Image();
        image.src="/legacy-icons.jpg";
        workingAssets.set("legacyAtlas",Promise.all([get("/legacy-icons.json"),image.decode()])
            .then(([index])=>({index,width:image.naturalWidth,height:image.naturalHeight}))
            .catch(()=>null));
    }
    return workingAssets.get("legacyAtlas");
}

function legacyIcon(frame,name) {
    const icon=element(frame,"span","","legacy-icon");
    if(!name) return;
    legacyAtlas().then(atlas=>{
        const cell=56, offset=atlas?.index?.[name];
        if(!Array.isArray(offset)) return;
        const [x,y]=offset, {width,height}=atlas;
        const valid=(n,size)=>Number.isInteger(n)&&n>=0&&n%cell===0&&n+cell<=size;
        if(!valid(x,width)||!valid(y,height)) return;
        // Percentage positions scale with the frame, including on narrow phones.
        const position=(n,size)=>size===cell?0:n/(size-cell)*100;
        icon.style.backgroundSize=width/cell*100+"% "+height/cell*100+"%";
        icon.style.backgroundPosition=position(x,width)+"% "+position(y,height)+"%";
        icon.classList.add("has-art");
    });
}

function legacyPage() {
    const selected=current(), ledger=briefingModel.challenges(snapshots,selected), planner=new URLSearchParams();
    const treeCatalog=workingAssets.get("legacyTree"), dungeons=legacyModel.dungeonCatalog(workingAssets.get("legacyDungeons"),ui.legacyBands??{});
    if (selected?.level) planner.set("level",selected.level);
    const ranks=selected?.legacy?.allocations;
    const pointBudget=selected?.legacy?.pointBudget;
    const knownPerks=new Set("well_rested thrill_of_adventure talented high_alert field_guide field_medicine frequent_flier working_overtime bountiful_harvest bartering performance_bonus master_chef luremaster dedicated_study gourmand the_quick_and_the_dead reinforce diplomat for_great_honor permanence reagent_economy".split(" "));
    if (Number.isInteger(pointBudget)&&pointBudget<=16 && Array.isArray(ranks)&&ranks.every(row=>knownPerks.has(perkKey(row)))
        && ranks.reduce((sum,row)=>sum+row.rank,0)<=pointBudget) {
        planner.set("points",pointBudget);planner.set("observed","1");
        for(const row of ranks) planner.set("rank_"+perkKey(row),row.rank);
    }
    const tree=legacyModel.trees(treeCatalog,ranks,pointBudget);
    const summary=legacyModel.overview(ledger.rows,dungeons);
    const page=element(view,"div","","legacy-page");

    // Summary tiles: points, challenges, points still to earn.
    const tiles=element(page,"div","","legacy-tiles");
    const tile=(label,value,note)=>{const box=element(tiles,"div","","legacy-tile");element(box,"span",label);element(box,"strong",value);if(note) element(box,"small",note);};
    tile("Legacy points",tree.spent==null?"Unknown":tree.budget==null?`${tree.spent} spent`:`${tree.spent} / ${tree.budget}`,
        tree.free?`${tree.free} free to spend`:tree.spent==null?"Log in and /reload":tree.budget==null?"Budget not observed":"All points spent");
    tile("Challenges",summary.total?`${summary.complete} / ${summary.total}`:"Unknown",summary.total?"complete":"Import not observed");
    tile("Points to earn",summary.total?String(summary.pointsOpen):"Unknown",summary.total?"from unfinished challenges":"");

    const intro=element(page,"p","","legacy-meta");
    intro.append(ledger.observedAt?"Last challenge import: "+shownTime(ledger.observedAt):"Challenge import unknown. Save a game observation with /reload.");
    if(typeof selected?.legacy?.hardcore!=="boolean") intro.append(" · Ruleset unknown. The ledger uses this character’s own import.");
    if(status?.status!=="ready") intro.append(" · Saved data may not include recent game changes.");

    // The suggested route to the points one character can spend, from research/legacy-route.json.
    const routeRows=typeof selected?.legacy?.hardcore==="boolean"?snapshots.filter(row=>row.legacy?.hardcore===selected.legacy.hardcore):selected?[selected]:[];
    const route=selected&&selected.legacy?.hardcore!==true?legacyModel.route(workingAssets.get("legacyRoute"),ledger.rows,routeRows,
        {classes:altsModel.CLASSES.map(file=>({file,name:altsModel.CLASS_NAMES[file]})),planned:file=>altsModel.planNames(classPlan(file))}):null;
    if(route) {
        const box=element(page,"article","","legacy-route");
        const top=element(box,"div","","legacy-section-head");
        element(top,"h3",route.need?`Route: next ${route.need} point${route.need===1?"":"s"}, cheapest first`:"Every point a character can spend is earned");
        element(top,"span",`${route.earned} of ${route.target} earned`,"muted");
        const bar=element(box,"progress");bar.max=route.target;bar.value=Math.min(route.target,route.earned);bar.setAttribute("aria-label","Legacy points earned toward the route");
        const draw=(host,step)=>{
            const text=legacyModel.stepText(step), item=element(host,"li","",step.who&&step.who.id===selected.id?"mine":"");
            element(item,"strong",text.what);
            element(item,"small",["+1 "+step.name,text.cost].filter(Boolean).join(" · "));
            if(step.kind==="level"&&step.who) element(item,"small",restLabel(briefRest(step.who,Date.now()/1000)),"legacy-suggest");
        };
        if(route.steps.length) { const list=element(box,"ol","","legacy-steps");for(const step of route.steps.slice(0,6)) draw(list,step); }
        if(route.steps.length>6) {
            // The rest is folded on a phone, where the whole list would push everything else far down.
            const rest=element(box,"details");rest.open=window.innerWidth>700;element(rest,"summary",`Then ${route.steps.length-6} more to reach ${route.target}`);
            const list=element(rest,"ol","","legacy-steps");list.start=7;for(const step of route.steps.slice(6)) draw(list,step);
        }
        if(route.later.length) {
            const more=element(box,"details");element(more,"summary",route.need?"If you skip one, or want more":"More points, for cosmetics");
            const list=element(more,"ul","","legacy-steps");for(const step of route.later.slice(0,6)) draw(list,step);
        }
        element(box,"p",`A character can spend ${route.target} points; points above that only bring cosmetics. Level whoever has the most rested. Gold and hours are estimates: prices move, and the hours are what a typical player needed.`,"fine-print");
    }

    // Next up: missing dungeons someone on the roster can run now, and the challenges closest to done.
    const sameRules=row=>typeof selected?.legacy?.hardcore==="boolean"?row.legacy?.hardcore===selected.legacy.hardcore:row.id===selected?.id;
    const inBand=d=>snapshots.filter(row=>sameRules(row)&&Number.isInteger(row.level)&&row.level>=d.low&&row.level<=d.high);
    const open=legacyModel.openDungeons(ledger.rows,dungeons);
    const next=element(page,"article","","legacy-next");
    element(next,"h3","Next up");
    const runnable=open.filter(d=>inBand(d).length);
    if(runnable.length) {
        const list=element(next,"ul","","legacy-run");
        for(const d of runnable) {
            const item=element(list,"li");element(item,"strong",d.name);
            item.append(` · level ${d.low}–${d.high} · `+inBand(d).map(row=>row.name+" L"+row.level).join(", "));
            element(item,"small"," · for "+d.challenges.join(", "));
        }
    } else element(next,"p",open.length?"No character is in range of a missing dungeon right now.":ledger.rows.length?"No confirmed missing dungeon criterion in this import.":"Dungeon suggestions appear after a challenge import.");
    const later=open.filter(d=>!inBand(d).length);
    if(later.length) element(next,"p","Later: "+later.map(d=>`${d.name} (${d.low}–${d.high})`).join(" · "),"muted");
    if(summary.closest.length) {
        element(next,"h4","Closest to done");
        for(const row of summary.closest.slice(0,3)) {
            const line=element(next,"div","","legacy-close");
            const head=element(line,"div");element(head,"strong",row.name);head.append(` · ${row.progress.done}/${row.progress.total} · +${row.points}`);
            const bar=element(line,"progress");bar.max=row.progress.total;bar.value=row.progress.done;
            const missing=(row.criteria??[]).filter(c=>c.complete===false).map(c=>c.name??"Criterion "+c.index);
            if(missing.length) element(line,"small","Missing: "+missing.slice(0,4).join(", ")+(missing.length>4?` +${missing.length-4} more`:""));
        }
    }
    element(next,"p","Only criteria the game reports as missing are suggested. Levels are each character's last save; check entry and group access in game.","fine-print");

    // Every character's own Legacy points: who has points to spend and which levelling perks each has.
    const people=legacyModel.characters(treeCatalog,snapshots);
    if(people.length) {
        const box=element(page,"section","","legacy-people");
        element(box,"h3","Characters");
        const list=element(box,"div","","legacy-people-list");
        for(const p of people) {
            const card=element(list,"article","","legacy-person"+(p.row.id===selected?.id?" active":""));
            const name=element(card,"button","","alt-name");
            element(name,"span",p.row.name,"class-"+String(p.row.classFile??"").toLowerCase());
            name.type="button"; name.title="Show "+p.row.name+"'s Legacy trees";
            name.onclick=()=>{picker.value=identity(p.row);chooseCharacter();};
            element(card,"small",["Level "+p.row.level,p.ruleset].filter(Boolean).join(" · "),"muted");
            const points=!p.observed?"Points not observed · open the Legacy tree in game, then Sync"
                :p.budget==null?`${p.spent} spent`:`${p.spent} / ${p.budget} spent`;
            element(card,"p",points,p.observed?"":"muted");
            if(p.free>0) element(card,"strong",`${p.free} free to spend`,"legacy-free");
            if(p.perks.length) element(card,"small","Chosen: "+p.perks.map(k=>`${k.name} ${k.rank}`).join(" · "));
            else if(p.observed) element(card,"small","No perks chosen yet","muted");
            if(p.next) element(card,"small",`${p.free>0?"Suggested now":"Next point"}: ${p.next.name} ${p.next.rank}/${p.next.maxRank}`+
                (p.next.key==="well_rested"?" · rested builds faster, higher cap":""),"legacy-suggest");
        }
    }

    // The three Legacy trees.
    const trees=element(page,"section","","legacy-trees");
    const head=element(trees,"div","","legacy-section-head");
    element(head,"h3",selected?selected.name+" · Legacy trees":"Legacy trees");
    element(head,"a","Compare Legacy ranks").href="/legacy-planner"+(planner.size?"#"+planner:"");
    if(!treeCatalog) element(trees,"p","Legacy tree data unavailable.");
    else {
        element(trees,"p",Array.isArray(ranks)?`Committed ranks observed ${shownTime(selected.legacy.allocationCapturedAt??selected.legacy.capturedAt)}. Staged changes are not shown.`
            :"Allocation unknown. Open the Legacy tree in game, then /reload. Requirements below assume no points.","muted");
        const grid=element(trees,"div","","legacy-tree-grid");
        const detail=element(trees,"div","","legacy-node-detail");detail.setAttribute("role","status");
        // On one-column (phone) layouts the details follow the tree that was tapped.
        const place=card=>{
            const single=getComputedStyle(grid).gridTemplateColumns.trim().split(/\s+/).length===1;
            if(single) card.append(detail); else grid.after(detail);
        };
        const show=node=>{
            detail.replaceChildren();
            element(detail,"strong",`${node.name} · ${node.rank}/${node.maxRank}`);
            element(detail,"p",node.effect);
            const needs=[node.gate?`${node.gate} points in ${tree.trees.find(t=>t.id===node.tree).name}`:"",
                node.requires?`${treeCatalog.trees.flatMap(t=>t.perks).find(p=>p.key===node.requires.perk).name} ${node.requires.rank}`:""].filter(Boolean);
            element(detail,"small",(needs.length?"Requires "+needs.join(" and "):"No requirements")+" · "+(node.state==="locked"?"Locked: ":"")+stateText(node));
            ui.legacyNode=node.key;persistUI();
        };
        let chosen;
        for(const t of tree.trees) {
            const card=element(grid,"article","","legacy-tree");
            const title=element(card,"header");element(title,"h4",t.name);element(title,"span",`${t.spent} spent`,"legacy-tree-spent");
            const board=element(card,"div","","legacy-board");
            for(const [row,gate] of treeCatalog.gates.entries()) {
                const label=element(board,"div",gate?`${gate}+`:"","legacy-gate");label.style.gridRow=String(row+1);
                if(gate) label.title=`Needs ${gate} points spent in ${t.name}`;
                label.classList.toggle("met",t.spent>=gate);
            }
            for(const node of t.nodes) {
                const b=element(board,"button","",`legacy-node ${node.state}`);b.type="button";
                b.style.gridRow=String(node.row+1);b.style.gridColumn=String(node.col+2);
                b.classList.toggle("can-spend",node.state==="available"||(node.state==="partial"&&tree.free>0));
                const frame=element(b,"span","","legacy-frame");frame.setAttribute("aria-hidden","true");
                legacyIcon(frame,node.icon);
                element(frame,"span",`${node.rank}/${node.maxRank}`,"legacy-rank");
                const pips=element(b,"span","","legacy-pips");pips.setAttribute("aria-hidden","true");
                for(let i=0;i<node.maxRank;i++) element(pips,"i","",i<node.rank?"on":"");
                element(b,"span",node.name.replace("Performance","Perfor\u00admance"),"legacy-node-name");
                b.setAttribute("aria-label",`${node.name}, rank ${node.rank} of ${node.maxRank}, ${stateText(node)}`);
                if(node.requires) {b.dataset.requires=node.requires.perk;b.classList.toggle("linked",(tree.ranks[node.requires.perk]??0)>=node.requires.rank);}
                b.onclick=()=>{grid.querySelectorAll(".legacy-node.selected").forEach(x=>x.classList.remove("selected"));b.classList.add("selected");place(card);show(node);};
                if(node.key===ui.legacyNode) chosen=[b,node,card];
            }
        }
        if(chosen) {chosen[0].classList.add("selected");place(chosen[2]);show(chosen[1]);}
        else element(detail,"small","Select a perk to see its effect and requirements.");
        const legend=element(trees,"p","","legacy-legend");
        for(const [state,text] of [["available","Can take a point"],["partial","Partly ranked"],["maxed","Maxed"],["open","Requirements met"],["locked","Locked"]]) element(legend,"span",text,"legacy-key "+state);
        for(const row of tree.unknown) element(trees,"p",`${row.name??"Node #"+row.nodeID} ${row.rank} · ${row.tree} · not in FCC's tree data yet`,"muted");
    }
    function stateText(node) {
        return node.state==="maxed"?"Maxed":node.state==="locked"?node.reasons.join(" · "):node.state==="available"?"Can take a point now"
            :node.state==="partial"?(tree.free>0?"Can take another point":"Partly ranked"):"Requirements met"+(tree.free===0?" · no free points":"");
    }

    // Challenges: filter, search, progress per challenge and the missing criteria with dungeon bands.
    const box=element(page,"section","","legacy-challenges");
    element(box,"h3","Account challenges");
    if(!ledger.rows.length) {element(box,"p","Challenge list not observed. Open Y → Legacy Challenges in game, then /reload.");return;}
    const tools=element(box,"div","","legacy-filter");
    const filter=ui.legacyFilter??"open";
    for(const [key,label] of [["open","Unfinished"],["all","All"],["done","Complete"]]) {
        const b=element(tools,"button",label);b.type="button";b.setAttribute("aria-pressed",String(filter===key));
        b.onclick=()=>{ui.legacyFilter=key;persistUI();render();};
    }
    const search=element(element(tools,"label","Find"),"input");search.type="search";search.placeholder="Challenge, category or dungeon";search.value=ui.legacySearch??"";
    const listHost=element(box,"div");
    const draw=()=>{
        listHost.replaceChildren();
        const term=search.value.trim().toLowerCase();
        const rows=summary.rows.filter(row=>filter==="all"||(filter==="done")===(row.complete===true))
            .filter(row=>!term||[row.name,row.category,...(row.criteria??[]).map(c=>c.name)].some(x=>x?.toLowerCase().includes(term)));
        const groups=new Map();
        for(const row of rows) {const k=row.key==="novice-spelunker"?"Dungeons":row.category??"Other";if(!groups.has(k)) groups.set(k,[]);groups.get(k).push(row);}
        for(const [category,items] of [...groups].sort((a,b)=>Number(b[0]==="Dungeons")-Number(a[0]==="Dungeons")||a[0].localeCompare(b[0]))) {
            element(listHost,"h4",`${category} · ${items.filter(r=>r.complete===true).length}/${items.length}`,"legacy-category");
            items.sort((a,b)=>Number(a.complete===true)-Number(b.complete===true)||b.progress.ratio-a.progress.ratio||a.name.localeCompare(b.name));
            for(const challenge of items) {
                const card=element(listHost,"details","","legacy-challenge "+(challenge.complete===true?"done":challenge.complete===false?"missing":"unknown"));
                card.open=(ui.legacyOpenChallenges??[]).includes(challenge.key)||(challenge.key==="novice-spelunker"&&challenge.complete!==true&&!ui.legacyOpenChallenges);
                card.ontoggle=()=>{const s=new Set(ui.legacyOpenChallenges??[]);card.open?s.add(challenge.key):s.delete(challenge.key);ui.legacyOpenChallenges=[...s];persistUI();};
                const sum=element(card,"summary");
                element(sum,"span",challenge.name,"legacy-challenge-name");
                const p=challenge.progress;
                const label=challenge.complete===false&&p.done>0?"In progress":challenge.complete===false&&p.total?"Not started":legacyStatus(challenge.complete);
                element(sum,"span",`${label}${p.total?` · ${p.done}/${p.total}`:""} · +${challenge.points} point${challenge.points===1?"":"s"}`,"legacy-challenge-state");
                if(p.total) {const bar=element(sum,"progress");bar.max=p.total;bar.value=p.done;}
                const ul=element(card,"ul","","legacy-criteria");
                const ordered=[...(challenge.criteria??[])].sort((a,b)=>rank(a)-rank(b));
                function rank(c){return c.complete===false?0:c.complete===true?2:1;}
                for(const criterion of ordered) {
                    const dungeon=dungeons.find(criterion);
                    const name=dungeon?.assetIDs?.includes(criterion.assetID)?dungeon.name:criterion.name??dungeon?.name??`Criterion ${criterion.index}`;
                    const line=element(ul,"li","",criterion.complete===true?"done":criterion.complete===false?"missing":"unknown");
                    element(line,"span",name);element(line,"span"," · "+legacyStatus(criterion.complete),"legacy-criterion-state");
                    if(challenge.complete===true||criterion.complete!==false||!dungeon) continue;
                    const who=inBand(dungeon);
                    element(line,"small",`Suggested level ${dungeon.low}–${dungeon.high}${dungeon.source==="classic"?" (Classic range, unverified)":dungeon.source==="preview"?" (preview, unverified)":""} · `+
                        (who.length?who.map(row=>row.name+" L"+row.level).join(" · "):"No observed character in range"));
                }
                if(!ordered.length) element(ul,"li","Criteria not observed.","unknown");
            }
        }
        if(!rows.length) element(listHost,"p",term?"No challenge matches the search.":filter==="done"?"No completed challenge in this import.":"Every observed challenge is complete.");
    };
    search.oninput=()=>{ui.legacySearch=search.value;persistUI();draw();};
    draw();
}

function decodeRoute(fragment) {try{return decodeURIComponent(fragment)}catch{return fragment}}
function chooseCharacter() {
    phoneChoice=null;
    anywhere.displayStatus();
    if(picker.value) ui.character=picker.value;
    persistUI();
    document.querySelector("#role").value=profile().role;
    return render();
}
// The research pack holds FCC's own Feral findings. The catalogue adds every other item with a known source, so all
// classes get a library, dungeon loot and upgrades. A researched item keeps its card and gets the current stats.
function addCatalogue() {
    const known=new Map(pack.items.map(i=>[i.id,i])), zones=new Map(pack.dungeons.map(d=>[d.name,d]));
    for(const [id,{raw,card}] of gearModel.unpack(workingAssets.get("gearCatalog"))) {
        const old=items.get(id);
        if(old) old.raw={...old.raw,...raw,itemEffects:old.raw.itemEffects,scalingOptions:{"0":{...old.raw.scalingOptions?.["0"],...raw.scalingOptions["0"]}}};
        else items.set(id,{id,name:raw.name,raw,routes:[]});
        if(known.has(id)) known.get(id).sources=card.routes; else pack.items.push(card);
        if(card.phase<2) for(const r of card.routes) if(["dungeon","raid"].includes(r.category)&&r.zone) {
            if(!zones.has(r.zone)) zones.set(r.zone,{name:r.zone,items:[],raid:r.category==="raid"});
            const list=zones.get(r.zone).items;
            if(!list.includes(id)) list.push(id);
        }
    }
    pack.dungeons=[...zones.values()].sort((a,b)=>a.name.localeCompare(b.name));
}
function startUnified() {
    addCatalogue();
    workingAssets.set("packItems",new Map(pack.items.map(i=>[i.id,i])));
    initializeBriefing();
    const core=document.querySelector("#primary-links"), extra=document.querySelector("#secondary-links");
    const mainLinks=new Set(["command","equipment","talents","simulation","items","legacy","research","settings"]);
    for (const [id,title] of sections.filter(([key])=>key!=="search")) {
        const label=id==="command"?"Briefing":title;
        if (mainLinks.has(id)) linkTo(core,label,id);
        if (id!=="command"&&id!=="legacy") linkTo(extra,label,id).classList.toggle("mobile-extra",mainLinks.has(id));
    }
    extra.addEventListener("click",event=>{if(event.target.closest("a")) extra.parentElement.open=false;});
    document.querySelector(".skip-link").onclick=event=>{event.preventDefault();view.focus();};
    picker.onchange=chooseCharacter;
    document.querySelector("#role").onchange=e=>{ if(current()){profile().role=e.target.value;delete profile().gearSpec;save();} else {ui.role=e.target.value;persistUI();} render(); };
    const q=document.querySelector("#query");q.value=ui.query??"";
    q.oninput=()=>{ui.query=q.value;persistUI();if(location.hash==="#search")render();};
    document.querySelector("#global-search").onsubmit=e=>{e.preventDefault();if(location.hash==="#search")render();else location.hash="#search";};
    const compact=document.querySelector("#compact");
    const sync=()=>{document.body.classList.toggle("compact",Boolean(ui.compact));compact.setAttribute("aria-pressed",String(Boolean(ui.compact)));};
    compact.onclick=()=>{ui.compact=!ui.compact;persistUI();sync();};sync();
    window.addEventListener("hashchange",render);
}

// ---- Stat weights in gear comparison -------------------------------------
// Weights come from the Simulation page (per character and spec, reference stat = 1).
// A spec is selected explicitly. Recency never changes a character's comparison role.
// An item's worth is the sum of weight × stat over its base stats, random suffix and enchant.
function weightsKey() {
    const p = profile();
    if (p.gearSpec && !["cat","bear"].includes(p.gearSpec)) return p.gearSpec;
    return current()?.classFile === "DRUID" ? p.role : undefined;
}
// The build a character plays: chosen on Equipment, else read from its talents. See gear-model.js.
function currentGuide(row = current(), p = row === current() ? profile() : state.profiles[identity(row)]) {
    return row ? gearModel.guideFor(row, p, workingAssets.get("guides"), workingAssets.get("talentTrees")) : null;
}
const GUIDE_SOURCE = {chosen:"your choice", talents:"from your talents", plan:"from your saved talent plan", default:"no talents spent yet"};
// The weights the player measured on the Simulation page for this very character, at level 60.
function activeWeights(spec = weightsKey()) {
    const row = current(), entry = profile().statWeights?.[spec], scope = entry?.scope;
    if (!scope || !row || !scope.job || spec !== weightsKey() || scope.spec !== spec ||
        scope.character !== row.id || scope.classFile !== row.classFile ||
        scope.level !== 60 || row.level !== scope.level || !Object.keys(entry.w ?? {}).length) return null;
    return entry;
}
// What gear is ranked with: the player's own weights, or the build's built-in ones. A build picked by hand wins over
// weights measured for another spec.
function gearWeights() {
    const guide = currentGuide(), own = activeWeights();
    if (own && (!guide || guide.source !== "chosen" || guide.spec === own.scope.spec)) {
        const base = guide?.spec === own.scope.spec ? guide : null, w = {...own.w};
        // Weights measured before weapon damage was weighed: borrow it from the same spec's guide.
        for (const k of [40, 41, 42]) if (w[k] == null && base?.w[k] != null) w[k] = base.w[k];
        return {...own, w, name:guideName(base) ?? weightsName(), personal:true, guide:base};
    }
    return guide && {w:guide.w, name:guideName(guide), guide};
}
function guideName(guide) {
    return guide ? guide.label + (guide.evidence === "estimate" ? " (estimate)" : "") : null;
}
function weightsName() {
    const key = weightsKey();
    return key ? key.split("-").map(w => w[0].toUpperCase() + w.slice(1)).join(" ") : "Simulated";
}
function itemStats(id, suffixID, enchantID, slot) {
    return gearModel.statsOf(items.get(Number(id))?.raw, slot, {suffix:suffixID ? gearNames?.suffixStats?.[suffixID] : null,
        enchant:enchantID ? gearNames?.enchantStats?.[enchantID] : null});
}
const statScore = (stats, weights) => gearModel.score(stats, weights);
function canScore(id, suffixID) {
    const raw = items.get(Number(id))?.raw, stats = raw?.scalingOptions?.["0"];
    return !!stats && (Object.keys(stats.stats??{}).length>0 || !!suffixID || !!raw.dps) && (!suffixID || !!(gearNames?.suffixStats?.[suffixID] && stats.randPropPoints));
}
function wornScore(worn, weights) {
    if (worn && !canScore(worn.itemID, worn.suffixID)) return null;
    return worn ? statScore(itemStats(worn.itemID, worn.suffixID, worn.enchantID, worn.slot), weights) : 0;
}
// Gain of putting this item on, against the weakest equipped item it would replace (enchant kept off the new item).
function upgradeFor(id, weights, gear, suffixID) {
    if (!gear || !canScore(id,suffixID)) return null;
    const raw = items.get(Number(id)).raw;
    const same = gear.find(e => e.itemID === Number(id) && (e.suffixID || 0) === (suffixID || 0));
    if (same) return {gain:0, replaced:same, same:true};
    if (!canWear(raw,current()) || (raw.reqLvl??0)>current()?.level) return null;
    const best = itemSlotGains(id, raw, gear, weights, suffixID).sort((a,b)=>b.gain-a.gain)[0];
    return best && {...best, replaced:gear.find(e=>e.slot===best.slot)};
}
const canWear = (raw, row) => gearModel.canWear(raw, row);
// Points an item adds in each slot it can go in, against what is worn there now.
function itemSlotGains(id, raw, gear, weights, suffixID, row = current()) {
    if (!canScore(id,suffixID)) return [];
    const out = [], mainHand = gear.find(e => e.slot === 16), offHand = gear.find(e => e.slot === 17);
    for (const slot of gearModel.slotsFor(raw, row)) {
        const current = gear.find(e => e.slot === slot);
        if (current?.itemID === id || !gearModel.suitsBuild(raw, slot, weights.guide)) continue;
        // An off-hand item can't join a two-handed weapon; a two-hander also replaces the off-hand.
        if (slot === 17 && items.get(mainHand?.itemID)?.raw.handType === 4) continue;
        // A unique item already worn can't go in a second slot; a non-unique one (a second ring) can.
        const stays = gear.filter(e => e.slot !== slot && !(e.slot === 17 && slot === 16 && raw.handType === 4));
        if (gearModel.limitReached(raw, stays.map(e => items.get(e.itemID)?.raw))) continue;
        const score = statScore(itemStats(id, suffixID, null, slot), weights);
        const alsoReplaced = slot === 16 && raw.handType === 4 && offHand ? wornScore({...offHand, enchantID: 0}, weights) : 0;
        const previous = wornScore(current && {...current, enchantID: 0}, weights);
        if (previous !== null && alsoReplaced !== null) out.push({slot, gain: score - previous - alsoReplaced});
    }
    return out;
}
// Can this character go and get the item? World drops have no place to go, raids and PvP ranks are for level 60, and a
// dungeon has to be within reach.
function withinReach(card, level) {
    if (card.phase > 1) return false;
    return !sources(card).length || sources(card).some(r => {
        if (["raid","pvp"].includes(r.category)) return level >= 60;
        if (r.category === "drop") return Boolean(r.zone);
        const band = r.category === "dungeon" ? dungeonBand(r.zone) : null;
        return !band || band[0] <= level + 3;
    });
}
// Per slot, the item that would add the most points, that this character can wear now and can go and get.
function slotUpgrades(gear, weights, level, row = current()) {
    const best = new Map(), skip = state.profiles[identity(row)]?.items ?? {};
    for (const card of pack.items) {
        const raw = items.get(card.id)?.raw, req = card.reqLvl ?? raw?.reqLvl;
        if (!raw || (req == null ? level < 60 : req > level) || !canWear(raw, row) ||
            skip[card.id] === "Skip" || !withinReach(card, level)) continue;
        for (const {slot, gain} of itemSlotGains(card.id, raw, gear, weights, null, row))
            if (gain > 0.05 && gain > (best.get(slot)?.gain ?? 0)) best.set(slot, {id: card.id, gain});
    }
    return best;
}
function weightsLabel(weights) {
    if (weights.personal) return `${weights.label ?? "Simulated stat weights"} · ${new Date(weights.at * 1000).toLocaleDateString("en")}`;
    const guide = weights.guide;
    return `Built-in ${guideName(guide)} weights, ${GUIDE_SOURCE[guide.source]}` + (current()?.level < 60 ? " · measured at level 60, so a rough guide while leveling" : "");
}
function pointsText(n) {
    return (n > 0 ? "+" : "") + n.toFixed(1);
}
// The build the pages rank gear for, with a choice for characters that play something else than their talents say.
function guidePicker(parent, after) {
    const row = current(), data = workingAssets.get("guides"), guide = currentGuide();
    if (!guide) return;
    const box = element(parent, "label", "Build", "guide-picker"), input = element(box, "select");
    const auto = gearModel.guideFor(row, {...profile(), guide:undefined}, data, workingAssets.get("talentTrees"));
    element(input, "option", `Automatic · ${auto.label}`).value = "";
    for (const [id, g] of Object.entries(data.guides)) if (g.class === row.classFile) element(input, "option", g.label).value = id;
    input.value = guide.source === "chosen" ? guide.id : "";
    input.onchange = async () => {
        const p = profile();
        if (input.value) p.guide = input.value; else delete p.guide;
        // Cat and Bear are also the Druid's research role.
        if (["cat","bear"].includes(input.value)) { p.role = input.value; delete p.gearSpec; document.querySelector("#role").value = p.role; }
        await save();
        await (after ?? render)();
    };
}
