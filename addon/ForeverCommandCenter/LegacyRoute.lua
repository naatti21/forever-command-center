-- Which Legacy points to earn next, and the small movable window that says so.
-- The rules are the same as `route` in the app's legacy-model.js; tests/fixtures/legacy-route.txt keeps them equal.
local _, ns = ...
if not ns then return end
-- BEGIN GENERATED legacy-route (tools/build_anywhere.py from research/legacy-route.json)
ns.legacyRouteData = {
    target=16,
    hoursLeft={{1, 177}, {10, 173.5}, {12, 172.6}, {16, 167.5}, {19, 165}, {25, 148}, {30, 135}, {40, 98}, {45, 77}, {50, 53}, {59, 5}, {60, 0}},
    shortHours=30,
    mainHours=45,
    cheapGold=50,
    pvpHours=10,
    levels={{25, "Novice"}, {45, "Experienced"}, {60, "Master"}},
    skills={{150, "Journeyman", 10}, {225, "Expert", 20}, {300, "Artisan", 35}},
    crafts={
        {name="Alchemy", title="Alchemist", gold={5, 5}},
        {name="Enchanting", title="Enchanter", gold={6, 8}},
        {name="Engineering", title="Engineer", gold={10, 16}},
        {name="Leatherworking", title="Leatherworker", gold={14, 45}},
        {name="Tailoring", title="Tailor", gold={20, 68}},
        {name="Blacksmithing", title="Blacksmith", gold={20, 68}},
    },
}
-- END GENERATED legacy-route
local data = ns.legacyRouteData
local CLASS_NAMES = {DRUID="Druid", HUNTER="Hunter", MAGE="Mage", PALADIN="Paladin", PRIEST="Priest", ROGUE="Rogue",
    SHAMAN="Shaman", WARLOCK="Warlock", WARRIOR="Warrior"}
local CLASS_ORDER = {"DRUID", "HUNTER", "MAGE", "PALADIN", "PRIEST", "ROGUE", "SHAMAN", "WARLOCK", "WARRIOR"}

local function plainName(text)
    return type(text) == "string" and text:lower():gsub("^%s+", ""):gsub("%s+$", "") or ""
end
-- Median hours of play from one level to another.
local function levelHours(from, to)
    local function left(level)
        local low = data.hoursLeft[1]
        for _, point in ipairs(data.hoursLeft) do
            if point[1] >= level then
                if point[1] == low[1] then return point[2] end
                return low[2] + (point[2] - low[2]) * (level - low[1]) / (point[1] - low[1])
            end
            low = point
        end
        return 0
    end
    return math.max(0, left(from) - left(to))
end
-- Gold left of a step when some of its skill points are already learned. Later points cost more than the first
-- ones, so the cost so far is taken to grow with the square of the skill.
local function goldLeft(gold, start, from, to)
    return gold * (to * to - from * from) / (to * to - start * start)
end
local function skillOf(c, craft)
    local list = type(c.professions) == "table" and #c.professions > 0 and c.professions or c.lastKnownProfessions
    for _, p in ipairs(type(list) == "table" and list or {}) do
        if type(p) == "table" and p.name == craft and type(p.rank) == "number" then return p.rank end
    end
    return 0
end
local function planned(class, craft)
    for _, name in ipairs(ns.plannedProfessions and ns.plannedProfessions(class) or {}) do
        if name == craft then return true end
    end
    return false
end

