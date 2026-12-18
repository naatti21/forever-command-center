-- Run from repository root: lua5.1 tests/inventory_spec.lua
local ns = {}
assert(loadfile("addon/ForeverCommandCenter/Inventory.lua"))("ForeverCommandCenter", ns)

-- Modern container API: stacks summed per item, names when cached, empty slots skipped.
local bags = {[0]={{itemID=2318, stackCount=10}, false, {itemID=2318, stackCount=2}}, [1]={{itemID=2770, stackCount=3}}}
C_Container = {
    GetContainerNumSlots=function(bag) return bags[bag] and #bags[bag] or 0 end,
    GetContainerItemInfo=function(bag, slot) local v = bags[bag] and bags[bag][slot]; return v or nil end,
}
C_Item = {GetItemNameByID=function(id) if id == 2318 then return "Light Leather" end end}
NUM_BAG_SLOTS = 4
local got = ns.readBags(100)
assert(got.capturedAt == 100 and got.used == 3 and got.slots == 4, "bag totals")
assert(got.items[1].id == 2318 and got.items[1].count == 12 and got.items[1].name == "Light Leather")
assert(got.items[2].id == 2770 and got.items[2].count == 3 and got.items[2].name == nil)

-- No answer from the game (no slots at all) keeps the previous capture: nil, never an empty bag.
bags = {}
assert(ns.readBags(1) == nil)
-- An error mid-read is not a partial capture.
bags = {[0]={{itemID=1, stackCount=1}}}
C_Container.GetContainerItemInfo = function() error("not ready") end
assert(ns.readBags(1) == nil)

-- Bank: main bank container and bank bags after the bag slots.
local seen = {}
C_Container = {
    GetContainerNumSlots=function(bag) seen[#seen + 1] = bag; return bag == -1 and 1 or 0 end,
    GetContainerItemInfo=function() return {itemID=4306, stackCount=20} end,
}
NUM_BANKBAGSLOTS = 6
got = ns.readBank(5)
assert(got.items[1].id == 4306 and got.items[1].count == 20)
assert(seen[1] == -1 and seen[2] == 5 and seen[#seen] == 10, "bank bags 5-10")

-- Classic trade skill window: headers skipped, skill-up colours kept.
local list = {{"Leather", "header"}, {"Embossed Leather Gloves", "optimal", 2}, {"Light Armor Kit", "trivial", 0}}
GetNumTradeSkills = function() return #list end
GetTradeSkillInfo = function(i) return list[i][1], list[i][2], list[i][3] end
GetTradeSkillLine = function() return "Leatherworking", 98, 150 end
local r = ns.readRecipes("trade", 7)
assert(r.profession == "Leatherworking" and r.rank == 98 and r.maxRank == 150 and r.capturedAt == 7)
assert(#r.recipes == 2 and r.recipes[1].difficulty == "optimal" and r.recipes[1].available == 2)

-- Enchanting uses the Craft API (name, subName, type, available).
GetNumCrafts = function() return 1 end
GetCraftInfo = function() return "Enchant Bracer - Minor Health", "", "medium", 1 end
GetCraftDisplaySkillLine = function() return "Enchanting", 102, 150 end
r = ns.readRecipes("craft", 8)
assert(r.profession == "Enchanting" and r.recipes[1].difficulty == "medium" and r.recipes[1].available == 1)

-- Closed window: nothing to read.
GetNumTradeSkills = function() return 0 end
assert(ns.readRecipes("trade", 9) == nil)

-- Merge keeps other professions; within one, a read updates the recipes it saw and keeps the rest
-- (collapsed groups or filters hide recipes, and an empty read must not wipe the list).
local merged = ns.mergeRecipes({Enchanting={capturedAt=1, recipes={}}}, {profession="Leatherworking", capturedAt=2, recipes={}})
assert(merged.Enchanting.capturedAt == 1 and merged.Leatherworking.capturedAt == 2)
local before = {Leatherworking={capturedAt=1, rank=90, maxRank=150, recipes={{name="Boots", difficulty="optimal", available=0},
    {name="Belt", difficulty="medium", available=1}}}}
merged = ns.mergeRecipes(before, {profession="Leatherworking", capturedAt=3, rank=95, recipes={{name="Boots", difficulty="medium", available=2}}})
local lw = merged.Leatherworking
assert(lw.capturedAt == 3 and lw.rank == 95 and lw.maxRank == 150 and #lw.recipes == 2)
assert(lw.recipes[1].name == "Boots" and lw.recipes[1].difficulty == "medium" and lw.recipes[2].name == "Belt")
merged = ns.mergeRecipes(before, {profession="Leatherworking", capturedAt=4, recipes={}})
assert(#merged.Leatherworking.recipes == 2, "an empty read keeps the list")

-- Modern API: the craftable count comes from GetCraftableCount.
GetNumTradeSkills = nil
C_TradeSkillUI = {GetAllRecipeIDs=function() return {11} end, GetTradeSkillLine=function() return 1, "Tailoring" end,
    GetRecipeInfo=function() return {name="Linen Bag", learned=true, relativeDifficulty=0} end,
    GetCraftableCount=function(id) assert(id == 11); return 4 end}
r = ns.readRecipes("trade", 10)
assert(r.profession == "Tailoring" and r.recipes[1].available == 4 and r.recipes[1].difficulty == "optimal")
assert(ns.mergeRecipes(nil, nil) == nil)
print("Inventory spec: PASS")
