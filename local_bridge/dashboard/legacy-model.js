"use strict";

// Pure Legacy helpers shared by the Legacy page and the Briefing. No DOM, no network.
// Tree rules come from research/legacy-tree.json and dungeon bands from research/legacy-dungeons.json.
const legacyModel = (() => {
    const slug = text => typeof text === "string" ? text.toLowerCase().replace(/[’']/g,"").replace(/[^a-z0-9]+/g,"_").replace(/^_|_$/g,"") : "";
    const dungeonKey = name => typeof name === "string" && name
        ? name.toLowerCase().replace(/[’']/g,"").replace(/[^\p{L}\p{N}]+/gu," ").trim().replace(/^the /,"") : null;
    const count = n => Number.isInteger(n) && n >= 0;

    function perkIndex(catalog) {
        const byKey = new Map(), bySpell = new Map();
        for (const tree of catalog?.trees ?? []) for (const perk of tree.perks) {
            const row = {...perk, tree:tree.id};
            byKey.set(perk.key,row);
            if (perk.spellID) bySpell.set(perk.spellID,row);
        }
        return {byKey, bySpell};
    }

    // Maps the addon's committed allocation rows onto catalog perks. Unmatched rows stay visible.
    function matchAllocations(catalog, allocations) {
        const {byKey, bySpell} = perkIndex(catalog), ranks = {}, unknown = [];
        for (const row of Array.isArray(allocations) ? allocations : []) {
            const perk = bySpell.get(row.spellID) ?? byKey.get(slug(row.name));
            if (perk && count(row.rank)) ranks[perk.key] = Math.min(perk.maxRank,(ranks[perk.key] ?? 0)+row.rank);
            else if (count(row.rank) && row.rank > 0) unknown.push(row);
        }
        return {ranks, unknown};
    }

    // Node states: maxed, partial, available (a free point can go here now), open (requirements met,
    // no free point or budget unknown), locked (with the reasons).
    function trees(catalog, allocations, budget) {
        const observed = Array.isArray(allocations);
        const {ranks, unknown} = matchAllocations(catalog, allocations);
        const spent = Object.values(ranks).reduce((a,b)=>a+b,0) + unknown.reduce((a,row)=>a+row.rank,0);
        const knownBudget = count(budget) ? budget : null;
        // Without observed allocations the budget may already be spent, so no point counts as free.
        const free = !observed || knownBudget == null ? null : Math.max(0,knownBudget-spent);
        const result = (catalog?.trees ?? []).map(tree => {
            const treeSpent = tree.perks.reduce((sum,perk)=>sum+(ranks[perk.key] ?? 0),0)
                + unknown.filter(row=>slug(row.tree)===tree.id).reduce((a,row)=>a+row.rank,0);
            const nodes = tree.perks.map(perk => {
                const rank = ranks[perk.key] ?? 0;
                const reasons = [];
                if (treeSpent < perk.gate) reasons.push(`Spend ${perk.gate-treeSpent} more in ${tree.name}`);
                const req = perk.requires && tree.perks.find(p=>p.key===perk.requires.perk);
                if (req && (ranks[req.key] ?? 0) < perk.requires.rank) reasons.push(`Needs ${req.name} ${perk.requires.rank}`);
                const state = rank >= perk.maxRank ? "maxed" : reasons.length ? "locked"
                    : rank ? "partial" : free > 0 ? "available" : "open";
                return {...perk, tree:tree.id, rank, state, reasons, row:catalog.gates.indexOf(perk.gate)};
            });
            return {id:tree.id, name:tree.name, spent:treeSpent, nodes};
        });
        return {observed, trees:result, spent:observed ? spent : null, budget:knownBudget, free:observed ? free : null,
            cap:catalog?.pointCap ?? null, unknown, ranks};
    }

    function dungeonCatalog(data, overrides = {}) {
        const byKey = new Map(), byAsset = new Map(), rows = [];
        for (const base of data?.dungeons ?? []) {
            const own = overrides[dungeonKey(base.name)];
            const row = {...base, defaultSource:base.source, ...(own ? {low:own.low, high:own.high, source:"you"} : {})};
            rows.push(row);
            for (const name of [row.name, ...(row.aliases ?? [])]) if (!byKey.has(dungeonKey(name))) byKey.set(dungeonKey(name),row);
            for (const id of row.assetIDs ?? []) byAsset.set(id,row);
        }
        return {rows, find: criterion => byAsset.get(criterion?.assetID) ?? byKey.get(dungeonKey(criterion?.name))};
    }

    // Progress of one merged challenge. Unknown criteria are neither done nor missing.
    function progress(challenge) {
        const criteria = challenge.criteria ?? [];
        const done = challenge.complete === true ? criteria.length : criteria.filter(c=>c.complete===true).length;
        const missing = challenge.complete === true ? 0 : criteria.filter(c=>c.complete===false).length;
        return {done, missing, unknown:criteria.length-done-missing, total:criteria.length,
            ratio: criteria.length ? done/criteria.length : challenge.complete === true ? 1 : 0};
    }

    // Overall picture: points earned/available from challenges, and which challenges are closest to done.
    function overview(rows, catalog) {
        const list = rows.map(row => ({...row, progress:progress(row), dungeons:(row.criteria ?? [])
            .filter(c => row.complete !== true && c.complete === false && catalog?.find(c)).map(c => catalog.find(c))}));
        const sum = rows => rows.reduce((a,row)=>a+(count(row.points) ? row.points : 0),0);
        const complete = list.filter(row=>row.complete===true), open = list.filter(row=>row.complete!==true);
        const closest = open.filter(row=>row.progress.total>1 && row.progress.done>0)
            .sort((a,b)=>b.progress.ratio-a.progress.ratio || a.progress.missing-b.progress.missing || a.name.localeCompare(b.name));
        return {rows:list, complete:complete.length, total:list.length, pointsEarned:sum(complete), pointsOpen:sum(open), closest};
    }

    // Confirmed missing dungeon criteria of unfinished challenges, grouped by dungeon.
    function openDungeons(rows, catalog) {
        const found = new Map();
        for (const challenge of rows) {
            if (challenge.complete === true) continue;
            for (const criterion of challenge.criteria ?? []) {
                const dungeon = catalog.find(criterion);
                if (!dungeon || criterion.complete !== false) continue;
                const entry = found.get(dungeon.name) ?? {...dungeon, challenges:[]};
                if (!entry.challenges.includes(challenge.name)) entry.challenges.push(challenge.name);
                found.set(dungeon.name,entry);
            }
        }
        return [...found.values()].sort((a,b)=>a.low-b.low || a.name.localeCompare(b.name));
    }

    // Every character's own Legacy points (ranks are bought per character): spent, budget, free points,
    // and the perks that change levelling. Characters with free points to spend come first.
    function characters(catalog, rows) {
        const list = [];
        for (const row of Array.isArray(rows) ? rows : []) {
            if (!row || typeof row.name !== "string") continue;
            const legacy = row.legacy ?? {};
            const state = trees(catalog, legacy.allocations, legacy.pointBudget);
            const perks = Object.entries(state.ranks ?? {}).filter(([,rank]) => rank > 0)
                .map(([key, rank]) => ({key, rank, name:(catalog?.trees ?? []).flatMap(t => t.perks).find(p => p.key === key)?.name ?? key}))
                // Bought perks FCC does not know yet still count and stay visible.
                .concat((state.unknown ?? []).map(u => ({key:null, rank:u.rank,
                    name:typeof u.name === "string" && u.name ? u.name : "Perk " + (u.nodeID ?? u.spellID ?? "?")})));
            // Levelling advice: rested matters most while levelling, so Well Rested first, then the other
            // Adventure perks that speed levelling. Only a perk whose requirements are met is suggested.
            let next = null;
            if (state.observed && Number.isInteger(row.level) && row.level < 60) {
                const nodes = new Map(state.trees.flatMap(t => t.nodes).map(n => [n.key, n]));
                const pick = ["well_rested", "thrill_of_adventure", "talented"].map(key => nodes.get(key))
                    .find(n => n && n.rank < n.maxRank && n.state !== "locked");
                if (pick) next = {key:pick.key, name:pick.name, rank:pick.rank + 1, maxRank:pick.maxRank};
            }
            list.push({row, observed:state.observed, spent:state.spent, budget:state.budget, free:state.free, perks, next,
                ruleset:typeof legacy.hardcore === "boolean" ? (legacy.hardcore ? "Hardcore" : "Normal") : null,
                observedAt:legacy.allocationCapturedAt ?? legacy.capturedAt ?? null});
        }
        return list.sort((a,b) => (b.free ?? -1) - (a.free ?? -1) || Number(b.observed) - Number(a.observed) ||
            (b.row.level ?? 0) - (a.row.level ?? 0) || a.row.name.localeCompare(b.row.name));
    }

    // ---- Route: which points to earn next ----------------------------------
    // Costs come from research/legacy-route.json. The addon's LegacyRoute.lua holds the same rules and
    // tests/fixtures/legacy-route.txt keeps the two equal.
    const plainName = text => typeof text === "string" ? text.trim().toLowerCase() : "";
    const craftTitle = (data, craft, skill) => {
        const row = data?.crafts.find(c => c.name === craft), tier = data?.skills.find(([n]) => n === skill);
        return row && tier ? `${tier[1]} ${row.title}` : null;
    };
    // Median hours of play from one level to another.
    function levelHours(data, from, to) {
        const left = level => {
            const next = data.hoursLeft.findIndex(([l]) => l >= level);
            const [high, after] = data.hoursLeft[next], [low, before] = data.hoursLeft[Math.max(0,next-1)];
            return high === low ? after : before + (after-before)*(level-low)/(high-low);
        };
        return Math.max(0,left(from)-left(to));
    }
    // Gold left of a step when some of its skill points are already learned. Later points cost more than the first
    // ones, so the cost so far is taken to grow with the square of the skill.
    const goldLeft = (gold, start, from, to) => gold * (to*to-from*from) / (to*to-start*start);
    const skillOf = (row, craft) => {
        const live = Array.isArray(row.professions) && row.professions.length ? row.professions : row.lastKnownProfessions;
        const found = (Array.isArray(live) ? live : []).find(p => p?.name === craft);
        return count(found?.rank) ? found.rank : 0;
    };

    // rows: the merged challenge ledger. roster: characters of one ruleset. planned(classFile): its professions.
    // Steps come cheapest first until the target is reached; `later` holds what follows.
    function route(data, rows, roster, {classes = [], planned = () => []} = {}) {
        if (!data) return null;
        const people = roster.filter(row => row && typeof row.name === "string" && Number.isInteger(row.level))
            .sort((a,b) => b.level-a.level || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));
        const main = people[0] ?? null, named = new Map();
        for (const row of rows) named.set(plainName(row.name),row);
        const claimed = new Set();
        let extra = 0;
        const steps = [];
        // A challenge is done when the game says so or a saved character already meets it.
        const add = (step, seen) => {
            const row = named.get(plainName(step.name));
            claimed.add(plainName(step.name));
            if (row?.complete === true || seen) { extra += 1; return; }
            steps.push({...step, challenge:row ?? null, order:steps.length});
        };
        for (const craft of data.crafts) {
            const holders = people.map(row => ({row, rank:skillOf(row,craft.name)}));
            const best = holders.reduce((a,b) => b.rank > (a?.rank ?? 0) ? b : a, null);
            const who = best?.row ?? people.find(row => planned(row.classFile).includes(craft.name)) ?? null;
            data.skills.forEach(([skill,,level],i) => {
                const start = data.skills[i-1]?.[0] ?? 0, from = Math.max(best?.rank ?? 0,start);
                const gold = craft.gold[i] == null ? null : goldLeft(craft.gold[i],start,Math.min(from,skill),skill);
                add({name:craftTitle(data,craft.name,skill), kind:"craft", craft:craft.name, skill, from, who, gold,
                    needLevel:who && who.level < level ? level : null, minLevel:level,
                    phase:i === 0 ? 1 : gold == null ? 7 : gold <= data.cheapGold ? 3 : 5, cost:gold ?? 0}, (best?.rank ?? 0) >= skill);
            });
        }
        const spelunker = named.get("novice spelunker");
        add({name:"Novice Spelunker", kind:"dungeons", who:null, phase:2, cost:0,
            done:spelunker ? progress(spelunker).done : 0, total:spelunker ? progress(spelunker).total : 0}, false);
        for (const {file, name} of classes) {
            const who = people.find(row => row.classFile === file) ?? null;
            const next = data.levels.filter(([level,title]) => !(who && who.level >= level) && named.get(plainName(`${title} ${name}`))?.complete !== true);
            for (const [level,title] of data.levels) {
                const hours = levelHours(data,who?.level ?? 1,level), first = next[0]?.[0] === level;
                add({name:`${title} ${name}`, kind:"level", className:name, level, who, hours,
                    // The main is played anyway, so its next level point comes first unless it is far away.
                    phase:!first ? 8 : who && who === main && hours <= data.mainHours ? 4 : hours <= data.shortHours ? 4.5 : 6, cost:hours}, who && who.level >= level);
            }
        }
        add({name:"Rank 3", kind:"pvp", who:null, hours:data.pvpHours, phase:4.5, cost:data.pvpHours}, false);
        for (const row of rows) if (row.complete === true && !claimed.has(plainName(row.name))) extra += count(row.points) ? row.points : 0;
        const budget = Math.max(0,...people.map(row => count(row.legacy?.pointBudget) ? row.legacy.pointBudget : 0));
        const earned = Math.max(extra,budget), need = Math.max(0,data.target-earned);
        steps.sort((a,b) => a.phase-b.phase || a.cost-b.cost || a.order-b.order);
        return {earned, target:data.target, need, main, steps:steps.slice(0,need), later:steps.slice(need)};
    }

    // The two lines of a step: who does what, and what it costs.
    function stepText(step) {
        const who = step.who ? step.who.name : null;
        const about = hours => `about ${Math.max(1,Math.round(hours))} h`;
        if (step.kind === "craft") return {
            what:`${who ?? "Nobody has it yet"}: ${step.craft} ${step.from ? step.from+" to " : "to "}${step.skill}`,
            cost:[step.gold ? (step.gold < 1 ? "under 1 g" : `about ${Math.round(step.gold)} g`) : null, step.needLevel ? `needs level ${step.needLevel}, now ${step.who.level}`
                : step.who ? null : `needs level ${step.minLevel}`].filter(Boolean).join(" · ")};
        if (step.kind === "level") return {what:who ? `${who}: level ${step.who.level} to ${step.level}` : `New ${step.className}: level 1 to ${step.level}`, cost:about(step.hours)+" of play"};
        if (step.kind === "dungeons") return {what:"Every level 15-25 dungeon, your characters together", cost:step.total ? `${step.done} of ${step.total} done` : ""};
        return {what:"PvP rank 3, any character from level 10", cost:"about 30 Warsong Gulch games, half of them won"};
    }

    return {craftTitle, levelHours, route, stepText, slug, dungeonKey, matchAllocations, trees, dungeonCatalog, progress, overview, openDungeons, characters};
})();

if (typeof module !== "undefined") module.exports = legacyModel;
