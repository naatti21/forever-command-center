"use strict";
// Research: what FCC's own simulations say about a build, for every class. The numbers come from research/builds.json
// (tools/build_research_builds.py). The older Feral studies (Missions 001-007) stay at the end of the Cat and Bear pages.
const RESEARCH_POOLS = [["raid", "With raid gear"], ["noraid", "Best without raids"], ["easy", "Dungeons and quests"]];
const RESEARCH_UNIT = {dps: "DPS", tps: "threat per second", hps: "healing per second"};
const researchBuilds = () => workingAssets.get("builds")?.builds ?? {};
const researchGuides = () => workingAssets.get("guides")?.guides ?? {};
const classGuides = cls => Object.entries(researchGuides()).filter(([, g]) => g.class === cls).sort((a, b) => a[1].tree - b[1].tree);
const signed = n => `${n > 0 ? "+" : n < 0 ? "−" : "±"}${Math.abs(n).toFixed(1)}%`;

// Which build the page shows: the one picked here, else the one the character plays.
function researchPick() {
    const row = current(), own = currentGuide()?.id, picked = researchGuides()[ui.researchBuild];
    // A pick belongs to the character it was made for; another character starts from its own build.
    if (picked && ui.researchFor === (row ? identity(row) : "")) return ui.researchBuild;
    return own ?? (ui.role === "bear" ? "bear" : "cat");
}
function researchChoose(id) {
    const row = current();
    ui.researchBuild = id; ui.researchFor = row ? identity(row) : "";
    persistUI();
    return render();
}

// Where an item appears in the research: [{guide, slot, diff}], best first.
function researchedFor(id) {
    let index = workingAssets.get("researchedItems");
    if (!index) {
        index = new Map();
        for (const [guide, build] of Object.entries(researchBuilds())) {
            for (const s of build.slots) s.items.forEach((item, rank) => {
                if (!index.has(item.id)) index.set(item.id, []);
                index.get(item.id).push({guide, slot: s.slot, rank, ...item, best: s.items[0]});
            });
        }
        workingAssets.set("researchedItems", index);
    }
    return index.get(Number(id)) ?? [];
}
function researchedVerdict(r) {
    if (r.points != null) return `${r.points.toFixed(0)} estimated points`;
    if (r.rank === 0) return "in FCC's best set without raids";
    if (Math.abs(r.diff) <= r.ci) return `as good as ${itemTitle(r.best.id)}`;
    return `${signed(r.diff)} against ${itemTitle(r.best.id)}`;
}
// The item page's line per build that tested the item. This character's class first.
function researchItemBox(parent, id) {
    const cls = current()?.classFile, seen = new Set(), guides = researchGuides();
    const rows = researchedFor(id).sort((a, b) => (guides[b.guide].class === cls) - (guides[a.guide].class === cls) || a.rank - b.rank)
        .filter(r => !seen.has(r.guide) && seen.add(r.guide));
    if (!rows.length) return;
    const box = element(parent, "details", "", "research-tested");
    box.open = rows.some(r => guides[r.guide].class === cls);
    element(box, "summary", `Tested for ${rows.length} build${rows.length === 1 ? "" : "s"}`);
    const list = element(box, "ul", "", "finding-list");
    for (const r of rows) {
        const li = element(list, "li"), g = guides[r.guide];
        element(li, "strong", `${g.label} ${altsModel.CLASS_NAMES[g.class]}`);
        element(li, "span", `${WOWSIMS_SLOTS[r.slot]}: ${researchedVerdict(r)}`);
    }
    element(box, "p", "Level 60, simulated one swap at a time in FCC's best set without raids.", "fine-print");
}

