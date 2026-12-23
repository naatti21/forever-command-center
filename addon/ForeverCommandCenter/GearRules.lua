-- Gear rules for every class: which build a character plays, what it can wear and what an item is worth to it.
-- The app has the same rules in gear-model.js; tests/fixtures/gear-rules.txt keeps the two in step.
-- Item data is FCCGearCatalog from the Research Pack, one string per item. Only the rows this character can ever wear
-- are split into tables, and only when a view first asks for them.
local _, ns = ...
local gear = {}
ns.gear = gear
local AXE, DAGGER, FIST, MACE, HELD, POLEARM, SHIELD, STAFF, SWORD = 1, 2, 3, 4, 5, 6, 7, 8, 9
local function set(...)
    local out = {}
    for _, v in ipairs({...}) do out[v] = true end
    return out
end
-- Weapon types per class: one-handers, then two-handers.
local WEAPONS = {
    WARRIOR={set(AXE, DAGGER, FIST, MACE, SWORD, HELD, SHIELD), set(AXE, MACE, POLEARM, STAFF, SWORD)},
    PALADIN={set(AXE, MACE, SWORD, HELD, SHIELD), set(AXE, MACE, POLEARM, SWORD)},
    HUNTER={set(AXE, DAGGER, FIST, SWORD), set(AXE, POLEARM, STAFF, SWORD)},
    ROGUE={set(AXE, DAGGER, FIST, MACE, SWORD, HELD), set()},
    PRIEST={set(DAGGER, MACE, HELD), set(STAFF)},
    SHAMAN={set(AXE, DAGGER, FIST, MACE, HELD, SHIELD), set(AXE, MACE, STAFF)},
    MAGE={set(DAGGER, SWORD, HELD), set(STAFF)},
    WARLOCK={set(DAGGER, SWORD, HELD), set(STAFF)},
    DRUID={set(DAGGER, FIST, MACE, HELD), set(MACE, POLEARM, STAFF)},
}
-- 1 bow, 2 crossbow, 3 gun, 4 thrown, 5 wand, 6 idol, 7 libram, 8 totem
local RANGED = {WARRIOR=set(1, 2, 3, 4), PALADIN=set(7), HUNTER=set(1, 2, 3), ROGUE=set(1, 2, 3, 4), PRIEST=set(5), SHAMAN=set(8),
    MAGE=set(5), WARLOCK=set(5), DRUID=set(6)}
local DUAL_WIELD_LEVEL = {ROGUE=10, WARRIOR=20, HUNTER=20}
local TYPE_SLOTS = {{1}, {2}, {3}, {15}, {5}, {9}, {10}, {6}, {7}, {8}, {11, 12}, {13, 14}, {16}, {18}}
local SLOT_NAMES = {"Head", "Neck", "Shoulders", "Back", "Chest", "Wrists", "Hands", "Waist", "Legs", "Feet", "Finger", "Trinket", "Weapon", "Ranged"}
local ONE_HAND, OFF_HAND, TWO_HAND = 2, 3, 4
-- Weapon damage shares the weights' index space, after the game's stats.
gear.WEAPON_DPS = {[16]=40, [17]=41, [18]=42}

function gear.maxArmor(class, level)
    if class == "MAGE" or class == "PRIEST" or class == "WARLOCK" then return 1 end
    if class == "ROGUE" or class == "DRUID" then return 2 end
    if class == "HUNTER" or class == "SHAMAN" then return level >= 40 and 3 or 2 end
    return level >= 40 and 4 or 3
end
-- who = {class, level, faction}
function gear.canWear(item, who)
    local class, level = who.class, who.level or 60
    if not WEAPONS[class or ""] then return false end
    local side = ({Alliance=1, Horde=2})[who.faction or ""]
    if item.faction ~= 0 and side and item.faction ~= side then return false end
    if item.classes ~= "" and not ("," .. item.classes .. ","):find("," .. class .. ",", 1, true) then return false end
    if item.type == 13 then return WEAPONS[class][item.hand == TWO_HAND and 2 or 1][item.weapon] or false end
    if item.type == 14 then return RANGED[class][item.ranged] or false end
    return item.type == 4 or item.armor <= gear.maxArmor(class, level)
