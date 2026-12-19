local _, ns = ...
local window, content, tracker, minimap, search, searchLabel, heading, scroll, filter, horizon, scaleDown, scaleUp, back, close, goals
local tab, selectedItem, selectedDungeon = "Overview", nil, nil
local selectedLegacyChallenge
local legacyPage, showRoster, showAlliancePlan = 1, false, false
local LEGACY_PAGE_SIZE = 8
local showAllRuns = false
-- The worn copy picked on the paperdoll (link with suffix, enchant), so its points match the doll.
local selectedEntry
local snapshot, controls, itemIndex, materialInput, indexedPack = nil, {}, {}, nil, nil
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
local function planText(plan)
    return plan[2] .. " · " .. plan[3] .. " · " .. plan[4] .. " + " .. plan[5] .. ". " .. plan[6]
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
local coverageLabels = {}
for _, name in ipairs(professionNames) do
    coverageLabels[#coverageLabels + 1] = name .. " ×" .. coverage[name]
end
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
                if not index or index > 39 or not value or math.abs(value) > 100 or count >= 40 then return end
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
-- Hover help: every header control says what a click does.
local function tip(frame, title, text)
    frame:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
        GameTooltip:SetText(title, 1, 0.82, 0)
        if text then GameTooltip:AddLine(text, 0.9, 0.9, 0.9, true) end
        GameTooltip:Show()
    end)
    frame:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
end

-- ---------------------------------------------------------------------------
-- Look: one dark theme like the desktop app. Flat panels, thin gold edges.
local THEME = {bg={0.035, 0.05, 0.085, 0.97}, panel={0.075, 0.1, 0.155, 0.92}, edge={0.42, 0.35, 0.2, 1},
    gold={0.84, 0.67, 0.35}, text={0.92, 0.93, 0.95}, muted={0.6, 0.64, 0.7}}
local WHITE = "Interface\\Buttons\\WHITE8X8"
local function flat(frame, color, edge)
    if not frame.SetBackdrop then return end
    frame:SetBackdrop({bgFile=WHITE, edgeFile=WHITE, edgeSize=1})
    frame:SetBackdropColor(unpack(color or THEME.panel))
    frame:SetBackdropBorderColor(unpack(edge or THEME.edge))
end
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
}
function ns.itemPoints(entry, weights, parts)
    if type(weights) ~= "table" or type(entry) ~= "table" then return end
    local total, any = 0, false
    local stats = itemStatsOf(entry.link)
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
local function explainPoints(row, p, link)
    if selectedEntry and not snapshot.equipment then row("Last known equipment") end
    local weights = activeWeights(p)
    if not weights then
        if snapshot and snapshot.level and snapshot.level < 60 then
            row("Leveling · compare stats and sources. Level 60 weights are off.")
        elseif p and matchingWeights(p.simWeights) then
            row("No matching weights for this role. Change the Gear role filter or apply matching weights.")
        elseif snapshot and snapshot.level == 60 then
            row("No active weights for this character. Check Simulation in the FCC app.")
        end
        return
    end
    local parts, ranked = {}, {}
    local score, hasStats = ns.itemPoints(selectedEntry or {link=link}, weights, parts)
    if not score then
        row("No weighted stats available for this item.")
        return
    end
    local scale = p.simWeights
    local spec = tostring(scale.spec):sub(1,40):gsub("|","||"):upper()
    row(string.format("|cffd6aa5a%s · %.1f estimated points|r", spec, score))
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
    if #labels > 0 then row(table.concat(labels, " · ")) end
    if not hasStats then row("Partial estimate · only enchant stats available.") end
    if type(scale.context) == "string" and scale.context ~= "" then row("Weights · " .. (scale.context:gsub("|","||"))) end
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
    b.icon:SetPoint("TOPLEFT", 2, -2); b.icon:SetPoint("BOTTOMRIGHT", -2, 2)
    b.name = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.detail = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b.points = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b:SetHighlightTexture(WHITE)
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
    flat(doll.center, {0.05, 0.07, 0.11, 0.9})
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
local function drawDoll(gear, weights, width, top, onPick)
    if not doll then buildDoll() end
    local rowH, cols = 44, width >= 560
    local height = (cols and 8 or 11) * rowH + rowH + 8
    doll:ClearAllPoints(); doll:SetPoint("TOPLEFT", content, "TOPLEFT", 2, -top); doll:SetSize(width, height)
    local bySlot, total, scored, missing = {}, 0, false, false
    for _, e in ipairs(gear or {}) do bySlot[e.slot] = e end
    local function place(slot, x, y, side)
        local b, e = doll.slots[slot], bySlot[slot]
        layoutSlot(b, slot, x, y, side)
        if e then
            local name, link, q, icon = itemInfo(e.itemID)
            name = (e.link and e.link:match("|h%[(.-)%]|h")) or name or ("Item #" .. e.itemID)
            b.icon:SetTexture(icon or "Interface\\Icons\\INV_Misc_QuestionMark"); b.icon:SetDesaturated(false); b.icon:SetAlpha(1)
            local r, g, bl = quality(q)
            if b.SetBackdropBorderColor then b:SetBackdropBorderColor(r, g, bl, 1) end
            b.name:SetText(name); b.name:SetTextColor(r, g, bl)
            b.detail:SetText(e.enchantID and ns.enchantName(e.enchantID) or slotNames[slot]); b.detail:SetTextColor(e.enchantID and 0.3 or 0.6, e.enchantID and 0.9 or 0.64, e.enchantID and 0.3 or 0.7)
            local points = ns.itemPoints(e, weights)
            if points then total = total + points; scored = true else missing = true end
            b.points:SetText(points and string.format("%.0f", points) or "")
            b:SetScript("OnEnter", function(self)
                if not GameTooltip then return end
                GameTooltip:SetOwner(self, side == "right" and "ANCHOR_LEFT" or "ANCHOR_RIGHT")
                GameTooltip:SetHyperlink(e.link or link or ("item:" .. e.itemID))
                if points then GameTooltip:AddLine("FCC · " .. string.format("%.1f", points) .. " points with your stat weights", THEME.gold[1], THEME.gold[2], THEME.gold[3]) end
                GameTooltip:Show()
            end)
            b:SetScript("OnClick", function() onPick(e.itemID, e) end)
        else
            b.icon:SetTexture("Interface\\PaperDoll\\UI-Backpack-EmptySlot"); b.icon:SetAlpha(0.35)
            if b.SetBackdropBorderColor then b:SetBackdropBorderColor(0.22, 0.22, 0.25, 1) end
            b.name:SetText(slotNames[slot]); b.name:SetTextColor(unpack(THEME.muted))
            b.detail:SetText(gear and "Empty" or "Unknown"); b.detail:SetTextColor(0.45, 0.47, 0.5)
            b.points:SetText("")
            b:SetScript("OnEnter", nil); b:SetScript("OnClick", nil)
        end
        b:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
        b:Show()
    end
    if cols then
        for i, slot in ipairs(DOLL_LEFT) do place(slot, 0, -(i - 1) * rowH, "left") end
        for i, slot in ipairs(DOLL_RIGHT) do place(slot, width - 38, -(i - 1) * rowH, "right") end
        local start = math.max(0, (width - 3 * 194 - 12) / 2)
        for i, slot in ipairs(DOLL_BOTTOM) do place(slot, start + (i - 1) * 200, -8 * rowH - 6, "left") end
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
    doll.sub:SetText(snapshot and ("Level " .. (snapshot.level or "?") .. " " .. (snapshot.className or "")) or "")
    if doll.model and doll.model.SetUnit then pcall(doll.model.SetUnit, doll.model, "player") end
    doll.score:SetText(scored and string.format("%.0f", total) or "")
    doll.scoreLabel:SetText(scored and (missing and "partial gear points · missing stats" or "gear points · your stat weights") or (snapshot and snapshot.level and snapshot.level < 60 and "Leveling · compare stats and sources" or "Apply stat weights in the FCC app"))
    doll:Show()
    return height
