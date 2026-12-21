"use strict";

// Game data older than this gets a hint: click Sync in the FCC window in WoW (or go AFK in town) to save it.
const GAME_DATA_STALE=30*60;
function agoText(epoch, now=Date.now()/1000) {
    const s=Math.max(0,now-epoch);
    if(s<60) return "just now";
    if(s<5400) return Math.round(s/60)+" min ago";
    if(s<129600) return Math.round(s/3600)+" h ago";
    return Math.round(s/86400)+" days ago";
}
const anywhere = (() => {
    const initial = () => ({generation:null,cursor:0,entities:{},queue:[],snapshot:null,lastSync:null});
    let data=initial(), opening, syncing, online=false, tried=false, syncIssue="";
    const entityKey=(kind,key)=>JSON.stringify([kind,key]);
    const uuid=()=>crypto.randomUUID();
    function database() {
        opening ??= new Promise((resolve,reject)=>{
            const r=indexedDB.open("fcc-anywhere",1);
            r.onupgradeneeded=()=>r.result.createObjectStore("state");
            r.onsuccess=()=>resolve(r.result);
            r.onerror=()=>reject(r.error);
        });
        return opening;
    }
    function archiveSessions(state) {
        const entities=Object.entries(state.entities).filter(([,row])=>row.kind==="session");
        const queue=state.queue.filter(row=>row.op.kind==="session");
        if (!entities.length&&!queue.length) return;
        state.retiredSessions??={entities:[],drafts:[]};
        state.retiredSessions.entities.push(...entities.map(([,row])=>row));
        state.retiredSessions.drafts.push(...queue);
        for(const [key] of entities) delete state.entities[key];
        state.queue=state.queue.filter(row=>row.op.kind!=="session");
    }
    async function update(change) {
        const db=await database();
        return new Promise((resolve,reject)=>{
            const tx=db.transaction("state","readwrite");
            const store=tx.objectStore("state"), read=store.get("shared");
            let next, result;
            read.onsuccess=()=>{
                next=read.result??initial();
                try { archiveSessions(next); result=change(next); store.put(next,"shared"); }
                catch(error) { reject(error);tx.abort(); }
            };
            tx.oncomplete=()=>{data=next; displayStatus(); resolve(result);};
            tx.onabort=tx.onerror=()=>reject(tx.error??new Error("Offline storage failed."));
        });
    }
    function displayStatus() {
        const node=document.querySelector("#anywhere-status");
        if(!node) return;
        const blocked=data.queue.filter(x=>x.conflict).length;
        // A fresh capture from another alt says nothing about the selected character.
        const row=current(), now=Date.now()/1000;
        const captured=Number.isFinite(row?.capturedAt)&&row.capturedAt>0?row.capturedAt:null;
        const name=row?.firstName||row?.name;
        const synced=data.lastSync?Date.parse(data.lastSync)/1000:null;
        const stale=data.snapshot?.status==="stale" || (captured!=null && now-captured>=GAME_DATA_STALE);
        const shell=document.documentElement.dataset.fccVersion;
        const mismatch=shell && data.appVersion && shell!==data.appVersion;
        // Each part is its own span so the narrow phone header can drop "Online" (only "Offline" matters there).
        const plan=document.body.classList.contains("phone-plan");
        const parts=[[plan?(tried?(online?"PC online":"PC offline"):"Connecting…"):!tried?"Connecting…":online?"Online":"Offline",online&&!plan?"status-online":null],
            [data.queue.length?data.queue.length+" pending":null],
            [blocked?blocked+" conflict"+(blocked===1?"":"s"):null],
            [plan?null:row?name+" "+(captured?agoText(captured,now):"· time missing"):tried?"No character data":null],
            [plan?null:"PC sync "+(Number.isFinite(synced)?agoText(synced,now):"never")],
            [mismatch?"App "+shell+" · PC "+data.appVersion:"FCC "+shell]].filter(([text])=>text);
        node.replaceChildren(...parts.map(([text,cls],index)=>{
            const span=document.createElement("span");
            // The hidden "Online" carries its own separator, so the phone line starts cleanly.
            const lead=index>0&&!(index===1&&parts[0][1]);
            span.textContent=(lead?" · ":"")+text+(cls&&index<parts.length-1?" · ":"");
            if(cls) span.className=cls;
            return span;
        }));
        node.title=(captured!=null?"Game data saved "+new Date(captured*1000).toLocaleString("en")+". ":"")
            +(Number.isFinite(synced)?"Last synchronized with the PC "+new Date(synced*1000).toLocaleString("en")+". ":"")
            +"WoW saves game data on /reload, logout, or the Sync button in the FCC window; the addon also saves it when you are AFK in town.";
        // Offline only counts after a sync was tried, so the first paint does not flash a warning.
        const unreachable=tried&&!online&&!syncIssue;
        node.closest(".sync-banner")?.classList.toggle("stale",Boolean(stale||unreachable||syncIssue||mismatch));
        const reload=document.querySelector("#addon-reload");
        if(reload) {
            const installed=data.gamePlans?.installedVersion;
            reload.hidden=!(online && installed && data.gamePlans.status==="ready" && ui.dismissedAddon!==installed);
            if(!reload.hidden) {
                reload.querySelector("span").textContent="Addon "+installed+" installed. If WoW was open, press FCC Sync or type /reload out of combat.";
                reload.querySelector("button").onclick=()=>{
                    ui.dismissedAddon=installed;
                    reload.hidden=true;
                    persistUI();
                };
            }
        }
        const hint=document.querySelector("#game-data-hint");
        if(hint) {
            const advice=plan?syncIssue:unreachable?"Can't reach your PC. Is it on, with FCC running?"
                : syncIssue || (tried&&!row?"Log in to WoW and click Sync in FCC."
                    :row&&stale?"Log in as "+name+" and click Sync in FCC in WoW.":"");
            hint.textContent=[advice,mismatch?"Versions differ. Save edits and reload when connected.":""].filter(Boolean).join(" ");
            hint.hidden=!hint.textContent;
        }
    }
    async function api(path, body) {
        const response=await fetch("/api/v1/"+path,{cache:"no-store",signal:AbortSignal.timeout(6000),
            ...(body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json","X-FCC-Request":"1"},body:JSON.stringify(body)})});
        const payload=await response.json();
        if(!response.ok) throw Object.assign(new Error(payload.error??"Synchronization failed."),{status:response.status,current:payload.current});
        return payload;
    }
    function get(kind,key) {
        const row=data.entities[entityKey(kind,key)];
        const draft=data.queue.filter(x=>x.op.kind===kind&&x.op.key===key).at(-1);
        return draft?{kind,key,revision:row?.revision??0,value:draft.op.value,draft:draft.op.operationId}:row;
    }
    function values(kind) {
        const keys=new Set([...Object.values(data.entities),...data.queue.map(x=>x.op)].filter(x=>x.kind===kind).map(x=>x.key));
        return [...keys].map(key=>get(kind,key));
    }
    async function enqueue(kind,key,value,expected=get(kind,key)) {
        if (!["profile","account","project"].includes(kind)) throw new Error("This record type is archived.");
        const copy=structuredClone(value);
        await update(s=>{
            if(!s.generation) throw new Error("Complete the first online synchronization before editing.");
            const current=s.entities[entityKey(kind,key)];
            const predecessor=s.queue.filter(q=>q.op.kind===kind&&q.op.key===key).at(-1);
            if(predecessor ? predecessor.op.operationId!==expected?.draft
                : ((current?.revision??0)!==(expected?.revision??0) || expected?.draft)) {
                throw new Error("This plan changed elsewhere. Refresh it before editing.");
            }
            if(predecessor&&!predecessor.sent&&!predecessor.conflict) {
                predecessor.op.value=copy;
                return;
            }
            if(s.queue.length>=100) throw new Error("Sync or export pending work before adding more edits.");
            s.queue.push({dependsOn:predecessor?.op.operationId??null,op:{operationId:uuid(),generation:s.generation,
                kind,key,baseRevision:current?.revision??0,value:copy}});
        });
        if(navigator.onLine) void sync();
    }
    // Activating a scale is a deliberate online change. Do not replace a good local scale
    // with an optimistic draft if the PC rejects the profile or its revision has changed.
    async function confirmProfile(key, value, previous) {
        if (!online || !data.generation || get("profile", key)?.draft)
            throw new Error("Sync this profile with the PC before applying weights.");
        const generation = data.generation;
        const confirmed = await api("operations", {operationId:uuid(), generation, kind:"profile", key,
            baseRevision:previous?.revision ?? 0, value});
        await update(s => {
            const id = entityKey("profile", key);
            if (s.generation !== generation || (s.entities[id]?.revision ?? 0) > confirmed.revision ||
                s.queue.some(q => q.op.kind === "profile" && q.op.key === key))
                throw new Error("The profile changed during save. Sync to review the current weights.");
            s.entities[id] = confirmed;
        });
        applySharedProfiles();
    }
    async function pull() {
        const reply=await api("sync?after="+data.cursor+"&generation="+encodeURIComponent(data.generation??""));
        await update(s=>{
            if(reply.reset && s.generation!==reply.generation) {
                s.entities={};
                for(const q of s.queue) q.conflict={reason:"Database generation changed. Review your draft."};
            }
            if(s.generation===reply.generation && s.cursor>reply.cursor) return;
            for(const r of reply.entities) {
                const key=entityKey(r.kind,r.key);
                if((s.entities[key]?.revision??0)<=r.revision) s.entities[key]=r;
            }
            s.cursor=reply.cursor;s.generation=reply.generation;
            if(typeof reply.appVersion==="string"&&/^\d+\.\d+\.\d+$/.test(reply.appVersion)) s.appVersion=reply.appVersion;
            // Whether the PC hands saved talent plans to the addon (AppPlans.lua).
            const drive=reply.drive;
            if (drive?.state==="disabled") s.drive=null;
            else if (drive && /^[0-9a-f]{32}$/.test(drive.channel) &&
                /^[\w-]+\.apps\.googleusercontent\.com$/.test(drive.webClientId)) {
                const prior=s.drive?.channel===drive.channel ? s.drive : null;
                s.drive={channel:drive.channel,webClientId:drive.webClientId,state:drive.state,
                    uploadedAt:drive.uploadedAt || prior?.uploadedAt,
                    fileId:typeof drive.fileId==="string" && /^[\w-]+$/.test(drive.fileId) ? drive.fileId : prior?.fileId};
            }
            const plans=reply.gamePlans;
            s.gamePlans=plans&&["ready","waiting","no-addon","addon-update","error"].includes(plans.status)
                ?{status:plans.status,
                    receipts:plans.status==="ready" && Array.isArray(plans.receipts) ? plans.receipts.slice(0,200) : null,
                    installedVersion:plans.installedVersion===s.appVersion?s.appVersion:null,plans:Number.isInteger(plans.plans)?plans.plans:0,writtenAt:Number.isInteger(plans.writtenAt)?plans.writtenAt:null}:null;
            // Remember that the characters must be fetched until a fetch succeeds: the cursor has already
            // moved past this change, so a failed or timed-out fetch would otherwise never be retried.
            if(reply.observationsChanged) s.snapshotDue=true;
            if(s.snapshot && reply.bridge && reply.bridge.sourceModifiedAt!==s.snapshot.sourceModifiedAt) s.snapshotDue=true;
            if(s.snapshot && reply.bridge) {
                const state=reply.bridge.status==="unavailable"&&s.snapshot.snapshot?.characters?.length?"stale":reply.bridge.status;
                // Do not attribute a new file timestamp to yesterday's cached characters.
                if (!s.snapshotDue) s.snapshot={...s.snapshot,...reply.bridge,status:state};
            }
        });
        refreshShell();
        return reply;
    }
    async function transmit() {
        const attempted=new Set();
        for(;;) {
            const packet=await update(s=>{
                const q=s.queue.find(x=>!x.conflict&&!x.dependsOn&&!attempted.has(x.op.operationId));
                if(!q) return null;
                q.sent=true;return q.op;
            });
            if(!packet) break;
            attempted.add(packet.operationId);
            try {
                const confirmed=await api("operations",packet);
                await update(s=>{
                    const key=entityKey(confirmed.kind,confirmed.key);
                    if(s.generation!==packet.generation) return;
                    if((s.entities[key]?.revision??0)<=confirmed.revision) s.entities[key]=confirmed;
                    s.queue=s.queue.filter(q=>q.op.operationId!==packet.operationId);
                    for(const q of s.queue.filter(q=>q.dependsOn===packet.operationId)) {
                        q.dependsOn=null;q.op.baseRevision=confirmed.revision;
                    }
                });
            } catch(error) {
                if(error.status!==409&&error.status!==400) throw error;
                await update(s=>{
                    const q=s.queue.find(x=>x.op.operationId===packet.operationId);
                    if(q) q.conflict={reason:error.message,current:error.current??null};
                });
            }
        }
    }
    async function getSnapshot() {
        // Every character with gear, talents and Legacy: allow a slow phone connection more time than a sync.
        const response=await fetch("/api/snapshot",{cache:"no-store",signal:AbortSignal.timeout(20000)});
        if(!response.ok) throw new Error("Observations unavailable.");
        const payload=await response.json();
        const rows=payload.snapshot?.characters;
        if(!["ready","stale"].includes(payload.status) || !Array.isArray(rows) ||
            !rows.every(row=>typeof row?.id==="string" && typeof row.name==="string" && Number.isInteger(row.level)))
            throw new Error("Invalid character data.");
        await update(s=>{
            if(!rows.length && s.snapshot?.snapshot?.characters?.length)
                throw new Error("Empty character data.");
            s.snapshot=payload;
            s.snapshotDue=false;
        });
    }
    function sync() {
        if(syncing) return syncing;
        syncing=(async()=>{
            let stage="storage";
            try {
                await update(()=>{});
                stage="pc";
                await pull();
                await transmit();
                const reply=await pull();
                online=true;
                stage="characters";
                if(data.snapshotDue||!data.snapshot||data.snapshot.status!=="ready") await getSnapshot();
                stage="storage";
                // A successful plan pull alone says nothing about the character download.
                await update(s=>{s.lastSync=reply.syncedAt;});
                syncIssue="";
            } catch(error) {
                online=stage!=="pc" || Boolean(error.status);
                syncIssue=stage==="characters"?"PC connected · character refresh failed. Retry Sync."
                    :stage==="storage"?"Local storage failed. Check free space and retry."
                    :online?"PC responded but sync failed. Check access and retry.":"";
            }
            finally {
                tried=true;
                displayStatus();
                if(typeof applySharedProfiles==="function") applySharedProfiles();
            }
            return online && !syncIssue;
        })().finally(()=>{syncing=null;});
        return syncing;
    }
    async function discard(kind,key) {
        await update(s=>{s.queue=s.queue.filter(q=>q.op.kind!==kind||q.op.key!==key);});
        if(typeof applySharedProfiles==="function") applySharedProfiles();
    }
    return {get,values,enqueue,sync,api,discard,confirmProfile, pending:()=>data.queue, generation:()=>data.generation,
        archivedSessions:()=>data.retiredSessions,
        lastSync:()=>data.lastSync, snapshot:()=>data.snapshot && {...data.snapshot,...(online?{}:{status:"offline"})},
        load:()=>update(()=>{}), online:()=>online, displayStatus, appVersion:()=>data.appVersion??null,
        drive:()=>data.drive, gamePlans:()=>data.gamePlans??null};
})();

// The PC serves sw.js with no-store, so asking the worker to update after each sync picks up a new
// release as soon as the PC runs it; the page then reloads once onto the new shell.
function refreshShell() {
    if(!("serviceWorker" in navigator)) return;
    navigator.serviceWorker.getRegistration().then(r=>r?.update()).catch(()=>{});
}
// Typing into a form (account plan, project, notes) marks the page as edited; then the new version waits
// behind a "Reload" button instead of reloading under the user.
let shellEdited=false;
function watchShellUpdates() {
    if(!("serviceWorker" in navigator)) return;
    // On a first visit the worker only takes control (no new version yet); count changes after that one.
    let controlled=Boolean(navigator.serviceWorker.controller);
    document.addEventListener("input",event=>{
        if(event.target?.closest?.("form,textarea,input:not([type=search]),select,[contenteditable]")) shellEdited=true;
    },true);
    let handled=false;
    navigator.serviceWorker.addEventListener("controllerchange",()=>{
        if(!controlled) { controlled=true; return; }
        if(handled) return;
        handled=true;
        if(!shellEdited) { location.reload(); return; }
        const bar=document.createElement("div");
        bar.className="shell-update";
        bar.setAttribute("role","status");
        bar.append("A new FCC version is ready. Save what you are editing, then ");
        const button=document.createElement("button");
        button.type="button";
        button.textContent="Reload";
        button.onclick=()=>location.reload();
        bar.append(button);
        document.body.append(bar);
    });
}
function renderSyncControls() {
    const node=document.querySelector("#sync-now");
    node.onclick=async()=>{await anywhere.sync(); await refresh(); await render();};
    window.addEventListener("online",()=>node.click());
    window.addEventListener("offline",()=>node.click());
    watchShellUpdates();
    const quick=document.querySelector("#sync-quick");
    if(quick) quick.onclick=async()=>{
        quick.disabled=true;
        try { await anywhere.sync(); await refresh(); await render(); } finally { quick.disabled=false; }
    };
    // Coming back to the app (phone unlocked, tab shown) syncs at once instead of waiting for the next tick.
    document.addEventListener("visibilitychange",()=>{
        if(document.visibilityState!=="visible") return;
        refreshShell();
        if(typeof pollNow==="function") void pollNow();
    });
    if("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(()=>{
        document.querySelector("#offline-install").textContent="Offline installation unavailable in this browser.";
    });
}

function syncConflicts(parent) {
    const pending=anywhere.pending().filter(x=>x.conflict);
    for(const entry of pending) {
        const p=element(parent,"article");
        element(p,"h3","Pending conflict · "+entry.op.kind);
        element(p,"p",entry.conflict.reason);
        details(p,"Local draft",entry.op.value);
        const remote=anywhere.get(entry.op.kind,entry.op.key);
        if(entry.conflict.current) details(p,"Server version",entry.conflict.current.value);
        action(p,"Download draft",()=>download("fcc-conflict.json",JSON.stringify(entry.op,null,2)));
        action(p,"Use server version",async()=>{
            if(!confirm("Discard the local draft for this record? Download it first to keep a copy.")) return;
            await anywhere.discard(entry.op.kind,entry.op.key);await anywhere.sync();await render();
        });
        if(remote) element(p,"p","To merge, copy the changes you want, use the server version, and edit that record.");
    }
}

function sharedAccountPlan(parent) {
    const entity=anywhere.get("account","personal");
    const plan=entity?.value??{notes:"",professions:{},created:{}};
    const card=element(parent,"details");
    element(card,"summary","Optional account plan");
    const classes=Object.entries(reviewedNames);
    const entries=[];
    for(const [key,[name,profession]] of classes) {
        const label=element(card,"label",name+" ");
        const checkbox=element(label,"input"); checkbox.type="checkbox";
        const observed=snapshots.some(row=>row.classFile===key);
        checkbox.checked=observed || plan.created?.[key]===true;
        checkbox.disabled=observed;
        const field=element(label,"input");
        field.setAttribute("aria-label",name+" plan");field.maxLength=100;
        field.placeholder=profession;field.value=plan.professions[key]??"";
        entries.push({key,checkbox,field});
    }
    const coverage={};
    for(const [key,[,profession]] of classes) {
        for(const name of (plan.professions[key]??profession).split(" + ")) coverage[name]=(coverage[name]??0)+1;
    }
    element(card,"p","Planned coverage · "+Object.entries(coverage).map(([name,n])=>name+" ×"+n).join(" · "));
    const flows=element(card,"details");
    element(flows,"summary","Account material flow");
    element(flows,"p","Hunter supplies leather for the Druid. Hunter and Warrior supply ore for Engineering and Blacksmithing. Shaman, Rogue and Priest can supply herbs for Alchemy. Cloth goes to the Tailors and disenchanting materials to the Enchanters.");
    element(flows,"p","The original checklist suggested Mage, Hunter, Shaman, then the remaining alts. Use measured Rested XP in the roster. Level 25 and profession skill 150 were manual milestones.");
    element(flows,"p","Race choices in the original plan included Gnome Mage and Rogue, Dwarf Hunter, Shaman and Warrior, Night Elf Priest, and Human Warlock and Paladin. Racial values should be verified against current research.");
    const note=element(element(card,"label","Account notes and material flow"),"textarea");
    note.value=plan.notes;note.maxLength=2000;
    action(card,"Save account plan",async()=>{
        const value={notes:note.value,professions:{},created:{}};
        for(const {key,checkbox,field} of entries) {
            if(!checkbox.disabled) value.created[key]=checkbox.checked;
            else if(Object.hasOwn(plan.created??{},key)) value.created[key]=plan.created[key];
            if(field.value.trim()) value.professions[key]=field.value;
        }
        await anywhere.enqueue("account","personal",value,entity);await render();
    });
}

function sharedProjects(parent) {
    const row=current();
    if(!row) return;
    const container=element(parent,"article");
    element(container,"h3","Shared profession projects");
    const projects=anywhere.values("project").filter(p=>p.value.characterId===row.id);
    for(const entity of [...projects,null]) {
        const box=element(container,"details");
        const val=entity?.value;
        element(box,"summary",val?.label??"Add a project");
        const label=element(element(box,"label","Project or recipe"),"input");label.value=val?.label??"";label.maxLength=100;
        const materials=element(element(box,"label","Required materials, one Name = quantity per line"),"textarea");
        materials.value=Object.entries(val?.materials??{}).map(([k,v])=>k+" = "+v).join("\n");
        const notes=element(element(box,"label","Recipe source, trainer or recipient notes"),"textarea");
        notes.value=val?.notes??"";notes.maxLength=500;
        action(box,"Save project",async()=>{
            const required=Object.create(null);
            for(const line of materials.value.split("\n").filter(x=>x.trim())) {
                const match=line.match(/^(.*?)\s*=\s*(\d+)$/);
                if(!match||!match[1].trim()||Object.hasOwn(required,match[1].trim())||Number(match[2])>1000000) throw new Error("Enter each material once as Name = quantity.");
                required[match[1].trim()]=Number(match[2]);
            }
            if(!label.value.trim()) throw new Error("Enter a project name.");
            await anywhere.enqueue("project",entity?.key??crypto.randomUUID(),
                {characterId:row.id,label:label.value.trim(),materials:required,notes:notes.value},entity);
            await render();
        });
        if(val) for(const [name,count] of Object.entries(val.materials)) {
            const owned=profile().materials?.[name];
            element(box,"p",name+" · need "+count+" · "+(owned===undefined?"ownership unknown":owned+" declared owned"));
        }
    }
}
