-- FCC: read-only character snapshots, no network or gameplay actions.
local ADDON = ...
local VERSION, SCHEMA = "0.1.2", 2
local frame = CreateFrame("Frame")
local ready, loggedIn = false, false
local loginGeneration, startupRetryStarted = 0, false
local startupRetryDelays = {0.25, 1, 3}
local function say(s) print("|cffd9bc79FCC|r: " .. s) end
local function isSecret(v)
    return type(issecretvalue) == "function" and issecretvalue(v)
end
-- Every returned value is checked before comparing or storing it.
local function plain(v)
    if isSecret(v) then return nil end
    local t = type(v)
    if t == "string" or t == "number" or t == "boolean" then return v end
end
local function read(fn, ...)
    if type(fn) ~= "function" then return false end
    local ok, a,b,c,d,e,f,g = pcall(fn,...)
    if not ok then return false end
    if type(issecretvalue) == "function" and (issecretvalue(a) or issecretvalue(b) or issecretvalue(c) or issecretvalue(d) or issecretvalue(e) or issecretvalue(f) or issecretvalue(g)) then return false end
    return true,plain(a),plain(b),plain(c),plain(d),plain(e),plain(f),plain(g)
end
local function value(fn,...)
    local ok,v = read(fn,...)
    if ok then return v end
end
local function numeric(v)
    if type(v) == "number" and v >= 0 and v < math.huge then return v end
end
local function namePart(v)
    return type(v) == "string" and v:find("%S") ~= nil
end
local function readName(fn)
    if type(fn) ~= "function" then return nil, "missing" end
    local ok, first, surname = pcall(fn, "player")
    if not ok then return nil, "error" end
    if isSecret(first) or isSecret(surname) then return nil, "restricted" end
    if not namePart(first) then return nil, "incomplete" end

    -- Forever can return a joined name in the first result.
    local nameConstants = Constants and Constants.CharacterNameSeparatorConsts
    local separator = nameConstants and nameConstants.CHARACTERNAME_SURNAME_SEPARATOR
    if type(separator) ~= "string" or separator == "" then separator = " " end
    local start, finish = first:find(separator, 1, true)
    if start then
        local joinedSurname = first:sub(finish + 1)
        if surname ~= nil and surname ~= "" and surname ~= joinedSurname then
            return nil, "incomplete"
        end
        first, surname = first:sub(1, start - 1), joinedSurname
    end
    if not namePart(first) or not namePart(surname) or surname:find(separator, 1, true) then
        return nil, "incomplete"
    end

    -- Both exact components identify a character on a regional account.
    local key = "name:" .. #first .. ":" .. first .. surname
    return {key=key, firstName=first, surname=surname}, "ok"
end
local function FCCConnectedIdentity(identity)
    local realm = value(GetRealmName)
    if namePart(realm) then
        identity.realm = realm
        identity.legacyKey = identity.key
        identity.key = "realm:" .. #realm .. ":" .. realm .. identity.key
    end
end
local function characterIdentity()
    local identity, unmodifiedStatus = readName(UnitNameUnmodified)
    if identity or unmodifiedStatus == "restricted" then
        if identity then FCCConnectedIdentity(identity) end
        return identity, unmodifiedStatus, "not needed"
    end
    local nameStatus
    identity, nameStatus = readName(UnitName)
    if identity then FCCConnectedIdentity(identity) end
    return identity, unmodifiedStatus, nameStatus
end
-- Ignore secondary slots, including restricted values in those slots.
local function primarySlots()
    local first, second = GetProfessions()
    return first, second
