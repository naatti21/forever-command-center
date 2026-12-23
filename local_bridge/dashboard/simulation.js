"use strict";
// Desktop simulation page. Runs wowsimcli on this PC through /api/v1/sim/*.
// Loaded before unified.js so that the section table can reference simulationPage.

const simState = {timer: null, form: null};
const simNumber = new Intl.NumberFormat("en", {maximumFractionDigits: 1});

async function simApi(path, body) {
    const response = await fetch("/api/v1/sim/" + path, body === undefined ? {} : {
        method: "POST", headers: {"Content-Type": "application/json", "X-FCC-Request": "1"}, body: JSON.stringify(body)});
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data.error || "The simulator did not answer.");
    return data;
}

function simStopPolling() {
    if (simState.timer) clearTimeout(simState.timer);
    simState.timer = null;
}

function simSchedule(host, delay) {
    simStopPolling();
    simState.timer = setTimeout(async () => {
        if (location.hash.split("/")[0] !== "#simulation" || !host.isConnected) { simStopPolling(); return; }
        try {
            const status = await simApi("status");
            const slot = host.querySelector(".sim-job");
            // While a job runs, refresh only its card so typing in the form is not interrupted.
            if (slot && status.job?.state === "running" && status.install?.state !== "running") {
                slot.replaceChildren();
                simJobCard(slot, status.job);
                simSchedule(host, 1000);
            } else simDraw(host, status);
        }
        catch (error) { host.replaceChildren(); element(host, "p", error.message, "callout warn"); }
    }, delay);
}

function simCopy(parent, label, text) {
    const b = element(parent, "button", label, "secondary");
    b.type = "button";
    b.onclick = async () => {
        try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; }
        catch { window.prompt("Copy this:", text); }
        setTimeout(() => { b.textContent = label; }, 1500);
    };
    return b;
}

function simUnit(metric) { return metric === "tps" ? "TPS" : metric === "hps" ? "HPS" : "DPS"; }

// Tank fights rank threat and also report damage taken.
function simTank(job) { return job?.metric === "tps"; }

// The talent trees of the class a job or preset belongs to (older results are all Druid).
function simTrees(status, classFile) {
    return status?.treesByClass?.[classFile || "DRUID"] ?? status?.trees;
}

// Talent strings are rank digits per tree in tree order, as in WoWSims (Druid: Balance-Feral-Restoration).
function simDecode(trees, text) {
    const parts = String(text || "").split("-");
    return trees.map((tree, i) => tree.talents.map((_, j) => Number((parts[i] || "")[j] || 0)));
}

function simChanges(trees, talents, base) {
    const now = simDecode(trees, talents), before = simDecode(trees, base), out = [];
    trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
        const d = now[i][j] - before[i][j];
        if (d) out.push({name: t.name, delta: d, rank: now[i][j], max: t.max});
    }));
    return out;
}

function simTalentTree(parent, trees, talents, base) {
    const ranks = simDecode(trees, talents), before = base ? simDecode(trees, base) : null;
    const wrap = element(parent, "div", "", "sim-trees");
    trees.forEach((tree, i) => {
        const spent = ranks[i].reduce((a, b) => a + b, 0);
        const box = element(wrap, "section", "", "sim-tree");
        element(box, "h4", `${tree.name} · ${spent}`);
        const grid = element(box, "div", "", "sim-tree-grid");
        tree.talents.forEach((t, j) => {
            const r = ranks[i][j], d = before ? r - before[i][j] : 0;
            const cell = element(grid, "div", "", "sim-talent" + (r ? " on" : "") + (d > 0 ? " up" : d < 0 ? " down" : ""));
            cell.style.gridRow = String(t.row + 1);
            cell.style.gridColumn = String(t.col + 1);
            cell.title = `${t.name} ${r}/${t.max}` + (d ? ` (${d > 0 ? "+" : ""}${d} vs start)` : "");
            element(cell, "span", t.name, "sim-talent-name");
            element(cell, "strong", `${r}/${t.max}`);
        });
    });
    return wrap;
}

// Text the addon imports with /fcc sim: talents, ranks by spell and start thresholds.
function simEngineTag(text) {
    return String(text || "").match(/v?\d+(?:\.\d+)+/)?.[0] || "";
}

