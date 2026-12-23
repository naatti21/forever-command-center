"use strict";
// Gear rules for every class and build (dashboard/gear-model.js), and the shared cases that keep the addon's
// GearRules.lua in step. `node tests/test_gear_model.cjs --write` rewrites the shared cases after a rule change.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.join(__dirname, "..", "local_bridge", "dashboard");
const model = require(path.join(root, "gear-model.js"));
const read = name => JSON.parse(fs.readFileSync(path.join(root, name), "utf8"));
const guides = read("spec-guides.json"), trees = read("talent-trees.json"), catalog = read("gear-catalog.json");
const items = model.unpack(catalog);
const CASES = path.join(__dirname, "fixtures", "gear-rules.txt");
const CLASSES = Object.keys(model.CLASS_IDS), LEVELS = [10, 25, 45, 60];

// Every talent tree of every class has a build with weights for its reference stat and, for physical builds, weapons.
for (const cls of CLASSES) {
    const own = Object.values(guides.guides).filter(g => g.class === cls);
    assert.deepEqual([...new Set(own.map(g => g.tree))].sort(), [0, 1, 2], cls);
    assert.equal(guides.guides[guides.defaults[cls]].class, cls);
    for (const g of own) assert.equal(g.w[g.reference], 1, g.label);
}
for (const id of ["warrior-arms", "warrior-fury", "retribution", "enhancement", "rogue-combat", "rogue-assassination"])
    assert.ok(guides.guides[id].w[40] > 0, id + " weighs its weapon");
for (const id of ["hunter-bm", "hunter-mm", "hunter-sv"]) assert.ok(guides.guides[id].w[42] > 0, id + " weighs its bow");
for (const id of ["cat", "bear", "mage-frost", "shadow", "holy-paladin"]) assert.equal(guides.guides[id].w[40], undefined, id);

// Which build: by hand, then talents, then the plan, then the class default.
const talents = (cls, tree, rank = 5) => trees.classes[cls].trees[tree].talents.slice(0, 2).map(t => ({spellID: t.spellId, rank}));
const pick = (row, profile) => { const g = model.guideFor(row, profile, guides, trees); return g && [g.id, g.source]; };
assert.deepEqual(pick({classFile: "WARRIOR", talents: talents("WARRIOR", 2)}, {}), ["protection-warrior", "talents"]);
assert.deepEqual(pick({classFile: "WARRIOR", talents: talents("WARRIOR", 2)}, {guide: "warrior-fury"}), ["warrior-fury", "chosen"]);
assert.deepEqual(pick({classFile: "WARRIOR", talents: talents("WARRIOR", 2)}, {guide: "shadow"}), ["protection-warrior", "talents"]);
assert.deepEqual(pick({classFile: "PRIEST", talents: []}, {talentPlans: {PRIEST: {talents: "05-5-"}}}), ["priest-disc", "plan"]);
assert.deepEqual(pick({classFile: "PRIEST"}, {}), ["shadow", "default"]);
assert.deepEqual(pick({classFile: "DRUID", talents: talents("DRUID", 1)}, {role: "bear"}), ["bear", "talents"]);
assert.deepEqual(pick({classFile: "DRUID", talents: talents("DRUID", 0)}, {role: "bear"}), ["balance", "talents"]);
assert.equal(pick({classFile: undefined}, {}), null);

// Weapons follow the build.
const one = {type: 13, handType: 2, weaponType: 9}, two = {type: 13, handType: 4, weaponType: 9}, dagger = {type: 13, handType: 2, weaponType: 2},
    shield = {type: 13, handType: 3, weaponType: 7}, orb = {type: 13, handType: 3, weaponType: 5};
const suits = (raw, slot, id) => model.suitsBuild(raw, slot, guides.guides[id]);
assert.ok(suits(two, 16, "warrior-arms") && !suits(one, 16, "warrior-arms"));
assert.ok(suits(one, 17, "warrior-fury") && !suits(two, 16, "warrior-fury") && !suits(shield, 17, "warrior-fury"));
assert.ok(suits(shield, 17, "protection-paladin") && !suits(orb, 17, "protection-paladin") && !suits(two, 16, "protection-paladin"));
assert.ok(suits(dagger, 16, "rogue-assassination") && !suits(one, 16, "rogue-assassination") && suits(one, 16, "rogue-combat"));
const who = (classFile, level, faction) => ({classFile, level, faction});
assert.deepEqual(model.slotsFor(one, who("WARRIOR", 19)), [16]);
assert.deepEqual(model.slotsFor(one, who("WARRIOR", 20)), [16, 17]);
assert.ok(!model.canWear({type: 5, armorType: 4}, who("WARRIOR", 39)) && model.canWear({type: 5, armorType: 4}, who("WARRIOR", 40)));
assert.ok(!model.canWear({type: 5, armorType: 3}, who("ROGUE", 60)) && model.canWear({type: 4, armorType: 1}, who("ROGUE", 60)));
assert.ok(!model.canWear({type: 5, armorType: 1, faction: 2}, who("MAGE", 60, "Alliance")));
assert.ok(!model.canWear({type: 5, armorType: 1, classAllowlist: [9]}, who("MAGE", 60)));
// One Everlook trinket at a time, two of the Grovekeeper kind; a plain unique item only blocks itself.
assert.ok(model.limitReached({id: 1, unique: 7071}, [{id: 2, unique: 7071}]) && !model.limitReached({id: 1, unique: 7082}, [{id: 2, unique: 7082}]));
assert.ok(model.limitReached({id: 1, unique: 7082}, [{id: 2, unique: 7082}, {id: 3, unique: 7082}]) && !model.limitReached({id: 1, unique: 1}, [{id: 2, unique: 1}]));
assert.ok(model.limitReached({id: 1, unique: 1}, [{id: 1, unique: 1}]) && !model.limitReached({id: 1, unique: 0}, [{id: 1, unique: 0}]));
assert.ok(items.get(17909).raw.faction === 2 && items.get(17904).raw.faction === 1, "Frostwolf and Stormpike rewards belong to one faction");
assert.equal(items.get(272438).raw.unique, 7071, "Weakness Analyzer shares its limit");

