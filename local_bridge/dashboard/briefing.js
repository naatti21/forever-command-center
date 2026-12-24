"use strict";

const briefingProfile = row => state.profiles[identity(row)] ?? {items:{},role:"cat"};
const opportunityCache = new Map(), questsByDungeon = new Map();
let expandedBriefCharacter;
function initializeBriefing() {
    for (const item of catalogue.items) for (const route of item.routes) {
        const quest=route.source?.quest;
        if(!route.zone_name || !quest?.id || !quest.name) continue;
        if (!questsByDungeon.has(route.zone_name)) questsByDungeon.set(route.zone_name,new Map());
        questsByDungeon.get(route.zone_name).set(quest.id,{id:quest.id,name:quest.name});
    }
}
function opportunity(id) {
    if (opportunityCache.has(id)) return opportunityCache.get(id);
    const raw=items.get(id), card=packItems().get(id);
    if(!raw&&!card) return undefined;
    const result={name:card?.name??raw.name, requiredLevel:card?.reqLvl??raw?.raw.reqLvl,
        routes:[...(card?.routes??[]),...(raw?.routes??[]).map(r=>({zone:r.zone_name,name:r.npc_name??r.source?.quest?.name}))]};
    opportunityCache.set(id,result);
    return result;
}
function briefEvidence(row) {
    const shared=briefingProfile(row).comparison??{}, dungeons={};
    for (const {name,aliases} of briefingModel.dungeons()) {
        const known=shared.dungeons?.[name];
        const quests=new Map([name,...aliases].flatMap(zone=>[...(questsByDungeon.get(zone)?.entries()??[])]));
        dungeons[name]={...known,quests:[...quests.values()]};
    }
    const crafting=shared.crafting??knownCraftingMilestone(row);
    return {...shared,dungeons,crafting};
}
function briefRest(row, now) {
    const at = now ?? Date.now() / 1000;
    if (row.level>=60) return {reason:"Maximum level"};
    // Well Rested ranks differ between characters (some have rank 2, others none), so only this
    // character's own observed rank counts. Without one, estimate without the perk: a lower bound.
    let rank = briefingModel.wellRestedRank(row), assumed = false;
    if (rank == null) { rank = 0; assumed = true; }
    const multiplier = 1+0.04*rank;
    // Settings since 0.16.2 (ui.restedBase) hold the base rate and cap, which Well Rested scales.
    // Values saved before that (ui.rested) were final numbers and keep applying as entered.
    const legacy=ui.rested??{}, base=ui.restedBase??{};
    const estimate = restedEstimate(row,at,{inn:legacy.inn??(base.inn??0.05/8)*multiplier,
        cap:legacy.cap??(base.cap??1.5)*multiplier,outdoors:base.outdoors??legacy.outdoors});
    // An unobserved rank only matters while the pool grows; the estimate is then a lower bound.
    if (assumed && !estimate.reason && estimate.growing) estimate.assumed = true;
    // Without an observed rank the real cap may be higher than the one used here.
    if (assumed && !estimate.reason) estimate.rankAssumed = true;
    // The Legacy rank in the estimate (rate and cap +4% per rank), so the UI can say what it counted.
    if (!estimate.reason) estimate.wellRested = assumed ? null : rank;
    return estimate;
}
function knownCraftingMilestone(row) {
    const craftingNames=new Set(["Alchemy","Blacksmithing","Enchanting","Engineering","Leatherworking","Tailoring"]);
    const ledger=briefingModel.challenges(snapshots,row).rows;
    for (const p of row.professions??[]) {
        if (!craftingNames.has(p.name)) continue;
        const skill=[150,225,300].find(n=>p.rank<n&&p.maxRank>=n);
        if (!skill) continue;
        if (craftingMilestoneOpen(row,p.name,skill,ledger)) return {label:`Reach ${skill} ${p.name}`,profession:p.name,skill,complete:false};
    }
}
// True when the shared Legacy ledger reports this profession's skill milestone as not yet done.
function craftingMilestoneOpen(row, profession, skill, ledger=briefingModel.challenges(snapshots,row).rows) {
    // The game names them "Journeyman Alchemist"; the skill itself may stand in a criterion instead.
    const title=legacyModel.craftTitle(workingAssets.get("legacyRoute"),profession,skill)?.toLowerCase();
    if (title && ledger.some(group=>group.complete===false && group.name?.trim().toLowerCase()===title)) return true;
    return ledger.flatMap(group=>group.complete===true?[]:[{...group},...group.criteria])
        .some(c=>c.complete===false && c.name?.toLowerCase().includes(profession.toLowerCase()) && new RegExp(`\\b${skill}\\b`).test(c.name));
}