function simAddonPacket(trees, job, best) {
    const ranks = simDecode(trees, best.talents), list = [];
    trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
        if (ranks[i][j]) list.push(`${t.spellId || 0}:${ranks[i][j]}:${t.name.replace(/[,;:=]/g, " ")}`);
    }));
    const th = Object.entries(best.thresholds || {}).map(([k, v]) => `${k.replace(/[,;:=]/g, " ")}=${String(v).replace(/[,;:=]/g, "")}`);
    const top = (job.result?.rows || [])[0];
    const label = (job.contextLabel || job.context).replace(/[,;:=]/g, " ");
    return ["FCCSIM1", "ctx=" + label, "c=" + (job.classFile || "DRUID"), "m=" + simUnit(job.metric) + " " + (top ? top.mean.toFixed(1) : "?"),
        "t=" + best.talents, "r=" + list.join(","), "th=" + th.join(","),
        ...(simEngineTag(job.engine) ? ["e=" + simEngineTag(job.engine)] : []),
        ...(job.finishedAt ? ["d=" + new Date(job.finishedAt * 1000).toISOString().slice(0, 10)] : []),
    ].join(";");
}

// Only the approved scale carries points. A talent plan alone must never replace them.
function simWeightFields(job, weights) {
    // Character keys contain UTF-8 names and realm separators. Hex keeps the packet unambiguous.
    const owner = Array.from(new TextEncoder().encode(current().id), b => b.toString(16).padStart(2, "0")).join("");
    return ["c=" + job.classFile, "spec=" + job.specId, "level=60", "owner=" + owner,
        "w=" + Object.entries(weights).map(([k, v]) => k + ":" + v.toFixed(3)).join(",")];
}

function simPlanReason(job, row) {
    if (!row?.id || !job.classFile || row.classFile !== job.classFile)
        return "Select a character of the simulated class to save this plan.";
    if (job.gearSource !== "reference" && job.characterId !== row.id)
        return "Select the character whose gear was simulated or run a new simulation.";
    return "";
}

function simSavePlan(parent, job, build, label, primary = false) {
    const row = current();
    const reason = simPlanReason(job, row);
    if (reason) {
        if (primary) element(parent, "span", reason, "fine-print");
        return;
    }
    const title = "Save plan for " + row.name;
    const b = element(parent, "button", primary ? title : "Save plan", primary ? "primary" : "secondary");
    b.type = "button";
    b.title = title;
    b.onclick = () => {
        if (current()?.id !== row.id || simPlanReason(job, current())) return;
        const store = talentPlanStore(job.classFile);
        const previous = store.get();
        if (previous?.talents && previous.talents !== build.talents &&
            !window.confirm("Replace the saved talent plan for " + row.name + "?")) return;
        store.set({talents: build.talents, label: String(label).slice(0, 120), savedAt: Math.floor(Date.now() / 1000)});
        location.hash = "#talents/" + job.classFile;
    };
}

function simAddonCta(parent, packet, what) {
    const box = element(parent, "div", "", "sim-addon");
    const b = simCopy(box, "Copy build and weights for the addon", packet);
    b.className = "primary";
    element(box, "span", `In game, open FCC → Talents → Import a build. Paste with Ctrl+V and press Import. ${what}`, "fine-print");
    const more = element(box, "details");
    element(more, "summary", "Show the text");
    const text = element(more, "textarea");
    text.readOnly = true; text.rows = 3; text.value = packet;
    return box;
}

function simAddonBlock(parent, status, job, best) {
    const box = element(parent, "div", "", "sim-addon");
    simSavePlan(box, job, best, job.contextLabel + " · best found", true);
    if (!simPlanReason(job, current())) {
        const target = current().level < 60 ? "Level 60 target for leveling. " : "";
        element(box, "span", target + "Saves talents only. Wait for Talents to confirm the file is ready before pressing FCC Sync in WoW. You spend the points yourself.", "fine-print");
    }
    const more = element(box, "details");
    const thresholds = Object.keys(best.thresholds || {}).length > 0;
    element(more, "summary", thresholds ? "Manual import · talents and rotation thresholds" : "Manual import · talents only");
    const trees = simTrees(status, job.classFile);
    if (trees) {
        const packet = simAddonPacket(trees, job, best);
        element(more, "p", "In WoW, open FCC → Talents → Import a build. Paste with Ctrl+V and press Import. Stat weights are separate.", "fine-print");
        simCopy(more, "Copy for the addon", packet);
        const text = element(more, "textarea");
        text.readOnly = true; text.rows = 3; text.value = packet;
    }
    simCopy(more, "Copy talent string", best.talents);
}

