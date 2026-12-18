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

    return {slug, dungeonKey, matchAllocations, trees, dungeonCatalog, progress, overview, openDungeons, characters};
})();

if (typeof module !== "undefined") module.exports = legacyModel;