end

-- Briefing header: name, level and an XP bar with the rested part shaded.
local function drawBriefCard(width, top)
    if not briefCard then
        briefCard = CreateFrame("Frame", nil, content, "BackdropTemplate")
        flat(briefCard)
        briefCard.name = briefCard:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
        briefCard.name:SetPoint("TOPLEFT", 10, -9)
        briefCard.level = briefCard:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
        briefCard.level:SetPoint("LEFT", briefCard.name, "RIGHT", 8, 0)
        briefCard.rested = CreateFrame("StatusBar", nil, briefCard)
        briefCard.rested:SetPoint("TOPLEFT", 10, -34); briefCard.rested:SetPoint("TOPRIGHT", -10, -34); briefCard.rested:SetHeight(10)
        briefCard.rested:SetStatusBarTexture(WHITE); briefCard.rested:SetStatusBarColor(0.3, 0.45, 0.85, 0.45)
        briefCard.xp = CreateFrame("StatusBar", nil, briefCard)
        briefCard.xp:SetAllPoints(briefCard.rested)
        briefCard.xp:SetStatusBarTexture(WHITE); briefCard.xp:SetStatusBarColor(0.62, 0.33, 0.9, 1)
        briefCard.track = briefCard:CreateTexture(nil, "BACKGROUND")
        briefCard.track:SetAllPoints(briefCard.rested); briefCard.track:SetColorTexture(1, 1, 1, 0.06)
        briefCard.info = briefCard:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
        briefCard.info:SetPoint("TOPLEFT", briefCard.rested, "BOTTOMLEFT", 0, -4)
    end
    briefCard:ClearAllPoints(); briefCard:SetPoint("TOPLEFT", content, "TOPLEFT", 2, -top); briefCard:SetSize(width, 62)
    local s = snapshot or {}
    briefCard.name:SetText(s.name or "Character observation unknown")
    local classColor = RAID_CLASS_COLORS and RAID_CLASS_COLORS[s.classFile or ""]
    if classColor then briefCard.name:SetTextColor(classColor.r, classColor.g, classColor.b) end
    briefCard.level:SetText(s.level and ("Level " .. s.level .. (s.className and " · " .. s.className or "")) or "")
    local max = (s.xpMax and s.xpMax > 0) and s.xpMax or 1
    briefCard.xp:SetMinMaxValues(0, max); briefCard.xp:SetValue(s.xp or 0)
    briefCard.rested:SetMinMaxValues(0, max); briefCard.rested:SetValue(math.min(max, (s.xp or 0) + (s.restedXP or 0)))
    local pct = s.xp and s.xpMax and s.xpMax > 0 and math.floor(100 * s.xp / s.xpMax) or nil
    -- Rested as a share of the level, as players count it: a full pool is 150% (more with Well Rested).
    local restedPct = s.restedXP and s.xpMax and s.xpMax > 0 and math.floor(100 * s.restedXP / s.xpMax) or nil
    local rested = s.restedXP and ("Rested " .. (restedPct and (restedPct .. "%") or (s.restedXP .. " XP"))) or "Rested not reported"
    local progress = pct and (pct .. "% of level " .. (s.level or "?")) or "XP not reported"
    briefCard.info:SetText(s.level == 60 and "Max level" or (progress .. " · " .. rested))
    briefCard:Show()
    return 62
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
    b:SetSize(36, 36)
    flat(b, {0.02, 0.03, 0.05, 1}, TT.locked)
    b.icon = b:CreateTexture(nil, "ARTWORK")
    b.icon:SetPoint("TOPLEFT", 2, -2); b.icon:SetPoint("BOTTOMRIGHT", -2, 2)
    b.rank = b:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    b.rank:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 6, -5)
    b.rankBg = b:CreateTexture(nil, "ARTWORK", nil, 7)
    b.rankBg:SetColorTexture(0, 0, 0, 0.88)
    b.rankBg:SetPoint("TOPLEFT", b.rank, "TOPLEFT", -2, 1); b.rankBg:SetPoint("BOTTOMRIGHT", b.rank, "BOTTOMRIGHT", 2, -1)
    b.now = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.now:SetPoint("TOPLEFT", b, "TOPLEFT", -6, 5)
    b.nowBg = b:CreateTexture(nil, "ARTWORK", nil, 7)
    b.nowBg:SetColorTexture(0, 0, 0, 0.88)
    b.nowBg:SetPoint("TOPLEFT", b.now, "TOPLEFT", -2, 1); b.nowBg:SetPoint("BOTTOMRIGHT", b.now, "BOTTOMRIGHT", 2, -1)
    b.name = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.name:SetPoint("TOP", b, "BOTTOM", 0, -5)
    b.name:SetJustifyH("CENTER")
    if b.name.SetMaxLines then b.name:SetMaxLines(2) end
    b.glow = CreateFrame("Frame", nil, b)
    b.glow:SetPoint("TOPLEFT", b, "TOPLEFT", -4, 4); b.glow:SetPoint("BOTTOMRIGHT", b, "BOTTOMRIGHT", 4, -4)
    edgeBox(b.glow, 3, TT.next)
    local anim = b.glow.CreateAnimationGroup and b.glow:CreateAnimationGroup()
    if type(anim) == "table" then
        anim:SetLooping("BOUNCE")
        local fade = anim:CreateAnimation("Alpha")
        if type(fade) == "table" then fade:SetFromAlpha(1); fade:SetToAlpha(0.35); fade:SetDuration(0.8) end
        b.glowAnim = anim
    end
    b:SetHighlightTexture(WHITE)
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
    b.line:SetColorTexture(THEME.gold[1], THEME.gold[2], THEME.gold[3], 1)
    b:SetHighlightTexture(WHITE)
    local hl = b.GetHighlightTexture and b:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, 0.06) end
    return b
