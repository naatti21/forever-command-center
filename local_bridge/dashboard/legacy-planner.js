"use strict";
(() => {
    const byId = id => document.getElementById(id);
    const form = byId("legacy-inputs");
    const status = byId("legacy-status");
    const result = byId("legacy-result");
    const el = (tag, text) => {
        const node = document.createElement(tag);
        if (text !== undefined) node.textContent = text;
        return node;
    };
    const modeNames = {leveling:"Leveling", reputation:"Reputation", crafting:"Crafting", gathering:"Gathering"};
    const names = Object.fromEntries([
        ["well_rested","Well Rested"], ["thrill_of_adventure","Thrill of Adventure"], ["talented","Talented"],
        ["working_overtime","Working Overtime"], ["bountiful_harvest","Bountiful Harvest"],
        ["diplomat","Diplomat"], ["gourmand","Gourmand"], ["reinforce","Reinforce"],
        ["the_quick_and_the_dead","The Quick and the Dead"], ["bartering","Bartering"],
        ["high_alert","High Alert"], ["field_guide","Field Guide"], ["field_medicine","Field Medicine"],
        ["frequent_flier","Frequent Flier"], ["performance_bonus","Performance Bonus"], ["master_chef","Master Chef"],
        ["luremaster","Luremaster"], ["for_great_honor","For Great Honor"], ["reagent_economy","Reagent Economy"],
        ["permanence","Permanence"], ["dedicated_study","Dedicated Study"],
    ]);
    const field = (host, key, label, value, max = 1000000000, step = 1, min = 0) => {
        const wrapper = el("label", label);
        const box = el("input");
        Object.assign(box, {type:"number", name:key, min, max, step, value});
        wrapper.append(box); host.append(wrapper);
        return box;
    };
    const common = byId("legacy-common");
    const modeWrap = el("label", "Goal");
    const mode = el("select");
    for (const [value,name] of Object.entries(modeNames)) mode.add(new Option(name, value));
    modeWrap.append(mode); common.append(modeWrap);
    const budget = field(common,"budget","Account points available",1,16);
    const level = field(common,"character_level","Character level",25,60,1,1);
    const hint = new URLSearchParams(location.hash.slice(1));
    for (const [key,box,min,max] of [["level",level,1,60],["points",budget,0,16]]) {
        const value = hint.get(key);
        if (value !== null && /^\d{1,2}$/.test(value) && Number(value)>=min && Number(value)<=max) box.value=value;
    }
    const consent = el("label","Include hypothetical respec");
    const allowRespec = el("input"); allowRespec.type = "checkbox"; consent.append(allowRespec); common.append(consent);
    const configs = {
        leveling:["legacy-adventure", [
            ["rest_hours","Hours offline at an inn",48,720,0.5],
            ["current_level_xp","XP required for this level",25000],
            ["initial_rested_xp","Rested XP before this break",0],
            ["base_kill_xp","Base kill XP earned in next session",18000],
            ["baseline_xp_per_hour","Baseline XP per playing hour",30000],
            ["qualifying_killing_blows","Your eligible outdoor killing blows",40],
            ["measured_minutes_saved_per_thrill_rank","Measured minutes saved per Thrill rank","",600,0.1],
            ["measured_minutes_saved_per_talented_rank","Measured minutes saved per Talented rank","",600,0.1]
        ]],
        reputation:["legacy-rep", [
            ["remaining_reputation","Reputation remaining",22000],
            ["reputation_per_action","Reputation per repeatable run",1000],
            ["minutes_per_action","Minutes per run",20,600,0.1]
        ]],
        crafting:["legacy-prof", [
            ["crafts_without_perk","Expected crafts without Working Overtime",40],
            ["gold_per_craft","Gold per craft",1,100000000,0.01]
        ]],
        gathering:["legacy-gather", [
            ["base_scarce_materials","Expected scarce material units without bonus",20]
        ]]
    };
    const gathers = el("fieldset"); gathers.id = "legacy-gather";
    const gatherFields = el("div"); gatherFields.className = "legacy-fields";
    gathers.append(el("legend","Gathering · scarce materials"),gatherFields);
    byId("legacy-prof").after(gathers);
    const read = box => box.value === "" ? null : box.valueAsNumber;
    const boxes = {};
    for (const [key,[section,items]] of Object.entries(configs)) {
        const host = byId(section).querySelector(".legacy-fields");
        boxes[key] = items.map(args => field(host,...args));
    }
    const craftsHost = byId("legacy-prof").querySelector(".legacy-fields");
    const craftCounts = Array.from({length:5}, (_,i) => field(craftsHost,String(i+1),"Est. crafts at rank "+(i+1)+" (optional)",""));
    const currentHost = byId("legacy-current");
    const rankCaps = {gourmand:3,the_quick_and_the_dead:2,bartering:2,high_alert:2,field_guide:3,
        field_medicine:2,frequent_flier:1,performance_bonus:3,luremaster:2,reagent_economy:1,
        permanence:2,dedicated_study:1};
    for (const [key,label] of Object.entries(names)) field(currentHost,key,label,0,rankCaps[key] || 5);
    function refresh() {
        for (const [key,[section]] of Object.entries(configs)) byId(section).hidden = key !== mode.value;
        level.closest("label").hidden = mode.value !== "leveling";
    }
    mode.addEventListener("change",refresh); refresh();
    const format = new Intl.NumberFormat(undefined,{maximumFractionDigits:2});
    const fmt = number => typeof number === "number" ? format.format(number) : "Not measured";
    const allocation = value => Object.entries(value || {}).filter(([,n])=>n)
        .map(([perk,rank]) => (names[perk] || perk.replaceAll("_"," "))+" "+rank).join(" · ") || "No allocation";
    const metrics = {minutes_saved:"minutes saved", gold_saved:"gold saved", extra_scarce_materials:"extra scarce materials"};
    const amount = (data, value) => {
        if (typeof value !== "number") return "Not measured";
        const unit = Math.abs(value) === 1
            ? ({minutes_saved:"minute saved",extra_scarce_materials:"extra scarce material"}[data.metric] || metrics[data.metric])
            : metrics[data.metric];
        return fmt(value)+" "+(unit || "");
    };
    function render(data) {
        const pick = el("section");
        pick.append(el("h2","Recommendation"),el("p",allocation(data.recommended)),
            el("p",amount(data,data.value) + (typeof data.value === "number" ? " vs. no perks" : "")));
        if (typeof data.current?.value === "number" && typeof data.value === "number") {
            pick.append(el("p","Net vs. current allocation: "+amount(data,data.value-data.current.value)));
        }
        if (data.requires_respec) pick.append(el("p","Requires a Legacy respec. Trainer fees are not deducted."));
        if (data.rank_path?.length) {
            pick.append(el("p","Spend next: "+data.rank_path.map(step =>
                (names[step.perk] || step.perk)+" "+step.rank).join(" → ")));
        }
        if (data.mode === "leveling" && data.details) {
            pick.append(el("p","Rested pool before play: "+fmt(data.details.rested_pool_xp)+" XP · "+
                fmt(data.details.extra_rested_xp_used)+" extra XP used in the session."));
            if (data.point_budget === 1 && data.current?.spent === 0 && data.inputs.qualifying_killing_blows
                && data.inputs.measured_minutes_saved_per_thrill_rank === null) {
                const firstRest = data.alternatives.find(row => row.allocation.well_rested === 1)?.details?.rested_minutes_saved
                    ?? (data.recommended.well_rested === 1 ? data.details.rested_minutes_saved : null);
                if (typeof firstRest === "number") pick.append(el("p","Break-even: one Thrill rank beats one Well Rested rank if it saves more than "+fmt(firstRest)+" minutes of recovery in this session."));
            }
        }
        if (data.mode === "crafting" && data.details) {
            pick.append(el("p","Tooltip skill-up chance increase for this plan: "+fmt(data.details.tooltip_skill_up_increase_pct)+"%."));
        }
        if (data.metric === "minutes_saved" && "remaining_reputation" in (data.inputs || {})) {
            const {actions_without_perk,actions_with_perk} = data.details;
            pick.append(el("p",fmt(actions_without_perk)+" → "+fmt(actions_with_perk)+" runs in this scenario."));
        }
        const compare = el("section");
        compare.append(el("h2","Other allocations"));
        const list = el("ul");
        for (const row of (data.alternatives || []).slice(0,5)) list.append(el("li",allocation(row.allocation)+": "+amount(data,row.value)));
        compare.append(list);
        const cautions=el("section");
        cautions.append(el("h2","Assumptions and cautions"));
        const notes=el("ul");
        for (const note of data.warnings || []) notes.append(el("li",note));
        if (!notes.childElementCount) notes.append(el("li","Results depend on the scenario values entered above."));
        cautions.append(notes);
        result.replaceChildren(pick,compare,cautions);
    }
    let pending = false;
    form.addEventListener("submit",async event => {
        event.preventDefault();
        if (pending) return;
        pending = true;
        status.textContent = "Comparing…";
        try {
            const inputs = Object.fromEntries(boxes[mode.value].filter(box=>box.value!=="").map(box=>[box.name,read(box)]));
            if (mode.value === "leveling") inputs.character_level = read(level);
            if (mode.value === "crafting") inputs.expected_crafts_by_rank = Object.fromEntries(craftCounts.filter(box=>box.value!=="").map(box=>[box.name,read(box)]));
            const current = Object.fromEntries([...currentHost.querySelectorAll("input")].filter(box=>read(box)>0).map(box=>[box.name,read(box)]));
            const response = await fetch("/api/v1/legacy-simulate",{method:"POST",headers:{"Content-Type":"application/json","X-FCC-Request":"1"},body:JSON.stringify({mode:mode.value,inputs,current,point_budget:read(budget),allow_respec:allowRespec.checked})});
            if (!response.ok) throw new Error("Check your inputs and available points.");
            render(await response.json());
            status.textContent = "Scenario comparison complete.";
        } catch (error) {
            result.replaceChildren();
            status.textContent = navigator.onLine && error instanceof Error && !(error instanceof TypeError)
                ? error.message : "The FCC Bridge is unavailable. Reconnect to compare allocations.";
        } finally { pending = false; }
    });
})();
