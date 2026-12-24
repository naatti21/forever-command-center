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

-- Dungeon suggestions use one catalog for every challenge, not only Novice Spelunker.
local function names(rows) local t={} for _,r in ipairs(rows) do t[#t+1]=r.name end return table.concat(t,",") end
local adept={id=99001,name="Adept Spelunker",complete=false,criteria={
    {index=1,name="Gnomeregan",complete=false},
    {index=2,name="Stormwind Stockade",complete=false},
    {index=3,name="Razorfen Kraul",complete=true},
    {index=4,name="Blackfathom Deeps"},
    {index=5,name="Zul\226\128\153Farrak",complete=false},
    {index=6,name="An Unknown Crypt",complete=false}}}
assert(names(ns.legacyDungeonSuggestions({level=30,legacy={challenges={adept}}}))=="Gnomeregan,The Stockade",
    "in-band missing criteria from any challenge, matched through aliases")
assert(names(ns.legacyDungeonSuggestions({level=45,legacy={challenges={adept}}}))=="Zul'Farrak",
    "typographic apostrophes match")
assert(names(ns.legacyDungeonSuggestions({level=20,legacy={challenges={adept}}}))=="", "outside every band")
local preview={id=62032,name="Experienced Spelunker",complete=false,criteria={{name="Dalaran",complete=false}}}
local candidate={level=28,legacy={challenges={preview}}}
assert(names(ns.legacyDungeonSuggestions(candidate))=="City of Dalaran")
candidate.level=34
assert(#ns.legacyDungeonSuggestions(candidate)==0)
candidate.level=30
preview.criteria[1].complete=nil
assert(#ns.legacyDungeonSuggestions(candidate)==0, "an unobserved preview criterion is not missing")
adept.complete=true
assert(#ns.legacyDungeonSuggestions({level=30,legacy={challenges={adept}}})==0, "finished challenges suggest nothing")
assert(ns.legacyDungeonFor({name="The Deadmines"}).low==17 and ns.legacyDungeonFor({name="deadmines"}).low==17)
assert(ns.legacyDungeonFor({name="Somewhere",assetID=4275}).name=="Shadowfang Keep")
print("Legacy capture: game API criteria, missing vs unknown, allocation and staged changes passed.")

-- The suggested route gives the same steps as the app for the shared scenarios.
do
    assert(loadfile("addon/ForeverCommandCenter/LegacyRoute.lua"))("FCC", ns)
    local plans = {DRUID={"Leatherworking","Enchanting"}, SHAMAN={"Herbalism","Alchemy"}, MAGE={"Tailoring","Engineering"}, WARRIOR={"Mining","Blacksmithing"}}
    ns.plannedProfessions = function(class) return plans[class] end
    local cases = {}
    for line in io.lines("tests/fixtures/legacy-route.txt") do
        line = line:gsub("\r$", "")
        local word, rest = line:match("^(%S+) (.*)$")
        local last = cases[#cases]
        if word == "case" then cases[#cases+1] = {name=rest, rows={}, people={}, expect={}}
        elseif word == "earned" or word == "step" or word == "later" then last.expect[#last.expect+1] = line
        elseif word == "done" or word == "open" then last.rows[#last.rows+1] = {name=rest, points=1, complete=word=="done", criteria={}}
        elseif word == "char" then
            local name, class, level, more = rest:match("^(%S+) (%S+) (%d+)(.*)$")
            local c = {name=name, classFile=class, level=tonumber(level), professions={}, legacy={}}
            for key, value in more:gmatch("(%a+)=(%d+)") do
                if key == "budget" then c.legacy.pointBudget = tonumber(value)
                else c.professions[#c.professions+1] = {name=key, rank=tonumber(value), maxRank=300} end
            end
            last.people[#last.people+1] = c
        end
    end
    assert(#cases == 4)
    for _, c in ipairs(cases) do
        local r = ns.legacyRoute(c.rows, c.people)
        local got = {"earned "..r.earned.." need "..r.need}
        local function show(word, step)
            local what, cost = ns.legacyStepText(step)
            got[#got+1] = word.." "..step.name.." | "..what.." | "..cost
        end
        for _, s in ipairs(r.steps) do show("step", s) end
        for i = 1, math.min(6, #r.later) do show("later", r.later[i]) end
        assert(#got == #c.expect, c.name)
        for i, line in ipairs(got) do assert(line == c.expect[i], c.name..": "..line.." / "..tostring(c.expect[i])) end
    end
    assert(ns.currentLegacyRoute({name="Hc", level=20, legacy={hardcore=true}}) == nil, "Hardcore has its own challenges")
    local function perk(rows, level) return ns.legacyPerkSuggestion({allocations=rows}, level or 30) end
    assert(perk({}) == "Well Rested 1/5" and perk({}, 60) == nil)
    local rested = {tree="Adventure", spellID=1225478, rank=5}
    assert(perk({rested}) == "Thrill of Adventure 1/5")
    assert(perk({rested, {tree="Adventure", spellID=1225472, rank=5}}) == "Talented 1/5")
    print("Legacy route: same steps as the app.")
end
