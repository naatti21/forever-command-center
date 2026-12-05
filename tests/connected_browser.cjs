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
    const bridge=spawn(process.env.PYTHON || "python",["-m","local_bridge","--saved-variables",saved,"--port","0"]);
    let browser;
    try {
        const [line]=await once(createInterface({input:bridge.stdout}),"line");
        const url=line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium", args:["--no-sandbox"]});
        const page=await browser.newPage({viewport:{width:360,height:800}});
        const errors=[];page.on("pageerror",error=>errors.push(error.message));
        await page.goto(url+"/connected");
        await page.getByText("Feral Druid · 60").waitFor();
        await page.getByRole("button",{name:"Settings / Integration",exact:true}).click();
        await page.getByRole("button",{name:"Advisor-paketti",exact:true}).click();
        const value=await page.getByRole("textbox",{name:"Siirtopaketti"}).inputValue();
        assert.match(value,/^FCC1:/);
        const packet=join(scratch,"advisor.txt");await writeFile(packet,value+"\n");
        assert.match(execFileSync(process.env.LUA||"texlua",["tests/advisor_spec.lua",packet],{encoding:"utf8"}),/round trip passed/);
        await page.getByRole("button",{name:"Agent Exchange JSON",exact:true}).click();
        const transfer=page.getByRole("textbox",{name:"Siirtopaketti"});
        const agentPackage=JSON.parse(await transfer.inputValue());
        assert.equal(agentPackage.snapshot.realm,"Test");
        assert.equal(agentPackage.snapshot.talents[0].spellID,16934);
        assert.match(agentPackage.researchVersion,/Mission 006/);
        const plan={schemaVersion:1,kind:"PersonalPlan",characterId:agentPackage.characterId,role:"bear",items:{220606:"target"}};
        await transfer.fill(JSON.stringify(plan));
        await page.getByRole("button",{name:"Tuo henkilökohtainen suunnitelma",exact:true}).click();
        await page.getByRole("button",{name:"Addonin tavoitepaketti",exact:true}).click();
        assert.equal(await transfer.inputValue(),"FCCPLAN1:220606=t");
        await transfer.fill(JSON.stringify({schemaVersion:1,kind:"AgentAnalysis",characterId:"realm:4:Testname:5:FeralDruid",analysis:"Fixture"}));
        await page.getByRole("button",{name:"Tuo agentin analyysi",exact:true}).click();
        assert.equal(JSON.parse(await transfer.inputValue()).confidence,"Estimate");
        await page.getByRole("button",{name:"Cat",exact:true}).click();
        await page.getByText("817,14 ± 0,37 DPS",{exact:true}).waitFor();
        await page.getByText("811,57 ± 0,37 DPS",{exact:true}).first().waitFor();
        await page.getByRole("heading",{name:/Idol of the Dream · raid-rear-180/}).waitFor();
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        await page.setViewportSize({width:1280,height:800});
        await page.getByRole("button",{name:"Bear",exact:true}).click();
        await page.getByRole("heading",{name:"Threat",exact:true}).waitFor();
        await page.getByText(/Effective Health/).first().waitFor();
        await page.getByRole("button",{name:"Gear Intelligence",exact:true}).click();
        await page.getByText(/Suffix #17.*Enchant #321/).waitFor();
        await page.getByText("Item name tai ID",{exact:true}).locator("input").fill("220606");
        await page.getByText(/Hahmon oma ammatti · Enchanting/).waitFor();
        assert.deepEqual(errors,[]);
        console.log("Connected desktop/mobile and Advisor round trip passed");
    } finally { await browser?.close(); bridge.kill(); await rm(scratch,{recursive:true,force:true}); }
})().catch(error=>{console.error(error);process.exitCode=1;});