function simEngineCard(parent, status) {
    const card = element(parent, "article", "", "settings-block");
    element(card, "h3", "1. Simulator");
    const install = status.install || {};
    if (status.engine.available) {
        const latest = status.freshness?.latestEngine, have = simEngineTag(status.engine.version);
        if (latest && have && latest !== have) element(card, "p", `WoWSims released wowsimcli ${latest}. You have ${have}. Update so results follow the game.`, "callout warn");
        else element(card, "p", `Ready · wowsimcli ${status.engine.version}`, "callout ok");
        element(card, "p", "WoWSims Forever updates often. Update the simulator when a patch lands so results follow the game.", "fine-print");
    } else {
        element(card, "p", "The simulator is not installed yet. FCC downloads the official wowsimcli release from the WoWSims Forever project on GitHub (about 10 MB).", "callout warn");
    }
    if (install.state === "running") {
        element(card, "p", install.message || "Downloading…");
        element(card, "progress").setAttribute("aria-label", "Installing simulator");
        return false;
    }
    if (install.state === "failed" || install.state === "done") element(card, "p", install.message, install.state === "failed" ? "callout warn" : "muted");
    const behind = status.freshness?.latestEngine && simEngineTag(status.engine.version) && status.freshness.latestEngine !== simEngineTag(status.engine.version);
    const b = element(card, "button", status.engine.available ? (behind ? "Update to " + status.freshness.latestEngine : "Update simulator") : "Install simulator",
        status.engine.available && !behind ? "secondary" : "primary");
    b.type = "button";
    b.onclick = async () => {
        b.disabled = true;
        try { await simApi("install", {}); } catch (error) { element(card, "p", error.message, "callout warn"); }
        simSchedule(parent, 300);
    };
    return status.engine.available;
}

// The preset a character starts on: the build it plays (Equipment → Build), else their Druid role, else the first build of their class's first simulated
// damage or tank spec (healers come after them, as in classes.default_spec).
function simDefaultPreset(status, classFile, role, row) {
    const reg = status.registry, own = row?.classFile === classFile ? currentGuide(row)?.preset : null;
    if (own && status.defaults[own]) return own;
    if (!reg) return role || "cat";
    if (!classFile || classFile === "DRUID") return role === "bear" ? "bear" : "cat";
    const order = ["ready", "upstream", "limited", "none"];
    const specs = (reg.classes[classFile]?.specs || []).map(id => reg.specs[id]).filter(sp => sp.presets.length)
        .sort((a, b) => (a.role === "healer") - (b.role === "healer") || order.indexOf(a.simulation) - order.indexOf(b.simulation));
    return specs[0]?.presets[0] || "cat";
}

