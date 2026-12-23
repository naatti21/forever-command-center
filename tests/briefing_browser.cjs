/* Optional dependency-free Chromium smoke test. Set FCC_CHROMIUM and FCC_PYTHON as needed. */
const assert = require("node:assert/strict");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const { cp, mkdir, mkdtemp, readFile, writeFile } = require("node:fs/promises");
const { join } = require("node:path");
const { tmpdir } = require("node:os");

const pause = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function until(check,label) {
    for(let i=0;i<100;i++){if(await check()) return;await pause(100);}
    throw Error(label);
}

(async()=>{
    const scratch=await mkdtemp(join(tmpdir(),"fcc-brief-fixture-"));
    // A WoW-like layout, so the bridge finds the addon folder and writes the saved talent plans there.
    const accountDir=join(scratch,"_forever_","WTF","Account","FIXTURE","SavedVariables"), addonDir=join(scratch,"_forever_","Interface","AddOns","ForeverCommandCenter");
    await mkdir(accountDir,{recursive:true});await mkdir(addonDir,{recursive:true});
    await writeFile(join(addonDir,"ForeverCommandCenter.toc"),`## Title: FCC fixture\n## Version: ${(await readFile("VERSION","utf8")).trim()}\nAppPlans.lua\n`);
    const save=join(accountDir,"ForeverCommandCenter.lua"), initial=Math.floor(Date.now()/1000)-30;
    await cp("local_bridge",join(scratch,"local_bridge"),{recursive:true});
    await cp("VERSION",join(scratch,"VERSION"));
    await cp("research",join(scratch,"research"),{recursive:true});
    const worker=join(scratch,"local_bridge","dashboard","sw.js");
    const currentWorker=await readFile(worker,"utf8");
    await writeFile(worker,currentWorker.replace(/const version="[^"]+"/,'const version="fcc-anywhere-previous-fixture"')
        .replace("await self.skipWaiting();",""));
    const fixture=complete=>`FCCDB={schemaVersion=2,characters={
        ["name:4:MainDruid"]={firstName="Main",surname="Druid",name="Main Druid",classFile="DRUID",raceName="Night Elf",level=24,
           xp=100,xpMax=5000,restedXP=250, isResting=true,capturedAt=${initial+(complete?2:0)},
           bags={capturedAt=${initial},used=1,slots=16,items={{id=2318,count=5,name="Light Leather"}}},
           recipes={Leatherworking={capturedAt=${initial},rank=40,maxRank=75,recipes={{name="Handstitched Leather Belt",difficulty="optimal",available=1}}}},
           legacy={capturedAt=${initial+(complete?2:0)},hardcore=false,allocations={},pointBudget=1,challenges={{id=62031,name="Novice Spelunker",points=1,criteria={{index=1,assetID=4275,name="Shadowfang Keep",complete=${complete}}}}}}},
        ["name:3:AltDruid"]={firstName="Alt",surname="Druid",name="Alt Druid",classFile="DRUID",level=20,capturedAt=${initial},legacy={capturedAt=${initial},hardcore=false},
           equipment={{slot=18,itemID=220606}},talents={{nodeID=21,spellID=16934,rank=5}},talentStatus="ok"},
        ["name:5:SpentDruid"]={firstName="Spent",surname="Druid",name="Spent Druid",classFile="DRUID",level=28,
           xp=3950,xpMax=5000,isResting=false,capturedAt=${initial},legacy={capturedAt=${initial},hardcore=false}},
        ["name:3:OldDruid"]={firstName="Old",surname="Druid",name="Old Druid",classFile="DRUID",level=35,capturedAt=${initial-7200},legacy={capturedAt=${initial-7200},hardcore=false}}
    },talentWindow={["name:3:AltDruid"]={status="ok",seenAt=${initial},frame=true,buttons=44,nodes=44,matched=44,total=44,marked=9,nextShown=true,next="Furor 2/5",class="DRUID"}}}`;
    await writeFile(save,fixture(false));
    const python=spawn(process.env.FCC_PYTHON||"python",["-m","local_bridge","--saved-variables",save,"--port","0","--database",join(scratch,"fixture.sqlite"),"--poll-interval","0.1"],{cwd:scratch});
    const launch=spawn(process.env.FCC_CHROMIUM||"chromium",["--headless=new","--no-sandbox","--disable-background-networking",
        "--no-first-run","--disable-gpu","--remote-debugging-port=0",`--user-data-dir=${join(scratch,"chrome")}`,"about:blank"]);
    let origin, debug, wire;
    python.stdout.on("data",row=>{origin??=String(row).match(/http:\/\/127\.0\.0\.1:\d+/)?.[0];});
    launch.stderr.on("data",row=>{debug??=String(row).match(/ws:\/\/127\.0\.0\.1:\d+/)?.[0];});
    try {
        await until(()=>origin&&debug,"Bridge or browser did not start");
        const [page]=await (await fetch(debug.replace(/^ws:/,"http:")+"/json/list")).json();
        wire=new WebSocket(page.webSocketDebuggerUrl);await once(wire,"open");
        const pending=new Map(), errors=[], outside=[];let seq=0;
        wire.onmessage=({data})=>{
            const r=JSON.parse(data);
            if(r.method==="Runtime.exceptionThrown") errors.push(r.params.exceptionDetails.text);
            if(r.method==="Network.requestWillBeSent"&&!r.params.request.url.startsWith(origin)) outside.push(r.params.request.url);
            if(!r.id) return;
            const job=pending.get(r.id);pending.delete(r.id);r.error?job.reject(r.error):job.resolve(r.result);
        };
        const send=(method,params={})=>new Promise((resolve,reject)=>{
            const id=++seq;pending.set(id,{resolve,reject});wire.send(JSON.stringify({id,method,params}));
        });
        const js=async (expression)=>{
            const result=await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
            if(result.exceptionDetails) throw Error("Browser evaluation failed: "+(result.exceptionDetails.exception?.description??result.exceptionDetails.text));
            return result.result.value;
        };
        const view=async needle=>{
            try { await until(()=>js(`document.querySelector('#view')?.innerText.includes(${JSON.stringify(needle)})`),needle); }
            catch { throw Error(`${needle}: ${await js("document.querySelector('#metadata')?.textContent")} ${errors.join(", ")}`); }
        };
        const mobile=()=>send("Emulation.setDeviceMetricsOverride",{width:390,height:844,deviceScaleFactor:1,mobile:false});
        await send("Page.enable");await send("Runtime.enable");await send("Network.enable");await mobile();
        await send("Page.navigate",{url:origin+"/connected"});
        await view("Character Briefing");await view("Shadowfang Keep");
        await until(()=>js("!document.querySelector('#addon-reload').hidden && document.querySelector('#addon-reload').innerText.includes('/reload')"),"No addon reload hint");
        await js("document.querySelector('#addon-reload button').click();true");
        assert(await js("document.querySelector('#addon-reload').hidden"));
        assert(await js("document.querySelector('#view h2').getBoundingClientRect().top<140"));
        assert(await js("!document.querySelector('nav a[href=\"#session\"]')"));
        assert(await js("document.documentElement.scrollWidth<=innerWidth"));
        for (const width of [360,390]) {
            await send("Emulation.setDeviceMetricsOverride",{width,height:800,deviceScaleFactor:1,mobile:false});
            assert(await js("document.documentElement.scrollWidth<=innerWidth && document.querySelectorAll('.brief-row').length===4 && document.querySelector('.brief-roster').getBoundingClientRect().bottom<document.querySelector('#tabs').getBoundingClientRect().top"));
            assert(await js(`document.querySelector('#primary-links [href="#equipment"]').getBoundingClientRect().height>=44`));
        }
        const candidates=await js("document.querySelector('.brief-run').innerText");
        for(const name of ["Main Druid L24","Alt Druid L20","Spent Druid L28"]) assert(candidates.includes(name),candidates);
        assert(!candidates.includes("Old Druid"),candidates);
        const selectedRun=await js("document.querySelector('.brief-run button').textContent");
        await js("document.querySelector('.brief-run button').click();true");
        await view("Main Druid L24");
        await until(()=>js("location.hash==='#legacy'"),"Briefing did not open the selected alt");
        assert.equal(await js("current().name+' L'+current().level+' · Legacy'"),selectedRun);
        await js("location.hash='#session';true");await view("Character Briefing");
        // A missing measurement outside an inn is not proof of an empty pool.
        const spent=await js("Array.from(document.querySelectorAll('.brief-row summary')).find(e=>e.textContent.includes('Spent Druid'))?.querySelector('.brief-rest-label').textContent");
        assert(/^Rested not reported$/.test(spent) && !spent.includes("0% rested"), "Spent rested label: "+spent);
        // Logged out in a rest area (inn, city or sleeping bag): the pool grows while offline.
        const parked=await js("Array.from(document.querySelectorAll('.brief-row summary')).find(e=>e.textContent.includes('Main Druid'))?.querySelector('.brief-rest-label').textContent");
        assert(/% rested ↑$/.test(parked), "Resting rested label: "+parked);
        // Rested is a share of the level as in game: full is 150%, a bigger measurement raises the cap.
        const labels=await js(`[1500,1700].map(r=>restLabel(restedEstimate({level:20,xpMax:1000,restedXP:r,isResting:true,capturedAt:1000},2000,{inn:0.05/8,cap:1.5})))
            .concat(restLabel(restedEstimate({level:20,xpMax:1000,restedXP:1200,isResting:true,capturedAt:1000},4600,{inn:0.05/8,cap:1.5}))).join("|")`);
        assert.equal(labels,"150% rested · full|≥ 170% rested|120% rested ↑");
        // The cap is only stated as certain when the rank is known and the measurement fits the model.
        const caps=await js(`[{capFraction:1.5},{capFraction:1.5,rankAssumed:true},{capFraction:1.7,capRaised:true}].map(capText).join("|")`);
        assert.equal(caps,"pool full at 150%|pool full at ≥ 150%|pool cap above 170%");
        // A rate or cap saved before 0.16.2 was final: Well Rested is not added on top of it again.
        const kept=await js(`(()=>{const saved=ui.rested, base=ui.restedBase;ui.rested={cap:1.8};delete ui.restedBase;
            const row={level:20,xpMax:1000,restedXP:1800,isResting:true,capturedAt:1000,legacy:{allocations:[{tree:"Adventure",rank:5,name:"Well Rested",spellID:1225478}]}};
            const a=briefRest(row,2000);ui.rested={};ui.restedBase={cap:1.5};const b=briefRest(row,2000);ui.rested=saved;ui.restedBase=base;
            return [a.capFraction,b.capFraction].map(x=>Math.round(x*100)).join("|");})()`);
        assert.equal(kept,"180|180");
        assert(await js("getComputedStyle(document.querySelector('#tabs')).position==='fixed'"));
        assert(await js("!document.querySelector('.brief-row[open]')"));
        await js("document.querySelector('#more-navigation summary').click();true");
        assert(await js("document.querySelector('#more-navigation').open"));
        await js("document.querySelector('#more-navigation summary').click();true");
        // A recent sync or a newer alt must not hide an older character's capture time.
        await js("Array.from(document.querySelectorAll('.brief-row summary')).find(e=>e.textContent.includes('Old Druid')).click();true");
        await until(()=>js("document.querySelector('#anywhere-status').textContent.includes('Old 2 h ago')"),"Selected character age missing");
        assert(await js("document.querySelector('#game-data-hint').innerText.includes('Sync')"));
        await js("location.hash='#equipment';true");await view("No equipment captured");
        assert(await js("!document.querySelector('.doll-slot') && document.documentElement.scrollWidth<=innerWidth"));
        await js("location.hash='#session';true");await view("Character Briefing");
        if(await js("document.querySelector('.brief-row[open] summary')?.textContent.includes('Alt Druid')")) {
            await js("Array.from(document.querySelectorAll('.brief-row summary')).find(e=>e.textContent.includes('Main Druid')).click();true");
            await until(()=>js("document.querySelector('.brief-row[open] summary')?.textContent.includes('Main Druid')"),"Mobile character did not switch");
        }
        await js("Array.from(document.querySelectorAll('.brief-row summary')).find(e=>e.textContent.includes('Alt Druid')).click();true");
        await until(()=>js("document.querySelector('.brief-row[open] summary')?.textContent.includes('Alt Druid')"),"Mobile character did not expand");
        assert(await js("document.querySelector('#anywhere-status').textContent.includes('Alt ') && document.querySelector('#game-data-hint').hidden"));
        await js("Array.from(document.querySelectorAll('#view summary')).find(e=>e.textContent==='Compare activities').click();true");
        assert(await js("document.querySelector('#view').innerText.includes('Top option')"));
        await js(`new Promise((resolve,reject)=>{
            const request=indexedDB.open('fcc-anywhere',1);
            request.onerror=()=>reject(request.error);
            request.onsuccess=()=>{
                const tx=request.result.transaction('state','readwrite'), store=tx.objectStore('state');
                const read=store.get('shared');
                read.onsuccess=()=>{
                    const state=read.result;
                    state.entities['retired-fixture']={kind:'session',key:'test',value:{objective:'Kept session'}};
                    state.queue.push({op:{kind:'session',key:'test',operationId:'fixture-draft',value:{objective:'Kept draft'}}});
                    store.put(state,'shared');
                };
                tx.oncomplete=()=>{request.result.close();resolve(true);};tx.onerror=()=>reject(tx.error);
            };
        })`);
        // Do not interrupt the initial asset pre-cache with a reload on slower machines.
        await until(()=>js("Boolean(navigator.serviceWorker.controller)"),"initial service worker not active");
        await send("Page.reload");await view("Shadowfang Keep");
        await until(()=>js("anywhere.archivedSessions()?.drafts.length===1"),"Old offline session draft was not archived");
        assert(await js("anywhere.archivedSessions().entities[0].value.objective==='Kept session' && !anywhere.pending().some(q=>q.op.kind==='session')"));
        await js("location.hash='#legacy';true");await view("Main Druid L24");await view("Alt Druid L20");
        assert(await js("!document.querySelector('#view').innerText.includes('Old Druid L35')"));
        // Roster "Play next": the character with a Legacy dungeon in range is suggested, without sideways scroll.
        await js("location.hash='#roster';true");await view("Play next");
        assert(await js("document.querySelector('.play-next').innerText.includes('Legacy: Shadowfang Keep fits your level')"));
        assert(await js("document.documentElement.scrollWidth<=innerWidth"));
        await js("location.hash='#professions';true");await view("Shared profession projects");
        // Skill-ups and the bags finder read the addon's recipe and bag captures.
        await view("Handstitched Leather Belt · can make 1");await view("Light Leather");
        assert(await js("document.documentElement.scrollWidth<=innerWidth"));
        await js("location.hash='#session';true");await view("Character Briefing");
        await until(()=>js("Boolean(navigator.serviceWorker.controller)"),"service worker not active");
        assert(await js("caches.has('fcc-anywhere-previous-fixture')"));
        await writeFile(worker,currentWorker);
        await js("navigator.serviceWorker.getRegistration().then(registration=>registration.update()).then(()=>true)");
        await until(()=>js("caches.has('fcc-anywhere-previous-fixture').then(found=>!found)"),"Updated PWA is still waiting for the old tab to close");
        await send("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
        await send("Page.reload");await view("Shadowfang Keep");
        await until(()=>js("document.querySelector('#game-data-hint').innerText.includes('reach your PC')"),"PC unreachable hint missing");
        await send("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1});
        // The character fetch fails once after the game file changed (slow phone link): the next sync must retry it.
        await js("anywhere.sync().then(()=>true)");
        const lastGood=await js("anywhere.lastSync()");
        await send("Network.setBlockedURLs",{urls:["*/api/snapshot"]});
        await writeFile(save,fixture(true));
        await pause(500);
        await js("anywhere.sync().then(()=>true)");
        assert(await js("!document.querySelector('.brief-legacy')?.innerText.includes('Complete')"));
        assert.equal(await js("anywhere.lastSync()"),lastGood,"partial sync advanced success time");
        assert(await js("anywhere.online() && snapshots.length===4 && document.querySelector('#game-data-hint').textContent.includes('character refresh failed')"));
        await send("Network.setBlockedURLs",{urls:[]});
        // A responding PC can still have no usable file. Keep the offline copy through every retry.
        assert(await js(`(async()=>{
            const original=window.fetch, shell=document.documentElement.dataset.fccVersion;
            try {
                document.documentElement.dataset.fccVersion="0.0.1";
                for(const [status,payload] of [[503,{}],[200,{status:"ready",snapshot:{characters:[]}}],
                        [200,{status:"ready",snapshot:{characters:[{}]}}]]) {
                    window.fetch=(url,options)=>url==="/api/snapshot"?Promise.resolve(Response.json(payload,{status})):original(url,options);
                    if(await anywhere.sync() || anywhere.snapshot().snapshot.characters.length!==4) return false;
                }
                return document.querySelector("#game-data-hint").textContent.includes("Versions differ");
            } finally {window.fetch=original;document.documentElement.dataset.fccVersion=shell;}
        })()`));
        assert.equal(await js("anywhere.lastSync()"),lastGood);
        await js("document.querySelector('#sync-now').click();true");
        await until(()=>js("document.querySelector('.brief-legacy')?.innerText.includes('Complete')"),"Completed criterion was not imported");
        assert(await js("!document.querySelector('#view').innerText.includes('Shadowfang Keep · missing account criterion')"));
        assert(await js("!document.querySelector('.brief-run')"),"A completed account run should disappear for all alts");
        await js("location.hash='#equipment';true");await view("Idol of the Dream");
        for(const width of [360,390]) {
            await send("Emulation.setDeviceMetricsOverride",{width,height:800,deviceScaleFactor:1,mobile:false});
            assert(await js("document.documentElement.scrollWidth<=innerWidth && document.querySelector('.doll-jump').offsetHeight>0"));
            await js("window.scrollTo(0,0);document.querySelector('.doll-jump').click();true");
            assert(await js("document.activeElement.matches('.doll-weapons')"),"Weapons jump did not move focus");
            await until(()=>js("document.querySelector('.doll-weapons').getBoundingClientRect().top<document.querySelector('#tabs').getBoundingClientRect().top"),"Weapons jump did not reveal the weapon slots");
        }
        await send("Emulation.setDeviceMetricsOverride",{width:1280,height:800,deviceScaleFactor:1,mobile:false});
        assert(await js("document.querySelectorAll('.equipment-grid .doll-slot').length===19 && !!document.querySelector('.equipment-grid .item-icon')"));
        assert(await js("!!document.querySelector('.doll-inspector .item-tooltip') && document.querySelectorAll('.doll-inspector .segmented button').length===4"));
        assert(await js(`[...slotUpgrades([], {w:{"3":1,"2":0.5}}, 60, {classFile:"MAGE",level:60}).values()].every(b=>{const r=items.get(b.id).raw;return !(r.armorType>1)&&(!r.classAllowlist?.length||r.classAllowlist.includes(8));})`),"A Mage must not get leather or Druid-only upgrades");
        assert(await js(`slotUpgrades([], {w:{"3":1}}, 56, {classFile:"DRUID",level:56}).get(16)?.id!==13385`),"An off-hand item must not be suggested for the main hand");
        assert(await js(`!slotUpgrades([{slot:16,itemID:18717}], {w:{"3":1}}, 60, {classFile:"DRUID",level:60}).has(17)`),"No off-hand suggestion next to a two-handed weapon");
        await js("location.hash='#talents';true");await view("Feral Combat");
        await view("Send to the game");
        await view("the talent window marked Furor 2/5 with the gold glow. FCC found 44 of 44 talents.");
        assert(await js(`talentWindowCheck({status:"ok",seenAt:1,offPlan:2,next:"Furor 2/5",buttons:40}).text.includes("respec is needed") && !talentWindowCheck({status:"ok",seenAt:1,offPlan:2,next:"Furor 2/5",buttons:40}).ok`),"A respec must not read as a pick in another tree");
        assert(await js("document.querySelectorAll('.tt-tree').length===3 && document.querySelectorAll('.tt-arrow').length>0"));
        // A saved plan goes to the addon folder by itself and the page says how to load it in game.
        await js("Array.from(document.querySelectorAll('.tt-detail button')).find(b=>b.textContent.startsWith('Edit by clicking')).click();true");
        await js("Array.from(document.querySelectorAll('.tt-cell')).find(e=>e.textContent.includes('Furor')).click();true");
        await until(async()=>(await readFile(join(addonDir,"AppPlans.lua"),"utf8").catch(()=>"")).includes('{k="name:3:AltDruid", c="DRUID", t="-51-", l="Edited plan", s='),"The saved plan did not reach AppPlans.lua");
        await js("anywhere.sync().then(()=>{location.hash='#session';return true})");await view("Character Briefing");
        await js("location.hash='#talents';true");await view("Ready for Alt Druid. In WoW press Sync in the FCC window");
        assert(await js("!document.querySelector('.tt-manual').open"),"Copy by hand stays closed when the PC delivers the plan");
        for (const width of [360,390]) {
            await send("Emulation.setDeviceMetricsOverride",{width,height:844,deviceScaleFactor:1,mobile:false});
            assert(await js("document.querySelector('.tt-send').getBoundingClientRect().right<=innerWidth"),"Plan delivery overflows at "+width);
        }
        await send("Emulation.setDeviceMetricsOverride",{width:1280,height:800,deviceScaleFactor:1,mobile:false});
        // A ready folder alone must never authorize loading another character's or an older save.
        await js(`window.realPlans=anywhere.gamePlans;
            anywhere.gamePlans=()=>{const p=profile().talentPlans.DRUID, r=[current().id,"DRUID",p.talents,p.savedAt];
              return {...realPlans(),receipts:["other","MAGE","-52-",p.savedAt-1].map((v,i)=>r.map((x,j)=>i===j?v:x))}};
            true`);
        await view("Waiting for the PC to write");
        assert(await js("!document.querySelector('.tt-send').innerText.includes('press Sync') && !document.querySelector('.tt-send').innerText.includes('gold glow')"));
        await js("anywhere.gamePlans=window.realPlans;true");
        await view("Ready for Alt Druid.");
        await js("window.previousCheck=current().talentWindow;current().talentWindow={status:'noapi',seenAt:profile().talentPlans.DRUID.savedAt+1};true");
        await view("the game's talent data could not be read");
        assert(await js("!document.querySelector('.tt-send').innerText.includes('In use in game')"));
        await js("current().talentWindow=window.previousCheck;true");
        await view("No game confirmation for this save yet.");
        // A draft kept only on this device (made before the first sync) is not claimed as sent.
        await js(`(()=>{const k=identity(current());ui.talentPlans={DRUID:state.profiles[k].talentPlans.DRUID};delete state.profiles[k].talentPlans.DRUID;location.hash='#session';return true})()`);await view("Character Briefing");
        await js("location.hash='#talents';true");await view("This plan is kept on this device only.");
        await js("Array.from(document.querySelectorAll('.tt-send button')).find(b=>b.textContent.startsWith('Save for')).click();true");
        await until(()=>js("anywhere.sync().then(()=>{location.hash='#talents/DRUID';return !anywhere.pending().length})"),"The draft was not saved to the profile");
        await js("location.hash='#session';true");await view("Character Briefing");
        await js("location.hash='#talents';true");await view("Ready for Alt Druid. In WoW press Sync in the FCC window");
        // Offline, a saved plan has not reached the PC: the page must not claim it was sent.
        await js("window.realOnline=anywhere.online;anywhere.online=()=>false;location.hash='#session';true");await view("Character Briefing");
        await js("location.hash='#talents';true");await view("Saved on this device. It goes to the game when this device reaches the PC again");
        assert(await js("document.querySelector('.tt-manual').open && !document.querySelector('.tt-send').innerText.includes('Ready for Alt Druid.')"),"Offline must open Copy by hand");
        // Back online with the page left open: the section updates by itself, without navigation.
        await js("anywhere.online=window.realOnline;true");
        await until(()=>js("document.querySelector('.tt-send').innerText.includes('Ready for Alt Druid.')"),"The send state did not refresh after reconnecting");
        await js("Array.from(document.querySelectorAll('.tt-detail button')).find(b=>b.textContent.startsWith('Editing')).click();true");
        await js("Array.from(document.querySelectorAll('.tt-cell')).find(e=>e.textContent.includes('Natural Reaction')).click();true");
        await view("Needs 25 points in Feral Combat");
        await js("location.hash='#dungeons';true");await view("Loot by dungeon");
        assert(await js("document.querySelectorAll('.dungeon-grid .dungeon-card').length>=5 && !!document.querySelector('.dungeon-icons .item-icon')"),"Dungeon card grid missing");
        await js("location.hash='#dungeons/Stratholme';true");await view("Baron Rivendare");
        assert(await js("!!document.querySelector('.dungeon-boss .lib-card') && document.querySelector('.dungeon-head').innerText.includes('Levels')"),"Dungeon detail missing");
        await js("location.hash='#dungeons/Scholomance';true");await view("Instructor Malicia");
        assert(await js("Array.from(document.querySelectorAll('.dungeon-boss .lib-card')).filter(e=>e.href.endsWith('#items/14637')).length>1"),"An item from several bosses must be listed under each");
        assert(await js(`!slotUpgradesAll([{slot:11,itemID:6693},{slot:12,itemID:17713}], {w:Object.fromEntries(Array.from({length:40},(_,i)=>[String(i),1]))}, {classFile:"DRUID",level:60}).has(17713)`),"A worn unique item must not be suggested again");
        assert(await js(`!slotUpgradesAll([{slot:16,itemID:1721},{slot:17,itemID:15931}], {w:{"0":1,"2":1,"3":1}}, {classFile:"DRUID",level:60}).has(18420)`),"A two-hander must also count the off-hand it replaces");
        await js("location.hash='#session';true");await view("Character Briefing");
        assert(await js("document.querySelectorAll('.brief-next .brief-next-card').length>=2"),"Briefing Up next cards missing");
        await js("location.hash='#patch';true");await view("What the latest Feral research changed");
        await until(()=>js("!!document.querySelector('.patch-hero .patch-tile') && document.querySelectorAll('.patch-list li .chip').length>3 && document.querySelectorAll('.patch-decision').length>3"),"Patch Intelligence layout missing");
        await js("current().gameBuild='1.59.0.1';location.hash='#patch/older';true");await view("older than the research");
        await js("current().gameBuild='1.99.0.1';location.hash='#patch';true");await view("newer than the research");
        await js("location.hash='#settings';true");await view("Rested XP estimate");
        assert(await js("document.querySelectorAll('.settings-card .form-grid input').length===3 && !!document.querySelector('.settings-card #sync-now')"),"Settings cards missing");
        await js("location.hash='#exchange';true");await view("Ask an agent");
        await js(`Array.from(document.querySelectorAll('button')).find(b=>b.textContent==="Agent Exchange JSON").click();true`);
        await until(()=>js("document.querySelector('.exchange-output textarea').value.includes('AgentExchangePackage')"),"Agent Exchange package not shown");
        await js("location.hash='#items';true");await view("Item Library");
        await until(()=>js("document.querySelectorAll('.lib-grid .lib-card').length>0 && document.querySelectorAll('.lib-quick .chip-button').length>5"),"Item Library grid missing");
        await js(`Array.from(document.querySelectorAll('.lib-quick .chip-button')).find(e=>e.textContent==="Trinket").click();true`);
        assert(await js("Array.from(document.querySelectorAll('.lib-card small')).every(e=>e.textContent.startsWith('Trinket'))"));
        await js(`Array.from(document.querySelectorAll('.lib-quick .chip-button')).find(e=>e.textContent==="All slots").click();true`);
        // Research covers every class: this Druid's own build first, then any other build with its own numbers.
        const chip=label=>js(`Array.from(document.querySelectorAll('.research-pick .chip-button')).find(e=>e.textContent.startsWith(${JSON.stringify(label)})).click();true`);
        await js("location.hash='#research';true");await view("Best gear for Feral");
        await chip("Feral Cat");await view("Best gear for Feral Cat");
        assert(await js("document.querySelectorAll('#view > .research-hero .budget-row').length===3 && !!document.querySelector('.research-gear .item-icon') && document.querySelectorAll('.slot-rank').length>=13 && document.querySelectorAll('.research-talents .worth-row').length>3"),"Research page incomplete");
        assert(await js("!/item #\\d/i.test(document.querySelector('#view').innerText)"),"Research items need names");
        for(const [cls,label] of [["WARRIOR","Protection"],["MAGE","Fire"],["PRIEST","Discipline"],["HUNTER","Survival"]]) {
            await js(`(()=>{const s=document.querySelector('.research-pick select');s.value=${JSON.stringify(cls)};s.dispatchEvent(new Event('change'));return true;})()`);
            await until(()=>js(`document.querySelector('.research-pick select')?.value===${JSON.stringify(cls)}`),cls+" not chosen");
            await chip(label);await view("Best gear for "+label);
            assert(!/\b(Cat|Bear|Feral|Mission)\b/.test(await js("document.querySelector('#view').innerText")),cls+" shows Feral research");
        }
        await js(`(()=>{const s=document.querySelector('.research-pick select');s.value="DRUID";s.dispatchEvent(new Event('change'));return true;})()`);
        await until(()=>js("document.querySelector('.research-pick select')?.value==='DRUID'"),"Druid not chosen");
        await chip("Feral Cat");await view("Best gear for Feral Cat");
        const summary=text=>js(`Array.from(document.querySelectorAll('#view summary')).find(e=>e.textContent.startsWith(${JSON.stringify(text)})).click();true`);
        await summary("Earlier Feral studies");await summary("Data files and exports");
        await view("Export Cat research weights for FLB");
        await summary("Export Cat research weights for FLB");
        await js(`Array.from(document.querySelectorAll('#view button')).find(e=>e.textContent==="Generate export").click();true`);
        await until(()=>js(`document.querySelector('#view textarea')?.value.includes('ExpertiseRating=0.47342114')`),"FLB export missing");
        await chip("Feral Bear");await view("Best gear for Feral Bear");
        const bearTalents=await js("workingAssets.get('builds').builds.bear.talentString");
        await js(`Array.from(document.querySelectorAll('#view button')).find(e=>e.textContent==="Simulate with my gear").click();true`);
        await until(()=>js(`location.hash==='#simulation' && document.querySelector('.sim-talents input')?.value===${JSON.stringify(bearTalents)}`),"Research build did not reach Simulation");
        assert.deepEqual(errors,[]);assert.deepEqual(outside,[]);
        console.log("Chromium passed: desktop/mobile, PWA update with old tab open, offline reload, native-style missing/completed fixture and no session navigation.");
    } finally {wire?.close();launch.kill();python.kill();}
})().catch(error=>{console.error(error);process.exitCode=1;});
