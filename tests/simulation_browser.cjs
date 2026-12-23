// Browser check of the desktop Simulation page with a stand-in simulator (Linux/macOS).
const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {mkdtemp,rm,writeFile,chmod,readFile,readdir} = require("node:fs/promises");
const {join,resolve} = require("node:path");
const {tmpdir} = require("node:os");
const {createInterface} = require("node:readline");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

(async () => {
    const scratch=await mkdtemp(join(tmpdir(),"fcc-sim-"));
    const saved=join(scratch,"saved.lua");
    await writeFile(saved,`FCCDB={schemaVersion=2,characters={
      ["realm:4:Testname:5:FeralDruid"]={firstName="Feral",surname="Druid",name="Feral Druid",
      realm="Test",classFile="DRUID",level=60,capturedAt=${Math.floor(Date.now()/1000)},
      gameBuild="1.60.1.71139",equipment={{slot=1,itemID=226792,enchantID=1508},{slot=16,itemID=18420,enchantID=321}},
      talents={{nodeID=21,spellID=16934,rank=5}},talentStatus="ok"}}}`);
    const cli=join(scratch,"wowsimcli");
    const python=process.env.PYTHON || "python3";
    await writeFile(cli,`#!/bin/sh\nexec ${python} ${resolve("tests/fixtures/fake_wowsimcli.py")} "$@"\n`);
    await chmod(cli,0o755);
    const bridge=spawn(python,["-m","local_bridge","--saved-variables",saved,"--port","0","--database",join(scratch,"shared.db"),"--wowsimcli",cli]);
    let browser;
    try {
        const [line]=await once(createInterface({input:bridge.stdout}),"line");
        const url=line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium",args:["--no-sandbox"]});
        const page=await browser.newPage({viewport:{width:1280,height:900}});
        const errors=[];page.on("pageerror",error=>errors.push(error.message));
        // The real upstream release must not make every synthetic v0.0.0 job stale.
        await page.route("**/api/v1/sim/status", async route=>{
            const response=await route.fetch(), json=await response.json();
            json.freshness={latestEngine:"v0.0.0"};
            await route.fulfill({response,json});
        });
        await page.goto(url+"/connected#simulation");
        await page.getByText(/Ready · wowsimcli v0.0.0-test/).waitFor();
        // The page redraws once the character snapshot arrives; observed gear becomes the default.
        await page.waitForFunction(()=>[...document.querySelectorAll("select")].some(s=>s.value==="observed"));
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.getByRole("heading",{name:"Latest result"}).waitFor({timeout:20000});
        await page.getByText(/Observed gear of Feral Druid/).waitFor();
        await page.getByLabel("Goal").selectOption("compare");
        await page.getByLabel("Talent builds, one per line").fill("050021-53200032123012125001-055\n050021-532000321230121251-055");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator(".sim-running").waitFor();
        await page.locator("article:has(h3:text-is('Latest result')) .sim-table tbody tr").nth(1).waitFor({timeout:30000});
        await page.getByText("Earlier results (1)").waitFor();
        await page.locator("article:has(h3:text-is('Latest result'))").getByText("Show the talents of each build").click();
        await page.locator(".sim-talent.on").first().waitFor();
        const handoff=page.locator("article:has(h3:text-is('Latest result')) .sim-addon");
        const savePlan=handoff.locator("button.primary");
        assert(await savePlan.isVisible());
        assert.equal(await savePlan.innerText(),"Save plan for Feral Druid");
        const manual=handoff.locator("details").filter({has:page.locator("textarea")});
        await manual.locator("summary").click();
        assert(await manual.locator("textarea").isVisible());
        const packet=await manual.locator("textarea").inputValue();
        assert.match(packet,/^FCCSIM1;ctx=.*;t=050021-53200032123012125001-055;r=.*\b16934:5:Ferocity,/);
        assert.match(packet,/;e=v0\.0\.0;d=\d{4}-\d\d-\d\d$/);
        // A leveling character can follow a level-60 plan, but observed gear belongs to its owner.
        assert.deepEqual(await page.evaluate(()=>{
            const row=current();
            const job={modelLevel:60,specId:"cat",classFile:"DRUID",gearSource:"observed",observedLevel:60,characterId:row.id};
            return [!simPlanReason(job,{...row,level:35}),
                !!simPlanReason(job,{...row,id:"realm:4:Elsename:5:FeralDruid"}),
                !!simPlanReason(job,{...row,classFile:"MAGE"})];
        }),[true,true,true]);
        // The optimizer shown after a search has a separate manual packet with thresholds.
        const optimizer = await page.evaluate(()=>{
            const host=document.createElement("div");
            const build={talents:"050021-53200032123012125001-055",thresholds:{"Bite energy target":35}};
            simAddonBlock(host,{trees:[]},{contextLabel:"Cat",classFile:"DRUID",gearSource:"reference"},build);
            return [host.querySelector("summary").textContent, host.querySelector("textarea").value];
        });
        assert.match(optimizer[0],/rotation thresholds/);
        assert.match(optimizer[1],/;th=Bite energy target=35/);
        const originalWeights=await page.evaluate(()=>profile().statWeights);
        await savePlan.click();
        await page.waitForURL("**#talents/DRUID");
        assert.equal(await page.evaluate(()=>profile().talentPlans?.DRUID?.talents),"050021-53200032123012125001-055");
        assert.deepEqual(await page.evaluate(()=>profile().statWeights),originalWeights);
        await page.evaluate(()=>{location.hash="#simulation";});
        await savePlan.waitFor();
        const beforeCancel=await page.evaluate(()=>profile().talentPlans.DRUID);
        const cancel=page.waitForEvent("dialog").then(async dialog=>{
            assert.match(dialog.message(),/Replace the saved talent plan for Feral Druid/);
            await dialog.dismiss();
        });
        await page.locator("article:has(h3:text-is('Latest result')) .sim-table tbody tr").nth(1).getByText("Save plan").click();
        await cancel;
        assert.deepEqual(await page.evaluate(()=>profile().talentPlans.DRUID),beforeCancel);
        // Stat weights on the observed gear, with a Pawn scale.
        await page.getByLabel("Goal").selectOption("weights");
        await page.getByLabel("Accuracy").selectOption("5000");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')) .sim-weights").waitFor({timeout:60000});
        assert.match(await page.locator(".sim-weights tbody tr").first().innerText(),/^Crit rating\s+1\.60/);
        const pawn=await page.locator("article:has(h3:text-is('Latest result')) .sim-addon textarea").last().inputValue();
        const apply=page.getByRole("button",{name:/^Apply cat weights to/});
        await apply.waitFor();
        assert.equal(await page.evaluate(()=>activeWeights()),null);
        await apply.click();
        await page.getByText(/Cat weights in use for Equipment/).first().waitFor({timeout:5000});
        const weightsPacket=await page.locator("article:has(h3:text-is('Latest result')) .sim-addon textarea").first().inputValue();
        assert.match(weightsPacket,/^FCCSIM1;ctx=Cat  raid boss.*;t=050021-53200032123012125001-055;e=v0\.0\.0;d=[\d-]+;c=DRUID;spec=cat;level=60;owner=[0-9a-f]+;w=0:0\.500,1:1\.000,14:0\.400,17:1\.200,18:1\.600,19:0\.000,21:0\.000$/);
        if(process.env.LUA) {
            const check=join(scratch,"check-w.lua");
            await writeFile(check,`local f=setmetatable({},{__index=function() return function() end end}) function CreateFrame() return f end
local ns={} for _,file in ipairs({"Style","TalentTrees","TalentPlan","ResearchUI"}) do assert(loadfile("addon/ForeverCommandCenter/"..file..".lua"))("FCC",ns) end
local b=assert(ns.parseSimBuild(${JSON.stringify(weightsPacket)})) assert(b.weights[18]==1.6) print("lua ok")`);
            assert.match(require("node:child_process").execFileSync(process.env.LUA,[check],{encoding:"utf8"}),/lua ok/);
        }
        await page.evaluate(()=>{location.hash="#equipment";});
        await page.locator(".doll-score").waitFor();
        assert.match(await page.locator(".doll-score").innerText(),/^\d+ gear points · Feral Cat/);
        assert(await page.locator(".doll-points").count()>=1);
        // Another build by hand: its built-in weights rank the gear, the choice is stored, Automatic brings Cat back.
        const build=page.locator(".guide-picker select");
        await build.selectOption("balance");
        await page.locator(".doll-score",{hasText:"gear points · Balance"}).waitFor();
        assert.match(await page.locator(".doll-character").innerText(),/Built-in Balance weights, your choice/);
        assert(await page.locator(".next-upgrades .lib-card").count()>=6);
        await page.waitForFunction(async()=>JSON.stringify(await (await fetch("/api/v1/sync")).json()).includes('"guide":"balance"'),null,{timeout:8000});
        await build.selectOption("");
        await page.locator(".doll-score",{hasText:"gear points · Feral Cat"}).waitFor();
        assert(await page.evaluate(()=>{
            const weights=activeWeights(), unknown={itemID:18420,slot:16,suffixID:999999};
            return wornScore(unknown,weights)===null && wornScore({itemID:9999999},weights)===null &&
                !upgradeFor(18420,weights,[{...unknown,itemID:9999999}]) &&
                !canScore(18420,unknown.suffixID);
        }));
        // Same name is insufficient, and an approved Cat scale cannot cross roles or levels.
        assert.deepEqual(await page.evaluate(()=>{
            const row=current(), p=profile(), id=row.id;
            const job={id:"test",modelLevel:60,specId:"cat",classFile:"DRUID",gearSource:"observed",observedLevel:60,characterId:id};
            const checks=[simWeightReason(job,row,false)===""];
            row.id="realm:4:Elsename:5:FeralDruid";
            checks.push(!activeWeights() && !!simWeightReason(job,row,false));
            row.id=id;
            p.role="bear"; checks.push(!activeWeights() && !!simWeightReason(job,row,false));
            p.gearSpec="cat"; checks.push(!activeWeights()); delete p.gearSpec;
            p.role="cat"; row.level=24;
            checks.push(!activeWeights() && !!simWeightReason(job,row,false));
            view.replaceChildren(); equipmentPage();
            // Below 60 the build's built-in weights rank the gear, never the ones simulated at 60.
            checks.push(gearWeights().personal!==true && document.querySelector("#view").innerText.includes("Built-in Feral Cat weights"));
            view.replaceChildren(); itemLibrary();
            checks.push(!document.querySelector('option[value="upgrade-now"]').parentElement.disabled && document.querySelector("#view").innerText.includes("points for Feral Cat"));
            row.level=60;
            return checks;
        }),[true,true,true,true,true,true,true]);
        await page.evaluate(()=>{location.hash="#simulation";});
        await page.locator("article:has(h3:text-is('Latest result')) .sim-weights").waitFor();
        assert.match(pawn,/^\( Pawn: v1: "FCC Cat raid": Class=Druid, Agility=1\.00, Strength=0\.50, Ap=0\.40, HitRating=1\.20, CritRating=1\.60 \)$/);
        assert.equal(await page.locator(".sim-stale").count(),0);
        // A result from an older simulator is marked out of date.
        const results=join(scratch,"simulation","results");
        for(const name of await readdir(results)) {
            const row=JSON.parse(await readFile(join(results,name),"utf8"));
            await writeFile(join(results,name),JSON.stringify({...row,engine:"v0.0.9"}));
        }
        await page.reload();
        await page.locator(".sim-stale").first().waitFor({state:"attached"});
        assert.match(await page.locator(".sim-stale").first().textContent(),/Simulated on wowsimcli v0\.0\.9; the simulator is now v0\.0\.0/);
        if(process.env.LUA) {
            const check=join(scratch,"check.lua");
            await writeFile(check,`local f=setmetatable({},{__index=function() return function() end end}) function CreateFrame() return f end
local ns={} for _,file in ipairs({"Style","TalentTrees","TalentPlan","ResearchUI"}) do assert(loadfile("addon/ForeverCommandCenter/"..file..".lua"))("FCC",ns) end
local b=assert(ns.parseSimBuild(${JSON.stringify(packet)})) assert(#b.ranks>10) print("lua ok")`);
            const out=require("node:child_process").execFileSync(process.env.LUA,[check],{encoding:"utf8"});
            assert.match(out,/lua ok/);
        }
        // Other classes: pick a class and build, run it with the preset gear and that class's talent trees.
        await page.getByRole("combobox",{name:/^Class/}).selectOption("MAGE");
        await page.getByRole("combobox",{name:/^Spec and build/}).selectOption("mage-fire");
        assert.equal(await page.getByLabel("Fight").inputValue(),"mage-fire-raid");
        assert.equal(await page.getByRole("combobox",{name:/^Gear/}).inputValue(),"reference");
        await page.getByText("Feral Druid is a Druid.").waitFor();
        await page.getByText(/Format: Arcane-Fire-Frost ranks/).waitFor();
        await page.getByLabel("Goal").selectOption("compare");
        const fire=await page.getByLabel("Talent builds, one per line").inputValue();
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')) .sim-table").waitFor({timeout:30000});
        await page.locator("article:has(h3:text-is('Latest result')) .fine-print").getByText(/^Fire: raid boss, 3 min · Preset gear/).waitFor();
        await page.locator("article:has(h3:text-is('Latest result'))").getByText("Show the talents of each build").click();
        assert.match(await page.locator("article:has(h3:text-is('Latest result')) .sim-tree h4").first().innerText(),/^Arcane · \d+/);
        assert(fire.length>0);
        await page.getByRole("combobox",{name:/^Class/}).selectOption("WARRIOR");
        await page.getByRole("combobox",{name:/^Spec and build/}).selectOption("protection-warrior");
        await page.getByLabel("Goal").selectOption("single");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')):has-text('Protection Warrior: tanking a boss') .sim-table th:text-is('DTPS')").waitFor({timeout:30000});
        // A newer Balance result must be explicitly confirmed, even for the same Druid.
        await page.getByRole("combobox",{name:/^Class/}).selectOption("DRUID");
        await page.getByRole("combobox",{name:/^Spec and build/}).selectOption("balance");
        await page.getByLabel("Goal").selectOption("weights");
        await page.getByLabel("Accuracy").selectOption("5000");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')):has-text('Balance: raid boss') .sim-weights").waitFor({timeout:60000});
        const balance=page.getByRole("button",{name:/^Apply balance weights to/});
        await balance.waitFor();
        assert.equal(await page.evaluate(()=>activeWeights().scope.spec),"cat");
        await page.route("**/api/v1/operations",route=>route.fulfill({status:409,json:{error:"Test conflict"}}));
        await balance.click();
        await page.getByText(/Could not confirm weights.*Test conflict/).waitFor({timeout:5000});
        assert.equal(await page.evaluate(()=>activeWeights().scope.spec),"cat");
        await page.unroute("**/api/v1/operations");
        await balance.click();
        await page.getByText(/Balance weights in use for Equipment/).first().waitFor({timeout:5000});
        assert.match(await page.locator("article:has(h3:text-is('Latest result'))").innerText(),/compared with one point of Spell damage/);
        await page.evaluate(()=>{location.hash="#equipment";});
        await page.locator(".doll-score").waitFor();
        assert.match(await page.locator(".doll-score").innerText(),/gear points · Balance/);
        assert(await page.evaluate(()=>recommendations().filter(r=>r.role).every(r=>r.role==="balance")),"no Cat research targets while comparing Balance");
        await page.evaluate(()=>{location.hash="#simulation";});
        await page.getByRole("combobox",{name:/^Class/}).waitFor();
        await page.getByLabel("Goal").selectOption("single");
        await page.getByRole("combobox",{name:/^Class/}).selectOption("DRUID");
        assert.equal(await page.getByRole("combobox",{name:/^Spec and build/}).inputValue(),"cat");
        if(process.env.SCREENSHOT) await page.screenshot({path:process.env.SCREENSHOT,fullPage:true});
        await page.setViewportSize({width:390,height:844});
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
        if(process.env.SCREENSHOT) await page.screenshot({path:process.env.SCREENSHOT.replace(".png","-phone.png"),fullPage:true});
        assert.deepEqual(errors,[]);
        console.log("Simulation page passed");
    } finally { await browser?.close(); bridge.kill(); await rm(scratch,{recursive:true,force:true}); }
})().catch(error=>{console.error(error);process.exitCode=1;});