const classPatch = {
    DRUID:"Demoralizing Roar now tags targets to the Druid.",
    MAGE:"Arcane Concentration’s proc chance is split across the cast and each Arcane Missiles bolt.",
    SHAMAN:"Windfury Totem now triggers from eligible melee abilities and grants Rage correctly.",
    PRIEST:"The Quick and the Dead now makes Divine Spirit free as intended.",
    WARLOCK:"Siphon Life rank 1 is blocked while interrupted.",
    WARRIOR:"Berserker Rage now correctly removes Sap.",
};
const classPatchSource="https://us.forums.blizzard.com/en/wow/t/wow-forever-hotfixes-december-3-2026/2403040";

function renderRecommendation(parent, label, option) {
    if (!option) return;
    const card=element(parent,"article","","brief-recommendation");
    element(card,"h4",label+" · "+option.character.name);
    element(card,"strong",option.title);
    if(option.band) element(card,"p",`Suggested levels ${option.band.join("–")} · Entry requirements separate`);
    element(card,"p",option.fit+(option.duration?` · ${option.duration.join("–")} min`:""));
    const goals=element(card,"ul");
    for (const goal of option.goals) element(goals,"li",goal);
    if(option.unknown.length) element(card,"p","Unknown: "+option.unknown.join(" · "),"muted");
}

function nextComparison(parent) {
    const part=element(parent,"section");
    element(part,"h3","What’s worth doing next?");
    const ranges=element(part,"div","","controls"), output=element(part,"div","","cards");
    const renderRange = minutes=>{
        output.replaceChildren();
        for(const button of ranges.children) button.setAttribute("aria-pressed",String(Number(button.dataset.minutes)===minutes));
        const plan=briefingModel.next(snapshots,{profiles:briefingProfile,itemLookup:opportunity,evidence:briefEvidence,
            rested:briefRest},minutes);
        if(!plan.primary){element(output,"p","No supported activity matches this window yet.");return;}
        renderRecommendation(output,"Top option",plan.primary);
        renderRecommendation(output,"Alternative",plan.alternative);
        if(plan.primary.criterion && plan.primary.criterion===plan.alternative?.criterion)
            element(output,"p","Both characters can pursue the same account criterion. Credit is shared.","muted");
    };
    for(const minutes of [20,40,60]) {
        const button=action(ranges,`${minutes} min`,()=>{ui.briefMinutes=minutes;persistUI();renderRange(minutes);});
        button.dataset.minutes=minutes;
    }
    renderRange([20,40,60].includes(ui.briefMinutes)?ui.briefMinutes:40);
}

function briefingFacts(header,row,rested) {
    if(row.raceName) element(header,"p",row.raceName,"muted");
    element(header,"small",`Observed ${observation(row)}`);
    const xp=valid(row.xp)&&valid(row.xpMax)&&row.xpMax>0&&row.xp<row.xpMax;
    if(xp){element(header,"p",`${number(row.xp)} / ${number(row.xpMax)} XP · ${Math.floor(row.xp/row.xpMax*100)}% to next level`);progress(header,"Level progress",row.xp,row.xpMax);}
    else if(row.level<60) element(header,"p","Level progress unknown.","muted");
    const measured=row.restedXP??row.lastKnownRestedXP;
    if(valid(measured)) element(header,"p",`Measured rested XP: ${number(measured)} · ${shownTime(row.restedXP==null?row.lastKnownRestedXPAt:row.capturedAt)}`);
    if(!rested.reason) {
        const where=rested.resting===true?"Last seen in a rest area":rested.resting===false?"Last seen outside a rest area":"Rest area not observed";
        const growth=rested.capRaised?"above the modeled cap, so the game's real cap is higher":rested.growing?`growing, full in ${altsModel.durationText(rested.hours)} (${fullTime(rested)})`:rested.hours===0||rested.fullness>=1?"full":
            rested.resting===false?"not growing; log out in an inn, a city or a sleeping bag to earn more":"not counted as growing";
        element(header,"p",`Estimate · ${restLabel(rested)} · ${capText(rested)} · ${where} · ${growth}`+(rested.rankAssumed?" · Well Rested rank not yet observed":""));
        if (rested.fromEmpty) element(header,"small","Starting pool not reported. Only modeled gains since the last observation are counted.");
        progress(header,"Estimated rested pool",rested.fullness,1);
        header.lastElementChild.classList.add("rest-meter");
    } else if(row.level<60) element(header,"p",`Rested estimate unavailable · ${rested.reason}.`,"muted");
}

