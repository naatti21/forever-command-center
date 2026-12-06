"use strict";

const anywhere = (() => {
    const initial = () => ({generation:null,cursor:0,entities:{},queue:[],snapshot:null,lastSync:null});
    let data=initial(), opening, syncing, online=false;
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
    async function update(change) {
        const db=await database();
        return new Promise((resolve,reject)=>{
            const tx=db.transaction("state","readwrite");
            const store=tx.objectStore("state"), read=store.get("shared");
            let next, result;
            read.onsuccess=()=>{
                next=read.result??initial();
                try { result=change(next); store.put(next,"shared"); }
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
        node.textContent=[online?"Online":"Offline",data.queue.length?data.queue.length+" pending":null,
            blocked?blocked+" conflict"+(blocked===1?"":"s"):null,
            "Last synchronized "+(data.lastSync?new Date(data.lastSync).toLocaleString("en"):"unknown")].filter(Boolean).join(" · ");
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
            s.cursor=reply.cursor;s.generation=reply.generation;s.lastSync=reply.syncedAt;
            if(s.snapshot && reply.bridge) {
                const state=reply.bridge.status==="unavailable"&&s.snapshot.snapshot?.characters?.length?"stale":reply.bridge.status;
                s.snapshot={...s.snapshot,...reply.bridge,status:state};
            }
        });
        return reply.observationsChanged;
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
        const response=await fetch("/api/snapshot",{cache:"no-store",signal:AbortSignal.timeout(6000)});
        if(!response.ok && response.status!==503) throw new Error("Observations unavailable.");
        const payload=await response.json();
        await update(s=>{s.snapshot=payload;});
    }
    function sync() {
        if(syncing) return syncing;
        syncing=(async()=>{
            try {
                await update(()=>{});
                const changed=await pull();
                await transmit();
                const changedDuringWrite=await pull();
                if(changed||changedDuringWrite||!data.snapshot||data.snapshot.status!=="ready") await getSnapshot();
                online=true;
            } catch { online=false; }
            finally {
                displayStatus();
                if(typeof applySharedProfiles==="function") applySharedProfiles();
            }
            return online;
        })().finally(()=>{syncing=null;});
        return syncing;
    }
    async function discard(kind,key) {
        await update(s=>{s.queue=s.queue.filter(q=>q.op.kind!==kind||q.op.key!==key);});
        if(typeof applySharedProfiles==="function") applySharedProfiles();
    }
    return {get,values,enqueue,sync,api,discard, pending:()=>data.queue, generation:()=>data.generation,
        snapshot:()=>data.snapshot && {...data.snapshot,...(online?{}:{status:"offline"})},
        load:()=>update(()=>{}), online:()=>online};
})();

function renderSyncControls() {
    const node=document.querySelector("#sync-now");
    node.onclick=async()=>{await anywhere.sync(); await refresh(); await render();};
    window.addEventListener("online",()=>node.click());
    window.addEventListener("offline",()=>node.click());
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

const noteDrafts=new Map();
const newSessionDrafts=new Map();

function byteLimit(value,size) {
    const encoder=new TextEncoder();
    let result="", length=0;
    for(const char of value) {
        length+=encoder.encode(char).length;
        if(length>size) break;
        result+=char;
    }
    return result;
}
function sessionPage() {
    const row=current();
    if(!row) {element(view,"p","Select a character with a recorded observation to plan a session.");return;}
    element(view,"p","Choose a time budget and checklist. Travel time, farming yield, and completion time are unknown.");
    const sessions=anywhere.values("session").filter(x=>x.value.characterId===row.id).sort((a,b)=>b.revision-a.revision);
    const field=(parent,label,tag,value,max)=>{
        const input=element(element(parent,"label",label),tag);
        input.value=value??"";if(max) input.maxLength=max;return input;
    };
    const planner=element(view,"details","","session-card session-create");
    element(planner,"summary","New session");
    planner.open=sessions.length===0;
    const form=newSessionDrafts.get(row.id)??{objective:"",minutes:"30",custom:"45"};
    newSessionDrafts.set(row.id,form);
    const objective=field(planner,"Session objective","input",form.objective,200);
    objective.oninput=()=>{form.objective=objective.value;};
    const minutes=select(planner,"Available playtime",[[15,"15 minutes"],[30,"30 minutes"],[60,"60 minutes"],[120,"120 minutes"],["custom","Custom"]],()=>{form.minutes=minutes.value;custom.parentElement.hidden=minutes.value!=="custom";});
    minutes.value=form.minutes;
    const custom=field(planner,"Custom minutes","input",form.custom);
    custom.type="number";custom.min=1;custom.max=1440;custom.parentElement.hidden=minutes.value!=="custom";
    custom.oninput=()=>{form.custom=custom.value;};
    const add=(label,kind,itemId)=>({id:crypto.randomUUID(),label:byteLimit(label,180),kind,status:"pending",...(itemId?{itemId}:{})});
    action(planner,"Create session",async()=>{
        const goal=objective.value.trim(), budget=Number(minutes.value==="custom"?custom.value:minutes.value);
        if(!goal||new TextEncoder().encode(goal).length>200||!Number.isInteger(budget)||budget<1||budget>1440) throw new Error("Enter an objective and a valid time budget.");
        const prefs=profile(), tasks=[];
        for(const [id,mark] of Object.entries(prefs.items)) {
            if(!["Target","In progress"].includes(mark)||tasks.length>=2) continue;
            const item=items.get(Number(id));
            if(!item) continue;
            tasks.push(add(item.name,"gear",Number(id)));
            const dungeon=item.routes.find(r=>r.category==="dungeon"&&r.zone_name);
            if(dungeon) tasks.push(add("Consider "+dungeon.zone_name,"dungeon"));
        }
        for(const p of anywhere.values("project").filter(x=>x.value.characterId===row.id).slice(0,2)) {
            const task=add(p.value.label,"profession");
            const requirements=Object.entries(p.value.materials).map(([name,n])=>
                n+" × "+name+(prefs.materials?.[name]===undefined?" (ownership unknown)":" ("+prefs.materials[name]+" declared)"));
            task.note=byteLimit([...requirements,p.value.notes].filter(Boolean).join(" · "),240);
            tasks.push(task);
        }
        await anywhere.enqueue("session",crypto.randomUUID(),{characterId:row.id,objective:goal,minutes:budget,
            tasks,researchVersion:pack.manifest.version,notes:""});
        newSessionDrafts.delete(row.id);
        await render();
    });
    for(const entity of sessions) {
        const plan=entity.value;
        const card=element(view,"article","","session-card");
        element(card,"h3",plan.objective);
        element(card,"p",plan.minutes+" minutes · "+plan.tasks.filter(t=>t.status==="done").length+"/"+plan.tasks.length+" done · "+(entity.draft?"Sync pending":"Revision "+entity.revision));
        const notes=field(card,"Session notes","textarea",noteDrafts.get(entity.key)??plan.notes,400);
        notes.oninput=()=>noteDrafts.set(entity.key,notes.value);
        const savePlan=async update=>{
            const fresh=anywhere.get("session",entity.key);
            if(fresh?.value!==plan && JSON.stringify(fresh?.value)!==JSON.stringify(plan)) throw new Error("This session changed elsewhere. Refresh before editing.");
            const next=structuredClone(plan);
            update(next);
            await anywhere.enqueue("session",entity.key,next,fresh);await render();
        };
        action(card,"Save session notes",()=>savePlan(x=>{
            x.notes=noteDrafts.get(entity.key)??notes.value;
        }).then(()=>noteDrafts.delete(entity.key)));
        const list=element(card,"ol");
        for(const [i,t] of plan.tasks.entries()) {
            const li=element(list,"li");
            if(t.itemId) linkTo(li,t.label,"items/"+t.itemId); else element(li,"strong",t.label);
            element(li,"p",t.kind+" · "+t.status);
            const buttons=element(li,"div","","controls");
            action(buttons,t.status==="done"?"Reopen":"Complete",()=>savePlan(x=>x.tasks[i].status=t.status==="done"?"pending":"done"));
            action(buttons,"Defer",()=>savePlan(x=>x.tasks[i].status="deferred"));
            if(i) action(buttons,"Move up",()=>savePlan(x=>{[x.tasks[i-1],x.tasks[i]]=[x.tasks[i],x.tasks[i-1]];}));
            if(i<plan.tasks.length-1) action(buttons,"Move down",()=>savePlan(x=>{[x.tasks[i+1],x.tasks[i]]=[x.tasks[i],x.tasks[i+1]];}));
            if(t.note) element(li,"p","Game note · "+t.note);
        }
        card.insertBefore(list,notes.parentElement);
        const label=field(card,"New task","input","",180);
        const kind=select(card,"Task type",[["checklist","Checklist"],["gear","Gear target"],["dungeon","Dungeon"],["profession","Profession"]],()=>{});
        action(card,"Add task",()=>savePlan(x=>{
            if(!label.value.trim()||x.tasks.length>=12) throw new Error("Add a task name. A session can hold up to 12 tasks.");
            x.tasks.push(add(label.value.trim(),kind.value));
        }));
        action(card,"Show addon import",async()=>{
            if(entity.draft) throw new Error("Synchronize the session before exporting.");
            const payload=await anywhere.api("session-export/"+entity.key);
            const out=field(card,"Paste in /fcc session import","textarea",payload.packet);
            out.readOnly=true;out.focus();out.select();
            action(card,"Copy package",()=>navigator.clipboard.writeText(payload.packet));
        });
    }
    syncConflicts(view);
    if(anywhere.online()) void anywhere.api("quick-notes").then(entries=>{
        if(location.hash!=="#session") return;
        const notes=entries.filter(n=>n.characterId===row.id);
        if(!notes.length) return;
        const debrief=element(view,"article");
        element(debrief,"h3","Session debrief · recorded notes");
        for(const n of notes) element(debrief,"p",shownTime(n.at)+" · "+n.note);
    }).catch(()=>{});
    if(anywhere.online()) void anywhere.api("session-conflicts").then(entries=>{
        if(!view.isConnected || location.hash!=="#session" || !entries.length) return;
        details(view,"Addon progress needing manual review",entries.filter(x=>x.event.characterId===row.id));
    }).catch(()=>{});
}

function sharedAccountPlan(parent) {
    const entity=anywhere.get("account","personal");
    const plan=entity?.value??{notes:"",professions:{},created:{}};
    const card=element(parent,"article");
    element(card,"h3","Personal account plan");
    element(card,"p","Manual character creation and profession declarations. Check the roster for game observations.");
    const classes=Object.entries(reviewedNames);
    const entries=[];
    for(const [key,[name,profession]] of classes) {
        const label=element(card,"label",name+" ");
        const checkbox=element(label,"input"); checkbox.type="checkbox";
        checkbox.checked=plan.created?.[key]??false;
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
    element(flows,"summary","Account material flow and legacy planner notes");
    element(flows,"p","Hunter supplies leather for the Druid. Hunter and Warrior supply ore for Engineering and Blacksmithing. Shaman, Rogue and Priest can supply herbs for Alchemy. Cloth goes to the Tailors and disenchanting materials to the Enchanters.");
    element(flows,"p","The original checklist suggested Mage, Hunter, Shaman, then the remaining alts. Use measured Rested XP in the roster. Level 25 and profession skill 150 were manual milestones.");
    element(flows,"p","Race choices in the original plan included Gnome Mage and Rogue, Dwarf Hunter, Shaman and Warrior, Night Elf Priest, and Human Warlock and Paladin. Racial values should be verified against current research.");
    const note=element(element(card,"label","Account notes and material flow"),"textarea");
    note.value=plan.notes;note.maxLength=2000;
    action(card,"Save account plan",async()=>{
        const value={notes:note.value,professions:{},created:{}};
        for(const {key,checkbox,field} of entries) {
            value.created[key]=checkbox.checked;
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
