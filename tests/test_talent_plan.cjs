"use strict";
// Run from repository root: node tests/test_talent_plan.cjs
const assert = require("node:assert/strict");
const path = require("node:path");
const tp = require(path.resolve("local_bridge/dashboard/talent-plan.js"));
const data = require(path.resolve("local_bridge/dashboard/talent-trees.json"));
const cases = require(path.resolve("tests/fixtures/talent-order.json"));

assert.deepEqual(Object.keys(data.classes).sort(), ["DRUID", "HUNTER", "MAGE", "PALADIN", "PRIEST", "ROGUE", "SHAMAN", "WARLOCK", "WARRIOR"]);
for (const [cls, c] of Object.entries(data.classes)) {
    assert.equal(c.trees.length, 3, cls);
    for (const tree of c.trees) for (const t of tree.talents) {
        assert.ok(t.row >= 0 && t.row <= 6 && t.col >= 0 && t.col <= 3, `${cls} ${t.name} position`);
        assert.ok(t.max >= 1 && t.max <= 5, `${cls} ${t.name} max`);
        if (t.pre != null) assert.ok(tree.talents[t.pre].row <= t.row, `${cls} ${t.name} prerequisite above it`);
    }
}

const druid = data.classes.DRUID.trees;
const teemu = "050022-52200302123012125001-055";
const ranks = tp.decode(druid, teemu);
assert.equal(tp.total(ranks), 51);
assert.equal(tp.encode(ranks), teemu);
assert.deepEqual(tp.problems(druid, ranks), []);
assert.equal(tp.decode(druid, "9-9-9"), null);
assert.equal(tp.decode(druid, "0500220000000000000-5-5"), null, "too many talents for Balance");
assert.equal(tp.decode(druid, "1-1-1-1"), null);
assert.deepEqual(tp.decode(druid, ""), tp.empty(druid));
const feroOnly = tp.empty(druid); feroOnly[1][0] = 5;
assert.equal(tp.encode(feroOnly), "-5-", "every tree keeps its segment for the addon");
assert.equal(tp.encode(tp.empty(druid)), "");

// Buying follows the game's rules: 5 points per row in the tree, prerequisites maxed, 51 points.
const e = tp.empty(druid);
assert.equal(tp.canBuy(druid, e, 1, 0), true, "Ferocity is row 1");
assert.equal(tp.canBuy(druid, e, 1, 2), false, "Feral Swiftness needs 5 points");
e[1][0] = 5;
assert.equal(tp.canBuy(druid, e, 1, 2), true);
assert.equal(tp.canRefund(druid, e, 1, 0), true);
e[1][2] = 1;
assert.equal(tp.canRefund(druid, e, 1, 0), false, "Feral Swiftness would lose its row");
assert.equal(tp.canBuy(druid, ranks, 0, 0), false, "51 points spent");
const feralCharge = druid[1].talents.findIndex(t => t.name === "Feral Charge");
const withPre = druid[1].talents.findIndex(t => t.pre === feralCharge);
if (withPre >= 0) assert.match(tp.problems(druid, tp.decode(druid, "-" + "0".repeat(withPre) + "1"))[0] ?? "", /needs/);

// Learned ranks from a real Forever snapshot (level 29 druid, 1.60.1): spell ids match the trees.
const learned = tp.fromLearned(druid, [{spellID: 1223081, rank: 2}, {spellID: 16934, rank: 5}, {spellID: 17056, rank: 1},
    {spellID: 16929, rank: 3}, {spellID: 17002, rank: 2}, {spellID: 1238122, rank: 1}, {spellID: 16998, rank: 1}, {spellID: 17003, rank: 5}, {spellID: 1, rank: 1}]);
assert.equal(learned.matched, 8);
assert.equal(tp.total(learned.ranks), 20);
const plan = tp.order(druid, ranks, learned.ranks);
assert.equal(plan.start, 20);
assert.equal(plan.steps.length, 31);
assert.equal(plan.blocked, false);
const groups = tp.groups(druid, plan);
assert.equal(groups[0].name, "Savage Fury");
assert.equal(groups[0].firstPoint, 21);
assert.equal(groups.at(-1).lastPoint, 51);

// Shared cases with the addon (tests/talent_plan_spec.lua reads the same list).
for (const c of cases) {
    const trees = data.classes[c.class].trees;
    const p = tp.order(trees, tp.decode(trees, c.want), c.have ? tp.decode(trees, c.have) : null);
    assert.equal(p.steps.map(s => `${s.tree + 1}.${s.index + 1}`).join(" "), c.order, `${c.class} ${c.want}`);
    assert.equal(p.offPlan.length, c.offPlan);
    assert.equal(p.blocked, c.blocked);
    // Every step is a purchase the game allows at that moment.
    const state = c.have ? tp.decode(trees, c.have) : tp.empty(trees);
    for (const s of p.steps) { assert.ok(tp.canBuy(trees, state, s.tree, s.index)); state[s.tree][s.index]++; }
}
console.log("Talent plan tests passed");
