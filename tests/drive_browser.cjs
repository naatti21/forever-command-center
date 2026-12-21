// Synthetic HTTPS phone origin. All Google requests terminate in Playwright mocks.
// The separate briefing_browser suite covers the real offline service worker.
const assert=require("node:assert/strict");
const {spawn}=require("node:child_process");
const {mkdtemp,writeFile,rm}=require("node:fs/promises");
const {tmpdir}=require("node:os");
const {join}=require("node:path");
const {chromium}=require(process.env.PLAYWRIGHT_MODULE||"playwright");
(async()=>{
    const dir=await mkdtemp(join(tmpdir(),"drive-test-"));
    const saved=join(dir,"test.lua");
    await writeFile(saved,'FCCDB={schemaVersion=2,characters={["name:4:TestDruid"]={firstName="Test",surname="Druid",name="Test Druid",level=34,classFile="DRUID",capturedAt=1700000000}}}');
    const pc=spawn(process.env.PYTHON||"python3",["-um","local_bridge","--saved-variables",saved,"--database",join(dir,"db"),"--port","0"]);
    let browser;
    try {
        const base=await new Promise((resolve,reject)=>{
            pc.stdout.on("data",s=>{const m=String(s).match(/http:\/\/127\.0\.0\.1:\d+/);if(m)resolve(m[0]);});
            pc.once("exit",()=>reject(Error("bridge stopped")));
        });
        browser=await chromium.launch({executablePath:process.env.CHROMIUM_EXECUTABLE||"/usr/bin/chromium",args:["--no-sandbox"]});
        const ctx=await browser.newContext({viewport:{width:360,height:800},serviceWorkers:"block"});
        const home="https://pc.example.test", scope="https://www.googleapis.com/auth/drive.appdata";
        const channel="c".repeat(32),fileId="file_1",webClientId="mock.apps.googleusercontent.com";
        let mode="ready",online=true,auth=0,reads=0,unexpected=[];
        await ctx.route("**/*",async route=>{
            const request=route.request(), url=new URL(request.url());
            if(url.origin===home){
                if(!online && url.pathname.startsWith("/api/"))return route.abort();
                const response=await fetch(base+url.pathname+url.search);
                const headers=Object.fromEntries(response.headers);
                delete headers["content-length"];
                if(url.pathname==="/connected")headers["content-security-policy"]=headers["content-security-policy"].replace("connect-src 'self';","connect-src 'self' https://www.googleapis.com/drive/v3/files/;");
                if(url.pathname==="/api/v1/sync"){
                    const data=await response.json();
                    data.drive={state:"uploaded",channel,fileId,webClientId};
                    return route.fulfill({headers,json:data});
                }
                return route.fulfill({headers,status:response.status,body:Buffer.from(await response.arrayBuffer())});
            }
            if(url.origin==="https://accounts.google.com" && url.pathname==="/o/oauth2/v2/auth"){
                auth++;
                assert.equal(url.searchParams.get("scope"),scope);
                assert.equal(url.searchParams.get("redirect_uri"),home+"/connected");
                if(auth>1)assert.equal(url.searchParams.get("prompt"),"none");
                const state=url.searchParams.get("state");
                const hash=new URLSearchParams(mode==="decline"?{error:"access_denied",state}:{access_token:"synthetic",expires_in:"3600",scope:mode==="broad"?scope+" extra":scope,state});
                return route.fulfill({contentType:"text/html",body:'<script>location.replace('+JSON.stringify(home+"/connected#"+hash)+')</script>'});
            }
            if(url.origin==="https://www.googleapis.com" && url.pathname.startsWith("/drive/v3/files/")){
                if(request.method()==="HEAD")return route.fulfill({status:200});
                reads++;
                assert.equal(request.headers().authorization,"Bearer synthetic");
                assert.equal(url.pathname,"/drive/v3/files/"+fileId);
                const headers={"access-control-allow-origin":home};
                if(mode==="offline")return route.abort();
                if(mode==="denied")return route.fulfill({status:401,headers});
                const stamp=Math.floor(Date.now()/1000)-7200;
                const meta={modifiedTime:new Date((stamp+30)*1000).toISOString(),version:mode==="ready"?"2":"3"};
                const data={version:1,channel:mode==="wrong"?"other":channel,characters:[{name:"Test Druid",classFile:"DRUID",id:"name:4:TestDruid",level:36,capturedAt:stamp,equipment:[{slot:1,itemID:18420}],
                    xpMax:10000,restedXP:mode==="invalid"?-10:8200,isResting:true,legacy:{hardcore:false,capturedAt:stamp,allocations:[],
                        challenges:[{id:62031,name:"Spelunker",criteria:[{index:1,name:"Gnomeregan",complete:false}]}]}},
                    {name:"Alt Mage",classFile:"MAGE",id:"name:3:AltMage",level:35,capturedAt:stamp,equipment:[],xpMax:10000,restedXP:12200,isResting:false,legacy:{hardcore:false,capturedAt:stamp,allocations:[]}},
                    {name:"Max Priest",classFile:"PRIEST",id:"name:3:MaxPriest",level:60,capturedAt:stamp,equipment:[]}]};
                return route.fulfill({headers,json:url.searchParams.has("alt")?data:meta});
            }
            unexpected.push(url.origin);return route.abort();
        });
        const page=await ctx.newPage();
        page.setDefaultTimeout(30000);
        const box=page.locator(".phone-brief");
        const selected=box.locator(".phone-hero select");
        page.on("pageerror",error=>console.error(error.message));
        await page.goto(home+"/connected");

        await box.getByText("Connect Drive").click();
        await selected.locator("option:checked").filter({hasText:"Test Druid · L36"}).waitFor({state:"attached"});
        assert.equal(page.url(),home+"/connected");
        assert.equal(await page.evaluate(()=>current().level),34);
        assert.equal(await page.evaluate(()=>JSON.stringify(localStorage).includes("synthetic")),false);
        assert(await box.evaluate(e=>e.getBoundingClientRect().right<=innerWidth));
        assert.match(await box.locator(".phone-number").innerText(),/83% rested/);
        assert.match(await box.locator(".phone-runs").innerText(),/Legacy missing.*Test Druid.*Alt Mage/);
        assert.match(await box.locator(".phone-runs").innerText(),/Razorfen Downs/);
        assert.match(await box.locator(".phone-best").innerText(),/Alt Mage/);
        assert.match(await box.locator(".phone-rest").innerText(),/Max level/);
        assert.deepEqual(await page.evaluate(()=>{
            const older={...current(),capturedAt:100,level:25};
            const newer={...older,capturedAt:200,level:26,xpMax:9000,restedXP:8000};
            const merge=(pc,drive)=>phoneObservations([pc],{data:{characters:[drive]}})[0];
            const oldFormat=merge({...older,xpMax:10000,restedXP:3000},{...older,level:27,capturedAt:300});
            const local={...older,legacy:{hardcore:true,capturedAt:150,allocations:[]}};
            const remote={...older,legacy:{hardcore:false,capturedAt:160}};
            const twins=[older,{...older,id:"other-realm"}];
            return [merge(local,remote).legacy.hardcore,merge(local,remote).legacy.allocations===undefined,
                phoneName(twins,twins[0])!==phoneName(twins,twins[1]),merge(newer,older).source,merge(older,newer).source,oldFormat.level,!!briefRest(oldFormat).reason,
                merge({...newer,level:60},older).level];
        }),[false,true,true,"PC","Drive",27,true,60]);
        for (const width of [360,390]) {
            await page.setViewportSize({width,height:844});
            assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
            if(process.env.FCC_DRIVE_SHOT)await page.screenshot({path:process.env.FCC_DRIVE_SHOT+width+".png"});
        }
        await box.locator(".phone-best").click();
        await box.getByText("Outside rest area",{exact:true}).first().waitFor();
        assert.equal(await selected.inputValue(),"name:3:AltMage");
        assert.equal(await page.evaluate(()=>current().level),34);
        await page.evaluate(()=>chooseCharacter());
        assert.equal(await selected.inputValue(),"name:4:TestDruid");
        await box.getByText("Settings",{exact:true}).click();
        await page.locator("#drive-backup input").check();
        await page.locator("#drive-backup").getByText("Open Character Briefing").click();
        await box.waitFor();
        online=false;
        await page.goto(home+"/connected");
        await page.reload();
        await page.locator("#drive-backup").getByText("Drive checked.").waitFor({state:"attached"});
        assert.equal(auth,2);
        await page.locator("#anywhere-status").getByText("PC offline",{exact:false}).first().waitFor();
        if(process.env.FCC_DRIVE_SHOT)await page.screenshot({path:process.env.FCC_DRIVE_SHOT+"-pc-off.png"});
        for(const m of ["wrong","invalid","offline","denied"]){
            mode=m;
            await box.getByRole("button",{name:"Refresh Drive"}).click();
            await box.getByText(/Could not refresh|Sign in again/).waitFor();
            await selected.locator("option:checked").filter({hasText:"Test Druid · L36"}).waitFor({state:"attached"});
        }
        mode="decline";
        await page.reload();
        await page.locator("#drive-backup").getByText("Drive access expired",{exact:false}).waitFor({state:"attached"});
        assert.equal(auth,3);
        await selected.locator("option:checked").filter({hasText:"Test Druid · L36"}).waitFor({state:"attached"});
        const previous=reads;
        mode="broad";
        await page.reload();
        await page.locator("#drive-backup").getByText("Drive access expired",{exact:false}).waitFor({state:"attached"});
        assert.equal(auth,4);
        assert.equal(reads,previous);
        await page.goto(home+"/connected#access_token=synthetic&state=wrong&expires_in=3600&scope="+scope);
        await page.reload();
        await selected.locator("option:checked").filter({hasText:"Test Druid · L36"}).waitFor({state:"attached"});
        assert.equal(reads,previous);
        assert.deepEqual(unexpected,[]);
        console.log("Drive phone checks passed");
    } finally {pc.kill();await browser?.close();await rm(dir,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
