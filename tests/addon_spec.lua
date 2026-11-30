-- Run from repository root: lua tests/addon_spec.lua
local handler
function CreateFrame()
    return {RegisterEvent=function() end,SetScript=function(_,_,f) handler=f end}
end
SlashCmdList={}
local id="Player-test-1"
local lvl=18
local hasProf=true
function UnitGUID() return id end
function UnitName() return "Synthetic" end
function GetRealmName() return "Test Realm" end
function UnitLevel() return lvl end
function UnitClass() return "Druid","DRUID" end
function UnitRace() return "Night Elf","NightElf" end
function UnitFactionGroup() return "Alliance" end
function UnitXP() return 100 end
function UnitXPMax() return 2000 end
function GetXPExhaustion() return 350 end
function IsResting() return true end
function GetMoney() return 10000 end
function time() return 123456 end
function GetProfessions() if hasProf then return 1,2 end error("not ready") end
function GetProfessionInfo(i)
    if i==1 then return "Skinning",1,90,150,0,0,393 end
    return "Leatherworking",1,75,150,0,0,165
end
assert(loadfile("addon/ForeverCommandCenter/ForeverCommandCenter.lua"))("ForeverCommandCenter")
handler(nil,"ADDON_LOADED","Other")
assert(FCCDB==nil)
handler(nil,"ADDON_LOADED","ForeverCommandCenter")
handler(nil,"PLAYER_LOGIN")
local row=FCCDB.characters[id]
assert(row.level==18 and row.restedXP==350 and row.isResting==true)
assert(#row.professions==2 and row.professions[2].skillLineID==165)
lvl=19
handler(nil,"PLAYER_LOGOUT")
assert(FCCDB.characters[id].level==19)
local realGetProfessions=GetProfessions
function issecretvalue(v) return v=="RESTRICTED" end
function GetProfessions() return "RESTRICTED",2 end
handler(nil,"SKILL_LINES_CHANGED")
assert(FCCDB.characters[id].professions==nil)
assert(#FCCDB.characters[id].lastKnownProfessions==2)
GetProfessions=realGetProfessions
hasProf=false
handler(nil,"SKILL_LINES_CHANGED")
assert(FCCDB.characters[id].professions==nil)
assert(#FCCDB.characters[id].lastKnownProfessions==2)
id="Player-test-2"
handler(nil,"PLAYER_LOGIN")
assert(FCCDB.characters[id].professionStatus=="unavailable")
assert(FCCDB.characters["Player-test-1"].level==19)
FCCDB={schemaVersion=99,characters={sentinel=true}}
assert(loadfile("addon/ForeverCommandCenter/ForeverCommandCenter.lua"))("ForeverCommandCenter")
handler(nil,"ADDON_LOADED","ForeverCommandCenter")
handler(nil,"PLAYER_LOGIN")
assert(FCCDB.schemaVersion==99 and FCCDB.characters.sentinel)
print("FCC mock smoke: PASS")
