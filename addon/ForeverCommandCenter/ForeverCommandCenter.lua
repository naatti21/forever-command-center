-- FCC v0.1.0: read-only character snapshots, no network or gameplay actions.
local ADDON = ...
local VERSION, SCHEMA = "0.1.0", 1
local frame = CreateFrame("Frame")
local ready, loggedIn = false, false
local function say(s) print("|cffd9bc79FCC|r: " .. s) end
-- Every returned value is checked before comparing or storing it.
local function plain(v)
    if type(issecretvalue) == "function" and issecretvalue(v) then return nil end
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
-- Ignore secondary slots, including restricted values in those slots.
local function primarySlots()
    local first, second = GetProfessions()
    return first, second
end
local function professions()
    local ok,p1,p2 = read(primarySlots)
    if not ok or type(GetProfessionInfo) ~= "function" then return nil,"unavailable" end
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
local function snapshot()
    if not ready or not loggedIn then return false,"not ready" end
    local guid=value(UnitGUID,"player")
    local name=value(UnitName,"player")
    local realm=value(GetRealmName)
    if type(guid)~="string" or guid=="" or type(name)~="string" or name=="" or type(realm)~="string" or realm=="" then
        return false,"identity unavailable"
    end
    local level=numeric(value(UnitLevel,"player"))
    if not level or level<1 then return false,"level unavailable" end
    local _,className,classFile=read(UnitClass,"player")
    local _,raceName,raceFile=read(UnitRace,"player")
    local _,rested=read(GetXPExhaustion)
    -- nil is kept as unknown rather than guessing a rested amount.
    local profs,profStatus=professions()
    local row={
        name=name,realm=realm,level=level,className=className,classFile=classFile,
        raceName=raceName,raceFile=raceFile,faction=value(UnitFactionGroup,"player"),
        xp=numeric(value(UnitXP,"player")),xpMax=numeric(value(UnitXPMax,"player")),
        restedXP=numeric(rested),isResting=value(IsResting),
        goldCopper=numeric(value(GetMoney)),capturedAt=numeric(value(time)),
        professions=profs,professionStatus=profStatus,
    }
    -- Keep the last known professions separately if the API is not ready.
    local previous=FCCDB.characters[guid]
    if profs==nil and type(previous)=="table" then
        row.lastKnownProfessions=previous.professions or previous.lastKnownProfessions
        row.lastKnownProfessionsAt=previous.professions and previous.capturedAt or previous.lastKnownProfessionsAt
    end
    FCCDB.characters[guid]=row
    return true,row
end
local function init()
    if FCCDB==nil then FCCDB={schemaVersion=SCHEMA,characters={}} end
    if type(FCCDB)~="table" or FCCDB.schemaVersion~=SCHEMA or type(FCCDB.characters)~="table" then
        say("Unsupported saved data; no changes made.")
        return
    end
    ready=true
end
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_LOGOUT")
-- Optional events may differ across clients.
for _,event in ipairs({"PLAYER_LEVEL_UP","PLAYER_XP_UPDATE","UPDATE_EXHAUSTION","PLAYER_MONEY","PLAYER_UPDATE_RESTING","SKILL_LINES_CHANGED","TRADE_SKILL_LIST_UPDATE"}) do
    pcall(frame.RegisterEvent,frame,event)
end
frame:SetScript("OnEvent",function(_,event,arg)
    if event=="ADDON_LOADED" then
        if arg==ADDON then init() end
    elseif event=="PLAYER_LOGIN" then
        loggedIn=true
        snapshot()
    elseif event=="PLAYER_LOGOUT" then
        snapshot()
        loggedIn=false
    elseif ready and (event~="PLAYER_XP_UPDATE" or plain(arg)=="player") then
        snapshot()
    end
end)
SLASH_FCC1="/fcc"
SlashCmdList.FCC=function(msg)
    local ok,row=snapshot()
    if not ok then say(row); return end
    if msg=="debug" then
        local _,version,build,_,interface=read(GetBuildInfo)
        say("client "..tostring(version).." build "..tostring(build).." / interface "..tostring(interface))
        say("professions: "..row.professionStatus.."; rested XP: "..tostring(row.restedXP))
        if row.professions then
            for _,p in ipairs(row.professions) do say(p.name.." "..p.rank.."/"..p.maxRank) end
        end
    else
        local count=0
        for _ in pairs(FCCDB.characters) do count=count+1 end
        say("v"..VERSION.." | "..row.name.." L"..row.level.." | "..count.." characters. /reload to flush data.")
    end
end
