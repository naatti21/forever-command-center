"use strict";

// Pure helpers for the Roster and Professions pages: every character at a glance, profession
// coverage across the account and each class's plan against what the game reported. No DOM.
const altsModel = (() => {
    const CLASSES = ["DRUID", "HUNTER", "MAGE", "PALADIN", "PRIEST", "ROGUE", "SHAMAN", "WARLOCK", "WARRIOR"];
    const CLASS_NAMES = {DRUID:"Druid", HUNTER:"Hunter", MAGE:"Mage", PALADIN:"Paladin", PRIEST:"Priest", ROGUE:"Rogue",
        SHAMAN:"Shaman", WARLOCK:"Warlock", WARRIOR:"Warrior"};
    const CRAFTING = ["Alchemy", "Blacksmithing", "Enchanting", "Engineering", "Leatherworking", "Tailoring"];
    const GATHERING = ["Herbalism", "Mining", "Skinning"];
    const PRIMARY = [...CRAFTING, ...GATHERING];
    // Trainer ranks and the skill cap each one opens.
    const TIERS = [[75, "Apprentice"], [150, "Journeyman"], [225, "Expert"], [300, "Artisan"]];
    // Legacy profession challenges: skill 150, 225 and 300 in each crafting profession.
    const MILESTONES = [150, 225, 300];
    const whole = n => Number.isInteger(n) && n >= 0;

    // The professions the game last reported for a character; stale when only an older capture had them.
    function professions(row) {
        const live = Array.isArray(row?.professions) && row.professions.length ? row.professions : null;
        const list = live ?? (Array.isArray(row?.lastKnownProfessions) ? row.lastKnownProfessions : []);
        const clean = list.filter(p => typeof p?.name === "string" && whole(p.rank) && whole(p.maxRank));
        // An empty list only means "nothing learned" when the game answered; pending, unavailable or
        // incomplete reads leave it open.
        const answered = row?.professionStatus === undefined ? Array.isArray(row?.professions) : row.professionStatus === "ok";
        return {list: clean, stale: !live && list.length > 0, known: clean.length > 0 || answered,
            at: live ? row.capturedAt : row?.lastKnownProfessionsAt};
    }

    // What to do next in one profession: train when the cap is reached, else the next Legacy milestone or cap.
    function nextStep(p) {
        if (p.maxRank > 0 && p.rank >= p.maxRank && p.maxRank < 300) {
            const tier = TIERS.find(([cap]) => cap > p.maxRank);
            return {kind:"train", text:`Train ${tier ? tier[1] : "next rank"}`};
        }
        if (p.rank >= 300) return {kind:"done", text:"Maxed"};
        const milestone = CRAFTING.includes(p.name) ? MILESTONES.find(n => n > p.rank && n <= p.maxRank) : null;
        if (milestone) return {kind:"milestone", skill:milestone, text:`${milestone - p.rank} to ${milestone} (Legacy)`};
        return {kind:"cap", text:`${p.maxRank - p.rank} to ${p.maxRank}`};
    }

    // "Tailoring + Engineering" -> ["Tailoring", "Engineering"]
    function planNames(text) {
        return String(text ?? "").split(/\s*\+\s*/).map(s => s.trim()).filter(Boolean).slice(0, 4);
    }

    // Plan of one class against the newest character of that class.
    function planStatus(plan, row) {
        const {list: learned, known} = professions(row);
        const byName = new Map(learned.map(p => [p.name, p]));
        const rows = planNames(plan).map(name => byName.has(name) ? {name, state:"learned", ...byName.get(name)} : {name, state: known ? "missing" : "unknown"});
        const extra = learned.filter(p => !planNames(plan).includes(p.name)).map(p => ({...p, state:"unplanned"}));
        return {rows, extra, complete: rows.length > 0 && rows.every(r => r.state === "learned")};
    }

    // One row per profession: who has it, best skill, and professions nobody covers yet.
    function coverage(rows) {
        const by = new Map(PRIMARY.map(name => [name, []]));
        for (const row of rows) for (const p of professions(row).list) {
            if (!by.has(p.name)) by.set(p.name, []);
            by.get(p.name).push({row, name:p.name, rank:p.rank, maxRank:p.maxRank});
        }
        const list = [...by.entries()].map(([name, holders]) => ({name, primary: PRIMARY.includes(name), crafting: CRAFTING.includes(name),
            holders: holders.sort((a, b) => b.rank - a.rank), best: holders.reduce((m, h) => Math.max(m, h.rank), 0)}));
        return {list, covered: list.filter(p => p.primary && p.holders.length).length, missing: list.filter(p => p.primary && !p.holders.length).map(p => p.name)};
    }

    // Newest observed character of each class (one alt per class is the usual plan).
    function byClass(rows) {
        const out = {};
        for (const row of rows) if (CLASSES.includes(row?.classFile) && (!out[row.classFile] || (row.capturedAt ?? 0) > (out[row.classFile].capturedAt ?? 0))) out[row.classFile] = row;
        return out;
    }

    function summary(rows) {
        const classes = byClass(rows);
        const gold = rows.reduce((sum, r) => sum + (whole(r.goldCopper) ? r.goldCopper : 0), 0);
        const goldKnown = rows.some(r => whole(r.goldCopper));
        const levels = rows.map(r => r.level).filter(whole);
        return {characters: rows.length, classes: Object.keys(classes).length,
            missingClasses: CLASSES.filter(c => !classes[c]).map(c => CLASS_NAMES[c]),
            gold: goldKnown ? gold : null, topLevel: levels.length ? Math.max(...levels) : null,
            levelTotal: levels.reduce((a, b) => a + b, 0)};
    }

    function gold(copper) {
        if (!whole(copper)) return "Unknown";
        const g = Math.floor(copper / 10000), s = Math.floor(copper / 100) % 100, c = copper % 100;
        if (g) return `${new Intl.NumberFormat("en").format(g)}g ${s}s`;
        return s ? `${s}s ${c}c` : `${c}c`;
    }

    // "5 min ago", "3 h ago", "2 days ago"
    function ago(epoch, now) {
        if (!whole(epoch) || epoch === 0) return "Unknown";
        const s = Math.max(0, now - epoch);
        if (s < 90) return "Just now";
        if (s < 5400) return `${Math.round(s / 60)} min ago`;
        if (s < 129600) return `${Math.round(s / 3600)} h ago`;
        return `${Math.round(s / 86400)} days ago`;
    }

    // "Play next": which characters are worth logging in now, with the reasons in plain words.
    // rest(row) is the rested estimate ({fullness, growing, hours, resting} or {reason}),
    // dungeons(row) the Legacy dungeons that row can finish now (names). Higher score first.
    // Whole hours, rounded up, split into days: "5 h", "2 d", "2 d 5 h".
    function durationText(h) {
        if (h < 1) return "under an hour";
        const hours = Math.ceil(h - 1e-6), days = Math.floor(hours / 24), rest = hours % 24;
        return [days ? `${days} d` : "", rest ? `${rest} h` : ""].filter(Boolean).join(" ");
    }
    function rotation(rows, {rest = () => ({reason:"unknown"}), dungeons = () => [], legacyFree = () => null, legacySuggest = () => null,
            milestoneOpen = () => false} = {}) {
        const out = [];
        for (const row of rows) {
            if (!row || typeof row.name !== "string") continue;
            const reasons = [];
            let score = 0, full = false;
            const r = row.level < 60 ? rest(row) : null;
            if (r && !r.reason && Number.isFinite(r.fullness)) {
                // Percent of the level's XP (a full pool is 150%); older callers pass only fullness.
                const pct = Math.floor((Number.isFinite(r.fraction) ? r.fraction : r.fullness) * 100);
                const share = Number.isFinite(r.fraction) ? ` (${pct}% of a level)` : "";
                // Full is only certain with a known Well Rested rank: otherwise the real cap may be higher.
                if (r.fullness >= 0.99 && !r.rankAssumed && !r.capRaised) { full = true; score += 100; reasons.push({kind:"rested", text:`Rested pool full${share} · more rest is wasted`}); }
                // Above the modeled cap: the game's real cap is higher, so the pool may still grow.
                else if (r.capRaised) { score += 80; reasons.push({kind:"rested", text:`≥ ${pct}% rested · above the modeled cap`}); }
                else if (r.fullness >= 0.99) { score += 80; reasons.push({kind:"rested", text:`Rested at least at the cap without Well Rested${share}`}); }
                else if (r.fullness >= 0.5) {
                    score += Math.round(60 * r.fullness);
                    reasons.push({kind:"rested", text:`${r.assumed ? "≥ " : ""}${pct}% rested` +
                        (r.growing && Number.isFinite(r.hours) ? ` · full in ${durationText(r.hours)}` : "")});
                }
                // Well Rested (Legacy Adventure tree) raises the rest rate and cap by 4% per rank.
                if (reasons.length && Number.isInteger(r.wellRested) && r.wellRested > 0)
                    reasons[reasons.length - 1].text += ` · Well Rested ${r.wellRested}/5 included`;
                else if (reasons.length && r.rankAssumed)
                    reasons[reasons.length - 1].text += " · Well Rested rank not seen yet";
                if (r.resting === false && r.fullness < 0.99)
                    reasons.push({kind:"tip", text:"Not in a rest area · log out in an inn or city to keep resting"});
            }
            const runs = [...new Set(dungeons(row) ?? [])];
            for (const name of runs.slice(0, 2)) { score += 40; reasons.push({kind:"legacy", text:`Legacy: ${name} fits your level`}); }
            const free = legacyFree(row);
            if (Number.isInteger(free) && free > 0) {
                const pick = legacySuggest(row);
                score += 20; reasons.push({kind:"legacy", text:`${free} free Legacy point${free === 1 ? "" : "s"} to spend` + (pick ? ` · suggested: ${pick}` : "")});
            }
            for (const p of professions(row).list) {
                const step = nextStep(p);
                if (step.kind === "train") { score += 15; reasons.push({kind:"profession", text:`${p.name}: ${step.text}`}); }
                // Only a Legacy milestone the account has not completed yet, checked per profession and skill.
                else if (step.kind === "milestone" && step.skill - p.rank <= 10 && milestoneOpen(row, p.name, step.skill)) {
                    score += 10; reasons.push({kind:"profession", text:`${p.name}: ${step.text}`});
                }
            }
            if (score > 0) out.push({row, score, reasons, full});
        }
        // A full pool is wasting rest right now, so those characters always come first.
        return out.sort((a, b) => Number(b.full) - Number(a.full) || b.score - a.score || (b.row.level ?? 0) - (a.row.level ?? 0) || a.row.name.localeCompare(b.row.name));
    }

    // Recipes that still give skill: orange (optimal) always, yellow (medium) usually. From the last
    // time each profession window was open, so the age is part of the answer.
    function skillUps(rows, limit = 6) {
        const out = [];
        for (const row of rows) for (const [profession, entry] of Object.entries(row?.recipes ?? {})) {
            const list = Array.isArray(entry?.recipes) ? entry.recipes : [];
            const pick = kind => list.filter(r => r.difficulty === kind)
                .sort((a, b) => (b.available ?? 0) - (a.available ?? 0) || a.name.localeCompare(b.name));
            const optimal = pick("optimal"), medium = pick("medium");
            out.push({row, profession, rank:entry.rank, maxRank:entry.maxRank, capturedAt:entry.capturedAt,
                optimal:optimal.slice(0, limit), medium:medium.slice(0, limit),
                more:Math.max(0, optimal.length - limit) + Math.max(0, medium.length - limit), known:list.length});
        }
        return out.sort((a, b) => (b.optimal.length + b.medium.length) - (a.optimal.length + a.medium.length) ||
            a.row.name.localeCompare(b.row.name) || a.profession.localeCompare(b.profession));
    }

    // Every item in every character's bags and bank, summed, with who holds how many.
    // query filters by item name (or id); items without a known name match only their id.
    function materials(rows, query = "") {
        const byId = new Map();
        for (const row of rows) for (const place of ["bags", "bank"]) for (const item of row?.[place]?.items ?? []) {
            if (!Number.isInteger(item?.id) || !Number.isInteger(item?.count)) continue;
            if (!byId.has(item.id)) byId.set(item.id, {id:item.id, name:null, total:0, holders:new Map()});
            const entry = byId.get(item.id);
            if (!entry.name && typeof item.name === "string") entry.name = item.name;
            entry.total += item.count;
            if (!entry.holders.has(row)) entry.holders.set(row, {row, bags:0, bank:0});
            entry.holders.get(row)[place] += item.count;
        }
        const q = String(query).trim().toLowerCase();
        return [...byId.values()].filter(e => !q || (e.name ?? "").toLowerCase().includes(q) || String(e.id) === q)
            .map(e => ({...e, holders:[...e.holders.values()].sort((a, b) => (b.bags + b.bank) - (a.bags + a.bank))}))
            .sort((a, b) => b.total - a.total || (a.name ?? "").localeCompare(b.name ?? ""));
    }

    return {rotation, durationText, skillUps, materials, CLASSES, CLASS_NAMES, CRAFTING, GATHERING, PRIMARY, professions, nextStep, planNames, planStatus, coverage, byClass, summary, gold, ago};
})();

if (typeof module !== "undefined") module.exports = altsModel;
