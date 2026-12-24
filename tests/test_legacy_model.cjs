"use strict";
// Pure Legacy model: tree states, gates, prerequisites, challenge progress and dungeon matching.
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const model = require("../local_bridge/dashboard/legacy-model.js");
const tree = JSON.parse(readFileSync(__dirname+"/../research/legacy-tree.json","utf8"));
const dungeons = JSON.parse(readFileSync(__dirname+"/../research/legacy-dungeons.json","utf8"));
const node = (state, key) => state.trees.flatMap(t => t.nodes).find(n => n.key === key);

// A localised tooltip must still resolve by ID. Every shipped atlas cell is documented.
const perks=tree.trees.flatMap(t=>t.perks);
const atlas=JSON.parse(readFileSync(__dirname+"/../local_bridge/dashboard/legacy-icons.json","utf8"));
const sources=readFileSync(__dirname+"/../DATA_PROVENANCE.md","utf8").split("\n");
assert.equal(perks.length,21);
assert.equal(new Set(perks.map(p=>p.spellID)).size,perks.length);
assert.equal(new Set(Object.values(atlas).map(String)).size,perks.length);
for(const perk of perks) {
    assert(Number.isSafeInteger(perk.spellID));
    assert.deepEqual(model.matchAllocations(tree,[{spellID:perk.spellID,rank:1}]).ranks,{[perk.key]:1});
    const row=sources.find(line=>line.startsWith("| "+perk.name+" |"));
    assert(row?.includes("["+perk.spellID+"](https://")&&row.includes("[`"+perk.icon+"`](https://"),perk.name);
    const [x,y]=atlas[perk.icon];
    assert([x,y].every(n=>Number.isInteger(n)&&n>=0&&n%56===0));
}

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
assert.equal(catalog.find({name:"Dalaran"}).name,"City of Dalaran");
assert.equal(catalog.find({name:"Shaper's Terrace"}).source,"preview");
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

// Account overview: each character's own points; free points first, unknown allocations last.
{
    const rows = [
        {name:"Spent", level:30, legacy:{pointBudget:2, allocations:[{tree:"Adventure", rank:2, spellID:1225478, name:"Well Rested"}], hardcore:false}},
        {name:"Unseen", level:40, legacy:{capturedAt:5}},
        {name:"Free", level:20, legacy:{pointBudget:3, allocations:[], hardcore:false, allocationCapturedAt:9}},
    ];
    const list = model.characters(tree, rows);
    assert.deepEqual(list.map(x => x.row.name), ["Free", "Spent", "Unseen"]);
    assert.equal(list[0].free, 3); assert.equal(list[0].observedAt, 9); assert.equal(list[0].ruleset, "Normal");
    assert.deepEqual(list[1].perks, [{key:"well_rested", rank:2, name:"Well Rested"}]);
    assert.equal(list[1].free, 0);
    assert.equal(list[2].observed, false); assert.equal(list[2].spent, null); assert.equal(list[2].ruleset, null);
    console.log("Legacy characters overview passed.");
}
{
    // Levelling suggestion: Well Rested until 5, then the next unlocked levelling perk; none at 60 or unobserved.
    const at = (level, allocations, budget) => model.characters(tree, [{name:"X", level, legacy:{pointBudget:budget, allocations}}])[0].next;
    assert.deepEqual(at(20, [], 1), {key:"well_rested", name:"Well Rested", rank:1, maxRank:5});
    assert.equal(at(20, [{tree:"Adventure", rank:2, spellID:1225478, name:"Well Rested"}], 2).rank, 3);
    assert.equal(at(20, [{tree:"Adventure", rank:5, spellID:1225478, name:"Well Rested"}], 6).key, "thrill_of_adventure");
    assert.equal(at(60, [], 1), null);
    assert.equal(at(20, undefined, 1), null);
    // A perk missing from the catalog is still listed as chosen.
    const odd = model.characters(tree, [{name:"Y", level:20, legacy:{pointBudget:5, allocations:[{tree:"Adventure", nodeID:999, rank:5, name:"Brand New Perk"}]}}])[0];
    assert.deepEqual(odd.perks, [{key:null, rank:5, name:"Brand New Perk"}]);
}

// The suggested route, equal to the addon's (tests/legacy_tracker_spec.lua reads the same scenarios).
const routeData = JSON.parse(readFileSync(__dirname+"/../research/legacy-route.json","utf8"));
const alts = require("../local_bridge/dashboard/alts-model.js");
const classes = alts.CLASSES.map(file => ({file, name:alts.CLASS_NAMES[file]}));
const plans = {DRUID:["Leatherworking","Enchanting"], SHAMAN:["Herbalism","Alchemy"], MAGE:["Tailoring","Engineering"], WARRIOR:["Mining","Blacksmithing"]};
const planned = file => plans[file] ?? [];
const fixture = __dirname+"/fixtures/legacy-route.txt";
const cases = [], kept = [];
for (const line of readFileSync(fixture,"utf8").split(/\r?\n/)) {
    const [word,...rest] = line.split(" "), last = cases.at(-1);
    if (word === "earned" || word === "step" || word === "later") { last.expect.push(line); continue; }
    if (line) kept.push(line);
    if (word === "case") cases.push({line, rows:[], people:[], expect:[]});
    else if (word === "char") {
        const [name,classFile,level,...more] = rest, person = {name, classFile, level:Number(level), professions:[], legacy:{}};
        for (const [key,value] of more.map(x => x.split("="))) {
            if (key === "budget") person.legacy.pointBudget = Number(value);
            else person.professions.push({name:key, rank:Number(value), maxRank:300});
        }
        last.people.push(person);
    } else if (word === "done" || word === "open") last.rows.push({name:rest.join(" "), points:1, complete:word === "done", criteria:[]});
}
const routeLines = c => {
    const r = model.route(routeData,c.rows,c.people,{classes,planned});
    const show = (word,step) => { const t = model.stepText(step); return `${word} ${step.name} | ${t.what} | ${t.cost}`; };
    return [`earned ${r.earned} need ${r.need}`, ...r.steps.map(s => show("step",s)), ...r.later.slice(0,6).map(s => show("later",s))];
};
if (process.argv.includes("--write")) {
    require("node:fs").writeFileSync(fixture, kept.map(line => {
        const next = kept[kept.indexOf(line)+1], c = cases.filter(x => kept.indexOf(x.line) <= kept.indexOf(line)).at(-1);
        return line + (c && (!next || next.startsWith("case ")) ? "\n"+routeLines(c).join("\n") : "");
    }).join("\n")+"\n");
} else for (const c of cases) assert.deepEqual(c.expect, routeLines(c), c.line);
assert.equal(cases.length, 4);
assert.equal(model.craftTitle(routeData,"Alchemy",225), "Expert Alchemist");
assert.equal(model.craftTitle(routeData,"Mining",150), null);
assert.equal(model.route(null,[],[]), null);
assert.equal(Math.round(model.levelHours(routeData,40,45)), 21);