function simForm(parent, status, enabled) {
    const card = element(parent, "article", "", "settings-block");
    element(card, "h3", "2. What do you want to simulate?");
    const row = typeof current === "function" ? current() : null;
    const role = (row ? profile().role : ui.role) || "cat";
    const reg = status.registry;
    const f = simState.form ??= {mode: "single", budget: "standard", iterations: 5000};
    if (f.character !== (row?.id ?? null)) { f.character = row?.id ?? null; f.preset = null; f.context = null; }
    if (!f.preset || !status.defaults[f.preset]) f.preset = simDefaultPreset(status, row?.classFile, role, row);
    const presetInfo = reg?.presets?.[f.preset] ?? {id: f.preset, classFile: "DRUID", spec: f.preset, label: f.preset};
    const classFile = presetInfo.classFile;
    const fights = status.contexts.filter(c => c.spec === f.preset);
    if (!f.context || !fights.some(c => c.id === f.context)) f.context = fights[0]?.id;
    const ctx = status.contexts.find(c => c.id === f.context);
    const spec = ctx?.spec || f.preset;
    if (f.spec !== spec) { f.spec = spec; f.talents = status.defaults[spec].talents; f.compare = status.defaults[spec].talents; }

    const grid = element(card, "div", "", "sim-grid");
    const pick = (label, options, value, changed, help) => {
        const box = element(grid, "label", label);
        const input = element(box, "select");
        for (const [v, name] of options) element(input, "option", name).value = v;
        input.value = value;
        input.onchange = () => { changed(input.value); simDraw(parent, status); };
        if (help) element(box, "small", help, "muted");
        return input;
    };
    if (reg) {
        const classes = Object.entries(reg.classes).filter(([, c]) => c.specs.some(id => reg.specs[id].presets.length));
        pick("Class", classes.map(([id, c]) => [id, c.name]), classFile, v => { f.preset = simDefaultPreset(status, v, v === "DRUID" ? role : null, row); },
            row && row.classFile && row.classFile !== classFile ? `${row.name} is a ${reg.classes[row.classFile]?.name ?? row.classFile}.` : "");
        const builds = classes.find(([id]) => id === classFile)[1].specs.flatMap(id => reg.specs[id].presets.map(p => [p, reg.presets[p].label, reg.specs[id]]));
        const sp = reg.specs[presetInfo.spec];
        pick("Spec and build", builds.map(([p, label]) => [p, label]), f.preset, v => { f.preset = v; },
            sp?.simulation === "limited" ? "WoWSims models this spec with a thin preset. Treat results as a rough guide." :
            f.preset === "cat" || f.preset === "bear" ? "FCC's researched Feral setup." :
            sp?.role === "healer" ? "WoWSims Forever's raid-healing setup: nine raid members take damage and you keep them up. HPS includes shields." :
            "The tested setup from WoWSims Forever: gear, talents, rotation, buffs.");
        const unsimulated = (reg.classes[classFile]?.specs || []).map(id => reg.specs[id]).filter(sp => sp.simulation === "none");
        if (unsimulated.length) element(grid, "p", unsimulated.map(sp => sp.label).join(", ") + " " + reg.classes[classFile].name +
            ": WoWSims Forever has no healing model for this spec yet, so it cannot be simulated. Gear points use an estimate from the other healers.", "fine-print sim-span");
    }
    pick("Goal", [["single", "Check one build"], ["compare", "Compare builds side by side"], ["optimize", "Find the best talents and start thresholds"], ["weights", "Stat weights for this gear"]],
        f.mode, v => { f.mode = v; if (v === "weights" && f.iterations < 5000) f.iterations = 20000; },
        {single: "Fast. One simulation of one talent build.", compare: "Ranks up to six builds on the same random seeds.", optimize: "Searches talents and APL thresholds together. Takes minutes.",
         weights: "How much each stat is worth on this gear and fight, ready for Pawn. Runs one simulation per stat."}[f.mode]);
    pick("Fight", fights.map(c => [c.id, c.label]), f.context, v => { f.context = v; },
        simTank(ctx) ? "Tank fights rank threat and keep damage taken in check." : ctx?.metric === "hps" ? "Healing fights rank healing per second. The 3 min fight runs low on mana; the 1 min fight shows raw throughput." : "DPS fights rank damage per second.");
    const equipment = row?.equipment ?? row?.lastKnownEquipment;
    const feral = spec === "cat" || spec === "bear";
    const gearOptions = [["reference", feral ? "Research reference gear" : "Preset gear"]];
    const sameClass = row?.classFile === classFile;
    if (sameClass && Array.isArray(equipment) && equipment.length) gearOptions.unshift(["observed", `${row.name}'s current gear`]);
    if (!f.gearChosen || !gearOptions.some(([v]) => v === f.gear)) f.gear = gearOptions[0][0];
    pick("Gear", gearOptions, f.gear, v => { f.gear = v; f.gearChosen = true; },
        f.gear === "observed" ? "Read from the addon's last saved observation." :
        row && !sameClass ? `${row.name} plays another class, so the ${feral ? "research" : "preset"} gear is used.` : feral ? "The gear used in Mission research." : "The gear in the WoWSims preset.");
    if (f.gear === "observed" && row?.level < 60) element(card, "p", `${row.name} is level ${row.level}. The simulator models a level 60 character with 51 talent points, so treat these numbers as a gear comparison, not as your current damage.`, "callout warn");
    if (f.mode === "weights") pick("Accuracy", [["5000", "Quick (5,000 per stat)"], ["20000", "Normal (20,000 per stat)"], ["50000", "Precise (50,000 per stat)"]],
        String([5000, 20000, 50000].includes(f.iterations) ? f.iterations : 20000), v => { f.iterations = Number(v); });
    if (f.mode === "single" && ![2000, 5000, 20000].includes(f.iterations)) f.iterations = 5000;
    if (f.mode === "single") pick("Accuracy", [["2000", "Quick (2,000 iterations)"], ["5000", "Normal (5,000)"], ["20000", "Precise (20,000)"]],
        String(f.iterations), v => { f.iterations = Number(v); });
    if (f.mode === "optimize") pick("Search depth", [["quick", "Quick · about 5 min"], ["standard", "Standard · about 20 min"], ["thorough", "Thorough · an hour or more"]],
        f.budget, v => { f.budget = v; }, "Times assume about 1 ms per iteration.");

    const talentBox = element(card, "label", f.mode === "compare" ? "Talent builds, one per line" : (f.mode === "optimize" ? "Starting talent build (51 points)" : "Talent build"));
    talentBox.className = "sim-talents";
    const input = element(talentBox, f.mode === "compare" ? "textarea" : "input");
    input.spellcheck = false;
    input.value = f.mode === "compare" ? f.compare : f.talents;
    input.oninput = () => { if (f.mode === "compare") f.compare = input.value; else f.talents = input.value; };
    if (f.mode === "compare") input.rows = 4;
    const treeNames = (simTrees(status, classFile) || []).map(t => t.name).join("-");
    element(talentBox, "small", `Format: ${treeNames || "tree"} ranks, as in WoWSims, for example ${status.defaults[spec].talents}`, "muted");
    const reset = element(card, "button", feral ? "Use the research build" : "Use the preset build", "secondary");
    reset.type = "button";
    reset.onclick = () => { f.talents = status.defaults[spec].talents; f.compare = f.talents; simDraw(parent, status); };

    const run = element(card, "button", "Run simulation", "primary");
    run.type = "button";
    run.disabled = !enabled || status.job?.state === "running";
    if (!enabled) element(card, "p", "Install the simulator first.", "fine-print");
    run.onclick = async () => {
        run.disabled = true;
        const talents = f.mode === "compare" ? f.compare.split(/\s+/).filter(Boolean) : [f.talents.trim()];
        const body = {mode: f.mode, context: f.context, talents, iterations: f.iterations, budget: f.budget,
            gear: f.gear === "observed" ? {source: "observed", character: row?.name, characterId: row.id, level: row.level, equipment: equipment.map(({slot, itemID, enchantID, suffixID}) => ({slot, itemID, enchantID, suffixID}))} : {source: "reference"}};
        try { await simApi("start", body); simSchedule(parent, 100); }
        catch (error) { run.disabled = false; element(card, "p", error.message, "callout warn"); }
    };
}

