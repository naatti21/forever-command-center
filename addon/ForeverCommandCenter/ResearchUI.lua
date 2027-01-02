local _, ns = ...
local ui = ns.ui
local C, flat, tip = ui.color, ui.flat, ui.tip
local window, content, tracker, minimap, search, heading, scroll, filter, horizon, back
local tab, selectedItem, selectedDungeon = "Overview", nil, nil
local selectedLegacyChallenge
-- The worn copy picked on the paperdoll (link with suffix, enchant), so its points match the doll.
local selectedEntry
local snapshot, itemIndex, materialInput, indexedPack = nil, {}, nil, nil
-- Reused widgets by kind (rows, sections, choices, pagers): a redraw hides and refills them.
local pools, stripButtons = {}, {}
local statusNames = {target="Target", owned="Owned", ignored="Skipped"}
local slotNames = {"Head", "Neck", "Shoulders", "Shirt", "Chest", "Waist", "Legs", "Feet", "Wrists", "Hands",
    "Ring 1", "Ring 2", "Trinket 1", "Trinket 2", "Back", "Main hand", "Off hand", "Ranged / Relic", "Tabard"}
local professionPlan = {
    {"DRUID", "Druid", "Player-confirmed", "Leatherworking", "Enchanting", "Skinning was replaced. Track Idol of the Dream materials."},
    {"MAGE", "Mage", "Selected", "Tailoring", "Engineering", "Cloth gear, bags and Engineering gadgets."},
    {"HUNTER", "Hunter", "Locked", "Skinning", "Mining", "Leather for Druid, ore for the account."},
    {"SHAMAN", "Shaman", "Partial observation", "Herbalism", "Alchemy", "Herbalism is player-reported. Verify whether Alchemy is learned."},
    {"ROGUE", "Rogue", "Planned", "Herbalism", "Skinning", "Alternative: Herbalism + Leatherworking."},
    {"WARRIOR", "Warrior", "Planned", "Mining", "Blacksmithing", "Supply ore and craft arms and armor."},
    {"PRIEST", "Priest", "Planned", "Tailoring", "Herbalism", "Cloth gear and herbs for Alchemy."},
    {"WARLOCK", "Warlock", "Planned", "Tailoring", "Enchanting", "Cloth gear and disenchanting materials."},
    {"PALADIN", "Paladin", "Planned", "Blacksmithing", "Engineering", "Personal craft and gadget options."},
}
function ns.plannedProfessions(class)
    for _, plan in ipairs(professionPlan) do if plan[1] == class then return {plan[4], plan[5]} end end
end
-- The Research Pack (Cat/Bear findings, Mission 007) is Feral Druid data; other classes get their own
-- numbers from Simulation in the desktop app (/fcc sim brings weights and the talent plan).
local function currentClass()
    local class = ns.playerClass and ns.playerClass()
    if class then return class end
    if type(UnitClass) == "function" then
        local ok, _, file = pcall(UnitClass, "player")
        if ok and type(file) == "string" then return file end
    end
    return snapshot and snapshot.classFile
end
function ns.feralResearch()
    return currentClass() == "DRUID"
end
-- Minimap and window icon: the character's own class, a neutral book before the class is known.
function ns.classIcon(class)
    local names = {DRUID="Druid", HUNTER="Hunter", MAGE="Mage", PALADIN="Paladin", PRIEST="Priest", ROGUE="Rogue",
        SHAMAN="Shaman", WARLOCK="Warlock", WARRIOR="Warrior"}
    local name = names[class or ""]
    return name and ("Interface\\Icons\\ClassIcon_" .. name) or "Interface\\Icons\\INV_Misc_Book_09"
