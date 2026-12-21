const assert = require("node:assert/strict");
const {challenges,dungeonOptions,next,wellRestedRank}=require("../local_bridge/dashboard/briefing-model.js");

const criterion = {index:1,name:"Shadowfang Keep",assetID:4275,complete:false};
const challenge = {id:62031,name:"Novice Spelunker",points:1,complete:false,criteria:[criterion]};
const row = (id,level,ledger) => ({id,name:id,level,legacy:{hardcore:false,capturedAt:100,challenges:ledger}});
const main = row("main",24,[challenge]);
const alt = {...row("alt",20),quests:[{id:12,ready:true},{id:13,ready:false}],professions:[{name:"Enchanting",rank:140,maxRank:150}]};
const old = row("out of range",32);
const hc = {...row("hardcore",22),legacy:{hardcore:true,capturedAt:100}};
const names=rows=>dungeonOptions(rows).map(x=>x.character.name);
assert.deepEqual(names([main,alt,old,hc]),["main","alt"]);
assert.deepEqual(names([row("main",24,[{...challenge,criteria:[{...criterion,complete:true}]}]),alt,old]),[]);
assert.deepEqual(names([row("main",24,[{...challenge,criteria:[{...criterion,complete:null}]}]),alt,old]),[]);
assert.deepEqual(names([main,alt,{...old,legacy:{hardcore:false,capturedAt:50,challenges:[{...challenge,complete:true}]}}]),[]);
assert.equal(challenges([main,alt],alt).observedAt,100);
assert.equal(challenges([main,hc],hc).observedAt,null);

const data={profiles:row=>row===alt?{items:{10:"Target",11:"Owned"}}:{},
    itemLookup:id=>({name:`Item ${id}`,requiredLevel:20,routes:[{zone:"Shadowfang Keep"}]}),
    rested:row=>row===main?{xp:1000}:undefined,
    evidence:row=>row===alt?{dungeons:{"Shadowfang Keep":{minutes:[25,38],access:"confirmed",includesQueue:true,
        quests:[{id:12,name:"Ready quest"},{id:13,name:"Unfinished quest"}]}},crafting:{label:"Enchanting milestone",profession:"Enchanting",skill:150,complete:false,minutes:[45,55]}}
        :{killXPPerHour:[2000,3000],reputation:{label:"Finish a faction goal",remaining:900,complete:false,minutes:[30,37]}}};
const short=next([main,alt,old],data,20);
assert.equal(short.primary.kind,"rested");
assert(!short.candidates.some(x=>x.kind==="dungeon"&&x.character===alt));
const middle=next([main,alt,old],data,40);
assert.equal(middle.primary.kind,"dungeon");assert.equal(middle.primary.character,alt);
assert.deepEqual(middle.primary.goals,["Missing Novice Spelunker criterion","Loot target: Item 10","Quest ready: Ready quest"]);
assert.deepEqual(middle.primary.unknown,["Drop chance"]);
assert.notEqual(middle.alternative.criterion,middle.primary.criterion);
const long=next([main,alt,old],data,60);
assert(long.candidates.some(x=>x.kind==="crafting"));
assert(long.candidates.some(x=>x.kind==="reputation"));
assert.equal(next([alt],{},20).primary,undefined);
assert.equal(wellRestedRank(main),undefined);
const allocation = allocations => ({...main, legacy:{...main.legacy, allocations}});
assert.equal(wellRestedRank(allocation([])),0);
assert.equal(wellRestedRank(allocation([{tree:"Adventure",rank:1}])),undefined);
assert.equal(wellRestedRank(allocation([{tree:"Adventure",spellID:1225478,rank:3}])),3);
const measuredOnly=next([{...main,legacy:undefined,restedXP:150}],{
    rested:()=>({measuredOnly:true}), evidence:()=>({killXPPerHour:[2000,3000]})
},20).primary;
assert.equal(measuredOnly.fit,"Duration unknown");
assert.deepEqual(measuredOnly.goals,["Last measured rested pool: 150 XP"]);
// With the shared catalog every unfinished challenge counts, aliases resolve to the catalog name,
// and evidence is keyed by that name.
const briefing=require("../local_bridge/dashboard/briefing-model.js");
const legacy=require("../local_bridge/dashboard/legacy-model.js");
briefing.useDungeonCatalog(legacy.dungeonCatalog(JSON.parse(require("node:fs").readFileSync(__dirname+"/../research/legacy-dungeons.json","utf8"))));
assert(briefing.dungeons().some(d=>d.name==="Gnomeregan"));
const adept=row("adept",30,[{id:5,name:"Adept Spelunker",points:1,complete:false,criteria:[{index:1,name:"Stormwind Stockade",complete:false},{index:2,name:"Gnomeregan",complete:true}]}]);
const options=briefing.dungeonOptions([adept],()=>({}),()=>undefined,()=>({dungeons:{"The Stockade":{access:"unavailable"}}}));
assert.deepEqual(options,[],"evidence under the catalog name marks the alias criterion unavailable");
const open=briefing.dungeonOptions([adept],()=>({}),()=>undefined,()=>({dungeons:{"The Stockade":{minutes:[30,40]}}}));
assert.deepEqual(open.map(x=>[x.title,x.duration]),[["The Stockade",[30,40]]]);
const shared = [adept, row("lower",24), row("upper",32), row("early",23), row("late",33), row("unknown",null), hc];
assert.deepEqual(names(shared),["adept","lower","upper"]);
const done = row("done",28,[{...adept.legacy.challenges[0],criteria:[{index:1,name:"The Stockade",complete:true}]}]);
assert.deepEqual(names([...shared,done]),[],"a completed alias applies across characters on the same ruleset");
const runs = briefing.phoneRuns(shared,shared[1]);
assert.deepEqual(runs.now[0],{name:"The Stockade",low:24,high:32,characters:[shared[1],adept,shared[2]],missing:true});
assert(runs.now.some(d=>!d.missing),"ordinary runs remain visible");
assert(runs.next.length && runs.next.every(d=>d.low>24 && !d.characters.includes(shared[1])));
const future = briefing.phoneRuns(shared,shared[3]).next.find(d=>d.name==="The Stockade");
assert.deepEqual(future.characters,[adept,shared[1],shared[2]]);
assert(future.missing);
assert(!briefing.phoneRuns([...shared,done],adept).now.some(d=>d.missing));
assert.deepEqual(briefing.phoneRuns(shared,shared[5]),{now:[],next:[]});
const isolated = {level:24};
assert(briefing.phoneRuns([...shared,isolated,{level:24}],isolated).now.every(d=>!d.missing && d.characters.length===1));
briefing.useDungeonCatalog(legacy.dungeonCatalog({dungeons:[{name:"No range"},{name:"Invalid",low:42,high:30}]}));
assert.deepEqual(briefing.phoneRuns(shared,adept),{now:[],next:[]});
console.log("Briefing model passed: cross-character and ruleset sharing, unknown and complete criteria, overlapping loot and quest evidence, 20/40/60 comparisons.");
