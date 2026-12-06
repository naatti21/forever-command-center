const assert=require("node:assert/strict");
const {spawn,execFileSync}=require("node:child_process");
const {once}=require("node:events");
const {mkdtemp,rm,writeFile,mkdir}=require("node:fs/promises");
const {join}=require("node:path");
const {tmpdir}=require("node:os");
const {createInterface}=require("node:readline");
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||"playwright");

(async()=>{
    const scratch=await mkdtemp(join(tmpdir(),"fcc-anywhere-"));
    const saved=join(scratch,"saved.lua");
    await writeFile(saved,`FCCDB={schemaVersion=2,characters={
        ["realm:4:Testname:5:FeralDruid"]={firstName="Feral",surname="Druid",name="Feral Druid",
        realm="Test",classFile="DRUID",level=22,xp=100,xpMax=5000,restedXP=250,isResting=true,
        capturedAt=${Math.floor(Date.now()/1000)},gameBuild="1.60.1.71139"}}}`);
    const args=["-m","local_bridge","--saved-variables",saved,"--port","0","--database",join(scratch,"shared.db"),"--poll-interval","0.1"];
    let bridge=spawn(process.env.PYTHON||"python3",args);
    bridge.stderr.pipe(process.stderr);
    let browser;
    try {
        const [line]=await Promise.race([once(createInterface({input:bridge.stdout}),"line"),
            once(bridge,"exit").then(([code])=>{throw new Error("Bridge failed: "+code);})]);
        const url=line.match(/http:\/\/127\.0\.0\.1:\d+/)[0];
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium",args:["--no-sandbox"]});
        const desktop=await browser.newContext({viewport:{width:1280,height:800}});
        const phone=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true});
        const d=await desktop.newPage(), p=await phone.newPage();
        const errors=[]; for(const page of [d,p]) page.on("pageerror",error=>errors.push(error.message));
        const login=async page=>{
            await page.goto(url+"/connected#session");
            await page.getByLabel("Session objective").waitFor();
            await page.getByText(/^Online · Last synchronized/).waitFor();
        };
        await d.addInitScript(()=>{
            const profiles={"[\"Test\",\"Feral\",\"Druid\"]":{role:"cat",items:{"18420":"Unknown"},prices:{Copper:12},decisions:{}}};
            localStorage.setItem("fcc.connected.v1",JSON.stringify({schemaVersion:1,profiles}));
            localStorage.setItem("fcc.unified.history.v1",JSON.stringify([{
                id:"[\"Test\",\"Feral\",\"Druid\"]",capturedAt:1700000000,facts:{level:12}
            }]));
        });
        await login(d);await login(p);
        d.on("dialog", dialog=>dialog.accept());
        await d.getByRole("link",{name:"Settings",exact:true}).click();
        await d.getByRole("button",{name:"Migrate this browser's v0.3 data"}).click();
        await d.getByText("1 profiles and 1 historical entries verified. Original browser data retained.").waitFor();
        const history=await (await d.request.get(url+"/api/v1/history")).json();
        assert.equal(history.legacyImported[0].facts.level,12);
        assert.equal(history.observed[0].level,22);
        await d.getByRole("link",{name:"Next Session",exact:true}).click();
        await p.evaluate(()=>navigator.serviceWorker.ready.then(()=>true));
        await p.waitForFunction(()=>navigator.serviceWorker.controller!==null);
        const plan="Check the next quest reward";
        await p.getByLabel("Session objective").fill(plan);
        await p.getByRole("button",{name:"Create session"}).click();
        await p.getByRole("heading",{name:plan}).waitFor();
        await p.getByRole("button",{name:"Sync now"}).click();
        await d.getByRole("button",{name:"Sync now"}).click();
        await d.getByRole("heading",{name:plan}).waitFor();
        await phone.setOffline(true);
        await p.reload();
        await p.getByRole("heading",{name:plan}).waitFor();
        await p.getByText(/^Offline ·/).first().waitFor();
        await p.getByLabel("New task").fill("Keep Bonecrusher");
        await p.getByRole("button",{name:"Add task"}).click();
        await p.getByText("Keep Bonecrusher",{exact:true}).waitFor();
        await p.reload();
        await p.getByText("Keep Bonecrusher",{exact:true}).waitFor();
        await phone.setOffline(false);
        await p.getByRole("button",{name:"Sync now"}).click();
        await d.getByRole("button",{name:"Sync now"}).click();
        await d.getByText("Keep Bonecrusher",{exact:true}).waitFor();

        const shot=process.env.FCC_SCREENSHOTS;
        if(shot) {
            await mkdir(shot,{recursive:true});
            await p.screenshot({path:join(shot,"phone-session.png"),fullPage:true});
            await d.screenshot({path:join(shot,"desktop-session.png"),fullPage:true});
        }
        await d.getByRole("button",{name:"Show addon import"}).click();
        const packet=d.getByLabel("Paste in /fcc session import");
        const file=join(scratch,"session.txt");await writeFile(file,(await packet.inputValue())+"\n");
        const output=execFileSync(process.env.LUA||"texlua",["tests/session_spec.lua",file],{encoding:"utf8"});
        await writeFile(saved,output);
        await d.waitForFunction(async()=> (await (await fetch("/api/v1/sync")).json()).entities.some(r=>
            r.kind==="session"&&r.value.tasks[0]?.status==="done"));
        await p.getByRole("button",{name:"Sync now"}).click();
        await p.getByText(/1\/1 done/).waitFor();

        await d.getByRole("button",{name:"Sync now"}).click();
        await d.getByText(/1\/1 done/).waitFor();
        await phone.setOffline(true);
        await d.getByLabel("Session notes").fill("Desktop edit");
        await d.getByRole("button",{name:"Save session notes"}).click();
        let written=false;
        for(let i=0;i<80&&!written;i++) {
            written=(await (await d.request.get(url+"/api/v1/sync")).json()).entities.some(r=>r.kind==="session"&&r.value.notes==="Desktop edit");
            if(!written) await new Promise(resolve=>setTimeout(resolve,50));
        }
        assert(written,"Desktop notes must be committed before reconnecting the phone");
        await p.getByLabel("Session notes").fill("Offline phone edit");
        await p.getByRole("button",{name:"Save session notes"}).click();
        await phone.setOffline(false);
        await p.getByRole("button",{name:"Sync now"}).click();
        await p.getByRole("heading",{name:"Pending conflict · session"}).waitFor();
        assert.equal(await d.evaluate(async()=> {
            const state=await (await fetch("/api/v1/sync")).json();
            return state.entities.find(r=>r.kind==="session").value.notes;
        }),"Desktop edit");
        await d.getByRole("button",{name:"Sync now"}).click();
        await d.waitForFunction(()=>Array.from(document.querySelectorAll("textarea")).some(x=>x.value==="Desktop edit"));

        await p.locator("#query").fill("Bonecrusher");
        await p.getByRole("button",{name:"Search",exact:true}).tap();
        await p.getByRole("link",{name:"Bonecrusher",exact:true}).tap();
        await p.getByRole("heading",{name:"Bonecrusher",exact:true}).waitFor();
        assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        if(shot) await p.screenshot({path:join(shot,"phone-item.png"),fullPage:true});
        assert.deepEqual(errors,[]);
        const address=new URL(url);
        const ended=once(bridge,"exit");bridge.kill();await ended;
        await p.goto(url+"/connected#session");
        await p.reload();
        await p.getByRole("heading",{name:plan}).waitFor();
        await p.getByText(/^Offline ·/).first().waitFor();
        args[args.indexOf("--port")+1]=address.port;
        bridge=spawn(process.env.PYTHON||"python3",args);
        bridge.stderr.pipe(process.stderr);
        await Promise.race([once(createInterface({input:bridge.stdout}),"line"),
            once(bridge,"exit").then(([code])=>{throw new Error("Bridge failed on restart: "+code);})]);
        await d.getByRole("button",{name:"Sync now"}).click();
        await d.getByText(/^Online · Last synchronized/).waitFor();
        assert.equal(await d.evaluate(async()=> {
            const response=await (await fetch("/api/v1/sync")).json();
            return response.entities.find(r=>r.kind==="session").value.notes;
        }),"Desktop edit");
        console.log("Offline phone startup, queue recovery, concurrent conflict, and Lua to SavedVariables to shared session passed.");
    } finally {await browser?.close();bridge.kill();await rm(scratch,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
