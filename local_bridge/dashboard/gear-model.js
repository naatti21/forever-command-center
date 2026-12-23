"use strict";
// Gear rules for every class: which build a character plays, what it can wear and what an item is worth to it.
// Pure functions, shared by the desktop and phone pages. The addon has the same rules in GearRules.lua;
// tests/fixtures/gear-rules.txt keeps the two in step.
(function (root, factory) {
    const api = factory();
    if (typeof module === "object" && module.exports) module.exports = api;
    else root.gearModel = api;
})(typeof self !== "undefined" ? self : this, function () {
    const CLASS_IDS = {WARRIOR:1, PALADIN:2, HUNTER:3, ROGUE:4, PRIEST:5, SHAMAN:7, MAGE:8, WARLOCK:9, DRUID:11};
    const DAGGER = 2, FIST = 3, HELD = 5, POLEARM = 6, SHIELD = 7, STAFF = 8, SWORD = 9, AXE = 1, MACE = 4;
    // Weapon types per class, as in WoWSims Forever (from the game's own class data): one-handers, then two-handers.
    const WEAPONS = {
        WARRIOR: [[AXE, DAGGER, FIST, MACE, SWORD, HELD, SHIELD], [AXE, MACE, POLEARM, STAFF, SWORD]],
        PALADIN: [[AXE, MACE, SWORD, HELD, SHIELD], [AXE, MACE, POLEARM, SWORD]],
        HUNTER: [[AXE, DAGGER, FIST, SWORD], [AXE, POLEARM, STAFF, SWORD]],
        ROGUE: [[AXE, DAGGER, FIST, MACE, SWORD, HELD], []],
        PRIEST: [[DAGGER, MACE, HELD], [STAFF]],
        SHAMAN: [[AXE, DAGGER, FIST, MACE, HELD, SHIELD], [AXE, MACE, STAFF]],
        MAGE: [[DAGGER, SWORD, HELD], [STAFF]],
        WARLOCK: [[DAGGER, SWORD, HELD], [STAFF]],
        DRUID: [[DAGGER, FIST, MACE, HELD], [MACE, POLEARM, STAFF]],
    };
    // 1 bow, 2 crossbow, 3 gun, 4 thrown, 5 wand, 6 idol, 7 libram, 8 totem
    const RANGED = {WARRIOR:[1,2,3,4], PALADIN:[7], HUNTER:[1,2,3], ROGUE:[1,2,3,4], PRIEST:[5], SHAMAN:[8], MAGE:[5], WARLOCK:[5], DRUID:[6]};
    const DUAL_WIELD_LEVEL = {ROGUE:10, WARRIOR:20, HUNTER:20};
    const TYPE_SLOTS = {1:[1],2:[2],3:[3],4:[15],5:[5],6:[9],7:[10],8:[6],9:[7],10:[8],11:[11,12],12:[13,14],13:[16],14:[18]};
    // Weapon DPS shares the weights' index space, after the game's stats.
    const WEAPON_DPS = {16:40, 17:41, 18:42};
    const MAIN_HAND = 1, ONE_HAND = 2, OFF_HAND = 3, TWO_HAND = 4;

    function maxArmorType(classFile, level) {
        if (["MAGE","PRIEST","WARLOCK"].includes(classFile)) return 1;
        if (["ROGUE","DRUID"].includes(classFile)) return 2;
        if (["HUNTER","SHAMAN"].includes(classFile)) return level >= 40 ? 3 : 2;
        if (["WARRIOR","PALADIN"].includes(classFile)) return level >= 40 ? 4 : 3;
        return null;
    }
    // Alliance 1, Horde 2; anything else (or an unknown faction) fits.
    function sameFaction(raw, row) {
        const side = {Alliance:1, Horde:2}[row?.faction];
        return !raw.faction || !side || raw.faction === side;
    }
    function canWear(raw, row) {
        const cls = row?.classFile, level = row?.level ?? 60;
        if (!raw || !CLASS_IDS[cls] || !sameFaction(raw, row)) return false;
        if (raw.classAllowlist?.length && !raw.classAllowlist.includes(CLASS_IDS[cls])) return false;
        if (raw.type === 13) return WEAPONS[cls][raw.handType === TWO_HAND ? 1 : 0].includes(raw.weaponType);
        if (raw.type === 14) return RANGED[cls].includes(raw.rangedWeaponType);
        return !(raw.armorType && raw.type !== 4) || raw.armorType <= maxArmorType(cls, level);
    }
    // Slots an item goes in for this character. Off-hand weapons need dual wield.
    function slotsFor(raw, row) {
        if (raw?.type !== 13) return TYPE_SLOTS[raw?.type] ?? [];
        const held = raw.weaponType === HELD || raw.weaponType === SHIELD;
        if (held) return [17];
        const dual = (row?.level ?? 60) >= (DUAL_WIELD_LEVEL[row?.classFile] ?? 99);
        if (raw.handType === OFF_HAND) return dual ? [17] : [];
        return raw.handType === ONE_HAND && dual ? [16, 17] : [16];
    }
    // Does the item suit how the build is played? Arms wants a two-hander, Mutilate daggers, a tank a shield.
    function suitsBuild(raw, slot, guide) {
        if (raw.type !== 13 || !guide) return true;
        const hands = guide.hands ?? "any", held = raw.weaponType === HELD || raw.weaponType === SHIELD;
        if (hands === "2h") return raw.handType === TWO_HAND;
        if (hands === "any") return true;
        if (raw.handType === TWO_HAND) return false;
        if (hands === "dual") return !held && (!guide.types || guide.types.includes(raw.weaponType));
        return slot === 17 ? (guide.shield ? raw.weaponType === SHIELD : held) : !held;
    }

    // ---- Which build is this character? ------------------------------------
    // Order: chosen by hand, then spent talents, then the saved talent plan, then the class default.
    function treePoints(row, trees) {
        const points = [0, 0, 0], where = new Map();
        (trees?.classes?.[row?.classFile]?.trees ?? []).forEach((tree, i) => tree.talents.forEach(t => where.set(t.spellId, i)));
        for (const t of Array.isArray(row?.talents) ? row.talents : []) {
            const tree = where.get(t.spellID);
            if (tree !== undefined) points[tree] += t.rank ?? 0;
        }
        return points;
    }
    const digits = text => String(text ?? "").split("-").map(part => [...part].reduce((sum, d) => sum + (Number(d) || 0), 0));
    function pickTree(points) {
        const top = Math.max(0, ...points);
        return top > 0 ? points.indexOf(top) : -1;
    }
    function guideFor(row, profile, data, trees) {
        const cls = row?.classFile;
        const own = Object.entries(data?.guides ?? {}).filter(([, g]) => g.class === cls);
        if (!own.length) return null;
        const make = (id, source, points) => ({...data.guides[id], id, source, points});
        const chosen = profile?.guide;
        if (chosen && data.guides[chosen]?.class === cls) return make(chosen, "chosen");
        const inTree = tree => {
            const ids = own.filter(([, g]) => g.tree === tree).map(([id]) => id);
            // Cat and Bear share a tree: the Druid's research role decides.
            return ids.find(id => id === profile?.role) ?? ids[0];
        };
        const spent = treePoints(row, trees), tree = pickTree(spent);
        if (tree >= 0) return make(inTree(tree), "talents", spent[tree]);
        const planned = digits(profile?.talentPlans?.[cls]?.talents), planTree = pickTree(planned);
        if (planTree >= 0 && planTree < 3) return make(inTree(planTree), "plan", planned[planTree]);
        const fallback = data.defaults?.[cls];
        return make(cls === "DRUID" ? inTree(1) : data.guides[fallback] ? fallback : own[0][0], "default");
    }

    // ---- Item worth ----------------------------------------------------------
    function statsOf(raw, slot, {suffix, enchant} = {}) {
        const v = raw?.scalingOptions?.["0"], out = {};
        const add = stats => { for (const [k, n] of Object.entries(stats ?? {})) out[k] = (out[k] ?? 0) + n; };
        add(v?.stats);
        const budget = v?.randPropPoints ?? 0;
        if (suffix && budget) for (const [k, n] of Object.entries(suffix)) out[k] = (out[k] ?? 0) + Math.round(n * budget / 10000);
        add(enchant);
        if (WEAPON_DPS[slot] && raw?.dps) out[WEAPON_DPS[slot]] = raw.dps;
        return out;
    }
    function score(stats, weights) {
        let total = 0;
        for (const [k, n] of Object.entries(stats)) total += (weights?.w?.[k] ?? 0) * n;
        return total;
    }

    // Can the item not join these? unique: 0 any number, 1 one of this item, else category * 10 + how many of that category
    // (the four Everlook trinkets count as one, for example). others = raw items in the slots that stay.
    const limitOf = raw => raw?.limitCategory ? raw.limitCategory * 10 + (raw.limitQuantity ?? 1) : Number(raw?.unique ?? 0);
    function limitReached(raw, others) {
        const limit = limitOf(raw);
        if (!limit) return false;
        return others.some(o => o?.id === raw.id) || limit > 1 && others.filter(o => limitOf(o) === limit).length >= limit % 10;
    }

    // ---- Catalogue -----------------------------------------------------------
    // Rows of gear-catalog.json as the pages' item records: {raw, card}.
    const SLOT_NAMES = {1:"Head",2:"Neck",3:"Shoulder",4:"Back",5:"Chest",6:"Wrist",7:"Hands",8:"Waist",9:"Legs",10:"Feet",11:"Finger",12:"Trinket",13:"Weapon",14:"Ranged"};
    function unpack(catalog) {
        const out = new Map();
        if (!Array.isArray(catalog?.rows)) return out;
        const at = Object.fromEntries(catalog.fields.map((name, i) => [name, i]));
        for (const r of catalog.rows) {
            const get = name => r[at[name]];
            const routes = get("sources").map(([kind, place, detail]) => {
                const category = catalog.kinds[kind], zone = catalog.strings[place], name = catalog.strings[detail];
                const route = {category, kind: category === "dungeon" || category === "raid" ? "drop" : category};
                if (category === "crafted") route.professionName = zone;
                else if (category === "reputation") route.faction = zone;
                else if (zone) route.zone = zone;
                if (name) route[category === "quest" ? "name" : "npc"] = name;
                return route;
            });
            const raidOnly = routes.every(x => x.category === "raid"), level = get("level");
            const raw = {id: get("id"), name: get("name"), icon: get("icon"), type: get("type"), armorType: get("armor"),
                weaponType: get("weapon"), handType: get("hand"), rangedWeaponType: get("ranged"), quality: get("quality"),
                reqLvl: level, estimatedLevel: Boolean(get("estimated")), classAllowlist: get("classes"), faction: get("faction"),
                unique: get("unique"), phase: get("phase"), dps: get("dps"), randomSuffix: get("budget") > 0,
                scalingOptions: {"0": {stats: get("stats"), randPropPoints: get("budget"), ilvl: get("ilvl")}}};
            out.set(raw.id, {raw, card: {id: raw.id, name: raw.name, icon: raw.icon, quality: raw.quality, reqLvl: level,
                estimatedLevel: raw.estimatedLevel, slot: SLOT_NAMES[raw.type], unique: raw.unique > 0, routes, uses: {}, ranking: [],
                alternatives: [], catalog: true, phase: raw.phase, horizon: raidOnly ? "raid" : level >= 55 ? "pre-raid" : "leveling",
                source: "https://www.wowhead.com/forever/item=" + raw.id}});
        }
        return out;
    }
    return {CLASS_IDS, WEAPON_DPS, WEAPONS, RANGED, MAIN_HAND, maxArmorType, sameFaction, canWear, slotsFor, suitsBuild, treePoints, guideFor,
        statsOf, score, limitReached, unpack};
});
