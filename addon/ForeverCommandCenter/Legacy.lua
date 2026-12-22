-- Read-only observations from Forever's native Legacy screen data.
local _, ns = ...
if not ns then return end
local function plain(v)
    return type(issecretvalue) ~= "function" or not issecretvalue(v)
end
local function number(v, min, max)
    return plain(v) and type(v) == "number" and v >= min and v <= max and v % 1 == 0
end
local function label(v)
    return plain(v) and type(v) == "string" and #v > 0 and #v <= 240
end
local function boolean(v) return plain(v) and type(v) == "boolean" end
local function get(fn, ...)
    if type(fn) ~= "function" then return end
    local ok, r = pcall(fn, ...)
    if ok and plain(r) then return r end
end
local function field(t, k)
    if plain(t) and type(t) == "table" then
        local v = t[k]
        if plain(v) then return v end
    end
end
local function legacyConstants()
    return type(Constants) == "table" and Constants.LegacyConsts or {}
end
local function challengeRows(traits, ids)
    local currency = ids.LEGACY_POINTS_TRAIT_CURRENCY_ID
    local categories = get(GetCategoryList)
    if not number(currency, 1, 2147483647) or type(categories) ~= "table"
            or type(GetAchievementInfo) ~= "function"
            or type(traits.GetTraitCurrencyForAchievement) ~= "function" then return end
    local rows, seen = {}, {}
    for i, categoryID in ipairs(categories) do
        if i > 256 then break end
        local count = number(categoryID, 1, 2147483647) and get(GetCategoryNumAchievements, categoryID)
        if number(count, 1, 256) then
            local category = get(GetCategoryInfo, categoryID)
            for index = 1, count do
                local ok, id, name, _, done, _, _, _, _, _, _, _, _, earned = pcall(GetAchievementInfo, categoryID, index)
                if ok and number(id, 1, 2147483647) and label(name) and not seen[id] and #rows < 120 then
                    seen[id] = true
                    local points = get(traits.GetTraitCurrencyForAchievement, currency, id)
                    if number(points, 1, 100) then
                        local row = {id=id, name=name, points=points}
                        if label(category) then row.category = category end
                        if boolean(done) then row.complete = done end
                        if boolean(earned) then row.earnedHere = earned end
                        local n = get(GetAchievementNumCriteria, id)
                        if number(n, 1, 100) and type(GetAchievementCriteriaInfo) == "function" then
                            local criteria = {}
                            for j=1,n do
                                local success, text, _, complete, _, _, _, _, asset, _, cid =
                                    pcall(GetAchievementCriteriaInfo, id, j)
                                if success and label(text) then
                                    local c = {index=j, name=text}
                                    if boolean(complete) then c.complete = complete end
                                    if number(asset,1,2147483647) then c.assetID = asset end
                                    if number(cid,1,2147483647) then c.id = cid end
                                    criteria[#criteria+1] = c
                                else
                                    criteria[#criteria+1] = {index=j}
                                end
                            end
                            row.criteria = criteria
                        end
                        rows[#rows+1] = row
                    end
                end
            end
        end
    end
    if #rows > 0 then return rows end
end
local function allocations(traits, ids)
    local result = {}
    local trees = {{"Professions", "LEGACY_TREE_PROFESSIONS_ID"}, {"Adventure", "LEGACY_TREE_ADVENTURE_ID"},
        {"Resourcefulness", "LEGACY_TREE_PROGRESSION_ID"}}
    for _,tree in ipairs(trees) do
        local treeID = ids[tree[2]]
        if not number(treeID, 1, 2147483647) then return end
        local config = get(traits.GetConfigIDByTreeID, treeID)
        if not number(config, 1, 2147483647) or get(traits.ConfigHasStagedChanges,config) ~= false then return end
        local nodes = get(traits.GetTreeNodes, treeID)
        if type(nodes) ~= "table" or #nodes == 0 or #nodes > 100 then return end
        for _,id in ipairs(nodes) do
            if not number(id,1,2147483647) then return end
            local node = get(traits.GetNodeInfo, config, id)
            local rank = field(node, "ranksPurchased")
            if not number(rank,0,100) then return end
            if rank > 0 then
                local entryID = field(field(node,"activeEntry"),"entryID")
                    or field(field(node,"entryIDs"),1)
                local definition = field(get(traits.GetEntryInfo, config, entryID), "definitionID")
                local info = get(traits.GetDefinitionInfo, definition)
                local spell = field(info,"spellID")
                local name = field(info,"overrideName")
                if not label(name) and number(spell,1,2147483647) and type(C_Spell)=="table" then
                    name=get(C_Spell.GetSpellName, spell)
                end
                local row = {tree=tree[1], nodeID=id, rank=rank}
                if label(name) then row.name=name end
                if number(spell,1,2147483647) then row.spellID=spell end
                result[#result+1]=row
            end
        end
    end
    return result
end
-- BEGIN GENERATED legacy-dungeons (tools/build_anywhere.py from research/legacy-dungeons.json)
ns.legacyDungeonData = {
    {name="Ragefire Chasm or Hall of Thanes", low=13, high=18, aliases={"Ragefire Chasm","Hall of Thanes"}},
    {name="Ruins of Lordaeron", low=15, high=22},
    {name="Wailing Caverns", low=15, high=24},
    {name="The Deadmines", low=17, high=26, aliases={"Deadmines"}},
    {name="Shadowfang Keep", low=20, high=30, assetIDs={4275}},
    {name="Excavation Site: Wetlands", low=24, high=29},
    {name="Blackfathom Deeps", low=24, high=32},
    {name="The Stockade", low=24, high=32, aliases={"Stormwind Stockade","The Stormwind Stockade"}},
    {name="Gnomeregan", low=29, high=38},
    {name="Razorfen Kraul", low=29, high=38},
    {name="Scarlet Monastery", low=26, high=45},
    {name="Scarlet Monastery: Graveyard", low=26, high=36, aliases={"Graveyard"}},
    {name="Scarlet Monastery: Library", low=29, high=39, aliases={"Library"}},
    {name="Scarlet Monastery: Armory", low=32, high=42, aliases={"Armory"}},
    {name="Scarlet Monastery: Cathedral", low=35, high=45, aliases={"Cathedral"}},
    {name="Razorfen Downs", low=37, high=46},
    {name="Uldaman", low=41, high=51},
    {name="Zul'Farrak", low=44, high=54},
    {name="Maraudon", low=46, high=55},
    {name="Sunken Temple", low=50, high=60, aliases={"Temple of Atal'Hakkar","The Temple of Atal'Hakkar"}},
    {name="Blackrock Depths", low=52, high=60},
    {name="Lower Blackrock Spire", low=55, high=60, aliases={"Blackrock Spire"}},
    {name="Upper Blackrock Spire", low=58, high=60},
    {name="Dire Maul", low=55, high=60, aliases={"Dire Maul East","Dire Maul West","Dire Maul North"}},
    {name="Scholomance", low=58, high=60},
    {name="Stratholme", low=58, high=60},
    {name="City of Dalaran", low=28, high=33, aliases={"Dalaran"}},
    {name="The Drowned City", low=35, high=40},
    {name="Krol'dok Stronghold", low=40, high=45},
    {name="Alcaz Prison", low=48, high=53},
    {name="Blackmaw Hold", low=55, high=60},
    {name="The Shaper's Terrace", low=58, high=60, aliases={"Shaper's Terrace"}},
}
-- END GENERATED legacy-dungeons
-- Names are compared without case, punctuation or a leading "The".
local function dungeonKey(name)
    if not label(name) then return end
    local key = name:lower():gsub("\226\128\153", ""):gsub("'", ""):gsub("[^%w]+", " "):gsub("^%s+", ""):gsub("%s+$", "")
    return (key:gsub("^the ", ""))
end
local dungeonsByKey, dungeonsByAsset = {}, {}
for _,row in ipairs(ns.legacyDungeonData or {}) do
    for _,name in ipairs({row.name, unpack(row.aliases or {})}) do
        local key = dungeonKey(name)
        if key and not dungeonsByKey[key] then dungeonsByKey[key] = row end
    end
    -- Stable asset aliases are for matching localized criteria, not eligibility.
    for _,id in ipairs(row.assetIDs or {}) do dungeonsByAsset[id] = row end
end
function ns.legacyDungeonFor(criterion)
    if type(criterion) ~= "table" then return end
    return dungeonsByAsset[criterion.assetID] or dungeonsByKey[dungeonKey(criterion.name)]
end
-- Build a display-only ledger. Only challenges are shared, never perk ranks or points.
-- A recorded completion wins over an older alt's missing flag, just as on the PC.
function ns.accountLegacy(current, characters)
    local own = current and current.legacy
    local roster = {current}
    if type(own) ~= "table" then return nil, roster end
    for _, alt in pairs(characters or {}) do
        if type(own.hardcore)=="boolean" and alt ~= current and type(alt)=="table" and type(alt.legacy)=="table"
            and alt.legacy.hardcore == own.hardcore and label(alt.name) then
            roster[#roster+1] = alt
        end
    end
    local function stamp(c) return c.legacy.challengeCapturedAt or c.legacy.capturedAt or 0 end
    table.sort(roster, function(a,b)
        if stamp(a) ~= stamp(b) then return stamp(a) > stamp(b) end
        return (a.name or "") < (b.name or "")
    end)
    local result = {allocations=own.allocations, pointBudget=own.pointBudget, challenges={}}
    local groups = {}
    for _, c in ipairs(roster) do
        for _, entry in ipairs(c.legacy.challenges or {}) do
            local key = entry.id == 64016 and 62031 or entry.id
            if not groups[key] then
                local copy = {id=key, name=entry.name, points=entry.points, category=entry.category,
                    complete=entry.complete, criteria={}}
                groups[key] = {row=copy, seen={}}
                result.challenges[#result.challenges+1] = copy
                if not result.challengeCapturedAt and stamp(c)>0 then result.challengeCapturedAt = stamp(c) end
            end
            local group = groups[key]
            if entry.complete then group.row.complete = true end
            for _, criterion in ipairs(entry.criteria or {}) do
                local dungeon = ns.legacyDungeonFor(criterion)
                local id = dungeon or (criterion.id and "id:"..criterion.id)
                    or (criterion.assetID and "asset:"..criterion.assetID) or criterion.name or criterion.index
                if not group.seen[id] then
                    local copy = {}
                    for k,v in pairs(criterion) do copy[k] = v end
                    group.seen[id] = copy
                    table.insert(group.row.criteria, copy)
                elseif criterion.complete then group.seen[id].complete = true end
            end
        end
    end
    return result, roster
end

-- Visit each confirmed missing dungeon once, then match the roster by level.
local function missingDungeons(ledger, visit)
    for _, challenge in ipairs(ledger and ledger.challenges or {}) do
        if challenge.complete ~= true then
            for _, criterion in ipairs(challenge.criteria or {}) do
                local d = criterion.complete == false and ns.legacyDungeonFor(criterion)
                if d then visit(d, challenge) end
            end
        end
    end
end

local function fits(d, level)
    return number(level, 1, 60) and level >= d.low and level <= d.high
end

function ns.legacyDungeonSuggestions(snapshot, ledger)
    local result = {}
    if not snapshot then return result end
    missingDungeons(ledger or snapshot.legacy, function(d, challenge)
        if fits(d, snapshot.level) then
            result[#result+1] = {name=d.name, low=d.low, high=d.high, challenge=challenge.name, challengeId=challenge.id}
        end
    end)
    return result
end

function ns.briefingDungeons(current, characters)
    local ledger, roster = ns.accountLegacy(current, characters)
    local runs = {}
    missingDungeons(ledger, function(d, challenge)
        local names = {}
        local here = fits(d, current.level)
        if here then names[1] = "|cff8dd3baYou|r" end
        for _, alt in ipairs(roster) do
            if alt ~= current and fits(d, alt.level) then
                names[#names+1] = (alt.name:gsub("|","||")).." L"..alt.level
            end
        end
        if #names > 0 then
            runs[#runs+1] = {dungeon=d, names=names, here=here, challengeId=challenge.id}
        end
    end)
    table.sort(runs, function(a,b)
        if a.here ~= b.here then return a.here end
        if a.dungeon.high ~= b.dungeon.high then return a.dungeon.high < b.dungeon.high end
        return a.dungeon.name < b.dungeon.name
    end)
    return runs
end

-- Criteria the game reports complete, out of all criteria (a complete challenge counts as all done).
function ns.legacyProgress(challenge)
    local criteria = type(challenge)=="table" and challenge.criteria or {}
    local done = 0
    for _,criterion in ipairs(criteria) do
        if challenge.complete==true or criterion.complete==true then done = done + 1 end
    end
    return done, #criteria
end
-- One line: committed points per tree and the observed budget. Nil when nothing is known.
-- One line on the points, then the points per tree, points spent and the budget.
function ns.legacyPointSummary(legacy)
    if type(legacy)~="table" then return end
    local trees, spent = {Adventure=0, Professions=0, Resourcefulness=0}, nil
    if type(legacy.allocations)=="table" then
        spent = 0
        for _,row in ipairs(legacy.allocations) do
            if type(row.rank)=="number" then
                spent = spent + row.rank
                if trees[row.tree] then trees[row.tree] = trees[row.tree] + row.rank end
            end
        end
    end
    local budget = legacy.pointBudget
    if spent==nil and budget==nil then return end
    local head = spent==nil and ("Legacy points · budget "..budget.." · allocation not observed")
        or budget and ("Legacy points · "..spent.."/"..budget.." spent"..(budget>spent and (" · "..(budget-spent).." free") or ""))
        or ("Legacy points · "..spent.." spent")
    if spent==nil then return head end
    return head, "Adventure "..trees.Adventure.." · Professions "..trees.Professions.." · Resourcefulness "..trees.Resourcefulness, spent, budget
end
function ns.observeLegacy(at)
    if not number(at,1,9007199254740991) or type(C_Traits) ~= "table" then return end
    local ids = legacyConstants()
    local challenges = challengeRows(C_Traits, ids)
    local ranks = allocations(C_Traits, ids)
    if not challenges and not ranks then return end
    local result = {capturedAt=at, challenges=challenges, allocations=ranks}
    local treeID, factionID = ids.LEGACY_TREE_PROFESSIONS_ID, ids.LEGACY_REWARD_TRACK_FACTION_ID
    if number(treeID,1,2147483647) and number(factionID,1,2147483647) and type(C_MajorFactions)=="table" then
        local config=get(C_Traits.GetConfigIDByTreeID,treeID)
        if number(config,1,2147483647) then
            local max=field(field(get(C_Traits.GetTreeCurrencyInfo,config,treeID,true),1),"maxQuantity")
            local earned=get(C_MajorFactions.GetCurrentRenownLevel,factionID)
            if number(max,0,100) and number(earned,0,100) then result.pointBudget=math.min(max,earned) end
        end
    end
    if challenges then result.challengeCapturedAt=at end
    if ranks then result.allocationCapturedAt=at end
    local mode
    if type(C_GameRules)=="table" then mode = get(C_GameRules.IsHardcoreActive) end
    if boolean(mode) then result.hardcore = mode end
    return result
end
