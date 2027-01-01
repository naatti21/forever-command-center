-- Scene for tools/preview_addon.py: one made-up account, the view picked with FCC_VIEW (see VIEWS below).
local base, ns = "addon/ForeverCommandCenter/", {}
local view = os.getenv("FCC_VIEW") or "briefing"
dofile("addon/FCCResearchPack/ResearchData.lua"); dofile("addon/FCCResearchPack/Mission007Candidate.lua")
local pack = {}
dofile("addon/FCCResearchPack/GearCatalog.lua"); dofile("addon/FCCResearchPack/BuildResearch.lua")
for _, item in ipairs(FCCResearchPackData.items) do pack[item.id] = item end
C_Item = {GetItemInfo=function(id)
    local item = pack[id] or ns.gear and ns.gear.find(id)
    return item and item.name or "Item #" .. id, "item:" .. id, item and item.quality or 3, nil, nil, nil, nil, nil, nil, "Interface\\Icons\\item" .. id
end, GetItemStats=function() return {ITEM_MOD_AGILITY_SHORT=12, ITEM_MOD_STAMINA_SHORT=9} end}
C_Spell = {GetSpellTexture=function(id) return "Interface\\Icons\\spell" .. id end}
time, date = os.time, os.date
FCCPersonalDB = {schemaVersion=1, items={}, materials={}, readiness={}, ui={legacyPopup=false}, tags={}}
local function dungeon(name, done) return {name=name, complete=done} end
local challenges = {
    {id=62031, name="Novice Spelunker", category="Dungeons", complete=false, points=1, criteria={
        dungeon("Ragefire Chasm or Hall of Thanes", true), dungeon("Ruins of Lordaeron", false), dungeon("Wailing Caverns", true),
        dungeon("The Deadmines", false), dungeon("Shadowfang Keep", false), dungeon("Excavation Site: Wetlands")}},
}
for i, c in ipairs({{"Experienced Spelunker", 3, 12}, {"Druid: level 25", 0, 1}, {"Leatherworking 150", 0, 1}, {"Skinning the World", 5, 9},
    {"World Explorer", 11, 40}, {"Mage: level 25", 1, 1}, {"Tailoring 150", 1, 1}, {"Arathi Basin: Exalted", 0, 1}, {"Alterac Valley: Exalted", 0, 1},
    {"Rogue: level 25", 0, 1}, {"Onyxia's Lair", 0, 1}, {"Master Spelunker", 0, 14}}) do
    local criteria = {}
    for k = 1, c[3] do criteria[k] = {index=k, name="Part " .. k, complete=k <= c[2]} end
    challenges[#challenges + 1] = {id=63000 + i, name=c[1], category="Account", complete=c[2] == c[3], points=1, criteria=criteria}
end
for _, c in ipairs(challenges) do for i, k in ipairs(c.criteria) do k.index = i end end
local ids = {}
for id in pairs(pack) do ids[#ids + 1] = id end
table.sort(ids)
local gear = {}
for i, slot in ipairs({1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 18}) do gear[i] = {slot=slot, itemID=ids[i * 3], link="item:" .. ids[i * 3]} end
local me = {name="Sora Vale", firstName="Sora", surname="Vale", level=22, classFile="DRUID", className="Druid", xp=14300, xpMax=23200, restedXP=9100, isResting=true, capturedAt=os.time(),
    gameBuild=FCCResearchPackData.manifest.gameBuild, equipment=gear, talentStatus="ok", talents={{spellID=16934, rank=5, name="Ferocity"}},
    professions={{name="Leatherworking", rank=150, maxRank=150}, {name="Enchanting", rank=88, maxRank=150}, {name="Cooking", rank=41, maxRank=75}, {name="Fishing", rank=12, maxRank=75}},
    legacy={hardcore=false, capturedAt=os.time(), pointBudget=4, challenges=challenges, allocations={{tree="Adventure", nodeID=1, rank=2, name="Well Rested"}}}}
local function alt(name, class, file, level, a, b)
    return {name=name, xpMax=20000, restedXP=level * 500, isResting=level ~= 19, capturedAt=os.time() - level * 3600, className=class, classFile=file, level=level, professions={{name=a, rank=level * 4, maxRank=150}, {name=b, rank=level * 3, maxRank=150}}, legacy={hardcore=false, allocations={}}}
end
FCCDB = {schemaVersion=2, characters={a=me, b=alt("Aino", "Mage", "MAGE", 24, "Tailoring", "Engineering"), c=alt("Otso", "Hunter", "HUNTER", 19, "Skinning", "Mining"),
    d=alt("Repo", "Rogue", "ROGUE", 17, "Herbalism", "Skinning"), e=alt("Valo", "Priest", "PRIEST", 12, "Tailoring", "Herbalism")}}
for line in io.lines(base .. "ForeverCommandCenter.toc") do
    local file = line:match("^(%w+%.lua)")
    if file and file ~= "ForeverCommandCenter.lua" and file ~= "AppPlans.lua" then assert(loadfile(base .. file))("ForeverCommandCenter", ns) end
end
ns.playerClass = function() return "DRUID" end
FCCPersonalDB.simBuild = ns.parseSimBuild("FCCSIM1;ctx=Cat raid boss from behind 3 min;m=DPS 491.6;c=DRUID;t=050021-53200032123012125001-055;th=Bite energy target=35,Barkskin health threshold=60%")
FCCPersonalDB.items[ids[40]], FCCPersonalDB.items[ids[41]] = "target", "target"
-- FCC_CLASS shows the same window for another class, wearing plain gear for its level: FCC_CLASS=WARRIOR:34:2 is a
-- level 34 Warrior with points in the second talent tree.
local class, level, tree = (os.getenv("FCC_CLASS") or ""):match("^(%u+):(%d+):(%d)$")
if class then
    level = tonumber(level)
    local who, worn = {class=class, level=level, faction="Alliance"}, {}
    for _, item in ipairs((ns.gear.items(who))) do
        local slot = ns.gear.slotsFor(item, who)[1]
        if slot and item.reqLvl <= level - 4 and item.quality <= 3 and ns.gear.canWear(item, who) and next(item.stats)
            and not (item.type == 13 and item.hand == 4) then worn[slot] = item end
    end
    me.classFile, me.className, me.level, me.equipment = class, class:sub(1, 1) .. class:sub(2):lower(), level, {}
    for slot = 1, 18 do if worn[slot] then me.equipment[#me.equipment + 1] = {slot=slot, itemID=worn[slot].id, link="item:" .. worn[slot].id} end end
    local first = ns.talentTrees[class] and ns.classTrees(class)[tonumber(tree)].talents[1]
    me.talents = {{spellID=first[1], rank=first[3], name=first[2]}}
    ns.playerClass = function() return class end
    C_Item.GetItemStats, FCCPersonalDB.simBuild, FCCPersonalDB.items = nil, nil, {}
end
ns.toggle(); ns.updateSnapshot(me)
local function press(label)
    local hit = assert(ns.previewFind(label), label)
    hit._scripts.OnClick(hit)
end
local VIEWS = {
    briefing=function() end,
    gear=function() ns.showSection("Gear") end,
    search=function() ns.showSection("Gear"); ns.previewSearch("of the") end,
    item=function() ns.showSection("Gear"); ns.previewItem(ids[40]) end,
    talents=function() ns.showSection("Talents") end,
    order=function() ns.showSection("Talents"); press("Pick order") end,
    build=function() ns.showSection("Talents"); press("Build") end,
    legacy=function() ns.showSection("Legacy") end,
    todo=function() ns.showSection("Legacy"); press("To do") end,
    popup=function() ns.toggle(); FCCPersonalDB.ui.legacyPopup = nil; ns.updateLegacyPopup() end,
    save=function() ns.toggle(); assert(ns.showSyncPrompt()) end,
    challenge=function() ns.showSection("Legacy"); press("To do"); press("Novice Spelunker") end,
    professions=function() ns.showSection("Crafting") end,
    characters=function() ns.showSection("Crafting"); press("Characters") end,
    plan=function() ns.showSection("Crafting"); press("Alliance plan") end,
    dream=function() ns.showSection("Crafting"); press("Idol of the Dream") end,
    dungeons=function() ns.showSection("Dungeons") end,
    upgrades=function() ns.showSection("Upgrades") end,
    dungeon=function() ns.showSection("Dungeons"); press("Shadowfang Keep") end,
    targets=function() ns.showSection("Targets") end,
    research=function() ns.showSection("Research") end,
    slots=function() ns.showSection("Research"); press("By slot") end,
    slot=function() ns.showSection("Research"); press("By slot"); press("Chest") end,
    worth=function() ns.showSection("Research"); ns.researchView.view = "talents"; ns.showSection("Research") end,
    compare=function() ns.showSection("Research"); press("Compare builds") end,
    studies=function() ns.showSection("Research"); press("Earlier studies") end,
}
-- Hooks that find controls by their text, as a player would.
function ns.previewFind(label)
    for _, f in ipairs(PREVIEW_ALL) do
        if f._kind == "font" and f._text == label and f._parent._scripts.OnClick and f._shown and f._parent._shown then return f._parent end
    end
end
function ns.previewSearch(text)
    for _, f in ipairs(PREVIEW_ALL) do if f._scripts.OnTextChanged then f:SetText(text); f._scripts.OnTextChanged(f) end end
end
function ns.previewItem(id) ns.previewSearch(tostring(id)); press(pack[id].name) end
VIEWS[view]()