function briefingProfessions(parent,row) {
    const professions=row.professions??row.lastKnownProfessions;
    if(!professions?.length) {element(parent,"p","Profession skills unavailable");return;}
    if(!row.professions) element(parent,"small","Previously observed "+shownTime(row.lastKnownProfessionsAt));
    for (const profession of professions) {
        const line=element(parent,"div","","brief-profession");
        element(line,"span",profession.name+(profession.rank===profession.maxRank&&profession.maxRank<300?" · Check trainer":""));
        element(line,"strong",`${profession.rank} / ${profession.maxRank}`);
    }
}

function briefingNotes(parent,row,dungeon) {
    if(dungeon) element(parent,"p",`${dungeon.title} · missing account criterion · suggested levels ${dungeon.band.join("–")}. Check entry separately.`);
    const milestone=knownCraftingMilestone(row);
    if (milestone) element(parent,"p",`${milestone.label} · missing account milestone`);
    const picks=Object.entries(briefingProfile(row).items??{}).filter(([,state])=>state==="Target"||state==="In progress");
    if(picks.length) {
        element(parent,"h4","Gear targets");
        for(const [id] of picks.slice(0,4)) {
            linkTo(element(parent,"p"),opportunity(Number(id))?.name??itemTitle(id),"items/"+id);
            const card=packItems().get(Number(id));
            if(card?.reagents) element(parent,"small",Object.entries(card.reagents).map(([name,n])=>`${n} × ${name}`).join(" · "));
        }
    }
    const equipped = new Set((row.equipment??[]).map(item=>item.itemID));
    const prefs=briefingProfile(row), leveling=row.classFile==="DRUID"&&row.level<60;
    const available=leveling&&row.equipment ? pack.items.find(i=>i.leveling!=null&&i.leveling<=row.level&&i.leveling>=row.level-4
        && !equipped.has(i.id) && !["Owned","Skip"].includes(prefs.items?.[i.id]) && i.routes.length) : null;
    if(available) linkTo(element(parent,"p","Leveling research · "),available.name,"items/"+available.id);
    if(classPatch[row.classFile]) {
        const patch=element(parent,"p",classPatch[row.classFile]+" ");
        element(patch,"a","Hotfix source").href=classPatchSource;
    }
    if(!parent.querySelector("p")) element(parent,"p","No current character observations to highlight.");
}

