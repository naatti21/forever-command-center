local _, ns = ...
if not ns then return end

local function safe(value)
    if type(issecretvalue) == "function" and issecretvalue(value) then return nil end
    return value
end

local function call(fn, ...)
    if type(fn) ~= "function" then return nil end
    local ok, value = pcall(fn, ...)
    if ok then return safe(value) end
end

local function integer(value, low, high)
    return type(value) == "number" and value >= low and value <= high and value % 1 == 0
end

function ns.itemID(link)
    local id = type(link) == "string" and tonumber(link:match("|Hitem:(%d+)[:|]"))
    if integer(id, 1, 2147483647) then return id end
end

function ns.readQuests()
    local api = C_QuestLog
    if type(api)~="table" then return end
    local count=call(api.GetNumQuestLogEntries)
    if not integer(count,0,200) or type(api.GetInfo)~="function" then return end
    local quests, seen={}, {}
    for index=1,count do
        local info=call(api.GetInfo,index)
        if type(info)=="table" and safe(info.isHeader)==false then
            local id=safe(info.questID)
            if integer(id,1,2147483647) and not seen[id] then
                seen[id]=true
                local ready=call(api.ReadyForTurnIn,id)
                quests[#quests+1]={id=id,ready=type(ready)=="boolean" and ready or nil}
                if ready==false then quests[#quests].ready=false end
            end
        end
    end
    return quests
end

function ns.itemVariants(link, id)
    if type(link) ~= "string" then return end
    local item = link:match("|Hitem:([^|]+)|h")
    if not item then return end
    local fields = {}
    for field in (item .. ":"):gmatch("([^:]*):") do fields[#fields + 1] = field end
    if tonumber(fields[1]) ~= id then return end
    local enchant, suffix = tonumber(fields[2]), tonumber(fields[7])
    return integer(enchant, 0, 2147483647) and enchant or nil,
           integer(suffix, -2147483648, 2147483647) and suffix or nil
end

function ns.readTalents()
    if call(InCombatLockdown) then return nil, "deferred" end
    if not C_ClassTalents or not C_Traits then return nil, "unavailable" end
    local config = call(C_ClassTalents.GetActiveConfigID)
    if not integer(config, 1, 2147483647) then return nil, "unavailable" end
    local info = call(C_Traits.GetConfigInfo, config)
    local trees = type(info) == "table" and safe(info.treeIDs)
    if type(trees) ~= "table" or #trees == 0 or #trees > 12 then return nil, "unavailable" end
    local rows, visited = {}, {}
    for i = 1, #trees do
        local tree = safe(trees[i])
        local ids = integer(tree, 1, 2147483647) and call(C_Traits.GetTreeNodes, tree)
        if type(ids) ~= "table" or #ids == 0 or #ids > 600 then return nil, "incomplete" end
        for j = 1, #ids do
            local id = safe(ids[j])
            if not integer(id, 1, 2147483647) then return nil, "incomplete" end
            if not visited[id] then
                visited[id] = true
                local node = call(C_Traits.GetNodeInfo, config, id)
                if type(node) ~= "table" then return nil, "incomplete" end
                local rank = safe(node.activeRank)
                if rank == nil then rank = safe(node.currentRank) end
                if not integer(rank, 0, 100) then return nil, "incomplete" end
                if rank > 0 then
                    local active, entries = safe(node.activeEntry), safe(node.entryIDs)
                    local entry = type(active) == "table" and safe(active.entryID) or nil
                    if not entry and type(entries) == "table" and #entries == 1 then entry = safe(entries[1]) end
                    if not integer(entry, 1, 2147483647) then return nil, "incomplete" end
                    local e = call(C_Traits.GetEntryInfo, config, entry)
                    local definition = type(e) == "table" and safe(e.definitionID)
                    local d = integer(definition, 1, 2147483647) and call(C_Traits.GetDefinitionInfo, definition)
                    local spell = type(d) == "table" and safe(d.spellID)
                    if not integer(spell, 1, 2147483647) then return nil, "incomplete" end
                    local name = C_Spell and call(C_Spell.GetSpellName, spell)
                    rows[#rows + 1] = {nodeID=id, spellID=spell, rank=rank, name=type(name) == "string" and name or nil}
                    if #rows > 200 then return nil, "incomplete" end
                end
            end
        end
    end
    table.sort(rows, function(a,b) return a.nodeID < b.nodeID end)
    return rows, "ok", config
end
