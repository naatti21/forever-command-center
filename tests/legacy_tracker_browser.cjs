const assert = require("node:assert/strict");
const {spawn} = require("node:child_process");
const {once} = require("node:events");
const {mkdtemp, rm, writeFile} = require("node:fs/promises");
const {join} = require("node:path");
const {tmpdir} = require("node:os");
const {createInterface} = require("node:readline");
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || "playwright");

(async () => {
    const scratch=await mkdtemp(join(tmpdir(),"fcc-legacy-browser-"));
    const saved=join(scratch,"saved.lua");
    const now=Math.floor(Date.now()/1000);
    await writeFile(saved,`FCCDB={schemaVersion=2,characters={
        ["name:4:VanuNaatti"]={firstName="Vanu",surname="Naatti",name="Vanu Naatti",classFile="DRUID",level=27,capturedAt=${now},
            legacy={capturedAt=${now},hardcore=false,pointBudget=3,allocations={{tree="Adventure",nodeID=110299,rank=1,name="Well Rested"}},
            challenges={{id=62031,name="Novice Spelunker",category="Dungeons",complete=false,points=1,
            criteria={{index=1,name="Shadowfang Keep",assetID=4275,complete=false},
                      {index=2,name="Wailing Caverns"},
                      {index=3,name="The Deadmines",complete=true}}}}}},
        ["name:4:VesiKirnu"]={firstName="Vesi",surname="Kirnu",name="Vesi Kirnu",classFile="MAGE",level=22,capturedAt=${now},
            legacy={capturedAt=${now},hardcore=false}},
        ["name:4:HardOnly"]={firstName="Hard",surname="Only",name="Hard Only",classFile="ROGUE",level=25,capturedAt=${now},
            legacy={capturedAt=${now},hardcore=true}},
        ["name:4:UnseEn"]={firstName="Unse",surname="En",name="Unse En",classFile="HUNTER",level=5,capturedAt=${now}},
    }}`);
    const bridge=spawn(process.env.PYTHON||"python3",["-m","local_bridge","--saved-variables",saved,"--port","0","--database",join(scratch,"shared.db"),"--poll-interval","0.1"]);
    bridge.stderr.pipe(process.stderr);
    let browser;
    try {
        const [line]=await Promise.race([once(createInterface({input:bridge.stdout}),"line"),
            once(bridge,"exit").then(([code])=>{throw new Error("Bridge failed: "+code);})]);
        const url=line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium",args:["--no-sandbox"]});
        for (const width of [320,390,1200]) {
            const context=await browser.newContext({viewport:{width,height:800}});
            const page=await context.newPage();
            const errors=[];page.on("pageerror",error=>errors.push(error.message));
            await page.goto(url+"/#legacy");
            const sfk=page.locator(".legacy-challenges").getByRole("listitem").filter({hasText:"Shadowfang Keep"});
            await sfk.getByText(/Vesi Kirnu L22/).waitFor();
            assert.match(await sfk.textContent(),/Missing.*20–30/);
            assert.match(await sfk.textContent(),/Vanu Naatti L27/);
            assert.doesNotMatch(await sfk.textContent(),/Hard Only|Unse En/);
            const wc=page.locator(".legacy-challenges").getByRole("listitem").filter({hasText:"Wailing Caverns"});
            assert.match(await wc.textContent(),/Unknown/);
            assert.doesNotMatch(await wc.textContent(),/In range|Suggested level/);
            await page.getByRole("button",{name:/^Well Rested, rank 1 of 5/}).waitFor();
            assert.equal(await page.locator(".legacy-tree").count(),3);
            assert.match(await page.locator(".legacy-tiles").textContent(),/1 \/ 3.*2 free to spend/);
            assert.match(await page.locator(".legacy-next").textContent(),/Shadowfang Keep.*Vanu Naatti L27.*Vesi Kirnu L22/);
            await page.getByRole("button",{name:/^Talented/}).click();
            assert.match(await page.locator(".legacy-node-detail").textContent(),/Locked: Spend 4 more in Adventure · Needs Well Rested 5/);
            await page.getByRole("button",{name:/^Talented/}).evaluate(node=>node.closest("article").contains(document.querySelector(".legacy-node-detail"))||
                getComputedStyle(document.querySelector(".legacy-tree-grid")).gridTemplateColumns.split(" ").length>1)
                .then(ok=>assert(ok,"phone details follow the tapped tree"));
            await page.getByText(/Last challenge import:/).waitFor();
            const optimizer=await page.getByRole("link",{name:"Compare Legacy ranks"}).getAttribute("href");
            assert.match(optimizer,/level=27&points=3.*rank_well_rested=1/);
            assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
            await page.locator("#character").selectOption({label:"Hard Only"});
            await page.getByText(/Challenge import unknown/).waitFor();
            assert.equal(await sfk.count(),0);
            if(width===320) {
                await page.locator("#character").selectOption({label:"Vanu Naatti"});
                await page.evaluate(()=>navigator.serviceWorker.ready.then(()=>true));
                await page.waitForFunction(()=>navigator.serviceWorker.controller!==null);
                await context.setOffline(true);
                await page.reload();
                await sfk.getByText(/Vesi Kirnu L22/).waitFor();
                await page.getByText(/^Offline ·/).first().waitFor();
            }
            assert.deepEqual(errors,[]);
            await context.close();
        }
        console.log("Legacy tracker: read-only game fixture, same rules for main/alt, Hardcore isolation, desktop and 320 px offline phone passed.");
    } finally {await browser?.close();bridge.kill();await rm(scratch,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
