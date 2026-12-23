"use strict";
// Talents page: the class's three trees laid out like the game's talent window (rows, columns,
// prerequisite arrows, ranks), a plan you can edit or load from a simulation, the order to pick
// the remaining points, and the text that sends the plan to the addon. Positions come from game
// data (talent-trees.json); no game art is shipped, so tiles show the talent name.
// Loaded before unified.js so that the section table can reference talentPage.

const TALENT_CLASSES = ["DRUID", "HUNTER", "MAGE", "PALADIN", "PRIEST", "ROGUE", "SHAMAN", "WARLOCK", "WARRIOR"];

async function talentTreesData() {
    if (!workingAssets.has("talentTrees")) workingAssets.set("talentTrees", await get("/talent-trees.json"));
    return workingAssets.get("talentTrees");
}

// Plans are kept per character and class in the shared profile, or on this device when there is
// no character or the first sync has not happened yet.
// The profile object is looked up on every call: a background sync replaces it with a fresh copy.
function talentPlanStore(cls) {
    const row = current();
    if (row) {
        const key = identity(row);
        const live = () => state.profiles[key] ??= {items:{}, prices:{}, decisions:{}, role:"cat"};
        // A plan saved on this device (before the first character or sync) shows until the profile has its own.
        return {get: () => state.profiles[key]?.talentPlans?.[cls] ?? ui.talentPlans?.[cls],
            set: plan => {
                const p = live(); p.talentPlans ??= {}; p.talentPlans[cls] = plan;
                try { save(); } catch { ui.talentPlans ??= {}; ui.talentPlans[cls] = plan; persistUI(); }
            }};
    }
    ui.talentPlans ??= {};
    return {get: () => ui.talentPlans[cls], set: plan => { ui.talentPlans[cls] = plan; persistUI(); }};
}

function talentSafe(text) { return String(text).replace(/[,;:=|]/g, " ").replace(/\s+/g, " ").trim(); }

// The addon's /fcc sim text for a plan: class, talent string and ranks by spell.
function talentAddonPacket(cls, trees, ranks, label) {
    const list = [];
    trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
        if (ranks[i][j]) list.push(`${t.spellId || 0}:${ranks[i][j]}:${talentSafe(t.name)}`);
    }));
    return ["FCCSIM1", "ctx=" + talentSafe(label || "Talent plan").slice(0, 80), "c=" + cls, "t=" + talentPlan.encode(ranks), "r=" + list.join(",")].join(";");
}

// Builds the desktop simulator already knows for this class: its presets and recent results (desktop only).
async function talentSimBuilds(cls) {
    if (location.protocol === "https:") return [];
    try {
        const response = await fetch("/api/v1/sim/status");
        if (!response.ok) return [];
        const status = await response.json();
        const presets = status.registry?.presets ?? {};
        const out = [];
        for (const [id, d] of Object.entries(status.defaults || {})) {
            if (d?.talents && (presets[id]?.classFile ?? "DRUID") === cls) out.push([`Simulator preset · ${presets[id]?.label ?? id}`, d.talents]);
        }
        for (const r of status.results || []) {
            if ((r.classFile || "DRUID") !== cls) continue;
            const res = r.result || {};
            if (res.best?.talents) out.push([`${r.contextLabel} · best found`, res.best.talents]);
            (res.rows || []).slice(0, 6).forEach((row, i) => out.push([`${r.contextLabel} · #${i + 1} ${simUnit(r.metric)} ${simNumber.format(row.mean)}`, row.talents]));
        }
        const seen = new Set();
        return out.filter(([, t]) => !seen.has(t) && seen.add(t)).slice(0, 24);
    } catch { return []; }
}

// Long words in narrow tiles break with a hyphen instead of being cut ("Special-ization").
const talentSoftHyphens = name => name.replace(/[A-Za-z']{9,}/g, w => {
    // Break between two consonants ("Shadow-form", "Martyr-dom"), never inside ch/sh/th/ph/ck/ng; else in the middle.
    const cons = c => /[bcdfghjklmnpqrstvwxz]/i.test(c), pairs = /^(ch|sh|th|ph|ck|ng|gh|wh)$/i;
    const cuts = [];
    for (let i = 3; i <= w.length - 3; i++) if (cons(w[i - 1]) && cons(w[i]) && !pairs.test(w[i - 1] + w[i]) && i - (cuts.at(-1) ?? 0) >= 3) cuts.push(i);
    if (!cuts.length) cuts.push(Math.ceil(w.length / 2));
    let out = "", last = 0;
    for (const i of cuts) { out += w.slice(last, i) + "\u00ad"; last = i; }
    return out + w.slice(last);
});