function researchSets(parent, id, guide, build) {
    const card = element(parent, "article", "", "research-hero");
    element(card, "h3", `Best gear for ${guideName(guide)}`);
    const simulated = build.evidence === "simulated", unit = RESEARCH_UNIT[build.metric];
    element(card, "p", simulated ? `Simulated at level 60 with raid buffs against a 3 minute boss. Pick a row to see the set.`
        : "WoWSims Forever has no working healing model for this build, so these sets are ranked by estimated gear points and carry no simulated result.", "fine-print");
    const chart = element(card, "div", "", "budget-chart");
    chart.setAttribute("role", "radiogroup"); chart.setAttribute("aria-label", "Where the gear comes from");
    const detail = element(card, "div", "", "research-detail");
    const top = Math.max(...RESEARCH_POOLS.map(([pool]) => build.sets[pool].value ?? 0));
    const show = pool => {
        ui.researchPool = pool; persistUI();
        for (const b of chart.children) b.setAttribute("aria-checked", String(b.dataset.id === pool));
        detail.replaceChildren();
        const set = build.sets[pool];
        if (simulated) {
            const big = element(element(detail, "div", "", "research-detail-head"), "p", "", "big-number");
            element(big, "strong", simNumber.format(set.value));
            big.append(" " + unit);
            if (set.dtps) element(big, "small", ` · takes ${simNumber.format(set.dtps)} damage per second`, "muted");
        }
        const row = {gear: {items: set.items}, talents: build.talentString};
        const gearBox = element(detail, "div"), have = researchGearGrid(gearBox, row);
        if (current()) element(detail, "p", `You wear ${have} of ${set.items.filter(e => e.id).length} items in this set.`, have ? "fine-print gain" : "fine-print");
        researchBuildActions(detail, id, row);
    };
    for (const [pool, label] of RESEARCH_POOLS) {
        const value = build.sets[pool].value, b = element(chart, "button", "", "budget-row");
        b.type = "button"; b.dataset.id = pool; b.setAttribute("role", "radio");
        element(b, "span", label, "budget-label").title = label;
        const track = element(b, "span", "", "budget-track");
        if (simulated) {
            element(track, "span", "", "budget-fill").style.width = Math.max(4, 100 * value / top).toFixed(1) + "%";
            element(b, "span", simNumber.format(value), "budget-value");
            element(b, "span", value === top ? "best" : signed(100 * value / top - 100), "budget-delta");
        }
        b.onclick = () => show(pool);
    }
    show(RESEARCH_POOLS.some(([pool]) => pool === ui.researchPool) ? ui.researchPool : "noraid");
}

function researchSlots(parent, build) {
    const card = element(parent, "article", "", "research-slots");
    element(card, "h3", "Alternatives for every slot");
    element(card, "p", build.evidence === "simulated"
        ? "Each item was swapped into the best set without raids and simulated again. The set's own item is first; a result inside the error margin counts as equal."
        : "Ranked by estimated gear points.", "fine-print");
    const grid = element(card, "div", "", "slot-grid"), wears = wornMatcher();
    for (const s of build.slots) {
        const box = element(grid, "details", "", "slot-rank"), head = element(box, "summary");
        element(head, "span", WOWSIMS_SLOTS[s.slot], "slot-name");
        element(head, "span", itemTitle(s.items[0].id), "quality-" + itemQuality(s.items[0].id));
        box.open = s.items.some(i => wears(i));
        for (const item of s.items) {
            const line = element(box, "div", "", "slot-line");
            itemChip(line, item.id);
            const equal = item.diff !== 0 && Math.abs(item.diff) <= item.ci;
            element(line, "span", item.points != null ? item.points.toFixed(0) + " pts" : item === s.items[0] ? "in the set" : equal ? "equal" : signed(item.diff),
                "slot-diff " + (item.diff < 0 && !equal ? "loss" : "gain"));
            element(line, "small", (wears(item) ? "✓ You wear this · " : "") + sourceText(packItems().get(item.id) ?? {routes: []}), "muted");
        }
    }
}

function researchTalents(parent, guide, build) {
    const trees = workingAssets.get("talentTrees")?.classes?.[guide.class]?.trees;
    if (!trees || !build.talents?.length) return;
    const card = element(parent, "article", "", "research-talents");
    element(card, "h3", "What the talents are worth");
    element(card, "p", `How much of the result is lost without the talent, in this fight. Build ${build.talentString}.`, "fine-print");
    const name = t => trees[t.tree].talents[t.index].name;
    const real = build.talents.filter(t => t.worth > Math.max(t.ci, 0.05)), top = real[0]?.worth ?? 1;
    const list = element(card, "div", "", "worth-list");
    for (const t of real) {
        const line = element(list, "div", "", "worth-row");
        element(line, "span", `${name(t)} ${t.rank}/${trees[t.tree].talents[t.index].max}`, "budget-label");
        element(element(line, "span", "", "budget-track"), "span", "", "budget-fill").style.width = Math.max(1, 100 * t.worth / top).toFixed(1) + "%";
        element(line, "span", t.worth.toFixed(1) + "%", "budget-value");
    }
    const rest = build.talents.filter(t => !real.includes(t));
    if (rest.length) element(card, "p", "No measurable effect here (they help in other ways, open a later talent, or the simulator does not model them): " + rest.map(name).join(", ") + ".", "fine-print");
}

