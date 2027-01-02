-- Run from repository root: lua tests/addon_spec.lua
local ADDON = "ForeverCommandCenter"
local ADDON_PATH = "addon/ForeverCommandCenter/ForeverCommandCenter"
local handler
local registered = {}

function CreateFrame()
    return {
        RegisterEvent = function(_, event)
            if event == "TRADE_SKILL_LIST_UPDATE" then error("optional event unavailable") end
            registered[event] = true
        end,
        SetScript = function(_, _, callback) handler = callback end,
    }
end

local function loadAddon()
    assert(loadfile(ADDON_PATH .. ".lua"))(ADDON)
end

local function event(name, arg)
    handler(nil, name, arg)
end

local function startAddon()
    loadAddon()
    event("ADDON_LOADED", ADDON)
    event("PLAYER_LOGIN")
end

local function slash(command)
    local originalPrint, lines = print, {}
    print = function(line) lines[#lines + 1] = line end
    local ok, err = pcall(SlashCmdList.FCC, command)
    print = originalPrint
    assert(ok, err)
    return table.concat(lines, "\n")
end

local function contains(output, expected)
    assert(output:find(expected, 1, true), "Expected " .. expected .. " in:\n" .. output)
end

local function countCharacters()
    local count = 0
    for _ in pairs(FCCDB.characters) do count = count + 1 end
    return count
end

local function characterKey(firstName, surname)
    for key, row in pairs(FCCDB.characters) do
        if row.firstName == firstName and row.surname == surname then return key end
    end
    error("Missing synthetic character " .. firstName .. " " .. surname)
end

-- Simulate WoW restoring scalar and table SavedVariables in a fresh Lua session.
local function restored(value)
    if type(value) ~= "table" then return value end
    local copy = {}
    for key, item in pairs(value) do copy[key] = restored(item) end
    return copy
end

SlashCmdList = {}
Constants = { CharacterNameSeparatorConsts = { CHARACTERNAME_SURNAME_SEPARATOR = "::" } }
local firstName, surname = "Synthetic", "Original"
local level = 18
local hasProf = true
local obsoleteCalls, canonicalCalls, fallbackCalls = 0, 0, 0
local secret = setmetatable({}, {
    __concat = function() error("secret concatenated") end,
    __tostring = function() error("secret converted") end,
})
function issecretvalue(value) return rawequal(value, secret) or value == "RESTRICTED" end
function UnitNameUnmodified(unit)
    assert(unit == "player")
    canonicalCalls = canonicalCalls + 1
    return firstName, surname
end
function UnitName(unit)
    assert(unit == "player")
    fallbackCalls = fallbackCalls + 1
    return firstName, surname
end
function UnitLevel() return level end
function UnitClass() return "Druid", "DRUID" end
function UnitRace() return "Night Elf", "NightElf" end
function UnitFactionGroup() return "Alliance" end
function UnitXP() return 100 end
function UnitXPMax() return 2000 end
function GetXPExhaustion() return 350 end
function IsResting() return true end
function GetMoney() return 10000 end
function time() return 123456 end
function GetBuildInfo() return "1.60.1", "71139", "date", 16001 end
function GetProfessions() if hasProf then return 1, 2 end error("not ready") end
function GetProfessionInfo(slot)
    if slot == 1 then return "Skinning", 1, 90, 150, 0, 0, 393 end
    return "Leatherworking", 1, 75, 150, 0, 0, 165
end

loadAddon()
event("ADDON_LOADED", "Other")
assert(FCCDB == nil)
event("ADDON_LOADED", ADDON)
assert(registered.PLAYER_LOGIN and registered.PLAYER_LOGOUT and registered.UPDATE_EXHAUSTION)
assert(registered.PLAYER_ENTERING_WORLD)
event("PLAYER_MONEY")
assert(countCharacters() == 0)
local beforeLogin = slash("debug")
contains(beforeLogin, "build 71139 / interface 16001")
contains(beforeLogin, "identity: UnitNameUnmodified=ok; UnitName=not needed")
contains(beforeLogin, "snapshot: not ready")
assert(countCharacters() == 0)
fallbackCalls = 0
event("PLAYER_LOGIN")
assert(FCCDB.schemaVersion == 2)
assert(fallbackCalls == 0, "Prefer public canonical fields to the display API")
local originalKey = characterKey("Synthetic", "Original")
local row = FCCDB.characters[originalKey]
assert(row.name == "Synthetic Original")
assert(row.level == 18 and row.restedXP == 350 and row.isResting == true)
assert(#row.professions == 2 and row.professions[2].skillLineID == 165)
contains(slash(""), "Synthetic Original L18")
canonicalCalls = 0
local debugOutput = slash("debug")
assert(canonicalCalls == 1)
contains(debugOutput, "identity: UnitNameUnmodified=ok; UnitName=not needed")
contains(debugOutput, "snapshot: updated in memory")

function UnitGUID()
    obsoleteCalls = obsoleteCalls + 1
    error("no GUID available")
end
function GetRealmName()
    return ""
end

level = 19
event("PLAYER_LOGOUT")
assert(FCCDB.characters[originalKey].level == 19)
local loggedOut = FCCDB.characters[originalKey]
event("PLAYER_MONEY")
assert(FCCDB.characters[originalKey] == loggedOut)
FCCDB = restored(FCCDB)
startAddon()
assert(countCharacters() == 1 and characterKey("Synthetic", "Original") == originalKey)
assert(FCCDB.characters[originalKey].level == 19)

local realGetProfessions = GetProfessions
function GetProfessions() return "RESTRICTED", 2 end
event("SKILL_LINES_CHANGED")
assert(FCCDB.characters[originalKey].professions == nil)
assert(#FCCDB.characters[originalKey].lastKnownProfessions == 2)
function GetProfessions() return nil, 2, "RESTRICTED" end
event("SKILL_LINES_CHANGED")
assert(#FCCDB.characters[originalKey].professions == 1)
assert(FCCDB.characters[originalKey].professions[1].skillLineID == 165)
function GetProfessions() return nil, nil, 3 end
event("SKILL_LINES_CHANGED")
assert(FCCDB.characters[originalKey].professions == nil)
assert(FCCDB.characters[originalKey].professionStatus == "pending")
assert(FCCDB.characters[originalKey].lastKnownProfessions[1].skillLineID == 165)
GetProfessions = realGetProfessions
event("SKILL_LINES_CHANGED")
local before = FCCDB.characters[originalKey]
event("PLAYER_XP_UPDATE", "pet")
assert(FCCDB.characters[originalKey] == before)
function GetXPExhaustion() return 0 end
function IsResting() return false end
event("UPDATE_EXHAUSTION")
assert(FCCDB.characters[originalKey].restedXP == 0 and FCCDB.characters[originalKey].isResting == false)
-- Logging out blanks XP to 0/0 and rested to nothing; that capture must not replace the last real one.
GetXPExhaustion = function() return 777 end
function IsResting() return true end
event("UPDATE_EXHAUSTION")
local good = FCCDB.characters[originalKey]
assert(good.restedXP == 777 and good.xpMax == 2000)
local realXP, realXPMax = UnitXP, UnitXPMax
UnitXP, UnitXPMax = function() return 0 end, function() return 0 end
GetXPExhaustion = function() end
function IsResting() return false end
event("UPDATE_EXHAUSTION")
assert(FCCDB.characters[originalKey] == good and good.restedXP == 777 and good.xpMax == 2000 and good.isResting == true)
UnitXP, UnitXPMax = realXP, realXPMax
for _, fn in ipairs({ function() end, function() error("unavailable") end, function() return "RESTRICTED" end }) do
    GetXPExhaustion = fn
    event("UPDATE_EXHAUSTION")
    assert(FCCDB.characters[originalKey].restedXP == nil)
end
hasProf = false
event("SKILL_LINES_CHANGED")
assert(FCCDB.characters[originalKey].professions == nil)
assert(#FCCDB.characters[originalKey].lastKnownProfessions == 2)

-- Same first name, still with neither a usable GUID nor realm.
event("PLAYER_LOGOUT")
FCCDB = restored(FCCDB)
surname, level = "Other", 7
startAddon()
local altKey = characterKey("Synthetic", "Other")
assert(altKey ~= originalKey and countCharacters() == 2)
assert(FCCDB.characters[altKey].professionStatus == "unavailable")
assert(FCCDB.characters[altKey].lastKnownProfessions == nil)
assert(FCCDB.characters[originalKey].level == 19)
assert(FCCDB.characters[altKey].level == 7)
contains(slash(""), "2 characters")
level = 8
event("PLAYER_LOGOUT")
FCCDB = restored(FCCDB)
startAddon()
assert(characterKey("Synthetic", "Other") == altKey and countCharacters() == 2)
assert(FCCDB.characters[originalKey].level == 19 and FCCDB.characters[altKey].level == 8)

level = 0
local unavailableLevel = slash("debug")
contains(unavailableLevel, "build 71139 / interface 16001")
contains(unavailableLevel, "identity: UnitNameUnmodified=ok")
contains(unavailableLevel, "snapshot: level unavailable")
assert(FCCDB.characters[altKey].level == 8)
level = 8

local realUnitNameUnmodified, realUnitName = UnitNameUnmodified, UnitName
FCCDB = nil
UnitNameUnmodified = nil
function UnitName() return "Fallback::Surname", "Surname" end
startAddon()
local fallbackKey = characterKey("Fallback", "Surname")
assert(FCCDB.characters[fallbackKey].name == "Fallback Surname")
contains(slash("debug"), "identity: UnitNameUnmodified=missing; UnitName=ok")

function UnitNameUnmodified() error("PRIVATE_API_ERROR") end
function UnitName() return "Fallback", "Surname", secret end
local recovered = slash("debug")
contains(recovered, "identity: UnitNameUnmodified=error; UnitName=ok")
assert(not recovered:find("PRIVATE_API_ERROR", 1, true))
assert(characterKey("Fallback", "Surname") == fallbackKey and countCharacters() == 1)

local nameConstants = Constants
Constants = nil
function UnitName() return "Fallback Surname" end
contains(slash("debug"), "identity: UnitNameUnmodified=error; UnitName=ok")
assert(characterKey("Fallback", "Surname") == fallbackKey and countCharacters() == 1)
Constants = nameConstants

function UnitNameUnmodified() return "Fallback", "" end
function UnitName() return "Fallback::Surname", "Conflict" end
local invalid = slash("debug")
contains(invalid, "identity: UnitNameUnmodified=incomplete; UnitName=incomplete")
contains(invalid, "snapshot: identity unavailable")
assert(countCharacters() == 1)
contains(slash(""), "identity unavailable")

UnitName = realUnitName
for _, restrictedApi in ipairs({
    function() return secret, "Surname" end,
    function() return "Fallback", "RESTRICTED" end,
}) do
    UnitNameUnmodified = restrictedApi
    fallbackCalls = 0
    local restricted = slash("debug")
    contains(restricted, "build 71139 / interface 16001")
    contains(restricted, "identity: UnitNameUnmodified=restricted; UnitName=not needed")
    contains(restricted, "snapshot: identity unavailable")
    assert(fallbackCalls == 0 and countCharacters() == 1)
end

UnitNameUnmodified = nil
function UnitName() return "Fallback", secret end
contains(slash("debug"), "identity: UnitNameUnmodified=missing; UnitName=restricted")
assert(countCharacters() == 1)

-- LOGIN can precede identity data. ENTERING_WORLD retries the same snapshot.
FCCDB = nil
firstName, surname = "Ready", ""
UnitNameUnmodified, UnitName = realUnitNameUnmodified, realUnitName
startAddon()
assert(countCharacters() == 0)
surname = "Later"
event("PLAYER_ENTERING_WORLD")
assert(countCharacters() == 1 and characterKey("Ready", "Later"))
assert(obsoleteCalls == 0, "Identity must not query GUID")

-- A trained character can temporarily report no slots or rested data on login.
-- A successful timed capture must not require a profession event or manual scan.
local previousRested = GetXPExhaustion
local retries, afterCalls = {}, 0
C_Timer = { After = function(delay, callback)
    assert(delay > 0)
    afterCalls = afterCalls + 1
    retries[#retries + 1] = callback
end }
local function fireNextRetry()
    local callback = assert(table.remove(retries, 1))
    callback()
end
FCCDB, firstName, surname = nil, "Timer", "Original"
hasProf = true
GetProfessions = realGetProfessions
GetXPExhaustion = function() return 125 end
startAddon()
local timerKey = characterKey("Timer", "Original")
assert(#retries == 0 and FCCDB.characters[timerKey].restedXP == 125)
local knownAt = FCCDB.characters[timerKey].capturedAt
event("PLAYER_LOGOUT")
local originalTime = time
time = function() return knownAt + 10 end
GetProfessions = function() return nil, nil end
GetXPExhaustion = function() end
startAddon()
event("PLAYER_ENTERING_WORLD")
assert(#retries == 1 and afterCalls == 1, "Login and world must not start overlapping retries")
assert(FCCDB.characters[timerKey].professionStatus == "pending")
assert(FCCDB.characters[timerKey].lastKnownProfessionsAt == knownAt)
assert(#FCCDB.characters[timerKey].lastKnownProfessions == 2)
assert(FCCDB.characters[timerKey].restedXP == nil)
fireNextRetry()
assert(#retries == 1 and afterCalls == 2)
assert(FCCDB.characters[timerKey].lastKnownProfessionsAt == knownAt, "Pending retry must not re-date old data")
GetProfessions = realGetProfessions
GetXPExhaustion = function() return 0 end
fireNextRetry()
assert(#retries == 0, "Zero rested XP is a successful observation")
assert(FCCDB.characters[timerKey].professionStatus == "ok" and #FCCDB.characters[timerKey].professions == 2)
assert(FCCDB.characters[timerKey].restedXP == 0 and FCCDB.characters[timerKey].lastKnownProfessions == nil)
event("PLAYER_LOGOUT")

-- Persistent unavailability produces a bounded chain and never invents or cross-copies data.
surname = "Other"
GetProfessions = function() return nil, nil end
GetXPExhaustion = function() end
local countBefore = afterCalls
event("PLAYER_LOGIN")
local timerAltKey = characterKey("Timer", "Other")
assert(timerAltKey ~= timerKey and FCCDB.characters[timerAltKey].lastKnownProfessions == nil)
fireNextRetry()
fireNextRetry()
fireNextRetry()
assert(#retries == 0 and afterCalls-countBefore == 3)
event("PLAYER_ENTERING_WORLD")
assert(#retries == 0, "Later world events cannot restart the chain")
event("PLAYER_LOGOUT")

-- A queued callback from an earlier login cannot write after logout or into another login.
event("PLAYER_LOGIN")
event("PLAYER_LOGOUT")
local altLoggedOut = FCCDB.characters[timerAltKey]
surname = "New"
GetProfessions = realGetProfessions
GetXPExhaustion = function() return 0 end
event("PLAYER_LOGIN")
local newTimerKey = characterKey("Timer", "New")
local newRow = FCCDB.characters[newTimerKey]
fireNextRetry()
assert(FCCDB.characters[timerAltKey] == altLoggedOut and FCCDB.characters[newTimerKey] == newRow)
assert(#retries == 0)
event("PLAYER_LOGOUT")
C_Timer = nil
GetXPExhaustion = previousRested
time = originalTime
hasProf = false
firstName, surname = "Ready", "Later"

local oldRow = { name = "Ready Later", level = 55 }
local oldCharacters = { ["Player-legacy-synthetic"] = oldRow }
FCCDB = { schemaVersion = 1, characters = oldCharacters, setting = "retained" }
startAddon()
assert(FCCDB.schemaVersion == 2 and FCCDB.setting == "retained")
assert(FCCDB.legacyCharacters["Player-legacy-synthetic"] == oldRow)
assert(countCharacters() == 1 and FCCDB.characters[characterKey("Ready", "Later")].level == 8)
event("PLAYER_LOGOUT")
FCCDB = restored(FCCDB)
startAddon()
assert(countCharacters() == 1 and FCCDB.legacyCharacters["Player-legacy-synthetic"].level == 55)

for _, unsupported in ipairs({
    { schemaVersion = 99, characters = { sentinel = true } },
    { schemaVersion = 1, characters = "damaged" },
    { schemaVersion = 2, characters = "damaged" },
}) do
    local unchanged = unsupported.characters
    FCCDB = unsupported
    startAddon()
    local unsupportedDebug = slash("debug")
    contains(unsupportedDebug, "build 71139 / interface 16001")
    contains(unsupportedDebug, "snapshot: not ready")
    assert(FCCDB == unsupported and FCCDB.characters == unchanged)
end

-- Sync to apps: /fcc sync reloads the UI so WoW writes SavedVariables; a timer never reloads (the client blocks it), it only reminds.
do
    local clock, afk, combat, resting, reloads, tick = 1000, false, false, true, 0, nil
    FCCDB = nil
    firstName, surname = "Sync", "Tester"
    function GetTime() return clock end
    function UnitIsAFK() return afk end
    function InCombatLockdown() return combat end
    function IsResting() return resting end
    function IsInInstance() return false end
    function ReloadUI() reloads = reloads + 1 end
    C_Timer = { After = function() end, NewTicker = function(_, callback) tick = callback end }
    startAddon()
    assert(type(tick) == "function", "save reminder ticker registered")
    contains(slash("help"), "/fcc sync")
    combat = true
    contains(slash("sync"), "waits until combat ends")
    assert(reloads == 0)
    combat = false
    local levelFn = UnitLevel
    UnitLevel = function() return nil end
    contains(slash("sync"), "Previous save kept")
    assert(reloads == 0)
    UnitLevel = levelFn
    slash("sync")
    assert(reloads == 1)
    local originalPrint, lines = print, {}
    local function reminders(count, why)
        lines = {}
        print = function(line) lines[#lines + 1] = line end
        tick(); tick()
        print = originalPrint
        assert(#lines == count, why .. ": " .. table.concat(lines, "|"))
        assert(reloads == 1, "the timer never reloads: the client blocks it")
    end
    clock = 1000 + 29 * 60; afk = true
    reminders(0, "no reminder before 30 minutes")
    clock = 1000 + 31 * 60; afk = false
    reminders(0, "an active player waits for an hour")
    afk, resting = true, false
    reminders(0, "no reminder outside a rest area")
    resting, combat = true, true
    reminders(0, "no reminder in combat")
    combat = false
    contains(slash("autosync off"), "Save reminder is off")
    reminders(0, "off is respected")
    contains(slash("autosync on"), "Save reminder is on")
    reminders(1, "one reminder when AFK in town")
    assert(lines[1]:find("31 min ago", 1, true), lines[1])
    clock = 1000 + 90 * 60
    reminders(0, "at most one reminder an hour")
    clock = 1000 + 92 * 60; afk = false
    reminders(1, "again after an hour, also when not AFK")
    GetTime, UnitIsAFK, InCombatLockdown, IsInInstance, ReloadUI, C_Timer = nil, nil, nil, nil, nil, nil
end

-- SavedVariables survive reload even if only one Legacy API is ready.
do
    local observed
    local api = {
        observeLegacy=function() return observed end, itemID=function() end,
        itemVariants=function() end, readTalents=function() return {}, "ok" end,
    }
    local function login(obs)
        observed = obs
        assert(loadfile(ADDON_PATH .. ".lua"))(ADDON, api)
        event("ADDON_LOADED", ADDON)
        event("PLAYER_LOGIN")
        return FCCDB.characters[characterKey("Sync", "Tester")].legacy
    end
    login({hardcore=false, capturedAt=1, challenges={{id=1, complete=false}}})
    local second = login({hardcore=false, capturedAt=2, allocations={{rank=2}}})
    assert(second.challenges[1].complete==false and second.challengeCapturedAt==1)
    local third = login({hardcore=false, capturedAt=3, challenges={{id=1, complete=true}}})
    assert(third.challenges[1].complete and third.allocations[1].rank==2 and third.allocationCapturedAt==2)
    assert(not login({hardcore=true,capturedAt=4,allocations={}}).challenges)
    assert(not login({capturedAt=5,challenges={}}).allocations)
    -- Spending a Legacy point changes a trait config; the new ranks are read without another achievement.
    login({hardcore=false, capturedAt=6, challenges={}, allocations={}})
    observed = {hardcore=false, capturedAt=7, challenges={}, allocations={{rank=1}}}
    event("TRAIT_CONFIG_UPDATED")
    assert(FCCDB.characters[characterKey("Sync", "Tester")].legacy.allocations[1].rank==1)
end
-- Bags, bank and recipes: kept when the game does not answer; bank read only while its window is open.
do
    local bagsNow, bankReads = {items={{id=1, count=2}}, capturedAt=1}, 0
    local api = {
        observeLegacy=function() end, itemID=function() end, itemVariants=function() end,
        readTalents=function() return {}, "ok" end,
        readBags=function() return bagsNow end,
        readBank=function() bankReads = bankReads + 1; return {items={{id=9, count=1}}} end,
        readRecipes=function(which) return {profession=which, recipes={}} end,
        mergeRecipes=function(old, new) local m = {} for k, v in pairs(old or {}) do m[k] = v end
            if new then m[new.profession] = new end return next(m) and m or nil end,
    }
    local savedTimer = C_Timer
    C_Timer = nil
    assert(loadfile(ADDON_PATH .. ".lua"))(ADDON, api)
    event("ADDON_LOADED", ADDON)
    event("PLAYER_LOGIN")
    local key = characterKey("Sync", "Tester")
    assert(FCCDB.characters[key].bags.items[1].id == 1 and FCCDB.characters[key].bank == nil and bankReads == 0)
    bagsNow = nil
    event("BAG_UPDATE_DELAYED")
    assert(FCCDB.characters[key].bags.items[1].id == 1, "previous bags kept")
    event("BANKFRAME_OPENED")
    assert(bankReads >= 1 and FCCDB.characters[key].bank.items[1].id == 9)
    -- A change while the bank is open is read at once, so closing right after keeps it.
    api.readBank = function() bankReads = bankReads + 1; return {items={{id=10, count=1}}} end
    event("PLAYERBANKSLOTS_CHANGED")
    event("BANKFRAME_CLOSED")
    assert(FCCDB.characters[key].bank.items[1].id == 10)
    local reads = bankReads
    event("PLAYERBANKSLOTS_CHANGED")
    event("BAG_UPDATE_DELAYED")
    assert(bankReads == reads and FCCDB.characters[key].bank.items[1].id == 10, "closed bank keeps capture")
    event("CRAFT_SHOW")
    assert(FCCDB.characters[key].recipes.craft)
    event("CRAFT_CLOSE")
    event("TRADE_SKILL_SHOW")
    assert(FCCDB.characters[key].recipes.trade and FCCDB.characters[key].recipes.craft, "both professions kept")
    event("TRADE_SKILL_CLOSE")
    -- With a timer, a window closed before the delayed save still keeps the read taken while open.
    local queued
    C_Timer = {After=function(_, callback) queued = callback end}
    FCCDB.characters[key].recipes = nil
    event("CRAFT_SHOW")
    event("CRAFT_CLOSE")
    assert(queued and not FCCDB.characters[key].recipes)
    queued()
    assert(FCCDB.characters[key].recipes.craft, "recipe read survives closing before the save")
    -- Two reads of one profession before the save are merged (a filtered second view keeps the first).
    local reads = 0
    api.readRecipes = function(which)
        reads = reads + 1
        return {profession=which, recipes=reads == 1 and {{name="A"}, {name="B"}} or {{name="A"}}}
    end
    api.mergeRecipes = function(old, new)
        local m = {}
        for k, v in pairs(old or {}) do m[k] = v end
        if new then
            local list, seen = {}, {}
            for _, r in ipairs(m[new.profession] and m[new.profession].recipes or {}) do list[#list+1] = r; seen[r.name] = true end
            for _, r in ipairs(new.recipes) do if not seen[r.name] then list[#list+1] = r end end
            m[new.profession] = {recipes=list}
        end
        return next(m) and m or nil
    end
    queued = nil
    FCCDB.characters[key].recipes = nil
    event("TRADE_SKILL_SHOW")
    event("TRADE_SKILL_LIST_UPDATE")
    event("TRADE_SKILL_CLOSE")
    queued()
    assert(#FCCDB.characters[key].recipes.trade.recipes == 2, "pending reads merged")
    -- Bags captured with the bank: a transfer right before logout is stored on both sides.
    bagsNow = {items={{id=10, count=5}}}
    event("BANKFRAME_OPENED")
    bagsNow = nil
    event("BANKFRAME_CLOSED")
    -- /reload or logout before the timer: pending reads are stored at PLAYER_LOGOUT.
    queued = nil
    FCCDB.characters[key].recipes = nil
    event("TRADE_SKILL_SHOW")
    event("PLAYER_LOGOUT")
    assert(FCCDB.characters[key].recipes.trade, "pending recipe read stored at logout")
    assert(FCCDB.characters[key].bags.items[1].id == 10 and FCCDB.characters[key].bags.items[1].count == 5, "bags stored with the bank")
    event("PLAYER_LOGIN")
    -- A primary profession the game says is no longer learned loses its recipes; secondary skills stay.
    C_Timer = nil
    local profFns = {GetProfessions, GetProfessionInfo}
    GetProfessions = function() return 1, 2 end
    GetProfessionInfo = function(slot) if slot == 1 then return "Skinning", 1, 90, 150, 0, 0, 393 end return "Leatherworking", 1, 75, 150, 0, 0, 165 end
    FCCDB.characters[key].recipes = {Tailoring={recipes={}}, Leatherworking={recipes={}}, Cooking={recipes={}}}
    event("BAG_UPDATE_DELAYED")
    GetProfessions, GetProfessionInfo = profFns[1], profFns[2]
    local kept = FCCDB.characters[key].recipes
    assert(not kept.Tailoring and kept.Leatherworking and kept.Cooking, "unlearned primary profession dropped")
    C_Timer = savedTimer
end
local toc = assert(io.open(ADDON_PATH .. ".toc"))
local metadata = toc:read("*a")
toc:close()
assert(metadata:match("## AllowLoadGameType: camelot%s") and metadata:match("## SavedVariables: FCCDB%s"))
print("FCC mock smoke: PASS")