// What the addon saw the last time this character opened the game's talent window (FCCDB.talentWindow).
function talentWindowCheck(check) {
    const when = Number.isFinite(check.seenAt) ? new Date(check.seenAt * 1000).toLocaleString("en", {dateStyle: "medium", timeStyle: "short"}) : "";
    const found = Number.isInteger(check.matched) && Number.isInteger(check.total) ? ` FCC found ${check.matched} of ${check.total} talents.` : "";
    const head = `Game check ${when}:`;
    if (check.status === "ok" && check.offPlan > 0) return {ok: false, text: `${head} ${check.offPlan === 1 ? "one talent has" : `${check.offPlan} talents have`} more points than the plan, so a respec is needed before the next pick can be marked. The talent window marks them red.${found}`};
    if (check.status === "ok" && check.nextShown) return {ok: true, text: `${head} the talent window marked ${check.next ?? "the next pick"} with the gold glow.${found}`};
    if (check.status === "ok" && check.next && !check.buttons) return {ok: false, text: `${head} FCC read the talents but found no talent buttons in the window, so no glow was drawn. The panel beside the window still listed the order.${found}`};
    if (check.status === "ok" && check.next) return {ok: true, text: `${head} the next pick, ${check.next}, was in another tree than the one open; the panel beside the window named it.${found}`};
    if (check.status === "ok") return {ok: true, text: `${head} the talents matched the plan.${found}`};
    if (check.status === "nomatch") return {ok: false, text: `${head} FCC did not recognise the window's talents (game update?), so nothing was marked. Update FCC.`};
    if (check.status === "noapi") return {ok: false, text: `${head} the game's talent data could not be read, so nothing was marked.`};
    if (check.status === "error") return {ok: false, text: `${head} the marks hit an error and were hidden (${check.error ?? "unknown"}).`};
    if (check.status === "unread") return {ok: true, text: `${head} in combat; the marks show after combat.`};
    if (check.status === "class") return {ok: false, text: `${head} the plan in game is for another class.`};
    return {ok: true, text: `${head} no plan in use in game yet.`};
}