// Every build finds gear it can wear in every slot group at every stage of the game.
for (const [id, guide] of Object.entries(guides.guides)) for (const level of [20, 40, 60]) {
    const row = who(guide.class, level), slots = new Set();
    for (const {raw} of items.values()) {
        if (raw.reqLvl > level || !model.canWear(raw, row)) continue;
        for (const slot of model.slotsFor(raw, row))
            if (model.suitsBuild(raw, slot, guide) && model.score(model.statsOf(raw, slot), guide) > 0) slots.add(slot);
    }
    for (const slot of [5, 6, 7, 8, 9, 10, 11, 15, 16]) assert.ok(slots.has(slot), `${id} has nothing for slot ${slot} at level ${level}`);
}

// ---- Shared cases ----
function sharedCases() {
    const lines = ["# Written by tests/test_gear_model.cjs --write; read by it and by tests/gear_rules_spec.lua.",
        "# guide <class> <role> <chosen> <points per tree> <plan> <guide> <source>", "# item <id> <class> <level> <faction> <slots>",
        "# suits <id> <slot> <guides>", "# score <id> <slot> <points with weight (index*7%13+1)/10>"];
    for (const cls of CLASSES) {
        const ids = Object.keys(guides.guides).filter(id => guides.guides[id].class === cls);
        for (const [role, chosen, spent, plan] of [["-", "-", "0,0,0", "-"], ["bear", "-", "0,0,0", "-"], ["-", "-", "3,0,0", "-"], ["bear", "-", "5,6,0", "05"],
            ["-", "-", "5,5,2", "-"], ["-", "-", "0,0,1", "5-5"], ["-", "-", "0,0,0", "-05-55"], ["-", ids[2], "9,0,0", "-"], ["-", "nope", "0,4,0", "-"]]) {
            const g = guideCase(cls, role, chosen, spent, plan);
            lines.push(["guide", cls, role, chosen, spent, plan, g.id, g.source].join(" "));
        }
    }
    const sample = [...items.values()].filter(({raw}, i) => raw.phase <= 1 && (i % 151 === 0 || raw.classAllowlist.length && i % 23 === 0 || raw.type === 13 && i % 41 === 0));
    for (const {raw} of sample) {
        for (const cls of CLASSES) for (const level of LEVELS) {
            const row = who(cls, level, level === 25 ? "Horde" : level === 45 ? "Alliance" : undefined);
            if (model.canWear(raw, row)) lines.push(["item", raw.id, cls, level, row.faction ?? "-", model.slotsFor(raw, row).join(",") || "-"].join(" "));
            else if (level === 60) lines.push(["item", raw.id, cls, level, "-", "no"].join(" "));
        }
        for (const slot of model.slotsFor(raw, who("ROGUE", 60))) {
            if (raw.type === 13) lines.push(["suits", raw.id, slot, Object.keys(guides.guides).filter(id => model.suitsBuild(raw, slot, guides.guides[id])).sort().join(",") || "-"].join(" "));
            lines.push(["score", raw.id, slot, testScore(raw, slot)].join(" "));
        }
    }
    return lines.join("\n") + "\n";
}
function guideCase(cls, role, chosen, spent, plan) {
    const rows = spent.split(",").map(Number).flatMap((n, tree) => n ? [{spellID: trees.classes[cls].trees[tree].talents[0].spellId, rank: n}] : []);
    return model.guideFor({classFile: cls, talents: rows}, {role: role === "-" ? undefined : role, guide: chosen === "-" ? undefined : chosen,
        talentPlans: plan === "-" ? {} : {[cls]: {talents: plan}}}, guides, trees);
}
function testScore(raw, slot) {
    const w = Object.fromEntries(Array.from({length: 43}, (_, i) => [i, (i * 7 % 13 + 1) / 10]));
    return model.score(model.statsOf(raw, slot), {w}).toFixed(3);
}
if (process.argv.includes("--write")) fs.writeFileSync(CASES, sharedCases());
assert.equal(fs.readFileSync(CASES, "utf8").replace(/\r\n/g, "\n"), sharedCases(), "run with --write after a rule change, then the Lua spec");
console.log("Gear model: every class and build passed");
