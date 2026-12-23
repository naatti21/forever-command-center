-- GearRules.lua against the cases it shares with the app's gear-model.js (tests/test_gear_model.cjs writes them).
local base, ns = "addon/ForeverCommandCenter/", {}
dofile("addon/FCCResearchPack/GearCatalog.lua")
for _, file in ipairs({"Legacy", "SpecGuides", "GearRules"}) do assert(loadfile(base .. file .. ".lua"))("ForeverCommandCenter", ns) end
local gear = ns.gear
local function equal(got, want, what) assert(got == want, what .. ": " .. tostring(got) .. " ~= " .. tostring(want)) end
local function given(text) if text ~= "-" then return text end end
local function numbers(text) local out = {} for n in text:gmatch("%d+") do out[#out + 1] = tonumber(n) end return out end
local weights, cases = {}, 0
for i = 0, 42 do weights[i] = (i * 7 % 13 + 1) / 10 end
for line in io.lines("tests/fixtures/gear-rules.txt") do
    line = line:gsub("\r$", "")
    local word = {}
    for part in line:gmatch("%S+") do word[#word + 1] = part end
    if word[1] == "guide" then
        local id, source = gear.guideFor({class=word[2], role=given(word[3]), chosen=given(word[4]), spent=numbers(word[5]), planned=gear.planPoints(given(word[6]))})
        equal(tostring(id) .. " " .. source, word[7] .. " " .. word[8], line)
    elseif word[1] == "item" then
        local item, who = assert(gear.find(tonumber(word[2])), line), {class=word[3], level=tonumber(word[4]), faction=given(word[5])}
        local slots = "no"
        if gear.canWear(item, who) then slots = table.concat(gear.slotsFor(item, who), ","); if slots == "" then slots = "-" end end
        equal(slots, word[6], line)
    elseif word[1] == "suits" then
        local fits = {}
        for id, guide in pairs(ns.specGuides) do if gear.suitsBuild(gear.find(tonumber(word[2])), tonumber(word[3]), guide) then fits[#fits + 1] = id end end
        table.sort(fits)
        equal(#fits > 0 and table.concat(fits, ",") or "-", word[4], line)
    elseif word[1] == "score" then
        assert(math.abs(gear.score(gear.find(tonumber(word[2])), tonumber(word[3]), weights) - tonumber(word[4])) < 0.002, line)
    end
    if word[1] ~= "#" then cases = cases + 1 end
end
assert(cases > 1000, "the shared cases were read")

-- Every class and build gets upgrades it can wear, use and reach, at any level.
for id, guide in pairs(ns.specGuides) do
    for _, level in ipairs({20, 40, 60}) do
        local who = {class=guide.class, level=level, faction="Alliance"}
        local slots = 0
        for slot, list in pairs(gear.upgrades({}, guide.w, guide, who, nil, 2)) do
            slots = slots + 1
            for i, up in ipairs(list) do
                assert(up.item.reqLvl <= level and gear.canWear(up.item, who) and gear.withinReach(up.item, level), id)
                assert(i == 1 or list[i - 1].gain >= up.gain, "best first")
            end
        end
        assert(slots >= (level < 40 and 9 or 13), id .. " level " .. level .. ": only " .. slots .. " slots")
    end
end
-- A two-hander has to beat both hands, and nothing joins it in the off hand.
local arms, dps = ns.specGuides["warrior-arms"], ns.specGuides["warrior-fury"]
local who = {class="WARRIOR", level=60}
local hammer = {id=1, type=13, hand=4, weapon=9, dps=50, stats={}, routes={}, armor=0, classes="", faction=0}
local sword = {id=2, type=13, hand=2, weapon=9, dps=50, stats={}, routes={}, armor=0, classes="", faction=0}
local function gain(item, worn, guide)
    local out = {}
    gear.gains(item, worn, guide.w, guide, who, function(slot, value) out[slot] = value end)
    return out
end
equal(gain(hammer, {[16]={itemID=9, points=10}, [17]={itemID=8, points=7}}, arms)[16], 50 * arms.w[40] - 17, "two-hander replaces both")
equal(gain(sword, {[16]={itemID=9, points=10, twoHand=true}}, dps)[17], nil, "no off hand beside a two-hander")
equal(next(gain(sword, {[16]={itemID=9}, [17]={itemID=8}}, dps)), nil, "an unread worn item is not guessed at")
-- One Everlook trinket at a time: with one worn, another can only take its place.
local analyzer, field = gear.find(272438), 272437
for id = 272437, 272441 do local other = gear.find(id); if other and id ~= 272438 and other.unique == 7071 then field = id end end
equal(analyzer.unique, 7071, "shared limit")
local caster = ns.specGuides["mage-frost"]
local function trinket(worn)
    local out = {}
    gear.gains(analyzer, worn, caster.w, caster, {class="MAGE", level=60}, function(slot) out[#out + 1] = slot end)
    return table.concat(out, ",")
end
equal(trinket({[13]={itemID=field, points=0}}), "13", "limited trinket"); equal(trinket({[13]={itemID=9, points=0}}), "13,14", "free trinket")
-- Other classes' rows stay unsplit strings; the lookup by id still finds them.
equal(gear.find(7230).name, "Smite's Mighty Hammer", "lookup"); equal(gear.find(123456789), nil, "unknown id")
print("Gear rules Lua tests passed: " .. cases .. " shared cases")
