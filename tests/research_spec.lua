local base = "addon/ForeverCommandCenter/"
local ns = {}
local blocked = {}
local function equal(a,b) assert(a==b, tostring(a) .. " ~= " .. tostring(b)) end
function issecretvalue(value) return rawequal(value, blocked) end
assert(loadfile(base .. "Readiness.lua"))("ForeverCommandCenter", ns)

local enchant, suffix = ns.itemVariants("|cff00ff00|Hitem:220606:8490:::::-19:0|h[Idol]|h|r", 220606)
equal(enchant, 8490); equal(suffix, -19)
equal(ns.itemVariants("|Hitem:220606:777|h[Item]|h", 1), nil)
local rows, status = ns.readTalents()
equal(rows, nil); equal(status, "unavailable")
C_ClassTalents = {GetActiveConfigID=function() return 7 end}
C_Traits = {
    GetConfigInfo=function() return {treeIDs={12}} end,
    GetTreeNodes=function() return {51, 52} end,
    GetNodeInfo=function(_,id)
        if id==51 then return {activeRank=5, activeEntry={entryID=91}} end
        return {currentRank=0}
    end,
    GetEntryInfo=function() return {definitionID=81} end,
    GetDefinitionInfo=function() return {spellID=16934} end,
}
C_Spell={GetSpellName=function() return "Ferocity" end}
rows, status = ns.readTalents()
equal(status, "ok"); equal(#rows, 1); equal(rows[1].rank, 5); equal(rows[1].spellID, 16934)
local readNode = C_Traits.GetNodeInfo
C_Traits.GetNodeInfo=function() return blocked end
rows, status = ns.readTalents()
equal(rows, nil); equal(status, "incomplete")
C_Traits.GetNodeInfo=readNode
function InCombatLockdown() return true end
rows, status = ns.readTalents(); equal(rows, nil); equal(status, "deferred")
function InCombatLockdown() return false end

local core
function CreateFrame() return {RegisterEvent=function() end,SetScript=function(_,_,cb) core=cb end} end
function UnitName() return "Test", "Druid" end
function UnitLevel() return 52 end
function time() return 1750000000 end
local equipped = true
function GetInventoryItemID() return blocked end
function GetInventoryItemLink(_,slot)
    if slot==18 and equipped then return "|Hitem:220606:12:::::19:0|h[Idol]|h" end
end
function GetXPExhaustion() if equipped then return 99 end end
SlashCmdList, FCCDB = {}, nil
assert(loadfile(base .. "ForeverCommandCenter.lua"))("ForeverCommandCenter",ns)
core(nil,"ADDON_LOADED","ForeverCommandCenter")
core(nil,"PLAYER_LOGIN")
local toon = FCCDB.characters["name:4:TestDruid"]
equal(toon.talents[1].spellID,16934)
equal(toon.equipment[1].itemID,220606); equal(toon.equipment[1].enchantID,12)
equipped=false
core(nil,"PLAYER_LOGOUT")
equal(FCCDB.characters["name:4:TestDruid"],toon)
equal(toon.restedXP,99)
core(nil,"PLAYER_LOGIN")
toon = FCCDB.characters["name:4:TestDruid"]
equal(toon.equipment,nil); equal(toon.lastKnownEquipment[1].itemID,220606)
equal(toon.restedXP,nil); equal(toon.lastKnownRestedXP,99)

-- Exercise real UI scripts against a minimal WoW frame model at two widths.
local frames, events, callbacks = {}, {}, {}
local noop = function() end
local methods = {
    SetScript=function(self,k,v) self.scripts[k]=v end,
    SetText=function(self,text) self.value=text end,
    GetText=function(self) return self.value or "" end,
    SetShown=function(self,show) self.visible=show end,
    IsShown=function(self) return self.visible end,
    Show=function(self) self.visible=true end,
    Hide=function(self) self.visible=false end,
    SetScale=function(self,scale) self.scale=scale end,
    GetScale=function(self) return self.scale or 1 end,
    GetStringHeight=function() return 15 end,
    GetName=function(self) return self.name end,
    RegisterEvent=function(self,event) events[#events+1]={self,event} end,
    SetSize=function(self,w,h) self.width=w; self.height=h end,
    GetWidth=function(self) return self.width end,
    GetHeight=function(self) return self.height end,
}
local function widget(name,parent)
    local w=setmetatable({name=name or false,parent=parent or false,scripts={},visible=true,value=""}, {__index=function(_,k) return methods[k] or noop end})
    frames[#frames+1]=w
    return w
end
methods.CreateFontString=function(self) return widget(nil,self) end
methods.CreateTexture=methods.CreateFontString
function CreateFrame(_,name,parent) return widget(name,parent) end
TooltipDataProcessor={AddTooltipPostCall=function(_,cb) callbacks[#callbacks+1]=cb end}
Enum={TooltipDataType={Item=1}}
UISpecialFrames={}
-- On screen: shown itself and inside shown frames only.
local function shown(f)
    while f do
        if not f.visible then return false end
        f=f.parent
    end
    return true
end
local function visible(text)
    for _,f in ipairs(frames) do
        if f.value and f.value:find(text,1,true) and shown(f) then return f end
    end
end
-- What the row with this exact title says on its right side.
local function state(title)
    for _,f in ipairs(frames) do
        local row=f.parent
        if f.value==title and shown(f) and row and rawget(row,"text")==f then return row.right.value end
    end
    error("no row: " .. title)
end
local function click(label)
    local control
    -- An exact label (a tab or a button) wins over longer text that only contains it.
    for _,f in ipairs(frames) do
        if not control and f.value==label and shown(f)
            and (f.scripts.OnClick or f.parent and f.parent.scripts.OnClick) then control=f end
    end
    control=assert(control or visible(label),label)
    if not control.scripts.OnClick then control=control.parent end
    assert(control.scripts.OnClick,label)(control)
end

dofile("addon/FCCResearchPack/ResearchData.lua")
dofile("addon/FCCResearchPack/GearCatalog.lua")
dofile("addon/FCCResearchPack/BuildResearch.lua")
assert(loadfile(base .. "SpecGuides.lua"))("ForeverCommandCenter",ns)
assert(loadfile(base .. "GearRules.lua"))("ForeverCommandCenter",ns)
assert(loadfile(base .. "BuildResearch.lua"))("ForeverCommandCenter",ns)
local savedPack = FCCResearchPackData
local search
for _,width in ipairs({640, 1440}) do
    frames, events, callbacks = {}, {}, {}
    UIParent, Minimap=widget("UIParent"), widget("Minimap")
    UIParent:SetSize(width,600); Minimap:SetSize(140,140)
    FCCDB={schemaVersion=2,characters={}}
    FCCPersonalDB=nil
    assert(loadfile(base .. "Style.lua"))("ForeverCommandCenter",ns)
    assert(loadfile(base .. "ResearchUI.lua"))("ForeverCommandCenter",ns)
    assert(loadfile(base .. "TalentTrees.lua"))("ForeverCommandCenter",ns)
    assert(loadfile(base .. "TalentPlan.lua"))("ForeverCommandCenter",ns)
    assert(ns.parsePersonalPlan("FCCPLAN1:220606=t,23198=o")[23198]=="owned")
    assert(not ns.parsePersonalPlan("FCCPLAN1:1=t,1=i"))
    assert(not ns.parsePersonalPlan("FCCPLAN1:2147483648=t"))
    assert(not ns.parsePersonalPlan("FCCPLAN1:2=t,"))
    events[1][1].scripts.OnEvent(events[1][1], "PLAYER_LOGIN")
    local open, window
    for _,f in ipairs(frames) do if f.name=="FCCResearchMinimapButton" then open=f end end
    assert(open); open.scripts.OnClick()
    for _,f in ipairs(frames) do
        if f.name=="FCCResearchWindow" then window=f end
        if f.scripts.OnTextChanged then search=f end
    end
    assert(window:IsShown() and window:GetWidth() < width and search)
    -- One size for every tab and subview: switching tabs must not move or resize the window.
    local w0, h0 = window:GetWidth(), window:GetHeight()
    local function sameSize(where)
        assert(window:GetWidth()==w0 and window:GetHeight()==h0, "window size changed on " .. where)
    end
    ns.updateSnapshot({name="Synthetic Druid",level=52,classFile="DRUID",gameBuild="1.60.1.71139",talentStatus="ok",talents=rows})
    assert(visible("Character Briefing") and not search:IsShown())
    assert(not visible("More"), "no More menu: every tab is on the tab row")
    sameSize("Briefing")
    for _,tab in ipairs({"Talents","Professions","Legacy"}) do click(tab); assert(visible(tab)); sameSize(tab) end
    -- The strip under the tabs moves straight from one Gear view to the next, no Back needed.
    click("Gear"); sameSize("Gear")
    for link,title in pairs({Upgrades="Next upgrades",Dungeons="Upgrades by dungeon",Targets="Gear targets",Research="Best gear for",Patch="Patch simulations"}) do
        click(link); assert(visible(title), link); local back=visible("Back"); assert(not back or back.value~="Back", link); sameSize(link)
    end
    click("Research"); click("Earlier studies"); assert(visible("Findings") and visible("Mission ")); click("Best gear"); assert(not visible("Mission "))
    click("Worn"); assert(visible("Main hand"), "Worn shows the equipment")
    click("Briefing")
    sameSize("Briefing")
    assert(loadfile(base .. "Legacy.lua"))("ForeverCommandCenter",ns)
    assert(loadfile(base .. "LegacyRoute.lua"))("ForeverCommandCenter",ns)
    local challenge={name="Novice Spelunker",id=62031,complete=false, points=1, criteria={
        {index=1,name="Shadowfang Keep",assetID=4275,complete=false},
        {index=2,name="Wailing Caverns"},
        {index=3,name="The Deadmines",complete=true},
    }}
    -- A level 52 character can see a missing run for two other characters.
    local main={name="Main",level=52,legacy={hardcore=false,capturedAt=90,challenges={challenge}}}
    local alt={name="Mage",level=22,legacy={hardcore=false,capturedAt=95,pointBudget=2}}
    FCCDB.characters={main=main,alt=alt,low={name="Rogue",level=20,legacy={hardcore=false}},
        hc={name="Hardcore",level=25,legacy={hardcore=true}},unknown={name="Unknown",level=25,legacy={}}}
    ns.updateSnapshot(main)
    assert(visible("Shadowfang Keep") and visible("Level 20-30") and visible("Mage L22, Rogue L20"))
    assert(not visible("Hardcore L25") and not visible("Unknown L25"))
    ns.updateSnapshot(alt)
    click("Shadowfang Keep")
    assert(visible("Novice Spelunker") and state("Shadowfang Keep")=="Level 20-30 · In range now")
    click("Back"); assert(visible("Legacy points · budget 2"))
    click("Briefing")
    alt.legacy.challenges={{id=64016,name="Novice Spelunker",points=1,criteria={{index=1,assetID=4275,complete=true}}}}
    ns.updateSnapshot(main)
    assert(not visible("Shadowfang Keep"))
    assert(challenge.criteria[1].complete==false, "sharing must not rewrite a saved observation")
    local finished={id=64016,name="Novice Spelunker",points=1,complete=true}
    alt.legacy.challenges={finished}
    ns.updateSnapshot(main)
    click("Legacy"); click("To do"); assert(not visible("Novice Spelunker"), "To do hides finished challenges")
    click("Complete"); click("Novice Spelunker"); equal(state("Shadowfang Keep"),"Complete")
    FCCDB.characters={}
    main.legacy.challenges={challenge,finished}
    assert(#ns.briefingDungeons(main,{})==0, "challenge aliases also merge without alts")
    ns.updateSnapshot({name="Synthetic Mage",level=22,legacy={capturedAt=1700000000,challenges={challenge}}})
    click("Legacy"); click("To do")
    assert(visible("In range now")); equal(state("Shadowfang Keep"),"Level 20-30")
    assert(not visible("Wailing Caverns"))
    equal(state("Novice Spelunker"),"1/3 · +1")
    click("Novice Spelunker")
    equal(state("Novice Spelunker"),"Missing · +1 Legacy"); assert(visible("1 of 3 done"))
    equal(state("Shadowfang Keep"),"Level 20-30 · In range now")
    equal(state("Wailing Caverns"),"Not observed"); equal(state("The Deadmines"),"Complete")
    ns.updateSnapshot({name="Vanu Naatti",level=27,legacy={capturedAt=1700000000,pointBudget=4,challenges={challenge},
        allocations={{tree="Adventure",nodeID=1,rank=2,name="Well Rested"},{tree="Professions",nodeID=2,rank=1}}}})
    ns.showSection("Legacy"); click("To do")
    assert(visible("Legacy points · 3/4 spent · 1 free") and visible("Adventure 2 · Professions 1 · Resourcefulness 0"))
    assert(visible("In range now") and visible("Shadowfang Keep"))
    ns.updateSnapshot({name="Vanu Naatti",level=52,legacy={capturedAt=1700000000,challenges={challenge}}})
    ns.showSection("Legacy"); click("To do")
    assert(not visible("In range now") and not visible("Shadowfang Keep"))
    -- The only in-range dungeon is on the last page of the list.
    local many = {}
    for i=1,18 do
        many[i]={id=70000+i,name=string.format("Challenge %02d",i),complete=false,points=1,
            criteria={{index=1,complete=true},{index=2,complete=false}}}
    end
    many[19]={id=70019,name="Zoned out",complete=false,points=1,criteria=challenge.criteria}
    ns.updateSnapshot({name="Synthetic Mage",level=22,legacy={capturedAt=1700000000,challenges=many}})
    ns.showSection("Legacy"); click("To do")
    assert(visible("Challenge 01") and visible("Page 1 of 5") and not visible("Zoned out"))
    for _=1,4 do click("Next") end
    assert(visible("Page 5 of 5") and visible("Zoned out"))
    local wheel
    for _,f in ipairs(frames) do wheel=wheel or f.scripts.OnMouseWheel end
    wheel(nil,1); assert(visible("Page 4 of 5"), "the wheel turns the page when nothing scrolls")
    wheel(nil,-1); assert(visible("Page 5 of 5"))
    click("Next"); assert(visible("Page 5 of 5"), "Next stops on the last page")
    for _=1,4 do click("Previous") end
    assert(visible("Challenge 01") and visible("Page 1 of 5"))
    click("Shadowfang Keep")
    assert(visible("Zoned out") and state("Shadowfang Keep")=="Level 20-30 · In range now" and visible("Sync"))
    sameSize("Legacy suggestion")
    -- The save reminder: only a click saves, and a fight hides it.
    do
        local saves, real, prompt = 0, ns.syncNow, nil
        ns.syncNow=function() saves=saves+1 end
        assert(ns.showSyncPrompt())
        for _,f in ipairs(frames) do if f.name=="FCCSyncPrompt" then prompt=f end end
        assert(prompt and prompt.visible and visible("Save for your apps?") and saves==0)
        click("Later"); assert(not prompt.visible and saves==0)
        ns.showSyncPrompt(); click("Save now"); assert(not prompt.visible and saves==1)
        ns.showSyncPrompt(); prompt.scripts.OnEvent(prompt,"PLAYER_REGEN_DISABLED"); assert(not prompt.visible and saves==1)
        ns.syncNow=real
    end
    -- The route opens first and follows the characters; the small window opens for free points only.
    do
        FCCDB.characters={}
        FCCPersonalDB.ui.legacyPopup, FCCPersonalDB.ui.legacyPopClosedAt=nil,nil
        local pop
        local function popped() for _,f in ipairs(frames) do if f.name=="FCCLegacyRoutePopup" then pop=f end end; return pop~=nil and pop.visible end
        local function druid(budget, rank)
            return {name="Vanu Naatti",classFile="DRUID",level=35,professions={{name="Leatherworking",rank=120,maxRank=150}},
                legacy={capturedAt=1,pointBudget=budget,challenges={challenge},allocations={{tree="Adventure",nodeID=1,rank=rank,name="Well Rested"}}}}
        end
        ns.closeLegacyPopup()
        ns.updateSnapshot(druid(3,3)); assert(not popped(), "nothing to spend, no window")
        ns.showSection("Legacy")
        assert(visible("Next 13 points, cheapest first") and visible("3 of 16 earned"))
        assert(visible("Vanu Naatti: Leatherworking 120 to 150"))
        for _=1,2 do click("Next") end; assert(visible("Vanu Naatti: level 35 to 45"))
        ns.updateSnapshot(druid(4,3)); assert(popped() and visible("1 Legacy point to spend") and visible("Suggested: Well Rested 4/5"))
        assert(visible("Next for you") and visible("On your account"))
        ns.closeLegacyPopup(); ns.updateSnapshot(druid(4,3)); assert(not popped(), "closed stays closed for the same points")
        ns.updateSnapshot(druid(5,3)); assert(popped(), "a new point opens it again")
        ns.updateSnapshot(druid(5,5)); assert(not popped(), "spent points close it")
        FCCPersonalDB.ui.legacyPopup=false
        ns.updateSnapshot(druid(6,5)); assert(not popped(), "off means off")
        ns.toggleLegacyPopup(); assert(popped() and visible("Auto-open: off")); click("Auto-open: off"); assert(visible("Auto-open: on"))
        ns.toggleLegacyPopup(); assert(not popped())
        local fight=InCombatLockdown
        InCombatLockdown=function() return true end
        ns.updateSnapshot(druid(7,5)); assert(not popped(), "never opens in combat")
        InCombatLockdown=fight
        ns.updateSnapshot(druid(5,5))
        -- Beside the game's own Legacy window.
        local hooks={}
        LegacySystemFrame={HookScript=function(_,k,v) hooks[k]=v end,IsShown=function() return false end}
        ns.hookLegacyWindow(); hooks.OnShow(); assert(popped()); hooks.OnHide(); assert(not popped())
        LegacySystemFrame=nil
        ns.updateSnapshot({name="Hc",level=20,legacy={hardcore=true,capturedAt=1,challenges={challenge}}})
        ns.showSection("Legacy"); assert(visible("not Hardcore"))
    end
    ns.updateSnapshot({name="Synthetic Druid",level=22,classFile="DRUID",equipment={{slot=15,itemID=1}}})
    click("Gear"); click("Dungeons"); click("The Deadmines")
    assert(visible("Smite's Mighty Hammer")); assert(visible("Mr. Smite"))
    click("Smite's Mighty Hammer"); assert(visible("Mr. Smite"))
    click("Gear"); search:SetText("7230"); search.scripts.OnTextChanged(); click("Smite's Mighty Hammer")
    assert(visible("Mr. Smite"))
    search:SetText(""); search.scripts.OnTextChanged()
    ns.updateSnapshot({name="Synthetic Mage",level=15,classFile="MAGE",professions={{name="Tailoring",rank=35,maxRank=75}}})
    click("Professions"); assert(visible("Tailoring + Engineering")); equal(state("Tailoring"),"35/75")
    assert(not visible("Rogue · Herbalism + Skinning") and not visible("Idol of the Dream"))
    click("Alliance plan"); assert(visible("Planned coverage 9/9"))
    click("Next"); assert(visible("Rogue · Herbalism + Skinning")); click("My skills")
    local capped={{name="Tailoring",rank=75,maxRank=75}}
    ns.updateSnapshot({name="Synthetic Mage",level=15,classFile="MAGE",professions=capped})
    assert(visible("Check trainer"))
    ns.updateSnapshot({name="Synthetic Mage",level=15,classFile="MAGE",lastKnownProfessions=capped})
    equal(state("Tailoring"),"75/75 · last known"); assert(not visible("Check trainer"))
    ns.updateSnapshot({name="Synthetic Druid",level=52,classFile="DRUID",gameBuild="1.60.1.71139",talentStatus="ok",talents=rows})
    click("Gear"); click("Dungeons"); click("Blackrock Depths")
    -- Researched idols come right after the upgrades, before the other loot.
    for _=1,4 do if not visible("Idol of Ferocity") then click("Next") end end
    assert(visible("Idol of Ferocity"))
    -- The role and phase filters belong to the research lists.
    click("Gear"); search:SetText("Idol of Ferocity"); search.scripts.OnTextChanged()
    click("Role: all"); assert(visible("Idol of Ferocity"))
    click("Role: cat"); assert(not visible("Blackrock Depths"))
    click("Role: bear"); search:SetText(""); search.scripts.OnTextChanged()
    click("Gear"); search:SetText("220606"); search.scripts.OnTextChanged(); click("Idol of the Dream")
    click("Target"); equal(FCCPersonalDB.items[220606], "target")
    click("Target"); equal(FCCPersonalDB.items[220606], nil); click("Target")
    ns.showSection("Overview"); sameSize("Briefing"); click("Idol of the Dream")
    assert(visible("Back"), "an item opened from the Briefing has Back beside the tabs"); sameSize("item from Briefing")
    click("Back"); sameSize("Briefing")
    local tip = {lines={},AddLine=function(self, line) self.lines[#self.lines+1]=line end}
    callbacks[1](tip,{id=220606}); assert(#tip.lines>0)
    local count=#tip.lines
    callbacks[1](tip,{id=blocked}); equal(#tip.lines,count)
    FCCDB.advisorTooltips=false
    callbacks[1](tip,{id=220606}); equal(#tip.lines,count)
    open.scripts.OnClick(); assert(not window:IsShown())
    open.scripts.OnClick(); assert(window:IsShown()); equal(FCCPersonalDB.items[220606],"target")
    FCCResearchPackData=nil
    ns.updateSnapshot(nil); assert(visible("Research Pack missing"))
    FCCResearchPackData=savedPack
end
local packet="FCCSIM1;ctx=Cat raid boss from behind  3 min;m=DPS 491.6;t=050021-541-055;r=16934:5:Ferocity,16858:2:Feral Aggression;th=Bite energy target=35,Bite minimum Rip remaining without Blood Frenzy=0s,Barkskin health threshold=60%"
local build=assert(ns.parseSimBuild(packet))
equal(build.talents,"050021-541-055"); equal(#build.ranks,2); equal(build.thresholds[3].value,"60%")
assert(not ns.parseSimBuild("FCCSIM1;t=9-9-9"))
assert(not ns.parseSimBuild("FCCSIM1;t=05-5-5;r=1:7:Bad"))
assert(not ns.parseSimBuild("FCCSIM1;t=05-5-5;th=Bad|cff=1"))
assert(not ns.parseSimBuild("FCCPLAN1:1=t"))
FCCPersonalDB.simBuild=build
ns.updateSnapshot({name="Synthetic Druid",level=60,classFile="DRUID",talentStatus="ok",talents={{spellID=16934,rank=5,name="Ferocity"}}})
ns.showSection("Talents")
assert(visible("Next talent: Feral Swiftness 1/2 (Feral Combat)"))
click("Pick order"); equal(state("Feral Swiftness  0 > 1/2"),"Point 6 · level 15")
equal(state("Furor  0 > 4/5"),"Points 7-10 · level 16")
click("Build"); equal(state("Bite energy target"),"35"); equal(state("Cat raid boss from behind  3 min"),"DPS 491.6")
click("Tree")
-- The tree: the next talent's tree is open, ranks are the plan's, "now" is what the character has.
local function cell(name)
    for _,f in ipairs(frames) do
        if f.value==name and f.visible and f.parent and f.parent.visible and type(f.parent.glow)=="table" then return f.parent end
    end
end
assert(visible("Feral Combat  10") and visible("Restoration  10") and visible("Balance  8"))
local swift, ferocity, furor = assert(cell("Feral Swiftness")), assert(cell("Ferocity")), assert(cell("Furor"))
assert(swift.glow:IsShown() and not ferocity.glow:IsShown(), "next talent is framed")
equal(ferocity.rank.value, "5/5"); assert(not ferocity.now:IsShown())
equal(furor.rank.value, "4/5"); equal(furor.now.value, "now 0")
assert(visible("Gold frame: pick this next"))
click("Restoration  10")
assert(cell("Heart of the Wild") and not cell("Ferocity"), "tabs switch the tree")
equal(cell("Naturalist").rank.value, "5/5")
ns.showSection("Talents"); assert(cell("Heart of the Wild"), "the chosen tree stays open")
equal(build.class,nil)
assert(not ns.parseSimBuild("FCCSIM1;c=DEATHKNIGHT;t=05-5-5"))
assert(not ns.parseSimBuild("FCCSIM1;c=MAGE;t=0000000000000000000000-5-5"))
local mage=assert(ns.parseSimBuild("FCCSIM1;ctx=Talent plan;c=MAGE;t=23-5-05"))
equal(mage.class,"MAGE"); equal(#mage.ranks,4); equal(mage.ranks[1].name,"Wand Specialization")
local fresh=assert(ns.parseSimBuild(packet..";e=v1.0.35;d=2026-12-10"))
equal(fresh.engine,"v1.0.35"); equal(fresh.simulatedOn,"2026-12-10")
assert(not ns.parseSimBuild(packet..";e=v1|bad").engine)
local realBuildInfo=GetBuildInfo
GetBuildInfo=function() return "1.60.1","71139","Dec 1 2026",11506 end
fresh.gameBuild="1.60.1.71000"; fresh.importedAt=1000
assert(ns.simBuildStale(fresh,2000):find("game updated",1,true))
fresh.gameBuild=ns.gameBuild(); assert(not ns.simBuildStale(fresh,2000))
assert(ns.simBuildStale(fresh,1000+15*86400):find("15 days ago",1,true))
FCCPersonalDB.simBuild=fresh; fresh.gameBuild="1.60.1.71000"
ns.showSection("Talents"); assert(visible("May be out of date")); click("Build"); assert(visible("Recommendation may be out of date"))
FCCPersonalDB.simBuild=nil; ns.showSection("Talents")
assert(visible("No talent plan yet") and visible("Your talents now"))
equal(cell("Ferocity").rank.value, "5/5"); equal(cell("Furor").rank.value, "0/5"); assert(not cell("Furor").glow:IsShown())
FCCPersonalDB.simBuild=fresh
-- Points off the plan: respec first, so the tree frames no next pick.
FCCPersonalDB.simBuild=assert(ns.parseSimBuild("FCCSIM1;ctx=Respec;c=DRUID;t=-05")); ns.showSection("Talents")
assert(visible("Respec needed: Ferocity has 5, the plan has 0.")); assert(visible("Red frame: more points than the plan"))
assert(cell("Furor") and not cell("Furor").glow:IsShown() and not cell("Ferocity").glow:IsShown())
FCCPersonalDB.simBuild=fresh
-- Readiness ticks saved under the original key (with an en dash) still show as done.
FCCPersonalDB.readiness={["Enchanting 1–300 -kustannus arvioitu"]=true}
ns.showSection("Crafting"); click("Idol of the Dream"); equal(state("Enchanting 1-300 cost estimated"),"Done")
equal(state("Leatherworking materials stocked"),"To do")
GetBuildInfo=realBuildInfo
assert(loadfile(base .. "GearNames.lua"))("ForeverCommandCenter",ns)
local bare=assert(ns.parseSimBuild("  050021-53200032123012125001-055\n"))
equal(bare.ranks[1].name,"Genesis"); equal(bare.talents,"050021-53200032123012125001-055")
assert(ns.parseSimBuild("/fcc sim FCCSIM1;t=050021-541-055"))
local short=assert(ns.parseSimBuild("FCCSIM1;ctx=New plan;c=DRUID;t=-5;r=16934:5:Ferocity")); equal(short.talents,"-5")
assert(not ns.parseSimBuild("050021-9-055")); assert(not ns.parseSimBuild("( Pawn: v1: \"x\": Agility=1 )"))
local weighted=assert(ns.parseSimBuild("FCCSIM1;ctx=Cat raid;m=DPS 900;t=050021-541-055;w=1:1,0:0.887,18:0.791,28:-0.5"))
equal(weighted.weights[1],1); equal(weighted.weights[18],0.791); equal(weighted.weights[28],-0.5); equal(#weighted.ranks,0)
assert(not ns.parseSimBuild("FCCSIM1;t=05-5-5;w=43:1"))
equal(assert(ns.parseSimBuild("FCCSIM1;t=05-5-5;w=1:1,42:3.1")).weights[42],3.1)
assert(not ns.parseSimBuild("FCCSIM1;t=05-5-5;w=1:1e9"))
C_Item={GetItemStats=function(link) if link=="L" then return {ITEM_MOD_AGILITY_SHORT=4,ITEM_MOD_CRIT_RATING_SHORT=10,ITEM_MOD_SPIRIT_SHORT=3} end end,
    GetItemInfo=C_Item and C_Item.GetItemInfo}
assert(loadfile(base .. "GearNames.lua"))("ForeverCommandCenter",ns)
local pts=ns.itemPoints({link="L",enchantID=247},weighted.weights)
assert(math.abs(pts-(4+7.91+3))<1e-9, pts)
C_Item.GetItemStats=function() return {ITEM_MOD_SPELL_POWER_SHORT=20,ITEM_MOD_INTELLECT_SHORT=10,ITEM_MOD_BLOCK_VALUE_SHORT=5,ITEM_MOD_RANGED_ATTACK_POWER_SHORT=8} end
local caster=assert(ns.parseSimBuild("FCCSIM1;t=05-5-5;w=5:1,3:0.5,24:0.1,15:0.2"))
assert(math.abs(ns.itemPoints({link="C"},caster.weights)-(20+5+0.5+1.6))<1e-9)
equal(ns.enchantName(8481),"Medium Armor Kit"); equal(ns.enchantName(1),"Enchant #1")
FCCPersonalDB.simWeights={w=weighted.weights}
ns.updateSnapshot({name="Synthetic Druid",level=52,classFile="DRUID",equipment={{slot=15,itemID=220606,link="L",enchantID=247}}})
ns.showSection("Gear"); assert(visible("Level 52 ") and visible("Feral Cat") and visible("gear points"))
local function owner(id) return (id:gsub(".",function(c) return string.format("%02x",string.byte(c)) end)) end
local scoped = assert(ns.parseSimBuild("FCCSIM1;c=DRUID;level=60;spec=cat;owner="..owner("name:9:SyntheticDruid")..";t=050021-541-055;w=1:1,18:0.791"))
FCCPersonalDB.simWeights=scoped.scale
local function pickCloak()
    for _,f in ipairs(frames) do
        if rawget(f,"slots") and f.visible and f.slots[15].scripts.OnClick then
            f.slots[15].scripts.OnClick()
            return
        end
    end
    error("No equipped cloak")
end
-- Personal weights only for the very character, role and level 60 they were simulated for; otherwise the build's own.
local function testGear(level, role, first, own)
    FCCPersonalDB.ui.role=role
    ns.updateSnapshot({name="Synthetic Druid",firstName=first,surname="Druid",level=level,classFile="DRUID",equipment={{slot=15,itemID=220606,link="L",enchantID=247}}})
    ns.showSection("Gear"); assert(visible("gear points"))
    assert(visible(role=="bear" and "Feral Bear" or "Feral Cat"))
    pickCloak()
    equal(not not visible("your own simulated weights"),own)
    equal(not not visible("built-in "..(role=="bear" and "Feral Bear" or "Feral Cat").." weights"),not own)
    ns.showSection("Gear")
end
testGear(52,"cat","Synthetic",false)
ns.showSection("Overview"); assert(visible("Rested not reported"))
-- Rested is a share of the level, as in game: 1.5 levels of rested XP is 150%, not 100%.
ns.updateSnapshot({name="Synthetic Druid",level=20,classFile="DRUID",xp=100,xpMax=1000,restedXP=1500})
ns.showSection("Overview"); assert(visible("Rested 150%"))
-- The time to a full pool reads in days and hours, as in the app.
equal(ns.durationText(0.4),"under an hour"); equal(ns.durationText(5),"5 h"); equal(ns.durationText(48),"2 d"); equal(ns.durationText(52.2),"2 d 5 h")
local pool={level=20,xpMax=1000,restedXP=1000,isResting=true,capturedAt=1000,legacy={allocations={}}}
equal(ns.restedText(pool,1000),"100% · full in 3 d 8 h")
equal(ns.restedText(pool,1000+8*3600),"105% · full in 3 d")
equal(ns.restedText(pool,1000+30*86400),"150% · full")
pool.legacy.allocations={{tree="Adventure",rank=5,name="Well Rested"}}
equal(ns.restedText(pool,1000),"100% · full in 4 d 11 h")
pool.legacy=nil; equal(ns.restedText(pool,1000),"at least 100% · full in 3 d 8 h")
pool.isResting=false; equal(ns.restedText(pool,1000+30*86400),"100%")
pool.restedXP=1600; equal(ns.restedText(pool,1000),"at least 160%")
pool.restedXP=nil; equal(ns.restedText(pool,1000),nil)
pool.isResting=true; equal(ns.restedText(pool,1000+8*3600),"at least 5% · full in 9 d 16 h")
pool.level=60; equal(ns.restedText(pool,1000),nil)
ns.showSection("Talents"); click("Build"); assert(visible("Import a "), "importing a build stays on the Talents tab")
testGear(60,"bear","Synthetic",false)
testGear(60,"cat","Different",false)
testGear(60,"cat","Synthetic",true)
-- Opening a worn item must explain the exact copy, even after an enchant or slot change.
local savedStats = C_Item.GetItemStats
C_Item.GetItemStats=function(link)
    if link=="L" then return {ITEM_MOD_AGILITY_SHORT=4,ITEM_MOD_CRIT_RATING_SHORT=10} end
end
pickCloak()
assert(visible("Feral Cat · 14.9 estimated points"))
local oldTooltip, hovered = GameTooltip
GameTooltip={SetOwner=noop,Show=noop,Hide=noop,AddLine=noop,SetHyperlink=function(_,link) hovered=link end}
local heading=assert(visible("Idol of the Dream")).parent
heading.scripts.OnEnter(heading)
GameTooltip=oldTooltip
equal(hovered,"L")
assert(visible("Crit +7.9 · Agility +4.0 · Enchant +3.0"))
local worn={firstName="Synthetic",surname="Druid",level=60,classFile="DRUID",
    equipment={{slot=15,itemID=220606,link="L"}}}
ns.updateSnapshot(worn)
assert(visible("Feral Cat · 11.9 estimated points") and not visible("Enchant +3.0"))
worn.lastKnownEquipment={{slot=15,itemID=220606,link="unavailable",enchantID=247}}
worn.equipment=nil
ns.updateSnapshot(worn)
assert(visible("Last known equipment") and visible("only enchant stats available"))
worn.level=52
ns.updateSnapshot(worn)
assert(visible("Last known equipment") and visible("built-in Feral Cat weights"))
worn.level=60
worn.equipment={{slot=16,itemID=220606,link="L"}}
ns.updateSnapshot(worn)
assert(visible("Main hand") and not visible("estimated points"))
C_Item.GetItemStats=savedStats
testGear(60,"cat","Synthetic",true)
ns.showSection("Overview"); assert(visible("Max level"))
ns.showSection("Overview"); assert(visible("Synthetic Druid"))
-- Other classes: no Cat/Bear research, class icon, own stat weights in tooltips, observed account professions.
equal(ns.classIcon("MAGE"),"Interface\\Icons\\ClassIcon_Mage"); equal(ns.classIcon(nil),"Interface\\Icons\\INV_Misc_Book_09")
FCCDB.characters={a={name="Synthetic Mage",className="Mage",classFile="MAGE",level=15,professions={{name="Tailoring",rank=35,maxRank=75}}},
    b={name="Synthetic Druid",className="Druid",classFile="DRUID",level=52}}
ns.updateSnapshot({name="Synthetic Mage",level=15,classFile="MAGE",professions={{name="Tailoring",rank=35,maxRank=75}}})
assert(not ns.feralResearch())
do  -- Hover and right-click: stats, worn comparison and gear targets without opening the item.
    local savedTip, lines, compared, hidden = GameTooltip, {}, 0, 0
    GameTooltip=setmetatable({AddLine=function(_,t) lines[#lines+1]=t end,SetText=function(_,t) lines[#lines+1]=t end,
        AddDoubleLine=function(_,a,b) lines[#lines+1]=a.." = "..b end,Hide=function() hidden=hidden+1 end},{__index=function() return noop end})
    GameTooltip_ShowCompareItem=function() compared=compared+1 end
    local function said(text) for _,l in ipairs(lines) do if l:find(text,1,true) then return true end end end
    ns.updateSnapshot({name="Synthetic Mage",level=30,classFile="MAGE",equipment={}})
    ns.showSection("Upgrades")
    local best=assert(visible("Best for "),"upgrades are listed"); local item
    for _,f in ipairs(frames) do if shown(f) and f.scripts.OnEnter and rawget(f,"arrow") then item=f; break end end
    item.scripts.OnEnter(item)
    assert(said("points over what you wear now") and said("right-click to mark as target")); equal(compared,1)
    item.scripts.OnLeave(item); equal(hidden,1)
    local id; item.scripts.OnClick(item,"RightButton")
    for k,v in pairs(FCCPersonalDB.items) do if v=="target" then id=k end end
    assert(id and visible("Target"),"right-click marks the target and stays on the list"); assert(visible("Best for "))
    item.scripts.OnClick(item,"RightButton"); equal(FCCPersonalDB.items[id],nil)
    -- An empty slot on the paperdoll names its upgrade.
    lines={}; ns.showSection("Gear")
    assert(visible("Empty|cff")); local slot
    for _,f in ipairs(frames) do if rawget(f,"detail") and f.scripts.OnEnter and shown(f) then slot=f; break end end
    slot.scripts.OnEnter(slot); assert(said("Upgrade: "))
    -- The Briefing card lists every character's rested pool.
    FCCDB.characters.r={name="Resting Rogue",classFile="ROGUE",level=20,xpMax=1000,restedXP=1000,isResting=true,capturedAt=time(),legacy={allocations={}}}
    lines={}; ns.showSection("Overview")
    for _,f in ipairs(frames) do if rawget(f,"restedText") then f.scripts.OnEnter(f) end end
    assert(said("Resting Rogue 20 = 100% · full in 3 d 8 h"))
    FCCDB.characters.r=nil; GameTooltip=savedTip; GameTooltip_ShowCompareItem=nil
    ns.updateSnapshot({name="Synthetic Mage",level=15,classFile="MAGE",professions={{name="Tailoring",rank=35,maxRank=75}}})
end
ns.showSection("Research"); assert(visible("Best gear for Frost") and visible("DPS, simulated at level 60")); assert(not visible("Mission ") and not visible("Earlier studies"))
ns.showSection("Patch"); assert(visible("Patch findings here are Feral Druid simulations"))
ns.showSection("Gear"); assert(not visible("Role: "), "no Cat/Bear filter for a Mage")
assert(visible("Research") and not visible("Patch"), "only the Feral patch notes stay hidden for a Mage")
ns.showSection("Crafting"); assert(not visible("Idol of the Dream"), "the Druid's craft stays off a Mage")
FCCDB.characters.c={name="Old Rogue",className="Rogue",level=26,lastKnownProfessions={{name="Skinning",rank=60,maxRank=75}}}
FCCDB.characters.d={name="New Hunter",className="Hunter",level=5}
ns.showSection("Crafting"); assert(not visible("Old Rogue"))
click("Characters"); equal(state("Synthetic Mage"),"Mage 15"); assert(visible("Tailoring 35/75"))
equal(state("Synthetic Druid"),"Druid 52"); assert(visible("no professions seen yet"))
equal(state("Old Rogue"),"Rogue 26"); assert(visible("Skinning 60/75 · last known"))
click("My skills"); assert(not visible("Old Rogue"))
FCCPersonalDB.simWeights={w=caster.weights,context="Mage Fire raid"}
local mageTip={lines={},AddLine=function(self,line) self.lines[#self.lines+1]=line end,GetItem=function() return "Staff","C" end,NumLines=function(self) return #self.lines end}
FCCDB.advisorTooltips=nil; callbacks[1](mageTip,{id=999001})
-- Weights without an owner are never used: a leveling Mage gets the built-in ones.
assert(mageTip.lines[1]:find("points · Frost",1,true))
mageTip.lines={}
FCCPersonalDB.simWeights={w=caster.weights,context="Mage Fire raid",class="MAGE",level=60,spec="mage",owner=owner("name:9:SyntheticMage")}
ns.updateSnapshot({name="Synthetic Mage",firstName="Synthetic",surname="Mage",level=60,classFile="MAGE"})
callbacks[1](mageTip,{id=999001})
equal(mageTip.lines[1],"FCC · 27.1 points · Mage Fire raid")
-- Every class gets upgrades for its build from its talents, and can pick another one.
FCCPersonalDB.simWeights, FCCPersonalDB.simBuild, FCCPersonalDB.items, FCCPersonalDB.ui.role = nil, nil, {}, nil
local loaded=C_Item.GetItemStats
C_Item.GetItemStats=nil
for class, guide in pairs(ns.specGuideDefaults) do
    FCCPersonalDB.ui.guide=nil
    ns.updateSnapshot({name="Alt",level=32,classFile=class,faction="Alliance",equipment={{slot=15,itemID=1}}})
    ns.showSection("Gear"); assert(visible("Level 32 ") and visible(ns.specGuides[guide].label), class)
    click("Upgrades"); assert(visible("Best for " .. ns.specGuides[guide].label) and visible("no talents spent yet"), class)
    assert(visible("Main hand · ") and visible("Page 1 of "), class .. " has upgrades")
    for i, id in ipairs(ns.gear.guides(class)) do
        click(ns.specGuides[id].label); equal(FCCPersonalDB.ui.guide,id)
        assert(visible("Best for " .. ns.specGuides[id].label) and visible("your choice"), id)
    end
    click("Automatic"); assert(visible("Best for " .. ns.specGuides[guide].label), class)
    -- Dungeons for this level come first, with this class's loot.
    click("Dungeons"); assert(visible("Scarlet Monastery") or visible("The Stockade"), class)
    ns.showSection("Overview"); assert(visible("Best upgrade for "), class)
end
local protection=ns.classTrees("WARRIOR")[3].talents[1]
local tank={name="Alt",firstName="Al",surname="Tank",level=32,classFile="WARRIOR",talents={{spellID=protection[1],rank=2}},equipment={{slot=15,itemID=1}}}
FCCPersonalDB.ui.guide=nil
ns.updateSnapshot(tank); ns.showSection("Upgrades"); assert(visible("Best for Protection") and visible("from your talents"))
-- A build chosen in the app holds until this window has its own choice.
local identity=ns.characterIdentity
ns.characterIdentity=function() return {key="name:2:AlTank"} end
ns.appGuides={["name:2:AlTank"]="warrior-fury"}
ns.updateSnapshot({name="Alt",level=32,classFile="WARRIOR",talents=tank.talents,equipment=tank.equipment})
assert(visible("Best for Fury") and visible("your choice"))
click("Automatic"); assert(visible("Best for Protection"))
ns.characterIdentity, ns.appGuides = identity, nil
-- An item of another class opens with its source, and says so.
search:SetText("Smite's Mighty"); search.scripts.OnTextChanged()
click("Smite's Mighty Hammer"); assert(visible("Requires level 18") and visible("Dungeon · The Deadmines · Mr. Smite") and visible("Level 17-26"))
search:SetText(""); search.scripts.OnTextChanged()
ns.updateSnapshot({name="Alt",level=6,classFile="PRIEST",equipment={{slot=5,itemID=1}}})
ns.showSection("Upgrades"); assert(visible("Item data starts around level 12"))
-- Research covers every build of every class, and its talents can become the talent plan.
FCCPersonalDB.ui.guide=nil
for class in pairs(ns.specGuideDefaults) do
    ns.updateSnapshot({name="Alt",level=32,classFile=class,faction="Alliance",equipment={}})
    ns.showSection("Research")
    for _, id in ipairs(ns.gear.guides(class)) do
        local guide, build = ns.specGuides[id], FCCBuildResearch.builds[id]
        ns.researchView.view, ns.researchView.pool, ns.researchView.build, ns.researchView.slot = "gear", "noraid", id, nil
        ns.showSection("Research"); assert(visible("Best gear for " .. guide.label), id)
        assert(visible(build.evidence=="simulated" and "simulated at level 60" or "estimated, no simulator"), id)
        click("With raids"); equal(ns.researchView.pool,"raid")
        click("By slot"); assert(visible("Best per slot for " .. guide.label), id)
        click("Head"); assert(visible("Head for " .. guide.label) and visible(ns.itemName(build.slots[1].items[1].id)), id)
        assert(#ns.testedFor(build.slots[1].items[1].id,class)>0, id)
        click("Compare builds"); assert(visible("Builds that do the same job"), id)
        click("Talents"); FCCPersonalDB.simBuild=nil
        ns.researchView.view="talents"; ns.showSection("Research"); assert(visible("What the talents are worth"), id)
        equal(ns.useResearchTalents(id), guide.talents and true or nil)
        if guide.talents then equal(FCCPersonalDB.simBuild.talents, guide.talents) end
    end
end
FCCPersonalDB.simBuild=nil
C_Item.GetItemStats=loaded
ns.updateSnapshot({name="Synthetic Druid",level=52,classFile="DRUID"})
assert(ns.feralResearch())
print("FCC Research Lua tests passed")
