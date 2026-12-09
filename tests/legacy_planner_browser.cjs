const assert = require("node:assert/strict");
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const { createInterface } = require("node:readline");
const { mkdtemp, writeFile, rm } = require("node:fs/promises");
const { tmpdir } = require("node:os");
const { join } = require("node:path");

(async()=>{
    const scratch = await mkdtemp(join(tmpdir(),"fcc-legacy-browser-"));
    const saved = join(scratch,"saved.lua");
    await writeFile(saved, "FCCDB={schemaVersion=2,characters={}}");
    const bridge = spawn(process.env.PYTHON || "python3",["-m","local_bridge","--saved-variables",saved,"--port","0","--database",join(scratch,"test.db")]);
    let browser;
    try {
        const [line] = await Promise.race([once(createInterface({input:bridge.stdout}),"line"),
            once(bridge,"exit").then(([code])=>{throw new Error("Bridge failed: "+code);})]);
        const url = line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser = await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium",args:["--no-sandbox"]});
        const page = await browser.newPage({viewport:{width:320,height:844},hasTouch:true,isMobile:true});
        const errors = [];
        page.on("pageerror",error=>errors.push(error.message));
        await page.goto(url+"/legacy-planner#level=25&points=10");
        assert.equal(await page.getByLabel("Total eligible points (spent + available)").inputValue(),"10");
        await page.getByLabel("Goal").selectOption("reputation");
        await page.getByLabel("Total eligible points (spent + available)").fill("10");
        await page.getByRole("button",{name:"Compare allocations"}).click();
        await page.getByText("Scenario comparison complete.",{exact:true}).waitFor();
        await page.getByText("40 minutes saved vs. no perks",{exact:true}).waitFor();
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>document.documentElement.clientWidth),false);
        await page.getByLabel("Goal").selectOption("leveling");
        await page.getByLabel("Total eligible points (spent + available)").fill("1");
        await page.getByRole("button",{name:"Compare allocations"}).click();
        await page.getByText("Scenario comparison complete.",{exact:true}).waitFor();
        await page.getByText("Well Rested 1",{exact:true}).waitFor();
        await page.getByLabel("Measured minutes saved per Thrill rank").fill("1");
        await page.getByRole("button",{name:"Compare allocations"}).click();
        await page.getByText("Thrill of Adventure 1",{exact:true}).waitFor();
        await page.getByText("1 minute saved vs. no perks",{exact:true}).waitFor();
        assert.deepEqual(errors,[]);
        console.log("Legacy planner browser checks passed at 320px.");
    } finally {
        if (browser) await browser.close();
        bridge.kill();
        await rm(scratch,{force:true,recursive:true});
    }
})().catch(err=>{console.error(err);process.exitCode=1;});
