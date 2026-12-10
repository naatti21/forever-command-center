local _, ns = ...
local window, content, tracker, minimap, search, searchLabel, heading, scroll, filter, horizon, scaleDown, scaleUp, back, close, goals
local tab, selectedItem, selectedDungeon = "Overview", nil, nil
local selectedLegacyChallenge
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

-- FCCSIM1;ctx=...;m=DPS 491.6;t=<talents>;r=spell:rank:Name,...;th=Name=Value,...;e=<engine>;d=<YYYY-MM-DD>
-- Produced by the desktop Simulation page. Parsed strictly; nothing is executed.
function ns.parseSimBuild(text)
    if type(text) ~= "string" or #text > 4096 or text:sub(1, 8) ~= "FCCSIM1;" then return end
    local fields = {}
    for part in (text:sub(9) .. ";"):gmatch("(.-);") do
        local key, value = part:match("^(%a+)=(.*)$")
        if not key or fields[key] then return end
        fields[key] = value
    end
    local talents = fields.t
    if not talents or not talents:match("^[0-5]*%-[0-5]*%-[0-5]*$") or #talents > 80 then return end
    local build = {talents=talents, context=(fields.ctx or ""):sub(1, 80), metric=(fields.m or ""):sub(1, 40), ranks={}, thresholds={}}
    if fields.e and fields.e:match("^[%w%.%-]+$") and #fields.e <= 40 then build.engine = fields.e end
    if fields.d and fields.d:match("^%d%d%d%d%-%d%d%-%d%d$") then build.simulatedOn = fields.d end
    for entry in ((fields.r or "") .. ","):gmatch("(.-),") do
        if entry ~= "" then
            local spell, rank, name = entry:match("^(%d+):([1-5]):([%a %'%-]+)$")
            if not spell or #build.ranks >= 60 then return end
            build.ranks[#build.ranks + 1] = {spellID=tonumber(spell), rank=tonumber(rank), name=name}
        end
    end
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
    if type(build) ~= "table" then return end
    local current = ns.gameBuild()
    if build.gameBuild and current and build.gameBuild ~= current then
        return "The game updated since this build was simulated (" .. build.gameBuild .. " → " .. current .. ")."
    end
    now = now or (type(time) == "function" and time())
    if now and build.importedAt and now - build.importedAt > 14 * 86400 then
        return "This build was simulated " .. math.floor((now - build.importedAt) / 86400) .. " days ago."
    end
end

function ns.importSimBuild()
    if not StaticPopupDialogs or not StaticPopup_Show or not personal() then return end
    StaticPopupDialogs.FCC_SIM_BUILD = {
        text="Paste the build from the FCC app (Simulation → Send to the addon).",
        button1="Import", button2="Cancel", hasEditBox=true, maxLetters=4096, timeout=0, hideOnEscape=true,
        OnAccept=function(dialog)
            local edit = dialog.EditBox or dialog.editBox
            local build = edit and ns.parseSimBuild(edit:GetText())
            local p = personal()
            if not build or not p then print("FCC: That is not a simulated build from the FCC app."); return end
            build.importedAt = type(time) == "function" and time() or nil
            build.gameBuild = ns.gameBuild()
            p.simBuild = build
            print("FCC: Simulated build saved. Open More → Talents to compare it with your talents.")
            if ns.showSection then ns.showSection("Talents") end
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
    local role = p and p.ui.role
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

local function refresh()
    if not window or not window:IsShown() then return end
    for _, c in ipairs(controls) do c:Hide() end
    if materialInput then materialInput:Hide() end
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
            button:SetHighlightTexture("Interface\\QuestFrame\\UI-QuestTitleHighlight")
            controls[used] = button
        end
        button:ClearAllPoints()
        button:SetPoint("TOPLEFT", content, "TOPLEFT", 2, -cursor)
        button:SetPoint("RIGHT", content, "RIGHT", -4, 0)
        button.text:ClearAllPoints()
        button.text:SetPoint("TOPLEFT", itemID and 35 or 7, -5)
        button.text:SetPoint("RIGHT", button, "RIGHT", -8, 0)
        button.text:SetTextColor(callback and 0.78 or 0.92, callback and 0.84 or 0.92, callback and 0.56 or 0.9)
        button.text:SetText(text)
        local height = math.max(25, button.text:GetStringHeight() + 10)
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
        cursor = cursor + height
    end

    local function itemRow(item, prefix, link)
        row((prefix or "") .. item.name .. "  ·  " .. itemStatus(item.id), function()
            selectedItem = item.id
            scroll:SetVerticalScroll(0)
            refresh()
        end, item.id, link)
    end

    local detail=selectedItem ~= nil or selectedDungeon ~= nil or selectedLegacyChallenge ~= nil
    local compact=tab=="Overview" or tab=="More"
    local width=math.min(compact and 410 or 680, UIParent:GetWidth()-36)
    local height=math.min(compact and 308 or 512, UIParent:GetHeight()-36)
    window:SetSize(width,height)
    content:SetSize(width-46,1)
    local hasSearch=not detail and (tab=="Gear" or tab=="Dungeons" or tab=="Legacy")
    local hasFilters=not selectedItem and (tab=="Gear" or tab=="Dungeons" or tab=="Research")
    search:SetShown(hasSearch)
    searchLabel:SetShown(hasSearch)
    filter:SetShown(hasFilters)
    horizon:SetShown(hasFilters and hasSearch)
    if not hasSearch then search:ClearFocus() end
    scroll:ClearAllPoints()
    scroll:SetPoint("TOPLEFT",12,(hasSearch or hasFilters) and -103 or -73)
    scroll:SetPoint("BOTTOMRIGHT",-31,12)
    for name, b in pairs(tabButtons) do
        local active = name == tab or (name == "More" and tab ~= "Overview" and tab ~= "Gear" and tab ~= "Legacy")
        if active and not selectedItem then b:LockHighlight() else b:UnlockHighlight() end
    end
    heading:SetText(selectedItem and "Acquisition" or tab=="Overview" and "Character Briefing" or tab)
    back:SetShown(detail)
    filter:SetText("Role: " .. (p and p.ui.role or "all"))
    horizon:SetText("Phase: " .. (p and p.ui.horizon or "all"))
    local term = hasSearch and search:GetText():lower() or ""
    if not p then row("Character settings use an unsupported schema.") end
    if not pack then row("Research Pack missing or unsupported.") end
    if not compact and pack and not compatible(pack) then
        row("Research build " .. pack.manifest.gameBuild .. " · Observed build " .. (snapshot and snapshot.gameBuild or "unknown"))
    end
    if tab=="More" then
        for _, section in ipairs({"Talents", "Dungeons", "Crafting", "Targets", "Research", "Patch"}) do
            row(section, function() ns.showSection(section) end)
        end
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
            row((name or "Item #" .. selectedItem) .. " · UNKNOWN", nil, selectedItem, link)
            row("Acquisition and research context unknown.")
        else
            row(item.name .. " (#" .. item.id .. ")", nil, item.id)
            row(item.keeper .. " · " .. itemStatus(item.id) .. " · " .. item.horizon)
            row(item.slot .. " · Required level " .. (item.reqLvl or "unknown") .. " · Binding " .. (item.binding or "unknown"))
            for _, role in ipairs({"cat", "bear"}) do row(role:upper() .. " · " .. (item.uses[role] or "Unknown")) end
            if item.effect then row("Synergy · " .. item.effect) end
            if item.finding then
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
            for _, rank in ipairs(item.ranking) do
                local role = rank.role == "bear" and "Historical Bear" or rank.role:upper()
                row(role .. " · " .. rank.context .. " · #" .. rank.rank .. " (" .. rank.metric .. ") · " .. evidence(pack, rank.evidence) .. " · enchant " .. rank.enchantID .. " · suffix " .. rank.suffixID)
            end
            for _, trial in ipairs(item.relicTrials or {}) do
                row("Mission 006 · " .. trial.context .. " · " .. trial.apl .. " · " .. evidence(pack, trial.evidence))
            end
            row("Mission " .. item.mission .. " · " .. item.source)
        end
        if p then
            for _, choice in ipairs({"target", "owned", "ignored"}) do
                row("Mark: " .. statusNames[choice], function() p.items[selectedItem] = choice; refresh(); ns.updateTracker() end)
            end
            row("Clear personal status", function() p.items[selectedItem] = nil; refresh(); ns.updateTracker() end)
            for _, tag in ipairs({"Cat target","Bear target","Shared target","Future synergy","Profession material","Wishlist"}) do
                row((p.tags[selectedItem]==tag and "✓ " or "")..tag, function()
                    p.tags[selectedItem]=p.tags[selectedItem]~=tag and tag or nil
                    refresh()
                end)
            end
        end
    elseif tab=="Gear" or (tab=="Dungeons" and term~="") then
        if term == "" then
            local gear = snapshot and (snapshot.equipment or snapshot.lastKnownEquipment)
            row(snapshot and not snapshot.equipment and gear and "Previously observed equipment" or "Observed equipment")
            for _, e in ipairs(gear or {}) do
                local name = e.link and e.link:match("|h%[(.-)%]|h") or itemInfo(e.itemID)
                local item = index[e.itemID] or {id=e.itemID, name=name or "Item #" .. e.itemID}
                local variants = (e.enchantID and " · Enchant " .. e.enchantID or "") .. (e.suffixID and " · Suffix " .. e.suffixID or "")
                itemRow(item, (slotNames[e.slot] or "Slot") .. variants .. " · ", e.link)
            end
            if not gear then row("Equipment is unknown") end
            row("Research targets and alternatives")
        end
        local found = false
        for _, item in ipairs(pack and pack.items or {}) do
            if matches(item, p, term) then itemRow(item, item.keeper .. " · "); found = true end
        end
        if not found then row("No matching research items.") end
    elseif tab == "Overview" then
        row(snapshot and snapshot.name .. " · Level " .. snapshot.level .. (snapshot.className and " · " .. snapshot.className or "") or "Character observation unknown")
        if p and ns.simBuildStale(p.simBuild) then
            row("|cffff9933Simulated build may be out of date.|r Open More → Talents.", function() if ns.showSection then ns.showSection("Talents") end end)
        end
        if snapshot then
            if snapshot.xp and snapshot.xpMax and snapshot.xp < snapshot.xpMax then
                row("Observed XP "..snapshot.xp.." / "..snapshot.xpMax)
            end
            local suggested=ns.legacyDungeonSuggestions and ns.legacyDungeonSuggestions(snapshot) or {}
            if suggested[1] then
                local d=suggested[1]
                row(d.name.." · missing Legacy criterion · suggested level "..d.low.."–"..d.high..". Check entry separately.")
            end
            for _, pSkill in ipairs(snapshot.professions or {}) do
                if pSkill.rank == pSkill.maxRank and pSkill.maxRank < 300 then
                    row(pSkill.name.." "..pSkill.rank.."/"..pSkill.maxRank.." · check trainer")
                end
            end
        end
        if snapshot and snapshot.restedXP then row("Measured rested XP · "..snapshot.restedXP) end
        if pack then row("Research Pack " .. (pack.mission007Candidate and pack.mission007Candidate.packVersion or pack.manifest.version)) end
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
        if sim then
            local learned = {}
            for _, talent in ipairs(snapshot and snapshot.talents or {}) do
                learned[talent.spellID] = math.max(learned[talent.spellID] or 0, talent.rank)
            end
            row("Simulated build · " .. sim.context .. (sim.metric ~= "" and " · " .. sim.metric or ""))
            local stale = ns.simBuildStale(sim)
            if stale then
                row("|cffff9933Recommendation may be out of date.|r " .. stale)
                row("Run the simulation again in the FCC app, then /fcc sim.", ns.importSimBuild)
            elseif sim.simulatedOn or sim.engine then
                row("Simulated " .. (sim.simulatedOn or "") .. (sim.engine and " · wowsimcli " .. sim.engine or ""))
            end
            row(sim.talents)
            local missing = 0
            for _, t in ipairs(sim.ranks or {}) do
                local have = learned[t.spellID] or 0
                if have < t.rank then missing = missing + (t.rank - have) end
                local mark = have >= t.rank and "[✓] " or (have > 0 and "[" .. have .. "] " or "[ ] ")
                row(mark .. t.name .. " · " .. t.rank)
            end
            row(missing == 0 and "You have every point of this build." or missing .. " points still to place. [n] shows your current rank.")
            if #(sim.thresholds or {}) > 0 then
                row("Start thresholds for the rotation")
                for _, th in ipairs(sim.thresholds) do row(th.name .. " · " .. th.value) end
            end
            row("Import a new simulated build", ns.importSimBuild)
            row("Remove the simulated build", function() p.simBuild = nil; refresh() end)
        else
            row("Import a simulated build from the FCC app", ns.importSimBuild)
        end
        row("Observed learned talents")
        if not snapshot or not snapshot.talents then row("Unknown · " .. (snapshot and snapshot.talentStatus or "no snapshot")) end
        if snapshot and snapshot.talents and #snapshot.talents == 0 then row("The game API reported zero learned nodes.") end
        local current = {}
        for _, talent in ipairs(snapshot and snapshot.talents or {}) do
            row((talent.name or "Spell #" .. talent.spellID) .. " · " .. talent.rank)
            current[talent.spellID] = math.max(current[talent.spellID] or 0, talent.rank)
        end
        if pack and (not snapshot or snapshot.classFile == "DRUID") then
            local level = snapshot and snapshot.level or 0
            local key = level < 60 and "mixed" or (p and p.ui.role == "bear" and "bear-endgame" or "cat-endgame")
            row(level < 60 and "Feral hybrid leveling · one build" or "Level 60 · " .. key)
            if key=="bear-endgame" and pack.mission007Candidate then
                row("Mission 007 · Natural Reaction trades avoidance against encounter-dependent rage and threat.")
            end
            local latest = {}
            for _, step in ipairs(pack.talentPaths[key] or {}) do
                if step.character_level <= level then latest[step.talent_id] = step end
            end
            for _, step in ipairs(pack.talentPaths[key] or {}) do
                if latest[step.talent_id] == step or (step.character_level > level and step.character_level <= math.max(level + 4, 13)) then
                    local known = current[step.talent_id]
                    row("L" .. step.character_level .. " · " .. step.name .. " → " .. step.rank .. (known and " · observed " .. known or ""))
                end
            end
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
        local native = snapshot and snapshot.legacy
        local function mark(done)
            if done==true then return "[Complete] " end
            if done==false then return "[Missing] " end
            return "[Not observed] "
        end
        local function safeLabel(text)
            return (tostring(text):gsub("|","||"))
        end
        if not native or not native.challenges then
            row("Legacy challenge progress not observed. Check Y → Legacy Challenges, then /fcc legacy to refresh.")
        else
            local imported=native.challengeCapturedAt or native.capturedAt
            local stamp=type(date)=="function" and date("%m-%d %H:%M",imported)
            row("Account challenge import · "..(stamp or tostring(imported)))
            if native.pointBudget then row("Spendable budget cap for this character · "..native.pointBudget) end
            if selectedLegacyChallenge then
                for _,challenge in ipairs(native.challenges) do
                    if challenge.id==selectedLegacyChallenge then
                        row(mark(challenge.complete)..safeLabel(challenge.name).." · +"..challenge.points.." Legacy")
                        for _,criterion in ipairs(challenge.criteria or {}) do
                            row(mark(criterion.complete)..safeLabel(criterion.name or ("Criterion "..criterion.index)))
                        end
                        break
                    end
                end
            else
                if term=="" then
                    row("Dungeon suggestions for this character · level "..snapshot.level)
                    local candidates=ns.legacyDungeonSuggestions and ns.legacyDungeonSuggestions(snapshot) or {}
                    if #candidates==0 then row("No confirmed missing, level-appropriate criterion in the current planning catalog.") end
                    for _,dungeon in ipairs(candidates) do
                        row(safeLabel(dungeon.name).." · suggested level "..dungeon.low.."–"..dungeon.high..
                            " · missing from "..safeLabel(dungeon.challenge))
                    end
                    row("Select a challenge to inspect criteria. Search by challenge, category or dungeon.")
                end
                local matched = {}
                for _,challenge in ipairs(native.challenges) do
                    local match=term=="" or (challenge.name.." "..(challenge.category or "")):lower():find(term,1,true)
                    for _,criterion in ipairs(challenge.criteria or {}) do
                        match=match or (criterion.name or ""):lower():find(term,1,true)
                    end
                    if match then matched[#matched+1]=challenge end
                end
                table.sort(matched,function(a,b)
                    local function order(challenge)
                        if challenge.id==62031 or challenge.id==64016 then return 0 end
                        return challenge.complete==false and 1 or challenge.complete==true and 3 or 2
                    end
                    if order(a)~=order(b) then return order(a)<order(b) end
                    return a.name<b.name
                end)
                for i=1,math.min(#matched,18) do
                    local challenge=matched[i]
                    row(mark(challenge.complete)..safeLabel(challenge.name).." · +"..challenge.points.." Legacy", function()
                        selectedLegacyChallenge=challenge.id;scroll:SetVerticalScroll(0);refresh()
                    end)
                end
                if #matched>18 then row("Showing 18 of "..#matched.." challenges. Use Search to narrow the list.") end
                if #matched==0 then row("No observed challenge matches the search.") end
            end
        end
    elseif tab == "Crafting" then
        row("Personal Plan · choices and goals")
        for _, plan in ipairs(professionPlan) do
            if snapshot and plan[1] == snapshot.classFile then row(planText(plan)) end
        end
        row("Observed profession skills")
        local professions = snapshot and (snapshot.professions or snapshot.lastKnownProfessions)
        if not professions then row("Observed skills unavailable") end
        for _, profession in ipairs(professions or {}) do
            row(profession.name .. " · " .. profession.rank .. "/" .. profession.maxRank .. (snapshot.professions and "" or " · last known"))
        end
        row("Idol of the Dream · Crafting readiness")
        if p then
            local checks = {
                {"Hunterin Skinning varmistettu", "Hunter Skinning verified"},
                {"Leatherworking-varasto riittää", "Leatherworking materials stocked"},
                {"Enchanting 1–300 -kustannus arvioitu", "Enchanting 1–300 cost estimated"},
                {"Resepti, maine ja sitoutuminen varmistettu", "Recipe, reputation and binding verified"},
            }
            for _, check in ipairs(checks) do
                local key, label = check[1], check[2]
                row((p.readiness[key] and "[✓] " or "[ ] ") .. label, function() p.readiness[key] = not p.readiness[key]; refresh() end)
            end
        end
        local dream = index[220606]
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
        row("Alliance profession plan")
        for _, plan in ipairs(professionPlan) do row(planText(plan)) end
        row("Planned coverage " .. #professionNames .. "/9 · " .. table.concat(coverageLabels, " · "))
        row("Rogue alternative: Leatherworking ×2 and Skinning ×1. Total coverage stays the same.")
        row("Leather · Hunter supplies Druid. Rogue can supplement gathering.")
        row("Ore and stone · Hunter and Warrior supply Mage and Paladin Engineering, and Warrior and Paladin Blacksmithing.")
        row("Herbs · Shaman, Rogue and Priest supply Shaman Alchemy.")
        row("Cloth · all character drops to Mage, Priest and Warlock.")
        row("Enchanting · Druid and Warlock. Send tradeable Dream reagents to Druid.")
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
    snapshot = row
    ns.updateTracker()
    if window and window:IsShown() then refresh() end
end

local function button(parent, label, width, point, relative, relativePoint, x, y, callback)
    local b = CreateFrame("Button", nil, parent, "UIPanelButtonTemplate")
    b:SetSize(width, 24)
    b:SetPoint(point, relative, relativePoint, x, y)
    b:SetText(label)
    b:SetScript("OnClick", callback)
    return b
end

local function createWindow()
    if window then return end
    local p = personal()
    local width = math.min(410, UIParent:GetWidth() - 36)
    local height = math.min(308, UIParent:GetHeight() - 36)
    window = CreateFrame("Frame", "FCCResearchWindow", UIParent, "BackdropTemplate")
    window:SetSize(width, height)
    window:SetClampedToScreen(true)
    window:SetMovable(true)
    window:EnableMouse(true)
    window:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8", edgeFile="Interface\\Tooltips\\UI-Tooltip-Border", edgeSize=12})
    window:SetBackdropColor(0.055, 0.086, 0.141, 0.98)
    window:SetBackdropBorderColor(0.49, 0.42, 0.25)
    local ui = p and p.ui or {}
    local savedScale = type(ui.scale) == "number" and ui.scale or 1
    window:SetScale(math.max(0.65, math.min(1.3, savedScale)))
    local x, y = tonumber(ui.x) or 0, tonumber(ui.y) or 0
    window:SetPoint("CENTER", UIParent, "CENTER", x, y)
    local drag = CreateFrame("Frame", nil, window)
    drag:SetPoint("TOPLEFT", 5, -4); drag:SetPoint("TOPRIGHT", window, "TOPRIGHT", -110, -4); drag:SetHeight(34)
    drag:EnableMouse(true); drag:RegisterForDrag("LeftButton")
    drag:SetScript("OnDragStart", function() window:StartMoving() end)
    drag:SetScript("OnDragStop", function()
        window:StopMovingOrSizing()
        if p then
            local cx, cy = window:GetCenter()
            local px, py = UIParent:GetCenter()
            local scale = window:GetScale()
            ui.x, ui.y = cx - px/scale, cy - py/scale
        end
    end)
    heading = drag:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
    heading:SetPoint("LEFT", 10, 0)
    close = CreateFrame("Button", nil, window, "UIPanelCloseButton")
    close:SetPoint("TOPRIGHT", 0, 0)
    close:SetScript("OnClick", function() window:Hide() end)
    local function changeScale(delta)
        local nextScale = math.max(0.65, math.min(1.3, window:GetScale() + delta))
        window:SetScale(nextScale)
        if p then ui.scale = nextScale end
    end
    scaleUp = button(window, "+", 26, "RIGHT", close, "LEFT", 0, 0, function() changeScale(0.1) end)
    scaleDown = button(window, "−", 26, "RIGHT", scaleUp, "LEFT", 0, 0, function() changeScale(-0.1) end)
    tip(scaleUp, "Larger window", "Your size is remembered.")
    tip(scaleDown, "Smaller window", "Your size is remembered.")
    local tabHelp = {Overview="Your character at a glance and what to do next.", Gear="Your equipment and researched upgrades.",
        Legacy="Legacy challenges and dungeons still missing for this character.", More="Talents, dungeons, crafting, targets, research and patch notes."}
    for i, section in ipairs({"Overview", "Gear", "Legacy", "More"}) do
        local label = section=="Overview" and "Briefing" or section
        tabButtons[section] = button(window, label, 66, "TOPLEFT", window, "TOPLEFT", 12 + (i-1)*69, -39, function()
            ns.showSection(section)
        end)
        tip(tabButtons[section], label, tabHelp[section])
    end
    search = CreateFrame("EditBox", nil, window, "InputBoxTemplate")
    search:SetAutoFocus(false); search:SetMaxLetters(72); search:SetSize(150, 26)
    search:SetPoint("TOPLEFT", 64, -70)
    searchLabel = window:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    searchLabel:SetPoint("RIGHT", search, "LEFT", -7, 0); searchLabel:SetText("Search")
    search:SetScript("OnTextChanged", function() selectedItem,selectedLegacyChallenge = nil,nil; scroll:SetVerticalScroll(0); refresh() end)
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
        if selectedItem then selectedItem = nil else selectedDungeon,selectedLegacyChallenge = nil,nil end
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
    tab,selectedItem,selectedDungeon,selectedLegacyChallenge=section,nil,nil,nil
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
    if stale then print("FCC: Your simulated build may be out of date. " .. stale .. " Run it again in the FCC app, then /fcc sim.") end
    pcall(self.RegisterEvent,self,"PLAYER_REGEN_DISABLED")
    pcall(self.RegisterEvent,self,"PLAYER_REGEN_ENABLED")
    if Minimap then
        minimap = CreateFrame("Button", "FCCResearchMinimapButton", Minimap)
        minimap:SetSize(27, 27); minimap:SetPoint("BOTTOMLEFT", Minimap, "BOTTOMLEFT", 7, 5)
        minimap:SetNormalTexture("Interface\\Icons\\Ability_Druid_CatForm")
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
        if not item and not mark and not tag then return end
        local previous=seenTooltips[tooltip]
        local lines=tooltip.NumLines and tooltip:NumLines()
        if previous and previous.id==id and lines and lines==previous.lines then return end
        if not previous and tooltip.HookScript then
            pcall(tooltip.HookScript,tooltip,"OnTooltipCleared",function(self)
                if seenTooltips[self] then seenTooltips[self].id=nil end
            end)
        end
        local top="FCC · "..(item and item.keeper or "Personal plan")
        tooltip:AddLine(top..(mark and " · "..mark or "")..(tag and " · "..tag or ""),0.76,0.87,0.60,true)
        local detailed=type(p)=="table" and type(p.ui)=="table" and p.ui.tooltipDetail=="full"
        if item then
            if item.routes[1] then tooltip:AddLine(routeText(item.routes[1]),0.85,0.77,0.60,true) end
            if item.skill_to_equip then tooltip:AddLine(item.skill_to_equip,0.85,0.77,0.60,true) end
            if detailed then
                for _,role in ipairs({"cat","bear"}) do
                    if item.uses[role] then tooltip:AddLine(role:upper().." · "..item.uses[role],0.86,0.86,0.82,true) end
                end
                if item.effect then tooltip:AddLine(item.effect,0.85,0.77,0.60,true) end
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
