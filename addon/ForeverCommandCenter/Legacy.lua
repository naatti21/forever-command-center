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
local dungeonBands = {
    ["Ragefire Chasm or Hall of Thanes"] = {13,18},
    ["Ruins of Lordaeron"] = {15,22},
    ["Wailing Caverns"] = {15,24},
    ["The Deadmines"] = {17,26},
    ["Shadowfang Keep"] = {20,30},
    ["Excavation Site: Wetlands"] = {24,29},
}
-- Stable asset aliases are for matching localized criteria, not eligibility.
local dungeonCriteriaByAsset = {[4275]="Shadowfang Keep"}
function ns.legacyDungeonSuggestions(snapshot)
    local result = {}
    local level = snapshot and snapshot.level
    if not number(level, 1, 60) then return result end
    for _,challenge in ipairs(snapshot.legacy and snapshot.legacy.challenges or {}) do
        if challenge.complete ~= true and (challenge.id==62031 or challenge.id==64016) then
            for _,criterion in ipairs(challenge.criteria or {}) do
                local name = dungeonCriteriaByAsset[criterion.assetID] or criterion.name
                local band = dungeonBands[name]
                if band and criterion.complete==false and level>=band[1] and level<=band[2] then
                    result[#result+1]={name=name, low=band[1], high=band[2], challenge=challenge.name}
                end
            end
        end
    end
    return result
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