function simJobCard(parent, job) {
    const card = element(parent, "article", "", "settings-block sim-running");
    element(card, "h3", "Running · " + job.contextLabel);
    const p = job.progress || {};
    const bar = element(card, "progress");
    bar.setAttribute("aria-label", "Simulation progress");
    if (p.total) { bar.max = p.total; bar.value = Math.min(p.iterations, p.total); }
    element(card, "p", `${p.stage || "Working"} · ${simNumber.format(p.iterations || 0)} iterations simulated`);
    const stop = element(card, "button", "Stop", "secondary");
    stop.type = "button";
    stop.onclick = async () => { stop.disabled = true; await simApi("cancel", {}).catch(() => {}); };
}

function simResultCard(parent, job, heading, status) {
    const card = element(parent, "article", "", "settings-block");
    element(card, "h3", heading);
    element(card, "p", [job.contextLabel, job.gear, "wowsimcli " + job.engine, new Date(job.finishedAt * 1000).toLocaleString("en")].join(" · "), "fine-print");
    if (job.state === "failed") { element(card, "p", job.error, "callout warn"); return; }
    if (/test|fake/i.test(job.engine)) element(card, "p", "Test engine · synthetic results for UI checks only.", "callout warn");
    const stale = simStale(job, status);
    if (stale) element(card, "p", "Out of date · " + stale + " Run this fight again before you follow it.", "callout warn sim-stale");
    if (job.state === "cancelled") { element(card, "p", "Stopped before it finished."); return; }
    const result = job.result || {};
    const unit = simUnit(job.metric);
    if (job.mode === "weights") { simWeightsResult(card, job, result, stale); return; }
    if (result.best) {
        const best = element(card, "div", "", "callout ok");
        element(best, "strong", "Best found: " + result.best.talents);
        simAddonBlock(best, status, job, result.best);
        const list = element(best, "ul");
        for (const [name, value] of Object.entries(result.best.thresholds)) element(list, "li", `${name}: ${value}`);
        const trees = simTrees(status, job.classFile);
        if (trees && result.startingBuild) {
            const changes = simChanges(trees, result.best.talents, result.startingBuild.talents);
            element(best, "p", changes.length ? "Talent changes from the starting build: " + changes.map(c => `${c.delta > 0 ? "+" : ""}${c.delta} ${c.name} (${c.rank}/${c.max})`).join(", ")
                : "The starting talents held up. Only the thresholds listed above changed.");
            simTalentTree(best, trees, result.best.talents, result.startingBuild.talents);
        }

    }
    if (!result.best && result.rows?.length) simAddonBlock(card, status, job, result.rows[0]);
    const table = element(card, "table", "", "sim-table");
    const head = element(element(table, "thead"), "tr");
    for (const h of ["#", "Talents", unit, "vs best", ...(simTank(job) ? ["DTPS"] : []), ""]) element(head, "th", h);
    const body = element(table, "tbody");
    (result.rows || []).forEach((r, i) => {
        const tr = element(body, "tr");
        if (r.alive === false) tr.className = "muted";
        element(tr, "td", String(i + 1));
        element(element(tr, "td"), "code", r.talents);
        element(tr, "td", `${simNumber.format(r.mean)} ± ${simNumber.format(r.meanCi95 ?? r.ci95)}`);
        element(tr, "td", i === 0 ? "best" : !r.diff ? "tie" : `${simNumber.format(r.diff)} ± ${simNumber.format(r.ci95)}`);
        if (simTank(job)) element(tr, "td", r.dtps == null ? "–" : simNumber.format(r.dtps));
        const tools = element(tr, "td", "", "sim-row-tools");
        simCopy(tools, "Copy", r.talents);
        simSavePlan(tools, job, r, `${job.contextLabel} · #${i + 1}`);
    });
    element(card, "p", "± is the 95% interval. A difference smaller than its interval is a tie.", "fine-print");
    const jobTrees = simTrees(status, job.classFile);
    if (jobTrees && result.rows?.length && !result.best) {

        const box = element(card, "details");
        element(box, "summary", "Show the talents of each build");
        const base = result.rows[0].talents;
        result.rows.forEach((r, i) => {
            element(box, "h4", `#${i + 1} ${r.talents}`);
            simTalentTree(box, jobTrees, r.talents, i ? base : null);
        });
    }
    if (result.missingThresholds?.length) element(card, "p", "This simulator version no longer has these APL thresholds, so they were skipped: " + result.missingThresholds.join(", "), "callout warn");
}

