// Roster and Professions model: next profession step, plan status, coverage and summary.
const assert = require("node:assert/strict");
const m = require("../local_bridge/dashboard/alts-model.js");

assert.deepEqual(m.nextStep({name:"Skinning", rank:75, maxRank:75}), {kind:"train", text:"Train Journeyman"});
assert.deepEqual(m.nextStep({name:"Enchanting", rank:102, maxRank:150}), {kind:"milestone", skill:150, text:"48 to 150 (Legacy)"});
assert.deepEqual(m.nextStep({name:"Mining", rank:31, maxRank:75}), {kind:"cap", text:"44 to 75"});
assert.equal(m.nextStep({name:"Tailoring", rank:300, maxRank:300}).kind, "done");
assert.equal(m.nextStep({name:"Tailoring", rank:225, maxRank:225}).text, "Train Artisan");

const druid = {name:"Vanu Naatti", firstName:"Vanu", classFile:"DRUID", level:29, capturedAt:100, goldCopper:41498,
    professions:[{name:"Leatherworking", rank:98, maxRank:150}, {name:"Enchanting", rank:102, maxRank:150}]};
const hunter = {name:"Vasama Parta", classFile:"HUNTER", level:8, capturedAt:90, goldCopper:754,
    professions:[], lastKnownProfessions:[{name:"Mining", rank:31, maxRank:75}, {name:"Skinning", rank:75, maxRank:75}], lastKnownProfessionsAt:80};
const oldHunter = {name:"Old Hunter", classFile:"HUNTER", level:5, capturedAt:10};

const hp = m.professions(hunter);
assert.equal(hp.stale, true); assert.equal(hp.list.length, 2); assert.equal(hp.at, 80);
assert.equal(m.professions({professions:[{name:"x", rank:-1, maxRank:75}]}).list.length, 0);

const plan = m.planStatus("Skinning + Mining", hunter);
assert.equal(plan.complete, true);
const partial = m.planStatus("Herbalism + Alchemy", {professions:[{name:"Alchemy", rank:62, maxRank:75}, {name:"Fishing", rank:10, maxRank:75}]});
assert.deepEqual(partial.rows.map(r => r.state), ["missing", "learned"]);
assert.deepEqual(partial.extra.map(r => r.name), ["Fishing"]);
// No answer from the game yet: an empty list is not "not learned".
for (const status of ["pending", "unavailable", "incomplete"]) {
    const open = m.planStatus("Herbalism + Alchemy", {professionStatus:status});
    assert.deepEqual(open.rows.map(r => r.state), ["unknown", "unknown"]);
    assert.equal(m.professions({professionStatus:status}).known, false);
}
assert.deepEqual(m.planStatus("Mining", {professionStatus:"ok", professions:[]}).rows.map(r => r.state), ["missing"]);
assert.deepEqual(m.planStatus("Mining", {professionStatus:"pending", lastKnownProfessions:[{name:"Mining", rank:5, maxRank:75}]}).rows.map(r => r.state), ["learned"]);
assert.equal(partial.complete, false);
assert.deepEqual(m.planNames(" Tailoring+Engineering "), ["Tailoring", "Engineering"]);

const cover = m.coverage([druid, hunter]);
assert.equal(cover.covered, 4);
assert.deepEqual(cover.missing, ["Alchemy", "Blacksmithing", "Engineering", "Tailoring", "Herbalism"]);
assert.equal(cover.list.find(p => p.name === "Skinning").holders[0].row, hunter);

assert.equal(m.byClass([oldHunter, hunter, druid]).HUNTER, hunter);
const sum = m.summary([druid, hunter, oldHunter]);
assert.equal(sum.classes, 2); assert.equal(sum.characters, 3); assert.equal(sum.gold, 42252); assert.equal(sum.topLevel, 29);
assert.deepEqual(sum.missingClasses, ["Mage", "Paladin", "Priest", "Rogue", "Shaman", "Warlock", "Warrior"]);
assert.equal(m.summary([{level:3}]).gold, null);

assert.equal(m.gold(41498), "4g 14s"); assert.equal(m.gold(754), "7s 54c"); assert.equal(m.gold(5), "5c"); assert.equal(m.gold(null), "Unknown");
assert.equal(m.gold(123456789), "12,345g 67s");
assert.equal(m.ago(1000, 1030), "Just now"); assert.equal(m.ago(0, 5), "Unknown");
assert.equal(m.ago(1000, 1000 + 3 * 3600), "3 h ago"); assert.equal(m.ago(1000, 1000 + 3 * 86400), "3 days ago");
console.log("Alts model passed: next step, plan status, coverage, summary, gold and time.");
