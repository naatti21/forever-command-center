local ns = {}
assert(loadfile("addon/ForeverCommandCenter/Legacy.lua"))("FCC", ns)
assert(ns.observeLegacy(80)==nil, "missing APIs are unknown")
Constants={LegacyConsts={LEGACY_POINTS_TRAIT_CURRENCY_ID=4225, LEGACY_TREE_PROFESSIONS_ID=1187,
    LEGACY_TREE_ADVENTURE_ID=1188,LEGACY_TREE_PROGRESSION_ID=1189}}
C_GameRules={IsHardcoreActive=function() return false end}
GetCategoryList=function() return {5} end
GetCategoryNumAchievements=function() return 2 end
GetCategoryInfo=function() return "Dungeons" end
GetAchievementInfo=function(_,i)
    if i==1 then return 62031,"Novice Spelunker",0,false,nil,nil,nil,nil,nil,nil,nil,nil,false end
    return 3456,"Unrelated",0,true
end
GetAchievementNumCriteria=function() return 3 end
GetAchievementCriteriaInfo=function(_,i)
    if i==1 then return "Shadowfang Keep",0,false,0,1,"",0,4275,nil,7 end
    if i==2 then return "The Deadmines",0,true,1,1,"",0,639,nil,8 end
    return "Undetermined",0,"restricted"
end
issecretvalue=function(v) return v=="restricted" end
local staged=false
C_Traits={
    GetTraitCurrencyForAchievement=function(c,id) assert(c==4225); return id==62031 and 1 or 0 end,
    GetConfigIDByTreeID=function(tree) return tree end,
    ConfigHasStagedChanges=function() return staged end,
    GetTreeNodes=function(tree) return {tree*2} end,
    GetNodeInfo=function(c) return {ranksPurchased=c==1188 and 2 or 0,activeEntry={entryID=100}} end,
    GetEntryInfo=function() return {definitionID=12} end,
    GetDefinitionInfo=function() return {spellID=1225478} end,
}
C_Spell={GetSpellName=function(id) assert(id==1225478); return "Well Rested" end}
local snap=assert(ns.observeLegacy(99))
assert(snap.hardcore==false and snap.capturedAt==99)
assert(snap.challengeCapturedAt==99 and snap.allocationCapturedAt==99)
assert(#snap.challenges==1)
local challenge=snap.challenges[1]
assert(challenge.id==62031 and challenge.complete==false and challenge.earnedHere==false)
assert(challenge.criteria[1].complete==false and challenge.criteria[1].assetID==4275)
assert(challenge.criteria[2].complete==true and challenge.criteria[3].complete==nil)
assert(#snap.allocations==1 and snap.allocations[1].name=="Well Rested")
assert(snap.allocations[1].rank==2 and snap.allocations[1].tree=="Adventure")
staged=true
assert(ns.observeLegacy(100).allocations==nil, "staged edits must never be treated as committed")
C_GameRules=nil
assert(ns.observeLegacy(101).hardcore==nil, "missing ruleset must stay unknown")
print("Legacy capture: game API criteria, missing vs unknown, allocation and staged changes passed.")