const SIM_STAT_INDEX = {strength: 0, agility: 1, stamina: 2, intellect: 3, healingPower: 4, spellDamage: 5, spellPen: 12, spirit: 13, attackPower: 14,
    rangedAttackPower: 15, hit: 17, crit: 18, haste: 19, armorPen: 20, expertise: 21, defense: 22, block: 23, blockValue: 24, dodge: 25, parry: 26, armor: 27, bonusArmor: 28, mp5: 31,
    mainHandDps: 40, offHandDps: 41, rangedDps: 42};

function simWeightReason(job, row, stale) {
    if (stale) return "Run the simulation again with the current engine.";
    if (!row || row.level !== 60) return "Level 60 model only. Leveling gear will not be scored.";
    if (job.modelLevel !== 60 || !job.id || !job.specId || !["observed", "reference"].includes(job.gearSource))
        return "Older result without a verified level or spec. Run it again.";
    if (job.classFile !== row.classFile) return "Select a character of the simulated class.";
    if (job.gearSource === "observed" && (job.characterId !== row.id || job.observedLevel !== row.level))
        return "These items came from another character or level. Run again with this character’s gear.";
    if (["cat", "bear"].includes(job.specId) && profile().role !== job.specId)
        return "Choose the matching Cat or Bear role in Equipment first.";
    return "";
}

