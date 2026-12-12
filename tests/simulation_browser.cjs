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
        const packet=await page.locator("article:has(h3:text-is('Latest result')) .sim-addon textarea").inputValue();
        assert(await page.locator("article:has(h3:text-is('Latest result')) .sim-addon button.primary").isVisible());
        assert.match(packet,/^FCCSIM1;ctx=.*;t=050021-53200032123012125001-055;r=.*\b16934:5:Ferocity,/);
        assert.match(packet,/;e=v0\.0\.0;d=\d{4}-\d\d-\d\d$/);
        // Stat weights on the observed gear, with a Pawn scale.
        await page.getByLabel("Goal").selectOption("weights");
        await page.getByLabel("Accuracy").selectOption("5000");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')) .sim-weights").waitFor({timeout:60000});
        assert.match(await page.locator(".sim-weights tbody tr").first().innerText(),/^Crit rating\s+1\.60/);
        const pawn=await page.locator("article:has(h3:text-is('Latest result')) .sim-addon textarea").last().inputValue();
        await page.getByText("Equipment page and Item Library now rate items with these weights").waitFor();
        const weightsPacket=await page.locator("article:has(h3:text-is('Latest result')) .sim-addon textarea").first().inputValue();
        assert.match(weightsPacket,/^FCCSIM1;ctx=Cat  raid boss.*;t=050021-53200032123012125001-055;e=v0\.0\.0;d=[\d-]+;w=0:0\.500,1:1\.000,14:0\.400,17:1\.200,18:1\.600,19:0\.000,21:0\.000$/);
        if(process.env.LUA) {
            const check=join(scratch,"check-w.lua");
            await writeFile(check,`local f=setmetatable({},{__index=function() return function() end end}) function CreateFrame() return f end
local ns={} for _,file in ipairs({"TalentTrees","TalentPlan","ResearchUI"}) do assert(loadfile("addon/ForeverCommandCenter/"..file..".lua"))("FCC",ns) end
local b=assert(ns.parseSimBuild(${JSON.stringify(weightsPacket)})) assert(b.weights[18]==1.6) print("lua ok")`);
            assert.match(require("node:child_process").execFileSync(process.env.LUA,[check],{encoding:"utf8"}),/lua ok/);
        }
        await page.evaluate(()=>{location.hash="#equipment";});
        await page.locator(".doll-score").waitFor();
        assert.match(await page.locator(".doll-score").innerText(),/^\d+ gear points · Cat weights/);
        assert(await page.locator(".doll-points").count()>=1);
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
local ns={} for _,file in ipairs({"TalentTrees","TalentPlan","ResearchUI"}) do assert(loadfile("addon/ForeverCommandCenter/"..file..".lua"))("FCC",ns) end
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
        // A Druid's newer Balance scale drives gear points until Feral weights are simulated again.
        await page.getByRole("combobox",{name:/^Class/}).selectOption("DRUID");
        await page.getByRole("combobox",{name:/^Spec and build/}).selectOption("balance");
        await page.getByLabel("Goal").selectOption("weights");
        await page.getByLabel("Accuracy").selectOption("5000");
        await page.getByRole("button",{name:"Run simulation"}).click();
        await page.locator("article:has(h3:text-is('Latest result')):has-text('Balance: raid boss') .sim-weights").waitFor({timeout:60000});
        await page.getByText("Equipment page and Item Library now rate items with these weights").waitFor();
        assert.match(await page.locator("article:has(h3:text-is('Latest result'))").innerText(),/compared with one point of Spell damage/);
        await page.evaluate(()=>{location.hash="#equipment";});
        await page.locator(".doll-score").waitFor();
        assert.match(await page.locator(".doll-score").innerText(),/gear points · Balance weights/);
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