// "Up next": three game-like cards that answer what to do now, each with one action.
function briefingNext(parent,row,runs) {
    const strip=element(parent,"section","","brief-next");
    strip.setAttribute("aria-label","Up next");
    const card=(kicker,title,cls)=>{const c=element(strip,"article","","brief-next-card "+(cls??""));element(c,"span",kicker,"brief-kicker");if(title)element(c,"h3",title);return c;};
    const pick=async key=>{picker.value=key;await chooseCharacter();};
    // 1. Which character to play: the leveling character with the fullest rested pool.
    const below=snapshots.filter(e=>e.level<60).map(e=>({e,r:briefRest(e)}));
    const leveling=below.filter(x=>!x.r.reason).sort((a,b)=>b.r.fullness-a.r.fullness);
    const play=leveling[0];
    if(play&&play.r.fullness>0) {
        const c=card("Play next","");
        const h=element(c,"h3",play.e.name,"class-"+String(play.e.classFile??"").toLowerCase());
        element(c,"p",`Level ${play.e.level} ${play.e.className??altsModel.CLASS_NAMES[play.e.classFile]??play.e.classFile??""} · ${restLabel(play.r)}`);
        element(c,"small",play.r.growing?`Highest rested of your characters · full in ${altsModel.durationText(play.r.hours)}`:"Highest rested of your characters.","fine-print");
        if(identity(play.e)!==identity(row)) action(c,"Select "+play.e.firstName,()=>pick(identity(play.e))).className="secondary";
        h.title="Rested pool estimate";
    } else {
        const c=card("Play next",below.length>leveling.length?"Rested data incomplete":below.length?"No rested bonus waiting":"Level cap");
        if(!below.length) element(c,"p","Every character is at the level cap.","fine-print");
        else if(leveling.length) element(c,"p","Park leveling characters in an inn or city to build rested XP.","fine-print");
        else element(c,"p","Rested XP can't be estimated yet. Log in with a leveling character and click Sync in the FCC window.","fine-print");
    }
    // 2. Gear for the selected character: best researched upgrade with their stat weights.
    const gear=row.equipment??row.lastKnownEquipment, weights=gearWeights();
    if(weights&&gear) {
        const ups=[...slotUpgrades(gear,weights,row.level,row).values()].sort((a,b)=>b.gain-a.gain);
        const c=card("Gear · "+row.firstName, ups.length?`${ups.length} slot${ups.length>1?"s":""} can improve`:"No upgrade within reach");
        if(ups.length) {
            const line=element(c,"p","","brief-next-item");
            itemChip(line,ups[0].id);
            element(line,"strong",pointsText(ups[0].gain),"gain");
            element(c,"small",[weights.name,sourceText(packItems().get(ups[0].id))].filter(Boolean).join(" · "),"muted");
            linkTo(c,"Open Equipment","equipment").className="source-link";
        } else element(c,"p","Nothing better for "+weights.name+" at this level.","fine-print");
    } else {
        const c=card("Gear · "+row.firstName,"Rate your gear");
        element(c,"p",gear?"Apply weights for this character and spec to compare slots.":"Log in with this character so the addon can read its gear.","fine-print");
        if(gear) linkTo(c,"Simulation → Stat weights","simulation").className="source-link";
    }
    // One account criterion can be done by any of the listed characters.
    const groups=new Map();
    for(const run of runs) {
        if(!groups.has(run.criterion)) groups.set(run.criterion,[]);
        groups.get(run.criterion).push(run);
    }
    function showRun(c,options) {
        const run=options[0];
        const mode=run.character.legacy?.hardcore;
        element(c,"h3",run.title);
        element(c,"small",run.goals[0]+" · levels "+run.band.join("–")+
            (mode===true?" · Hardcore":mode===false?"":" · unconfirmed ruleset"),"fine-print");
        for(const option of options) {
            const toon=option.character;
            const who=element(c,"p","");
            const label=toon.name+" L"+toon.level;
            if(identity(toon)===identity(row)) linkTo(who,label+" · Legacy","legacy").className="source-link";
            else action(who,label+" · Legacy",async()=>{
                await pick(identity(toon));
                location.hash="#legacy";
            }).className="secondary";
            const left=option.band[1]-toon.level;
            if(left<=2) who.append(left===0?" · Last suggested level":" · "+left+" more level"+(left===1?"":"s")+" in range");
            if(option.goals.length>1) element(who,"small",option.goals.slice(1).join(" · "),"fine-print");
        }
    }
    if(groups.size) {
        const c=card("Legacy dungeon","","brief-run");
        const [first,...others]=groups.values();
        showRun(c,first);
        if(others.length) {
            const more=element(c,"details");
            element(more,"summary","More Legacy objectives ("+others.length+")");
            for(const options of others) showRun(more,options);
        }
    } else {
        const c=card("Legacy dungeon","No confirmed match");
        linkTo(c,"Legacy challenges","legacy").className="source-link";
    }
}
function characterBriefing(target) {
    const drive=driveBackup.briefing();
    if (drive && target!=="pc") return phoneBriefing(drive);
    const row=current();
    if(!row){element(view,"p","No character data yet. In WoW, open FCC and click Sync. Keep the PC bridge running.");return;}
    const grid=element(view,"div","","brief-grid");
    const roster=element(grid,"article","","brief-roster");
    element(roster,"h3","Characters · "+snapshots.length);
    const ordered=[...snapshots].sort((a,b)=>Number(b.name===preferredMain)-Number(a.name===preferredMain)||a.name.localeCompare(b.name));
    const rests=new Map(ordered.map(entry=>[entry.id,briefRest(entry)]));
    const runs=briefingModel.dungeonOptions(snapshots,briefingProfile,opportunity,briefEvidence)
        .sort((a,b)=>Number(b.character.id===row.id)-Number(a.character.id===row.id) ||
            b.goals.length-a.goals.length || (a.band[1]-a.character.level)-(b.band[1]-b.character.level));
    const dungeon=runs.find(option=>option.character.id===row.id);
    for(const entry of ordered) {
        const key=identity(entry), active=key===identity(row), rested=rests.get(entry.id);
        const details=element(roster,"details","","brief-row");
        details.open=active&&expandedBriefCharacter===key;
        if(active) details.setAttribute("data-selected","");
        const summary=element(details,"summary");
        summary.dataset.character=key;
        const title=element(summary,"span");
        element(title,"strong",entry.name,"class-"+String(entry.classFile??"").toLowerCase());
        const xp=valid(entry.xp)&&valid(entry.xpMax)&&entry.xpMax>0&&entry.xp<entry.xpMax
            ? ` · ${Math.floor(entry.xp/entry.xpMax*100)}% XP` : "";
        element(title,"small",`Level ${entry.level} · ${entry.className??altsModel.CLASS_NAMES[entry.classFile]??entry.classFile??"Unknown class"}${xp}`);
        const status=element(summary,"span","","brief-status");
        element(status,"span",entry.level>=60?"Max level":restLabel(rested),"brief-rest-label");
        if (valid(entry.capturedAt) && entry.capturedAt > 0 && entry.capturedAt <= Date.now()/1000)
            element(status,"small",agoText(entry.capturedAt));
        summary.onclick=async event=>{
            if(active) {
                if(!matchMedia("(max-width:850px)").matches) event.preventDefault();
                else expandedBriefCharacter=details.open?undefined:key;
                return;
            }
            event.preventDefault();
            if(matchMedia("(max-width:850px)").matches) expandedBriefCharacter=key;
            picker.value=key;
            await chooseCharacter();
            Array.from(view.querySelectorAll(".brief-row summary")).find(node=>node.dataset.character===key)?.focus({preventScroll:true});
        };
        if(active) {
            const facts=element(details,"div","","brief-mobile-details brief-facts");
            briefingFacts(facts,entry,rested);
            element(facts,"h4","Professions");briefingProfessions(facts,entry);
            element(facts,"h4","Notable observations");briefingNotes(facts,entry,dungeon);
        }
    }
    briefingNext(grid,row,runs);
    const facts=element(grid,"article","","brief-desktop-details");
    const heading=element(facts,"h3");
    element(heading,"span",row.level,"level-tag");
    heading.append(row.name);
    briefingFacts(element(facts,"div","","brief-facts"),row,rests.get(row.id));
    const notes=element(grid,"article","","brief-desktop-details");
    element(notes,"h3","Notable observations");briefingNotes(notes,row,dungeon);
    const professions=element(grid,"article","","brief-desktop-details");
    element(professions,"h3","Professions");briefingProfessions(professions,row);
    const legacy=briefingModel.challenges(snapshots,row);
    const milestones=element(grid,"article","","brief-wide");
    element(milestones,"h3","Legacy milestones");
    const list=element(milestones,"div","","brief-legacy");
    const criteria=legacy.rows.find(group=>group.complete!==true && group.criteria.some(c=>c.complete===false))
        ?? legacy.rows.find(group=>group.criteria.length);
    const highlights=criteria?.criteria.filter(entry=>entry.complete!==true).slice(0,2)??[];
    const complete=criteria?.criteria.find(entry=>entry.complete===true);
    if(complete) highlights.push(complete);
    for(const entry of highlights) {
        const line=element(list,"div");
        const state=criteria.complete===true?"Complete":legacyStatus(entry.complete);
        element(line,"span",entry.name??`Criterion ${entry.index}`);
        element(line,"strong",state,"result-"+state.toLowerCase());
    }
    if(!highlights.length) element(list,"p",criteria?legacyStatus(criteria.complete):"Dungeon milestones unknown");
    linkTo(milestones,legacy.observedAt?"Account details · observed "+shownTime(legacy.observedAt):"Account details · import unknown","legacy");
    const comparison=element(grid,"details","","brief-wide");
    element(comparison,"summary","Compare activities");
    nextComparison(comparison);
}