function simUseWeights(card, job, w, stale) {
    const row = current(), reason = simWeightReason(job, row, stale);
    if (reason || !Object.keys(w).length) {
        element(card, "p", reason || "No usable weights in this result.", "callout warn");
        return false;
    }
    const spec = job.specId, key = identity(row);
    if (activeWeights(spec)?.scope.job === job.id) {
        element(card, "p", row.name + " · Level 60 · " + weightsName() + " weights in use for Equipment and Item Library.", "callout ok");
        return true;
    }
    const entry = {w, at:job.finishedAt, label:(job.contextLabel + " · " + job.gear).slice(0,120),
        scope:{character:row.id, classFile:row.classFile, level:60, spec, job:job.id}};
    const b = element(card, "button", "Apply " + spec + " weights to " + row.name + " · Level 60", "secondary");
    b.type = "button";
    const note = element(card, "p", "Replaces this spec’s comparison weights on the PC and synced devices.", "fine-print");
    note.setAttribute("role", "status");
    b.onclick = async () => {
        b.disabled = true;
        try {
            await saveSequence;
            if (current()?.id !== row.id || simWeightReason(job, current(), stale)) throw new Error("Selection changed. Reopen this result.");
            const before = profile(), base = sharedBases.get(key);
            if (base && JSON.stringify(before) !== JSON.stringify(base.value)) throw new Error("Sync other edits first.");
            const next = {...before, statWeights:{...before.statWeights, [spec]:entry}};
            if (["cat", "bear"].includes(spec)) delete next.gearSpec;
            else next.gearSpec = spec;
            // Weights just applied decide what Equipment ranks for, unless they are for the build chosen there.
            const guides = workingAssets.get("guides")?.guides;
            if (guides?.[next.guide]?.spec !== spec) delete next.guide;
            await anywhere.confirmProfile(key, next, base);
            if (activeWeights(spec)?.scope.job !== job.id) throw new Error("Sync to verify which weights are active.");
            await render();
        } catch (error) {
            b.disabled = false;
            note.className = "callout warn";
            note.textContent = "Could not confirm weights. " + error.message;
        }
    };
    return false;
}