end
-- Slots an item goes in for this character. Off-hand weapons need dual wield.
function gear.slotsFor(item, who)
    if item.type ~= 13 then return TYPE_SLOTS[item.type] or {} end
    if item.weapon == HELD or item.weapon == SHIELD then return {17} end
    local dual = (who.level or 60) >= (DUAL_WIELD_LEVEL[who.class] or 99)
    if item.hand == OFF_HAND then return dual and {17} or {} end
    return item.hand == ONE_HAND and dual and {16, 17} or {16}
end
-- Does the item suit how the build is played? Arms wants a two-hander, Mutilate daggers, a tank a shield.
function gear.suitsBuild(item, slot, guide)
    if item.type ~= 13 or not guide then return true end
    local hands, held = guide.hands or "any", item.weapon == HELD or item.weapon == SHIELD
    if hands == "2h" then return item.hand == TWO_HAND end
    if hands == "any" then return true end
    if item.hand == TWO_HAND then return false end
    if hands == "dual" then
        if held then return false end
        if not guide.types then return true end
        for _, kind in ipairs(guide.types) do if kind == item.weapon then return true end end
        return false
    end
    if slot ~= 17 then return not held end
    if guide.shield then return item.weapon == SHIELD end
    return held
end

-- ---- Which build is this character? ----------------------------------------
-- Order: chosen by hand, then spent talents, then the talent plan, then the class default.
local function topTree(points)
    local best, at = 0, nil
    for i = 1, 3 do if (points and points[i] or 0) > best then best, at = points[i], i end end
    return at, best
end
-- Points per tree from a talent string like "0502-512-".
function gear.planPoints(text)
    local out, i = {0, 0, 0}, 1
    for part in (tostring(text or "") .. "-"):gmatch("([^-]*)-") do
        if i <= 3 then for digit in part:gmatch("%d") do out[i] = out[i] + tonumber(digit) end end
        i = i + 1
    end
    return out
end
-- who = {class, chosen, role, spent={points per tree}, planned={points per tree}}
-- Returns the guide id, where it comes from ("chosen", "talents", "plan", "default") and the points behind it.
function gear.guideFor(who)
    local guides = ns.specGuides or {}
    if who.chosen and guides[who.chosen] and guides[who.chosen].class == who.class then return who.chosen, "chosen" end
    local function inTree(tree)
        local first
        for id, g in pairs(guides) do
            if g.class == who.class and g.tree == tree - 1 then
                -- Cat and Bear share a tree: the Druid's role decides.
                if id == who.role then return id end
                if not first or id == "cat" then first = id end
            end
        end
        return first
    end
    local tree, points = topTree(who.spent)
    if tree and inTree(tree) then return inTree(tree), "talents", points end
    tree, points = topTree(who.planned)
    if tree and inTree(tree) then return inTree(tree), "plan", points end
    if who.class == "DRUID" then return inTree(2), "default" end
    return (ns.specGuideDefaults or {})[who.class], "default"
