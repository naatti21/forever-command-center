-- FCC: read-only bag, bank and recipe observations for the alt and profession pages.
-- Every reader returns nil when the game has not answered, so the caller keeps the last good capture.
local _, ns = ...
ns = ns or {}

local MAX_ITEMS, MAX_RECIPES = 300, 400
local DIFFICULTY = {optimal="optimal", medium="medium", easy="easy", trivial="trivial", difficult="optimal"}
local RELATIVE = {[0]="optimal", [1]="medium", [2]="easy", [3]="trivial"}

local function call(fn, ...)
    if type(fn) ~= "function" then return false end
    return pcall(fn, ...)
end
local function count(n) return type(n) == "number" and n >= 0 and n < 2^31 and n == math.floor(n) end
local function itemName(id)
    local api = type(C_Item) == "table" and C_Item.GetItemNameByID
    local ok, name = call(api, id)
    if ok and type(name) == "string" and name ~= "" then return name end
    ok, name = call(GetItemInfo, id)
    if ok and type(name) == "string" and name ~= "" then return name end
end

-- One container slot as itemID and stack size, with the modern and the classic API.
local function slot(bag, index)
    local c = type(C_Container) == "table" and C_Container
    if c and type(c.GetContainerItemInfo) == "function" then
        local ok, info = pcall(c.GetContainerItemInfo, bag, index)
        if not ok then return end
        if type(info) == "table" then return info.itemID, info.stackCount end
        return false
    end
    local ok, _, stack, _, _, _, _, _, _, _, id = call(GetContainerItemInfo, bag, index)
    if ok then
        if id == nil then return false end
        return id, stack
    end
end
local function slots(bag)
    local c = type(C_Container) == "table" and C_Container
    local ok, n = call(c and c.GetContainerNumSlots or GetContainerNumSlots, bag)
    if ok and count(n) then return n end
end