end
local function professions()
    local ok,p1,p2 = read(primarySlots)
    if not ok or type(GetProfessionInfo) ~= "function" then return nil,"unavailable" end
    -- On Forever these slots can both be nil before character data arrives.
    -- There is no verified signal that distinguishes that from an untrained character.
    if p1 == nil and p2 == nil then return nil,"pending" end
    local result = {}
    for i=1,2 do
        local p = p1
        if i==2 then p=p2 end
        if p ~= nil then
            local success,name,_,rank,maxRank,_,_,skillID = read(GetProfessionInfo,p)
            if not success or type(name) ~= "string" or not numeric(rank) or not numeric(maxRank) then
                return nil,"incomplete"
            end
            result[#result+1] = {name=name,rank=rank,maxRank=maxRank,skillLineID=numeric(skillID)}
        end
    end
    return result,"ok"
end
local function snapshot(identity)
    if not ready or not loggedIn then return false,"not ready" end
    if not identity then return false,"identity unavailable" end
    local level=numeric(value(UnitLevel,"player"))
    if not level or level<1 then return false,"level unavailable" end
    local _,className,classFile=read(UnitClass,"player")
    local _,raceName,raceFile=read(UnitRace,"player")
    local _,rested=read(GetXPExhaustion)
    -- nil is kept as unknown rather than guessing a rested amount.
    local profs,profStatus=professions()
    local row={
        name=identity.firstName .. " " .. identity.surname,
        firstName=identity.firstName,surname=identity.surname,
        level=level,className=className,classFile=classFile,
        raceName=raceName,raceFile=raceFile,faction=value(UnitFactionGroup,"player"),
        xp=numeric(value(UnitXP,"player")),xpMax=numeric(value(UnitXPMax,"player")),
        restedXP=numeric(rested),isResting=value(IsResting),
        goldCopper=numeric(value(GetMoney)),capturedAt=numeric(value(time)),
        professions=profs,professionStatus=profStatus,
    }
    row.realm = identity.realm
    local _, version, build = read(GetBuildInfo)
    if type(version) == "string" and type(build) == "string" and build:match("^%d+$") then
        row.gameBuild = version .. "." .. build
    end
    if type(GetInventoryItemID) == "function" then
        local equipped = {}
        for slot=1,19 do
            local itemID = numeric(value(GetInventoryItemID, "player", slot))
            if itemID and itemID > 0 then
                equipped[#equipped+1] = {slot=slot,itemID=itemID,link=value(GetInventoryItemLink,"player",slot)}
            end
        end
        if #equipped > 0 then row.equipment = equipped end
    end
    local stats = {health=numeric(value(UnitHealthMax,"player")), crit=numeric(value(GetCritChance)), dodge=numeric(value(GetDodgeChance))}
    if next(stats) then row.stats = stats end
    -- Keep the last known professions separately if the API is not ready.
    local previous=FCCDB.characters[identity.key]
    if profs==nil and type(previous)=="table" then
        if type(previous.professions)=="table" and #previous.professions>0 then
            row.lastKnownProfessions=previous.professions
            row.lastKnownProfessionsAt=previous.capturedAt
        elseif type(previous.lastKnownProfessions)=="table" and #previous.lastKnownProfessions>0 then
            row.lastKnownProfessions=previous.lastKnownProfessions
            row.lastKnownProfessionsAt=previous.lastKnownProfessionsAt
        end
    end
    FCCDB.characters[identity.key]=row
    if FCCAdvisor then FCCAdvisor.setCharacter(identity) end
    return true,row
end
local function captureStartup()
    local ok,row = snapshot(characterIdentity())
    return ok and row.professionStatus=="ok" and row.restedXP~=nil
end
local function retryStartup(generation, attempt)
    if generation~=loginGeneration or not ready or not loggedIn then return end
    local delay = startupRetryDelays[attempt]
    local after = type(C_Timer)=="table" and C_Timer.After
    if not delay or type(after)~="function" then return end
    -- Some client builds may not expose a working optional timer.
    pcall(after,delay,function()
        if generation~=loginGeneration or not ready or not loggedIn then return end
        if not captureStartup() then retryStartup(generation,attempt+1) end
    end)
end
local function onStartupEvent()
    if not captureStartup() and not startupRetryStarted then
        startupRetryStarted=true
        retryStartup(loginGeneration,1)
    end
end
local function init()
    if FCCDB==nil then FCCDB={schemaVersion=SCHEMA,characters={}} end
    if type(FCCDB)=="table" and FCCDB.schemaVersion==1 and type(FCCDB.characters)=="table" and FCCDB.legacyCharacters==nil then
        -- Old rows have no surname, so their owners cannot safely be inferred.
        if next(FCCDB.characters) then FCCDB.legacyCharacters=FCCDB.characters end
        FCCDB.characters={}
        FCCDB.schemaVersion=SCHEMA
    end
    if type(FCCDB)~="table" or FCCDB.schemaVersion~=SCHEMA or type(FCCDB.characters)~="table" then
        say("Unsupported saved data; no changes made.")
        return
    end
    ready=true
end
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("PLAYER_LOGOUT")
-- Optional events may differ across clients.
for _,event in ipairs({"PLAYER_LEVEL_UP","PLAYER_XP_UPDATE","UPDATE_EXHAUSTION","PLAYER_MONEY","PLAYER_UPDATE_RESTING","SKILL_LINES_CHANGED","TRADE_SKILL_LIST_UPDATE","PLAYER_EQUIPMENT_CHANGED","PLAYER_TALENT_UPDATE"}) do
    pcall(frame.RegisterEvent,frame,event)
end
frame:SetScript("OnEvent",function(_,event,arg)
    if event=="ADDON_LOADED" then
        if arg==ADDON then init() end
    elseif event=="PLAYER_LOGIN" then
        loginGeneration=loginGeneration+1
        startupRetryStarted=false
        loggedIn=true
        if ready then onStartupEvent() end
    elseif event=="PLAYER_LOGOUT" then
        loginGeneration=loginGeneration+1
        if ready and loggedIn then snapshot(characterIdentity()) end
        loggedIn=false
    elseif event=="PLAYER_ENTERING_WORLD" then
        if ready and loggedIn then onStartupEvent() end
    elseif ready and loggedIn and (event~="PLAYER_XP_UPDATE" or plain(arg)=="player") then
        snapshot(characterIdentity())
    end
end)
SLASH_FCC1="/fcc"
SlashCmdList.FCC=function(msg)
    local identity, unmodifiedStatus, nameStatus = characterIdentity()
    if FCCAdvisor and FCCAdvisor.command(msg, identity) then return end
    local ok,row=snapshot(identity)
    if type(msg)=="string" and msg:match("^%s*debug%s*$") then
        local _,version,build,_,interface=read(GetBuildInfo)
        say("client "..tostring(version).." build "..tostring(build).." / interface "..tostring(interface))
        say("identity: UnitNameUnmodified="..unmodifiedStatus.."; UnitName="..nameStatus)
        say("snapshot: "..(ok and "updated in memory" or row))
        if ok then
            say("professions: "..row.professionStatus.."; rested XP: "..tostring(row.restedXP))
            if row.professions then
                for _,p in ipairs(row.professions) do say(p.name.." "..p.rank.."/"..p.maxRank) end
            end
        end
    elseif not ok then
        say(row)
    else
        local count=0
        for _ in pairs(FCCDB.characters) do count=count+1 end
        say("v"..VERSION.." | "..row.name.." L"..row.level.." | "..count.." characters. /reload to flush data.")
    end
end