end
local function buildTalentBoard()
    talentBoard = CreateFrame("Frame", nil, content, "BackdropTemplate")
    flat(talentBoard, {0.05, 0.07, 0.11, 0.9}, {1, 1, 1, 0.08})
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
        if k == i then b.text:SetTextColor(THEME.gold[1], THEME.gold[2], THEME.gold[3]) else b.text:SetTextColor(unpack(THEME.muted)) end
        b.line:SetShown(k == i)
        b:SetScript("OnClick", function() onTab(k) end)
        b:Show()
    end
    local rows, cols = 0, 4
    for _, t in ipairs(tree.talents) do rows = math.max(rows, t[4] + 1) end
    local gridW = math.min(width - 8, 440)
    local colW, pitch, left, gridTop = gridW / cols, 74, (width - gridW) / 2, 48
    local function cellXY(t) return left + t[5] * colW + (colW - 36) / 2, -(gridTop + t[4] * pitch) end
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
                line(math.min(px, tx) + 36, py - 16, math.abs(tx - px) - 36, 4, lit)
            else
                -- From below the prerequisite's name down to the talent, so the line never crosses text.
                line(tx + 16, py - 66, 4, py - 66 - ty, lit)
            end
        end
    end
    for j, t in ipairs(tree.talents) do
        local b = board.cells[j] or talentCell(board)
        board.cells[j] = b
        local x, y = cellXY(t)
        b:ClearAllPoints(); b:SetPoint("TOPLEFT", board, "TOPLEFT", x, y)
        b.name:SetWidth(colW - 6)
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
        b.now:SetText(showNow and ("now " .. h) or ""); b.now:SetShown(showNow); b.nowBg:SetShown(showNow)
        b.name:SetText(t[2])
        if isNext then b.name:SetTextColor(TT.next[1], TT.next[2], TT.next[3])
        elseif state == "locked" then b.name:SetTextColor(0.5, 0.55, 0.62)
        else b.name:SetTextColor(unpack(THEME.text)) end
        b.glow:SetShown(isNext)
        if type(b.glowAnim) == "table" then if isNext then b.glowAnim:Play() else b.glowAnim:Stop() end end
        b:SetScript("OnEnter", function(self)
            if not GameTooltip then return end
            GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
            local ok = type(GameTooltip.SetSpellByID) == "function" and pcall(GameTooltip.SetSpellByID, GameTooltip, t[1])
            if not ok then GameTooltip:SetText(t[2], 1, 1, 1) end
            GameTooltip:AddLine((view.planned and "FCC plan " or "Rank ") .. r .. "/" .. t[3] .. (showNow and ("  ·  you have " .. h) or ""),
                THEME.gold[1], THEME.gold[2], THEME.gold[3])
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
    local height = gridTop + rows * pitch + 2
    board:ClearAllPoints(); board:SetPoint("TOPLEFT", content, "TOPLEFT", 2, -top); board:SetSize(width, height)
    board:Show()
    return height
end

-- The window's tabs, all on one row (no "More" menu): everything is one click away.
local TABS = {"Overview", "Gear", "Talents", "Legacy", "Crafting"}
local TAB_LABELS = {Overview="Briefing", Crafting="Professions"}
-- Research views opened from the bottom of the Gear tab; the Gear tab stays lit and Back returns to it.
local GEAR_SECTIONS = {Dungeons="Upgrades by dungeon", Targets="Gear targets", Research="Research findings", Patch="Patch simulations"}
local GEAR_SECTION_ORDER = {"Dungeons", "Targets", "Research", "Patch"}

-- The window keeps one size on every tab (it used to shrink on the Briefing and jump when switching).
local WINDOW_WIDTH, WINDOW_HEIGHT = 680, 512
local function windowSize()
    return math.min(WINDOW_WIDTH, UIParent:GetWidth() - 36), math.min(WINDOW_HEIGHT, UIParent:GetHeight() - 36)
end

local function refresh()
    if not window or not window:IsShown() then return end
    for _, c in ipairs(controls) do c:Hide() end
    if materialInput then materialInput:Hide() end
    if doll then doll:Hide() end
    if briefCard then briefCard:Hide() end
    if talentBoard then talentBoard:Hide() end
    local p, pack = personal(), research()
    local index = indexItems(pack)
    local cursor, used = 0, 0
    local function row(text, callback, itemID, hyperlink)
        used = used + 1
        local button = controls[used]
        if not button then
            button = CreateFrame("Button", nil, content)
            button.text = button:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
            button.text:SetJustifyH("LEFT")
            button.icon = button:CreateTexture(nil, "ARTWORK")
            button.icon:SetSize(22, 22)
            button.icon:SetPoint("TOPLEFT", 6, -3)
            button.bg = button:CreateTexture(nil, "BACKGROUND")
            button.bg:SetPoint("TOPLEFT", 0, -1); button.bg:SetPoint("BOTTOMRIGHT", 0, 1)
            button.accent = button:CreateTexture(nil, "BORDER")
            button.accent:SetPoint("TOPLEFT", 0, -1); button.accent:SetPoint("BOTTOMLEFT", 0, 1); button.accent:SetWidth(2)
            button.accent:SetColorTexture(THEME.gold[1], THEME.gold[2], THEME.gold[3], 0.8)
            button:SetHighlightTexture(WHITE)
            local hl = button.GetHighlightTexture and button:GetHighlightTexture()
            if hl and hl.SetVertexColor then hl:SetVertexColor(THEME.gold[1], THEME.gold[2], THEME.gold[3], 0.1) end
            controls[used] = button
        end
        button:ClearAllPoints()
        button:SetPoint("TOPLEFT", content, "TOPLEFT", 2, -cursor)
        button:SetPoint("RIGHT", content, "RIGHT", -4, 0)
        button.text:ClearAllPoints()
        button.text:SetPoint("TOPLEFT", itemID and 35 or 7, -5)
        button.text:SetPoint("RIGHT", button, "RIGHT", -8, 0)
        button.text:SetTextColor(callback and 0.95 or 0.86, callback and 0.88 or 0.88, callback and 0.7 or 0.9)
        button.text:SetText(text)
        -- Clickable rows sit on a faint card with a gold edge; plain rows are text.
        button.bg:SetColorTexture(1, 1, 1, callback and 0.04 or 0)
        button.accent:SetShown(callback ~= nil and not itemID)
        if button.EnableMouse then button:EnableMouse(callback ~= nil or itemID ~= nil) end
        local height = math.max(26, button.text:GetStringHeight() + 12)
        button:SetHeight(height)
        button:SetScript("OnClick", callback)
        button:SetScript("OnEnter", nil)
        button:SetScript("OnLeave", nil)
        button.icon:Hide()
        if itemID then
            local _, link, quality, icon = itemInfo(itemID)
            local record = index[itemID]
            local color = ITEM_QUALITY_COLORS and ITEM_QUALITY_COLORS[quality or record and record.quality or 0]
            if color then button.text:SetTextColor(color.r, color.g, color.b) end
            button.icon:SetTexture(icon or (record and record.icon and "Interface\\Icons\\" .. record.icon) or "Interface\\Icons\\INV_Misc_QuestionMark")
            button.icon:Show()
            button:SetScript("OnEnter", function(self)
                if GameTooltip then
                    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
                    GameTooltip:SetHyperlink(hyperlink or link or "item:" .. itemID)
                    GameTooltip:Show()
                end
            end)
            button:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
        end
        button:Show()
        cursor = cursor + height + 2
    end
    local function section(text)
        if cursor > 0 then cursor = cursor + 5 end
        row("|cffd6aa5a" .. text:upper() .. "|r")
    end

    local function itemRow(item, prefix, link)
        row((prefix or "") .. item.name .. "  ·  " .. itemStatus(item.id), function()
            selectedItem, selectedEntry = item.id, nil
            scroll:SetVerticalScroll(0)
            refresh()
        end, item.id, link)
    end

    local detail=selectedItem ~= nil or selectedDungeon ~= nil or selectedLegacyChallenge ~= nil
    local briefingHome=tab=="Overview" and not detail
    -- Research views without a tab of their own open from the Gear tab and go back to it.
    local gearSub=GEAR_SECTIONS[tab] ~= nil
    -- One size and place for every tab and subview: switching tabs never moves or resizes the window.
    local width, height = windowSize()
    if math.abs(window:GetWidth() - width) > 0.5 or math.abs(window:GetHeight() - height) > 0.5 then window:SetSize(width, height) end
    content:SetSize(width-46,1)
    local hasSearch=not detail and (tab=="Gear" or tab=="Dungeons" or tab=="Legacy")
    local hasFilters=not selectedItem and (tab=="Gear" or tab=="Dungeons" or tab=="Research")
    search:SetShown(hasSearch)
    searchLabel:SetShown(hasSearch)
    filter:SetShown(hasFilters and ns.feralResearch())
    horizon:SetShown(hasFilters and hasSearch)
    horizon:ClearAllPoints()
    if ns.feralResearch() then horizon:SetPoint("LEFT", filter, "RIGHT", 3, 0) else horizon:SetPoint("LEFT", search, "RIGHT", 7, 0) end
    if not hasSearch then search:ClearFocus() end
    scroll:ClearAllPoints()
    scroll:SetPoint("TOPLEFT",12,(hasSearch or hasFilters) and -103 or -73)
    scroll:SetPoint("BOTTOMRIGHT",-31,12)
    for name, b in pairs(tabButtons) do
        local active = name == tab or (name == "Gear" and gearSub)
        b:SetActive(active)
    end
    heading:SetText(selectedItem and "Acquisition" or tab=="Overview" and "Character Briefing" or GEAR_SECTIONS[tab] or TAB_LABELS[tab] or tab)
    back:SetShown(detail or gearSub)
    filter:SetText("Role: " .. (p and p.ui.role or "all"))
    horizon:SetText("Phase: " .. (p and p.ui.horizon or "all"))
    local term = hasSearch and search:GetText():lower() or ""
    if not p then row("Character settings use an unsupported schema.") end
    if not pack then row("Research Pack missing or unsupported.") end
    if not briefingHome and pack and not compatible(pack) then
        row("Research build " .. pack.manifest.gameBuild .. " · Observed build " .. (snapshot and snapshot.gameBuild or "unknown"))
    end
    if tab=="Patch" and not selectedItem and not ns.feralResearch() then
        row("Patch findings here are Feral Druid simulations.")
        row("For this class: Simulation in the FCC desktop app, then Copy for the addon and Talents > Import a build.")
    elseif tab=="Patch" and not selectedItem then
        local candidate=pack and pack.mission007Candidate
        if not candidate then row("Mission 007 candidate is not installed.")
        else
            row("Mission 007 simulations · Build "..candidate.gameBuild)
            row("Simulation evidence with partial live log support. Regional rollout is unknown.")
            for _,finding in ipairs(candidate.findings) do row(finding) end
        end
    elseif selectedItem then
        local item = index[selectedItem]
        if not item then
            local name, link = itemInfo(selectedItem)
            row((name or "Item #" .. selectedItem) .. " · UNKNOWN", nil, selectedItem, selectedEntry and selectedEntry.link or link)
            explainPoints(row, p, link)
            row("Acquisition and research context unknown.")
        else
            row(item.name .. " (#" .. item.id .. ")", nil, item.id, selectedEntry and selectedEntry.link)
            row(item.keeper .. " · " .. itemStatus(item.id) .. " · " .. item.horizon)
            row(item.slot .. " · Required level " .. (item.reqLvl or "unknown") .. " · Binding " .. (item.binding or "unknown"))
            local _, itemLink = itemInfo(item.id)
            explainPoints(row, p, itemLink)
            local feral = ns.feralResearch()
            if feral then
                for _, role in ipairs({"cat", "bear"}) do
                    row(role:upper() .. " research · " .. (item.uses[role] or "No recorded use"))
                end
            end
            if item.effect then row("Synergy · " .. item.effect) end
            if item.finding and feral then
                local prefix = item.finding.role == "bear" and "Historical Bear · " or ""
                row(prefix .. item.finding.context .. " · " .. evidence(pack, item.finding.evidence))
            end
            local highlights = pack.mission007Candidate and pack.mission007Candidate.bearRelicHighlights
            if highlights and highlights[item.id] then row("Mission 007 candidate · " .. highlights[item.id]) end
            if #item.routes == 0 then row("Acquisition source unknown") end
            for _, r in ipairs(item.routes) do row(routeText(r)) end
            if item.price_real then row("Price · " .. item.price_real .. " Real") end
            if item.recipe then row("Recipe #" .. item.recipe .. " · Required skill " .. (item.skill_to_craft or "unknown")) end
            if item.recipeSource then row(item.recipeSource) end
            if item.skill_to_equip then row(item.skill_to_equip) end
            if item.reagents then
                local names = {}
                for name in pairs(item.reagents) do names[#names + 1] = name end
                table.sort(names)
                for _, name in ipairs(names) do row(name .. " × " .. item.reagents[name]) end
            end
            if item.setName then row("Set · " .. item.setName) end
            if item.unique or item.limitCategory then row("Unique or restricted. Check the native tooltip.") end
            local alternatives = {}
            for _, id in ipairs(item.alternatives) do alternatives[#alternatives + 1] = (index[id] and index[id].name or "Item #" .. id) end
            if #alternatives > 0 then row("Tested slot alternatives · " .. table.concat(alternatives, ", ")) end
            for _, rank in ipairs(feral and item.ranking or {}) do
                local role = rank.role == "bear" and "Historical Bear" or rank.role:upper()
                row(role .. " · " .. rank.context .. " · #" .. rank.rank .. " (" .. rank.metric .. ") · " .. evidence(pack, rank.evidence) .. " · enchant " .. rank.enchantID .. " · suffix " .. rank.suffixID)
            end
            for _, trial in ipairs(feral and item.relicTrials or {}) do
                row("Mission 006 · " .. trial.context .. " · " .. trial.apl .. " · " .. evidence(pack, trial.evidence))
            end
            row("Mission " .. item.mission .. " · " .. item.source)
        end
        if p then
            for _, choice in ipairs({"target", "owned", "ignored"}) do
                row("Mark: " .. statusNames[choice], function() p.items[selectedItem] = choice; refresh(); ns.updateTracker() end)
            end
            row("Clear personal status", function() p.items[selectedItem] = nil; refresh(); ns.updateTracker() end)
            local tags = ns.feralResearch() and {"Cat target","Bear target","Shared target","Future synergy","Profession material","Wishlist"}
                or {"Main spec target","Off spec target","Profession material","Wishlist"}
            for _, tag in ipairs(tags) do
                row((p.tags[selectedItem]==tag and "* " or "")..tag, function()
                    p.tags[selectedItem]=p.tags[selectedItem]~=tag and tag or nil
                    refresh()
                end)
            end
        end
    elseif tab=="Gear" or (tab=="Dungeons" and term~="") then
        if term == "" then
            local gear = snapshot and (snapshot.equipment or snapshot.lastKnownEquipment)
            if snapshot and not snapshot.equipment and gear then row("Previously observed equipment") end
            cursor = cursor + drawDoll(gear, activeWeights(p), width - 50, cursor, function(id, entry)
                selectedItem, selectedEntry = id, entry; scroll:SetVerticalScroll(0); refresh()
            end) + 6
            section("Research")
            local feral = ns.feralResearch()
            for _, key in ipairs(GEAR_SECTION_ORDER) do
                if feral or (key ~= "Research" and key ~= "Patch") then
                    row(GEAR_SECTIONS[key], function() ns.showSection(key) end)
                end
            end
            section("Research targets and alternatives")
        end
        local found = false
        for _, item in ipairs(pack and pack.items or {}) do
            if matches(item, p, term) then itemRow(item, item.keeper .. " · "); found = true end
        end
        if not found then row("No matching research items.") end
    elseif tab == "Overview" then
        cursor = cursor + drawBriefCard(width - 50, cursor) + 6
        if p and ns.simBuildStale(p.simBuild) then
            row("|cffff9933Simulated build may be out of date.|r Open Talents.", function() if ns.showSection then ns.showSection("Talents") end end)
        end
        if snapshot then
            local runs = ns.briefingDungeons and ns.briefingDungeons(snapshot, FCCDB and FCCDB.characters) or {}
            if #runs > 0 then section("Missing Legacy dungeons · suggested levels") end
            for i = 1, math.min(#runs, showAllRuns and #runs or 3) do
                local run, d = runs[i], runs[i].dungeon
                row(d.name.." · "..d.low.."-"..d.high.." · "..table.concat(run.names,", "), function()
                    ns.showSection("Legacy")
                    selectedLegacyChallenge = run.challengeId
                    refresh()
                end)
            end
            if #runs > 3 then
                row(showAllRuns and "Show fewer dungeons" or "Show all "..#runs.." dungeons", function()
                    showAllRuns = not showAllRuns
                    refresh()
                end)
            end
            for _, pSkill in ipairs(snapshot.professions or {}) do
                if pSkill.rank == pSkill.maxRank and pSkill.maxRank < 300 then
                    row(pSkill.name.." "..pSkill.rank.."/"..pSkill.maxRank.." · check trainer")
                end
            end
        end
        if p and p.simBuild then
            section("Talent plan")
            row(p.simBuild.context .. (p.simBuild.metric ~= "" and " · " .. p.simBuild.metric or ""), function() ns.showSection("Talents") end)
            local status, state = ns.talentPlanState(p.simBuild, snapshot and snapshot.talents)
            if status ~= "ok" or state.next or #state.plan.offPlan > 0 then
                row(ns.talentPlanSummary(status, state), function() ns.showSection("Talents") end)
            end
        end
        if pack and ns.feralResearch() then row("|cff8a93a0Research Pack " .. (pack.mission007Candidate and pack.mission007Candidate.packVersion or pack.manifest.version) .. "|r") end
        local shown=0
        for id, mark in pairs(p and p.items or {}) do
            if mark == "target" and shown<2 then
                itemRow(index[id] or {id=id, name="Item #"..id}, "Gear target · ")
                shown=shown+1
            end
        end
    elseif tab=="Targets" then
        row("Personal targets")
        local found = false
        for id, mark in pairs(p and p.items or {}) do
            if mark == "target" then itemRow(index[id] or {id=id, name="Item #" .. id}); found = true end
        end
        if not found then row("Choose a target in Gear or Dungeons.") end
        row("Toggle target tracker", function() if p then p.ui.tracker = not p.ui.tracker; ns.updateTracker() end end)
        row("Import Personal Plan", importPlan)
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
        if sim then
            row("Talent plan · " .. sim.context .. (sim.metric ~= "" and " · " .. sim.metric or ""))
            local stale = ns.simBuildStale(sim)
            if stale and sim.metric ~= "" then
                row("|cffff9933Recommendation may be out of date.|r " .. stale)
                row("Run the simulation again in the FCC app, then Import a new build below.", ns.importSimBuild)
            end
            row("|cffffd100" .. ns.talentPlanSummary(status, state) .. "|r")
        else
            row("No talent plan yet. In the FCC app open Talents and pick a build; it comes here by itself after Sync.")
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
            cursor = cursor + drawTalentBoard(view, width - 50, cursor, function(k) talentTreeIndex = k; refresh() end) + 4
            row("|cff8a93a0" .. (view.planned and #state.plan.offPlan > 0 and "Numbers are the plan's ranks; \"now\" is what you have. Red frame: more points than the plan, respec first."
                or view.planned and "Numbers are the plan's ranks; \"now\" is what you have. Gold frame: pick this next. The game's talent window shows the same frame."
                or "Your talents now. Hover a talent for its tooltip.") .. "|r")
        elseif not rowsSeen then
            row("Talents not observed yet · " .. (snapshot and snapshot.talentStatus or "no snapshot"))
        end
        if status == "ok" then
            local groups = ns.talentPlanGroups(state.trees, state.plan)
            if #groups > 0 then section("Pick order from your talents now") end
            for k, g in ipairs(groups) do
                if k > 12 then row("... " .. (#groups - 12) .. " more steps"); break end
                local points = g.firstPoint == g.lastPoint and "Point " .. g.firstPoint or "Points " .. g.firstPoint .. "-" .. g.lastPoint
                row(points .. " (level " .. (g.firstPoint + 9) .. ")  ·  " .. g.name .. " " .. g.from .. " > " .. g.to .. "/" .. g.max)
            end
        end
        if sim then
            if #(sim.thresholds or {}) > 0 then
                section("Start thresholds for the rotation")
                for _, th in ipairs(sim.thresholds) do row(th.name .. " · " .. th.value) end
            end
            if sim.simulatedOn or sim.engine then
                row("|cff8a93a0Simulated " .. (sim.simulatedOn or "") .. (sim.engine and " · wowsimcli " .. sim.engine or "") .. "|r")
            end
            row("Import a new build", ns.importSimBuild)
            row("Remove the talent plan", function() p.simBuild = nil; p.appPlanRemovedAt = type(time) == "function" and time() or nil; refresh(); if ns.updateTalentHighlight then ns.updateTalentHighlight() end end)
        else
            row("Import a build from the FCC app", ns.importSimBuild)
        end
    elseif tab == "Dungeons" then
        for _, dungeon in ipairs(pack and pack.dungeons or {}) do
            if not selectedDungeon then
                row(dungeon.name, function() selectedDungeon = dungeon.name; refresh() end)
            elseif dungeon.name == selectedDungeon then
                row(dungeon.name .. " · researched targets")
                for _, id in ipairs(dungeon.items) do
                    local item = index[id]
                    if matches(item, p, "") then
                        itemRow(item, item.keeper .. " · ")
                        for _, r in ipairs(item.routes) do if r.zone == dungeon.name then row(routeText(r)) end end
                    end
                end
            end
        end
    elseif tab == "Legacy" then
        local native = ns.accountLegacy and ns.accountLegacy(snapshot, FCCDB and FCCDB.characters) or (snapshot and snapshot.legacy)
        local function mark(done)
            if done==true then return "[Complete] " end
            if done==false then return "[Missing] " end
            return "[Not observed] "
        end
        local function safeLabel(text)
            return (tostring(text):gsub("|","||"))
        end
        if not native or not native.challenges or #native.challenges == 0 then
            row("Legacy challenge progress not observed. Check Y > Legacy Challenges, then /fcc legacy to refresh.")
        else
            local imported=native.challengeCapturedAt or native.capturedAt
            local stamp=type(imported)=="number" and type(date)=="function" and date("%m-%d %H:%M",imported)
            row("|cff99a3b3Account challenges · "..(stamp or "capture time unavailable").."|r")
            local points=ns.legacyPointSummary and ns.legacyPointSummary(native)
            if points then row(points) end
            if selectedLegacyChallenge then
                for _,challenge in ipairs(native.challenges) do
                    if challenge.id==selectedLegacyChallenge then
                        local done,total=ns.legacyProgress(challenge)
                        row(mark(challenge.complete)..safeLabel(challenge.name).." · "..done.."/"..total.." · +"..challenge.points.." Legacy")
                        -- Missing criteria first, then unknown, then complete; dungeons show their planning band.
                        local ordered={}
                        for _,criterion in ipairs(challenge.criteria or {}) do ordered[#ordered+1]=criterion end
                        local function weight(c) return challenge.complete==true and 2 or c.complete==false and 0 or c.complete==true and 2 or 1 end
                        table.sort(ordered,function(a,b)
                            if weight(a)~=weight(b) then return weight(a)<weight(b) end
                            return a.index<b.index
                        end)
                        for _,criterion in ipairs(ordered) do
                            local text=mark(challenge.complete==true or criterion.complete)..safeLabel(criterion.name or ("Criterion "..criterion.index))
                            local dungeon=challenge.complete~=true and criterion.complete==false and ns.legacyDungeonFor(criterion)
                            if dungeon then
                                text=text.." · level "..dungeon.low.."-"..dungeon.high
                                local level=snapshot.level
                                if type(level)=="number" and level>=dungeon.low and level<=dungeon.high then text=text.." · |cff8dd3baIn range now|r" end
                            end
                            row(text)
                        end
                        break
                    end
                end
            else
                local function openChallenge(id)
                    selectedLegacyChallenge = id
                    scroll:SetVerticalScroll(0)
                    refresh()
                end
                local function changePage(delta)
                    legacyPage = legacyPage + delta
                    scroll:SetVerticalScroll(0)
                    refresh()
                end
                local missing, complete = 0, 0
                local matched = {}
                for _,challenge in ipairs(native.challenges) do
                    local match=term=="" or (challenge.name.." "..(challenge.category or "")):lower():find(term,1,true)
                    for _,criterion in ipairs(challenge.criteria or {}) do
                        match=match or (criterion.name or ""):lower():find(term,1,true)
                    end
                    if match then
                        matched[#matched+1]=challenge
                        if challenge.complete == false then missing = missing + 1
                        elseif challenge.complete == true then complete = complete + 1 end
                    end
                end
                -- Unfinished first, closest to done first; Novice Spelunker stays on top while unfinished.
                local function share(challenge)
                    local done,total=ns.legacyProgress(challenge)
                    return total>0 and done/total or 0
                end
                table.sort(matched,function(a,b)
                    local function order(challenge)
                        if challenge.complete~=true and (challenge.id==62031 or challenge.id==64016) then return 0 end
                        return challenge.complete==false and 1 or challenge.complete==true and 3 or 2
                    end
                    if order(a)~=order(b) then return order(a)<order(b) end
                    if share(a)~=share(b) then return share(a)>share(b) end
                    return a.name<b.name
                end)
                local pages = math.ceil(#matched / LEGACY_PAGE_SIZE)
                legacyPage = math.max(1, math.min(legacyPage, pages))
                if term == "" and legacyPage == 1 then
                    local candidates = ns.legacyDungeonSuggestions and ns.legacyDungeonSuggestions(snapshot, native) or {}
                    if #candidates == 0 then
                        row("No confirmed missing, level-appropriate criterion in the current planning catalog.")
                    else
                        section("In range · level " .. snapshot.level .. " · select a dungeon for criteria")
                    end
                    for _, dungeon in ipairs(candidates) do
                        row(safeLabel(dungeon.name) .. " · suggested level " .. dungeon.low .. "-" .. dungeon.high ..
                            " · missing from " .. safeLabel(dungeon.challenge), function() openChallenge(dungeon.challengeId) end)
                    end
                end
                if #matched == 0 then
                    row("No matches. Search by challenge, category or dungeon.")
                else
                    local page = pages > 1 and (" · Page " .. legacyPage .. "/" .. pages) or ""
                    section(missing .. " missing · " .. (#matched - missing - complete) .. " not observed · " .. complete .. " complete" .. page)
                    if legacyPage > 1 then row("Previous page", function() changePage(-1) end) end
                    local first = (legacyPage - 1) * LEGACY_PAGE_SIZE + 1
                    for i = first, math.min(#matched, legacyPage * LEGACY_PAGE_SIZE) do
                        local challenge = matched[i]
                        local done, total = ns.legacyProgress(challenge)
                        local count = total > 0 and (" · " .. done .. "/" .. total) or ""
                        row(mark(challenge.complete) .. safeLabel(challenge.name) .. count .. " · +" .. challenge.points .. " Legacy",
                            function() openChallenge(challenge.id) end)
                    end
                    if legacyPage < pages then row("Next page", function() changePage(1) end) end
                end
            end
        end
    elseif tab == "Crafting" then
        local professions = snapshot and (snapshot.professions or snapshot.lastKnownProfessions)
        section("Your skills")
        if not professions or #professions == 0 then row("Skills not observed yet. Check your professions in game.") end
        for _, profession in ipairs(professions or {}) do
            local rank, cap = profession.rank, profession.maxRank
            local hint = snapshot.professions and "" or " · last known"
            if snapshot.professions and type(cap) == "number" and cap > 0 and rank == cap then
                hint = cap < 300 and "  ·  |cff8dd3baCheck trainer|r" or "  ·  Maxed"
            end
            row(profession.name .. " · " .. rank .. "/" .. cap .. hint)
        end
        for _, plan in ipairs(professionPlan) do
            if snapshot and plan[1] == snapshot.classFile then
                section("Personal plan")
                row(planText(plan))
            end
        end
        local names = {}
        for key, c in pairs(type(FCCDB) == "table" and type(FCCDB.characters) == "table" and FCCDB.characters or {}) do
            if type(c) == "table" and type(c.name) == "string" then names[#names + 1] = key end
        end
        section("Account professions · " .. #names .. " saved")
        if #names > 3 then
            row(showRoster and "Hide characters" or "Show all characters", function()
                showRoster = not showRoster
                refresh()
            end)
        end
        if #names <= 3 or showRoster then
            table.sort(names, function(a, b) return (FCCDB.characters[a].level or 0) > (FCCDB.characters[b].level or 0) end)
            for _, key in ipairs(names) do
                local c = FCCDB.characters[key]
                local list = {}
                for _, prof in ipairs(c.professions or c.lastKnownProfessions or {}) do
                    if type(prof) == "table" and prof.name then list[#list + 1] = prof.name .. " " .. (prof.rank or "?") .. "/" .. (prof.maxRank or "?") end
                end
                local suffix = not c.professions and #list > 0 and " · last known" or ""
                row(c.name .. " · " .. (c.className or c.classFile or "?") .. " " .. (c.level or "?") .. " · " .. (#list > 0 and table.concat(list, ", ") or "no professions seen yet") .. suffix)
            end
        end
        if #names == 0 then row("Log in on each character once; the addon records its professions.") end
        if not ns.feralResearch() then
            row("Idol of the Dream (Druid Leatherworking) is tracked on the Druid.")
        end
        if ns.feralResearch() then section("Idol of the Dream · Crafting readiness") end
        if p and ns.feralResearch() then
            local checks = {
                {"Hunterin Skinning varmistettu", "Hunter Skinning verified"},
                {"Leatherworking-varasto riittää", "Leatherworking materials stocked"},
                -- Saved key keeps its original en dash (written as bytes) so earlier ticks still match.
                {"Enchanting 1\226\128\147300 -kustannus arvioitu", "Enchanting 1-300 cost estimated"},
                {"Resepti, maine ja sitoutuminen varmistettu", "Recipe, reputation and binding verified"},
            }
            for _, check in ipairs(checks) do
                local key, label = check[1], check[2]
                row((p.readiness[key] and "[x] " or "[ ] ") .. label, function() p.readiness[key] = not p.readiness[key]; refresh() end)
            end
        end
        local dream = ns.feralResearch() and index[220606]
        if dream then
            itemRow(dream)
            local names = {}
            for name in pairs(dream.reagents or {}) do names[#names + 1] = name end
            table.sort(names)
            for _, name in ipairs(names) do
                row(name .. " · " .. (p and p.materials[name] or "?") .. "/" .. dream.reagents[name], p and function(self)
                    if not materialInput then
                        materialInput = CreateFrame("EditBox", nil, content, "InputBoxTemplate")
                        materialInput:SetSize(80, 24)
                        materialInput:SetAutoFocus(false)
                        materialInput:SetMaxLetters(7)
                        materialInput:SetScript("OnEscapePressed", function(box) box:Hide() end)
                    end
                    materialInput:ClearAllPoints()
                    materialInput:SetPoint("RIGHT", self, "RIGHT", -8, 0)
                    materialInput:SetText(tostring(p.materials[name] or ""))
                    materialInput:SetScript("OnEnterPressed", function(box)
                        local text = box:GetText()
                        if text == "" then p.materials[name] = nil
                        elseif text:match("^%d+$") then p.materials[name] = tonumber(text) end
                        box:Hide(); refresh()
                    end)
                    materialInput:Show(); materialInput:SetFocus(); materialInput:HighlightText()
                end or nil)
            end
        end
        section("Alliance profession plan")
        row("Planned coverage " .. #professionNames .. "/9 · " .. table.concat(coverageLabels, " · "))
        row(showAlliancePlan and "Hide alliance plan" or "Show alliance plan", function()
            showAlliancePlan = not showAlliancePlan
            refresh()
        end)
        if showAlliancePlan then
            for _, plan in ipairs(professionPlan) do row(planText(plan)) end
            row("Rogue alternative: Leatherworking ×2 and Skinning ×1. Total coverage stays the same.")
            row("Leather · Hunter supplies Druid. Rogue can supplement gathering.")
            row("Ore and stone · Hunter and Warrior supply Mage and Paladin Engineering, and Warrior and Paladin Blacksmithing.")
            row("Herbs · Shaman, Rogue and Priest supply Shaman Alchemy.")
            row("Cloth · all character drops to Mage, Priest and Warlock.")
            row("Enchanting · Druid and Warlock. Send tradeable Dream reagents to Druid.")
        end
    elseif pack and not ns.feralResearch() then
        row("Research findings are Feral Druid simulations, so none apply to this character.")
        row("For this class: Simulation in the FCC desktop app gives stat weights and a talent plan. Copy for the addon, then Talents > Import a build: Gear shows points and Talents the next pick.")
        if activeWeights(p) then row("Stat weights in use · " .. (p.simWeights.context or "simulation"), function() ns.showSection("Gear") end) end
    elseif pack then
        row("Level 60 results apply to the simulated build, gear, APL and encounter.")
        if pack.mission007Candidate and p and p.ui.role=="bear" then
            row("Read the Mission 007 Bear simulation findings", function() ns.showSection("Patch") end)
        end
        for _, finding in ipairs(pack.findings) do
            if not finding.role or not p or not p.ui.role or finding.role == p.ui.role then
                row("Mission " .. finding.mission .. " · " .. evidence(pack, finding.evidence) .. " · " .. finding.text)
            end
        end
        for _, item in ipairs(pack.items) do if item.finding and matches(item, p, "") then itemRow(item, item.finding.context .. " · ") end end
    end
    content:SetHeight(math.max(cursor + 6, 1))
end

function ns.updateTracker()
    if not tracker then return end
    local p = personal()
    if not p or p.ui.tracker~=true or (p.ui.hideTrackerInCombat~=false and InCombatLockdown and InCombatLockdown()) then
        tracker:Hide()
        return
    end
    local names={}
    local title="FCC · Targets"
    for id,mark in pairs(p.items) do
        if mark=="target" then names[#names+1]=itemIndex[id] and itemIndex[id].name or "Item #"..id end
    end
    table.sort(names)
    tracker.text:SetText(p.ui.trackerCollapsed and title or title.."\n"..(#names>0 and table.concat(names,"\n",1,math.min(3,#names)) or "No gear targets"))
    tracker:SetHeight(p.ui.trackerCollapsed and 24 or 100)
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
    if window and window:IsShown() then refresh() end
end

local function highlightButton(b)
    b:SetHighlightTexture(WHITE)
    local hl = b.GetHighlightTexture and b:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(THEME.gold[1], THEME.gold[2], THEME.gold[3], 0.14) end
end

local function button(parent, label, width, point, relative, relativePoint, x, y, callback)
    local b = CreateFrame("Button", nil, parent, "BackdropTemplate")
    b:SetSize(width, 24)
    b:SetPoint(point, relative, relativePoint, x, y)
    flat(b, {0.1, 0.13, 0.19, 1}, {0.26, 0.28, 0.33, 1})
    b.label = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.label:SetPoint("CENTER", 0, 0)
    b.label:SetText(label)
    b.SetText = function(self, text) self.label:SetText(text) end
    b:SetScript("OnClick", callback)
    highlightButton(b)
    return b
end

-- Flat tab: text with a gold underline when active.
local function tabButton(parent, label, width, x, callback)
    local b = CreateFrame("Button", nil, parent)
    b:SetSize(width, 26)
    b:SetPoint("TOPLEFT", parent, "TOPLEFT", x, -36)
    b.label = b:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    b.label:SetPoint("CENTER", 0, 1)
    b.label:SetText(label)
    b.line = b:CreateTexture(nil, "ARTWORK")
    b.line:SetPoint("BOTTOMLEFT", 6, 0); b.line:SetPoint("BOTTOMRIGHT", -6, 0); b.line:SetHeight(2)
    b.line:SetColorTexture(THEME.gold[1], THEME.gold[2], THEME.gold[3], 1)
    b.fill = b:CreateTexture(nil, "BACKGROUND")
    b.fill:SetAllPoints(b)
    b.fill:SetColorTexture(THEME.gold[1], THEME.gold[2], THEME.gold[3], 0.12)
    b.SetActive = function(self, on)
        self.fill:SetShown(on)
        self.line:SetShown(on)
        if on then self.label:SetTextColor(1, 0.86, 0.5) else self.label:SetTextColor(0.62, 0.66, 0.72) end
    end
    b:SetScript("OnClick", callback)
    highlightButton(b)
    return b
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
    flat(window, THEME.bg, THEME.edge)
    local titleBar = window:CreateTexture(nil, "BACKGROUND", nil, 1)
    titleBar:SetPoint("TOPLEFT", 1, -1); titleBar:SetPoint("TOPRIGHT", -1, -1); titleBar:SetHeight(34)
    titleBar:SetColorTexture(0.07, 0.09, 0.14, 1)
    local tabRule = window:CreateTexture(nil, "BORDER")
    tabRule:SetPoint("TOPLEFT", 8, -62); tabRule:SetPoint("TOPRIGHT", -8, -62); tabRule:SetHeight(1)
    tabRule:SetColorTexture(1, 1, 1, 0.08)
    local ui = p and p.ui or {}
    local savedScale = type(ui.scale) == "number" and ui.scale or 1
    window:SetScale(math.max(0.65, math.min(1.3, savedScale)))
    local x, y = tonumber(ui.x) or 0, tonumber(ui.y) or 0
    window:SetPoint("CENTER", UIParent, "CENTER", x, y)
    local drag = CreateFrame("Frame", nil, window)
    drag:SetPoint("TOPLEFT", 5, -4); drag:SetPoint("TOPRIGHT", window, "TOPRIGHT", -160, -4); drag:SetHeight(34)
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
        if p then ui.x, ui.y = x, y end
    end)
    heading = drag:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    heading:SetPoint("LEFT", 10, 0)
    close = button(window, "×", 26, "TOPRIGHT", window, "TOPRIGHT", -6, -5, function() window:Hide() end)
    close:SetScript("OnClick", function() window:Hide() end)
    local function changeScale(delta)
        local nextScale = math.max(0.65, math.min(1.3, window:GetScale() + delta))
        window:SetScale(nextScale)
        if p then ui.scale = nextScale end
    end
    scaleUp = button(window, "+", 26, "RIGHT", close, "LEFT", -4, 0, function() changeScale(0.1) end)
    scaleDown = button(window, "-", 26, "RIGHT", scaleUp, "LEFT", -4, 0, function() changeScale(-0.1) end)
    local sync = button(window, "Sync", 60, "RIGHT", scaleDown, "LEFT", -4, 0, function()
        if ns.syncNow then ns.syncNow() end
    end)
    flat(sync, {0.24, 0.18, 0.08, 1}, THEME.gold)
    sync.label:SetTextColor(THEME.gold[1], THEME.gold[2], THEME.gold[3])
    sync:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
        GameTooltip:SetText("Sync to apps", 1, 0.82, 0)
        local _, auto, text = 0, true, "Sync reloads the UI to save game data."
        if ns.syncStatus then _, auto, text = ns.syncStatus() end
        GameTooltip:AddLine(text, 0.85, 0.85, 0.85, true)
        GameTooltip:AddLine("Click to save now; the UI reloads.", 0.85, 0.85, 0.85, true)
        GameTooltip:AddLine(auto and "Auto-sync: on when AFK in a rest area." or "Auto-sync: off (/fcc autosync on).", 0.6, 0.6, 0.6, true)
        GameTooltip:Show()
    end)
    sync:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
    tip(scaleUp, "Larger window", "Your size is remembered.")
    tip(scaleDown, "Smaller window", "Your size is remembered.")
    local tabHelp = {Overview="Your character at a glance and what to do next.", Gear="Your equipment, researched upgrades, dungeon targets and research.",
        Talents="Your talents and the plan from the FCC app, with the next pick.",
        Legacy="Legacy challenges and dungeons still missing for this character.", Crafting="Professions on this character and across your characters."}
    -- Widths follow the labels so all five tabs fit on one row with room for Back.
    local tabWidths = {Overview=74, Gear=58, Talents=70, Legacy=66, Crafting=94}
    local tabX = 8
    for _, section in ipairs(TABS) do
        local label = TAB_LABELS[section] or section
        local x = tabX
        tabX = tabX + tabWidths[section] + 2
        tabButtons[section] = tabButton(window, label, tabWidths[section], x, function()
            ns.showSection(section)
        end)
        tip(tabButtons[section], label, tabHelp[section])
    end
    search = CreateFrame("EditBox", nil, window, "InputBoxTemplate")
    search:SetAutoFocus(false); search:SetMaxLetters(72); search:SetSize(150, 26)
    search:SetPoint("TOPLEFT", 64, -70)
    searchLabel = window:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    searchLabel:SetPoint("RIGHT", search, "LEFT", -7, 0); searchLabel:SetText("Search")
    search:SetScript("OnTextChanged", function()
        selectedItem, selectedEntry, selectedLegacyChallenge = nil, nil, nil
        legacyPage = 1
        scroll:SetVerticalScroll(0)
        refresh()
    end)
    search:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    filter = button(window, "Role", 100, "LEFT", search, "RIGHT", 7, 0, function()
        if not p then return end
        ui.role = ({cat="bear", bear=false})[ui.role or ""]
        if ui.role == nil then ui.role = "cat" end
        refresh()
    end)
    horizon = button(window, "Phase", 118, "LEFT", filter, "RIGHT", 3, 0, function()
        if not p then return end
        ui.horizon = ({leveling="pre-raid", ["pre-raid"]="raid", raid=false})[ui.horizon or ""]
        if ui.horizon == nil then ui.horizon = "leveling" end
        refresh()
    end)
    back = button(window, "Back", 64, "TOPRIGHT", window, "TOPRIGHT", -13, -39, function()
        if selectedItem then selectedItem, selectedEntry = nil, nil
        elseif selectedDungeon or selectedLegacyChallenge then selectedDungeon,selectedLegacyChallenge = nil,nil
        elseif GEAR_SECTIONS[tab] then ns.showSection("Gear"); return end
        scroll:SetVerticalScroll(0); refresh()
    end)
    tip(filter, "Role filter", "Click to switch: all roles, Cat, Bear.")
    tip(horizon, "Phase filter", "Click to switch: all phases, leveling, pre-raid, raid.")
    tip(back, "Back", "Return to the previous list.")
    tip(drag, "Forever Command Center", "Drag the title bar to move the window. Esc closes it.")
    scroll = CreateFrame("ScrollFrame", nil, window, "UIPanelScrollFrameTemplate")
    scroll:SetPoint("TOPLEFT", 12, -105); scroll:SetPoint("BOTTOMRIGHT", -31, 12)
    content = CreateFrame("Frame", nil, scroll)
    content:SetSize(width - 46, 1); scroll:SetScrollChild(content)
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
    legacyPage = 1
    tab,selectedItem,selectedEntry,selectedDungeon,selectedLegacyChallenge=section,nil,nil,nil,nil
    if section=="Dungeons" and type(GetInstanceInfo)=="function" then
        local ok,name,instanceType=pcall(GetInstanceInfo)
        name=safe(name);instanceType=safe(instanceType)
        local pack=research()
        if ok and type(name)=="string" and instanceType=="party" and pack then
            for _, dungeon in ipairs(pack.dungeons) do if dungeon.name==name then selectedDungeon=name;break end end
        end
    end
    window:Show()
    search:SetText("")
    scroll:SetVerticalScroll(0)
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
        minimap:SetSize(27, 27); minimap:SetPoint("BOTTOMLEFT", Minimap, "BOTTOMLEFT", 7, 5)
        minimap:SetNormalTexture(ns.classIcon(currentClass()))
        minimap:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
        minimap:SetScript("OnClick", ns.toggle)
        tip(minimap, "Forever Command Center", "Click to open or close. /fcc help lists every command.")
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
    tracker:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8"}); tracker:SetBackdropColor(0.06, 0.08, 0.07, 0.82)
    tracker.text = tracker:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    tracker.text:SetPoint("TOPLEFT", 8, -8); tracker.text:SetPoint("RIGHT", -8, 0); tracker.text:SetJustifyH("LEFT")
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
        local weights=activeWeights(p)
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
            tooltip:AddLine(string.format("FCC · %.1f points", points)..(p.simWeights.context and " · "..p.simWeights.context or ""),0.84,0.67,0.35,true)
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