end
-- Every build of a class, in talent tree order.
function gear.guides(class)
    local out = {}
    for id, g in pairs(ns.specGuides or {}) do if g.class == class then out[#out + 1] = id end end
    table.sort(out, function(a, b)
        local x, y = ns.specGuides[a].tree, ns.specGuides[b].tree
        if x ~= y then return x < y end
        return a > b
    end)
    return out
end

-- ---- Items -----------------------------------------------------------------
local ROW = "^(%d+)~([^~]*)~(%d+)~(%d+)~(%d+)~(%d+)~(%d+)~(%d+)~(%d+)~(%d+)~([%d%.]+)~([^~]*)~(%d+)~(%d+)~(%d+)~([^~]*)~(.*)$"
local KINDS = {"dungeon", "raid", "quest", "crafted", "drop", "soldBy", "reputation", "pvp"}
local KIND_NAMES = {dungeon="Dungeon", raid="Raid", quest="Quest", crafted="Crafted", drop="Drop", soldBy="Vendor", reputation="Reputation", pvp="PvP reward"}
function gear.parse(row, strings)
    local id, name, kind, armor, weapon, hand, ranged, quality, level, estimated, dps, classes, faction, unique, suffix, stats, sources = row:match(ROW)
    if not id then return end
    local item = {id=tonumber(id), name=name, type=tonumber(kind), armor=tonumber(armor), weapon=tonumber(weapon), hand=tonumber(hand),
        ranged=tonumber(ranged), quality=tonumber(quality), reqLvl=tonumber(level), estimated=estimated == "1", dps=tonumber(dps), classes=classes,
        faction=tonumber(faction), unique=tonumber(unique), suffix=suffix == "1", stats={}, routes={}, catalogue=true}
    item.slot = SLOT_NAMES[item.type]
    for key, value in stats:gmatch("(%d+):(%-?[%d%.]+)") do item.stats[tonumber(key)] = tonumber(value) end
    for source, place, detail in sources:gmatch("(%d+):(%d+):(%d+)") do
        item.routes[#item.routes + 1] = {kind=KINDS[tonumber(source)], place=strings[tonumber(place)], detail=strings[tonumber(detail)]}
    end
    return item
end
local function catalogue()
    local data = FCCGearCatalog
    if type(data) == "table" and type(data.rows) == "table" and type(data.strings) == "table" then return data end
end
local mine
-- Everything this class can wear at level 60, once per class and faction.
function gear.items(who)
    local data = catalogue()
    if not data then return {}, {} end
    if mine and mine.class == who.class and mine.faction == who.faction and mine.data == data then return mine.list, mine.byId end
    local list, byId, grown = {}, {}, {class=who.class, level=60, faction=who.faction}
    for _, row in ipairs(data.rows) do
        local item = gear.parse(row, data.strings)
        if item and gear.canWear(item, grown) then list[#list + 1] = item; byId[item.id] = item end
    end
    mine = {class=who.class, faction=who.faction, data=data, list=list, byId=byId}
    return list, byId
end
-- One item by id, also when another class wears it.
local found = {}
function gear.find(id)
    if mine and mine.byId[id] then return mine.byId[id] end
    local data = catalogue()
    if not data or type(id) ~= "number" then return end
    if found[id] == nil then
        found[id] = false
        local head = id .. "~"
        for _, row in ipairs(data.rows) do
            if row:sub(1, #head) == head then found[id] = gear.parse(row, data.strings) or false; break end
        end
    end
    return found[id] or nil
end
function gear.score(item, slot, w)
    local total = 0
    for index, value in pairs(item.stats) do total = total + (w[index] or 0) * value end
    local dps = gear.WEAPON_DPS[slot]
    if dps and item.dps > 0 then total = total + (w[dps] or 0) * item.dps end
    return total
end
function gear.routeText(route)
    local parts = {KIND_NAMES[route.kind] or "Source"}
    if route.place then parts[#parts + 1] = route.place end
    if route.detail then parts[#parts + 1] = route.detail end
    return table.concat(parts, " · ")
end
-- The level band of a dungeon, from FCC's Legacy planner.
function gear.dungeonBand(name)
    if type(name) ~= "string" or not ns.legacyDungeonFor then return end
    return ns.legacyDungeonFor({name=name})
end
-- Can this character go and get it? World drops have no place to go, raids and PvP ranks are for level 60, and a
-- dungeon has to be within reach.
function gear.withinReach(item, level)
    if #item.routes == 0 then return true end
    for _, r in ipairs(item.routes) do
        local band = r.kind == "dungeon" and gear.dungeonBand(r.place)
        if r.kind == "raid" or r.kind == "pvp" then
            if level >= 60 then return true end
        elseif r.kind == "drop" then
            if r.place then return true end
        elseif not band or band.low <= level + 3 then return true end
    end
    return false
end

-- Can the item not join what stays on? unique: 0 any number, 1 one of this item, else category * 10 + how many of that
-- category (the four Everlook trinkets count as one, for example).
local function limitReached(item, worn, slot)
    local limit = item.unique or 0
    if limit == 0 then return false end
    local same = 0
    for at, e in pairs(worn) do
        if at ~= slot and not (at == 17 and slot == 16 and item.hand == TWO_HAND) then
            if e.itemID == item.id then return true end
            if limit > 1 then
                if e.limit == nil then e.limit = (gear.find(e.itemID) or {}).unique or 0 end
                if e.limit == limit then same = same + 1 end
            end
        end
    end
    return limit > 1 and same >= limit % 10
end
-- Points the item adds in each slot it can go in: calls visit(slot, gain).
-- worn = {[slot]={itemID=, points=, twoHand=}}, points nil when the worn item cannot be scored.
function gear.gains(item, worn, w, guide, who, visit)
    for _, slot in ipairs(gear.slotsFor(item, who)) do
        local now = worn[slot]
        local twoHander = slot == 17 and worn[16] and worn[16].twoHand
        if not (now and now.itemID == item.id) and not twoHander and not limitReached(item, worn, slot) and gear.suitsBuild(item, slot, guide) and (not now or now.points) then
            local gain = gear.score(item, slot, w) - (now and now.points or 0)
            -- A two-hander also replaces the off hand.
            local off = slot == 16 and item.hand == TWO_HAND and worn[17]
            if not off then visit(slot, gain) elseif off.points then visit(slot, gain - off.points) end
        end
    end
end
-- The `count` best items per slot that this character can wear now and can go and get:
-- {[slot]={{item=, gain=}, ...}}, best first.
function gear.upgrades(worn, w, guide, who, skip, count)
    local best = {}
    for _, item in ipairs((gear.items(who))) do
        if item.reqLvl <= who.level and not (skip and skip[item.id] == "ignored") and gear.canWear(item, who)
            and gear.withinReach(item, who.level) then
            gear.gains(item, worn, w, guide, who, function(slot, gain)
                if gain <= 0.05 then return end
                local list = best[slot] or {}
                best[slot] = list
                local at = #list + 1
                while at > 1 and list[at - 1].gain < gain do at = at - 1 end
                if at <= count then table.insert(list, at, {item=item, gain=gain, slot=slot}); list[count + 1] = nil end
            end)
        end
    end
    return best
end
-- What an item would add in its best slot, wearable now or later. nil when it adds nothing.
function gear.bestGain(item, worn, w, guide, who)
    local best
    gear.gains(item, worn, w, guide, {class=who.class, level=60, faction=who.faction}, function(_, gain)
        if gain > 0.05 and (not best or gain > best) then best = gain end
    end)
    return best
end
-- Dungeons and raids with what this class can wear there: {{name=, raid=, items={...}, band=}, ...}.
function gear.places(who)
    local list = gear.items(who)
    if mine and mine.places and mine.list == list then return mine.places end
    local out, byName = {}, {}
    for _, item in ipairs(list) do
        for _, r in ipairs(item.routes) do
            if (r.kind == "dungeon" or r.kind == "raid") and r.place then
                local place = byName[r.place]
                if not place then
                    place = {name=r.place, raid=r.kind == "raid", items={}, seen={}, band=r.kind == "dungeon" and gear.dungeonBand(r.place) or nil}
                    byName[r.place] = place; out[#out + 1] = place
                end
                if not place.seen[item.id] then place.seen[item.id] = true; place.items[#place.items + 1] = item end
            end
        end
    end
    if mine then mine.places = out end
    return out
end