end
local coverage, professionNames = {}, {}
for _, plan in ipairs(professionPlan) do
    for i = 4, 5 do
        local name = plan[i]
        if not coverage[name] then professionNames[#professionNames + 1] = name end
        coverage[name] = (coverage[name] or 0) + 1
    end
end
table.sort(professionNames)
local function safe(value)
    if type(issecretvalue) == "function" and issecretvalue(value) then return nil end
    return value
end

local function research()
    local pack = FCCResearchPackData
    if type(pack) == "table" and type(pack.manifest) == "table" and pack.manifest.schemaVersion == 1 then return pack end
end

local function personal()
    if FCCPersonalDB == nil then FCCPersonalDB = {schemaVersion=1} end
    local p = FCCPersonalDB
    if type(p) ~= "table" or p.schemaVersion ~= 1 then return nil end
    for _, key in ipairs({"items", "materials", "readiness", "ui", "tags"}) do
        if type(p[key]) ~= "table" then p[key] = {} end
    end
    return p
end

function ns.parsePersonalPlan(text)
    if type(text) ~= "string" or #text > 4096 then return end
    local header, rows = text:match("^(FCCPLAN1):([%d=t,o,i]+)$")
    if not header then return end
    local mapped, count = {}, 0
    local marks = {t="target", o="owned", i="ignored"}
    for entry in (rows .. ","):gmatch("(.-),") do
        local id, mark = entry:match("^([1-9]%d*)=([toi])$")
        id = tonumber(id)
        if not id or id > 2147483647 or mapped[id] or count >= 200 then return end
        mapped[id], count = marks[mark], count + 1
    end
    return mapped
end

-- FCCSIM1;ctx=...;c=<CLASS>;m=DPS 491.6;t=<talents>;r=spell:rank:Name,...;th=Name=Value,...;e=<engine>;d=<YYYY-MM-DD>;w=<stat index>:<weight>,...
-- Produced by the app's Simulation and Talents pages. Parsed strictly; nothing is executed.
-- c= is the game class file (DRUID, MAGE, ...); without it the build is Druid (older app versions).
-- A bare talent string (Copy talent string in the app) becomes a build for the player's own class.
-- Hours as a player reads them, the same way as in the app: "5 h", "2 d", "2 d 5 h".
function ns.durationText(hours)
    if hours < 1 then return "under an hour" end
    hours = math.ceil(hours - 1e-6)
    local days, rest = math.floor(hours / 24), hours % 24
    if days == 0 then return rest .. " h" end
    return days .. " d" .. (rest > 0 and " " .. rest .. " h" or "")
end
-- The rested pool now, from a saved observation: 5% of a level per 8 hours in a rest area up to 150%, both +4% per
-- rank of Well Rested. Same model as restedEstimate in the app. nil when there is nothing to estimate from.
-- fraction (of the level), full, growing, hours (to full while resting), atLeast (a lower bound).
function ns.restedEstimate(c, now)
    if type(c) ~= "table" or (c.level or 60) >= 60 then return end
    local max, xp = c.xpMax, c.restedXP
    if type(max) ~= "number" or max <= 0 or (type(xp) ~= "number" and c.isResting ~= true) then return end
    local rank, allocations = nil, type(c.legacy) == "table" and c.legacy.allocations
    if type(allocations) == "table" then
        rank = 0
        for _, a in ipairs(allocations) do
            if type(a) == "table" then
                if a.spellID == 1225478 or a.name == "Well Rested" then rank = tonumber(a.rank) or 0; break end
                -- An Adventure pick without a name might be Well Rested.
                if a.tree == "Adventure" and type(a.name) ~= "string" then rank = nil; break end
            end
        end
    end
    local boost = 1 + 0.04 * (rank or 0)
    local cap, rate, fraction = 1.5 * boost, 0.05 / 8 * boost, (tonumber(xp) or 0) / max
    local atLeast = type(xp) ~= "number" or fraction > cap
    if fraction > cap then return {fraction=fraction, atLeast=true} end
    local growing = c.isResting == true
    if growing and type(now) == "number" and type(c.capturedAt) == "number" and now > c.capturedAt then
        fraction = math.min(cap, fraction + (now - c.capturedAt) / 3600 * rate)
    end
    local full = fraction >= cap - 0.001
    return {fraction=fraction, full=full, growing=growing and not full, hours=(cap - fraction) / rate, atLeast=atLeast or (growing and rank == nil)}
end
function ns.restedText(c, now)
    local e = ns.restedEstimate(c, now)
    if not e then return end
    local text = (e.atLeast and "at least " or "") .. math.floor(100 * e.fraction + 1e-6) .. "%"
    if e.full then return text .. " · full" end
    return e.growing and text .. " · full in " .. ns.durationText(e.hours) or text, e
end

local function talentRanks(class, talents)
    local trees = ns.classTrees and ns.classTrees(class)
    local ranks = trees and ns.talentPlanDecode(trees, talents)
    if not ranks then return end
    local out = {}
    for i, tree in ipairs(trees) do
        for j, talent in ipairs(tree.talents) do
            if ranks[i][j] > 0 then out[#out + 1] = {spellID=talent[1], rank=ranks[i][j], name=talent[2]} end
        end
    end
    return out
end

local function talentsOnly(talents)
    local class = (ns.playerClass and ns.playerClass()) or "DRUID"
    local ranks = talentRanks(class, talents)
    if not ranks then return end
    return {talents=talents, class=class, context="Talent string from the FCC app", metric="", ranks=ranks, thresholds={}}
end

-- Only a deliberately applied level-60 scale can reach Gear, item details or tooltips.
-- Keep earlier unscoped imports on disk, but never guess their owner or specialization.
local function matchingWeights(scale, role)
    if type(scale) ~= "table" or type(scale.w) ~= "table" or not snapshot or snapshot.level ~= 60
        or scale.level ~= 60 or not scale.class or scale.class ~= snapshot.classFile
        or not scale.spec or not snapshot.firstName or not snapshot.surname then return end
    if scale.class == "DRUID" and role and role ~= scale.spec then return end
    local id = "name:" .. #snapshot.firstName .. ":" .. snapshot.firstName .. snapshot.surname
    if snapshot.realm then id = "realm:" .. #snapshot.realm .. ":" .. snapshot.realm .. id end
    local owner = id:gsub(".", function(c) return string.format("%02x", string.byte(c)) end)
    if scale.owner == owner then return scale.w end
end
local function activeWeights(p)
    if type(p) == "table" then return matchingWeights(p.simWeights, p.ui and p.ui.role) end
end

-- The build gear is ranked for: chosen in the Upgrades view, else read from the talents (GearRules.lua).
local guideMemo = {}
-- A build chosen on the app's Equipment page counts as chosen, unless this window has its own choice.
local function chosenGuide(p)
    local own = type(p) == "table" and p.ui and p.ui.guide
    if own and own ~= "auto" then return own end
    local who = not own and type(ns.appGuides) == "table" and ns.characterIdentity and ns.characterIdentity()
    return type(who) == "table" and (ns.appGuides[who.key or ""] or ns.appGuides[who.legacyKey or ""]) or nil
end
local function currentGuide(p)
    local class, s = currentClass(), snapshot
    if not class or not ns.gear or not ns.specGuides then return end
    local plan = type(p) == "table" and type(p.simBuild) == "table" and (p.simBuild.class or "DRUID") == class and p.simBuild.talents or nil
    local chosen, role = chosenGuide(p), type(p) == "table" and p.ui and p.ui.role
    local m = guideMemo
    if m.snapshot ~= s or m.class ~= class or m.plan ~= plan or m.chosen ~= chosen or m.role ~= role then
        local trees, spent = ns.classTrees and ns.classTrees(class), {}
        local learned = trees and s and type(s.talents) == "table" and ns.talentRanksFromRows(trees, s.talents)
        for i, ranks in ipairs(learned or {}) do spent[i] = ns.talentSpent(ranks) end
        m = {snapshot=s, class=class, plan=plan, chosen=chosen, role=role}
        m.id, m.source = ns.gear.guideFor({class=class, chosen=chosen, role=role, spent=spent, planned=ns.gear.planPoints(plan)})
        guideMemo = m
    end
    return m.id and ns.specGuides[m.id], m
end
-- What gear is ranked with: the weights this character simulated itself, or the build's built-in ones. A build
-- chosen by hand wins over weights simulated for another spec. Returns the weights and
-- {name=, note=, guide=, personal=}.
local GUIDE_SOURCE = {chosen="your choice", talents="from your talents", plan="from your talent plan", default="no talents spent yet"}
function ns.gearWeights(p)
    local guide, at = currentGuide(p)
    local own = activeWeights(p)
    if own and (not guide or at.source ~= "chosen" or guide.spec == p.simWeights.spec) then
        local base = guide and guide.spec == p.simWeights.spec and guide or nil
        local w = own
        if base and base.w then
            -- Weights simulated before weapon damage was weighed: borrow it from the same spec's guide.
            w = setmetatable({}, {__index=own})
            for k, v in pairs(own) do w[k] = v end
            for k = 40, 42 do if w[k] == nil then w[k] = base.w[k] end end
        end
        local name = base and base.label or tostring(p.simWeights.spec):sub(1, 40):gsub("|", "||"):upper()
        return w, {name=name, guide=base, personal=true, source=guide and at.source, id=at and at.id, note="your own simulated weights"}
    end
    if not guide then return end
    local name = guide.label .. (guide.evidence == "estimate" and " (estimate)" or "")
    return guide.w, {name=name, guide=guide, source=at.source, id=at.id, note="built-in " .. name .. " weights, " .. GUIDE_SOURCE[at.source]}
end
function ns.wearer()
    return {class=currentClass(), level=snapshot and snapshot.level or 60, faction=snapshot and snapshot.faction}
end

function ns.parseSimBuild(text)
    if type(text) ~= "string" then return end
    text = text:gsub("^%s+", ""):gsub("%s+$", ""):gsub("^/fcc sim%s+", "")
    if text:match("^[0-5]*%-[0-5]*%-[0-5]*$") and #text <= 80 then return talentsOnly(text) end
    if #text > 4096 or text:sub(1, 8) ~= "FCCSIM1;" then return end
    local fields = {}
    for part in (text:sub(9) .. ";"):gmatch("(.-);") do
        local key, value = part:match("^(%a+)=(.*)$")
        if not key or fields[key] then return end
        fields[key] = value
    end
    if fields.c and not (ns.talentTrees and ns.talentTrees[fields.c]) then return end
    local talents = fields.t
    -- Older app builds could drop trailing empty trees ("-5"), so one to three segments are accepted.
    if not talents or not talents:match("^[0-5]*%-?[0-5]*%-?[0-5]*$") or #talents > 80 then return end
    local build = {talents=talents, class=fields.c, context=(fields.ctx or ""):sub(1, 80), metric=(fields.m or ""):sub(1, 40), ranks={}, thresholds={}}
    if ns.talentTrees and not talentRanks(fields.c or "DRUID", talents) then return end
    if fields.e and fields.e:match("^[%w%.%-]+$") and #fields.e <= 40 then build.engine = fields.e end
    if fields.d and fields.d:match("^%d%d%d%d%-%d%d%-%d%d$") then build.simulatedOn = fields.d end
    if fields.w and fields.w ~= "" then
        local weights, count = {}, 0
        for entry in (fields.w .. ","):gmatch("(.-),") do
            if entry ~= "" then
                local index, value = entry:match("^(%d+):(%-?%d+%.?%d*)$")
                index, value = tonumber(index), tonumber(value)
                if not index or index > 42 or not value or math.abs(value) > 100 or count >= 43 then return end
                weights[index], count = value, count + 1
            end
        end
        if count == 0 then return end
        build.weights = weights
        build.scale = {w=weights, class=fields.c, level=tonumber(fields.level), spec=fields.spec,
            owner=fields.owner, context=build.context}
    end
    for entry in ((fields.r or "") .. ","):gmatch("(.-),") do
        if entry ~= "" then
            local spell, rank, name = entry:match("^(%d+):([1-5]):([%a %'%-]+)$")
            if not spell or #build.ranks >= 60 then return end
            build.ranks[#build.ranks + 1] = {spellID=tonumber(spell), rank=tonumber(rank), name=name}
        end
    end
    -- A plan from the Talents page carries only t=; its ranks come from the class's trees.
    if #build.ranks == 0 and not build.weights then build.ranks = talentRanks(fields.c or "DRUID", talents) or {} end
    for entry in ((fields.th or "") .. ","):gmatch("(.-),") do
        if entry ~= "" then
            local name, value = entry:match("^([%w %(%)%-]+)=([%d%.]+[s%%]?)$")
            if not name or #name > 60 or #build.thresholds >= 16 then return end
            build.thresholds[#build.thresholds + 1] = {name=name, value=value}
        end
    end
    return build
end

function ns.gameBuild()
    if type(GetBuildInfo) ~= "function" then return end
    local ok, version, build = pcall(GetBuildInfo)
    if ok and version then return tostring(version) .. (build and "." .. tostring(build) or "") end
end

-- Why a saved simulated build may no longer match the game, or nil while it is fresh.
function ns.simBuildStale(build, now)
    -- A plain talent plan (no simulated number) does not age with the game build.
    if type(build) ~= "table" or build.metric == "" then return end
    local current = ns.gameBuild()
    if build.gameBuild and current and build.gameBuild ~= current then
        return "The game updated since this build was simulated (" .. build.gameBuild .. " to " .. current .. ")."
    end
    now = now or (type(time) == "function" and time())
    if now and build.importedAt and now - build.importedAt > 14 * 86400 then
        return "This build was simulated " .. math.floor((now - build.importedAt) / 86400) .. " days ago."
    end
end

function ns.importSimBuild()
    if not StaticPopupDialogs or not StaticPopup_Show or not personal() then return end
    StaticPopupDialogs.FCC_SIM_BUILD = {
        text="Paste the text from the FCC app (Talents or Simulation > Copy for the addon) with Ctrl+V.",
        button1="Import", button2="Cancel", hasEditBox=true, maxLetters=4096, timeout=0, hideOnEscape=true,
        OnShow=function(dialog)
            -- Long builds must not be cut at the default 255 letters.
            local edit = dialog.EditBox or dialog.editBox
            if edit then pcall(edit.SetMaxLetters, edit, 4096); pcall(edit.SetMaxBytes, edit, 0); edit:SetText(""); pcall(edit.SetFocus, edit) end
        end,
        OnAccept=function(dialog)
            local edit = dialog.EditBox or dialog.editBox
            local got = edit and edit:GetText() or ""
            local build = ns.parseSimBuild(got)
            local p = personal()
            if not build or not p then
                got = got:gsub("|", "||")
                print("FCC: That is not text from the FCC app. It should start with FCCSIM1; but starts with \"" .. got:sub(1, 24) .. "\" (" .. #got .. " characters).")
                print("FCC: In the app, open a simulation result and press Copy for the addon, then Talents > Import a build and Ctrl+V.")
                return
            end
            build.importedAt = type(time) == "function" and time() or nil
            build.gameBuild = ns.gameBuild()
            if build.weights then
                if not matchingWeights(build.scale, p.ui.role) then
                    print("FCC: Weights unchanged. Apply and copy weights for this level 60 character and selected role.")
                    return
                end
                build.scale.importedAt, build.scale.gameBuild = build.importedAt, build.gameBuild
                p.simWeights = build.scale
            end
            if #build.ranks > 0 or not build.weights then
                p.simBuild = build
                print("FCC: Talent plan saved. The game's talent window now marks the next talent; the Talents tab shows the order." .. (build.weights and " Stat weights saved too: Gear shows points." or ""))
                if ns.showSection then ns.showSection("Talents") end
                if ns.updateTalentHighlight then ns.updateTalentHighlight() end
            else
                print("FCC: Stat weights saved. The Gear tab now shows points for each item.")
                if ns.showSection then ns.showSection("Gear") end
            end
        end,
    }
    StaticPopup_Show("FCC_SIM_BUILD")
end

local function importPlan()
    if not StaticPopupDialogs or not StaticPopup_Show or not personal() then return end
    StaticPopupDialogs.FCC_PERSONAL_PLAN = {
        text="Paste FCCPLAN1 for this character. Import updates only the marks in the package.",
        button1="Import", button2="Cancel", hasEditBox=true, maxLetters=4096, timeout=0, hideOnEscape=true,
        OnAccept=function(dialog)
            local edit = dialog.EditBox or dialog.editBox
            local parsed = edit and ns.parsePersonalPlan(edit:GetText())
            local p = personal()
            if not parsed or not p then print("FCC: Invalid Personal Plan."); return end
            for id, mark in pairs(parsed) do p.items[id] = mark end
            ns.updateSnapshot(snapshot)
        end,
    }
    StaticPopup_Show("FCC_PERSONAL_PLAN")
end

local function indexItems(pack)
    if indexedPack ~= pack then
        indexedPack, itemIndex = pack, {}
        for _, item in ipairs(pack and pack.items or {}) do itemIndex[item.id] = item end
    end
    return itemIndex
end

local function itemInfo(id)
    if not C_Item or not C_Item.GetItemInfo then return end
    local ok, name, link, quality, _, _, _, _, _, _, icon = pcall(C_Item.GetItemInfo, id)
    if ok then return safe(name), safe(link), safe(quality), safe(icon) end
end

function ns.itemName(id)
    local item = itemIndex[id] or ns.gear.find(id)
    return item and item.name or itemInfo(id) or "Item #" .. id
end

local function isEquipped(id)
    for _, equipped in ipairs(snapshot and snapshot.equipment or {}) do
        if equipped.itemID == id then return true end
    end
end

local function itemStatus(id)
    local p = personal()
    return isEquipped(id) and "Equipped" or p and statusNames[p.items[id]] or "Unknown"
end

local function routeText(r)
    local routeNames = {drop="Boss", quest="Quest", soldBy="Vendor", crafted="Craft", reputation="Reputation"}
    local label = routeNames[r.kind] or "Acquisition"
    local names = r.npc or r.npcName or r.name or (r.npcId and "NPC " .. r.npcId) or "Unknown"
    if r.kind == "crafted" then names = "Recipe spell " .. (r.spellId or "unknown") end
    if r.id then names = names .. " (#" .. r.id .. ")" end
    if r.zone or r.zoneId then names = names .. " · " .. (r.zone or "Zone " .. r.zoneId) end
    local faction = ({"Alliance", "Horde"})[r.faction]
    if faction then names = names .. " · " .. faction end
    return label .. " · " .. names
end

local function compatible(pack)
    return pack and snapshot and snapshot.gameBuild == pack.manifest.gameBuild
end

local function evidence(pack, key)
    return pack.evidence[key] or pack.evidence.unknown
end

local function matches(item, p, term)
    local role = p and ns.feralResearch() and p.ui.role
    local phase = p and p.ui.horizon
    if role and not item.uses[role] then return false end
    if phase and item.horizon ~= phase then return false end
    return term == "" or (item.name .. " " .. item.id):lower():find(term, 1, true)
end

local tabButtons = {}
local function quality(q)
    local c = ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[q or 1]
    if c then return c.r, c.g, c.b end
    return 0.6, 0.6, 0.6
end

-- Stat weights (the spec's reference stat = 1) arrive with /fcc sim. Item stats come from the game, so random
-- suffixes count; enchant stats come from the WoWSims database in GearNames.lua.
-- Indices are the WoWSims proto Stat enum, as in local_bridge/simulation/weights.py.
local STAT_INDEX = {ITEM_MOD_STRENGTH_SHORT=0, ITEM_MOD_AGILITY_SHORT=1, ITEM_MOD_STAMINA_SHORT=2, ITEM_MOD_INTELLECT_SHORT=3,
    ITEM_MOD_SPELL_HEALING_DONE_SHORT=4, ITEM_MOD_SPELL_DAMAGE_DONE_SHORT=5, ITEM_MOD_SPELL_POWER_SHORT=5,
    ITEM_MOD_SPELL_PENETRATION_SHORT=12, ITEM_MOD_SPIRIT_SHORT=13, ITEM_MOD_ATTACK_POWER_SHORT=14,
    ITEM_MOD_RANGED_ATTACK_POWER_SHORT=15, ITEM_MOD_FERAL_ATTACK_POWER_SHORT=16,
    ITEM_MOD_HIT_RATING_SHORT=17, ITEM_MOD_CRIT_RATING_SHORT=18, ITEM_MOD_HASTE_RATING_SHORT=19,
    ITEM_MOD_ARMOR_PENETRATION_RATING_SHORT=20, ITEM_MOD_EXPERTISE_RATING_SHORT=21, ITEM_MOD_DEFENSE_SKILL_RATING_SHORT=22,
    ITEM_MOD_BLOCK_RATING_SHORT=23, ITEM_MOD_BLOCK_VALUE_SHORT=24, ITEM_MOD_DODGE_RATING_SHORT=25,
    ITEM_MOD_PARRY_RATING_SHORT=26, RESISTANCE0_NAME=27, ITEM_MOD_MANA_REGENERATION_SHORT=31, ITEM_MOD_POWER_REGEN0_SHORT=31}
local function itemStatsOf(link)
    local get = (C_Item and C_Item.GetItemStats) or GetItemStats
    if type(get) ~= "function" or type(link) ~= "string" then return end
    local ok, stats = pcall(get, link)
    if ok and type(stats) == "table" then return stats end
end
-- Only the open item requests a breakdown. Tooltips and the 19 slots just sum points.
local STAT_LABEL = {
    [0]="Strength", [1]="Agility", [2]="Stamina", [3]="Intellect", [4]="Healing", [5]="Spell power",
    [12]="Spell penetration", [13]="Spirit", [14]="Attack power", [15]="Ranged AP", [16]="Feral AP",
    [17]="Hit", [18]="Crit", [19]="Haste", [20]="Armor penetration", [21]="Expertise", [22]="Defense",
    [23]="Block", [24]="Block value", [25]="Dodge", [26]="Parry", [27]="Armor", [31]="MP5",
    [40]="Weapon damage", [41]="Weapon damage", [42]="Ranged damage",
}
-- Which weapon-damage weight an item uses: its slot when worn, else where the game would put it.
local EQUIP_DPS = {INVTYPE_WEAPON=40, INVTYPE_2HWEAPON=40, INVTYPE_WEAPONMAINHAND=40, INVTYPE_WEAPONOFFHAND=41,
    INVTYPE_RANGED=42, INVTYPE_RANGEDRIGHT=42, INVTYPE_THROWN=42}
local function damageIndex(entry)
    if entry.slot then return ns.gear and ns.gear.WEAPON_DPS[entry.slot] end
    local info = C_Item and C_Item.GetItemInfoInstant or GetItemInfoInstant
    if type(info) ~= "function" then return end
    local ok, _, _, _, equip = pcall(info, entry.link)
    return ok and EQUIP_DPS[safe(equip) or ""] or nil
end
function ns.itemPoints(entry, weights, parts)
    if type(weights) ~= "table" or type(entry) ~= "table" then return end
    local total, any = 0, false
    local stats = itemStatsOf(entry.link)
    local dps = stats and stats.ITEM_MOD_DAMAGE_PER_SECOND_SHORT
    local index = type(dps) == "number" and damageIndex(entry)
    if index and weights[index] then
        total, any = weights[index] * dps, true
        if parts then parts[index] = total end
    end
    for key, value in pairs(stats or {}) do
        local index = STAT_INDEX[key]
        if index and weights[index] and type(value) == "number" then
            local points = weights[index] * value
            total, any = total + points, true
            if parts then parts[index] = (parts[index] or 0) + points end
        end
    end
    local enchant = entry.enchantID and ns.gearNames and ns.gearNames.enchantStats[entry.enchantID]
    for index, value in pairs(enchant or {}) do
        local w = weights[index] or (index == 28 and weights[27])
        if w then
            total, any = total + w * value, true
            if parts then parts.enchant = (parts.enchant or 0) + w * value end
        end
    end
    if any then return total, stats ~= nil and next(stats) ~= nil end
end
-- What is worn now, scored without enchants so that a new item is not punished for being unenchanted.
function ns.wornPoints(weights)
    local worn = {}
    for _, e in ipairs(snapshot and (snapshot.equipment or snapshot.lastKnownEquipment) or {}) do
        local known = ns.gear.find(e.itemID)
        local points = ns.itemPoints({link=e.link, slot=e.slot}, weights)
        if not points and known and not (known.suffix and e.suffixID) then points = ns.gear.score(known, e.slot, weights) end
        worn[e.slot] = {itemID=e.itemID, points=points, twoHand=known and known.type == 13 and known.hand == 4 or false}
    end
    return worn
end
local function explainPoints(row, p, link, gain)
    if selectedEntry and not snapshot.equipment then row("Last known equipment") end
    local weights, scale = ns.gearWeights(p)
    if not weights then return end
    local parts, ranked = {}, {}
    local score, hasStats = ns.itemPoints(selectedEntry or {link=link}, weights, parts)
    local known = not score and not selectedEntry and ns.gear.find(selectedItem)
    if known then
        -- The game has not loaded this item yet: the catalogue knows its fixed stats.
        local slot = ns.gear.slotsFor(known, ns.wearer())[1]
        score, hasStats = ns.gear.score(known, slot, weights), true
        for index, value in pairs(known.stats) do parts[index] = (weights[index] or 0) * value end
        local dps = ns.gear.WEAPON_DPS[slot or 0]
        if dps then parts[dps] = (weights[dps] or 0) * known.dps end
        if score == 0 then score = nil end
    end
    if not score then
        row("No weighted stats available for this item.")
        return
    end
    for index, value in pairs(parts) do
        if value ~= 0 then
            ranked[#ranked+1] = {label=STAT_LABEL[index] or "Enchant", value=value}
        end
    end
    table.sort(ranked, function(a,b)
        if math.abs(a.value) == math.abs(b.value) then return a.label < b.label end
        return math.abs(a.value) > math.abs(b.value)
    end)
    local labels, rest = {}, 0
    for i, part in ipairs(ranked) do
        if i <= 3 then labels[i] = string.format("%s %+.1f", part.label, part.value)
        else rest = rest + part.value end
    end
    if #ranked > 3 then labels[4] = string.format("Other %+.1f", rest) end
    row(string.format("%s · %.1f estimated points", scale.name, score), nil, nil, {card=true, color=C.gold,
        sub=#labels > 0 and table.concat(labels, " · ") or nil, right=gain and string.format("%+.1f over worn", gain) or nil, rightColor=C.done})
    if not hasStats then row("Partial estimate · only enchant stats available.") end
    local context = scale.personal and p.simWeights.context
    if type(context) == "string" and context ~= "" then row("Weights · " .. (context:gsub("|","||")), nil, nil, {color=C.muted})
    else row("Weights · " .. scale.note, nil, nil, {color=C.muted}) end
end

-- Points an item adds over what is worn now; nil when it adds none or is worn already.
function ns.gainOver(item, p)
    local weights, info = ns.gearWeights(p)
    if not weights or not item or isEquipped(item.id) then return end
    return ns.gear.bestGain(item, ns.wornPoints(weights), weights, info.guide, ns.wearer())
end
-- Hover card for an item anywhere in the window: the game's own tooltip, the worn item beside it, FCC's points and
-- what a click does. `points` is shown only when the shared tooltip line below did not already add it.
function ns.itemTip(owner, anchor, link, itemID, o)
    if not GameTooltip then return end
    o = o or {}
    GameTooltip:SetOwner(owner, anchor)
    ns.tipPoints = nil
    GameTooltip:SetHyperlink(link or "item:" .. itemID)
    if o.points and ns.tipPoints ~= itemID then
        GameTooltip:AddLine(string.format("FCC · %.1f points%s", o.points, o.name and " · " .. o.name or ""), C.gold[1], C.gold[2], C.gold[3])
    end
    local worn = isEquipped(itemID)
    local gain = not worn and ns.gainOver(ns.gear.find(itemID), personal())
    if gain then GameTooltip:AddLine(string.format("%+.1f points over what you wear now", gain), C.done[1], C.done[2], C.done[3]) end
    if o.upgrade then ns.upgradeLine(o.upgrade) end
    if o.hint then GameTooltip:AddLine(o.hint, C.muted[1], C.muted[2], C.muted[3]) end
    GameTooltip:Show()
    if not worn and type(GameTooltip_ShowCompareItem) == "function" then pcall(GameTooltip_ShowCompareItem, GameTooltip) end
end
function ns.upgradeLine(up)
    GameTooltip:AddLine(string.format("Upgrade: %s %+.1f", up.item.name, up.gain), C.done[1], C.done[2], C.done[3])
    if up.item.routes[1] then GameTooltip:AddLine(ns.gear.routeText(up.item.routes[1]), C.dim[1], C.dim[2], C.dim[3], true) end
end
function ns.hideTip()
    if not GameTooltip then return end
    GameTooltip:Hide()
    for _, t in ipairs({ShoppingTooltip1 or false, ShoppingTooltip2 or false}) do if t then t:Hide() end end
end

function ns.enchantName(id)
    return id and ((ns.gearNames and ns.gearNames.enchants[id]) or ("Enchant #" .. id))
end

-- Paperdoll in the game's own order: left and right of the character, weapons below.
local DOLL_LEFT, DOLL_RIGHT, DOLL_BOTTOM = {1, 2, 3, 15, 5, 4, 19, 9}, {10, 6, 7, 8, 11, 12, 13, 14}, {16, 17, 18}
local doll, briefCard
local function dollSlot(parent)
    local b = CreateFrame("Button", nil, parent, "BackdropTemplate")
    b:SetSize(38, 38)
    flat(b, {0.02, 0.03, 0.05, 1}, {0.3, 0.3, 0.32, 1})
    b.icon = b:CreateTexture(nil, "ARTWORK")
    b.icon:SetPoint("TOPLEFT", 2, -2); b.icon:SetPoint("BOTTOMRIGHT", -2, 2); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
    b.name = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.detail = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b.points = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b:SetHighlightTexture(ui.WHITE)
    local hl = b.GetHighlightTexture and b:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, 0.12) end
    return b
end
local function buildDoll()
    doll = CreateFrame("Frame", nil, content)
    doll.slots = {}
    for _, list in ipairs({DOLL_LEFT, DOLL_RIGHT, DOLL_BOTTOM}) do
        for _, slot in ipairs(list) do doll.slots[slot] = dollSlot(doll) end
    end
    doll.center = CreateFrame("Frame", nil, doll, "BackdropTemplate")
    flat(doll.center, C.field)
    local glow = doll.center:CreateTexture(nil, "BORDER")
    glow:SetPoint("TOPLEFT", 1, -1); glow:SetPoint("TOPRIGHT", -1, -1); glow:SetHeight(120)
    glow:SetTexture(ui.media("fade")); glow:SetVertexColor(C.header[1], C.header[2], C.header[3], 1)
    doll.title = doll.center:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    doll.title:SetPoint("TOP", 0, -8)
    doll.sub = doll.center:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    doll.sub:SetPoint("TOP", doll.title, "BOTTOM", 0, -2)
    local ok, model = pcall(CreateFrame, "PlayerModel", nil, doll.center)
    if ok and model then
        doll.model = model
        model:SetPoint("TOPLEFT", 6, -42); model:SetPoint("BOTTOMRIGHT", -6, 46)
    end
    doll.score = doll.center:CreateFontString(nil, "OVERLAY", "GameFontNormalHuge")
    doll.score:SetPoint("BOTTOM", 0, 20)
    doll.scoreLabel = doll.center:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    doll.scoreLabel:SetPoint("BOTTOM", 0, 6)
end
local function layoutSlot(b, slot, x, y, side)
    b:ClearAllPoints(); b:SetPoint("TOPLEFT", doll, "TOPLEFT", x, y)
    for _, f in ipairs({b.name, b.detail}) do f:ClearAllPoints(); f:SetWidth(150); f:SetJustifyH(side == "right" and "RIGHT" or "LEFT") end
    if side == "right" then
        b.name:SetPoint("TOPRIGHT", b, "TOPLEFT", -6, -3); b.detail:SetPoint("TOPRIGHT", b.name, "BOTTOMRIGHT", 0, -2)
    else
        b.name:SetPoint("TOPLEFT", b, "TOPRIGHT", 6, -3); b.detail:SetPoint("TOPLEFT", b.name, "BOTTOMLEFT", 0, -2)
    end
    b.points:ClearAllPoints(); b.points:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", -2, 2)
end
-- Draws the paperdoll at the top of the scroll area and returns its height.
local function drawDoll(gear, weights, guideName, width, top, onPick, best)
    if not doll then buildDoll() end
    local rowH, cols = 41, width >= 560
    local height = (cols and 9 or 10) * rowH + 4
    doll:ClearAllPoints(); doll:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -top); doll:SetSize(width, height)
    local bySlot, total, scored, missing = {}, 0, false, false
    for _, e in ipairs(gear or {}) do bySlot[e.slot] = e end
    local function place(slot, x, y, side)
        local b, e = doll.slots[slot], bySlot[slot]
        local up = best and best[slot] and best[slot][1]
        local more = up and ui.paint("done", string.format("  %+.1f", up.gain)) or ""
        layoutSlot(b, slot, x, y, side)
        if e then
            local name, link, q, icon = itemInfo(e.itemID)
            name = (e.link and e.link:match("|h%[(.-)%]|h")) or name or ("Item #" .. e.itemID)
            b.icon:SetTexture(icon or "Interface\\Icons\\INV_Misc_QuestionMark"); b.icon:SetDesaturated(false); b.icon:SetAlpha(1)
            local r, g, bl = quality(q)
            if b.SetBackdropBorderColor then b:SetBackdropBorderColor(r, g, bl, 1) end
            b.name:SetText(name); b.name:SetTextColor(r, g, bl)
            b.detail:SetText((e.enchantID and ns.enchantName(e.enchantID) or slotNames[slot]) .. more); b.detail:SetTextColor(e.enchantID and 0.3 or 0.6, e.enchantID and 0.9 or 0.64, e.enchantID and 0.3 or 0.7)
            -- A link the game has not loaded yet has no stats: the catalogue knows the fixed ones.
            local points, known = ns.itemPoints(e, weights), weights and ns.gear.find(e.itemID)
            if not points and known and not (known.suffix and e.suffixID) then points = ns.gear.score(known, slot, weights) end
            if points then total = total + points; scored = true else missing = true end
            b.points:SetText(points and string.format("%.0f", points) or "")
            b:SetScript("OnEnter", function(self)
                ns.itemTip(self, side == "right" and "ANCHOR_LEFT" or "ANCHOR_RIGHT", e.link or link, e.itemID,
                    {points=points, name=guideName, upgrade=up, hint="Click for details"})
            end)
            b:SetScript("OnClick", function() onPick(e.itemID, e) end)
        else
            b.icon:SetTexture("Interface\\PaperDoll\\UI-Backpack-EmptySlot"); b.icon:SetAlpha(0.35)
            if b.SetBackdropBorderColor then b:SetBackdropBorderColor(0.22, 0.22, 0.25, 1) end
            b.name:SetText(slotNames[slot]); b.name:SetTextColor(unpack(C.muted))
            b.detail:SetText((gear and "Empty" or "Unknown") .. more); b.detail:SetTextColor(0.45, 0.47, 0.5)
            b.points:SetText("")
            b:SetScript("OnEnter", up and function(self)
                if not GameTooltip then return end
                GameTooltip:SetOwner(self, side == "right" and "ANCHOR_LEFT" or "ANCHOR_RIGHT")
                GameTooltip:SetText(slotNames[slot], 1, 0.82, 0)
                ns.upgradeLine(up)
                GameTooltip:AddLine("Click for details", C.muted[1], C.muted[2], C.muted[3])
                GameTooltip:Show()
            end or nil)
            b:SetScript("OnClick", up and function() onPick(up.item.id) end or nil)
        end
        b:SetScript("OnLeave", ns.hideTip)
        b:Show()
    end
    if cols then
        for i, slot in ipairs(DOLL_LEFT) do place(slot, 0, -(i - 1) * rowH, "left") end
        for i, slot in ipairs(DOLL_RIGHT) do place(slot, width - 38, -(i - 1) * rowH, "right") end
        local start = math.max(0, (width - 3 * 194 - 12) / 2)
        for i, slot in ipairs(DOLL_BOTTOM) do place(slot, start + (i - 1) * 200, -8 * rowH - 4, "left") end
        doll.center:ClearAllPoints(); doll.center:SetPoint("TOPLEFT", doll, "TOPLEFT", 200, 0); doll.center:SetSize(width - 400, 8 * rowH - 6)
        doll.center:Show()
    else
        local order = {}
        for _, list in ipairs({DOLL_LEFT, DOLL_RIGHT, DOLL_BOTTOM}) do for _, slot in ipairs(list) do order[#order + 1] = slot end end
        for i, slot in ipairs(order) do place(slot, ((i - 1) % 2) * (width / 2), -math.floor((i - 1) / 2) * rowH, "left") end
        doll.center:Hide()
    end
    doll.title:SetText(snapshot and snapshot.name or "")
    local cr, cg, cb = 1, 0.49, 0.04
    local classColor = snapshot and RAID_CLASS_COLORS and RAID_CLASS_COLORS[snapshot.classFile or ""]
    if classColor then cr, cg, cb = classColor.r, classColor.g, classColor.b end
    doll.title:SetTextColor(cr, cg, cb)
    doll.sub:SetText(snapshot and ("Level " .. (snapshot.level or "?") .. " " .. (snapshot.className or "")
        .. (guideName and " · " .. guideName or "")) or "")
    if doll.model and doll.model.SetUnit then pcall(doll.model.SetUnit, doll.model, "player") end
    doll.score:SetText(scored and string.format("%.0f", total) or "")
    doll.scoreLabel:SetText(scored and (missing and "gear points · some items unread" or "gear points") or "")
    doll:Show()
    return height
end

-- Briefing header: class portrait, name, level and an XP bar with the rested part shaded.
local function drawBriefCard(width, top)
    if not briefCard then
        briefCard = CreateFrame("Frame", nil, content, "BackdropTemplate")
        flat(briefCard)
        briefCard.glow = briefCard:CreateTexture(nil, "BACKGROUND", nil, 1)
        briefCard.glow:SetPoint("TOPLEFT", 1, -1); briefCard.glow:SetPoint("BOTTOMRIGHT", -1, 1)
        briefCard.glow:SetTexture(ui.media("fade"))
        briefCard.portrait = ui.portrait(briefCard, 52)
        briefCard.portrait:SetPoint("LEFT", 12, 0)
        briefCard.name = briefCard:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
        briefCard.name:SetPoint("TOPLEFT", 76, -10)
        briefCard.level = briefCard:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        briefCard.level:SetPoint("LEFT", briefCard.name, "RIGHT", 8, 0); briefCard.level:SetTextColor(unpack(C.dim))
        briefCard.rested = CreateFrame("StatusBar", nil, briefCard)
        briefCard.rested:SetPoint("TOPLEFT", 76, -34); briefCard.rested:SetPoint("TOPRIGHT", -12, -34); briefCard.rested:SetHeight(8)
        briefCard.rested:SetStatusBarTexture(ui.WHITE); briefCard.rested:SetStatusBarColor(C.rested[1], C.rested[2], C.rested[3], 0.4)
        briefCard.xp = CreateFrame("StatusBar", nil, briefCard)
        briefCard.xp:SetAllPoints(briefCard.rested)
        briefCard.xp:SetStatusBarTexture(ui.WHITE); briefCard.xp:SetStatusBarColor(unpack(C.xp))
        briefCard.track = briefCard:CreateTexture(nil, "BORDER")
        briefCard.track:SetAllPoints(briefCard.rested); briefCard.track:SetColorTexture(0, 0, 0, 0.4)
        briefCard.info = briefCard:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        briefCard.info:SetPoint("TOPLEFT", briefCard.rested, "BOTTOMLEFT", 0, -6); briefCard.info:SetTextColor(unpack(C.dim))
        briefCard.restedText = briefCard:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        briefCard.restedText:SetPoint("TOPRIGHT", briefCard.rested, "BOTTOMRIGHT", 0, -6); briefCard.restedText:SetTextColor(unpack(C.rested))
    end
    briefCard:ClearAllPoints(); briefCard:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -top); briefCard:SetSize(width, 72)
    local s = snapshot or {}
    briefCard.portrait.icon:SetTexture(ns.classIcon(s.classFile))
    briefCard.name:SetText(s.name or "Character observation unknown")
    local classColor = RAID_CLASS_COLORS and RAID_CLASS_COLORS[s.classFile or ""]
    local r, g, b = C.gold[1], C.gold[2], C.gold[3]
    if classColor then r, g, b = classColor.r, classColor.g, classColor.b end
    briefCard.name:SetTextColor(r, g, b); briefCard.portrait.ring:SetVertexColor(r, g, b); briefCard.glow:SetVertexColor(r, g, b, 0.1)
    briefCard.level:SetText(s.level and ("Level " .. s.level .. (s.className and " · " .. s.className or "")) or "")
    local max = (s.xpMax and s.xpMax > 0) and s.xpMax or 1
    briefCard.xp:SetMinMaxValues(0, max); briefCard.xp:SetValue(s.level == 60 and max or s.xp or 0)
    briefCard.rested:SetMinMaxValues(0, max); briefCard.rested:SetValue(math.min(max, (s.xp or 0) + (s.restedXP or 0)))
    local pct = s.xp and s.xpMax and s.xpMax > 0 and math.floor(100 * s.xp / s.xpMax) or nil
    -- Rested as a share of the level, as players count it: a full pool is 150% (more with Well Rested).
    local restedPct = s.restedXP and s.xpMax and s.xpMax > 0 and math.floor(100 * s.restedXP / s.xpMax) or nil
    briefCard.info:SetText(s.level == 60 and "Max level" or pct and (pct .. "% of level " .. (s.level or "?")) or "XP not reported")
    local now = type(time) == "function" and time() or nil
    local e = s.restedXP and ns.restedEstimate(s, now)
    briefCard.restedText:SetText(s.level == 60 and "" or not s.restedXP and "Rested not reported" or "Rested " .. (restedPct and (restedPct .. "%") or (s.restedXP .. " XP"))
        .. (e and (e.full and " · full" or e.hours and " · full in " .. ns.durationText(e.hours) .. (e.growing and "" or " of rest")) or ""))
    -- Every character's rested pool at a glance: which one to play next.
    if briefCard.EnableMouse then briefCard:EnableMouse(true) end
    briefCard:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        local list = {}
        for _, c in pairs(type(FCCDB) == "table" and type(FCCDB.characters) == "table" and FCCDB.characters or {}) do
            local text, pool = ns.restedText(c, now)
            if text and type(c.name) == "string" then list[#list + 1] = {c=c, text=text, fraction=pool and pool.fraction or 9} end
        end
        table.sort(list, function(a, b) if a.fraction ~= b.fraction then return a.fraction > b.fraction end return a.c.name < b.c.name end)
        GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
        GameTooltip:SetText("Rested on your characters", 1, 0.82, 0)
        if #list == 0 then GameTooltip:AddLine("Log in on a character below level 60 once to see it here.", 0.9, 0.9, 0.9, true) end
        for i = 1, math.min(#list, 12) do
            local c = list[i].c
            local cc = RAID_CLASS_COLORS and RAID_CLASS_COLORS[c.classFile or ""] or {r=1, g=1, b=1}
            GameTooltip:AddDoubleLine(c.name .. " " .. (c.level or "?"), list[i].text, cc.r, cc.g, cc.b, C.rested[1], C.rested[2], C.rested[3])
        end
        GameTooltip:AddLine("Estimate. A full pool is 150% of a level, more with Well Rested. It grows only in an inn, a city or a sleeping bag.", 0.6, 0.6, 0.6, true)
        GameTooltip:Show()
    end)
    briefCard:SetScript("OnLeave", ns.hideTip)
    briefCard:Show()
    return 72
end

-- The chosen gear targets, by name.
local function targetIds(p)
    local ids, name = {}, ns.itemName
    for id, mark in pairs(p and p.items or {}) do if mark == "target" then ids[#ids + 1] = id end end
    table.sort(ids, function(a, b)
        if name(a) == name(b) then return a < b end
        return name(a) < name(b)
    end)
    return ids
end

-- Talent tree like the game's window: one tree at a time behind tabs, icons from the game,
-- the plan's rank on each talent and the next pick framed in gold. Matches the app's Talents page.
local talentBoard, talentTreeKey, talentTreeIndex
local TT = {open={0.36, 0.44, 0.54, 1}, some={0.33, 0.8, 0.55, 1}, max={0.84, 0.67, 0.35, 1},
    locked={0.16, 0.21, 0.29, 1}, next={1, 0.82, 0.29, 1}, over={0.9, 0.3, 0.25, 1}}
local function spellIcon(id)
    local icon
    for _, fn in ipairs({C_Spell and C_Spell.GetSpellTexture or false, GetSpellTexture or false}) do
        if not icon and type(fn) == "function" then
            local ok, value = pcall(fn, id)
            if ok and not (type(issecretvalue) == "function" and issecretvalue(value))
                and (type(value) == "number" or type(value) == "string") then icon = value end
        end
    end
    return icon or "Interface\\Icons\\INV_Misc_QuestionMark"
end
local function edgeBox(frame, size, color)
    local edges = {}
    for k, side in ipairs({"TOP", "BOTTOM", "LEFT", "RIGHT"}) do
        local t = frame:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(unpack(color))
        if k <= 2 then
            t:SetPoint(side .. "LEFT", frame, side .. "LEFT", 0, 0); t:SetPoint(side .. "RIGHT", frame, side .. "RIGHT", 0, 0); t:SetHeight(size)
        else
            t:SetPoint("TOP" .. side, frame, "TOP" .. side, 0, 0); t:SetPoint("BOTTOM" .. side, frame, "BOTTOM" .. side, 0, 0); t:SetWidth(size)
        end
        edges[k] = t
    end
    return edges
end
local function talentCell(parent)
    local b = CreateFrame("Button", nil, parent, "BackdropTemplate")
    b:SetSize(32, 32)
    flat(b, {0.02, 0.03, 0.05, 1}, TT.locked)
    b.icon = b:CreateTexture(nil, "ARTWORK")
    b.icon:SetPoint("TOPLEFT", 2, -2); b.icon:SetPoint("BOTTOMRIGHT", -2, 2)
    b.rank = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b.now = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.now:SetPoint("LEFT", b.rank, "RIGHT", 6, 0); b.now:SetTextColor(unpack(C.muted))
    b.name = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.name:SetPoint("TOPLEFT", b, "TOPRIGHT", 6, -3)
    b.name:SetJustifyH("LEFT"); b.name:SetWordWrap(false)
    b.rank:SetPoint("TOPLEFT", b.name, "BOTTOMLEFT", 0, -3)
    b.glow = CreateFrame("Frame", nil, b)
    b.glow:SetPoint("TOPLEFT", b, "TOPLEFT", -4, 4); b.glow:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 4, -4)
    edgeBox(b.glow, 2, TT.next)
    local anim = b.glow.CreateAnimationGroup and b.glow:CreateAnimationGroup()
    if type(anim) == "table" then
        anim:SetLooping("BOUNCE")
        local fade = anim:CreateAnimation("Alpha")
        if type(fade) == "table" then fade:SetFromAlpha(1); fade:SetToAlpha(0.35); fade:SetDuration(0.8) end
        b.glowAnim = anim
    end
    b:SetHighlightTexture(ui.WHITE)
    local hl = b.GetHighlightTexture and b:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, 0.15) end
    return b
end
local function talentTab(parent)
    local b = CreateFrame("Button", nil, parent)
    b:SetHeight(28)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    b.text:SetPoint("CENTER", 0, 1)
    b.line = b:CreateTexture(nil, "BORDER")
    b.line:SetPoint("BOTTOMLEFT", 4, 0); b.line:SetPoint("BOTTOMRIGHT", -4, 0); b.line:SetHeight(2)
    b.line:SetColorTexture(C.gold[1], C.gold[2], C.gold[3], 1)
    b:SetHighlightTexture(ui.WHITE)
    local hl = b.GetHighlightTexture and b:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, 0.06) end
    return b
end
local function buildTalentBoard()
    talentBoard = CreateFrame("Frame", nil, content, "BackdropTemplate")
    flat(talentBoard, C.field, C.edge)
    talentBoard.cells, talentBoard.lines, talentBoard.tabs = {}, {}, {}
end

-- view = {trees, want (plan or current ranks), have (current ranks or nil), next (tree, index) or nil, tree}
-- Draws the board at `top` and returns its height. onTab(i) switches the shown tree.
local function drawTalentBoard(view, width, top, onTab)
    if not talentBoard then buildTalentBoard() end
    local board, trees, want, have = talentBoard, view.trees, view.want, view.have
    local i = view.tree
    local tree = trees[i]
    for _, c in ipairs(board.cells) do c:Hide() end
    for _, l in ipairs(board.lines) do l:Hide() end
    for _, t in ipairs(board.tabs) do t:Hide() end
    local tabW = width / #trees
    for k, tr in ipairs(trees) do
        local b = board.tabs[k] or talentTab(board)
        board.tabs[k] = b
        b:ClearAllPoints(); b:SetPoint("TOPLEFT", board, "TOPLEFT", (k - 1) * tabW, -4); b:SetWidth(tabW)
        local points = ns.talentSpent(want[k])
        b.text:SetFontObject(tabW < 150 and "GameFontNormalSmall" or "GameFontNormal")
        b.text:SetText(tr.name .. "  " .. points)
        if k == i then b.text:SetTextColor(C.gold[1], C.gold[2], C.gold[3]) else b.text:SetTextColor(unpack(C.muted)) end
        b.line:SetShown(k == i)
        b:SetScript("OnClick", function() onTab(k) end)
        b:Show()
    end
    local rows, cols = 0, 4
    for _, t in ipairs(tree.talents) do rows = math.max(rows, t[4] + 1) end
    -- Icon with its name and rank beside it: seven rows fit the window without scrolling.
    local colW, pitch, gridTop = (width - 16) / cols, 41, 40
    local function cellXY(t) return 12 + t[5] * colW, -(gridTop + t[4] * pitch) end
    local spentHere = ns.talentSpent(want[i])
    local used = 0
    local function line(x, y, w, h, lit)
        used = used + 1
        local l = board.lines[used] or board:CreateTexture(nil, "BACKGROUND", nil, 2)
        board.lines[used] = l
        l:ClearAllPoints(); l:SetPoint("TOPLEFT", board, "TOPLEFT", x, y); l:SetSize(w, h)
        if lit then l:SetColorTexture(TT.max[1], TT.max[2], TT.max[3], 0.9) else l:SetColorTexture(0.3, 0.36, 0.45, 0.8) end
        l:Show()
    end
    for _, t in ipairs(tree.talents) do
        if t[7] > 0 then
            local p = tree.talents[t[7]]
            local px, py = cellXY(p)
            local tx, ty = cellXY(t)
            local lit = want[i][t[7]] == p[3]
            if p[4] == t[4] then
                -- Under the names, from icon to icon.
                line(math.min(px, tx) + 32, py - 30, math.abs(tx - px) - 32, 2, lit)
            else
                line(tx + 15, py - 32, 2, py - 32 - ty, lit)
            end
        end
    end
    for j, t in ipairs(tree.talents) do
        local b = board.cells[j] or talentCell(board)
        board.cells[j] = b
        local x, y = cellXY(t)
        b:ClearAllPoints(); b:SetPoint("TOPLEFT", board, "TOPLEFT", x, y)
        b.name:SetWidth(colW - 44)
        local r, h = want[i][j], have and have[i][j]
        local open = r > 0 or ns.talentCanBuy(trees, want, i, j)
        local isNext = (view.next and view.next.tree == i and view.next.index == j) and true or false
        local state = r == t[3] and "max" or r > 0 and "some" or open and "open" or "locked"
        b.icon:SetTexture(spellIcon(t[1]))
        b.icon:SetDesaturated(state == "locked" or state == "open")
        b.icon:SetAlpha(state == "locked" and 0.4 or state == "open" and 0.75 or 1)
        local edge = (h and h > r) and TT.over or isNext and TT.next or TT[state]
        if b.SetBackdropBorderColor then b:SetBackdropBorderColor(unpack(edge)) end
        b.rank:SetText(r .. "/" .. t[3])
        local rc = TT[state == "locked" and "open" or state]
        b.rank:SetTextColor(rc[1], rc[2], rc[3])
        local showNow = h ~= nil and h ~= r
        b.now:SetText(showNow and ("now " .. h) or ""); b.now:SetShown(showNow)
        b.name:SetText(t[2])
        if isNext then b.name:SetTextColor(TT.next[1], TT.next[2], TT.next[3])
        elseif state == "locked" then b.name:SetTextColor(0.5, 0.55, 0.62)
        else b.name:SetTextColor(unpack(C.text)) end
        b.glow:SetShown(isNext)
        if type(b.glowAnim) == "table" then if isNext then b.glowAnim:Play() else b.glowAnim:Stop() end end
        b:SetScript("OnEnter", function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            local ok = type(GameTooltip.SetSpellByID) == "function" and pcall(GameTooltip.SetSpellByID, GameTooltip, t[1])
            if not ok then GameTooltip:SetText(t[2], 1, 1, 1) end
            GameTooltip:AddLine((view.planned and "FCC plan " or "Rank ") .. r .. "/" .. t[3] .. (showNow and ("  ·  you have " .. h) or ""),
                C.gold[1], C.gold[2], C.gold[3])
            if isNext then GameTooltip:AddLine("Next talent to pick", TT.next[1], TT.next[2], TT.next[3]) end
            if state == "locked" then
                if spentHere < 5 * t[4] then
                    GameTooltip:AddLine("Needs " .. 5 * t[4] .. " points in " .. tree.name, 0.7, 0.72, 0.76)
                elseif t[7] > 0 then
                    GameTooltip:AddLine("Needs " .. tree.talents[t[7]][2] .. " at full rank", 0.7, 0.72, 0.76)
                end
            end
            GameTooltip:Show()
        end)
        b:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
        b:Show()
    end
    local height = gridTop + rows * pitch
    board:ClearAllPoints(); board:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -top); board:SetSize(width, height)
    board:Show()
    return height
end

-- Type how many of a crafting material you have, over its row.
local function editMaterial(row, p, name)
    if not materialInput then
        materialInput = CreateFrame("EditBox", nil, content, "BackdropTemplate")
        materialInput:SetSize(80, 22)
        materialInput:SetFontObject("GameFontHighlightSmall"); materialInput:SetJustifyH("CENTER")
        flat(materialInput, C.field, C.gold)
        materialInput:SetAutoFocus(false)
        materialInput:SetMaxLetters(7)
        materialInput:SetScript("OnEscapePressed", function(box) box:Hide() end)
    end
    materialInput:SetFrameLevel((row:GetFrameLevel() or 1) + 5)
    materialInput:ClearAllPoints()
    materialInput:SetPoint("RIGHT", row, "RIGHT", -6, 1)
    materialInput:SetText(tostring(p.materials[name] or ""))
    materialInput:SetScript("OnEnterPressed", function(box)
        local text = box:GetText()
        if text == "" then p.materials[name] = nil
        elseif text:match("^%d+$") then p.materials[name] = tonumber(text) end
        box:Hide(); ns.updateSnapshot(snapshot)
    end)
    materialInput:Show(); materialInput:SetFocus(); materialInput:HighlightText()
end

-- The window's tabs, all on one row (no "More" menu): everything is one click away.
local TABS = {"Overview", "Gear", "Talents", "Legacy", "Crafting"}
local TAB_LABELS = {Overview="Briefing", Crafting="Professions"}
local TAB_GLYPHS = {Overview="briefing", Gear="gear", Talents="talents", Legacy="legacy", Crafting="professions"}
-- Views that share the Gear tab, on the strip under the tabs.
local GEAR_SECTIONS = {Upgrades="Next upgrades", Dungeons="Upgrades by dungeon", Targets="Gear targets", Research="Research findings", Patch="Patch simulations"}
-- The strip of the other tabs. `chosen` is the open view of each; opening a tab starts from its first.
local STRIPS = {
    Talents={{"tree", "Tree"}, {"order", "Pick order"}, {"build", "Build"}},
    Legacy={{"route", "Route"}, {"todo", "To do"}, {"done", "Complete"}, {"all", "All"}},
    Crafting={{"mine", "My skills"}, {"account", "Characters"}, {"plan", "Alliance plan"}, {"dream", "Idol of the Dream"}},
}
local chosen = {}
local GEAR_STRIP = {{"Gear", "Worn"}, {"Upgrades", "Upgrades"}, {"Dungeons", "Dungeons"}, {"Targets", "Targets"}, {"Research", "Research"}, {"Patch", "Patch"}}

-- The window keeps one size on every tab (it used to shrink on the Briefing and jump when switching).
local WINDOW_WIDTH, WINDOW_HEIGHT = 680, 512
local function windowSize()
    return math.min(WINDOW_WIDTH, UIParent:GetWidth() - 36), math.min(WINDOW_HEIGHT, UIParent:GetHeight() - 36)
end

-- Lists show one short page at a time. The page of each list is kept until its view is opened again.
local pages = {}
-- ui.flip turns the last list on screen by a page; the mouse wheel uses it while the view has nothing to scroll.
local refresh
local function goTop()
    if ui.bar then ui.bar.offset = 0 end
    scroll:SetVerticalScroll(0)
end
local function open(change)
    change(); goTop(); refresh()
end

-- One pooled row: optional picture or glyph, title, a second line, a value on the right and a progress line.
local MARKS = {done={"check", C.done}, missing={"open", C.muted}, unknown={"unseen", C.muted}, off={"open", C.muted}}
local function newRow()
    local b = CreateFrame("Button", nil, content)
    b.bg = b:CreateTexture(nil, "BACKGROUND")
    b.bg:SetPoint("TOPLEFT", 0, 0); b.bg:SetPoint("BOTTOMRIGHT", 0, 2)
    b.icon = b:CreateTexture(nil, "ARTWORK")
    b.glyph = b:CreateTexture(nil, "ARTWORK")
    b.glyph:SetSize(14, 14)
    b.text = b:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
    b.text:SetJustifyH("LEFT")
    b.sub = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.sub:SetJustifyH("LEFT"); b.sub:SetTextColor(unpack(C.muted))
    b.right = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.right:SetJustifyH("RIGHT")
    b.arrow = ui.glyph(b, "next", 12, C.muted)
    b.arrow:SetPoint("RIGHT", -8, 1)
    b.track = b:CreateTexture(nil, "BORDER")
    b.track:SetColorTexture(1, 1, 1, 0.08); b.track:SetHeight(3)
    b.fill = b:CreateTexture(nil, "ARTWORK")
    b.fill:SetHeight(3)
    ui.highlight(b)
    return b
end

function refresh()
    if not window or not window:IsShown() then return end
    for _, pool in pairs(pools) do
        pool.used = 0
        for _, c in ipairs(pool) do c:Hide() end
    end
    if materialInput then materialInput:Hide() end
    if doll then doll:Hide() end
    if briefCard then briefCard:Hide() end
    if talentBoard then talentBoard:Hide() end
    local p, pack = personal(), research()
    local index = indexItems(pack)
    ui.legend:Hide()
    ui.flip = nil
    local cursor = 0
    local width, height = windowSize()
    local inner = width - 38

    local function take(kind, make)
        local pool = pools[kind]
        if not pool then pool = {used=0}; pools[kind] = pool end
        pool.used = pool.used + 1
        local w = pool[pool.used] or make()
        pool[pool.used] = w
        w:ClearAllPoints(); w:Show()
        return w
    end
    -- o: sub (second line), right (value), rightColor, mark (a MARKS key), glyph, bar (0 to 1), color, link (item link).
    local function row(text, callback, itemID, o)
        o = o or {}
        local b = take("rows", newRow)
        b:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -cursor)
        b:SetWidth(inner)
        local card = callback or itemID or o.mark or o.bar or o.glyph or o.card
        local mark = o.mark and MARKS[o.mark]
        local pic = itemID and (o.sub and 30 or 20)
        local left = pic and pic + 12 or (mark or o.glyph) and 30 or card and 10 or 2
        local edge = callback and 26 or 10
        b.right:ClearAllPoints(); b.right:SetPoint("TOPRIGHT", -edge, -8)
        b.right:SetText(o.right or ""); b.right:SetTextColor(unpack(o.rightColor or C.dim))
        local taken = o.right and math.min(inner * 0.5, (b.right:GetStringWidth() or 0) + 10) or 0
        for i, f in ipairs({b.text, b.sub}) do
            f:ClearAllPoints(); f:SetWidth(inner - left - edge - (i == 1 and taken or 0))
        end
        b.text:SetPoint("TOPLEFT", left, card and -7 or -4)
        b.text:SetFontObject(card and "GameFontHighlight" or "GameFontHighlightSmall")
        b.text:SetTextColor(unpack(o.color or card and C.text or C.dim))
        b.text:SetText(text)
        b.sub:SetPoint("TOPLEFT", b.text, "BOTTOMLEFT", 0, -3)
        b.sub:SetText(o.sub or ""); b.sub:SetShown(o.sub ~= nil)
        local h = b.text:GetStringHeight() + (card and 16 or 8)
        if o.sub then h = h + b.sub:GetStringHeight() + 3 end
        if o.bar then h = h + 6 end
        if card then h = math.max(h, pic and pic + 10 or 30) end
        b:SetHeight(h)
        b.bg:SetColorTexture(1, 1, 1, callback and 0.05 or card and 0.025 or 0)
        b.arrow:SetShown(callback ~= nil and not o.noArrow)
        b.glyph:SetShown((mark or o.glyph) and not itemID and true or false)
        if mark or o.glyph then
            b.glyph:ClearAllPoints(); b.glyph:SetPoint("TOPLEFT", 8, -7)
            b.glyph:SetTexture(ui.media(mark and mark[1] or o.glyph)); b.glyph:SetVertexColor(unpack(mark and mark[2] or C.gold))
        end
        b.track:SetShown(o.bar ~= nil); b.fill:SetShown(o.bar ~= nil and o.bar > 0)
        if o.bar then
            local span = inner - left - 10
            b.track:ClearAllPoints(); b.track:SetPoint("BOTTOMLEFT", left, 7); b.track:SetWidth(span)
            b.fill:ClearAllPoints(); b.fill:SetPoint("BOTTOMLEFT", left, 7); b.fill:SetWidth(math.max(1, span * math.min(1, o.bar)))
            b.fill:SetColorTexture(unpack(o.bar >= 1 and C.done or C.gold))
        end
        b.icon:SetShown(itemID ~= nil)
        b:SetScript("OnClick", callback); b:SetScript("OnEnter", nil); b:SetScript("OnLeave", nil)
        if b.EnableMouse then b:EnableMouse(callback ~= nil or itemID ~= nil) end
        if b.RegisterForClicks then
            if o.rightClick then b:RegisterForClicks("LeftButtonUp", "RightButtonUp") else b:RegisterForClicks("LeftButtonUp") end
        end
        if itemID then
            local _, link, q, icon = itemInfo(itemID)
            link = o.link or link
            b.icon:ClearAllPoints(); b.icon:SetPoint("TOPLEFT", 5, -4); b.icon:SetSize(pic, pic)
            b.icon:SetTexture(icon or "Interface\\Icons\\INV_Misc_QuestionMark"); b.icon:SetTexCoord(0.08, 0.92, 0.08, 0.92)
            q = q or o.quality
            if q then b.text:SetTextColor(quality(q)) end
            b:SetScript("OnEnter", function(self) ns.itemTip(self, "ANCHOR_RIGHT", link, itemID, {hint=o.hint}) end)
            b:SetScript("OnLeave", ns.hideTip)
        end
        cursor = cursor + h + 2
        return b
    end
    local function note(text) row(text, nil, nil, {color=C.muted}) end
    -- A heading with a hairline to the right edge; `side` is a short fact at the end of the line.
    local function section(text, side)
        if cursor > 0 then cursor = cursor + 8 end
        local s = take("sections", function()
            local f = CreateFrame("Frame", nil, content)
            f.text = f:CreateFontString(nil, "OVERLAY", "GameFontNormal")
            f.text:SetPoint("LEFT", 2, 0); f.text:SetTextColor(unpack(C.gold))
            f.side = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
            f.side:SetPoint("RIGHT", -4, 0); f.side:SetTextColor(unpack(C.muted))
            f.line = f:CreateTexture(nil, "BORDER")
            f.line:SetHeight(1); f.line:SetColorTexture(1, 1, 1, 0.08)
            f.line:SetPoint("LEFT", f.text, "RIGHT", 10, 0); f.line:SetPoint("RIGHT", f.side, "LEFT", -8, 0)
            return f
        end)
        s:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -cursor); s:SetSize(inner, 18)
        s.text:SetText(text); s.side:SetText(side or "")
        cursor = cursor + 24
    end
    -- Small buttons side by side: {label, callback, active}.
    local function choices(list)
        local x, gap = 0, 6
        for _, c in ipairs(list) do
            local b = take("choices", function() return ui.button(content, "", 80) end)
            b:SetText(c[1]); b:SetActive(c[3] and true or false)
            local w = math.max(64, (b.label:GetStringWidth() or 0) + 24)
            if x > 0 and x + w > inner then x = 0; cursor = cursor + 28 end
            b:SetSize(w, 24); b:SetPoint("TOPLEFT", content, "TOPLEFT", x, -cursor)
            b:SetScript("OnClick", c[2])
            x = x + w + gap
        end
        cursor = cursor + 32
    end
    -- Draws one page of `list` and, when there is more, a line with the page and arrows.
    local function paged(key, list, size, draw)
        local count = math.max(1, math.ceil(#list / size))
        local page = math.max(1, math.min(pages[key] or 1, count))
        pages[key] = page
        for i = (page - 1) * size + 1, math.min(#list, page * size) do draw(list[i], i) end
        if count == 1 then return end
        local bar = take("pagers", function()
            local f = CreateFrame("Frame", nil, content)
            f.prev, f.next = ui.button(f, "Previous", 84), ui.button(f, "Next", 84)
            f.prev:SetPoint("LEFT", 0, 0); f.next:SetPoint("RIGHT", 0, 0)
            f.text = f:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
            f.text:SetPoint("CENTER", 0, 0); f.text:SetTextColor(unpack(C.muted))
            return f
        end)
        bar:SetPoint("TOPLEFT", content, "TOPLEFT", 0, -cursor - 2); bar:SetSize(inner, 24)
        bar.text:SetText("Page " .. page .. " of " .. count)
        local function turn(button, to)
            local works = to >= 1 and to <= count
            button:SetAlpha(works and 1 or 0.35)
            button:SetScript("OnClick", function() if works then pages[key] = to; refresh() end end)
        end
        turn(bar.prev, page - 1); turn(bar.next, page + 1)
        ui.flip = function(step)
            if page + step >= 1 and page + step <= count then pages[key] = page + step; refresh() end
        end
        cursor = cursor + 32
    end

    local function itemRow(item, sub, link, gain, color)
        local status = itemStatus(item.id)
        row(item.name, function(_, button)
            ns.hideTip()
            if button == "RightButton" and p then
                p.items[item.id] = p.items[item.id] ~= "target" and "target" or nil
                refresh(); ns.updateTracker()
                return
            end
            open(function() selectedItem, selectedEntry = item.id, nil end)
        end, item.id, {sub=sub, link=link, quality=item.quality, rightClick=true,
            hint="Click for details, right-click to " .. (status == "Target" and "clear the target" or "mark as target"),
            right=status ~= "Unknown" and (gain and status .. " · " .. gain or status) or gain,
            rightColor=status == "Target" and C.gold or status == "Skipped" and C.muted or color or C.done})
    end
    local function itemLine(item)
        if item.catalogue then return (item.routes[1] and ns.gear.routeText(item.routes[1]) or "No known source") .. " · level " .. item.reqLvl end
        return item.routes and item.routes[1] and routeText(item.routes[1]) or item.keeper
    end

    local function levelBand(route)
        local band = route.kind == "dungeon" and ns.gear.dungeonBand(route.place)
        return band and "Level " .. band.low .. "-" .. band.high or nil
    end

    local detail = selectedItem ~= nil or selectedDungeon ~= nil or selectedLegacyChallenge ~= nil
    local gearTab = tab == "Gear" or GEAR_SECTIONS[tab] ~= nil
    local feral = ns.feralResearch()
    -- One size and place for every tab and subview: switching tabs never moves or resizes the window.
    if math.abs(window:GetWidth() - width) > 0.5 or math.abs(window:GetHeight() - height) > 0.5 then window:SetSize(width, height) end
    content:SetSize(inner, 1)
    local hasSearch = not detail and (tab == "Gear" or tab == "Upgrades" or tab == "Dungeons" or tab == "Legacy")
    search:SetShown(hasSearch)
    if not hasSearch then search:ClearFocus() end
    local term = hasSearch and search:GetText():lower() or ""
    search.hint:SetShown(search:GetText() == "")
    search.hint:SetText(tab == "Legacy" and "Find a challenge" or "Find an item")

    local shownView = STRIPS[tab] and (chosen[tab] or STRIPS[tab][1][1])
    -- The strip under the tabs: the views of this tab, or its filter.
    local strip = {}
    if not detail and gearTab then
        for _, view in ipairs(GEAR_STRIP) do
            if feral or view[1] ~= "Patch" then
                strip[#strip + 1] = {view[2], function() ns.showSection(view[1]) end, tab == view[1]}
            end
        end
    elseif not detail then
        for _, view in ipairs(STRIPS[tab] or {}) do
            if view[1] ~= "dream" or feral then
                strip[#strip + 1] = {view[2], function() open(function() chosen[tab] = view[1]; pages = {} end) end, shownView == view[1]}
            end
        end
    end
    local x = 14
    for i, b in ipairs(stripButtons) do
        local s = strip[i]
        b:SetShown(s ~= nil)
        if s then
            b:SetText(s[1]); b:SetActive(s[3])
            local w = math.max(56, (b.label:GetStringWidth() or 0) + 22)
            b:SetWidth(w); b:ClearAllPoints(); b:SetPoint("TOPLEFT", window, "TOPLEFT", x, -88)
            b:SetScript("OnClick", s[2])
            x = x + w + 4
        end
    end
    -- Research filters only where a research list is on screen.
    local listing = feral and not detail and (tab == "Research" and ns.researchView.view == "studies" or (tab == "Gear" and term ~= ""))
    filter:SetShown(listing); horizon:SetShown(listing)
    filter:SetText("Role: " .. (p and p.ui.role or "all")); filter:SetActive(p and p.ui.role and true or false)
    horizon:SetText("Phase: " .. (p and p.ui.horizon or "all")); horizon:SetActive(p and p.ui.horizon and true or false)
    horizon:ClearAllPoints()
    horizon:SetPoint("LEFT", filter, "RIGHT", 4, 0)
    filter:ClearAllPoints(); filter:SetPoint("TOPLEFT", window, "TOPLEFT", 14, -118)
    local top = 88 + (#strip > 0 and 32 or 0) + (listing and 30 or 0)
    scroll:ClearAllPoints()
    scroll:SetPoint("TOPLEFT", 14, -top); scroll:SetPoint("BOTTOMRIGHT", -24, 12)
    for name, b in pairs(tabButtons) do b:SetActive(name == tab or (name == "Gear" and gearTab)) end
    heading:SetText(selectedItem and "Item details" or tab == "Overview" and "Character Briefing" or GEAR_SECTIONS[tab] or TAB_LABELS[tab] or tab)
    ui.badge.icon:SetTexture(ns.classIcon(currentClass()))
    back:SetShown(detail)

    if not p then row("Character settings use an unsupported schema.") end
    if not pack or not FCCGearCatalog then row("Research Pack missing or unsupported. Reinstall both FCC addon folders.") end
    if feral and gearTab and pack and (listing or index[selectedItem] or tab == "Patch") and not compatible(pack) then
        note("Research build " .. pack.manifest.gameBuild .. " · Observed build " .. (snapshot and snapshot.gameBuild or "unknown"))
    end

    if selectedItem then
        local item = index[selectedItem]
        local name, link = itemInfo(selectedItem)
        local notes = {}
        local function more(text) notes[#notes + 1] = text end
        local known = ns.gear.find(selectedItem)
        -- Other classes get the plain facts; the research card is about Cat and Bear.
        if known and not (item and feral) then
            row(known.name, nil, selectedItem, {sub=known.slot .. (known.estimated and " · About level " or " · Requires level ") .. known.reqLvl,
                link=selectedEntry and selectedEntry.link, right=itemStatus(selectedItem) ~= "Unknown" and itemStatus(selectedItem) or nil, quality=known.quality})
            if not ns.gear.canWear(known, {class=ns.wearer().class, level=60, faction=ns.wearer().faction}) then note("Your class cannot use this item.") end
            explainPoints(row, p, link, ns.gainOver(known, p))
            if known.suffix and not selectedEntry then row("Random enchantment: the stats vary.") end
            for _, t in ipairs(ns.testedFor(selectedItem, currentClass())) do row("Tested for " .. t.label .. " · " .. t.slot .. ": " .. t.text) end
            section("Where to get it")
            paged("routes", known.routes, 3, function(r) row(ns.gear.routeText(r), nil, nil, {card=true, right=levelBand(r)}) end)
        elseif not item then
            row(name or "Item #" .. selectedItem, nil, selectedItem, {sub="No known source", link=selectedEntry and selectedEntry.link or link})
            explainPoints(row, p, link)
        else
            row(item.name, nil, item.id, {sub=item.slot .. (item.reqLvl and " · Requires level " .. item.reqLvl or "") .. (item.binding and " · " .. item.binding or ""),
                link=selectedEntry and selectedEntry.link, right=itemStatus(item.id)})
            explainPoints(row, p, link, known and ns.gainOver(known, p))
            for _, t in ipairs(feral and ns.testedFor(selectedItem, "DRUID") or {}) do row("Tested for " .. t.label .. " · " .. t.slot .. ": " .. t.text) end
            if item.effect then row("Synergy · " .. item.effect) end
            section("Where to get it", item.horizon)
            if #item.routes == 0 and not item.recipeSource then row("Acquisition source unknown") end
            paged("routes", item.routes, 3, function(r) row(routeText(r), nil, nil, {card=true}) end)
            if item.price_real then row("Price · " .. item.price_real .. " Real") end
            if item.recipe then row("Recipe #" .. item.recipe .. " · Required skill " .. (item.skill_to_craft or "unknown")) end
            if item.recipeSource then row(item.recipeSource) end
            if item.skill_to_equip then row(item.skill_to_equip) end
            if item.reagents then
                local parts = {}
                for reagent, count in pairs(item.reagents) do parts[#parts + 1] = reagent .. " × " .. count end
                table.sort(parts)
                row("Materials · " .. table.concat(parts, ", "))
            end
            if item.unique or item.limitCategory then row("Unique or restricted. Check the native tooltip.") end
            more("Recommended for · " .. item.keeper)
            if feral then
                for _, role in ipairs({"cat", "bear"}) do more(role:upper() .. " · " .. (item.uses[role] or "No recorded use")) end
            end
            if item.finding and feral then
                more((item.finding.role == "bear" and "Historical Bear · " or "") .. item.finding.context .. " · " .. evidence(pack, item.finding.evidence))
            end
            local highlights = pack.mission007Candidate and pack.mission007Candidate.bearRelicHighlights
            if highlights and highlights[item.id] then more("Mission 007 candidate · " .. highlights[item.id]) end
            if item.setName then more("Set · " .. item.setName) end
            local alternatives = {}
            for _, id in ipairs(item.alternatives) do alternatives[#alternatives + 1] = (index[id] and index[id].name or "Item #" .. id) end
            if #alternatives > 0 then more("Tested slot alternatives · " .. table.concat(alternatives, ", ")) end
            for _, rank in ipairs(feral and item.ranking or {}) do
                local role = rank.role == "bear" and "Historical Bear" or rank.role:upper()
                more(role .. " · " .. rank.context .. " · #" .. rank.rank .. " (" .. rank.metric .. ") · " .. evidence(pack, rank.evidence) .. " · enchant " .. rank.enchantID .. " · suffix " .. rank.suffixID)
            end
            for _, trial in ipairs(feral and item.relicTrials or {}) do
                more("Mission 006 · " .. trial.context .. " · " .. trial.apl .. " · " .. evidence(pack, trial.evidence))
            end
            more("Mission " .. item.mission .. " · " .. item.source)
        end
        if p then
            section("My plan")
            local marks, tags = {}, {}
            for _, choice in ipairs({"target", "owned", "ignored"}) do
                local on = p.items[selectedItem] == choice
                marks[#marks + 1] = {statusNames[choice], function()
                    p.items[selectedItem] = not on and choice or nil; refresh(); ns.updateTracker()
                end, on}
            end
            choices(marks)
            for _, tag in ipairs(feral and {"Cat target","Bear target","Shared target","Future synergy","Profession material","Wishlist"}
                or {"Main spec target","Off spec target","Profession material","Wishlist"}) do
                local on = p.tags[selectedItem] == tag
                tags[#tags + 1] = {tag, function() p.tags[selectedItem] = not on and tag or nil; refresh() end, on}
            end
            choices(tags)
        end
        if #notes > 0 then
            section("Research notes", #notes .. (#notes == 1 and " note" or " notes"))
            paged("notes", notes, 4, function(text) row(text) end)
        end
    elseif tab == "Patch" and not feral then
        row("Patch findings here are Feral Druid simulations.")
        row("See Research and Upgrades for your build.")
    elseif tab == "Patch" then
        local candidate = pack and pack.mission007Candidate
        if not candidate then row("Mission 007 candidate is not installed.")
        else
            section("Mission 007 simulations", "Build " .. candidate.gameBuild)
            note("Simulation evidence with partial live log support. Regional rollout is unknown.")
            paged("patch", candidate.findings, 5, function(finding) row(finding, nil, nil, {card=true}) end)
        end
    elseif tab == "Gear" or ((tab == "Dungeons" or tab == "Upgrades") and term ~= "") then
        if term == "" then
            local gear = snapshot and (snapshot.equipment or snapshot.lastKnownEquipment)
            if snapshot and not snapshot.equipment and gear then note("Previously observed equipment") end
            local weights, info = ns.gearWeights(p)
            cursor = cursor + drawDoll(gear, weights, info and info.name, inner, cursor, function(id, entry)
                open(function() selectedItem, selectedEntry = id, entry; pages.notes, pages.routes = 1, 1 end)
            end, weights and gear and ns.gear.upgrades(ns.wornPoints(weights), weights, info.guide, ns.wearer(), p and p.items, 1)) + 2
        else
            local found, seen = {}, {}
            for _, item in ipairs(feral and pack and pack.items or {}) do
                if matches(item, p, term) then found[#found + 1] = item; seen[item.id] = true end
            end
            -- The research filters pick researched items only; without them everything the class can wear is searched.
            if not (feral and p and (p.ui.role or p.ui.horizon)) then
                for _, item in ipairs((ns.gear.items(ns.wearer()))) do
                    if not seen[item.id] and (item.name .. " " .. item.id):lower():find(term, 1, true) then found[#found + 1] = item end
                end
            end
            section("Items", #found .. " found")
            if #found == 0 then row("No item your class can wear matches.") end
            paged("items", found, 6, function(item) itemRow(item, itemLine(item)) end)
        end
    elseif tab == "Overview" then
        cursor = cursor + drawBriefCard(inner, cursor) + 2
        if p and ns.simBuildStale(p.simBuild) then
            row("Simulated build may be out of date.", function() ns.showSection("Talents") end, nil, {glyph="sync", right="Open Talents", rightColor=C.warn})
        end
        local runs = snapshot and ns.briefingDungeons and ns.briefingDungeons(snapshot, FCCDB and FCCDB.characters) or {}
        if #runs > 0 then
            section("Dungeons for Legacy", #runs .. " in range")
            paged("runs", runs, 3, function(run)
                local d = run.dungeon
                row(d.name, function()
                    open(function() tab, selectedLegacyChallenge = "Legacy", run.challengeId end)
                end, nil, {glyph="dungeon", sub=table.concat(run.names, ", "), right="Level " .. d.low .. "-" .. d.high})
            end)
        end
        local todo = {}
        if p and not p.simBuild and snapshot and (snapshot.level or 0) >= 10 then
            todo[1] = function()
                row("Choose a talent plan", function() open(function() tab, chosen.Talents = "Talents", "build" end) end, nil,
                    {glyph="talents", sub="FCC has a researched build for your class. The next pick then glows in the talent window.", right="Open Build"})
            end
        end
        if p and p.simBuild then
            local status, state = ns.talentPlanState(p.simBuild, snapshot and snapshot.talents)
            local busy = status ~= "ok" or state.next or #state.plan.offPlan > 0
            local plan = p.simBuild.context .. (p.simBuild.metric ~= "" and " · " .. p.simBuild.metric or "")
            todo[#todo + 1] = function()
                row(busy and ns.talentPlanSummary(status, state) or "Talent plan", function() ns.showSection("Talents") end, nil,
                    {glyph="talents", sub=plan, right=not busy and "On plan" or nil, rightColor=C.done})
            end
        end
        local weights, info = ns.gearWeights(p)
        if weights and snapshot and (snapshot.equipment or snapshot.lastKnownEquipment) then
            local top
            for _, list in pairs(ns.gear.upgrades(ns.wornPoints(weights), weights, info.guide, ns.wearer(), p.items, 1)) do
                if not top or list[1].gain > top.gain then top = list[1] end
            end
            if top then
                todo[#todo + 1] = function()
                    itemRow(top.item, "Best upgrade for " .. info.name .. " · " .. ns.gear.routeText(top.item.routes[1] or {}), nil, string.format("%+.1f", top.gain))
                end
            end
        end
        for _, skill in ipairs(snapshot and snapshot.professions or {}) do
            if skill.rank == skill.maxRank and skill.maxRank < 300 then
                todo[#todo + 1] = function()
                    row(skill.name .. " " .. skill.rank .. "/" .. skill.maxRank, function() ns.showSection("Crafting") end, nil,
                        {glyph="professions", right="Check trainer", rightColor=C.gold})
                end
            end
        end
        for _, id in ipairs(targetIds(p)) do
            todo[#todo + 1] = function()
                local item = index[id] or ns.gear.find(id) or {id=id, name=ns.itemName(id)}
                itemRow(item, "Gear target" .. (item.routes and item.routes[1] and " · " .. itemLine(item) or ""))
            end
        end
        if #todo > 0 then
            section("Next steps")
            paged("todo", todo, 2, function(draw) draw() end)
        elseif #runs == 0 then
            section("Next steps")
            row("Nothing is waiting right now", function() ns.showSection("Gear") end, nil, {glyph="check", sub="Choose gear targets to follow them here.", right="Open Gear"})
        end
    elseif tab == "Targets" then
        local ids = targetIds(p)
        section("Gear targets", #ids > 0 and #ids .. " chosen" or nil)
        if #ids == 0 then row("No targets yet. Open an item in Gear or Dungeons and press Target.") end
        paged("targets", ids, 6, function(id)
            local item = index[id] or ns.gear.find(id) or {id=id, name=ns.itemName(id)}
            itemRow(item, itemLine(item))
        end)
        cursor = cursor + 6
        choices({
            {"Show on screen", function() if p then p.ui.tracker = not p.ui.tracker; ns.updateTracker(); refresh() end end, p and p.ui.tracker == true},
            {"Import Personal Plan", importPlan},
        })
    elseif tab == "Talents" then
        local sim = p and type(p.simBuild) == "table" and p.simBuild
        local rowsSeen = snapshot and snapshot.talents
        local status, state = "none", nil
        if sim then status, state = ns.talentPlanState(sim, rowsSeen) end
        -- The tree: the plan when it fits this character, otherwise the talents you have now.
        local view
        if status == "ok" then
            -- A respec comes first: like the game window's highlight, no next pick while points sit off the plan.
            local nextPick = #state.plan.offPlan == 0 and state.next or nil
            view = {trees=state.trees, want=state.want, have=state.have, next=nextPick, planned=true, key=state.class .. sim.talents}
        else
            local class = ns.playerClass() or (snapshot and snapshot.classFile)
            local trees = ns.classTrees(class)
            local now = trees and ns.talentRanksNow(trees, rowsSeen)
            if now then view = {trees=trees, want=now, key=class} end
        end
        if shownView == "order" then
            local groups = status == "ok" and ns.talentPlanGroups(state.trees, state.plan) or {}
            section("Pick order", "from your talents now")
            if #groups == 0 then
                if sim then row(ns.talentPlanSummary(status, state)) else
                    row("No talent plan yet", function() open(function() chosen.Talents = "build" end) end, nil, {glyph="talents", sub="FCC has a researched build for your class.", right="Open Build"})
                end
            end
            paged("picks", groups, 10, function(g)
                local points = g.firstPoint == g.lastPoint and "Point " .. g.firstPoint or "Points " .. g.firstPoint .. "-" .. g.lastPoint
                row(g.name .. "  " .. g.from .. " > " .. g.to .. "/" .. g.max, nil, nil, {card=true, right=points .. " · level " .. (g.firstPoint + 9)})
            end)
        elseif shownView == "build" then
            if sim then
                section("Talent plan", sim.simulatedOn and "Simulated " .. sim.simulatedOn .. (sim.engine and " · wowsimcli " .. sim.engine or "") or nil)
                row(sim.context, nil, nil, {glyph="talents", right=sim.metric ~= "" and sim.metric or nil})
                local stale = ns.simBuildStale(sim)
                if stale and sim.metric ~= "" then
                    row("Recommendation may be out of date.", ns.importSimBuild, nil, {glyph="sync", color=C.warn, sub=stale .. " Run it again in the FCC app, then import it here."})
                end
                if #(sim.thresholds or {}) > 0 then
                    section("Start thresholds for the rotation")
                    paged("thresholds", sim.thresholds, 5, function(th) row(th.name, nil, nil, {card=true, right=th.value, rightColor=C.text}) end)
                end
                cursor = cursor + 6
                choices({{"Import a new build", ns.importSimBuild}, {"Remove the talent plan", function()
                    p.simBuild = nil; p.appPlanRemovedAt = type(time) == "function" and time() or nil
                    refresh(); if ns.updateTalentHighlight then ns.updateTalentHighlight() end
                end}})
            else
                section("Talent plan")
                row("No talent plan yet", nil, nil, {glyph="talents", sub="Take one of FCC's researched builds, or make your own in the FCC app: it comes here by itself after Sync."})
                cursor = cursor + 6
                local ready = {}
                for _, id in ipairs(ns.gear.guides(currentClass())) do
                    if ns.specGuides[id].talents then ready[#ready + 1] = {ns.specGuides[id].label, function() ns.useResearchTalents(id); refresh() end} end
                end
                if #ready > 0 then section("Researched builds", "level 60, 51 points"); choices(ready) end
                choices({{"Import a build from the FCC app", ns.importSimBuild}})
            end
        else
            local function toBuild() open(function() chosen.Talents = "build" end) end
            if not sim then
                row("No talent plan yet", toBuild, nil, {glyph="talents", right="Open Build"})
            elseif sim.metric ~= "" and ns.simBuildStale(sim) then
                row(ns.talentPlanSummary(status, state), toBuild, nil, {glyph="talents", color=C.gold, right="May be out of date", rightColor=C.warn})
            else
                row(ns.talentPlanSummary(status, state), toBuild, nil, {glyph="talents", color=C.gold})
            end
            if view then
                if talentTreeKey ~= view.key then
                    talentTreeKey = view.key
                    local best, most = 1, -1
                    for k, t in ipairs(view.want) do
                        local n = ns.talentSpent(t)
                        if n > most then best, most = k, n end
                    end
                    talentTreeIndex = view.next and view.next.tree or best
                end
                view.tree = math.min(talentTreeIndex or 1, #view.trees)
                cursor = cursor + drawTalentBoard(view, inner, cursor, function(k) talentTreeIndex = k; refresh() end)
                ui.legend:SetText(not view.planned and "Your talents now"
                    or #state.plan.offPlan > 0 and "Red frame: more points than the plan"
                    or view.next and "Gold frame: pick this next" or "Numbers are the plan's ranks")
                ui.legend:Show()
            elseif not rowsSeen then
                row("Talents not observed yet · " .. (snapshot and snapshot.talentStatus or "no snapshot"))
            end
        end
    elseif tab == "Upgrades" then
        local weights, info = ns.gearWeights(p)
        local class = currentClass()
        if weights and p then
            -- The build everything here is ranked for. Automatic follows the talents.
            local list = {{"Automatic", function() p.ui.guide = "auto"; pages = {}; refresh() end, info.source ~= "chosen"}}
            for _, id in ipairs(ns.gear.guides(class)) do
                list[#list + 1] = {ns.specGuides[id].label, function() p.ui.guide = id; pages = {}; refresh() end, info.source == "chosen" and info.id == id}
            end
            choices(list)
        end
        local gear = snapshot and (snapshot.equipment or snapshot.lastKnownEquipment)
        if not weights or not gear then
            row("Your gear has not been read yet. Open this window again in a moment.")
        else
            local best = ns.gear.upgrades(ns.wornPoints(weights), weights, info.guide, ns.wearer(), p.items, 1)
            local list = {}
            for _, top in pairs(best) do list[#list + 1] = top[1] end
            table.sort(list, function(a, b) if a.gain ~= b.gain then return a.gain > b.gain end return a.slot < b.slot end)
            section("Best for " .. info.name, info.note)
            if #list == 0 then
                row((snapshot.level or 60) < 12 and "Item data starts around level 12. Until then, wear what quests give you."
                    or "Nothing better within reach at this level.", nil, nil, {glyph="check"})
            end
            paged("upgrades", list, 6, function(up)
                itemRow(up.item, slotNames[up.slot] .. " · " .. ns.gear.routeText(up.item.routes[1] or {}), nil, string.format("%+.1f", up.gain))
            end)
        end
    elseif tab == "Dungeons" then
        local weights, info = ns.gearWeights(p)
        local who, worn = ns.wearer(), weights and ns.wornPoints(weights)
        local function gainOf(item) return worn and next(worn) and ns.gear.bestGain(item, worn, weights, info.guide, who) or nil end
        for _, place in ipairs(selectedDungeon and ns.gear.places(who) or {}) do
            if place.name == selectedDungeon then
                local list, gains, ups = {}, {}, 0
                for _, item in ipairs(place.items) do
                    if not (p and p.items[item.id] == "ignored") then
                        list[#list + 1], gains[item] = item, gainOf(item)
                        if gains[item] then ups = ups + 1 end
                    end
                end
                table.sort(list, function(a, b)
                    if gains[a] ~= gains[b] then return (gains[a] or 0) > (gains[b] or 0) end
                    -- FCC's Feral findings (idols and other effects the points cannot show) before plain loot.
                    local x, y = feral and index[a.id] ~= nil, feral and index[b.id] ~= nil
                    if x ~= y then return x end
                    return a.id < b.id
                end)
                section(place.name, ups .. (ups == 1 and " upgrade" or " upgrades") .. (info and " for " .. info.name or ""))
                paged("dungeon", list, 6, function(item)
                    local bosses, tag = {}, index[item.id] and feral and index[item.id].keeper
                    for _, r in ipairs(item.routes) do if r.place == place.name and r.detail then bosses[#bosses + 1] = r.detail end end
                    local sub = item.slot .. " · " .. (#bosses > 0 and table.concat(bosses, ", ") or "Dungeon") .. (tag and " · " .. tag or "")
                    if item.reqLvl > who.level then sub = sub .. " · level " .. item.reqLvl end
                    itemRow(item, sub, nil, gains[item] and string.format("%+.1f", gains[item]) or nil)
                end)
            end
        end
        if not selectedDungeon then
            -- Dungeons for this level first, then the ones with most upgrades.
            local list, counts, near = {}, {}, {}
            for _, place in ipairs(ns.gear.places(who)) do
                list[#list + 1], counts[place] = place, 0
                for _, item in ipairs(place.items) do
                    if not (p and p.items[item.id] == "ignored") and gainOf(item) then counts[place] = counts[place] + 1 end
                end
                local band = place.band
                near[place] = who.level < 60 and (place.raid and 0 or band and band.low <= who.level + 2 and band.high >= who.level - 3 and 2 or 1) or 1
            end
            table.sort(list, function(a, b)
                if near[a] ~= near[b] then return near[a] > near[b] end
                if counts[a] ~= counts[b] then return counts[a] > counts[b] end
                return a.name < b.name
            end)
            paged("dungeons", list, 9, function(place)
                local count, band = counts[place], place.band
                local where = place.raid and "Raid" or band and "Level " .. band.low .. "-" .. band.high or nil
                row(place.name, function() open(function() selectedDungeon = place.name; pages.dungeon = 1 end) end, nil,
                    {glyph="dungeon", right=(where and where .. " · " or "") .. count .. (count == 1 and " upgrade" or " upgrades"),
                        rightColor=count == 0 and C.muted or near[place] == 2 and C.done or C.dim})
            end)
        end
    elseif tab == "Legacy" then
        local native = ns.accountLegacy and ns.accountLegacy(snapshot, FCCDB and FCCDB.characters) or (snapshot and snapshot.legacy)
        local function safeLabel(text) return (tostring(text):gsub("|", "||")) end
        local function markOf(done) return done == true and "done" or done == false and "missing" or "unknown" end
        local words = {done={"Complete", C.done}, missing={"Missing", C.dim}, unknown={"Not observed", C.muted}}
        local observed = native and native.challenges and #native.challenges > 0
        if not ns.currentLegacyRoute and shownView == "route" then shownView = "todo" end
        if shownView == "route" and term == "" and not selectedLegacyChallenge then
            local points, trees, spent, budget
            if native and ns.legacyPointSummary then points, trees, spent, budget = ns.legacyPointSummary(native) end
            if points then
                local perk = budget and spent and budget > spent and ns.legacyPerkSuggestion(native, snapshot.level)
                row(points, nil, nil, {glyph="legacy", sub=perk and "Suggested: " .. perk or trees, bar=spent and budget and budget > 0 and spent / budget or nil})
            end
            local route = ns.currentLegacyRoute(snapshot)
            if not route then
                row(snapshot and "The route covers the normal challenges, not Hardcore." or "Log in on a character to see the route.")
            else
                -- Numbered in the order to do them, so a page tells where it is on the way.
                local list, now = {}, type(time) == "function" and time() or nil
                for i, step in ipairs(route.steps) do list[i] = step end
                for i = 1, math.min(6, #route.later) do list[#list + 1] = route.later[i] end
                section(route.need > 0 and "Next " .. route.need .. " points, cheapest first" or "Every point a character can spend is earned",
                    route.earned .. " of " .. route.target .. " earned")
                paged("route", list, 4, function(step, i)
                    local what, cost = ns.legacyStepText(step)
                    local rested = step.kind == "level" and step.who and ns.restedText(step.who, now)
                    row((i <= route.need and i .. ". " or "Later: ") .. safeLabel(what), step.challenge and function()
                        open(function() selectedLegacyChallenge = step.challenge.id; pages.criteria = 1 end)
                    end or nil, nil, {card=true, color=step.mine and C.gold or nil,
                        sub="+1 " .. step.name .. (cost ~= "" and " · " .. cost or "") .. (rested and " · " .. ui.paint("rested", "Rested " .. rested) or "")})
                end)
                choices({{"Pop out", ns.toggleLegacyPopup}})
                note("Gold and hours are estimates. Level whoever has the most rested." .. (observed and "" or " Challenge progress is not seen yet: open Legacy Challenges in the game (Y)."))
            end
        elseif not observed then
            row("Legacy challenge progress not observed", nil, nil, {glyph="legacy", sub="Open Legacy Challenges in the game (Y), then type /fcc legacy."})
        elseif selectedLegacyChallenge then
            for _, challenge in ipairs(native.challenges) do
                if challenge.id == selectedLegacyChallenge then
                    local done, total = ns.legacyProgress(challenge)
                    local state = markOf(challenge.complete)
                    row(safeLabel(challenge.name), nil, nil, {mark=state, right=words[state][1] .. " · +" .. challenge.points .. " Legacy", rightColor=words[state][2],
                        sub=done .. " of " .. total .. " done", bar=challenge.complete == true and 1 or total > 0 and done / total or 0})
                    -- Missing criteria first, then unknown, then complete; dungeons show their planning band.
                    local ordered = {}
                    for _, criterion in ipairs(challenge.criteria or {}) do ordered[#ordered + 1] = criterion end
                    local function weight(c) return challenge.complete == true and 2 or c.complete == false and 0 or c.complete == true and 2 or 1 end
                    table.sort(ordered, function(a, b)
                        if weight(a) ~= weight(b) then return weight(a) < weight(b) end
                        return a.index < b.index
                    end)
                    section("Criteria")
                    paged("criteria", ordered, 9, function(criterion)
                        local mark = markOf(challenge.complete == true or criterion.complete)
                        local right, color = words[mark][1], words[mark][2]
                        local dungeon = mark == "missing" and ns.legacyDungeonFor(criterion)
                        if dungeon then
                            right = "Level " .. dungeon.low .. "-" .. dungeon.high
                            local level = snapshot.level
                            if type(level) == "number" and level >= dungeon.low and level <= dungeon.high then right, color = right .. " · In range now", C.done end
                        end
                        row(safeLabel(criterion.name or ("Criterion " .. criterion.index)), nil, nil, {mark=mark, right=right, rightColor=color})
                    end)
                    break
                end
            end
        else
            local function openChallenge(id) open(function() selectedLegacyChallenge = id; pages.criteria = 1 end) end
            local missing, unseen, complete, matched = 0, 0, 0, {}
            for _, challenge in ipairs(native.challenges) do
                local match = term == "" or (challenge.name .. " " .. (challenge.category or "")):lower():find(term, 1, true)
                for _, criterion in ipairs(challenge.criteria or {}) do
                    match = match or (criterion.name or ""):lower():find(term, 1, true)
                end
                if match then
                    local done = challenge.complete == true
                    if done then complete = complete + 1 elseif challenge.complete == false then missing = missing + 1 else unseen = unseen + 1 end
                    -- A search from the route looks through every challenge.
                    if shownView == "all" or shownView == "route" or (shownView == "done") == done then matched[#matched + 1] = challenge end
                end
            end
            -- Unfinished first, closest to done first; Novice Spelunker stays on top while unfinished.
            local function share(challenge)
                local done, total = ns.legacyProgress(challenge)
                return total > 0 and done / total or 0
            end
            local function order(challenge)
                if challenge.complete ~= true and (challenge.id == 62031 or challenge.id == 64016) then return 0 end
                return challenge.complete == false and 1 or challenge.complete == true and 3 or 2
            end
            table.sort(matched, function(a, b)
                if order(a) ~= order(b) then return order(a) < order(b) end
                if share(a) ~= share(b) then return share(a) > share(b) end
                return a.name < b.name
            end)
            local imported = native.challengeCapturedAt or native.capturedAt
            local stamp = type(imported) == "number" and type(date) == "function" and "seen " .. date("%m-%d %H:%M", imported) or "time unknown"
            local points, trees, spent, budget
            if ns.legacyPointSummary then points, trees, spent, budget = ns.legacyPointSummary(native) end
            if points and term == "" then
                row(points, nil, nil, {glyph="legacy", sub=trees, right=stamp, rightColor=C.muted, bar=spent and budget and budget > 0 and spent / budget or nil})
            end
            if term == "" and shownView == "todo" then
                local candidates = ns.legacyDungeonSuggestions and ns.legacyDungeonSuggestions(snapshot, native) or {}
                if #candidates > 0 then
                    -- The two best fits; the challenge itself lists every dungeon with its levels.
                    section("In range now", #candidates .. " at level " .. snapshot.level)
                    for i = 1, math.min(2, #candidates) do
                        local dungeon = candidates[i]
                        row(safeLabel(dungeon.name), function() openChallenge(dungeon.challengeId) end, nil,
                            {glyph="dungeon", right="Level " .. dungeon.low .. "-" .. dungeon.high})
                    end
                end
            end
            section("Challenges", missing .. " missing" .. (unseen > 0 and " · " .. unseen .. " not observed" or "") .. " · " .. complete .. " complete")
            if #matched == 0 then row(term ~= "" and "No matches. Search by challenge, category or dungeon." or "Nothing in this list.") end
            paged("legacy", matched, 4, function(challenge)
                local done, total = ns.legacyProgress(challenge)
                local mark = markOf(challenge.complete)
                row(safeLabel(challenge.name), function() openChallenge(challenge.id) end, nil, {mark=mark,
                    bar=mark == "missing" and total > 1 and done / total or nil, rightColor=mark == "missing" and C.dim or words[mark][2],
                    right=(mark == "missing" and total > 0 and done .. "/" .. total or words[mark][1]) .. " · +" .. challenge.points})
            end)
            if not points or term ~= "" then note("Account challenges · " .. stamp) end
        end
    elseif tab == "Crafting" then
        local characters = {}
        for _, c in pairs(type(FCCDB) == "table" and type(FCCDB.characters) == "table" and FCCDB.characters or {}) do
            if type(c) == "table" and type(c.name) == "string" then characters[#characters + 1] = c end
        end
        if shownView == "dream" and not feral then shownView = "mine" end
        if shownView == "account" then
            table.sort(characters, function(a, b)
                if (a.level or 0) ~= (b.level or 0) then return (a.level or 0) > (b.level or 0) end
                return a.name < b.name
            end)
            section("Characters", #characters .. " saved")
            if #characters == 0 then row("Log in on each character once; the addon records its professions.") end
            paged("roster", characters, 6, function(c)
                local list = {}
                for _, prof in ipairs(c.professions or c.lastKnownProfessions or {}) do
                    if type(prof) == "table" and prof.name then list[#list + 1] = prof.name .. " " .. (prof.rank or "?") .. "/" .. (prof.maxRank or "?") end
                end
                local cc = RAID_CLASS_COLORS and RAID_CLASS_COLORS[c.classFile or ""]
                local rested = ns.restedText(c, type(time) == "function" and time() or nil)
                row(c.name, nil, nil, {card=true, color=cc and {cc.r, cc.g, cc.b}, right=(c.className or c.classFile or "?") .. " " .. (c.level or "?"),
                    sub=(rested and ui.paint("rested", "Rested " .. rested) .. " · " or "") .. (#list > 0 and table.concat(list, ", ") or "no professions seen yet") .. (not c.professions and #list > 0 and " · last known" or "")})
            end)
        elseif shownView == "plan" then
            section("Planned professions", "Planned coverage " .. #professionNames .. "/9")
            paged("plan", professionPlan, 3, function(plan)
                row(plan[2] .. " · " .. plan[4] .. " + " .. plan[5], nil, nil, {card=true, sub=plan[6], right=plan[3]})
            end)
            section("Who supplies what")
            paged("supply", {
                {"Leather", "Hunter supplies Druid. Rogue can supplement gathering."},
                {"Ore and stone", "Hunter and Warrior supply Mage and Paladin Engineering, and Warrior and Paladin Blacksmithing."},
                {"Herbs", "Shaman, Rogue and Priest supply Shaman Alchemy."},
                {"Cloth", "All character drops to Mage, Priest and Warlock."},
                {"Enchanting", "Druid and Warlock. Send tradeable Dream reagents to Druid."},
                {"Rogue alternative", "Leatherworking ×2 and Skinning ×1. Total coverage stays the same."},
            }, 2, function(s) row(s[1], nil, nil, {card=true, sub=s[2]}) end)
        elseif shownView == "dream" then
            local dream = index[220606]
            if dream then itemRow(dream, itemLine(dream)) end
            section("Crafting readiness")
            for _, check in ipairs(p and {
                {"Hunterin Skinning varmistettu", "Hunter Skinning verified"},
                {"Leatherworking-varasto riittää", "Leatherworking materials stocked"},
                -- Saved key keeps its original en dash (written as bytes) so earlier ticks still match.
                {"Enchanting 1\226\128\147300 -kustannus arvioitu", "Enchanting 1-300 cost estimated"},
                {"Resepti, maine ja sitoutuminen varmistettu", "Recipe, reputation and binding verified"},
            } or {}) do
                local key, label = check[1], check[2]
                local ready = p.readiness[key] and true or false
                row(label, function() p.readiness[key] = not ready; refresh() end, nil,
                    {mark=ready and "done" or "off", noArrow=true, right=ready and "Done" or "To do", rightColor=ready and C.done or C.muted})
            end
            local names = {}
            for name in pairs(dream and dream.reagents or {}) do names[#names + 1] = name end
            table.sort(names)
            if #names > 0 then section("Materials", "click to set how many you have") end
            paged("materials", names, 3, function(name)
                local have, need = p and p.materials[name], dream.reagents[name]
                row(name, p and function(self) editMaterial(self, p, name) end or nil, nil,
                    {noArrow=true, card=true, right=(have or "?") .. "/" .. need, rightColor=have and have >= need and C.done or C.dim})
            end)
        else
            local professions = snapshot and (snapshot.professions or snapshot.lastKnownProfessions)
            section("Your skills", snapshot and not snapshot.professions and professions and "last known" or nil)
            if not professions or #professions == 0 then row("Skills not observed yet. Check your professions in game.") end
            paged("skills", professions or {}, 6, function(profession)
                local rank, cap = profession.rank, profession.maxRank
                local right, color = rank .. "/" .. cap, C.dim
                if not snapshot.professions then right = right .. " · last known"
                elseif type(cap) == "number" and cap > 0 and rank == cap then
                    right, color = right .. (cap < 300 and " · Check trainer" or " · Maxed"), cap < 300 and C.gold or C.done
                end
                row(profession.name, nil, nil, {bar=type(cap) == "number" and cap > 0 and rank / cap or 0, right=right, rightColor=color})
            end)
            for _, plan in ipairs(professionPlan) do
                if snapshot and plan[1] == snapshot.classFile then
                    section("Your plan", plan[3])
                    row(plan[4] .. " + " .. plan[5], nil, nil, {card=true, sub=plan[6]})
                end
            end
        end
    elseif not ns.drawBuildResearch({class=currentClass(), build=(select(2, ns.gearWeights(p)) or {}).id, feral=feral, level=ns.wearer().level,
        row=row, section=section, choices=choices, paged=paged, itemRow=itemRow, open=open, refresh=refresh}) and pack then
        local findings, items = {}, {}
        for _, finding in ipairs(pack.findings) do
            if not finding.role or not p or not p.ui.role or finding.role == p.ui.role then findings[#findings + 1] = finding end
        end
        for _, item in ipairs(pack.items) do if item.finding and matches(item, p, "") then items[#items + 1] = item end end
        section("Findings", "level 60, for the simulated build and encounter")
        paged("findings", findings, 3, function(finding)
            row(finding.text, nil, nil, {card=true, sub="Mission " .. finding.mission .. " · " .. evidence(pack, finding.evidence)})
        end)
        if #items > 0 then
            section("Items with findings", #items .. " items")
            paged("findingItems", items, 2, function(item) itemRow(item, item.finding.context) end)
        end
    end
    content:SetHeight(math.max(cursor + 4, 1))
    ui.bar:Fit(cursor + 4, height - top - 12)
end

function ns.updateTracker()
    if not tracker then return end
    local p = personal()
    if not p or p.ui.tracker~=true or (p.ui.hideTrackerInCombat~=false and InCombatLockdown and InCombatLockdown()) then
        tracker:Hide()
        return
    end
    local names={}
    local title=ui.paint("gold", "Gear targets")
    for id,mark in pairs(p.items) do
        if mark=="target" then names[#names+1]=ns.itemName(id) end
    end
    table.sort(names)
    tracker.text:SetText(p.ui.trackerCollapsed and title or title.."\n"..(#names>0 and table.concat(names,"\n",1,math.min(3,#names)) or "Nothing chosen yet")
        ..(#names>3 and "\n"..ui.paint("muted", "and "..(#names-3).." more") or ""))
    tracker:SetHeight(math.max(26, (tracker.text:GetStringHeight() or 0) + 16))
    tracker:Show()
end

function ns.updateSnapshot(row)
    -- Rebind the exact slot on a refresh, including enchant changes and duplicate rings.
    if selectedEntry then
        local gear = row and (row.equipment or row.lastKnownEquipment)
        local replacement
        for _, entry in ipairs(gear or {}) do
            if entry.slot == selectedEntry.slot and entry.itemID == selectedItem then replacement = entry; break end
        end
        selectedEntry = replacement
        if not replacement then selectedItem = nil end
    end
    snapshot = row
    ns.updateTracker()
    if ns.updateLegacyPopup then ns.updateLegacyPopup(row) end
    if window and window:IsShown() then refresh() end
end

local function createWindow()
    if window then return end
    local p = personal()
    local width, height = windowSize()
    window = CreateFrame("Frame", "FCCResearchWindow", UIParent, "BackdropTemplate")
    window:SetSize(width, height)
    window:SetClampedToScreen(true)
    window:SetMovable(true)
    window:EnableMouse(true)
    flat(window, C.bg, C.edge)
    ui.shadow(window, 22)
    -- Header band behind the title and tabs, fading into the window.
    local band = window:CreateTexture(nil, "BACKGROUND", nil, 1)
    band:SetPoint("TOPLEFT", 1, -1); band:SetPoint("TOPRIGHT", -1, -1); band:SetHeight(78)
    band:SetColorTexture(unpack(C.header))
    local rule = window:CreateTexture(nil, "BORDER")
    rule:SetPoint("TOPLEFT", 1, -78); rule:SetPoint("TOPRIGHT", -1, -78); rule:SetHeight(1)
    rule:SetColorTexture(unpack(C.edge))
    local crown = window:CreateTexture(nil, "BORDER")
    crown:SetPoint("TOPLEFT", 1, -1); crown:SetPoint("TOPRIGHT", -1, -1); crown:SetHeight(2)
    crown:SetColorTexture(unpack(C.gold))
    local saved = p and p.ui or {}
    local savedScale = type(saved.scale) == "number" and saved.scale or 1
    window:SetScale(math.max(0.65, math.min(1.3, savedScale)))
    local x, y = tonumber(saved.x) or 0, tonumber(saved.y) or 0
    window:SetPoint("CENTER", UIParent, "CENTER", x, y)
    local drag = CreateFrame("Frame", nil, window)
    drag:SetPoint("TOPLEFT", 1, -3); drag:SetPoint("TOPRIGHT", window, "TOPRIGHT", -170, -3); drag:SetHeight(43)
    drag:EnableMouse(true); drag:RegisterForDrag("LeftButton")
    drag:SetScript("OnDragStart", function() window:StartMoving() end)
    drag:SetScript("OnDragStop", function()
        window:StopMovingOrSizing()
        local cx, cy = window:GetCenter()
        local px, py = UIParent:GetCenter()
        if not cx or not px then return end
        local scale = window:GetScale()
        local x, y = cx - px/scale, cy - py/scale
        -- StartMoving re-anchors the window to a corner; anchor it back to its centre so it stays put.
        window:ClearAllPoints()
        window:SetPoint("CENTER", UIParent, "CENTER", x, y)
        if p then saved.x, saved.y = x, y end
    end)
    ui.badge = ui.portrait(drag, 28)
    ui.badge:SetPoint("LEFT", 13, 0)
    heading = drag:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    heading:SetPoint("LEFT", ui.badge, "RIGHT", 10, 0); heading:SetTextColor(unpack(C.text))
    local close = ui.iconButton(window, "close")
    close:SetPoint("TOPRIGHT", -10, -12)
    close:SetScript("OnClick", function() window:Hide() end)
    local function changeScale(delta)
        local nextScale = math.max(0.65, math.min(1.3, window:GetScale() + delta))
        window:SetScale(nextScale)
        if p then saved.scale = nextScale end
    end
    local scaleUp, scaleDown = ui.iconButton(window, "plus"), ui.iconButton(window, "minus")
    scaleUp:SetPoint("RIGHT", close, "LEFT", -2, 0); scaleUp:SetScript("OnClick", function() changeScale(0.1) end)
    scaleDown:SetPoint("RIGHT", scaleUp, "LEFT", -2, 0); scaleDown:SetScript("OnClick", function() changeScale(-0.1) end)
    -- The one filled button: saving is the action that matters outside this window.
    local sync = ui.button(window, "Sync", 72)
    flat(sync, C.gold, C.gold)
    sync:SetPoint("RIGHT", scaleDown, "LEFT", -8, 0)
    sync.label:SetTextColor(unpack(C.onGold)); sync.label:SetPoint("CENTER", 9, 0)
    if sync.label.SetShadowOffset then sync.label:SetShadowOffset(0, 0) end
    ui.glyph(sync, "sync", 12, C.onGold):SetPoint("RIGHT", sync.label, "LEFT", -5, 0)
    sync:SetScript("OnClick", function() if ns.syncNow then ns.syncNow() end end)
    sync:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
        GameTooltip:SetText("Sync to apps", 1, 0.82, 0)
        local _, auto, text = 0, true, "Sync reloads the UI to save game data."
        if ns.syncStatus then _, auto, text = ns.syncStatus() end
        GameTooltip:AddLine(text, 0.85, 0.85, 0.85, true)
        GameTooltip:AddLine("Click to save now; the UI reloads.", 0.85, 0.85, 0.85, true)
        GameTooltip:AddLine(auto and "Save reminder: on in rest areas." or "Save reminder: off (/fcc autosync on).", 0.6, 0.6, 0.6, true)
        GameTooltip:Show()
    end)
    sync:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
    tip(close, "Close", "Esc closes it too.")
    tip(scaleUp, "Larger window", "Your size is remembered.")
    tip(scaleDown, "Smaller window", "Your size is remembered.")
    local tabHelp = {Overview="Your character at a glance and what to do next.", Gear="Your equipment, upgrades by dungeon, gear targets and research.",
        Talents="Your talents and the plan from the FCC app, with the next pick.",
        Legacy="Which Legacy points to earn next, and every challenge.", Crafting="Professions on this character and across your characters."}
    -- Widths follow the labels so all five tabs fit on one row with room for Back.
    local tabWidths = {Overview=88, Gear=70, Talents=84, Legacy=80, Crafting=108}
    local tabX = 12
    for _, section in ipairs(TABS) do
        local label = TAB_LABELS[section] or section
        local b = ui.tab(window, TAB_GLYPHS[section], label, tabWidths[section])
        b:SetPoint("TOPLEFT", tabX, -48)
        b:SetScript("OnClick", function() ns.showSection(section) end)
        tip(b, label, tabHelp[section])
        tabX = tabX + tabWidths[section] + 4
        tabButtons[section] = b
    end
    for i = 1, 6 do stripButtons[i] = ui.button(window, "", 60) end
    search = ui.searchBox(window, 150, "Find an item")
    search:SetMaxLetters(72)
    search:SetPoint("TOPRIGHT", -14, -88)
    search:SetScript("OnTextChanged", function()
        selectedItem, selectedEntry, selectedLegacyChallenge = nil, nil, nil
        pages.items, pages.legacy = 1, 1
        goTop()
        refresh()
    end)
    ui.legend = window:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    ui.legend:SetPoint("TOPRIGHT", -18, -94); ui.legend:SetTextColor(unpack(C.muted))
    filter = ui.button(window, "Role", 100)
    filter:SetScript("OnClick", function()
        if not p then return end
        saved.role = ({cat="bear", bear=false})[saved.role or ""]
        if saved.role == nil then saved.role = "cat" end
        refresh()
    end)
    horizon = ui.button(window, "Phase", 118)
    horizon:SetScript("OnClick", function()
        if not p then return end
        saved.horizon = ({leveling="pre-raid", ["pre-raid"]="raid", raid=false})[saved.horizon or ""]
        if saved.horizon == nil then saved.horizon = "leveling" end
        refresh()
    end)
    back = ui.button(window, "Back", 72)
    back:SetPoint("TOPRIGHT", -14, -50)
    back.label:SetPoint("CENTER", 6, 0)
    ui.glyph(back, "back", 12, C.gold):SetPoint("RIGHT", back.label, "LEFT", -4, 0)
    back:SetScript("OnClick", function()
        open(function()
            if selectedItem then selectedItem, selectedEntry = nil, nil
            else selectedDungeon, selectedLegacyChallenge = nil, nil end
        end)
    end)
    tip(filter, "Role filter", "Click to switch: all roles, Cat, Bear.")
    tip(horizon, "Phase filter", "Click to switch: all phases, leveling, pre-raid, raid.")
    tip(back, "Back", "Return to the previous list.")
    tip(drag, "Forever Command Center", "Drag the title bar to move the window. Esc closes it.")
    scroll = CreateFrame("ScrollFrame", nil, window)
    content = CreateFrame("Frame", nil, scroll)
    content:SetSize(width - 38, 1); scroll:SetScrollChild(content)
    ui.bar = ui.scrollBar(scroll, window, function(step) if ui.flip then ui.flip(step) end end)
    if UISpecialFrames then UISpecialFrames[#UISpecialFrames+1] = window:GetName() end
    window:Hide()
end

function ns.toggle()
    createWindow()
    if window:IsShown() then window:Hide() else window:Show(); refresh() end
end

function ns.toggleTooltipDetail()
    local p=personal()
    if not p then return end
    p.ui.tooltipDetail=p.ui.tooltipDetail=="full" and "compact" or "full"
    print("FCC: Tooltip detail "..p.ui.tooltipDetail..".")
end

function ns.showSection(section)
    createWindow()
    pages, chosen = {}, {}
    tab,selectedItem,selectedEntry,selectedDungeon,selectedLegacyChallenge=section,nil,nil,nil,nil
    if section=="Dungeons" and type(GetInstanceInfo)=="function" then
        local ok,name,instanceType=pcall(GetInstanceInfo)
        name=safe(name);instanceType=safe(instanceType)
        if ok and type(name)=="string" and (instanceType=="party" or instanceType=="raid") then
            for _, place in ipairs(ns.gear.places(ns.wearer())) do if place.name==name then selectedDungeon=name;break end end
        end
    end
    window:Show()
    search:SetText("")
    goTop()
    refresh()
end

local init = CreateFrame("Frame")
init:RegisterEvent("PLAYER_LOGIN")
init:SetScript("OnEvent", function(self)
    if tracker then ns.updateTracker(); return end
    self:UnregisterEvent("PLAYER_LOGIN")
    local stale = personal() and ns.simBuildStale(personal().simBuild)
    if stale then print("FCC: Your simulated build may be out of date. " .. stale .. " Run it again in the FCC app, then Talents > Import a build.") end
    pcall(self.RegisterEvent,self,"PLAYER_REGEN_DISABLED")
    pcall(self.RegisterEvent,self,"PLAYER_REGEN_ENABLED")
    if Minimap then
        minimap = CreateFrame("Button", "FCCResearchMinimapButton", Minimap)
        minimap:SetSize(28, 28)
        local face = ui.portrait(minimap, 28)
        -- Same level as the button, so the hover light lands on the picture and not behind it.
        if minimap:GetFrameLevel() then face:SetFrameLevel(minimap:GetFrameLevel()) end
        face:SetAllPoints(minimap); face.icon:SetTexture(ns.classIcon(currentClass()))
        minimap:SetHighlightTexture(ui.media("disc"), "ADD")
        local hl = minimap.GetHighlightTexture and minimap:GetHighlightTexture()
        if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, 0.2) end
        -- On the minimap's rim; drag it to where other addons' buttons leave room.
        local settings = personal()
        local function place()
            local angle = math.rad(settings and tonumber(settings.ui.minimapAngle) or 225)
            local radius = (Minimap:GetWidth() or 140) / 2 + 5
            minimap:ClearAllPoints()
            minimap:SetPoint("CENTER", Minimap, "CENTER", math.cos(angle) * radius, math.sin(angle) * radius)
        end
        place()
        minimap:RegisterForDrag("LeftButton")
        minimap:SetScript("OnDragStart", function(self)
            self:SetScript("OnUpdate", function()
                local mx, my = Minimap:GetCenter()
                local cx, cy = GetCursorPosition()
                local scale = Minimap:GetEffectiveScale()
                if not mx or not settings then return end
                settings.ui.minimapAngle = math.deg(math.atan2(cy / scale - my, cx / scale - mx)) % 360
                place()
            end)
        end)
        minimap:SetScript("OnDragStop", function(self) self:SetScript("OnUpdate", nil) end)
        minimap:SetScript("OnClick", ns.toggle)
        tip(minimap, "Forever Command Center", "Click to open or close, drag to move. /fcc help lists every command.")
    end
    tracker = CreateFrame("Frame", "FCCResearchTracker", UIParent, "BackdropTemplate")
    tracker:SetSize(205, 100); tracker:SetPoint("RIGHT", UIParent, "RIGHT", -28, 8)
    tracker:SetClampedToScreen(true); tracker:SetMovable(true); tracker:EnableMouse(true)
    tracker:RegisterForDrag("LeftButton")
    local settings=personal()
    local pos=settings and settings.ui
    if pos and type(pos.trackerX)=="number" and type(pos.trackerY)=="number" then
        tracker:ClearAllPoints();tracker:SetPoint("CENTER",UIParent,"BOTTOMLEFT",pos.trackerX,pos.trackerY)
    end
    tracker:SetScript("OnDragStart",function(self) self:StartMoving() end)
    tracker:SetScript("OnDragStop",function(self)
        self:StopMovingOrSizing()
        if pos then pos.trackerX,pos.trackerY=self:GetCenter() end
    end)
    tracker:SetScript("OnMouseUp",function(_,button)
        if button=="RightButton" and pos then pos.trackerCollapsed=not pos.trackerCollapsed;ns.updateTracker() end
    end)
    flat(tracker, {C.bg[1], C.bg[2], C.bg[3], 0.85}, C.edge)
    local stripe = tracker:CreateTexture(nil, "ARTWORK")
    stripe:SetPoint("TOPLEFT", 0, 0); stripe:SetPoint("BOTTOMLEFT", 0, 0); stripe:SetWidth(2)
    stripe:SetColorTexture(unpack(C.gold))
    tracker.text = tracker:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    if tracker.text.SetSpacing then tracker.text:SetSpacing(3) end
    tracker.text:SetPoint("TOPLEFT", 12, -8); tracker.text:SetPoint("RIGHT", -8, 0); tracker.text:SetJustifyH("LEFT")
    indexItems(research()); ns.updateTracker()
end)

local seenTooltips=setmetatable({}, {__mode="k"})
if TooltipDataProcessor and Enum and Enum.TooltipDataType and TooltipDataProcessor.AddTooltipPostCall then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tooltip, data)
        local pack, p=research(), FCCPersonalDB
        data=safe(data)
        if not tooltip or type(data)~="table" or (type(FCCDB)=="table" and FCCDB.advisorTooltips==false) then return end
        local id=safe(data.id)
        if type(id)~="number" then return end
        local item=indexItems(pack)[id]
        local mark=type(p)=="table" and type(p.items)=="table" and statusNames[p.items[id]]
        local tag=type(p)=="table" and type(p.tags)=="table" and p.tags[id]
        -- Points with the stat weights from /fcc sim, for any item with stats (every class).
        local points
        local weights,info=ns.gearWeights(p)
        if weights and tooltip.GetItem then
            local ok,_,link=pcall(tooltip.GetItem,tooltip)
            if ok and type(link)=="string" then points=ns.itemPoints({link=link,enchantID=ns.itemVariants and (ns.itemVariants(link,id))},weights) end
        end
        if not item and not mark and not tag and not points then return end
        local previous=seenTooltips[tooltip]
        local lines=tooltip.NumLines and tooltip:NumLines()
        if previous and previous.id==id and lines and lines==previous.lines then return end
        if not previous and tooltip.HookScript then
            pcall(tooltip.HookScript,tooltip,"OnTooltipCleared",function(self)
                if seenTooltips[self] then seenTooltips[self].id=nil end
            end)
        end
        if item or mark or tag then
            local top="FCC · "..(item and item.keeper or "Personal plan")
            tooltip:AddLine(top..(mark and " · "..mark or "")..(tag and " · "..tag or ""),0.76,0.87,0.60,true)
        end
        if points then
            ns.tipPoints=id
            tooltip:AddLine(string.format("FCC · %.1f points · %s", points, info.personal and p.simWeights.context or info.name),0.84,0.67,0.35,true)
        end
        local detailed=type(p)=="table" and type(p.ui)=="table" and p.ui.tooltipDetail=="full"
        if item then
            if item.routes[1] then tooltip:AddLine(routeText(item.routes[1]),0.85,0.77,0.60,true) end
            if item.skill_to_equip then tooltip:AddLine(item.skill_to_equip,0.85,0.77,0.60,true) end
            if detailed and item.effect then tooltip:AddLine(item.effect,0.85,0.77,0.60,true) end
            if detailed and ns.feralResearch() then
                for _,role in ipairs({"cat","bear"}) do
                    if item.uses[role] then tooltip:AddLine(role:upper().." · "..item.uses[role],0.86,0.86,0.82,true) end
                end
                if item.finding then
                    local prefix = item.finding.role == "bear" and "Historical Bear · " or ""
                    tooltip:AddLine(prefix..item.finding.context.." · "..evidence(pack,item.finding.evidence).." · "..pack.manifest.version,0.85,0.77,0.60,true)
                end
            end
            if not compatible(pack) then tooltip:AddLine(evidence(pack,"stale"),0.85,0.77,0.60,true) end
        end
        seenTooltips[tooltip]={id=id,lines=tooltip.NumLines and tooltip:NumLines()}
    end)
end

-- "Save for your apps": a click is the only way the client lets an addon save, see syncReminderTick.
do
    local prompt
    local function build()
        local ui = ns.ui
        local C = ui.color
        prompt = CreateFrame("Frame", "FCCSyncPrompt", UIParent, "BackdropTemplate")
        prompt:SetSize(290, 84)
        prompt:SetPoint("TOP", UIParent, "TOP", 0, -120)
        prompt:SetFrameStrata("HIGH"); prompt:SetClampedToScreen(true); prompt:EnableMouse(true)
        ui.flat(prompt, C.bg, C.edge); ui.shadow(prompt, 14)
        ui.glyph(prompt, "sync", 14, C.gold):SetPoint("TOPLEFT", 10, -11)
        local title = prompt:CreateFontString(nil, "OVERLAY", "GameFontNormal")
        title:SetPoint("TOPLEFT", 30, -11); title:SetTextColor(unpack(C.gold)); title:SetText("Save for your apps?")
        local text = prompt:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        text:SetPoint("TOPLEFT", 12, -32); text:SetWidth(266); text:SetJustifyH("LEFT")
        text:SetTextColor(unpack(C.muted)); text:SetText("The latest play is not saved yet. The UI reloads.")
        local later = ui.button(prompt, "Later", 80)
        later:SetPoint("BOTTOMRIGHT", -10, 8)
        later:SetScript("OnClick", function() prompt:Hide() end)
        ui.tip(later, "Later", "Asks again in an hour. /fcc autosync off stops it.")
        local save = ui.button(prompt, "Save now", 100)
        ui.flat(save, C.gold, C.gold)
        save.label:SetTextColor(unpack(C.onGold))
        if save.label.SetShadowOffset then save.label:SetShadowOffset(0, 0) end
        save:SetPoint("RIGHT", later, "LEFT", -8, 0)
        save:SetScript("OnClick", function() prompt:Hide(); if ns.syncNow then ns.syncNow() end end)
        prompt.save, prompt.later = save, later
        -- Out of the way in a fight, and a reload is refused there anyway.
        prompt:RegisterEvent("PLAYER_REGEN_DISABLED")
        prompt:SetScript("OnEvent", function(self) self:Hide() end)
    end
    function ns.showSyncPrompt()
        if not ns.ui or type(CreateFrame) ~= "function" then return false end
        if not prompt then build() end
        prompt:Show()
        return true
    end
end
