"use strict";
// Pure Legacy model: tree states, gates, prerequisites, challenge progress and dungeon matching.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const model = require("../local_bridge/dashboard/legacy-model.js");
const tree = JSON.parse(readFileSync(__dirname+"/../research/legacy-tree.json","utf8"));
const dungeons = JSON.parse(readFileSync(__dirname+"/../research/legacy-dungeons.json","utf8"));
const node = (state, key) => state.trees.flatMap(t => t.nodes).find(n => n.key === key);

// Unknown allocation: everything without a gate is open, gated perks are locked, nothing is spent.
let state = model.trees(tree, undefined, undefined);
assert.equal(state.observed, false); assert.equal(state.spent, null);
assert.equal(node(state,"well_rested").state, "open");
assert.deepEqual(node(state,"talented").reasons, ["Spend 5 more in Adventure","Needs Well Rested 5"]);

// Well Rested 5 opens Talented by both the gate and the prerequisite; a spell id wins over the name.
state = model.trees(tree, [{tree:"Adventure",nodeID:1,rank:5,spellID:1225478,name:"Lepo"},{tree:"Professions",nodeID:2,rank:1,name:"Working Overtime"}], 8);
assert.equal(state.spent, 6); assert.equal(state.free, 2);
assert.equal(node(state,"well_rested").state, "maxed");
assert.equal(node(state,"talented").state, "available");
assert.equal(node(state,"working_overtime").state, "partial");
assert.equal(node(state,"frequent_flier").state, "locked", "needs 10 in Adventure and Field Guide 3");
assert.equal(node(state,"bartering").state, "locked", "Professions has only 1 point");
assert.equal(state.trees.find(t=>t.id==="adventure").spent, 5);

// A known budget without observed allocations may already be spent: nothing is "available".
state = model.trees(tree, undefined, 8);
assert.equal(state.free, null); assert.equal(node(state,"well_rested").state, "open");

// No free points: requirements met but nothing to spend.
state = model.trees(tree, [{tree:"Adventure",nodeID:1,rank:5,name:"Well Rested"}], 5);
assert.equal(node(state,"talented").state, "open");

// A node FCC does not know stays visible and still counts toward the tree gate.
state = model.trees(tree, [{tree:"Resourcefulness",nodeID:9,rank:5,name:"Brand New Perk"}], 6);
assert.equal(state.unknown.length, 1); assert.equal(state.spent, 5);
assert.equal(node(state,"diplomat").state, "available");

// Every catalog prerequisite sits directly above its perk, so the connector line is straight.
for (const t of tree.trees) for (const perk of t.perks.filter(p=>p.requires)) {
    const req = t.perks.find(p=>p.key===perk.requires.perk);
    assert.equal(req.col, perk.col, perk.key); assert(req.gate < perk.gate, perk.key);
}

// Challenge progress and the overview.
const catalog = model.dungeonCatalog(dungeons);
const rows = [
    {key:"novice-spelunker",name:"Novice Spelunker",points:1,complete:false,criteria:[
        {index:1,name:"Shadowfang Keep",assetID:4275,complete:false},{index:2,name:"Wailing Caverns"},{index:3,name:"The Deadmines",complete:true}]},
    {key:"2",name:"Explorer",points:2,complete:false,criteria:[{index:1,name:"A",complete:true},{index:2,name:"B",complete:true},{index:3,name:"C",complete:false}]},
    {key:"3",name:"Done",points:1,complete:true,criteria:[{index:1,name:"X"}]},
    {key:"4",name:"Adept",points:1,complete:false,criteria:[{index:1,name:"Stormwind Stockade",complete:false},{index:2,name:"Zul’Farrak",complete:false}]},
];
assert.deepEqual(model.progress(rows[0]), {done:1,missing:1,unknown:1,total:3,ratio:1/3});
assert.equal(model.progress(rows[2]).done, 1, "a complete challenge counts every criterion");
const summary = model.overview(rows, catalog);
assert.equal(summary.complete, 1); assert.equal(summary.pointsEarned, 1); assert.equal(summary.pointsOpen, 4);
assert.deepEqual(summary.closest.map(r=>r.name), ["Explorer","Novice Spelunker"]);
assert.deepEqual(model.openDungeons(rows, catalog).map(d=>d.name), ["Shadowfang Keep","The Stockade","Zul'Farrak"],
    "missing criteria only, any challenge, aliases and typographic apostrophes");
assert.equal(model.dungeonCatalog(dungeons,{[model.dungeonKey("Shadowfang Keep")]:{low:18,high:22}}).find({name:"Shadowfang Keep"}).low, 18);
console.log("Legacy model passed: tree gates and prerequisites, unknown nodes, challenge progress, dungeon matching.");
