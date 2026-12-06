local _, ns = ...
local window, content, tracker, minimap, search, heading, scroll, tabs, filter, horizon, scaleDown, scaleUp, back, close, goals
local tab, selectedItem, selectedDungeon = "Overview", nil, nil
local snapshot, controls, itemIndex, materialInput, indexedPack = nil, {}, {}, nil, nil
local statusNames = {target="Tavoite", owned="Omistettu", ignored="Sivuutettu"}
local slotNames = {"Pää", "Kaula", "Hartiat", "Paita", "Rinta", "Vyö", "Jalat", "Jalkineet", "Ranteet", "Kädet",
    "Sormus 1", "Sormus 2", "Trinket 1", "Trinket 2", "Viitta", "Pääkäsi", "Sivukäsi", "Ranged / Relic", "Tabard"}
local professionPlan = {
    {"DRUID", "Druid", "Tavoite", "Leatherworking", "Enchanting", "Oma gear ja Idol of the Dream. Nykyinen Leatherworking + Skinning säilyy siirtymään asti."},
    {"MAGE", "Mage", "Valittu", "Tailoring", "Engineering", "Cloth-varusteet, bagit ja Engineering-gadgetit."},
    {"HUNTER", "Hunter", "Lukittu", "Skinning", "Mining", "Nahkaa Druidille ja malmeja Engineering- ja Blacksmithing-crafteihin."},
    {"SHAMAN", "Shaman", "Suunnitelma", "Herbalism", "Alchemy", "Herbit potion- ja elixir-tuotantoon."},
    {"ROGUE", "Rogue", "Suunnitelma", "Herbalism", "Skinning", "Herbejä Shamanille ja lisänahkoja. Vaihtoehto Herbalism + Leatherworking, jos toiselle crafterille on tarvetta."},
    {"WARRIOR", "Warrior", "Suunnitelma", "Mining", "Blacksmithing", "Malmit omaan ase- ja armor-tuotantoon."},
    {"PRIEST", "Priest", "Suunnitelma", "Tailoring", "Herbalism", "Cloth-dropit käyttöön ja herbit Shamanille."},
    {"WARLOCK", "Warlock", "Suunnitelma", "Tailoring", "Enchanting", "Cloth-varusteet ja sopivat disenchantattavat craftit."},
    {"PALADIN", "Paladin", "Suunnitelma", "Blacksmithing", "Engineering", "Omat craft- ja gadget-vaihtoehdot. Malmit Hunterilta, Warriorilta tai ostamalla."},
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
    for _, key in ipairs({"items", "materials", "readiness", "ui"}) do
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

local function importPlan()
    if not StaticPopupDialogs or not StaticPopup_Show or not personal() then return end
    StaticPopupDialogs.FCC_PERSONAL_PLAN = {
        text="Liitä tämän hahmon FCCPLAN1. Tuonti päivittää paketissa nimetyt tavoitemerkinnät.",
        button1="Tuo", button2="Peruuta", hasEditBox=true, maxLetters=4096, timeout=0, hideOnEscape=true,
        OnAccept=function(dialog)
            local edit = dialog.EditBox or dialog.editBox
            local parsed = edit and ns.parsePersonalPlan(edit:GetText())
            local p = personal()
            if not parsed or not p then print("FCC: Virheellinen henkilökohtainen suunnitelma."); return end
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
    return isEquipped(id) and "Varustettu" or p and statusNames[p.items[id]] or "Tuntematon"
end

local function routeText(r)
    local routeNames = {drop="Boss", quest="Quest", soldBy="Myyjä", crafted="Craft", reputation="Reputation"}
    local label = routeNames[r.kind] or "Hankinta"
    local names = r.npc or r.npcName or r.name or (r.npcId and "NPC " .. r.npcId) or "Tuntematon"
    if r.kind == "crafted" then names = "Reseptispell " .. (r.spellId or "tuntematon") end
    if r.id then names = names .. " (#" .. r.id .. ")" end
    if r.zone or r.zoneId then names = names .. " · " .. (r.zone or "alue " .. r.zoneId) end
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

    heading:SetText(selectedItem and "Hankintakortti" or tab)
    back:SetShown(selectedItem ~= nil or selectedDungeon ~= nil)
    filter:SetText("Rooli: " .. (p and p.ui.role or "kaikki"))
    horizon:SetText("Vaihe: " .. (p and p.ui.horizon or "kaikki"))
    local term = search:GetText():lower()
    if not p then row("Hahmoasetusten schema on tuntematon. Asetuksia ei muuteta.") end
    if not pack then row("Research Pack puuttuu tai sen schema ei ole tuettu.") end
    if pack and not compatible(pack) then row("Tutkimus voi olla vanhentunut · build " .. pack.manifest.gameBuild .. " · havaitun buildin tila " .. (snapshot and snapshot.gameBuild or "tuntematon")) end
    if selectedItem then
        local item = index[selectedItem]
        if not item then
            local name, link = itemInfo(selectedItem)
            row((name or "Item #" .. selectedItem) .. " · UNKNOWN", nil, selectedItem, link)
            row("Hankinta ja tutkimuskonteksti: tuntematon.")
        else
            row(item.name .. " (#" .. item.id .. ")", nil, item.id)
            row(item.keeper .. " · " .. itemStatus(item.id) .. " · " .. item.horizon)
            row(item.slot .. " · Required level " .. (item.reqLvl or "tuntematon") .. " · Binding " .. (item.binding or "tuntematon"))
            for _, role in ipairs({"cat", "bear"}) do row(role:upper() .. " · " .. (item.uses[role] or "Tuntematon")) end
            if item.effect then row("Synergia · " .. item.effect) end
            if item.finding then row(item.finding.context .. " · " .. evidence(pack, item.finding.evidence)) end
            if #item.routes == 0 then row("Hankintapaikka tuntematon") end
            for _, r in ipairs(item.routes) do row(routeText(r)) end
            if item.price_real then row("Hinta · " .. item.price_real .. " Real") end
            if item.recipe then row("Resepti #" .. item.recipe .. " · tarvittava skill " .. (item.skill_to_craft or "tuntematon")) end
            if item.recipeSource then row(item.recipeSource) end
            if item.skill_to_equip then row(item.skill_to_equip) end
            if item.reagents then
                local names = {}
                for name in pairs(item.reagents) do names[#names + 1] = name end
                table.sort(names)
                for _, name in ipairs(names) do row(name .. " × " .. item.reagents[name]) end
            end
            if item.setName then row("Set · " .. item.setName) end
            if item.unique or item.limitCategory then row("Uniikkius / varusterajoitus · tarkista pelin tooltip.") end
            local alternatives = {}
            for _, id in ipairs(item.alternatives) do alternatives[#alternatives + 1] = index[id].name end
            if #alternatives > 0 then row("Kokeiltuja vaihtoehtoja slotissa · " .. table.concat(alternatives, ", ")) end
            for _, rank in ipairs(item.ranking) do
                row(rank.role:upper() .. " · " .. rank.context .. " · #" .. rank.rank .. " (" .. rank.metric .. ") · " .. evidence(pack, rank.evidence) .. " · enchant " .. rank.enchantID .. " · suffix " .. rank.suffixID)
            end
            for _, trial in ipairs(item.relicTrials or {}) do
                row("Mission 006 · " .. trial.context .. " · " .. trial.apl .. " · " .. evidence(pack, trial.evidence))
            end
            row("Mission " .. item.mission .. " · " .. item.source)
        end
        if p then
            for _, choice in ipairs({"target", "owned", "ignored"}) do
                row("Merkitse: " .. statusNames[choice], function() p.items[selectedItem] = choice; refresh(); ns.updateTracker() end)
            end
            row("Tyhjennä oma merkintä", function() p.items[selectedItem] = nil; refresh(); ns.updateTracker() end)
        end
    elseif term ~= "" or tab == "Gear" then
        if term == "" then
            local gear = snapshot and (snapshot.equipment or snapshot.lastKnownEquipment)
            row(snapshot and not snapshot.equipment and gear and "Viimeksi havaitut varusteet" or "Varustetut esineet")
            for _, e in ipairs(gear or {}) do
                local name = e.link and e.link:match("|h%[(.-)%]|h") or itemInfo(e.itemID)
                local item = index[e.itemID] or {id=e.itemID, name=name or "Item #" .. e.itemID}
                local variants = (e.enchantID and " · Enchant " .. e.enchantID or "") .. (e.suffixID and " · Suffix " .. e.suffixID or "")
                itemRow(item, (slotNames[e.slot] or "Slot") .. variants .. " · ", e.link)
            end
            if not gear then row("Varustetieto tuntematon") end
            row("Tutkimuskohteet ja vaihtoehdot")
        end
        local found = false
        for _, item in ipairs(pack and pack.items or {}) do
            if matches(item, p, term) then itemRow(item, item.keeper .. " · "); found = true end
        end
        if not found then row("Hakua vastaavia tutkimuskohteita ei löytynyt.") end
    elseif tab == "Overview" then
        row(snapshot and snapshot.name .. " · Level " .. snapshot.level or "Hahmosnapshot tuntematon")
        row(pack and "Research Pack " .. pack.manifest.version .. " · Mission 001–006" or "Research Pack ei käytettävissä")
        row("Tiedonkeruu · talentit " .. (snapshot and snapshot.talentStatus or "tuntematon") .. " · ammatit " .. (snapshot and snapshot.professionStatus or "tuntematon"))
        if snapshot and snapshot.stats then
            local values = {}
            for _, stat in ipairs({"health", "strength", "agility", "stamina", "intellect", "spirit", "crit", "dodge"}) do
                if snapshot.stats[stat] then values[#values+1] = stat .. " " .. snapshot.stats[stat] end
            end
            row(table.concat(values, " · "))
        end
        row("Aktiiviset tavoitteet")
        local found = false
        for id, mark in pairs(p and p.items or {}) do
            if mark == "target" then itemRow(index[id] or {id=id, name="Item #" .. id}); found = true end
        end
        if not found then row("Valitse Gear- tai Dungeon-välilehdeltä hankintatavoite.") end
        row("Näytä tai piilota tavoiteseuranta", function() if p then p.ui.tracker = not p.ui.tracker; ns.updateTracker() end end)
        row("Tuo henkilökohtainen suunnitelma", importPlan)
    elseif tab == "Talents" then
        row("Havaitut aktiiviset talentit")
        if not snapshot or not snapshot.talents then row("Tuntematon · " .. (snapshot and snapshot.talentStatus or "ei tallennetta")) end
        if snapshot and snapshot.talents and #snapshot.talents == 0 then row("Pelirajapinta ilmoitti nolla aktiivista talenttia.") end
        local current = {}
        for _, talent in ipairs(snapshot and snapshot.talents or {}) do
            row((talent.name or "Spell #" .. talent.spellID) .. " · " .. talent.rank)
            current[talent.spellID] = math.max(current[talent.spellID] or 0, talent.rank)
        end
        if pack and (not snapshot or snapshot.classFile == "DRUID") then
            local level = snapshot and snapshot.level or 0
            local key = level < 60 and "mixed" or (p and p.ui.role == "bear" and "bear-endgame" or "cat-endgame")
            row(level < 60 and "Feral Hybrid 10–59 · sama build levutuksessa" or "Level 60 · " .. key)
            row("Vertailu käyttää julkaistuja spellID:itä. Tunnistamattomia rankkivariantteja ei tulkita poikkeamiksi.")
            local latest = {}
            for _, step in ipairs(pack.talentPaths[key] or {}) do
                if step.character_level <= level then latest[step.talent_id] = step end
            end
            for _, step in ipairs(pack.talentPaths[key] or {}) do
                if latest[step.talent_id] == step or (step.character_level > level and step.character_level <= math.max(level + 4, 13)) then
                    local known = current[step.talent_id]
                    row("L" .. step.character_level .. " · " .. step.name .. " → " .. step.rank .. (known and " · havaittu " .. known or ""))
                end
            end
        end
    elseif tab == "Dungeons" then
        for _, dungeon in ipairs(pack and pack.dungeons or {}) do
            if not selectedDungeon then
                row(dungeon.name, function() selectedDungeon = dungeon.name; refresh() end)
            elseif dungeon.name == selectedDungeon then
                row(dungeon.name .. " · valmiit tutkimuskohteet")
                for _, id in ipairs(dungeon.items) do
                    local item = index[id]
                    if matches(item, p, "") then
                        itemRow(item, item.keeper .. " · ")
                        for _, r in ipairs(item.routes) do if r.zone == dungeon.name then row(routeText(r)) end end
                    end
                end
            end
        end
    elseif tab == "Crafting" then
        row("Personal Plan · valinnat ja tavoitteet")
        for _, plan in ipairs(professionPlan) do
            if snapshot and plan[1] == snapshot.classFile then row(planText(plan)) end
        end
        row("Pelissä havaitut professionit")
        local professions = snapshot and (snapshot.professions or snapshot.lastKnownProfessions)
        if not professions then row("Toteutuneet skillit tuntemattomat") end
        for _, profession in ipairs(professions or {}) do
            row(profession.name .. " · " .. profession.rank .. "/" .. profession.maxRank .. (snapshot.professions and "" or " · viimeksi tunnettu"))
        end
        row("Idol of the Dream · Enchanting-siirtymän valmius")
        if p then
            for _, check in ipairs({"Hunterin Skinning varmistettu", "Leatherworking-varasto riittää", "Enchanting 1–300 -kustannus arvioitu", "Resepti, maine ja sitoutuminen varmistettu"}) do
                row((p.readiness[check] and "[✓] " or "[ ] ") .. check, function() p.readiness[check] = not p.readiness[check]; refresh() end)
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
        row("Alliance-tilin profession-suunnitelma")
        for _, plan in ipairs(professionPlan) do row(planText(plan)) end
        row("Tavoitekattavuus " .. #professionNames .. "/9 · " .. table.concat(coverageLabels, " · "))
        row("Roguen vaihtoehdolla Leatherworking ×2 ja Skinning ×1. Tavoitekattavuus säilyy.")
        row("Nahat · Druid kerää siirtymään asti. Sen jälkeen Hunter → Druid. Rogue täydentää keruuta.")
        row("Malmit ja kivi · Hunter ja Warrior → Mage ja Paladin (Engineering), Warrior ja Paladin (Blacksmithing).")
        row("Herbit · Shaman, Rogue ja Priest → Shamanin Alchemy.")
        row("Cloth · kaikkien hahmojen dropit → Mage, Priest ja Warlock.")
        row("Enchanting-materiaalit · Druid ja Warlock. Ohjaa kaupattavat materiaalit Druidille Idol of the Dreamia varten.")
    elseif pack then
        row("Level 60 -profiilien tulokset koskevat simuloitua buildia, gearia, APL:ää ja taistelua.")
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
    local names = {}
    for id, mark in pairs(p and p.items or {}) do
        if mark == "target" then names[#names+1] = itemIndex[id] and itemIndex[id].name or "Item #" .. id end
    end
    table.sort(names)
    tracker.text:SetText("FCC · Tavoitteet\n" .. (#names > 0 and table.concat(names, "\n", 1, math.min(5, #names)) or "Ei aktiivisia tavoitteita"))
    tracker:SetShown(p and p.ui.tracker == true)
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
    local width = math.min(740, math.max(500, UIParent:GetWidth() - 60))
    local height = math.min(550, math.max(320, UIParent:GetHeight() - 50))
    window = CreateFrame("Frame", "FCCResearchWindow", UIParent, "BackdropTemplate")
    window:SetSize(width, height)
    window:SetClampedToScreen(true)
    window:SetMovable(true)
    window:EnableMouse(true)
    window:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8", edgeFile="Interface\\Tooltips\\UI-Tooltip-Border", edgeSize=12})
    window:SetBackdropColor(0.055, 0.068, 0.059, 0.98)
    window:SetBackdropBorderColor(0.49, 0.42, 0.25)
    local ui = p and p.ui or {}
    local savedScale = type(ui.scale) == "number" and ui.scale or 1
    window:SetScale(math.max(0.65, math.min(1.3, savedScale)))
    local x, y = tonumber(ui.x) or 0, tonumber(ui.y) or 0
    window:SetPoint("CENTER", UIParent, "CENTER", x, y)
    local drag = CreateFrame("Frame", nil, window)
    drag:SetPoint("TOPLEFT", 5, -4); drag:SetSize(width - 117, 34)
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
    tabs = {"Overview", "Gear", "Talents", "Dungeons", "Crafting", "Research"}
    for i, label in ipairs(tabs) do
        local tabWidth = math.floor((width-24)/#tabs)
        button(window, label, tabWidth, "TOPLEFT", window, "TOPLEFT", 12 + (i-1)*tabWidth, -39, function()
            tab, selectedItem, selectedDungeon = label, nil, nil
            search:SetText(""); scroll:SetVerticalScroll(0); refresh()
        end)
    end
    search = CreateFrame("EditBox", nil, window, "InputBoxTemplate")
    search:SetAutoFocus(false); search:SetMaxLetters(72); search:SetSize(math.min(190,width-355), 26)
    search:SetPoint("TOPLEFT", 64, -70)
    local searchLabel = window:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    searchLabel:SetPoint("RIGHT", search, "LEFT", -7, 0); searchLabel:SetText("Haku")
    search:SetScript("OnTextChanged", function() selectedItem = nil; scroll:SetVerticalScroll(0); refresh() end)
    search:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    filter = button(window, "Rooli", 100, "LEFT", search, "RIGHT", 7, 0, function()
        if not p then return end
        ui.role = ({cat="bear", bear=false})[ui.role or ""]
        if ui.role == nil then ui.role = "cat" end
        refresh()
    end)
    horizon = button(window, "Vaihe", 118, "LEFT", filter, "RIGHT", 3, 0, function()
        if not p then return end
        ui.horizon = ({leveling="pre-raid", ["pre-raid"]="raid", raid=false})[ui.horizon or ""]
        if ui.horizon == nil then ui.horizon = "leveling" end
        refresh()
    end)
    back = button(window, "Takaisin", 68, "LEFT", horizon, "RIGHT", 3, 0, function()
        if selectedItem then selectedItem = nil else selectedDungeon = nil end
        scroll:SetVerticalScroll(0); refresh()
    end)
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

local init = CreateFrame("Frame")
init:RegisterEvent("PLAYER_LOGIN")
init:SetScript("OnEvent", function(self)
    self:UnregisterEvent("PLAYER_LOGIN")
    if Minimap then
        minimap = CreateFrame("Button", "FCCResearchMinimapButton", Minimap)
        minimap:SetSize(27, 27); minimap:SetPoint("BOTTOMLEFT", Minimap, "BOTTOMLEFT", 7, 5)
        minimap:SetNormalTexture("Interface\\Icons\\Ability_Druid_CatForm")
        minimap:SetHighlightTexture("Interface\\Buttons\\ButtonHilight-Square", "ADD")
        minimap:SetScript("OnClick", ns.toggle)
    end
    tracker = CreateFrame("Frame", "FCCResearchTracker", UIParent, "BackdropTemplate")
    tracker:SetSize(205, 100); tracker:SetPoint("RIGHT", UIParent, "RIGHT", -28, 8)
    tracker:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8"}); tracker:SetBackdropColor(0.06, 0.08, 0.07, 0.82)
    tracker.text = tracker:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    tracker.text:SetPoint("TOPLEFT", 8, -8); tracker.text:SetPoint("RIGHT", -8, 0); tracker.text:SetJustifyH("LEFT")
    indexItems(research()); ns.updateTracker()
end)

if TooltipDataProcessor and Enum and Enum.TooltipDataType and TooltipDataProcessor.AddTooltipPostCall then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item, function(tooltip, data)
        local pack, p = research(), FCCPersonalDB
        data = safe(data)
        if not pack or type(data) ~= "table" or (type(FCCDB) == "table" and FCCDB.advisorTooltips == false) then return end
        local id = safe(data.id)
        if type(id) ~= "number" then return end
        local item = indexItems(pack)[id]
        if not item then return end
        local mark = type(p) == "table" and type(p.items) == "table" and statusNames[p.items[id]]
        tooltip:AddLine("FCC · " .. item.keeper .. (mark and " · " .. mark or ""), 0.76, 0.87, 0.60, true)
        for _, role in ipairs({"cat", "bear"}) do
            if item.uses[role] then tooltip:AddLine(role:upper() .. " · " .. item.uses[role], 0.86, 0.86, 0.82, true) end
        end
        if item.routes[1] then tooltip:AddLine(routeText(item.routes[1]), 0.85, 0.77, 0.60, true) end
        if item.effect then tooltip:AddLine(item.effect, 0.85, 0.77, 0.60, true) end
        if item.finding then tooltip:AddLine(item.finding.context .. " · " .. evidence(pack, item.finding.evidence), 0.85, 0.77, 0.60, true) end
        if not compatible(pack) then tooltip:AddLine(evidence(pack, "stale"), 0.85, 0.77, 0.60, true) end
    end)
end