-- challenges: the merged ledger. roster: characters of one ruleset. Steps come cheapest first until the
-- target is reached; `later` holds what follows.
function ns.legacyRoute(challenges, roster)
    local people, named, claimed, extra, steps = {}, {}, {}, 0, {}
    for _, c in ipairs(roster or {}) do
        if type(c) == "table" and type(c.name) == "string" and type(c.level) == "number" then people[#people + 1] = c end
    end
    table.sort(people, function(a, b)
        if a.level ~= b.level then return a.level > b.level end
        return a.name < b.name
    end)
    local main = people[1]
    for _, row in ipairs(challenges or {}) do named[plainName(row.name)] = row end
    -- A challenge is done when the game says so or a saved character already meets it.
    local function add(step, seen)
        local key = plainName(step.name)
        local row = named[key]
        claimed[key] = true
        if (row and row.complete == true) or seen then extra = extra + 1; return end
        step.challenge, step.order = row, #steps
        steps[#steps + 1] = step
    end
    for _, craft in ipairs(data.crafts) do
        local who, rank = nil, 0
        for _, c in ipairs(people) do
            local have = skillOf(c, craft.name)
            if have > rank then who, rank = c, have end
        end
        if not who then
            for _, c in ipairs(people) do if planned(c.classFile, craft.name) then who = c; break end end
        end
        for i, tier in ipairs(data.skills) do
            local start = i > 1 and data.skills[i - 1][1] or 0
            local from = math.max(rank, start)
            local gold = craft.gold[i] and goldLeft(craft.gold[i], start, math.min(from, tier[1]), tier[1])
            add({name=tier[2] .. " " .. craft.title, kind="craft", craft=craft.name, skill=tier[1], from=from, who=who, gold=gold,
                needLevel=who and who.level < tier[3] and tier[3] or nil, minLevel=tier[3],
                phase=i == 1 and 1 or not gold and 7 or gold <= data.cheapGold and 3 or 5, cost=gold or 0}, rank >= tier[1])
        end
    end
    local spelunker = named["novice spelunker"]
    local done, total = 0, 0
    if spelunker then done, total = ns.legacyProgress(spelunker) end
    add({name="Novice Spelunker", kind="dungeons", phase=2, cost=0, done=done, total=total}, false)
    for _, file in ipairs(CLASS_ORDER) do
        local class, who, first = CLASS_NAMES[file], nil, true
        for _, c in ipairs(people) do if c.classFile == file then who = c; break end end
        for _, tier in ipairs(data.levels) do
            local level, name = tier[1], tier[2] .. " " .. class
            local seen = who and who.level >= level
            local row = named[plainName(name)]
            local hours = levelHours(who and who.level or 1, level)
            -- The main is played anyway, so its next level point comes first unless it is far away.
            local phase = not first and 8 or who and who == main and hours <= data.mainHours and 4 or hours <= data.shortHours and 4.5 or 6
            if not seen and not (row and row.complete == true) then first = false end
            add({name=name, kind="level", className=class, level=level, who=who, hours=hours, phase=phase, cost=hours}, seen)
        end
    end
    add({name="Rank 3", kind="pvp", hours=data.pvpHours, phase=4.5, cost=data.pvpHours}, false)
    for _, row in ipairs(challenges or {}) do
        if row.complete == true and not claimed[plainName(row.name)] then extra = extra + (tonumber(row.points) or 0) end
    end
    local earned = extra
    for _, c in ipairs(people) do
        local budget = type(c.legacy) == "table" and c.legacy.pointBudget
        if type(budget) == "number" then earned = math.max(earned, budget) end
    end
    table.sort(steps, function(a, b)
        if a.phase ~= b.phase then return a.phase < b.phase end
        if a.cost ~= b.cost then return a.cost < b.cost end
        return a.order < b.order
    end)
    local route = {earned=earned, target=data.target, need=math.max(0, data.target - earned), main=main, steps={}, later={}}
    for i, step in ipairs(steps) do
        local list = i <= route.need and route.steps or route.later
        list[#list + 1] = step
    end
    return route
end

-- The two lines of a step: who does what, and what it costs.
function ns.legacyStepText(step)
    local who = step.who and step.who.name
    if step.kind == "craft" then
        local cost = {}
        if step.gold then cost[1] = step.gold < 1 and "under 1 g" or "about " .. math.floor(step.gold + 0.5) .. " g" end
        if step.needLevel then cost[#cost + 1] = "needs level " .. step.needLevel .. ", now " .. step.who.level
        elseif not who then cost[#cost + 1] = "needs level " .. step.minLevel end
        return (who or "Nobody has it yet") .. ": " .. step.craft .. " " .. (step.from > 0 and step.from .. " to " or "to ") .. step.skill,
            table.concat(cost, " · ")
    elseif step.kind == "level" then
        return who and who .. ": level " .. step.who.level .. " to " .. step.level or "New " .. step.className .. ": level 1 to " .. step.level,
            "about " .. math.max(1, math.floor(step.hours + 0.5)) .. " h of play"
    elseif step.kind == "dungeons" then
        return "Every level 15-25 dungeon, your characters together",
            step.total > 0 and step.done .. " of " .. step.total .. " done" or ""
    end
    return "PvP rank 3, any character from level 10", "about 30 Warsong Gulch games, half of them won"
end

-- The route for the character being played, with its own steps marked. nil in Hardcore, whose challenges differ.
function ns.currentLegacyRoute(snapshot)
    if type(snapshot) ~= "table" then return end
    if type(snapshot.legacy) == "table" and snapshot.legacy.hardcore == true then return end
    local ledger, roster = nil, {snapshot}
    if ns.accountLegacy then ledger, roster = ns.accountLegacy(snapshot, type(FCCDB) == "table" and FCCDB.characters or nil) end
    local route = ns.legacyRoute(ledger and ledger.challenges, roster)
    for _, list in ipairs({route.steps, route.later}) do
        for _, step in ipairs(list) do step.mine = step.who == snapshot end
    end
    return route
end

-- Where a free point helps most while leveling; the app's Legacy page suggests the same order.
function ns.legacyPerkSuggestion(legacy, level)
    if type(legacy) ~= "table" or type(legacy.allocations) ~= "table" or (level or 60) >= 60 then return end
    local ranks, adventure = {}, 0
    for _, row in ipairs(legacy.allocations) do
        local rank = tonumber(row.rank) or 0
        if row.tree == "Adventure" then adventure = adventure + rank end
        ranks[row.spellID or 0], ranks[row.name or ""] = rank, rank
    end
    local function rankOf(id, name) return ranks[id] or ranks[name] or 0 end
    local rested = rankOf(1225478, "Well Rested")
    for _, perk in ipairs({{1225478, "Well Rested"}, {1225472, "Thrill of Adventure"}, {1225474, "Talented", rested < 5 or adventure < 5}}) do
        local rank = rankOf(perk[1], perk[2])
        if rank < 5 and not perk[3] then return perk[2] .. " " .. rank + 1 .. "/5" end
    end
end

-- ---------------------------------------------------------------------------
-- The small window. It opens by itself while this character has points to spend and beside the game's own Legacy
-- window. Closing it keeps it away until another point is earned; drag it anywhere.
-- ---------------------------------------------------------------------------
local WIDTH, SHOWN = 290, 3
local pop, current, reason, gameHooked
local function settings()
    local p = FCCPersonalDB
    if type(p) ~= "table" or p.schemaVersion ~= 1 then return end
    if type(p.ui) ~= "table" then p.ui = {} end
    return p.ui
end
local function inCombat()
    return type(InCombatLockdown) == "function" and InCombatLockdown() and true or false
end
-- Free points of the character being played, and the points earned. nil when the game has not told both.
local function freePoints()
    if not current or not ns.legacyPointSummary then return end
    local _, _, spent, budget = ns.legacyPointSummary(current.legacy)
    if spent and budget then return math.max(0, budget - spent), budget end
end

local function build()
    local ui = ns.ui
    local C = ui.color
    pop = CreateFrame("Frame", "FCCLegacyRoutePopup", UIParent, "BackdropTemplate")
    pop:SetSize(WIDTH, 120)
    pop:SetFrameStrata("HIGH")
    pop:SetClampedToScreen(true); pop:SetMovable(true); pop:EnableMouse(true)
    pop:RegisterForDrag("LeftButton")
    ui.flat(pop, C.bg, C.edge)
    ui.shadow(pop, 14)
    local crown = pop:CreateTexture(nil, "ARTWORK")
    crown:SetPoint("TOPLEFT", 1, -1); crown:SetPoint("TOPRIGHT", -1, -1); crown:SetHeight(2)
    crown:SetColorTexture(unpack(C.gold))
    local s = settings()
    if s and type(s.legacyPopX) == "number" and type(s.legacyPopY) == "number" then
        pop:SetPoint("TOP", UIParent, "BOTTOMLEFT", s.legacyPopX, s.legacyPopY)
    else
        pop:SetPoint("TOPRIGHT", UIParent, "TOPRIGHT", -28, -220)
    end
    pop:SetScript("OnDragStart", function(self) self:StartMoving() end)
    pop:SetScript("OnDragStop", function(self)
        self:StopMovingOrSizing()
        -- Kept by the top edge, because the height follows the text.
        local x, top = self:GetCenter(), self:GetTop()
        if not x or not top then return end
        self:ClearAllPoints(); self:SetPoint("TOP", UIParent, "BOTTOMLEFT", x, top)
        local saved = settings()
        if saved then saved.legacyPopX, saved.legacyPopY = x, top end
    end)
    ui.glyph(pop, "legacy", 14, C.gold):SetPoint("TOPLEFT", 10, -11)
    pop.title = pop:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    pop.title:SetPoint("TOPLEFT", 30, -11); pop.title:SetTextColor(unpack(C.gold))
    local close = ui.iconButton(pop, "close")
    close:SetPoint("TOPRIGHT", -5, -5)
    close:SetScript("OnClick", function() ns.closeLegacyPopup() end)
    ui.tip(close, "Close", "It comes back when you earn another Legacy point.")
    pop.lines = {}
    pop.auto = ui.button(pop, "", 110)
    pop.auto:SetScript("OnClick", function()
        local saved = settings()
        if not saved then return end
        if saved.legacyPopup == false then saved.legacyPopup = nil else saved.legacyPopup = false end
        ns.drawLegacyPopup()
    end)
    ui.tip(pop.auto, "Open automatically", "On: this window opens when you have points to spend and with the game's Legacy window. Off: only with /fcc route or from Legacy > Route.")
    pop.full = ui.button(pop, "Full route", 90)
    pop.full:SetScript("OnClick", function() if ns.showSection then ns.showSection("Legacy") end end)
    pop:Hide()
end

function ns.drawLegacyPopup()
    if not pop then return end
    local ui = ns.ui
    local C = ui.color
    local route = ns.currentLegacyRoute(current)
    local free = freePoints()
    local used, y = 0, 34
    local function line(text, color, font, gap)
        used = used + 1
        local f = pop.lines[used] or pop:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        pop.lines[used] = f
        f:SetFontObject(font or "GameFontHighlightSmall")
        f:SetJustifyH("LEFT"); f:SetWidth(WIDTH - 24)
        f:ClearAllPoints(); f:SetPoint("TOPLEFT", 12, -y - (gap or 0))
        f:SetTextColor(unpack(color)); f:SetText(text); f:Show()
        y = y + (gap or 0) + (f:GetStringHeight() or 12) + 3
    end
    pop.title:SetText(free and free > 0 and free .. (free == 1 and " Legacy point to spend" or " Legacy points to spend") or "Legacy route")
    if free and free > 0 then
        local perk = ns.legacyPerkSuggestion(current.legacy, current.level)
        line(perk and "Suggested: " .. perk or "Open the Legacy window to choose a perk.", C.text, "GameFontHighlight")
    end
    if not route then
        line("The route covers the normal challenges, not Hardcore.", C.dim)
    else
        line(route.earned .. " points earned, a character can spend " .. route.target, C.muted)
        -- This character's own steps first, then the cheapest of the others.
        -- One step per profession: 225 comes after 150 anyway.
        local list, picked = {}, {}
        for _, mine in ipairs({true, false}) do
            for _, step in ipairs(route.steps) do
                local key = step.craft or step.name
                if step.mine == mine and not picked[key] and #list < (mine and SHOWN - 1 or SHOWN) then list[#list + 1] = step; picked[key] = true end
            end
        end
        if #list == 0 then line("All the points a character can spend are earned.", C.done, nil, 4) end
        for i, step in ipairs(list) do
            local what, cost = ns.legacyStepText(step)
            if i == 1 then line(step.mine and "Next for you" or "Next on your account", C.gold, nil, 6)
            elseif list[i - 1].mine and not step.mine then line("On your account", C.gold, nil, 6) end
            line((what:gsub("|", "||")), C.text, nil, 2)
            local rested = step.kind == "level" and step.who and ns.restedText and ns.restedText(step.who, type(time) == "function" and time() or nil)
            line("+1 " .. step.name .. (cost ~= "" and " · " .. cost or "") .. (rested and " · " .. ui.paint("rested", "Rested " .. rested) or ""), C.muted)
        end
    end
    for i = used + 1, #pop.lines do pop.lines[i]:Hide() end
    local saved = settings()
    pop.auto:SetText(saved and saved.legacyPopup == false and "Auto-open: off" or "Auto-open: on")
    pop.auto:ClearAllPoints(); pop.auto:SetPoint("TOPLEFT", 10, -y - 8)
    pop.full:ClearAllPoints(); pop.full:SetPoint("TOPRIGHT", -10, -y - 8)
    pop:SetHeight(y + 42)
end

local function show(why)
    if not ns.ui or not current then return end
    if not pop then build() end
    reason = why
    ns.drawLegacyPopup()
    pop:Show()
end
local function hide()
    reason = nil
    if pop then pop:Hide() end
end

function ns.closeLegacyPopup()
    local free, budget = freePoints()
    local saved = settings()
    -- Closed with points left: the same points do not open it again.
    if saved and free and free > 0 then saved.legacyPopClosedAt = budget end
    hide()
end
-- /fcc route and the button in Legacy > Route.
function ns.toggleLegacyPopup()
    if pop and pop:IsShown() then ns.closeLegacyPopup() else show("asked") end
end

-- After every new snapshot: open for points to spend, close again when they are spent.
function ns.updateLegacyPopup(snapshot)
    current = snapshot or current
    local saved = settings()
    if not saved or not current then return end
    local free, budget = freePoints()
    if free == 0 then saved.legacyPopClosedAt = nil end
    if reason == "points" and free == 0 then hide() end
    if not reason and free and free > 0 and saved.legacyPopup ~= false and saved.legacyPopClosedAt ~= budget and not inCombat() then
        show("points")
    elseif pop and pop:IsShown() then ns.drawLegacyPopup() end
end

-- The game's Legacy window (Blizzard_LegacySystem, loaded when it is first opened).
function ns.hookLegacyWindow()
    local frame = _G.LegacySystemFrame
    if gameHooked or type(frame) ~= "table" or type(frame.HookScript) ~= "function" then return end
    gameHooked = true
    local function opened()
        local saved = settings()
        if saved and saved.legacyPopup ~= false and not reason and not inCombat() then show("game") end
    end
    pcall(frame.HookScript, frame, "OnShow", opened)
    pcall(frame.HookScript, frame, "OnHide", function() if reason == "game" then hide() end end)
    -- It may have opened while its addon was loading.
    if type(frame.IsShown) == "function" and frame:IsShown() then opened() end
end

if type(CreateFrame) == "function" then
    local events = CreateFrame("Frame")
    if events and events.RegisterEvent then
        for _, event in ipairs({"ADDON_LOADED", "PLAYER_LOGIN", "PLAYER_REGEN_DISABLED", "PLAYER_REGEN_ENABLED"}) do pcall(events.RegisterEvent, events, event) end
        events:SetScript("OnEvent", function(_, event, arg)
            if event == "PLAYER_LOGIN" or event == "ADDON_LOADED" and arg == "Blizzard_LegacySystem" then ns.hookLegacyWindow()
            elseif event == "PLAYER_REGEN_DISABLED" then
                -- Out of the way in a fight; one the player opened stays.
                if reason and reason ~= "asked" then hide() end
            elseif event == "PLAYER_REGEN_ENABLED" then ns.updateLegacyPopup() end
        end)
    end
end
