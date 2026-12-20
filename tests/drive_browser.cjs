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
                const meta={modifiedTime:"2026-01-01T10:00:00Z",version:mode==="ready"?"2":"3"};
                const data={version:1,channel:mode==="wrong"?"other":channel,characters:[{name:"Test Druid",classFile:"DRUID",id:"name:4:TestDruid",level:36,capturedAt:1700000500,equipment:[{slot:1,itemID:18420}]}]};
                return route.fulfill({headers,json:url.searchParams.has("alt")?data:meta});
            }
            unexpected.push(url.origin);return route.abort();
        });
        const page=await ctx.newPage();
        page.setDefaultTimeout(30000);
        const box=page.locator("#drive-backup");
        await page.goto(home+"/connected");
        await box.locator("summary").click();
        await box.getByText("Connect Drive").click();
        await box.getByText("Level 36",{exact:false}).waitFor();
        assert.equal(page.url(),home+"/connected");
        assert.equal(await page.evaluate(()=>current().level),34);
        assert.equal(await page.evaluate(()=>JSON.stringify(localStorage).includes("synthetic")),false);
        assert(await box.evaluate(e=>e.getBoundingClientRect().right<=innerWidth));
        if(process.env.FCC_DRIVE_SHOT)await box.screenshot({path:process.env.FCC_DRIVE_SHOT});
        await box.locator("input").check();
        online=false;
        await page.reload();
        await box.getByText("Drive checked.").waitFor();
        assert.equal(auth,2);
        for(const m of ["wrong","offline","denied"]){
            mode=m;
            await box.getByRole("button",{name:"Refresh Drive"}).click();
            await box.getByText("Could not refresh",{exact:false}).waitFor();
            await box.getByText("Level 36",{exact:false}).waitFor();
        }
        mode="decline";
        await page.reload();
        await box.getByText("Drive access expired",{exact:false}).waitFor();
        assert.equal(auth,3);
        await box.getByText("Level 36",{exact:false}).waitFor();
        const previous=reads;
        mode="broad";
        await page.reload();
        await box.getByText("Drive access expired",{exact:false}).waitFor();
        assert.equal(auth,4);
        assert.equal(reads,previous);
        await page.goto(home+"/connected#access_token=synthetic&state=wrong&expires_in=3600&scope="+scope);
        await page.reload();
        await box.getByText("Level 36",{exact:false}).waitFor();
        assert.equal(reads,previous);
        assert.deepEqual(unexpected,[]);
        console.log("Drive phone checks passed");
    } finally {pc.kill();await browser?.close();await rm(dir,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