function researchWeights(parent, guide) {
    const entries = Object.entries(guide.w).filter(([k]) => Number(k) !== 2 || guide.role === "tank").sort((a, b) => b[1] - a[1]);
    const card = element(parent, "article", "", "research-weights");
    element(card, "h3", "What a point of each stat is worth");
    element(card, "p", `${statName(guide.reference)} = 1.` + (guide.evidence === "estimate" ? " An estimate from the other healers." : " Hit and penetration count only up to their caps."), "fine-print");
    const list = element(card, "div", "", "worth-list"), top = entries[0]?.[1] ?? 1;
    for (const [key, n] of entries) {
        const line = element(list, "div", "", "worth-row");
        element(line, "span", statName(key), "budget-label");
        element(element(line, "span", "", "budget-track"), "span", "", "budget-fill").style.width = Math.max(1, 100 * n / top).toFixed(1) + "%";
        element(line, "span", n.toFixed(2), "budget-value");
    }
}

// The class's builds side by side, each in its own best set without raids.
function researchCompare(parent, id, guide) {
    const mine = researchBuilds()[id];
    const rows = classGuides(guide.class).filter(([key]) => researchBuilds()[key]?.metric === mine.metric && researchBuilds()[key].fights);
    if (rows.length < 2) return;
    const card = element(parent, "article", "", "research-compare"), names = {180: "3 min boss", 60: "1 min boss", 15: "15 s burst"};
    element(card, "h3", `${altsModel.CLASS_NAMES[guide.class]} builds compared`);
    element(card, "p", `Simulated ${RESEARCH_UNIT[mine.metric]} at level 60, each build in its best set without raids. The builds are WoWSims presets, not proven best talents, so small gaps mean little.`, "fine-print");
    for (const [time, title] of Object.entries(names).reverse()) {
        const list = rows.map(([key, g]) => ({key, g, value: researchBuilds()[key].fights[time]})).filter(x => x.value).sort((a, b) => b.value - a.value);
        if (list.length < 2) continue;
        element(card, "h4", title);
        for (const x of list) {
            const line = element(card, "div", "", "worth-row" + (x.key === id ? " on" : ""));
            element(line, "span", x.g.label, "budget-label");
            element(element(line, "span", "", "budget-track"), "span", "", "budget-fill").style.width = (100 * x.value / list[0].value).toFixed(1) + "%";
            element(line, "span", simNumber.format(x.value), "budget-value");
        }
    }
}

async function researchPage() {
    const row = current(), id = researchPick(), data = researchGuides()[id], build = researchBuilds()[id];
    if (!data || !build) { element(view, "p", "Research data is missing. Update FCC."); return; }
    const guide = {...data, id}, own = row?.classFile === guide.class;
    const bar = element(view, "div", "", "research-pick");
    const classes = select(bar, "Class", Object.entries(altsModel.CLASS_NAMES).map(([key, name]) => [key, name + (row?.classFile === key ? " (this character)" : "")]),
        cls => researchChoose(cls === row?.classFile ? currentGuide().id : classGuides(cls)[0][0]));
    classes.value = guide.class;
    const chips = element(bar, "div", "", "chip-row");
    for (const [key, g] of classGuides(guide.class)) {
        const b = element(chips, "button", g.label + (own && key === currentGuide()?.id ? " · you" : ""), "chip-button");
        b.type = "button"; b.setAttribute("aria-pressed", String(key === id));
        b.onclick = () => researchChoose(key);
    }
    if (own && row.level < 60) {
        const now = element(view, "article", "", "research-now");
        element(now, "h3", `${row.firstName ?? row.name} is level ${row.level}`);
        element(now, "p", "Everything below is the goal at level 60. For the way there, use these:");
        const links = element(now, "p", "", "action-row");
        linkTo(links, "Upgrades you can get now", "equipment");
        linkTo(links, "Dungeons for your level", "dungeons");
        linkTo(links, "Your next talents", "talents");
    }
    researchSets(view, id, guide, build);
    const pair = element(view, "div", "", "research-pair");
    researchTalents(pair, guide, build);
    researchWeights(pair, guide);
    researchSlots(view, build);
    researchCompare(view, id, guide);
    element(view, "p", `${workingAssets.get("builds").model}. Engine: ${workingAssets.get("builds").engine}. Items for one faction, PvP rank rewards and items with a random enchantment are left out. Alterac Valley rewards count under 'Best without raids'.`, "fine-print");
    if (id === "cat" || id === "bear") {
        const old = element(view, "details", "", "research-feral");
        element(old, "summary", "Earlier Feral studies · idols, fights from the front, exports");
        await feralStudies(old, id);
    }
}
