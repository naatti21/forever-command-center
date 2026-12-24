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
assert.deepEqual([0.4, 5, 24, 48, 52.2, 23.5].map(m.durationText), ["under an hour", "5 h", "1 d", "2 d", "2 d 5 h", "1 d"]);
assert.equal(m.ago(1000, 1000 + 3 * 3600), "3 h ago"); assert.equal(m.ago(1000, 1000 + 3 * 86400), "3 days ago");
console.log("Alts model passed: next step, plan status, coverage, summary, gold and time.");

// Play next: full rest first, then Legacy dungeons, profession training; max level has no rest reason.
{
    const full = {name:"Full", level:20, professions:[]};
    const half = {name:"Half", level:30, professions:[{name:"Mining", rank:75, maxRank:75}]};
    const idle = {name:"Idle", level:12, professions:[]};
    const capped = {name:"Capped", level:60, professions:[]};
    const rests = new Map([[full, {fullness:1}], [half, {fullness:0.6, growing:true, hours:30}], [idle, {fullness:0.1}],
        [capped, {fullness:1}]]);
    const list = m.rotation([idle, half, full, capped], {rest: row => rests.get(row) ?? {reason:"x"},
        dungeons: row => row === half ? ["Shadowfang Keep", "Shadowfang Keep"] : []});
    assert.deepEqual(list.map(x => x.row.name), ["Full", "Half"]);
    assert.equal(list[1].score, 36 + 40 + 15);
    assert.deepEqual(list[1].reasons.map(r => r.text), ["60% rested · full in 1 d 6 h", "Legacy: Shadowfang Keep fits your level", "Mining: Train Journeyman"]);
    assert.equal(list[0].reasons[0].text, "Rested pool full · more rest is wasted");
    const outside = m.rotation([{name:"Out", level:10}], {rest: () => ({fullness:0.7, resting:false})});
    assert.match(outside[0].reasons[1].text, /log out in an inn/);
    assert.deepEqual(m.rotation([{name:"Unknown", level:10}], {rest: () => ({reason:"no data"})}), []);
    const ench = {name:"Ench", level:10, professions:[{name:"Enchanting", rank:145, maxRank:150}]};
    const close = m.rotation([ench], {milestoneOpen: (row, name, skill) => name === "Enchanting" && skill === 150});
    assert.equal(close[0].reasons[0].text, "Enchanting: 5 to 150 (Legacy)");
    // A milestone the account already completed (no open criterion) is not a reason to play.
    assert.deepEqual(m.rotation([ench], {milestoneOpen: () => false}), []);
    // Each profession is checked on its own: an open Alchemy goal does not hide a close Enchanting one.
    const two = {name:"Two", level:10, professions:[{name:"Alchemy", rank:100, maxRank:150}, {name:"Enchanting", rank:145, maxRank:150}]};
    assert.equal(m.rotation([two], {milestoneOpen: () => true})[0].reasons[0].text, "Enchanting: 5 to 150 (Legacy)");
    // A full pool outranks a higher score from other reasons.
    const busy = {name:"Busy", level:30, professions:[{name:"Mining", rank:75, maxRank:75}]};
    const order = m.rotation([busy, {name:"Rested", level:20}], {rest: row => row.name === "Rested" ? {fullness:1} : {fullness:0.6},
        dungeons: row => row === busy ? ["A", "B"] : []});
    assert.ok(order[1].score > order[0].score);
    assert.deepEqual(order.map(x => x.row.name), ["Rested", "Busy"]);
}

// Legacy Well Rested is named when it is part of the estimate, and flagged when its rank is unknown.
{
    const a = m.rotation([{name:"A", level:20}], {rest: () => ({fullness:0.8, wellRested:3})});
    assert.equal(a[0].reasons[0].text, "80% rested · Well Rested 3/5 included");
    // Unknown rank: the pool may still grow, so it is neither called full nor put first.
    const b = m.rotation([{name:"B", level:20}, {name:"C", level:20}], {rest: row => row.name === "B" ? {fullness:1, rankAssumed:true} : {fullness:1, wellRested:0}});
    assert.deepEqual(b.map(x => x.row.name), ["C", "B"]);
    assert.equal(b[1].full, false);
    assert.equal(b[1].reasons[0].text, "Rested at least at the cap without Well Rested · Well Rested rank not seen yet");
    // Rested is told as a share of the level, as in game: a full pool is 150%, or more with Well Rested.
    const c = m.rotation([{name:"D", level:20}], {rest: () => ({fullness:1, fraction:1.56, wellRested:1})});
    assert.equal(c[0].reasons[0].text, "Rested pool full (156% of a level) · more rest is wasted · Well Rested 1/5 included");
    const d = m.rotation([{name:"E", level:20}], {rest: () => ({fullness:0.9, fraction:1.35, growing:true, hours:5, wellRested:0})});
    assert.equal(d[0].reasons[0].text, "135% rested · full in 5 h");
    // A measurement above the modeled cap is never called full: the real cap is higher.
    const e = m.rotation([{name:"F", level:20}], {rest: () => ({fullness:1, fraction:1.7, capRaised:true, assumed:true, wellRested:0})});
    assert.equal(e[0].full, false);
    assert.equal(e[0].reasons[0].text, "≥ 170% rested · above the modeled cap");
    console.log("Alts rotation passed: rested, Well Rested, Legacy dungeons and professions.");
}
{
    const x = m.rotation([{name:"P", level:30}], {legacyFree: () => 2});
    assert.equal(x[0].score, 20); assert.equal(x[0].reasons[0].text, "2 free Legacy points to spend");
    assert.deepEqual(m.rotation([{name:"Q", level:30}], {legacyFree: () => 0}), []);
}
assert.equal(m.rotation([{name:"S", level:30}], {legacyFree: () => 1, legacySuggest: () => "Well Rested"})[0].reasons[0].text,
    "1 free Legacy point to spend · suggested: Well Rested");

// Skill-ups and materials across characters.
{
    const a = {name:"A", recipes:{Leatherworking:{rank:98, maxRank:150, capturedAt:5, recipes:[
        {name:"Kit", difficulty:"trivial", available:3}, {name:"Gloves", difficulty:"optimal", available:0},
        {name:"Belt", difficulty:"optimal", available:2}, {name:"Cloak", difficulty:"medium", available:1}]}},
        bags:{items:[{id:2318, count:12, name:"Light Leather"}, {id:2770, count:3}]}, bank:{items:[{id:2318, count:20}]}};
    const b = {name:"B", bags:{items:[{id:2318, count:5}]}};
    const ups = m.skillUps([a, b]);
    assert.equal(ups.length, 1);
    assert.deepEqual(ups[0].optimal.map(r => r.name), ["Belt", "Gloves"]);
    assert.deepEqual(ups[0].medium.map(r => r.name), ["Cloak"]);
    assert.equal(ups[0].known, 4);
    const all = m.materials([a, b]);
    assert.equal(all[0].id, 2318); assert.equal(all[0].total, 37); assert.equal(all[0].name, "Light Leather");
    assert.deepEqual(all[0].holders.map(h => [h.row.name, h.bags, h.bank]), [["A", 12, 20], ["B", 5, 0]]);
    assert.deepEqual(m.materials([a, b], "leather").map(e => e.id), [2318]);
    assert.deepEqual(m.materials([a, b], "2770").map(e => e.total), [3]);
    console.log("Alts skill-ups and materials passed.");
}
