const assert = require("node:assert/strict");
const {spawn,execFileSync} = require("node:child_process");
const {once} = require("node:events");
const {mkdtemp,rm,writeFile} = require("node:fs/promises");
const {join} = require("node:path");
const {tmpdir} = require("node:os");
const {createInterface} = require("node:readline");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

(async () => {
    const scratch=await mkdtemp(join(tmpdir(),"fcc-connected-"));
    const saved=join(scratch,"saved.lua");
    await writeFile(saved,`FCCDB={schemaVersion=2,characters={
      ["realm:4:Testname:5:FeralDruid"]={firstName="Feral",surname="Druid",name="Feral Druid",
      realm="Test",classFile="DRUID",level=60,capturedAt=${Math.floor(Date.now()/1000)},
      gameBuild="1.60.1.71139",equipment={{slot=16,itemID=18420,enchantID=321,suffixID=17}},
      talents={{nodeID=21,spellID=16934,rank=5}},talentStatus="ok"}}}`);
    const bridge=spawn(process.env.PYTHON || "python",["-m","local_bridge","--saved-variables",saved,"--port","0","--database",join(scratch,"shared.db")]);
    let browser;
    try {
        const [line]=await Promise.race([once(createInterface({input:bridge.stdout}),"line"),
            once(bridge,"exit").then(([code])=>{throw new Error("Bridge exited before readiness: "+code);})]);
        const url=line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium", args:["--no-sandbox"]});
        const page=await browser.newPage({viewport:{width:360,height:800}});
        const errors=[];page.on("pageerror",error=>errors.push(error.message));
        await page.goto(url+"/connected");
        await page.locator(".brief-row summary").filter({hasText:/Feral Druid.*Level 60/}).waitFor();
        await page.locator("#more-navigation summary").click();
        await page.getByRole("link",{name:"Agent Exchange",exact:true}).click();
        await page.getByRole("button",{name:"Advisor package",exact:true}).click();
        const transfer=page.getByRole("textbox",{name:"Exchange package"});
        const value=await transfer.inputValue();
        assert.match(value,/^FCC1:/);
        const packet=join(scratch,"advisor.txt");await writeFile(packet,value+"\n");
        assert.match(execFileSync(process.env.LUA||"texlua",["tests/advisor_spec.lua",packet],{encoding:"utf8"}),/round trip passed/);
        await page.getByRole("button",{name:"Agent Exchange JSON",exact:true}).click();
        const agentPackage=JSON.parse(await transfer.inputValue());
        assert.equal(agentPackage.snapshot.realm,"Test");
        assert.equal(agentPackage.snapshot.talents[0].spellID,16934);
        assert.equal(agentPackage.snapshot.goldCopper,undefined);
        const plan={schemaVersion:1,kind:"PersonalPlan",characterId:agentPackage.characterId,role:"bear",items:{220606:"target"}};
        await transfer.fill(JSON.stringify(plan));
        await page.getByRole("button",{name:"Import Personal Plan",exact:true}).click();
        await page.getByRole("button",{name:"Addon targets package",exact:true}).click();
        assert.equal(await transfer.inputValue(),"FCCPLAN1:220606=t");
        await page.locator("#more-navigation summary").click();
        await page.getByRole("link",{name:"Research",exact:true}).click();
        await page.getByRole("button",{name:/^Feral Bear/}).click();
        await page.getByText("Best gear for Feral Bear",{exact:true}).waitFor();
        await page.getByText(/^Earlier Feral studies/).click();
        await page.getByText("Latest Bear simulations",{exact:true}).waitFor();
        await page.getByText(/Effective Health/).first().waitFor({state:"attached"});
        await page.getByRole("button",{name:/^Feral Cat/}).click();
        await page.getByText("Best gear for Feral Cat",{exact:true}).waitFor();
        await page.getByText(/^Earlier Feral studies/).click();
        await page.getByText("817.1 DPS ± 0.37",{exact:true}).waitFor();
        await page.getByText("Idol of the Dream",{exact:true}).first().waitFor();
        await page.getByText("Raid boss · behind · 3 min",{exact:true}).first().waitFor();
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        await page.getByRole("link",{name:"Equipment",exact:true}).click();
        const slot=page.locator(".doll-slot button").first();
        await slot.click();
        await page.getByText(/random suffix is unresolved/).waitFor();
        await page.getByRole("button",{name:"Back to slots"}).click();
        assert(await slot.evaluate(el=>document.activeElement===el));
        await page.setViewportSize({width:1280,height:800});
        await page.getByRole("link",{name:"Equipment",exact:true}).click();
        await page.getByText(/random suffix is unresolved/).waitFor();
        assert.equal(await page.locator(".equipment-grid .doll-slot").count(),19);
        await page.getByRole("link",{name:"Talents",exact:true}).click();
        await page.getByText(/My talents · 0 \/ 5 \/ 0 · 5 of 51 points/).waitFor();
        await page.locator("#query").fill("Mr. Smite");
        await page.getByRole("button",{name:"Search",exact:true}).click();
        await page.getByRole("link",{name:"Smite's Mighty Hammer",exact:true}).click();
        await page.getByRole("heading",{name:"Smite's Mighty Hammer",exact:true}).waitFor();
        await page.goBack();
        await page.getByRole("heading",{name:"Search",exact:true}).waitFor();
        const estimate=await page.evaluate(()=>{
            const row={level:22,restedXP:0,xpMax:4000,isResting:true,capturedAt:1000};
            return [restedEstimate(row,1000+86400),restedEstimate(row,999),restedEstimate({...row,isResting:false},1000+86400),restedEstimate({...row,restedXP:undefined},1000+86400)];
        });
        assert.equal(Math.round(estimate[0].xp),600);
        assert.match(estimate[1].reason,/future/);
        // Outside a rest area with no configured rate: the measurement itself, as a lower bound.
        assert.equal(estimate[2].xp,0);
        assert.equal(estimate[2].growing,false);
        // No rested pool reported (the game returns nil when it is empty): a lower bound from zero.
        assert.equal(Math.round(estimate[3].xp),600);
        assert.equal(estimate[3].assumed,true);
        assert.deepEqual(errors,[]);
        console.log("Connected desktop/mobile and Advisor round trip passed");
    } finally { await browser?.close(); bridge.kill(); await rm(scratch,{recursive:true,force:true}); }
})().catch(error=>{console.error(error);process.exitCode=1;});
