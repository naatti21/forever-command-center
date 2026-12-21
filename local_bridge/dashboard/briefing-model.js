"use strict";

const briefingModel = (() => {
    const bands = new Map([
        ["Ragefire Chasm or Hall of Thanes",[13,18]], ["Ruins of Lordaeron",[15,22]], ["Wailing Caverns",[15,24]],
        ["The Deadmines",[17,26]], ["Shadowfang Keep",[20,30]], ["Excavation Site: Wetlands",[24,29]],
    ]);
    // The asset alias resolves the native boss criterion in localized clients.
    const aliases = new Map([[4275,"Shadowfang Keep"]]);
    const scope = row => typeof row?.legacy?.hardcore === "boolean" ? `ruleset:${row.legacy.hardcore}` : `character:${row.id}`;
    const time = row => row.legacy?.challengeCapturedAt ?? row.legacy?.capturedAt ?? 0;
    const matched = criterion => findDungeon(criterion)?.name ?? criterion.name;
    const valid = n => typeof n === "number" && Number.isFinite(n) && n >= 0;
    const goalMarks = new Set(["Target","In progress"]);
    const unique = values => [...new Set(values)];
    // Without the shared catalog (research/legacy-dungeons.json) only the built-in bands are known.
    let findDungeon = criterion => {
        const name = aliases.get(criterion.assetID) ?? criterion.name;
        if (bands.has(name)) return {name, low:bands.get(name)[0], high:bands.get(name)[1]};
    };
    let dungeonList = () => [...bands.keys()].map(name => ({name, aliases:[]}));
    function useDungeonCatalog(catalog) {
        if (typeof catalog?.find !== "function") return;
        findDungeon = criterion => catalog.find(criterion);
        dungeonList = () => catalog.rows.map(row => ({name:row.name, aliases:row.aliases ?? []}));
    }
    // Dungeons the Briefing can suggest, by canonical name; evidence is keyed by these names.
    const dungeons = () => dungeonList();

    function wellRestedRank(row) {
        const allocations = row.legacy?.allocations;
        if (!Array.isArray(allocations)) return undefined;
        const observed = allocations.find(rank => rank.spellID === 1225478 || rank.name === "Well Rested");
        if (observed) return observed.rank;
        // A purchased but unidentified Adventure node might be Well Rested.
        if (allocations.some(rank => rank.tree === "Adventure" && typeof rank.name !== "string")) return undefined;
        return 0;
    }

    function challenges(rows, selected) {
        if (!selected) return {rows:[], observedAt:null};
        const imports = rows.filter(row => scope(row) === scope(selected) && Array.isArray(row.legacy?.challenges))
            .sort((a,b) => time(b)-time(a));
        const groups = new Map(), criteria = new Map();
        for (const row of imports) for (const entry of row.legacy.challenges) {
            const key = [62031,64016].includes(entry.id) ? "novice-spelunker" : String(entry.id);
            if (!groups.has(key)) groups.set(key,{...entry,key,criteria:[],observedAt:time(row)});
            const group = groups.get(key);
            if (entry.complete === true) group.complete = true;
            for (const criterion of entry.criteria ?? []) {
                const name = matched(criterion);
                const id = findDungeon(criterion) ? name : criterion.id ? `id:${criterion.id}` : criterion.assetID ? `asset:${criterion.assetID}` : name ?? `index:${criterion.index}`;
                const index = `${key}/${id}`;
                if (!criteria.has(index)) {
                    const copy = {...criterion,name,key:index,observedAt:time(row)};
                    criteria.set(index,copy);
                    group.criteria.push(copy);
                } else if (criterion.complete === true) criteria.get(index).complete = true;
            }
        }
        return {rows:[...groups.values()],observedAt:imports.length ? time(imports[0]) : null};
    }

    // Planning bands for the selected character, not instance entry requirements.
    function phoneRuns(rows, selected) {
        const now = [], next = [];
        if (!Number.isInteger(selected?.level) || selected.level < 1) return {now,next};
        const party = [selected, ...rows.filter(row => row !== selected &&
            typeof selected.legacy?.hardcore === "boolean" && scope(row) === scope(selected))];
        const missing = new Set();
        for (const group of challenges(party,selected).rows) {
            if (group.complete === true) continue;
            for (const criterion of group.criteria) {
                if (criterion.complete === false) missing.add(matched(criterion));
            }
        }
        for (const entry of dungeons()) {
            const {name,low,high} = findDungeon(entry) ?? {};
            if (!Number.isInteger(low) || !Number.isInteger(high) || low < 1 || high < low || high < selected.level) continue;
            const characters = party.filter(row => Number.isInteger(row.level) && low <= row.level && row.level <= high);
            const list = selected.level < low ? next : now;
            list.push({name,low,high,characters,missing:missing.has(name)});
        }
        now.sort((a,b) => b.missing-a.missing || a.high-b.high);
        next.sort((a,b) => a.low-b.low || b.missing-a.missing);
        return {now,next};
    }

    function dungeonOptions(rows, profiles = () => ({}), itemLookup = () => undefined, evidenceFor = () => ({})) {
        return rows.flatMap(row => challenges(rows,row).rows.flatMap(group => {
            if (group.complete === true) return [];
            return group.criteria.flatMap(criterion => {
                const dungeon = criterion.complete === false ? findDungeon(criterion) : undefined;
                const band = dungeon && [dungeon.low, dungeon.high];
                if (!band || !Number.isInteger(row.level) || row.level < band[0] || row.level > band[1]) return [];
                const char = profiles(row), timing = evidenceFor(row), itemGoals = [];
                for (const [id,mark] of Object.entries(char.items ?? {})) {
                    const card = itemLookup(Number(id));
                    if (goalMarks.has(mark) && card && (card.requiredLevel == null || card.requiredLevel <= row.level)
                        && card.routes.some(route => route.zone === criterion.name || route.zone === dungeon.name)) itemGoals.push(card.name);
                }
                const questIDs = new Set((row.quests ?? []).filter(quest => quest.ready).map(quest => quest.id));
                const readyQuests = (timing.dungeons?.[dungeon.name]?.quests ?? []).filter(q => questIDs.has(q.id)).map(q => q.name);
                const run = timing.dungeons?.[dungeon.name];
                if (run?.access === "unavailable") return [];
                return [{kind:"dungeon",title:dungeon.name,character:row,band,
                    criterion:`${scope(row)}/${criterion.key}`,observedAt:criterion.observedAt,
                    goals:[`Missing ${group.name} criterion`,...unique(itemGoals).map(name=>`Loot target: ${name}`),...unique(readyQuests).map(name=>`Quest ready: ${name}`)],
                    duration:run?.minutes, unknown:[...(run?.access==="confirmed"?[]:["Instance entry and group availability"]),
                        ...(run?.includesQueue?[]:["Queue and travel time"]), ...(itemGoals.length?["Drop chance"]:[]),
                        ...(!readyQuests.length?["Relevant ready quests not verified"]:[])]}];
            });
        }));
    }

    function range(x) { return Array.isArray(x) && x.length === 2 && x.every(valid) && x[0] <= x[1] ? x : undefined; }
    function budgetFit(candidate, minutes) {
        const duration = range(candidate.duration);
        if (!duration) return "Duration unknown";
        if (duration[0] > minutes) return "Does not fit";
        if (duration[1] > minutes) return "May fit";
        return candidate.unknown.includes("Queue and travel time") ? "Run fits before queue and travel" : "Fits measured range";
    }

    function next(rows, {profiles,itemLookup,evidence,rested} = {}, minutes) {
        const getEvidence = evidence ?? (()=>({}));
        const candidates = dungeonOptions(rows,profiles,itemLookup,getEvidence);
        for (const row of rows) {
            const input = getEvidence(row), estimate = rested?.(row);
            const measured = estimate?.measuredOnly === true && valid(row.restedXP);
            const pool = measured ? row.restedXP : estimate?.xp;
            if (row.level < 60 && valid(pool) && pool > 0) {
                const rate = range(input.killXPPerHour);
                const used = measured ? undefined : rate?.map(n => Math.min(pool,n*minutes/60));
                candidates.push({kind:"rested",title:"Use the rested pool",character:row,duration:used?[minutes,minutes]:undefined,
                    goals:[measured ? `Last measured rested pool: ${pool} XP` :
                        used ? `Estimated bonus kill XP: ${Math.floor(used[0])}–${Math.floor(used[1])}` : "A rested pool is available"],
                    unknown:measured ? ["Current rested pool and Well Rested rank"] : estimate?.fromEmpty ? ["Starting rested pool unreported · estimated growth only"] :
                        used ? ["Travel time and next level's XP requirement"] : ["Kill XP rate and how much of the pool will be used"]});
            }
            const craft = input.crafting;
            if (craft?.label && craft.complete === false && row.professions?.some(p=>p.name===craft.profession && p.rank<craft.skill && craft.skill<=p.maxRank))
                candidates.push({kind:"crafting",title:craft.label,character:row,duration:craft.minutes,
                    goals:[`Skill target: ${craft.skill} ${craft.profession}`], unknown:craft.materialsKnown?[]:["Attempts or material availability"]});
            const rep = input.reputation;
            if (rep?.label && rep.complete === false && valid(rep.remaining) && rep.remaining>0)
                candidates.push({kind:"reputation",title:rep.label,character:row,duration:rep.minutes,
                    goals:[`${rep.remaining} reputation remaining`], unknown:[...(range(rep.minutes)?[]:["Payout or route time"])]});
        }
        const reliability = {"Fits measured range":0,"Run fits before queue and travel":1,"May fit":2,"Duration unknown":3};
        const options = candidates.map(option=>({...option,fit:budgetFit(option,minutes)})).filter(x=>x.fit!=="Does not fit");
        options.sort((a,b)=>reliability[a.fit]-reliability[b.fit]||b.goals.length-a.goals.length||
            Number(b.kind==="dungeon")-Number(a.kind==="dungeon")||a.character.name.localeCompare(b.character.name));
        const primary = options[0];
        const alternative = options.slice(1).find(x=>!primary?.criterion || x.criterion!==primary.criterion) ?? options[1];
        return {primary,alternative,candidates:options};
    }
    return {bands, challenges, dungeonOptions, phoneRuns, next, wellRestedRank, useDungeonCatalog, dungeons};
})();

if (typeof module !== "undefined") module.exports = briefingModel;