function comparisonSettings(parent,row) {
    if(!row) return;
    const box=element(parent,"details"); element(box,"summary","Optional measured comparison inputs · "+row.name);
    const saved=briefingProfile(row).comparison??{};
    const field=(label,value,type="text")=>{
        const input=element(element(box,"label",label),"input");input.type=type;input.value=value??"";
        if(type==="number"){input.min="1";input.max="10000000";}
        else input.maxLength=100;
        return input;
    };
    const parseRange=(input)=>{
        const text=input.value.trim();if(!text) return undefined;
        if(!/^\d{1,8}(?:\s*[-–]\s*\d{1,8})?$/.test(text)) throw Error("Enter a whole number or a range such as 20–35.");
        const [low,high=low]=text.split(/\s*[-–]\s*/).map(Number);
        if(low>high||high>10000000) throw Error("The range must be ordered and within bounds.");
        return [low,high];
    };
    const xp=field("Observed kill XP per hour or range",saved.killXPPerHour?.join("–"));
    const dungeon=select(box,"Dungeon for observed timing",briefingModel.dungeons().map(({name})=>[name,name]),fillDungeon);
    const run=field("Run minutes or range");
    const route=select(box,"Entry and queue evidence",[["unknown","Entry and queue unknown"],["entry","Entry confirmed; queue/travel excluded"],
        ["all","Entry confirmed; queue/travel included"],["unavailable","Unavailable"]],()=>{});
    function fillDungeon(name){
        const data=saved.dungeons?.[name];run.value=data?.minutes?.join("–")??"";
        route.value=data?.access==="confirmed"?(data.includesQueue?"all":"entry"):(data?.access??"unknown");
    }
    dungeon.value=Object.keys(saved.dungeons??{})[0]??dungeon.value;fillDungeon(dungeon.value);
    const skill=field("Observed crafting target skill",saved.crafting?.skill,"number");
    const profession=select(box,"Crafting profession",[["","No manual comparison"],...(row.professions??[]).map(p=>[p.name,p.name])],()=>{});
    profession.value=saved.crafting?.profession??"";
    const craftTime=field("Estimated crafting minutes or range",saved.crafting?.minutes?.join("–"));
    const rep=field("Reputation target",saved.reputation?.label);
    const remaining=field("Reputation remaining",saved.reputation?.remaining,"number");
    const repTime=field("Measured or estimated minutes to reputation target",saved.reputation?.minutes?.join("–"));
    action(box,"Save comparison inputs",async()=>{
        const comparison={...saved,dungeons:{...saved.dungeons}}; const kills=parseRange(xp);const duration=parseRange(run);
        if(kills) comparison.killXPPerHour=kills;else delete comparison.killXPPerHour;
        if(duration||route.value!=="unknown") comparison.dungeons[dungeon.value]={...(duration?{minutes:duration}:{}),
            ...(route.value==="unavailable"?{access:"unavailable"}:route.value!=="unknown"?{access:"confirmed",includesQueue:route.value==="all"}:{})};
        else delete comparison.dungeons[dungeon.value];
        if(profession.value&&Number.isSafeInteger(skill.valueAsNumber)&&skill.valueAsNumber>0&&skill.valueAsNumber<=1000) {
            const minutes=parseRange(craftTime); comparison.crafting={label:`Reach ${skill.value} ${profession.value}`,profession:profession.value,
                skill:skill.valueAsNumber,complete:false,...(minutes?{minutes}:{})};
        } else delete comparison.crafting;
        if(rep.value.trim()&&Number.isSafeInteger(remaining.valueAsNumber)&&remaining.valueAsNumber>0&&remaining.valueAsNumber<=10000000) {
            const minutes=parseRange(repTime);comparison.reputation={label:rep.value.trim(),remaining:remaining.valueAsNumber,complete:false,...(minutes?{minutes}:{})};
        } else delete comparison.reputation;
        profile().comparison=comparison;await save();element(box,"p","Comparison inputs saved.");
    });
}