async function talentPage(target) {
    const data = await talentTreesData();
    const row = current();
    const ownClass = TALENT_CLASSES.includes(row?.classFile) ? row.classFile : null;
    let cls = TALENT_CLASSES.includes(target) ? target : (ownClass ?? (TALENT_CLASSES.includes(ui.talentClass) ? ui.talentClass : "DRUID"));
    const trees = data.classes[cls].trees;
    const store = talentPlanStore(cls);
    const observed = ownClass === cls && row?.talentStatus === "ok" && Array.isArray(row.talents) ? talentPlan.fromLearned(trees, row.talents) : null;
    const learned = observed?.ranks ?? null;
    const saved = store.get();
    let plan = (saved && talentPlan.decode(trees, saved.talents)) || (learned ? learned.map(t => t.slice()) : talentPlan.empty(trees));
    let label = saved?.label || (learned ? "My talents" : "New plan");
    let selected = ui.talentSelected?.cls === cls ? ui.talentSelected : null;
    let editing = Boolean(ui.talentEditing);

    const intro = element(view, "p", "", "muted");
    intro.textContent = "Laid out like the game's talent window. Plan a build and see the order to pick it. The saved plan goes to the game by itself, and the game's talent window glows on the next pick.";

    const controls = element(view, "div", "", "tt-controls");
    const classPick = select(controls, "Class", TALENT_CLASSES.map(c => [c, data.classes[c].name + (c === ownClass ? " (this character)" : "")]), value => {
        ui.talentClass = value; persistUI(); location.hash = "#talents/" + value;
    });
    classPick.value = cls;
    const stringBox = element(controls, "label", "Talent string");
    stringBox.className = "tt-string";
    const input = element(stringBox, "input");
    input.spellcheck = false; input.autocomplete = "off";
    input.setAttribute("inputmode", "numeric");
    const loadBox = element(controls, "label", "Load a build");
    const loader = element(loadBox, "select");
    element(loader, "option", "Choose…").value = "";
    if (learned) element(loader, "option", "My talents now").value = "learned";
    element(loader, "option", "Empty tree").value = "empty";

    const summary = element(view, "div", "", "tt-summary");
    const tabs = element(view, "div", "", "tt-tabs");
    tabs.setAttribute("role", "tablist");
    const board = element(view, "div", "", "tt-board");
    const detail = element(view, "article", "", "tt-detail");
    detail.setAttribute("aria-live", "polite");
    const send = element(view, "article", "", "tt-send");
    const orderBox = element(view, "details", "", "tt-order");
    orderBox.open = true;

    function persist() {
        store.set({talents: talentPlan.encode(plan), label, savedAt: Math.floor(Date.now() / 1000)});
    }
    function setPlan(next, nextLabel) {
        plan = next; if (nextLabel) label = nextLabel;
        persist(); draw();
    }
    function change(i, j, delta) {
        const next = plan.map(t => t.slice());
        // A refused change still redraws, so a click on a maxed or locked talent selects it.
        if ((delta > 0 && !talentPlan.canBuy(trees, plan, i, j)) || (delta < 0 && !talentPlan.canRefund(trees, plan, i, j))) { draw(); return; }
        next[i][j] += delta;
        setPlan(next, label === "My talents" ? "Edited plan" : label);
    }

    loader.onchange = () => {
        const v = loader.value;
        if (v === "learned") setPlan(learned.map(t => t.slice()), "My talents");
        else if (v === "empty") setPlan(talentPlan.empty(trees), "New plan");
        else if (v) { const parsed = talentPlan.decode(trees, v); if (parsed) setPlan(parsed, loader.selectedOptions[0].textContent); }
        loader.value = "";
    };
    const researched = Object.entries(workingAssets.get("guides")?.guides ?? {}).filter(([, g]) => g.class === cls && g.talents && talentPlan.decode(trees, g.talents))
        .sort((a, b) => a[1].tree - b[1].tree);
    for (const [, g] of researched) element(loader, "option", g.label + " research build").value = g.talents;
    // "Use as my talent plan" on the Research page lands here.
    if (ui.talentLoad?.cls === cls) {
        const ranks = talentPlan.decode(trees, ui.talentLoad.talents);
        if (ranks) { plan = ranks; label = ui.talentLoad.label; persist(); }
        delete ui.talentLoad; persistUI();
    }
    talentSimBuilds(cls).then(list => { for (const [name, talents] of list) element(loader, "option", name).value = talents; });
    input.onchange = () => {
        const parsed = talentPlan.decode(trees, input.value);
        if (!parsed) { input.setCustomValidity("Use digits 0-5 in three parts, for example 050022-5220030212301-055"); input.reportValidity(); return; }
        input.setCustomValidity("");
        setPlan(parsed, "Pasted build");
    };

    function draw() {
        input.value = talentPlan.encode(plan);
        const problems = talentPlan.problems(trees, plan);
        const order = talentPlan.order(trees, plan, learned);
        const next = !order.offPlan.length && order.steps[0];

        summary.replaceChildren();
        const split = plan.map(t => talentPlan.spent(t)).join(" / ");
        element(summary, "strong", `${label} · ${split} · ${talentPlan.total(plan)} of ${talentPlan.POINTS} points`);
        if (learned) {
            const have = talentPlan.total(learned);
            const nextTalent = next && trees[next.tree].talents[next.index];
            const msg = order.offPlan.length
                ? `Respec needed: ${order.offPlan.map(o => `${trees[o.tree].talents[o.index].name} ${o.have}→${o.want}`).join(", ")}.`
                : nextTalent ? `You have ${have} points. Next talent: ${nextTalent.name} ${next.rank}/${nextTalent.max} (${trees[next.tree].name}).`
                : `You have ${have} points and every one of them matches the plan.`;
            element(summary, "p", msg, order.offPlan.length ? "callout warn" : "callout ok");
        } else if (row && ownClass === cls) {
            element(summary, "p", "Learned talents are not known yet. Log in with the addon and the tree fills in.", "muted");
        } else if (row && ownClass !== cls) {
            element(summary, "p", `Planning for ${data.classes[cls].name}. ${row.name} is a ${data.classes[ownClass]?.name ?? "different class"}, so their talents are not shown.`, "muted");
        }
        for (const p of problems) element(summary, "p", p, "callout warn");

        tabs.replaceChildren();
        const active = Number.isInteger(ui.talentTab) && ui.talentTab < trees.length ? ui.talentTab : (order.steps[0]?.tree ?? plan.map(t => talentPlan.spent(t)).reduce((b, v, i, a) => v > a[b] ? i : b, 0));
        trees.forEach((tree, i) => {
            const b = element(tabs, "button", `${tree.name} ${talentPlan.spent(plan[i])}`);
            b.type = "button";
            b.setAttribute("role", "tab");
            b.setAttribute("aria-selected", String(i === active));
            b.onclick = () => { ui.talentTab = i; persistUI(); draw(); };
        });

        board.replaceChildren();
        trees.forEach((tree, i) => {
            const box = element(board, "section", "", "tt-tree" + (i === active ? " active" : ""));
            box.setAttribute("aria-label", tree.name);
            const head = element(box, "header", "", "tt-head");
            element(head, "h3", tree.name);
            element(head, "span", learned ? `${talentPlan.spent(plan[i])} planned · ${talentPlan.spent(learned[i])} now` : `${talentPlan.spent(plan[i])} points`, "muted");
            const rows = Math.max(...tree.talents.map(t => t.row)) + 1;
            const grid = element(box, "div", "", "tt-grid");
            grid.style.gridTemplateRows = `repeat(${rows}, var(--tt-row))`;
            for (let r = 1; r < rows; r++) {
                const need = element(grid, "span", String(5 * r), "tt-need" + (talentPlan.spent(plan[i]) >= 5 * r ? " met" : ""));
                need.style.gridRow = String(r + 1);
                need.title = `Row ${r + 1} needs ${5 * r} points in ${tree.name}`;
            }
            tree.talents.forEach((t, j) => {
                if (t.pre == null) return;
                const p = tree.talents[t.pre];
                const arrow = element(grid, "span", "", "tt-arrow" + (p.row === t.row ? " side" + (p.col > t.col ? " left" : "") : "") + (plan[i][t.pre] === p.max ? " lit" : ""));
                arrow.setAttribute("aria-hidden", "true");
                if (p.row === t.row) {
                    arrow.style.gridRow = String(t.row + 1);
                    arrow.style.gridColumn = `${Math.min(p.col, t.col) + 1} / ${Math.max(p.col, t.col) + 2}`;
                } else {
                    arrow.style.gridRow = `${p.row + 1} / ${t.row + 1}`;
                    arrow.style.gridColumn = String(t.col + 1);
                }
            });
            tree.talents.forEach((t, j) => {
                const r = plan[i][j], have = learned ? learned[i][j] : null;
                const open = r > 0 || talentPlan.canBuy(trees, plan, i, j);
                const state = r === t.max ? "max" : r > 0 ? "some" : open ? "open" : "locked";
                const isNext = next && next.tree === i && next.index === j;
                const isSel = selected && selected.tree === i && selected.index === j;
                const cell = element(grid, "button", "", `tt-cell ${state}` + (isNext ? " next" : "") + (isSel ? " selected" : "")
                    + (have != null && have > r ? " over" : ""));
                cell.type = "button";
                cell.style.gridRow = String(t.row + 1);
                cell.style.gridColumn = String(t.col + 1);
                cell.title = t.name;
                cell.setAttribute("aria-label", `${t.name}, ${r} of ${t.max}` + (have != null ? `, you have ${have}` : "") + (isNext ? ", next talent" : ""));
                element(cell, "span", talentSoftHyphens(t.name), "tt-name");
                element(cell, "span", `${r}/${t.max}`, "tt-rank");
                if (have != null && have !== r) element(cell, "span", `now ${have}`, "tt-have");
                if (isNext) element(cell, "span", "Next", "tt-flag");
                cell.onclick = () => {
                    selected = {cls, tree: i, index: j}; ui.talentSelected = selected; persistUI();
                    if (editing) change(i, j, +1); else draw();
                };
                cell.oncontextmenu = event => { if (!editing) return; event.preventDefault(); change(i, j, -1); };
            });
        });

        drawDetail();
        drawSend();
        drawOrder(order);
    }

    function drawDetail() {
        detail.replaceChildren();
        const bar = element(detail, "div", "", "tt-detail-bar");
        const edit = element(bar, "button", editing ? "Editing: click adds, right-click removes" : "Edit by clicking the tree");
        edit.type = "button";
        edit.setAttribute("aria-pressed", String(editing));
        edit.onclick = () => { editing = !editing; ui.talentEditing = editing; persistUI(); draw(); };
        if (!selected) { element(detail, "p", "Choose a talent to see its ranks and requirements.", "muted"); return; }
        const tree = trees[selected.tree], t = tree?.talents[selected.index];
        if (!t) { element(detail, "p", "Choose a talent.", "muted"); return; }
        const r = plan[selected.tree][selected.index];
        element(detail, "h3", t.name);
        const facts = [`${tree.name} · row ${t.row + 1}`, `Plan ${r}/${t.max}`];
        if (learned) facts.push(`You have ${learned[selected.tree][selected.index]}/${t.max}`);
        element(detail, "p", facts.join(" · "));
        const needs = [];
        if (t.row) needs.push(`${5 * t.row} points in ${tree.name}`);
        if (t.pre != null) needs.push(`${tree.talents[t.pre].name} ${tree.talents[t.pre].max}/${tree.talents[t.pre].max}`);
        if (needs.length) element(detail, "p", "Needs " + needs.join(" and "), "muted");
        const research = cls === "DRUID" ? workingAssets.get("talents")?.find(x => x.spell_id === t.spellId) : null;
        const tooltip = String(research?.game_tooltip ?? "").replace(/\$[^\s,.]+/g, "[rank-scaled]");
        if (tooltip) element(detail, "p", tooltip);
        if (t.spellId) { const a = element(detail, "a", "Open on Wowhead"); a.href = `https://www.wowhead.com/forever/spell=${t.spellId}`; a.target = "_blank"; a.rel = "noopener"; }
        const steps = element(detail, "div", "", "tt-steps");
        const minus = action(steps, "−1", () => change(selected.tree, selected.index, -1));
        const plus = action(steps, "+1", () => change(selected.tree, selected.index, +1));
        const max = action(steps, "Max", () => {
            let next = plan.map(x => x.slice());
            while (next[selected.tree][selected.index] < t.max && talentPlan.canBuy(trees, next, selected.tree, selected.index)) next[selected.tree][selected.index]++;
            setPlan(next, label === "My talents" ? "Edited plan" : label);
        });
        minus.disabled = !talentPlan.canRefund(trees, plan, selected.tree, selected.index);
        plus.disabled = max.disabled = !talentPlan.canBuy(trees, plan, selected.tree, selected.index);
        minus.setAttribute("aria-label", "Remove a point from " + t.name);
        plus.setAttribute("aria-label", "Add a point to " + t.name);
    }

    const gameCheck = () => row && current()?.id === row.id ? current().talentWindow : null;
    let nextReceiptCheck = 0, checksLeft = 4, waitingFor;
    function drawSend() {
        delete send.dataset.waiting;
        send.replaceChildren();
        element(send, "h3", "Send to the game");
        const packet = talentAddonPacket(cls, trees, plan, label);
        const saved = store.get();
        const plans = typeof anywhere !== "undefined" && anywhere.gamePlans ? anywhere.gamePlans() : null;
        const forThis = Boolean(row) && ownClass === cls;
        // Only a plan in the character's shared profile reaches the PC; a draft kept on this device
        // (made before the first sync) does not, until it is saved to the profile.
        const profilePlan = row ? state.profiles[identity(row)]?.talentPlans?.[cls] : null;
        const isSaved = Boolean(profilePlan) && profilePlan.talents === talentPlan.encode(plan);
        const draftOnly = Boolean(row) && !isSaved && Boolean(saved) && saved.talents === talentPlan.encode(plan);
        // Only a plan the PC has received counts as sent: offline or still queued, the page says so.
        const online = typeof anywhere === "undefined" || !anywhere.online || anywhere.online();
        const queued = Boolean(row) && typeof anywhere !== "undefined" && (anywhere.pending?.() ?? [])
            .some(q => q.op?.kind === "profile" && q.op?.key === identity(row));
        const auto = Boolean(row) && plans?.status === "ready" && online && !queued;
        const seen = gameCheck();
        const inUse = isSaved && seen?.status === "ok" && Number.isInteger(seen.planAt) && seen.planAt >= profilePlan.savedAt && seen.plan === profilePlan.talents;
        const written = isSaved && plans?.receipts?.some(r => Array.isArray(r) && r[0] === row.id &&
            r[1] === cls && r[2] === (profilePlan.talents.replace(/-/g, "") ? profilePlan.talents : "") && r[3] === profilePlan.savedAt);
        if (auto && draftOnly && forThis) {
            element(send, "p", `This plan is kept on this device only. Save it for ${row.name} to send it to the game.`, "callout warn");
            action(send, `Save for ${row.name}`, () => { persist(); draw(); });
        } else if (row && plans?.status === "ready" && isSaved && forThis && !auto) {
            element(send, "p", online ? "Saving to the PC. The plan goes to the game as soon as the PC has it."
                : "Saved on this device. It goes to the game when this device reaches the PC again, or copy it by hand below.", "callout warn");
        } else if (auto && !isSaved) {
            element(send, "p", "Edit the tree or load a build: the plan is saved and goes to the game by itself.", "muted");
        } else if (auto && !forThis) {
            element(send, "p", `This is a ${data.classes[cls].name} plan. Choose your ${data.classes[cls].name} character at the top so the plan goes to them.`, "callout warn");
        } else if (auto && inUse) {
            element(send, "p", `In use in game: ${row.name} has this plan.`, "callout ok");
        } else if (auto && written) {
            element(send, "p", `Ready for ${row.name}. In WoW press Sync in the FCC window or type /reload out of combat.`, "callout");
        } else if (auto && plans.receipts) {
            const key = profilePlan.savedAt + "/" + profilePlan.talents;
            if (waitingFor !== key) { waitingFor = key; checksLeft = 4; }
            send.dataset.waiting = "true";
            element(send, "p", `Waiting for the PC to write ${row.name}’s plan. Keep FCC open.`, "callout");
        } else if (auto) {
            element(send, "p", "Update FCC on the PC to confirm delivery, or copy the plan by hand below.", "callout warn");
        } else if (plans?.status === "error") {
            element(send, "p", "The PC could not write the addon file. Check folder permissions or copy by hand below.", "callout warn");
        } else if (plans?.status === "addon-update") {
            element(send, "p", "The addon in WoW is older than the app and cannot take plans yet. Close WoW completely: the update installs, and the plan goes to the game at the next login. Until then, copy it by hand below.", "callout warn");
        } else if (plans?.status === "no-addon") {
            element(send, "p", "The PC app did not find the FCC addon in the WoW folder, so copy the plan by hand below.", "callout warn");
        }
        const check = forThis ? seen : null;
        const freshDiagnostic = check && check.status !== "ok" && check.seenAt >= profilePlan?.savedAt;
        if (forThis && isSaved && !inUse && !freshDiagnostic) {
            element(send, "p", "No game confirmation for this save yet. Open the talent window after loading the plan.", "fine-print");
        } else if (check) {
            const line = talentWindowCheck(check);
            element(send, "p", line.text, line.ok ? "fine-print" : "callout warn");
        } else if (forThis) {
            element(send, "p", "Not seen in the game's talent window yet. Open it in game after a Sync: the next pick glows gold, the next ones get numbers and a panel beside the window lists the order.", "fine-print");
        }
        const more = element(send, "details", "", "tt-manual");
        more.open = !auto;
        element(more, "summary", "Copy by hand");
        const buttons = element(more, "div", "", "tt-send-buttons");
        const copy = simCopy(buttons, "Copy for the addon", packet);
        if (!auto) copy.className = "primary";
        simCopy(buttons, "Copy talent string", talentPlan.encode(plan));
        element(more, "p", "In game, open FCC, then Talents, then Import a build. Paste with Ctrl+V and press Import.", "fine-print");
        const text = element(more, "textarea");
        text.readOnly = true; text.rows = 3; text.value = packet;
    }

    function drawOrder(order) {
        orderBox.replaceChildren();
        const groups = talentPlan.groups(trees, order);
        element(orderBox, "summary", learned ? `Pick order from your talents now (${groups.length} ${groups.length === 1 ? "step" : "steps"})` : `Pick order from an empty tree (${groups.length} ${groups.length === 1 ? "step" : "steps"})`);
        if (!groups.length) { element(orderBox, "p", learned ? "Nothing left to pick." : "The plan is empty.", "muted"); return; }
        const list = element(orderBox, "ol", "", "tt-order-list");
        for (const g of groups) {
            const li = element(list, "li");
            element(li, "span", g.firstPoint === g.lastPoint ? `Point ${g.firstPoint}` : `Points ${g.firstPoint}–${g.lastPoint}`, "tt-point");
            element(li, "strong", `${g.name} ${g.from}→${g.to}/${g.max}`);
            element(li, "span", `level ${g.firstPoint + 9}`, "muted");
            element(li, "span", trees[g.tree].name, "muted");
        }
        if (order.blocked) element(orderBox, "p", order.offPlan.length ? "Some points sit where the plan has none, so the rest cannot be placed without a respec." : "The plan breaks a tree rule, so the order stops early.", "callout warn");
        element(orderBox, "p", "The tree with the most planned points goes first. Inside it a started talent is finished first, then the deepest talent you can take. The first point comes at level 10.", "fine-print");
    }

    draw();
    // Background syncs change what "Send to the game" can promise (online, queued save, PC delivery)
    // without redrawing this page; refresh only that section, so an edit in progress is kept.
    const sendState = () => {
        const a = typeof anywhere !== "undefined" ? anywhere : null;
        const p = row ? state.profiles[identity(row)]?.talentPlans?.[cls] : null;
        return JSON.stringify([a?.online?.(), (a?.pending?.() ?? []).length, a?.gamePlans?.(), gameCheck(), p?.talents, p?.savedAt]);
    };
    let lastSend = sendState();
    const watchSend = setInterval(() => {
        if (!send.isConnected) { clearInterval(watchSend); return; }
        const now = sendState();
        if (now !== lastSend) { lastSend = now; drawSend(); }
        if (checksLeft > 0 && send.dataset.waiting && !document.hidden && Date.now() >= nextReceiptCheck) {
            checksLeft--;
            nextReceiptCheck = Date.now() + 3000;
            pollNow();
        }
    }, 1000);
    for (const [id, g] of researched) {
        const box = element(view, "details"), want = talentPlan.decode(trees, g.talents);
        element(box, "summary", `Research: ${g.label}, level by level`);
        for (const s of talentPlan.groups(trees, talentPlan.order(trees, want))) element(box, "p", `Level ${s.firstPoint + 9}${s.lastPoint > s.firstPoint ? "–" + (s.lastPoint + 9) : ""} · ${s.name} ${s.to}/${s.max}`);
        element(box, "p", "The level 60 build in the order FCC would pick it. Leveling speed was not measured.", "fine-print");
        const use = element(box, "button", "Use as my plan", "secondary"); use.type = "button";
        use.onclick = () => { setPlan(want.map(t => t.slice()), g.label + " research build"); view.scrollIntoView?.({block: "start"}); };
        if (workingAssets.get("builds")?.builds?.[id]) linkTo(box, "Research for this build", "research").onclick = () => { ui.researchBuild = id; ui.researchFor = row ? identity(row) : ""; persistUI(); };
    }
    if (cls === "DRUID" && paths?.paths) {
        for (const [key, title] of [["mixed", "Research: Feral hybrid leveling"]]) {
            const box = element(view, "details"); element(box, "summary", title);
            for (const t of paths.paths[key] ?? []) element(box, "p", `Level ${t.character_level} · ${t.name} · rank ${t.rank}`);
        }
    }
}