function simWeightsResult(card, job, result, stale) {
    const unit = simUnit(job.metric), bear = simTank(job);
    element(card, "p", `Build ${result.build?.talents ?? ""} · ${simNumber.format(result.base)} ${unit} at the start · ${simNumber.format(result.iterations)} iterations per stat`, "fine-print");
    const rows = [...(result.rows || [])].sort((a, b) => (b.weight ?? 0) - (a.weight ?? 0));
    const top = Math.max(...rows.map(r => r.weight ?? 0), 1);
    const table = element(card, "table", "", "sim-table sim-weights");
    const head = element(element(table, "thead"), "tr");
    for (const h of ["Stat", "Weight", "", `${unit} per point`, ...(bear ? ["Damage taken per point"] : [])]) element(head, "th", h);
    const body = element(table, "tbody");
    for (const r of rows) {
        const tr = element(body, "tr");
        element(tr, "td", r.label);
        element(tr, "td", r.weight == null ? "–" : `${r.weight.toFixed(2)} ± ${r.weightCi95.toFixed(2)}`, "sim-weight");
        const bar = element(element(tr, "td"), "span", "", "sim-weight-bar");
        bar.style.width = `${Math.max(0, (r.weight ?? 0) / top) * 100}%`;
        element(tr, "td", `${r.perPoint.toFixed(3)} ± ${r.ci95.toFixed(3)}`);
        if (bear) element(tr, "td", r.survivalPerPoint == null ? "–" : `${r.survivalPerPoint.toFixed(3)} ± ${r.survivalCi95.toFixed(3)}`);
    }
    const reference = (result.rows || []).find(r => r.key === (result.reference || "agility"))?.label ?? "Agility";
    element(card, "p", `Level 60 estimate for this build and encounter. Weight is the value of one point of the stat compared with one point of ${reference}. ± is the 95% interval: two stats closer than that are worth the same.` +
        (bear ? " For tanks, a negative damage-taken number is good: that stat makes you harder to kill." : ""), "fine-print");
    const w = {};
    for (const r of result.rows || []) {
        const index = r.index ?? SIM_STAT_INDEX[r.key];
        if (index != null && r.weight != null && Number.isFinite(r.weight)) w[index] = Math.round(Math.max(-100, Math.min(100, r.weight)) * 1000) / 1000;
    }
    const approved = simUseWeights(card, job, w, stale);
    if (result.build?.talents && approved) {
        simAddonCta(card, ["FCCSIM1", "ctx=" + (job.contextLabel || job.context).replace(/[,;:=]/g, " "), "m=" + unit + " " + simNumber.format(result.base).replace(/,/g, ""),
            "t=" + result.build.talents, ...(simEngineTag(job.engine) ? ["e=" + simEngineTag(job.engine)] : []),
            ...(job.finishedAt ? ["d=" + new Date(job.finishedAt * 1000).toISOString().slice(0, 10)] : []), ...simWeightFields(job, w)].join(";"),
            "Choose the matching role in Gear for Cat or Bear. Gear shows points for items with known stats.");
    }
    if (result.pawn) {
        const box = element(card, "details", "", "sim-addon");
        element(box, "summary", "Use in Pawn");
        element(box, "p", "In game, open Pawn (/pawn) → Scale → Import scale, paste this text and press Accept. Item tooltips then show how much each item is worth for this fight and gear.", "fine-print");
        const text = element(box, "textarea");
        text.readOnly = true; text.rows = 3; text.value = result.pawn;
        simCopy(box, "Copy for Pawn", result.pawn);
    }
}

// Why a finished result may no longer match the game, or "" while it is current.
function simStale(job, status) {
    const now = simEngineTag(status?.engine?.version), then = simEngineTag(job.engine);
    if (now && then && now !== then) return `Simulated on wowsimcli ${then}; the simulator is now ${now}.`;
    const latest = status?.freshness?.latestEngine;
    if (latest && then && latest !== then) return `WoWSims released ${latest} after this result.`;
    const days = job.finishedAt ? Math.floor((Date.now() / 1000 - job.finishedAt) / 86400) : 0;
    return days > 14 ? `This result is ${days} days old.` : "";
}

function simDraw(host, status) {
    host.replaceChildren();
    const watch = status.freshness?.watch;
    if (watch?.open) {
        const banner = element(host, "p", "The nightly check found that the newest simulator changes a recommended build. Update the simulator and run your fight again. ", "callout warn sim-watch");
        if (watch.url) { const a = element(banner, "a", "What changed"); a.href = watch.url; a.target = "_blank"; a.rel = "noopener"; }
    }
    const ready = simEngineCard(host, status);
    const job = status.job;
    if (job?.state === "running") simJobCard(element(host, "div", "", "sim-job"), job);
    simForm(host, status, ready);
    if (job && job.state !== "running") simResultCard(host, job, "Latest result", status);
    const older = (status.results || []).filter(r => r.id !== job?.id);
    if (older.length) {
        const box = element(host, "details");
        element(box, "summary", `Earlier results (${older.length})`);
        for (const r of older) simResultCard(box, r, r.contextLabel + " · " + {single: "one build", compare: "comparison", optimize: "optimization", weights: "stat weights"}[r.mode], status);
    }
    if (status.install?.state === "running" || job?.state === "running") simSchedule(host, 1000);
}

async function simulationPage() {
    simStopPolling();
    element(view, "p", "Run WoWSims Forever on this PC with your own gear. Results stay on this computer. Nothing here changes the game.");
    const host = element(view, "div", "", "sim-page");
    let status;
    try { status = await simApi("status"); }
    catch (error) {
        element(host, "p", location.protocol === "https:" ? "Simulations run only in the desktop app on your PC." : error.message, "callout warn");
        return;
    }
    simDraw(host, status);
}