// A read-only projection. Never substitute compact Drive rows for PC profiles or sim inputs.
function phoneObservations(local, copy) {
    const rows = new Map(local.map(r=>[r.id,{...r,source:"PC"}]));
    for (const remote of copy?.data.characters ?? []) {
        const pc=rows.get(remote.id);
        const fresh=!pc || remote.capturedAt>(pc.capturedAt??0) ||
            (remote.capturedAt===pc.capturedAt && !pc.xpMax && remote.xpMax && remote.level===pc.level);
        const row=fresh ? {...remote,realm:pc?.realm,source:"Drive"} : {...pc};
        const a=pc?.legacy, b=remote.legacy;
        if (!row.legacy && (a || b)) row.legacy=a||b;
        if (a && b && typeof a.hardcore==="boolean" && a.hardcore===b.hardcore) {
            row.legacy={...row.legacy};
            for (const [field,stamp] of [["challenges","challengeCapturedAt"],["allocations","allocationCapturedAt"]]) {
                const time=x=>x[stamp]??(x[field]?x.capturedAt:0);
                const latest=time(a)>=time(b)?a:b;
                row.legacy[field]=latest[field];
                row.legacy[stamp]=time(latest);
            }
        }
        else if (a && b) {
            // Different or unknown rulesets cannot share individual Legacy fields.
            row.legacy=b.capturedAt>=a.capturedAt ? b : a;
        }
        rows.set(row.id,row);
    }
    return [...rows.values()];
}
function phoneName(rows,r) {
    return rows.some(x=>x.id!==r.id && x.name===r.name) ? r.name+" · "+(r.realm||r.id) : r.name;
}
let phoneChoice;
const phoneExpanded=new Set();
function phoneBriefing(drive) {
    const rows=phoneObservations(snapshots,drive.copy);
    if (phoneChoice && (!rows.some(x=>x.id===phoneChoice) || snapshots.some(x=>x.id===phoneChoice))) phoneChoice=null;
    const name=r=>phoneName(rows,r);
    const selected=rows.find(x=>x.id===phoneChoice) ?? rows.find(x=>x.id===current()?.id) ?? rows[0];
    const main=element(view,"div","","phone-brief");
    const toolbar=element(main,"div","","phone-source");
    const when=t=>t?agoText(t):"time missing";
    const source=selected?.source==="Drive" && drive.message!=="Drive checked." ? "Saved Drive" :
        selected?.source==="PC" && !anywhere.online() ? "Saved PC" : selected?.source;
    element(toolbar,"span",selected?`${source} · WoW ${when(selected.capturedAt)}`:"No character saved");
    linkTo(toolbar,"Settings","settings");
    const sync=element(main,"div","","phone-source");
    if (drive.copy) element(sync,"span","Drive upload · "+when(drive.copy.uploaded/1000));
    else element(sync,"span",drive.paired?"No Drive copy yet":"Waiting for first PC upload");
    if (drive.paired) {
        const b=element(sync,"button",drive.granted?"Refresh Drive":"Connect Drive","secondary");
        b.onclick=drive.granted?drive.retry:drive.connect;
        b.disabled=drive.message==="Checking Drive…";
    }
    if (drive.message && drive.message!=="Drive checked.") element(main,"p",drive.message,"fine-print");
    if (!selected) return;

    const choose=r=>{
        const pc=snapshots.find(x=>x.id===r.id);
        if (pc) { picker.value=identity(pc); chooseCharacter(); }
        else { phoneChoice=r.id; render(); }
    };
    const now=Date.now()/1000;
    const rest=new Map(rows.map(r=>[r.id,briefRest(r,now)]));
    const pool=r=>rest.get(r.id);
    const label=r=>r.level>=60?"Max level":restLabel(pool(r));
    function eta(r) {
        const t=pool(r);
        if (r.level>=60) return "Level cap";
        if (t.reason) return r.xpMax?t.reason:"XP missing · save in WoW";
        if (t.capRaised) return "Above estimated cap";
        if (t.fullness>=1) return t.rankAssumed?"Estimated cap reached":"Pool full";
        if (!t.growing) return t.resting===false?"Outside rest area":"Rest area unconfirmed";
        return "Full in ~"+altsModel.durationText(t.hours)+(t.rankAssumed?" · base cap":"");
    }
    const ranked=[...rows].sort((a,b)=>(pool(b).fraction??-1)-(pool(a).fraction??-1) || a.name.localeCompare(b.name));
    const best=ranked.find(r=>pool(r).fraction>0);
    const hero=element(main,"article","","phone-hero");
    const switcher=element(hero,"select");
    switcher.setAttribute("aria-label","Briefing character");
    for (const r of ranked) element(switcher,"option",name(r)+" · L"+r.level+" "+(r.classFile??"")).value=r.id;
    switcher.value=selected.id;
    switcher.onchange=()=>choose(rows.find(r=>r.id===switcher.value));
    const estimate=pool(selected);
    element(hero,"strong",label(selected),"phone-number");
    if (!estimate.reason) progress(hero,"Estimated rested pool",estimate.fullness,1);
    element(hero,"span",eta(selected));
    if (selected.level<60 && !estimate.reason) {
        element(hero,"small",Math.floor(estimate.xp).toLocaleString("en")+" XP · "+capText(estimate)+
            (estimate.wellRested?" · Well Rested "+estimate.wellRested:""),"fine-print");
    }
    if (best && best!==selected) {
        const b=element(hero,"button","Most rested · "+name(best)+" · "+label(best),"phone-best");
        b.onclick=()=>choose(best);
    }
    function fold(parent,key,title) {
        const more=element(parent,"details");
        element(more,"summary",title);
        more.open=phoneExpanded.has(key);
        more.ontoggle=()=>{if(more.isConnected) more.open?phoneExpanded.add(key):phoneExpanded.delete(key);};
        return more;
    }
    const runs=briefingModel.phoneRuns(rows,selected);
    const board=element(main,"article","","phone-runs");
    const ledger=briefingModel.challenges(rows,selected);
    function group(title,options,key) {
        element(board,"h3",title);
        if (!options.length) {element(board,"p","No suggested level bands.","fine-print");return;}
        let parent=board;
        options.forEach((run,i)=>{
            if (i===2) parent=fold(board,key,"Show "+(options.length-2)+" more");
            const line=element(parent,"div","","phone-run");
            const head=element(line,"div","","phone-source");
            element(head,"strong",run.name);
            element(head,"span",run.low+"–"+run.high);
            if (run.missing) {
                const names=run.characters.map(name).join(", ");
                element(line,"small","Legacy missing"+(names?" · "+names:""),"phone-goal");
            }
        });
    }
    group("Dungeons now",runs.now,"now");
    if (runs.next.length) group("Coming up",runs.next,"next");
    const other=new Map();
    for (const run of briefingModel.dungeonOptions(rows)) {
        if (run.band[1]>=selected.level || typeof selected.legacy?.hardcore!=="boolean" ||
            selected.legacy.hardcore!==run.character.legacy?.hardcore) continue;
        if (!other.has(run.title)) other.set(run.title,new Set());
        other.get(run.title).add(name(run.character));
    }
    if (other.size) {
        const alts=fold(board,"other","Legacy runs for lower-level alts ("+other.size+")");
        for (const [title,names] of other) element(alts,"p",title+" · "+[...names].join(", "));
    }
    element(board,"small","Suggested levels, not entry requirements. "+
        (ledger.observedAt?"Legacy checked "+when(ledger.observedAt)+".":"No shared Legacy check yet."),"fine-print");
    const roster=element(main,"article","","phone-rest");
    element(roster,"h3","Rested by character");
    for (const r of ranked) {
        const b=element(roster,"button","","phone-row");
        b.setAttribute("aria-pressed",String(r===selected));
        b.onclick=()=>choose(r);
        const left=element(b,"span");
        element(left,"strong",name(r)+" · "+r.level);
        element(left,"small",r.source+" · "+when(r.capturedAt));
        const right=element(b,"span");
        element(right,"strong",label(r));
        element(right,"small",eta(r));
    }
    element(roster,"small","Estimates assume you stayed logged out since the save. Percentages are shares of a level. ≥ marks a lower bound.","fine-print");
    const gear=fold(main,"gear","Equipment ("+(selected.equipment?.length??0)+")");
    for (const e of selected.equipment??[]) element(gear,"p",gearSlots[e.slot-1]+" · "+itemTitle(e.itemID));
    if (!selected.equipment?.length) element(gear,"p","Equipment not recorded.");
    element(main,"small","Other tabs use the PC snapshot.","fine-print");
    linkTo(main,"Full PC briefing","command/pc");
}
