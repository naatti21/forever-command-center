-- Run from repository root: lua tests/addon_spec.lua
local handler
local registered={}
function CreateFrame()
    return {RegisterEvent=function(_,event)
        if event=="TRADE_SKILL_LIST_UPDATE" then error("optional event unavailable") end
        registered[event]=true
    end,SetScript=function(_,_,f) handler=f end}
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
assert(registered.PLAYER_LOGIN and registered.PLAYER_LOGOUT and registered.UPDATE_EXHAUSTION)
handler(nil,"PLAYER_MONEY")
assert(next(FCCDB.characters)==nil)
handler(nil,"PLAYER_LOGIN")
local row=FCCDB.characters[id]
assert(row.level==18 and row.restedXP==350 and row.isResting==true)
assert(#row.professions==2 and row.professions[2].skillLineID==165)
lvl=19
handler(nil,"PLAYER_LOGOUT")
assert(FCCDB.characters[id].level==19)
local loggedOut=FCCDB.characters[id]
handler(nil,"PLAYER_MONEY")
assert(FCCDB.characters[id]==loggedOut)
handler(nil,"PLAYER_LOGIN")
local realGetProfessions=GetProfessions
function issecretvalue(v) return v=="RESTRICTED" end
function GetProfessions() return "RESTRICTED",2 end
handler(nil,"SKILL_LINES_CHANGED")
assert(FCCDB.characters[id].professions==nil)
assert(#FCCDB.characters[id].lastKnownProfessions==2)
function GetProfessions() return nil,2,"RESTRICTED" end
handler(nil,"SKILL_LINES_CHANGED")
assert(#FCCDB.characters[id].professions==1 and FCCDB.characters[id].professions[1].skillLineID==165)
function GetProfessions() return nil,nil,3 end
handler(nil,"SKILL_LINES_CHANGED")
assert(#FCCDB.characters[id].professions==0)
GetProfessions=realGetProfessions
handler(nil,"SKILL_LINES_CHANGED")
local before=FCCDB.characters[id]
handler(nil,"PLAYER_XP_UPDATE","pet")
assert(FCCDB.characters[id]==before)
function GetXPExhaustion() return 0 end
function IsResting() return false end
handler(nil,"UPDATE_EXHAUSTION")
assert(FCCDB.characters[id].restedXP==0 and FCCDB.characters[id].isResting==false)
for _,fn in ipairs({function() end,function() error("unavailable") end,function() return "RESTRICTED" end}) do
    GetXPExhaustion=fn
    handler(nil,"UPDATE_EXHAUSTION")
    assert(FCCDB.characters[id].restedXP==nil)
end
local guidCalls=0
function UnitGUID() guidCalls=guidCalls+1; if guidCalls==1 then return id end end
function GetBuildInfo() return "1.60.1","71139","date",16001 end
local originalPrint, output=print,{}
print=function(line) output[#output+1]=line end
SlashCmdList.FCC("debug")
print=originalPrint
assert(guidCalls==1 and output[1]:find("build 71139 / interface 16001",1,true))
function UnitGUID() return id end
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
local malformed={schemaVersion=1,characters="damaged"}
FCCDB=malformed
assert(loadfile("addon/ForeverCommandCenter/ForeverCommandCenter.lua"))("ForeverCommandCenter")
handler(nil,"ADDON_LOADED","ForeverCommandCenter")
handler(nil,"PLAYER_LOGIN")
assert(FCCDB==malformed and FCCDB.characters=="damaged")
local toc=assert(io.open("addon/ForeverCommandCenter/ForeverCommandCenter.toc"))
local metadata=toc:read("*a"); toc:close()
assert(metadata:match("## AllowLoadGameType: camelot%s") and metadata:match("## SavedVariables: FCCDB%s"))
print("FCC mock smoke: PASS")
