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
                      {index=3,name="The Deadmines",complete=true}}},
            {id=62032,name="Experienced Spelunker",category="Dungeons",complete=false,points=1,
            criteria={{index=1,name="City of Dalaran",complete=true},
                      {index=2,name="Blackfathom Deeps",complete=false},
                      {index=3,name="Crypt of Testing",complete=false}}}}}},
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
        for (const width of [320,1200]) {
            const context=await browser.newContext({viewport:{width,height:800}});
            const page=await context.newPage();
            const errors=[];page.on("pageerror",error=>errors.push(error.message));
            await page.goto(url+"/#legacy");
            const sfk=page.getByRole("listitem").filter({hasText:"Shadowfang Keep"});
            await sfk.getByText(/Vesi Kirnu L22/).waitFor();
            assert.match(await sfk.textContent(),/Missing.*20–30/);
            assert.match(await sfk.textContent(),/Vanu Naatti L27/);
            assert.doesNotMatch(await sfk.textContent(),/Hard Only|Unse En/);
            const wc=page.getByRole("listitem").filter({hasText:"Wailing Caverns"});
            assert.match(await wc.textContent(),/Not observed/);
            assert.doesNotMatch(await wc.textContent(),/In range|Suggested level/);
            await page.getByText(/Well Rested 1/).waitFor();
            await page.getByText(/Last challenge import:/).waitFor();
            assert.equal(await page.getByRole("link",{name:/Legacy simulation/}).getAttribute("href"),"/legacy-planner#level=27&points=3");
            assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
            if(width===1200) {
                // Any confirmed missing dungeon criterion is suggested to in-band characters, not only Shadowfang Keep.
                const ready=page.locator(".ready-now");
                assert.match(await ready.textContent(),/Vanu Naatti L27 · Shadowfang Keep, Blackfathom Deeps/);
                assert.match(await ready.textContent(),/Vesi Kirnu L22 · Shadowfang Keep/);
                assert.doesNotMatch(await ready.textContent(),/Vesi Kirnu L22 · [^\n]*Blackfathom/);
                await page.locator("#character").selectOption({label:"Vanu Naatti"});
                await page.goto(url+"/#command");
                const now=page.locator(".legacy-now");
                await now.getByText("Blackfathom Deeps",{exact:true}).waitFor();
                assert.match(await now.textContent(),/Shadowfang Keep · level 20–30 · missing from Novice Spelunker/);
                assert.match(await now.textContent(),/Blackfathom Deeps · level 24–32 · missing from Experienced Spelunker/);
                await page.goto(url+"/#legacy");
                // Master Spelunker is shown from the catalog before the game reports it.
                const master=page.locator(".spelunker").filter({hasText:"Master Spelunker"});
                assert.match(await master.textContent(),/Not observed.*intended for levels 46–60/);
                assert.match(await master.textContent(),/The Shaper's Terrace · Not observed/);
                const crypt=page.getByRole("listitem").filter({hasText:"Crypt of Testing"});
                await crypt.getByText("Set a level range to get suggestions").click();
                await crypt.getByLabel("From level").fill("25");
                await crypt.getByLabel("To level").fill("28");
                await crypt.getByRole("button",{name:"Save range"}).click();
                await page.locator(".ready-now").getByText(/Vanu Naatti L27 · .*Crypt of Testing/).waitFor();
                const bfd=page.getByRole("listitem").filter({hasText:"Blackfathom Deeps"});
                await bfd.getByText("Adjust level range").click();
                await bfd.getByLabel("From level").fill("30");
                await bfd.getByRole("button",{name:"Save range"}).click();
                await page.locator(".ready-now").getByText(/Later: Blackfathom Deeps \(30–32\)/).waitFor();
            }
            await page.locator("#character").selectOption({label:"Hard Only"});
            await page.getByText(/No challenge import for this selection/).waitFor();
            assert.match(await sfk.textContent(),/Not observed/);
            assert.doesNotMatch(await sfk.textContent(),/In range|Suggested level/);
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
