-- The Research view for every class: FCC's own simulations of each build, from FCCBuildResearch in the Research Pack
-- (tools/build_research_builds.py). ResearchUI.lua hands over its drawing functions.
local _, ns = ...
local SLOTS = {[0]="Head", "Neck", "Shoulders", "Back", "Chest", "Wrists", "Hands", "Waist", "Legs", "Feet", "Ring 1", "Ring 2",
    "Trinket 1", "Trinket 2", "Main hand", "Off hand", "Ranged"}
local POOLS = {{"easy", "Dungeons and quests"}, {"noraid", "All but raids"}, {"raid", "With raids"}}
local UNIT = {dps="DPS", tps="threat per second", hps="healing per second"}
-- What the view shows: build (nil = the one you play), view, set and the open slot.
ns.researchView = {view="gear", pool="noraid"}

local function builds()
    local data = FCCBuildResearch
    return type(data) == "table" and type(data.builds) == "table" and data.builds or {}
end
-- "equal" inside the error margin, else the difference to the best item.
local function difference(item)
    if item.points then return string.format("%.0f points", item.points) end
    if math.abs(item.diff) <= item.ci then return "equal" end
    return string.format("%+.1f%%", item.diff)
end

-- The builds of this class that tested an item: {{label=, slot=, text=}, ...}.
function ns.testedFor(id, class)
    local out = {}
    if not class then return out end
    for _, guide in ipairs(ns.gear.guides(class)) do
        local best
        for _, s in ipairs(builds()[guide] and builds()[guide].slots or {}) do
            for rank, item in ipairs(s.items) do
                if item.id == id and (not best or rank < best.rank) then
                    best = {rank=rank, label=ns.specGuides[guide].label, slot=SLOTS[s.slot]}
                    best.text = item.points and difference(item) or rank == 1 and "in the best set without raids"
                        or difference(item) .. (math.abs(item.diff) <= item.ci and " to " or " against ") .. ns.itemName(s.items[1].id)
                end
            end
        end
        out[#out + 1] = best
    end
    return out
end

-- Takes a researched build's talents as the talent plan. Returns true when it was saved.
function ns.useResearchTalents(id)
    local p, guide = FCCPersonalDB, ns.specGuides and ns.specGuides[id]
    if type(p) ~= "table" or not guide or not guide.talents then return end
    local build = ns.parseSimBuild("FCCSIM1;ctx=" .. guide.label .. " research build;c=" .. guide.class .. ";t=" .. guide.talents)
    if not build then return end
    build.importedAt = type(time) == "function" and time() or nil
    build.gameBuild = ns.gameBuild and ns.gameBuild() or nil
    p.simBuild = build
    if ns.updateTalentHighlight then ns.updateTalentHighlight() end
    return true
end

-- o: class, build (the one played), feral, level, row, section, choices, paged, itemRow, open, refresh.
-- Draws the view and returns true, or returns false when the older Feral studies are open.
function ns.drawBuildResearch(o)
    local at = ns.researchView
    local ids = ns.gear.guides(o.class)
    if at.class ~= o.class then at.class, at.build, at.slot = o.class, nil, nil end
    local id = at.build or o.build or ids[1]
    local guide, build = ns.specGuides[id], builds()[id]
    local list = {}
    for _, key in ipairs(ids) do
        list[#list + 1] = {ns.specGuides[key].label, function() o.open(function() at.build, at.slot = key, nil end) end, key == id}
    end
    o.choices(list)
    list = {}
    for _, v in ipairs({{"gear", "Best gear"}, {"slots", "By slot"}, {"talents", "Talents"}, {"compare", "Compare builds"}, {"studies", "Earlier studies"}}) do
        if v[1] ~= "studies" or o.feral then
            list[#list + 1] = {v[2], function() o.open(function() at.view, at.slot = v[1], nil end) end, at.view == v[1]}
        end
    end
    o.choices(list)
    if at.view == "studies" and o.feral then return false end
    if not build then
        o.row("Research data is missing. Reinstall both FCC addon folders.")
        return true
    end
    local simulated = build.evidence == "simulated"
    local source = simulated and "simulated at level 60" or "estimated, no simulator for this build"
    local function item(entry, sub, right, worse)
        o.itemRow(ns.gear.find(entry.id) or {id=entry.id, name=ns.itemName(entry.id)}, sub, nil, right, worse and ns.ui.color.dim or nil)
    end
    local function from(entry)
        local known = ns.gear.find(entry.id)
        return known and known.routes[1] and ns.gear.routeText(known.routes[1]) or "No known source"
    end

    if at.view == "slots" and at.slot then
        for _, s in ipairs(build.slots) do
            if s.slot == at.slot then
                o.section(SLOTS[s.slot] .. " for " .. guide.label, source)
                -- Five fit the window with the button under them.
                for rank = 1, math.min(5, #s.items) do
                    local entry = s.items[rank]
                    item(entry, from(entry), rank == 1 and not entry.points and "In the set" or difference(entry), entry.diff and entry.diff < -entry.ci)
                end
            end
        end
        o.choices({{"All slots", function() o.open(function() at.slot = nil end) end}})
    elseif at.view == "slots" then
        o.section("Best per slot for " .. guide.label, source)
        o.paged("researchSlots", build.slots, 7, function(s)
            local first = s.items[1]
            o.row(SLOTS[s.slot], function() o.open(function() at.slot = s.slot end) end, nil,
                {glyph="gear", right=ns.itemName(first.id) .. "  +" .. math.min(4, #s.items - 1)})
        end)
    elseif at.view == "talents" then
        o.section("What the talents are worth", simulated and "lost without it, " .. source or nil)
        local trees, shown = ns.classTrees(o.class), {}
        for _, t in ipairs(build.talents or {}) do if t.worth > 0.05 then shown[#shown + 1] = t end end
        if #shown == 0 or not trees then o.row("No talent measurements for this build. " .. (guide.talents and "Its talent plan is below." or "The simulator cannot heal with it.")) end
        o.paged("researchTalents", trees and shown or {}, 5, function(t)
            local talent = trees[t.tree + 1].talents[t.index + 1]
            o.row(talent[2] .. "  " .. t.rank, nil, nil, {bar=t.worth / shown[1].worth, right=string.format("%.1f%%", t.worth)})
        end)
        if guide.talents then
            o.choices({{"Use as my talent plan", function() if ns.useResearchTalents(id) then print("FCC: Talent plan saved: " .. guide.label .. ". Talents shows the next pick.") end; o.refresh() end}})
        end
    elseif at.view == "compare" then
        local rows = {}
        for _, key in ipairs(ids) do
            local b = builds()[key]
            if b and b.metric == build.metric and b.fights then rows[#rows + 1] = {key=key, value=b.fights[180]} end
        end
        table.sort(rows, function(a, b) return a.value > b.value end)
        o.section("Builds that do the same job", "3 min boss, " .. source)
        if #rows < 2 then o.row("No other build of your class does the same job in the simulator.") end
        for _, r in ipairs(rows) do
            o.row(ns.specGuides[r.key].label, nil, nil, {bar=r.value / rows[1].value, right=string.format("%.0f %s", r.value, UNIT[build.metric])})
        end
        o.row("Each build wears its best set without raids. Small gaps mean little.")
    else
        local pools = {}
        for _, pool in ipairs(POOLS) do
            pools[#pools + 1] = {pool[2], function() o.open(function() at.pool = pool[1] end) end, at.pool == pool[1]}
        end
        o.choices(pools)
        local set = build.sets[at.pool]
        o.section("Best gear for " .. guide.label, set.value and string.format("%.0f %s, %s", set.value, UNIT[build.metric], source) or source)
        o.paged("researchGear", set.items, 4, function(entry) item(entry, SLOTS[entry.slot] .. " · " .. from(entry)) end)
        if o.level < 60 then o.row("This is the goal at level 60. Upgrades shows what helps you now.") end
    end
    return true
end
