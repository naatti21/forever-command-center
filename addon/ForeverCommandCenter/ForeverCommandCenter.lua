-- FCC: read-only character snapshots, no network or gameplay actions.
local ADDON, ns = ...
local VERSION, SCHEMA = "0.27.0", 2
local frame = CreateFrame("Frame")
local ready, loggedIn = false, false
local talentRows, talentStatus, talentConfigID
local legacyObservation, legacyPending, questRows
local loginGeneration, startupRetryStarted = 0, false
local bankOpen, tradeWindow, inventoryPending, bankCapture, bagsCapture, recipeReads = false, nil, false, nil, nil, {}
local startupRetryDelays = {0.25, 1, 3}
local PRIMARY_PROFESSIONS = {Alchemy=true, Blacksmithing=true, Enchanting=true, Engineering=true, Leatherworking=true,
    Tailoring=true, Herbalism=true, Mining=true, Skinning=true}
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
-- The talent plan reads the character key to find this character's plan from the app.
if type(ns) == "table" then ns.characterIdentity = characterIdentity end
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
            if not success or type(name) ~= "string" or name == "" or not numeric(rank) or not numeric(maxRank)
                    or maxRank < 1 or rank > maxRank then
                return nil,"incomplete"
            end
            result[#result+1] = {name=name,rank=rank,maxRank=maxRank,skillLineID=numeric(skillID)}
        end
    end
    return result,"ok"
end
-- Achievements and allocations can become available on different frames after a reload.
-- Retain each dated observation only for this character and a confirmed matching ruleset.
-- Keep it separate from the live response so startup retries still request missing data.
local function mergedLegacy(previous)
    local old = type(previous) == "table" and previous.legacy
    local live = legacyObservation
    if not live then return old or nil end
    if type(old) ~= "table" or type(live.hardcore) ~= "boolean" or live.hardcore ~= old.hardcore then return live end
    local result = {}
    for key, v in pairs(live) do result[key] = v end
    if not result.challenges and old.challenges then
        result.challenges, result.challengeCapturedAt = old.challenges, old.challengeCapturedAt or old.capturedAt
    end
    if not result.allocations and old.allocations then
        result.allocations, result.allocationCapturedAt = old.allocations, old.allocationCapturedAt or old.capturedAt
    end
    return result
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
    if row.xp and row.xpMax and row.xpMax > 0 and row.xp >= row.xpMax then
        row.xp, row.xpMax = nil, nil
    end
    -- While the game logs a character out it reports XP 0/0, no rested pool, zero stats and
    -- empty bags. Such a capture must not replace what was measured a moment earlier.
    local previousRow = FCCDB.characters[identity.key]
    if level < 60 and row.xpMax == 0 then
        if type(previousRow) == "table" then
            previousRow.legacy = mergedLegacy(previousRow)
            return false, "logging out"
        end
        row.xp, row.xpMax = nil, nil
    end
    row.activeFormID = numeric(value(GetShapeshiftFormID))
    row.realm = identity.realm
    local _, version, build = read(GetBuildInfo)
    if type(version) == "string" and type(build) == "string" and build:match("^%d+$") then
        row.gameBuild = version .. "." .. build
    end
    if type(GetInventoryItemID) == "function" or (ns and type(GetInventoryItemLink) == "function") then
        local equipped = {}
        for slot=1,19 do
            local link = value(GetInventoryItemLink,"player",slot)
            local linkID = ns and ns.itemID(link)
            local itemID = numeric(value(GetInventoryItemID, "player", slot))
            if (not itemID or itemID == 0) and linkID then itemID = linkID end
            if itemID and itemID > 0 then
                if linkID and itemID ~= linkID then link = nil end
                local item = {slot=slot,itemID=itemID,link=link}
                if ns then item.enchantID, item.suffixID = ns.itemVariants(link, itemID) end
                equipped[#equipped+1] = item
            end
        end
        if #equipped > 0 then row.equipment = equipped end
    end
    local stats = {health=numeric(value(UnitHealthMax,"player")), crit=numeric(value(GetCritChance)), dodge=numeric(value(GetDodgeChance))}
    for i, key in ipairs({"strength", "agility", "stamina", "intellect", "spirit"}) do
        local _, _, effective = read(UnitStat, "player", i)
        stats[key] = numeric(effective)
    end
    if next(stats) then row.stats = stats end
    if ns then
        if talentStatus == nil or talentStatus == "deferred" then talentRows, talentStatus, talentConfigID = ns.readTalents() end
        row.talents, row.talentStatus, row.talentConfigID = talentRows, talentStatus, talentConfigID
    end
    -- Keep the last known professions separately if the API is not ready.
    local previous=FCCDB.characters[identity.key]
    if type(previous)=="table" then
        if row.equipment == nil then
            row.lastKnownEquipment = previous.equipment or previous.lastKnownEquipment
            row.lastKnownEquipmentAt = previous.equipment and previous.capturedAt or previous.lastKnownEquipmentAt
        end
        if row.restedXP == nil then
            row.lastKnownRestedXP = previous.restedXP or previous.lastKnownRestedXP
            row.lastKnownRestedXPAt = previous.restedXP and previous.capturedAt or previous.lastKnownRestedXPAt
        end
    end
    if profs==nil and type(previous)=="table" then
        if type(previous.professions)=="table" and #previous.professions>0 then
            row.lastKnownProfessions=previous.professions
            row.lastKnownProfessionsAt=previous.capturedAt
        elseif type(previous.lastKnownProfessions)=="table" and #previous.lastKnownProfessions>0 then
            row.lastKnownProfessions=previous.lastKnownProfessions
            row.lastKnownProfessionsAt=previous.lastKnownProfessionsAt
        end
    end
    row.legacy = mergedLegacy(previous)
    if questRows==nil and ns and ns.readQuests then questRows=ns.readQuests() end
    row.quests=questRows
    -- Bags, bank (only while its window is open) and the open profession window's recipes.
    -- A reader that gets no answer keeps the previous capture.
    if ns and ns.readBags then
        local now, last = numeric(value(time)), type(previous)=="table" and previous or {}
        row.bags = ns.readBags(now) or last.bags
        row.bank = bankCapture or last.bank
        local recipes = last.recipes
        for _, capture in pairs(recipeReads) do recipes = ns.mergeRecipes(recipes, capture) end
        -- A primary profession the game confirms is no longer learned (unlearned or swapped)
        -- takes its recipes with it. Secondary skills (Cooking, First Aid) are not in this list.
        if profStatus == "ok" and type(profs) == "table" and type(recipes) == "table" then
            local learned, kept = {}, {}
            for _, p in ipairs(profs) do learned[p.name] = true end
            for name, entry in pairs(recipes) do
                if learned[name] or not PRIMARY_PROFESSIONS[name] then kept[name] = entry end
            end
            recipes = next(kept) and kept or nil
        end
        row.recipes = recipes
        recipeReads = {}
    end
    FCCDB.characters[identity.key]=row
    if ns and ns.updateSnapshot then ns.updateSnapshot(row) end
    if FCCAdvisor then FCCAdvisor.setCharacter(identity) end
    return true,row
end
local function captureLegacy()
    if ns and ns.observeLegacy then
        local ok,obs = pcall(ns.observeLegacy,value(time))
        if ok and obs then legacyObservation = obs end
    end
end
local function captureStartup()
    if talentStatus == "unavailable" or talentStatus == "incomplete" then talentStatus = nil end
    local pending = ns and ns.observeLegacy
    if pending and (not legacyObservation or not legacyObservation.challenges or not legacyObservation.allocations) then captureLegacy() end
    local ok,row = snapshot(characterIdentity())
    return ok and row.professionStatus=="ok" and (row.level>=60 or row.restedXP~=nil)
        and (not pending or (legacyObservation and legacyObservation.challenges and legacyObservation.allocations))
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
-- WoW writes SavedVariables only on /reload, logout or exit, so the desktop and phone apps see game data
-- from the last of those. Sync reloads the UI to write it now; auto-sync does so only while the player is
-- away (AFK) in a rest area, out of combat and outside instances, at most once per AUTO_SYNC_AGE.
-- Without the addon namespace (specs), these helpers still work through syncApi.
local syncApi = ns or {}
local AUTO_SYNC_AGE, SYNC_REMINDER_GAP = 30*60, 60*60
local loadedAt = (type(GetTime)=="function" and GetTime()) or 0
local lastReminder, autoSyncTried
local function unsavedSeconds()
    local now = value(GetTime)
    return now and math.max(0, now-loadedAt) or 0
end
local function minutesText(seconds)
    local m = math.floor(seconds/60+0.5)
    return m < 90 and (m.." min") or (math.floor(m/60+0.5).." h")
end
local function syncBlocked()
    if value(InCombatLockdown) then return "Sync waits until combat ends." end
    if type(ReloadUI)~="function" then return "This client cannot reload the UI; log out to save." end
end
function syncApi.syncNow()
    local blocked = syncBlocked()
    if blocked then say(blocked); return false end
    if not ready or not loggedIn then say("Character data is not ready. Try Sync again in a moment."); return false end
    pcall(captureLegacy)
    local ok, captured = pcall(snapshot, characterIdentity())
    if not ok or not captured then
        say("Could not read your character. Previous save kept. Try Sync again.")
        return false
    end
    ReloadUI()
    return true
end
function syncApi.syncStatus()
    local age = unsavedSeconds()
    local auto = not (type(FCCDB)=="table" and FCCDB.autoSync==false)
    return age, auto, ("UI loaded "..minutesText(age).." ago. Check the last sync in the app.")
end
function syncApi.autoSyncDue()
    if not ready or not loggedIn or (type(FCCDB)=="table" and FCCDB.autoSync==false) then return false end
    if unsavedSeconds() < AUTO_SYNC_AGE or syncBlocked() then return false end
    if not value(UnitIsAFK, "player") or not value(IsResting) then return false end
    if value(UnitIsDeadOrGhost, "player") then return false end
    if value(IsInInstance) then return false end
    -- The focus is a frame, which value() filters out, so test for it directly: typing blocks a reload.
    if type(GetCurrentKeyBoardFocus)=="function" then
        local ok, focus = pcall(GetCurrentKeyBoardFocus)
        if not ok or focus ~= nil then return false end
    end
    return true
end
local function autoSyncTick()
    -- A reload that worked restarts this file, so a second try in one session means the client refused it.
    if not autoSyncTried and syncApi.autoSyncDue() then
        autoSyncTried = true
        say("Auto-sync: saving game data for the desktop and phone apps (/fcc autosync off to stop).")
        syncApi.syncNow()
        return
    end
    -- Entering town with old data: remind once an hour, never in combat.
    local age = unsavedSeconds()
    if ready and loggedIn and age >= SYNC_REMINDER_GAP and value(IsResting) and not syncBlocked()
            and (not lastReminder or unsavedSeconds()-lastReminder >= SYNC_REMINDER_GAP) then
        lastReminder = unsavedSeconds()
        say("UI loaded "..minutesText(age).." ago. Click Sync in the FCC window (minimap button) to save it now; the UI reloads.")
    end
end
do
    local ticker = type(C_Timer)=="table" and C_Timer.NewTicker
    if type(ticker)=="function" then pcall(ticker, 60, autoSyncTick) end
end
frame:RegisterEvent("ADDON_LOADED")
frame:RegisterEvent("PLAYER_LOGIN")
frame:RegisterEvent("PLAYER_ENTERING_WORLD")
frame:RegisterEvent("PLAYER_LOGOUT")
-- Optional events may differ across clients.
local legacyEvents = {ACHIEVEMENT_EARNED=true, CRITERIA_UPDATE=true, CRITERIA_EARNED=true}
pcall(frame.RegisterEvent,frame,"QUEST_LOG_UPDATE")
local talentEvents = {PLAYER_TALENT_UPDATE=true, TRAIT_CONFIG_UPDATED=true, ACTIVE_PLAYER_SPECIALIZATION_CHANGED=true}
for _,event in ipairs({"PLAYER_LEVEL_UP","PLAYER_XP_UPDATE","UPDATE_EXHAUSTION","PLAYER_MONEY","PLAYER_UPDATE_RESTING","SKILL_LINES_CHANGED","PLAYER_EQUIPMENT_CHANGED","PLAYER_TALENT_UPDATE","TRAIT_CONFIG_UPDATED","ACTIVE_PLAYER_SPECIALIZATION_CHANGED","PLAYER_REGEN_ENABLED","ACHIEVEMENT_EARNED","CRITERIA_UPDATE","CRITERIA_EARNED"}) do
    pcall(frame.RegisterEvent,frame,event)
end
-- Bags, bank and profession windows change often while playing: save at most every 2 seconds.
local inventoryEvents = {BAG_UPDATE_DELAYED=true, PLAYERBANKSLOTS_CHANGED=true, TRADE_SKILL_LIST_UPDATE=true, CRAFT_UPDATE=true}
local windowEvents = {BANKFRAME_OPENED="bank", BANKFRAME_CLOSED="bank", TRADE_SKILL_SHOW="trade", TRADE_SKILL_CLOSE="trade", CRAFT_SHOW="craft", CRAFT_CLOSE="craft"}
for event in pairs(inventoryEvents) do pcall(frame.RegisterEvent,frame,event) end
for event in pairs(windowEvents) do pcall(frame.RegisterEvent,frame,event) end
-- The bank is readable only while its window is open, so read it at once on every change
-- instead of in the delayed snapshot (which may run after the window closed).
-- Bags are read at the same moment, so a bank transfer is never counted twice or lost.
local function readBagsNow()
    if ns and ns.readBags then
        local capture = ns.readBags(numeric(value(time)))
        if capture then bagsCapture = capture end
    end
end
local function readBankNow()
    if bankOpen and ns and ns.readBank then
        local capture = ns.readBank(numeric(value(time)))
        if capture then bankCapture = capture; readBagsNow() end
    end
end
-- Profession windows likewise: read while open and keep the newest read per profession until saved.
local function readRecipesNow()
    if tradeWindow and ns and ns.readRecipes then
        local capture = ns.readRecipes(tradeWindow, numeric(value(time)))
        if capture and capture.profession then
            -- Merge with the pending read of this profession: a later filtered view must not drop
            -- recipes seen a moment earlier.
            local pending = recipeReads[capture.profession]
            local merged = ns.mergeRecipes(pending and {[capture.profession]=pending}, capture)
            local entry = merged and merged[capture.profession] or capture
            entry.profession = capture.profession
            recipeReads[capture.profession] = entry
        end
    end
end
local function snapshotSoon()
    if inventoryPending or not ready or not loggedIn then return end
    local generation = loginGeneration
    inventoryPending = true
    local function run()
        inventoryPending = false
        if generation==loginGeneration and ready and loggedIn then snapshot(characterIdentity()) end
    end
    local after=type(C_Timer)=="table" and C_Timer.After
    if type(after)~="function" or not pcall(after,2,run) then run() end
end
local function legacySoon()
    if not ready or not loggedIn or legacyPending then return end
    local generation=loginGeneration
    legacyPending=true
    local function refreshLegacy()
        if generation~=loginGeneration then return end
        legacyPending=nil
        if ready and loggedIn then captureLegacy(); snapshot(characterIdentity()) end
    end
    local after=type(C_Timer)=="table" and C_Timer.After
    if type(after)~="function" or not pcall(after,1,refreshLegacy) then refreshLegacy() end
end
frame:SetScript("OnEvent",function(_,event,arg)
    if windowEvents[event] then
        local opened = not event:find("CLOSE", 1, true)
        if windowEvents[event]=="bank" then
            if opened then bankOpen = true; readBankNow() else readBankNow(); bankOpen = false end
        elseif opened then tradeWindow = windowEvents[event]; readRecipesNow()
        elseif tradeWindow == windowEvents[event] then readRecipesNow(); tradeWindow = nil end
        snapshotSoon()
        return
    elseif inventoryEvents[event] then
        if bankOpen and (event=="PLAYERBANKSLOTS_CHANGED" or event=="BAG_UPDATE_DELAYED") then readBankNow()
        elseif event=="BAG_UPDATE_DELAYED" then readBagsNow() end
        if event=="TRADE_SKILL_LIST_UPDATE" or event=="CRAFT_UPDATE" then readRecipesNow() end
        if event~="PLAYERBANKSLOTS_CHANGED" or bankOpen then snapshotSoon() end
        return
    end
    if event=="ADDON_LOADED" then
        if arg==ADDON then init() end
    elseif event=="PLAYER_LOGIN" then
        loginGeneration=loginGeneration+1
        startupRetryStarted=false
        loggedIn=true
        bankOpen, tradeWindow, inventoryPending, bankCapture, bagsCapture, recipeReads = false, nil, false, nil, nil, {}
        talentStatus=nil
        legacyObservation,legacyPending,questRows=nil,nil,nil
        if ready then onStartupEvent() end
    elseif event=="PLAYER_LOGOUT" then
        loginGeneration=loginGeneration+1
        if ready and loggedIn then
            captureLegacy()
            local identity = characterIdentity()
            local previous = identity and FCCDB.characters[identity.key]
            if type(previous)=="table" then
                previous.legacy = mergedLegacy(previous)
                -- Bank and recipe reads taken while their windows were open must not wait for a timer
                -- that never runs after logout or /reload. Store them without reading the game again.
                if bankCapture then previous.bank = bankCapture end
                if bagsCapture then previous.bags = bagsCapture end
                if ns and ns.mergeRecipes then
                    for _, capture in pairs(recipeReads) do previous.recipes = ns.mergeRecipes(previous.recipes, capture) end
                end
                recipeReads = {}
                -- At logout, some APIs have already cleared gear and measured XP.
                local level = numeric(value(UnitLevel, "player"))
                -- A new level cannot be combined with the previous level's XP pool.
                if level and level >= 1 and level ~= previous.level then
                    snapshot(identity)
                end
            else
                snapshot(identity)
            end
        end
        loggedIn=false
    elseif event=="PLAYER_ENTERING_WORLD" then
        talentStatus=nil
        if ready and loggedIn then onStartupEvent() end
    elseif event=="QUEST_LOG_UPDATE" then
        questRows=nil
        if ready and loggedIn then snapshot(characterIdentity()) end
    elseif legacyEvents[event] then legacySoon()
    elseif talentEvents[event] then
        talentStatus=nil
        if ready and loggedIn then snapshot(characterIdentity()) end
        -- Legacy points are spent through the same trait system as talents.
        if event=="TRAIT_CONFIG_UPDATED" then legacySoon() end
    elseif event=="PLAYER_REGEN_ENABLED" then
        if ready and loggedIn and talentStatus=="deferred" then snapshot(characterIdentity()) end
    elseif ready and loggedIn and (event~="PLAYER_XP_UPDATE" or plain(arg)=="player") then
        snapshot(characterIdentity())
    end
end)
SLASH_FCC1="/fcc"
SlashCmdList.FCC=function(msg)
    local identity, unmodifiedStatus, nameStatus = characterIdentity()
    if FCCAdvisor and FCCAdvisor.command(msg, identity) then return end
    if ns and ns.toggle and (msg == nil or (type(msg)=="string" and msg:match("^%s*$"))) then ns.toggle(); return end
    if type(msg)=="string" and msg:match("^%s*sim%s*$") and ns and ns.importSimBuild then ns.importSimBuild(); return end
    if type(msg)=="string" and msg:match("^%s*sync%s*$") then syncApi.syncNow(); return end
    if type(msg)=="string" and msg:match("^%s*route%s*$") and ns and ns.toggleLegacyPopup then ns.toggleLegacyPopup(); return end
    local autoArg = type(msg)=="string" and msg:match("^%s*autosync%s*(%a*)%s*$")
    if autoArg then
        if autoArg=="off" then FCCDB.autoSync=false elseif autoArg=="on" then FCCDB.autoSync=nil end
        local _, auto = syncApi.syncStatus()
        say("Auto-sync is "..(auto and "on: the UI reloads to save data when you are AFK in a rest area and data is 30+ min old." or "off. The Sync button in the FCC window saves data by hand."))
        return
    end
    if type(msg)=="string" and msg:match("^%s*help%s*$") then
        for _,line in ipairs({"FCC commands:",
            "/fcc · open or close the window (also the minimap button)",
            "/fcc legacy · Legacy route and challenges · /fcc route · the small route window · /fcc import · paste a package from the app",
            "/fcc sim · paste a talent plan from the app's Talents or Simulation page (the talent window then marks the next talent)",
            "/fcc sync · save game data for the desktop and phone apps now (reloads the UI)",
            "/fcc autosync on|off · reload to save data when AFK in a rest area (default on)",
            "/fcc tooltips · item tooltip lines on or off · /fcc debug · capture details"}) do say(line) end
        return
    end
    talentStatus=nil
    if ready and loggedIn then captureLegacy() end
    local ok,row=snapshot(identity)
    if type(msg)=="string" and msg:match("^%s*legacy%s*$") and ns and ns.showSection then
        ns.showSection("Legacy")
        return
    end
    if type(msg)=="string" and msg:match("^%s*debug%s*$") then
        local _,version,build,_,interface=read(GetBuildInfo)
        say("client "..tostring(version).." build "..tostring(build).." / interface "..tostring(interface))
        say("identity: UnitNameUnmodified="..unmodifiedStatus.."; UnitName="..nameStatus)
        say("snapshot: "..(ok and "updated in memory" or row))
        if ok then
            say("professions: "..row.professionStatus.."; rested XP: "..tostring(row.restedXP))
            if row.talentStatus then say("talents: "..row.talentStatus) end
            say("Legacy challenges: "..(row.legacy and row.legacy.challenges and #row.legacy.challenges or "not observed"))
            if row.professions then
                for _,p in ipairs(row.professions) do say(p.name.." "..p.rank.."/"..p.maxRank) end
            end
        end
    elseif not ok then
        say(row)
    else
        local count=0
        for _ in pairs(FCCDB.characters) do count=count+1 end
        say("v"..VERSION.." | "..row.name.." L"..row.level.." | "..count.." characters. Click Sync in the FCC window to save data for the apps.")
    end
end
