"use strict";
// Google returns the browser grant in a fragment. Strip it before the FCC router starts.
// No third-party script runs on the dashboard. Never pass a browser grant to the bridge.
const driveBackup = (() => {
    const scope = "https://www.googleapis.com/auth/drive.appdata";
    const requestKey = "fcc.drive.request", copyKey = "fcc.drive.latest";
    const autoKey = "fcc.drive.auto";
    let startup = location.pathname==="/connected" && !location.hash;
    const root = document.querySelector("#drive-backup");
    let grant, denied = false, channel, running, message = "", next = 0;
    const incoming = new URLSearchParams(location.hash.slice(1));
    if (incoming.has("access_token") || incoming.has("error")) {
        history.replaceState(null, "", "/connected");
        try {
            const req = JSON.parse(localStorage.getItem(requestKey));
            localStorage.removeItem(requestKey);
            const seconds = Number(incoming.get("expires_in"));
            if (req && incoming.get("state") === req.state && req.until > Date.now() &&
                incoming.get("access_token") && incoming.get("scope")===scope &&
                seconds > 0 && seconds <= 86400) {
                grant = {channel:req.channel, token:incoming.get("access_token"), until:Date.now()+seconds*1000-30000};
            } else denied = true;
        } catch { denied = true; }
        for (const key of [...incoming.keys()]) incoming.delete(key);
    }
    function authorize(config, silent=false) {
        const state = crypto.randomUUID();
        localStorage.setItem(requestKey, JSON.stringify({state,channel:config.channel,until:Date.now()+600000}));
        const query = new URLSearchParams({client_id:config.webClientId,redirect_uri:location.origin+"/connected",
            response_type:"token", scope, state});
        if (silent) query.set("prompt","none");
        location.assign("https://accounts.google.com/o/oauth2/v2/auth?"+query);
    }
    // Only on a clean launch after explicit opt-in. Avoid leaving the offline shell
    // when Android reports connectivity but the Drive host cannot be reached.
    async function resume(config) {
        try {
            if (!navigator.onLine || localStorage.getItem(autoKey)!==config.channel) return;
            const req=JSON.parse(localStorage.getItem(requestKey));
            if (req?.until > Date.now()) return;
            if (req) localStorage.removeItem(requestKey);
            await fetch("https://www.googleapis.com/drive/v3/files/",{
                method:"HEAD",mode:"no-cors",credentials:"omit",referrerPolicy:"no-referrer",
                cache:"no-store",signal:AbortSignal.timeout(2500)
            });
            if (channel===config.channel && !grant && !location.hash && !document.hidden &&
                localStorage.getItem(autoKey)===channel && !localStorage.getItem(requestKey)) authorize(config,true);
        } catch { /* Continue with the cached view. */ }
    }
    function validate(data, config) {
        if (data?.version !== 1 || data.channel !== config.channel || !Array.isArray(data.characters) ||
            !data.characters.length || data.characters.length > 200) return false;
        const ids = new Set();
        for (const r of data.characters) {
            if (!r || ![r.id,r.name,r.classFile].every(x=>typeof x==="string" && x.length && x.length<=512) ||
                ids.has(r.id) || !Number.isInteger(r.level) || r.level<1 || r.level>60 ||
                !Number.isSafeInteger(r.capturedAt) || r.capturedAt<=0 || r.capturedAt>Date.now()/1000+600 ||
                !Array.isArray(r.equipment) || r.equipment.length>19) return false;
            const integer=n=>Number.isSafeInteger(n) && n>=0;
            const optional=(x,fields,test)=>fields.every(k=>x[k]===undefined || test(x[k]));
            const bool=x=>typeof x==="boolean";
            const list=(a,test)=>a===undefined || (Array.isArray(a) && a.length<=100 && a.every(x=>x && test(x)));
            const entry=x=>optional(x,["name"],n=>typeof n==="string" && n.length<=512) &&
                optional(x,["complete"],bool) && optional(x,["id","assetID","index"],integer);
            const l=r.legacy;
            if (!optional(r,["restedXP","xp","xpMax"],integer) || !optional(r,["isResting"],bool) ||
                !optional(r,["xpStatus"],x=>x==="inconsistent")) return false;
            if (l!==undefined && (!l || !integer(l.capturedAt) || !optional(l,["hardcore"],bool) ||
                !optional(l,["challengeCapturedAt","allocationCapturedAt"],integer) ||
                !list(l.allocations,x=>x.spellID===1225478 && integer(x.rank)) ||
                !list(l.challenges,x=>integer(x.id) && entry(x) && list(x.criteria,entry)))) return false;
            ids.add(r.id);
            const slots = new Set();
            for (const e of r.equipment) {
                if (!Number.isInteger(e?.slot) || e.slot<1 || e.slot>19 || slots.has(e.slot) ||
                    !Number.isSafeInteger(e.itemID) || e.itemID<=0) return false;
                slots.add(e.slot);
            }
        }
        return true;
    }
    function cached(config) {
        try {
            const copy = JSON.parse(localStorage.getItem(copyKey));
            if (copy?.fileId === config.fileId && validate(copy.data,config)) return copy;
        } catch { /* Missing or unusable storage. */ }
    }
    async function read(config, authorization, query) {
        const response = await fetch("https://www.googleapis.com/drive/v3/files/"+config.fileId+"?"+query, {
            headers:{Authorization:"Bearer "+authorization.token}, cache:"no-store", credentials:"omit",
            redirect:"error", referrerPolicy:"no-referrer", signal:AbortSignal.timeout(8000)
        });
        if (response.status===401 || response.status===403) {grant=null;denied=true;}
        if (!response.ok || Number(response.headers.get("content-length"))>524288) throw Error();
        const text = await response.text();
        if (text.length>524288) throw Error();
        return JSON.parse(text);
    }
    async function download(config, authorization) {
        const meta = () => read(config,authorization,"fields=version,modifiedTime,trashed");
        const info = await meta();
        const uploaded = Date.parse(info.modifiedTime);
        if (info.trashed || !/^\d+$/.test(info.version) || !Number.isFinite(uploaded)) throw Error();
        const old = cached(config);
        if (old && old.version===info.version) return;
        const data = await read(config,authorization,"alt=media");
        if (!validate(data,config) || (await meta()).version!==info.version) throw Error();
        const prior = cached(config);
        if (prior && (BigInt(info.version)<BigInt(prior.version) || prior.data.characters.some(r=>
            !data.characters.some(n=>n.id===r.id && n.capturedAt>=r.capturedAt)))) throw Error();
        if (grant!==authorization || anywhere.drive()?.channel!==config.channel) return;
        localStorage.setItem(copyKey,JSON.stringify({data,fileId:config.fileId,version:info.version,uploaded}));
    }
    function draw(config, phone) {
        root.replaceChildren();
        const stamp = time=>new Date(time).toLocaleString("en");
        const states = {waiting:"Waiting for a saved character",pending:"Upload pending",error:"Upload failed. The PC will retry.",uploaded:"Uploaded"};
        const copy = cached(config);
        const box = element(root,"details","","settings-block");
        const title = phone ? "Drive backup · read only" : "Drive backup · "+(states[config.state] || "Waiting");
        element(box,"summary", title);
        box.open = phone && !anywhere.online();
        if (!phone) {
            if (config.uploadedAt) element(box,"p","Last upload · "+stamp(config.uploadedAt*1000));
            return;
        }
        if (!config.fileId) {element(box,"p","Open FCC with your PC online after the first upload.");return;}
        if (!grant) {
            element(box,"p",denied?"Drive access expired or was declined. Your last copy is unchanged.":"Connect your Google account to check for a newer copy.");
            const button=element(box,"button","Connect Drive","primary");
            button.onclick=()=>authorize(config);
        } else {
            const button=element(box,"button","Refresh Drive","secondary");
            button.disabled=Boolean(running);
            button.onclick=()=>{next=0;refresh();};
        }
        if (copy) {
            const label=element(box,"label","Try Google sign-in automatically on launch");
            const auto=element(label,"input");
            auto.type="checkbox";
            auto.checked=localStorage.getItem(autoKey)===config.channel;
            auto.onchange=()=>auto.checked ? localStorage.setItem(autoKey,config.channel) : localStorage.removeItem(autoKey);
            element(box,"p","This may open Google briefly. If your session expires, connect again.","fine-print");
        }
        if (message) element(box,"p",message,"fine-print");
        if (!copy) {element(box,"p","No Drive copy on this device yet.");return;}
        element(box,"p","Last Drive upload · "+stamp(copy.uploaded),"fine-print");
        linkTo(box,"Open Character Briefing","command");
        element(box,"button","Forget Drive copy","secondary").onclick=()=>{
            grant=null; localStorage.removeItem(copyKey); localStorage.removeItem(autoKey); message=""; previous=null; refresh();
        };
    }
    function briefing() {
        const config=anywhere.drive();
        if (location.protocol!=="https:" || !config) return null;
        return {copy:cached(config), message:denied && !grant ? "Sign in again to check for newer data." : message, granted:Boolean(grant), paired:Boolean(config.fileId),
            retry:()=>{ next=0; refresh(); }, connect:()=>authorize(config)};
    }
    let previous;
    function refresh() {
        const config=anywhere.drive();
        if (!config || config.state==="disabled") {
            if (channel) { grant=null; localStorage.removeItem(copyKey); localStorage.removeItem(autoKey); }
            if (channel && document.body.dataset.view==="command") queueMicrotask(render);
            channel=null; previous=null; root.hidden=true; root.replaceChildren(); return;
        }
        if (channel && channel!==config.channel) { localStorage.removeItem(copyKey); }
        channel=config.channel;
        const phone=location.protocol==="https:";
        root.toggleAttribute("data-phone",phone);
        if (grant && (grant.channel!==channel || grant.until<=Date.now())) grant=null;
        if (startup && phone && !grant && config.fileId) { startup=false; void resume(config); }
        if (phone && grant && config.fileId && !running && Date.now()>=next) {
            next=Date.now()+60000;
            message="Checking Drive…";
            running=download(config,grant).then(()=>{message="Drive checked.";},
                ()=>{message="Could not refresh Drive. Last good copy retained.";})
                .finally(()=>{running=null;previous=null;refresh();});
        }
        const signature=JSON.stringify([config,anywhere.online(),message,Boolean(grant)]);
        if (previous===signature) return;
        previous=signature;
        const open=root.querySelector("details")?.open;
        root.hidden=false;
        draw(config,phone);
        if (open || phone) root.querySelector("details").open=true;
        if (phone && document.body.dataset.view==="command") render();
    }
    return {refresh,briefing};
})();
