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

    return {CLASSES, CLASS_NAMES, CRAFTING, GATHERING, PRIMARY, professions, nextStep, planNames, planStatus, coverage, byClass, summary, gold, ago};
})();

if (typeof module !== "undefined") module.exports = altsModel;
