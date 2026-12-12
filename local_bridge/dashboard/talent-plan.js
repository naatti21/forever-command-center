"use strict";
// Talent builds for every class: decode/encode talent strings, legality, and the order to
// pick the remaining points from the talents a character has now.
// The addon's TalentPlan.lua implements the same pick order; tests/test_talent_plan.cjs and
// tests/talent_plan_spec.lua check both against the same cases.

const talentPlan = (() => {
    const POINTS = 51;
    const PER_ROW = 5;

    // trees: talent-trees.json classes[CLASS].trees
    function empty(trees) { return trees.map(tree => tree.talents.map(() => 0)); }

    function decode(trees, text) {
        const parts = String(text ?? "").trim().split("-");
        if (parts.length > trees.length || !/^[0-5]*(-[0-5]*){0,2}$/.test(String(text ?? "").trim())) return null;
        const ranks = empty(trees);
        for (let i = 0; i < trees.length; i++) {
            const part = parts[i] || "";
            if (part.length > trees[i].talents.length) return null;
            for (let j = 0; j < part.length; j++) {
                const r = Number(part[j]);
                if (r > trees[i].talents[j].max) return null;
                ranks[i][j] = r;
            }
        }
        return ranks;
    }

    // "050022--055" style with every tree's segment, as the addon and WoWSims expect; an empty plan is "".
    function encode(ranks) {
        const text = ranks.map(tree => tree.join("").replace(/0+$/, "")).join("-");
        return /^-*$/.test(text) ? "" : text;
    }

    const spent = tree => tree.reduce((a, b) => a + b, 0);
    const total = ranks => ranks.reduce((a, t) => a + spent(t), 0);

    // The game's rule when buying a rank: enough points in this tree and the prerequisite maxed.
    function canBuy(trees, ranks, i, j) {
        const t = trees[i].talents[j];
        if (ranks[i][j] >= t.max || total(ranks) >= POINTS) return false;
        if (spent(ranks[i]) < PER_ROW * t.row) return false;
        return t.pre == null || ranks[i][t.pre] === trees[i].talents[t.pre].max;
    }

    // Points in rows above a talent's row, which is what keeps it legal after a refund.
    function lowerRows(trees, ranks, i, row) {
        return trees[i].talents.reduce((n, t, j) => n + (t.row < row ? ranks[i][j] : 0), 0);
    }

    function problems(trees, ranks) {
        const out = [];
        if (total(ranks) > POINTS) out.push(`${total(ranks)} points is more than ${POINTS}.`);
        trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
            if (!ranks[i][j]) return;
            if (lowerRows(trees, ranks, i, t.row) < PER_ROW * t.row)
                out.push(`${t.name} needs ${PER_ROW * t.row} points in ${tree.name} above it.`);
            if (t.pre != null && ranks[i][t.pre] !== tree.talents[t.pre].max)
                out.push(`${t.name} needs ${tree.talents[t.pre].name} at ${tree.talents[t.pre].max}/${tree.talents[t.pre].max}.`);
        }));
        return out;
    }

    function canRefund(trees, ranks, i, j) {
        if (!ranks[i][j]) return false;
        const next = ranks.map(t => t.slice());
        next[i][j] -= 1;
        return problems(trees, next).length === 0;
    }

    // Learned ranks from a game snapshot ({spellID, rank, name}), matched by spell id, then name.
    function fromLearned(trees, rows) {
        const ranks = empty(trees);
        let matched = 0;
        for (const row of rows || []) {
            trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
                if ((t.spellId && t.spellId === row.spellID) || (!t.spellId && t.name === row.name)) {
                    ranks[i][j] = Math.max(ranks[i][j], Math.min(t.max, row.rank));
                    matched++;
                }
            }));
        }
        return {ranks, matched};
    }

    // Order of single-rank picks from `have` to `want`. The tree with the most planned points goes first;
    // inside a tree, a started talent is finished first, then the deepest talent that can be bought now,
    // then left to right. Points the plan does not want stay where they are and are listed as offPlan.
    function order(trees, want, have) {
        const state = (have || empty(trees)).map(t => t.slice());
        const offPlan = [];
        trees.forEach((tree, i) => tree.talents.forEach((t, j) => {
            if (state[i][j] > want[i][j]) offPlan.push({tree: i, index: j, have: state[i][j], want: want[i][j]});
        }));
        const treeOrder = trees.map((_, i) => i).sort((a, b) => spent(want[b]) - spent(want[a]) || a - b);
        const steps = [];
        for (let guard = 0; guard < 200; guard++) {
            let pick = null;
            for (const i of treeOrder) {
                trees[i].talents.forEach((t, j) => {
                    if (state[i][j] >= want[i][j] || !canBuy(trees, state, i, j)) return;
                    const started = state[i][j] > 0;
                    const better = !pick || (started && !pick.started)
                        || (started === pick.started && (t.row > pick.row || (t.row === pick.row && t.col < pick.col)));
                    if (better) pick = {tree: i, index: j, row: t.row, col: t.col, started};
                });
                if (pick) break;
            }
            if (!pick) break;
            state[pick.tree][pick.index] += 1;
            steps.push({tree: pick.tree, index: pick.index, rank: state[pick.tree][pick.index]});
        }
        const missing = trees.reduce((n, tree, i) => n + tree.talents.reduce((m, _, j) => m + Math.max(0, want[i][j] - state[i][j]), 0), 0);
        return {steps, offPlan, blocked: missing > 0, start: total(have || empty(trees))};
    }

    // Consecutive picks of one talent shown as one line: "Points 11-13 · Furor 1→3".
    function groups(trees, plan) {
        const out = [];
        plan.steps.forEach((s, k) => {
            const point = plan.start + k + 1, last = out.at(-1);
            if (last && last.tree === s.tree && last.index === s.index) { last.to = s.rank; last.lastPoint = point; }
            else out.push({tree: s.tree, index: s.index, name: trees[s.tree].talents[s.index].name, max: trees[s.tree].talents[s.index].max,
                from: s.rank - 1, to: s.rank, firstPoint: point, lastPoint: point});
        });
        return out;
    }

    return {POINTS, empty, decode, encode, spent, total, canBuy, canRefund, problems, fromLearned, order, groups};
})();

if (typeof module !== "undefined") module.exports = talentPlan;