-- Sums the given containers. Returns nil when no container answered (API not ready).
local function read(bags, now)
    local totals, order, used, total, answered = {}, {}, 0, 0, false
    for _, bag in ipairs(bags) do
        local n = slots(bag)
        if n then
            answered = true
            total = total + n
            for index = 1, n do
                local id, stack = slot(bag, index)
                if id == nil then return end
                if id and count(id) and id > 0 then
                    used = used + 1
                    if not totals[id] then
                        if #order >= MAX_ITEMS then break end
                        order[#order + 1] = id
                        totals[id] = 0
                    end
                    totals[id] = totals[id] + (count(stack) and stack > 0 and stack or 1)
                end
            end
        end
    end
    if not answered or total == 0 then return end
    local items = {}
    for _, id in ipairs(order) do items[#items + 1] = {id=id, count=totals[id], name=itemName(id)} end
    return {capturedAt=now, items=items, used=used, slots=total}
end

function ns.readBags(now)
    local bags = {}
    local last = type(NUM_BAG_SLOTS) == "number" and NUM_BAG_SLOTS or 4
    for bag = 0, last do bags[#bags + 1] = bag end
    if type(NUM_REAGENTBAG_SLOTS) == "number" and NUM_REAGENTBAG_SLOTS > 0 then bags[#bags + 1] = last + 1 end
    return read(bags, now)
end

-- Only call while the bank window is open: closed bank containers read as empty.
function ns.readBank(now)
    local bags = {type(BANK_CONTAINER) == "number" and BANK_CONTAINER or -1}
    local first = (type(NUM_BAG_SLOTS) == "number" and NUM_BAG_SLOTS or 4) + 1
    local extra = type(NUM_BANKBAGSLOTS) == "number" and NUM_BANKBAGSLOTS or 6
    if type(NUM_REAGENTBAG_SLOTS) == "number" and NUM_REAGENTBAG_SLOTS > 0 then first = first + NUM_REAGENTBAG_SLOTS end
    for bag = first, first + extra - 1 do bags[#bags + 1] = bag end
    return read(bags, now)
end

-- The open trade skill window: profession, skill and each known recipe's skill-up colour.
-- Tries the classic TradeSkill and Craft (Enchanting) APIs. Returns nil while nothing is open.
local function classic(numFn, infoFn, lineFn)
    local ok, total = call(numFn)
    if not ok or not count(total) or total == 0 then return end
    local okLine, name, rank, maxRank = call(lineFn)
    if not okLine or type(name) ~= "string" or name == "" or name == "UNKNOWN" then return end
    local recipes = {}
    for i = 1, math.min(total, MAX_RECIPES) do
        local okInfo, recipe, a, b, c = call(infoFn, i)
        if not okInfo then return end
        -- GetTradeSkillInfo: name, type, available. GetCraftInfo: name, subName, type, available.
        local kind, available = a, b
        if infoFn == GetCraftInfo then kind, available = b, c end
        if type(recipe) == "string" and DIFFICULTY[kind] then
            recipes[#recipes + 1] = {name=recipe, difficulty=DIFFICULTY[kind], available=count(available) and available or 0}
        end
    end
    return {profession=name, rank=count(rank) and rank or nil, maxRank=count(maxRank) and maxRank or nil, recipes=recipes}
end

function ns.readRecipes(which, now)
    local result
    if which == "craft" then
        result = classic(GetNumCrafts, GetCraftInfo, GetCraftDisplaySkillLine)
    else
        result = classic(GetNumTradeSkills, GetTradeSkillInfo, GetTradeSkillLine)
        local api = type(C_TradeSkillUI) == "table" and C_TradeSkillUI
        if not result and api and type(api.GetAllRecipeIDs) == "function" then
            local ok, ids = pcall(api.GetAllRecipeIDs)
            local okLine, _, line = call(api.GetTradeSkillLine)
            local okBase, base = call(api.GetBaseProfessionInfo)
            local name = okBase and type(base) == "table" and base.professionName or (okLine and line)
            if ok and type(ids) == "table" and type(name) == "string" and name ~= "" then
                local recipes = {}
                for _, id in ipairs(ids) do
                    if #recipes >= MAX_RECIPES then break end
                    local okInfo, info = pcall(api.GetRecipeInfo, id)
                    if okInfo and type(info) == "table" and info.learned and type(info.name) == "string" and RELATIVE[info.relativeDifficulty] then
                        -- The recipe info has no craftable count; GetCraftableCount answers it.
                        local okCount, craftable = call(api.GetCraftableCount, id)
                        local available = okCount and count(craftable) and craftable or (count(info.numAvailable) and info.numAvailable) or 0
                        recipes[#recipes + 1] = {name=info.name, difficulty=RELATIVE[info.relativeDifficulty], available=available}
                    end
                end
                result = {profession=name, recipes=recipes}
            end
        end
    end
    if result then result.capturedAt = now end
    return result
end

-- Keeps every profession's last recipe capture. The window lists only visible recipes (collapsed
-- groups and filters hide some), so a new read updates the recipes it saw and keeps the others:
-- learned recipes are never forgotten, and an empty or filtered read cannot wipe the list.
function ns.mergeRecipes(previous, capture)
    local merged = {}
    if type(previous) == "table" then
        for name, entry in pairs(previous) do
            if type(name) == "string" and type(entry) == "table" then merged[name] = entry end
        end
    end
    if type(capture) == "table" and type(capture.profession) == "string" then
        local old = merged[capture.profession]
        local list, index = {}, {}
        for _, r in ipairs(type(old) == "table" and type(old.recipes) == "table" and old.recipes or {}) do
            if type(r) == "table" and type(r.name) == "string" and not index[r.name] and #list < MAX_RECIPES then
                list[#list + 1] = r; index[r.name] = #list
            end
        end
        for _, r in ipairs(capture.recipes or {}) do
            if index[r.name] then list[index[r.name]] = r
            elseif #list < MAX_RECIPES then list[#list + 1] = r; index[r.name] = #list end
        end
        merged[capture.profession] = {capturedAt=capture.capturedAt, rank=capture.rank or (old and old.rank),
            maxRank=capture.maxRank or (old and old.maxRank), recipes=list}
    end
    if next(merged) then return merged end
end
