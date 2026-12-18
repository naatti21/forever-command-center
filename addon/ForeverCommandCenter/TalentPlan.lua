-- Talent plan: the build imported from the FCC app (/fcc sim), the order to pick the remaining
-- points, and a highlight on the next talent in the game's own talent window.
-- The pick order matches local_bridge/dashboard/talent-plan.js (tests/talent_plan_spec.lua and
-- tests/test_talent_plan.cjs use the same cases). Nothing here changes talents; it only points.
local _, ns = ...

local POINTS, PER_ROW = 51, 5
-- Talent cell fields in TalentTrees.lua.
local SPELL, NAME, MAX, ROW, COL, DEF, PRE = 1, 2, 3, 4, 5, 6, 7

local function call(fn, ...)
    if type(fn) ~= "function" then return end
    local ok, a, b, c = pcall(fn, ...)
    if ok then return a, b, c end
end

local function plainNumber(v)
    if type(issecretvalue) == "function" and issecretvalue(v) then return end
    if type(v) == "number" and v == v and v >= 0 and v < 2^31 and math.floor(v) == v then return v end
end

function ns.playerClass()
    local _, file = call(UnitClass, "player")
    if type(file) == "string" and ns.talentTrees and ns.talentTrees[file] then return file end
end

function ns.classTrees(class)
    local c = ns.talentTrees and ns.talentTrees[class or ns.playerClass() or ""]
    return c and c.trees
end

local function empty(trees)
    local ranks = {}
    for i, tree in ipairs(trees) do
        ranks[i] = {}
        for j = 1, #tree.talents do ranks[i][j] = 0 end
    end
    return ranks
end

local function copy(ranks)
    local out = {}
    for i, t in ipairs(ranks) do out[i] = {}; for j, r in ipairs(t) do out[i][j] = r end end
    return out
end

local function spent(tree) local n = 0; for _, r in ipairs(tree) do n = n + r end; return n end
local function total(ranks) local n = 0; for _, t in ipairs(ranks) do n = n + spent(t) end; return n end

function ns.talentPlanDecode(trees, text)
    if type(text) ~= "string" or #text > 80 or not text:match("^[0-5]*%-?[0-5]*%-?[0-5]*$") then return end
    local parts = {}
    for part in (text .. "-"):gmatch("([0-5]*)%-") do parts[#parts + 1] = part end
    if #parts > #trees then return end
    local ranks = empty(trees)
    for i, tree in ipairs(trees) do
        local part = parts[i] or ""
        if #part > #tree.talents then return end
        for j = 1, #part do
            local r = tonumber(part:sub(j, j))
            if r > tree.talents[j][MAX] then return end
            ranks[i][j] = r
        end
    end
    return ranks
end

-- The app's talent string for a rank table (talentPlan.encode): trailing zeros dropped per tree.
function ns.talentPlanEncode(ranks)
    local parts = {}
    for i, tree in ipairs(ranks) do parts[i] = table.concat(tree):gsub("0+$", "") end
    local text = table.concat(parts, "-")
    if text:match("^%-*$") then return "" end
    return text
end

local function canBuy(trees, ranks, i, j)
    local t = trees[i].talents[j]
    if ranks[i][j] >= t[MAX] or total(ranks) >= POINTS then return false end
    if spent(ranks[i]) < PER_ROW * t[ROW] then return false end
    return t[PRE] == 0 or ranks[i][t[PRE]] == trees[i].talents[t[PRE]][MAX]
end

ns.talentCanBuy = canBuy
ns.talentSpent = spent

-- Same rule as talentPlan.order in the app: the tree with the most planned points first; inside it a
-- started talent first, then the deepest talent that can be bought now, then left to right.
function ns.talentPlanOrder(trees, want, have)
    local state = copy(have or empty(trees))
    local offPlan, steps = {}, {}
    for i, tree in ipairs(trees) do
        for j = 1, #tree.talents do
            if state[i][j] > want[i][j] then offPlan[#offPlan + 1] = {tree=i, index=j, have=state[i][j], want=want[i][j]} end
        end
    end
    local order = {}
    for i = 1, #trees do order[i] = i end
    table.sort(order, function(a, b)
        local sa, sb = spent(want[a]), spent(want[b])
        if sa ~= sb then return sa > sb end
        return a < b
    end)
    for _ = 1, 200 do
        local pick
        for _, i in ipairs(order) do
            for j, t in ipairs(trees[i].talents) do
                if state[i][j] < want[i][j] and canBuy(trees, state, i, j) then
                    local started = state[i][j] > 0
                    if not pick or (started and not pick.started)
                        or (started == pick.started and (t[ROW] > pick.row or (t[ROW] == pick.row and t[COL] < pick.col))) then
                        pick = {tree=i, index=j, row=t[ROW], col=t[COL], started=started}
                    end
                end
            end
            if pick then break end
        end
        if not pick then break end
        state[pick.tree][pick.index] = state[pick.tree][pick.index] + 1
        steps[#steps + 1] = {tree=pick.tree, index=pick.index, rank=state[pick.tree][pick.index]}
    end
    local missing = 0
    for i, tree in ipairs(trees) do
        for j = 1, #tree.talents do if want[i][j] > state[i][j] then missing = missing + want[i][j] - state[i][j] end end
    end
    return {steps=steps, offPlan=offPlan, blocked=missing > 0, start=total(have or empty(trees))}
end

-- Learned ranks ({spellID, rank}) as a rank table for these trees.
function ns.talentRanksFromRows(trees, rows)
    local ranks, bySpell = empty(trees), {}
    for i, tree in ipairs(trees) do
        for j, t in ipairs(tree.talents) do if t[SPELL] > 0 then bySpell[t[SPELL]] = {i, j} end end
    end
    for _, row in ipairs(rows or {}) do
        local at = bySpell[row.spellID]
        if at then ranks[at[1]][at[2]] = math.max(ranks[at[1]][at[2]], math.min(row.rank, trees[at[1]].talents[at[2]][MAX])) end
    end
    return ranks
end

-- Live ranks from the game, staged clicks included, and the game's node id for every talent.
-- Nodes are matched to FCC's data by definition id, then by spell id, then by the spell's name, so a
-- game update that renumbers definitions still finds the talents.
-- Returns nil and a reason ("combat", "api", "nomatch") when the talent API cannot be used; the third
-- value is always a table with counts for the in-game check ({nodes=, matched=, total=}).
function ns.liveTalentRanks(trees)
    local info = {nodes=0, matched=0, total=0}
    for _, tree in ipairs(trees) do info.total = info.total + #tree.talents end
    if call(InCombatLockdown) then return nil, "combat", info end
    if type(C_ClassTalents) ~= "table" or type(C_Traits) ~= "table" then return nil, "api", info end
    local config = plainNumber(call(C_ClassTalents.GetActiveConfigID))
    if not config or config == 0 then return nil, "api", info end
    local configInfo = call(C_Traits.GetConfigInfo, config)
    if type(configInfo) ~= "table" or type(configInfo.treeIDs) ~= "table" then return nil, "api", info end
    local byDef, bySpell, byName = {}, {}, {}
    for i, tree in ipairs(trees) do
        for j, t in ipairs(tree.talents) do
            if t[DEF] > 0 then byDef[t[DEF]] = {i, j} end
            if t[SPELL] > 0 then bySpell[t[SPELL]] = {i, j} end
            byName[t[NAME]:lower()] = byName[t[NAME]:lower()] == nil and {i, j} or false
        end
    end
    local ranks, nodes, found, seen = empty(trees), {}, 0, {}
    for i = 1, #trees do nodes[i] = {} end
    for _, treeID in ipairs(configInfo.treeIDs) do
        local ids = plainNumber(treeID) and call(C_Traits.GetTreeNodes, treeID)
        for _, id in ipairs(type(ids) == "table" and ids or {}) do
            local node = plainNumber(id) and not seen[id] and call(C_Traits.GetNodeInfo, config, id)
            if type(node) == "table" then
                seen[id] = true
                info.nodes = info.nodes + 1
                local entry = type(node.activeEntry) == "table" and node.activeEntry.entryID
                if not plainNumber(entry) and type(node.entryIDs) == "table" then entry = node.entryIDs[1] end
                local e = plainNumber(entry) and call(C_Traits.GetEntryInfo, config, entry)
                local def = type(e) == "table" and plainNumber(e.definitionID)
                local at = def and byDef[def]
                if not at and def then
                    local d = call(C_Traits.GetDefinitionInfo, def)
                    local spell = type(d) == "table" and plainNumber(d.spellID)
                    at = spell and bySpell[spell]
                    if not at and spell then
                        local name = type(C_Spell) == "table" and call(C_Spell.GetSpellName, spell)
                        if type(name) ~= "string" then name = call(_G.GetSpellInfo, spell) end
                        at = type(name) == "string" and byName[name:lower()] or nil
                    end
                end
                if at and not nodes[at[1]][at[2]] then
                    local rank = plainNumber(node.currentRank) or plainNumber(node.activeRank) or 0
                    ranks[at[1]][at[2]] = math.min(rank, trees[at[1]].talents[at[2]][MAX])
                    nodes[at[1]][at[2]] = id
                    found = found + 1
                end
            end
        end
    end
    info.matched = found
    if found == 0 then return nil, "nomatch", info end
    return ranks, nodes, info
end

-- The player's talents now: live from the game, else the last observed ranks, else nil.
function ns.talentRanksNow(trees, rows)
    local live = ns.liveTalentRanks(trees)
    if live then return live end
    if type(rows) == "table" then return ns.talentRanksFromRows(trees, rows) end
end

-- The saved plan for this character, checked against the player's class.
-- Returns status ("none", "class", "invalid", "unread", "nomatch", "noapi", "ok"), and for "ok" a table with the plan details.
-- "unread": the game's talents cannot be read now (combat) and no observed ranks were given, so
-- nothing is recommended rather than guessing from an empty tree.
function ns.talentPlanState(build, rows)
    build = build or (FCCPersonalDB and FCCPersonalDB.simBuild)
    if type(build) ~= "table" or type(build.talents) ~= "string" then return "none" end
    local class = ns.playerClass()
    local planClass = build.class or "DRUID"
    if class and planClass ~= class then return "class", {planClass=planClass, class=class} end
    local trees = ns.classTrees(planClass)
    local want = trees and ns.talentPlanDecode(trees, build.talents)
    if not want then return "invalid" end
    local have, nodes, read = ns.liveTalentRanks(trees)
    if not have then
        if type(rows) ~= "table" then
            -- "unread": in combat. "nomatch": the API answers but none of its talents fit FCC's data.
            return nodes == "combat" and "unread" or nodes == "nomatch" and "nomatch" or "noapi", {read=read}
        end
        have, nodes = ns.talentRanksFromRows(trees, rows), nil
    end
    local plan = ns.talentPlanOrder(trees, want, have)
    local nextStep = plan.steps[1]
    local state = {trees=trees, want=want, have=have, nodes=nodes or {}, plan=plan, class=planClass, read=read,
        label=build.context, appSavedAt=build.appSavedAt}
    if nextStep then
        local t = trees[nextStep.tree].talents[nextStep.index]
        state.next = {tree=nextStep.tree, index=nextStep.index, spellID=t[SPELL], name=t[NAME], rank=nextStep.rank, max=t[MAX],
            treeName=trees[nextStep.tree].name, nodeID=nodes and nodes[nextStep.tree][nextStep.index]}
    end
    return "ok", state
end

-- Consecutive picks of one talent as one line.
function ns.talentPlanGroups(trees, plan)
    local out = {}
    for k, s in ipairs(plan.steps) do
        local point, last = plan.start + k, out[#out]
        if last and last.tree == s.tree and last.index == s.index then
            last.to, last.lastPoint = s.rank, point
        else
            local t = trees[s.tree].talents[s.index]
            out[#out + 1] = {tree=s.tree, index=s.index, name=t[NAME], max=t[MAX], spellID=t[SPELL], from=s.rank - 1, to=s.rank, firstPoint=point, lastPoint=point}
        end
    end
    return out
end

function ns.talentPlanSummary(status, state)
    if status == "none" then return "No talent plan. Pick a build on the FCC app's Talents page, then press Sync in the FCC window." end
    if status == "class" then return "The talent plan is for " .. state.planClass:lower() .. ", this character is " .. state.class:lower() .. "." end
    if status == "invalid" then return "The talent plan does not fit this class's talent trees." end
    if status == "unread" then return "Talents cannot be read right now (in combat). The next pick shows after combat." end
    if status == "nomatch" then return "FCC does not recognise this talent window's talents. Update FCC; the game may have changed its talents." end
    if status == "noapi" then return "The game's talents cannot be read on this client, so FCC cannot mark the next pick." end
    local off = state.plan.offPlan[1]
    if off then
        local t = state.trees[off.tree].talents[off.index]
        return "Respec needed: " .. t[NAME] .. " has " .. off.have .. ", the plan has " .. off.want .. "."
    end
    if state.next then return "Next talent: " .. state.next.name .. " " .. state.next.rank .. "/" .. state.next.max .. " (" .. state.next.treeName .. ")" end
    if state.plan.blocked then return "The plan cannot be completed from your current talents." end
    return "Your talents match the plan."
end

-- ---------------------------------------------------------------------------
-- Marks in the game's own talent window (Blizzard_PlayerSpells: PlayerSpellsFrame.TalentsFrame),
-- in the same spirit as the game's own art: a golden glow on the next pick, gold order numbers on the
-- next few, a green edge on talents planned for later, red on points the plan does not have, and
-- talents outside the plan dimmed. A panel beside the window lists the next picks with their icons.
-- Only our own frames are created; the game's frames are hooked and read, never changed. Every
-- update runs in pcall, so a client difference can hide the marks but never raise a Lua error.
-- ---------------------------------------------------------------------------
local ORDER_SHOWN, PANEL_ROWS = 3, 5
local GOLD, GREEN, RED = {1, 0.82, 0}, {0.25, 0.9, 0.3}, {1, 0.25, 0.2}
local markers, panel, ticker, hookedTalents, hookedSpells = {}, nil, nil, false, false

-- The talent window: Forever's PlayerSpellsFrame, or Dragonflight's ClassTalentFrame on other builds.
local function talentsFrame()
    local f = _G.PlayerSpellsFrame
    if type(f) == "table" and type(f.TalentsFrame) == "table" then return f.TalentsFrame, f end
    f = _G.ClassTalentFrame
    if type(f) == "table" and type(f.TalentsTab) == "table" then return f.TalentsTab, f end
end

local function visible(frame) return frame and call(frame.IsVisible, frame) and true or false end

-- Every talent button the window shows now, by node id. Buttons are pooled and reused as the
-- window redraws, so this is read again on every update.
local function buttonsByNode(frame, wanted)
    local out, count = {}, 0
    if type(frame.EnumerateAllTalentButtons) == "function" then
        local ok, iter, state, first = pcall(frame.EnumerateAllTalentButtons, frame)
        if ok and type(iter) == "function" then
            local okLoop = pcall(function()
                for b in iter, state, first do
                    if type(b) == "table" then
                        local id = type(b.GetNodeID) == "function" and call(b.GetNodeID, b) or b.nodeID
                        if plainNumber(id) then out[id] = b; count = count + 1 end
                    end
                end
            end)
            if not okLoop then out, count = {}, 0 end
        end
    end
    if type(frame.GetTalentButtonByNodeID) == "function" then
        for id in pairs(wanted) do
            if not out[id] then
                local b = call(frame.GetTalentButtonByNodeID, frame, id)
                if type(b) == "table" then out[id] = b; count = count + 1 end
            end
        end
    end
    return out, count
end

local function texture(parent, layer, file, coords)
    -- A client without the file would draw nothing or a placeholder, so ask first where the game can tell.
    if type(_G.GetFileIDFromPath) == "function" then
        local ok, id = pcall(_G.GetFileIDFromPath, file)
        if ok and not id then return nil end
    end
    local t = parent:CreateTexture(nil, layer)
    local ok, loaded = pcall(t.SetTexture, t, file)
    -- SetTexture reports false for a file the client does not have; then the plain edges carry the mark.
    if not ok or loaded == false then t:Hide(); return nil end
    if coords then t:SetTexCoord(unpack(coords)) end
    return t
end

local function makeMarker()
    local m = CreateFrame("Frame")
    m:SetSize(10, 10)
    m.dim = m:CreateTexture(nil, "OVERLAY")
    m.dim:SetAllPoints(); m.dim:SetColorTexture(0, 0, 0, 0.55)
    m.edges = {}
    for _, side in ipairs({"TOP", "BOTTOM", "LEFT", "RIGHT"}) do
        local t = m:CreateTexture(nil, "OVERLAY")
        if side == "TOP" or side == "BOTTOM" then
            t:SetPoint(side .. "LEFT"); t:SetPoint(side .. "RIGHT"); t:SetHeight(2)
        else
            t:SetPoint("TOP" .. side); t:SetPoint("BOTTOM" .. side); t:SetWidth(2)
        end
        m.edges[#m.edges + 1] = t
    end
    -- The action bar's spell-alert glow, the same golden light the game puts on a proc.
    m.glow = texture(m, "OVERLAY", "Interface\\SpellActivationOverlay\\IconAlert", {0.00781250, 0.50781250, 0.27734375, 0.52734375})
    if m.glow then
        m.glow:SetPoint("TOPLEFT", m, "TOPLEFT", -10, 10)
        m.glow:SetPoint("BOTTOMRIGHT", m, "BOTTOMRIGHT", 10, -10)
        pcall(m.glow.SetBlendMode, m.glow, "ADD")
    end
    m.badge = CreateFrame("Frame", nil, m)
    m.badge:SetSize(18, 18)
    m.badge:SetPoint("CENTER", m, "TOPLEFT", 3, -3)
    local disc = m.badge:CreateTexture(nil, "ARTWORK")
    disc:SetAllPoints(); disc:SetColorTexture(0.08, 0.05, 0.02, 0.92)
    m.badge.text = m.badge:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    m.badge.text:SetPoint("CENTER", 0, 0)
    m.pulse = m:CreateAnimationGroup()
    m.pulse:SetLooping("BOUNCE")
    local fade = m.pulse:CreateAnimation("Alpha")
    fade:SetFromAlpha(1); fade:SetToAlpha(0.45); fade:SetDuration(0.8)
    m:Hide()
    return m
end

local function hideMarkers(from)
    for k = from or 1, #markers do
        local m = markers[k]
        m:Hide(); m.pulse:Stop()
    end
end

-- kind: "next" (gold glow and number 1), "order" (gold number), "later" (green edge),
-- "off" (red edge: more points than the plan), "dim" (not in the plan).
local function placeMarker(k, button, kind, number)
    local m = markers[k] or makeMarker()
    markers[k] = m
    m:SetParent(button)
    m:ClearAllPoints()
    m:SetPoint("TOPLEFT", button, "TOPLEFT", 0, 0)
    m:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", 0, 0)
    m:SetFrameLevel((call(button.GetFrameLevel, button) or 1) + 8)
    local color = kind == "later" and GREEN or kind == "off" and RED or GOLD
    for _, t in ipairs(m.edges) do
        t:SetColorTexture(color[1], color[2], color[3], 1)
        if kind == "dim" then t:Hide() else t:Show() end
    end
    if kind == "dim" then m.dim:Show() else m.dim:Hide() end
    if m.glow then if kind == "next" then m.glow:Show() else m.glow:Hide() end end
    if number then m.badge.text:SetText(tostring(number)); m.badge:Show() else m.badge:Hide() end
    m:Show()
    if kind == "next" then if not m.pulse:IsPlaying() then m.pulse:Play() end else m.pulse:Stop() end
end

local function spellIcon(spellID)
    if not spellID or spellID <= 0 then return end
    local icon = type(C_Spell) == "table" and call(C_Spell.GetSpellTexture, spellID)
    if not icon then icon = call(_G.GetSpellTexture, spellID) end
    return icon
end

local function marksOn()
    local ui = type(FCCPersonalDB) == "table" and type(FCCPersonalDB.ui) == "table" and FCCPersonalDB.ui
    return not (ui and ui.talentMarks == false)
end

local function makePanel(host)
    local ok, p = pcall(CreateFrame, "Frame", nil, host, "BackdropTemplate")
    if not ok or not p then p = CreateFrame("Frame", nil, host) end
    p:SetSize(250, 64)
    if type(p.SetBackdrop) == "function" then
        pcall(p.SetBackdrop, p, {bgFile="Interface\\Tooltips\\UI-Tooltip-Background", edgeFile="Interface\\Tooltips\\UI-Tooltip-Border",
            tile=true, tileSize=16, edgeSize=16, insets={left=4, right=4, top=4, bottom=4}})
        pcall(p.SetBackdropColor, p, 0.04, 0.04, 0.06, 0.94)
        pcall(p.SetBackdropBorderColor, p, 0.85, 0.7, 0.35, 1)
    else
        local bg = p:CreateTexture(nil, "BACKGROUND")
        bg:SetAllPoints(); bg:SetColorTexture(0.04, 0.04, 0.06, 0.94)
    end
    pcall(p.SetClampedToScreen, p, true)
    p.title = p:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    p.title:SetPoint("TOPLEFT", 12, -10)
    p.title:SetText("FCC talent plan")
    p.sub = p:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    p.sub:SetPoint("TOPLEFT", p.title, "BOTTOMLEFT", 0, -3)
    p.sub:SetWidth(226); p.sub:SetJustifyH("LEFT")
    p.rows = {}
    for k = 1, PANEL_ROWS do
        local r = CreateFrame("Frame", nil, p)
        r:SetSize(226, 26)
        r.number = r:CreateFontString(nil, "OVERLAY", "GameFontNormalLarge")
        r.number:SetPoint("LEFT", 0, 0); r.number:SetWidth(18)
        r.icon = r:CreateTexture(nil, "ARTWORK")
        r.icon:SetSize(22, 22); r.icon:SetPoint("LEFT", 20, 0)
        r.name = r:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
        r.name:SetPoint("TOPLEFT", r.icon, "TOPRIGHT", 6, 1); r.name:SetWidth(176); r.name:SetJustifyH("LEFT")
        r.tree = r:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
        r.tree:SetPoint("TOPLEFT", r.name, "BOTTOMLEFT", 0, -1)
        p.rows[k] = r
    end
    p.note = p:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    p.note:SetWidth(226); p.note:SetJustifyH("LEFT")
    local okButton, toggle = pcall(CreateFrame, "Button", nil, p, "UIPanelButtonTemplate")
    if okButton and toggle then
        toggle:SetSize(96, 20)
        toggle:SetPoint("TOPRIGHT", -8, -8)
        toggle:SetScript("OnClick", function()
            if type(FCCPersonalDB) == "table" then
                FCCPersonalDB.ui = type(FCCPersonalDB.ui) == "table" and FCCPersonalDB.ui or {}
                FCCPersonalDB.ui.talentMarks = not marksOn()
            end
            ns.updateTalentHighlight()
        end)
        p.toggle = toggle
    end
    p:Hide()
    return p
end

-- Beside the window on the right; on the left when the right has no room; below as a last resort.
local function placePanel(host)
    panel:ClearAllPoints()
    local right, left = call(host.GetRight, host), call(host.GetLeft, host)
    local screen = _G.UIParent and call(_G.UIParent.GetRight, _G.UIParent)
    local hostScale = call(host.GetEffectiveScale, host) or 1
    local screenScale = _G.UIParent and call(_G.UIParent.GetEffectiveScale, _G.UIParent) or 1
    local width = (call(panel.GetWidth, panel) or 250) + 8
    if not right or not screen or right * hostScale + width * hostScale <= screen * screenScale then
        panel:SetPoint("TOPLEFT", host, "TOPRIGHT", 4, -24)
    elseif left and left * hostScale - width * hostScale >= 0 then
        panel:SetPoint("TOPRIGHT", host, "TOPLEFT", -4, -24)
    else
        panel:SetPoint("TOP", host, "BOTTOM", 0, -4)
    end
end

local function fillPanel(status, state, onScreen)
    local rows, shown = {}, 0
    if status == "ok" and #state.plan.offPlan == 0 then
        for _, g in ipairs(ns.talentPlanGroups(state.trees, state.plan)) do
            if #rows >= PANEL_ROWS then break end
            rows[#rows + 1] = g
        end
    end
    local title = "FCC talent plan"
    if status == "ok" and state.label and state.label ~= "" then title = "FCC: " .. state.label end
    panel.title:SetText(title)
    panel.sub:SetText(ns.talentPlanSummary(status, state))
    local y = -14 - (panel.title:GetStringHeight() or 12) - (panel.sub:GetStringHeight() or 12)
    for k, r in ipairs(panel.rows) do
        local g = rows[k]
        if g then
            r:ClearAllPoints(); r:SetPoint("TOPLEFT", panel, "TOPLEFT", 12, y - 4)
            y = y - 30
            r.number:SetText(tostring(k))
            if k == 1 then r.number:SetTextColor(GOLD[1], GOLD[2], GOLD[3]) else r.number:SetTextColor(0.85, 0.75, 0.5) end
            local icon = spellIcon(g.spellID)
            if icon then r.icon:SetTexture(icon); r.icon:Show() else r.icon:Hide() end
            local ranks = g.from + 1 == g.to and (g.to .. "/" .. g.max) or ((g.from + 1) .. "-" .. g.to .. "/" .. g.max)
            r.name:SetText(g.name .. "  " .. ranks)
            local points = g.firstPoint == g.lastPoint and ("point " .. g.firstPoint) or ("points " .. g.firstPoint .. "-" .. g.lastPoint)
            r.tree:SetText(state.trees[g.tree].name .. " - " .. points)
            r:Show(); shown = shown + 1
        else
            r:Hide()
        end
    end
    local note
    if shown > 0 and not onScreen then note = "The next pick is in the " .. state.trees[rows[1].tree].name .. " tree." end
    if shown > 0 and not marksOn() then note = "Marks are off." end
    if shown > 0 and marksOn() then
        note = (note and note .. " " or "") .. "Gold = next picks in order, green = later in the plan."
    end
    if note then
        panel.note:ClearAllPoints(); panel.note:SetPoint("TOPLEFT", panel, "TOPLEFT", 12, y - 6)
        panel.note:SetText(note); panel.note:Show()
        y = y - 10 - (panel.note:GetStringHeight() or 12)
    else
        panel.note:Hide()
    end
    if panel.toggle then
        panel.toggle:SetText(marksOn() and "Hide marks" or "Show marks")
        if status == "ok" then panel.toggle:Show() else panel.toggle:Hide() end
    end
    panel:SetHeight(math.max(56, -y + 10))
end

-- What the last update saw, kept in the account file so the FCC app can show whether the marks work
-- on this client (FCCDB.talentWindow[character key]). No names of other players, nothing sent anywhere.
local function record(check)
    if type(FCCDB) ~= "table" then return end
    local who = ns.characterIdentity and ns.characterIdentity()
    if type(who) ~= "table" or type(who.key) ~= "string" then return end
    FCCDB.talentWindow = type(FCCDB.talentWindow) == "table" and FCCDB.talentWindow or {}
    check.seenAt = type(time) == "function" and time() or nil
    check.gameBuild = ns.gameBuild and ns.gameBuild() or nil
    FCCDB.talentWindow[who.key] = check
end

local function update()
    local frame, host = talentsFrame()
    if not visible(frame) then
        hideMarkers()
        if panel then panel:Hide() end
        return
    end
    host = host or frame
    local status, state = ns.talentPlanState()
    local check = {status=status, frame=true, buttons=0, marked=0, nextShown=false}
    local read = state and state.read
    if read then check.nodes, check.matched, check.total = read.nodes, read.matched, read.total end
    if status == "none" then
        hideMarkers()
        if panel then panel:Hide() end
        record(check)
        return
    end
    if not panel then panel = makePanel(host) end
    local onScreen, used = false, 0
    if status == "ok" then
        check.class, check.plan, check.planAt = state.class, ns.talentPlanEncode and ns.talentPlanEncode(state.want) or nil, state.appSavedAt
        local wanted = {}
        for i, row in ipairs(state.nodes) do for j, id in pairs(row) do wanted[id] = {i, j} end end
        local buttons, count = buttonsByNode(frame, wanted)
        check.buttons = count
        -- Order numbers for the first picks, one number per talent.
        local numbers, n = {}, 0
        for _, g in ipairs(ns.talentPlanGroups(state.trees, state.plan)) do
            local key = g.tree .. "." .. g.index
            if not numbers[key] then
                n = n + 1
                if n > ORDER_SHOWN then break end
                numbers[key] = n
            end
        end
        local offPlan = #state.plan.offPlan > 0
        check.offPlan = #state.plan.offPlan
        if state.next then check.next = state.next.name .. " " .. state.next.rank .. "/" .. state.next.max end
        for i, tree in ipairs(state.trees) do
            for j in ipairs(tree.talents) do
                local id = state.nodes[i] and state.nodes[i][j]
                local button = id and buttons[id]
                if button and visible(button) then
                    local have, want = state.have[i][j], state.want[i][j]
                    local number = not offPlan and numbers[i .. "." .. j]
                    local kind
                    if have > want then kind = "off"
                    elseif number == 1 then kind = "next"
                    elseif number then kind = "order"
                    elseif want > have then kind = "later"
                    elseif want == 0 then kind = "dim" end
                    if kind == "next" then onScreen = true end
                    if kind and (marksOn() or kind == "next") then
                        used = used + 1
                        placeMarker(used, button, kind, number or nil)
                    end
                end
            end
        end
    end
    hideMarkers(used + 1)
    check.marked, check.nextShown = used, onScreen
    fillPanel(status, state, onScreen)
    placePanel(host)
    panel:Show()
    record(check)
end

function ns.updateTalentHighlight()
    local ok, err = pcall(update)
    if not ok then
        pcall(hideMarkers)
        if panel then pcall(panel.Hide, panel) end
        pcall(record, {status="error", frame=talentsFrame() ~= nil, error=tostring(err):sub(1, 160)})
    end
end

local function startTicker()
    pcall(ns.applyAppPlan)
    ns.updateTalentHighlight()
    if ticker or type(C_Timer) ~= "table" or type(C_Timer.NewTicker) ~= "function" then return end
    -- The talent window reuses its buttons as it redraws and staged clicks change the plan's next
    -- pick, so the marks follow it twice a second while it is open.
    ticker = C_Timer.NewTicker(0.5, ns.updateTalentHighlight)
end

local function stopTicker()
    local frame = talentsFrame()
    if visible(frame) then return end
    if ticker then ticker:Cancel(); ticker = nil end
    ns.updateTalentHighlight()
end

function ns.hookTalentFrame()
    local frame, host = talentsFrame()
    if not frame then return end
    if not hookedTalents and type(frame.HookScript) == "function" then
        hookedTalents = true
        frame:HookScript("OnShow", startTicker)
        frame:HookScript("OnHide", stopTicker)
    end
    -- The spell book and the talents share one window; switching tabs shows and hides the talents.
    if host and host ~= frame and not hookedSpells and type(host.HookScript) == "function" then
        hookedSpells = true
        host:HookScript("OnShow", startTicker)
        host:HookScript("OnHide", stopTicker)
    end
    if visible(frame) then startTicker() end
end

-- ---------------------------------------------------------------------------
-- Plans from the FCC desktop app. The app writes AppPlans.lua (ns.appPlans) with the plan saved on
-- its Talents page for each character; the game reads it at login and on the Sync button's reload.
-- A plan saved in the app after the one in use replaces it, so nothing has to be pasted.
-- ---------------------------------------------------------------------------
local function appPlanFor(class, who)
    local list = type(ns.appPlans) == "table" and ns.appPlans or {}
    local exact, legacy = nil, nil
    for _, e in ipairs(list) do
        if type(e) == "table" and e.c == class and type(e.t) == "string" and type(e.s) == "number" then
            if who and e.k == who.key and (not exact or e.s > exact.s) then exact = e end
            if who and who.legacyKey and e.k == who.legacyKey and (not legacy or e.s > legacy.s) then legacy = e end
        end
    end
    -- The realm key wins; a plan saved before the realm was known (legacy key) only when there is none.
    return exact or legacy
end

-- Returns "loaded", "cleared", "current" or nil (nothing for this character).
function ns.applyAppPlan()
    if FCCPersonalDB == nil then FCCPersonalDB = {schemaVersion=1} end
    local p = FCCPersonalDB
    if type(p) ~= "table" or p.schemaVersion ~= 1 or not ns.parseSimBuild then return end
    local class = ns.playerClass()
    if not class then return end
    -- Only a plan saved for this very character is taken; without a readable name nothing is
    -- imported now, and the next try (entering the world, opening the talent window) reads it again.
    local who = ns.characterIdentity and ns.characterIdentity()
    if type(who) ~= "table" or type(who.key) ~= "string" then return end
    local e = appPlanFor(class, who)
    if not e then return end
    local now = p.simBuild
    -- App plans are ordered by when the app saved them; a plan pasted in game by its import time.
    local used = 0
    if type(now) == "table" then used = tonumber(now.appSavedAt) or tonumber(now.importedAt) or 0 end
    -- "Remove the talent plan" in game: app plans saved before that stay removed.
    used = math.max(used, tonumber(p.appPlanRemovedAt) or 0)
    if type(now) == "table" and now.talents == e.t and (now.class or "DRUID") == class then
        -- Same plan: an app plan takes the newer save time; a plan pasted in game stays a pasted plan.
        if now.appSavedAt then now.appSavedAt = math.max(tonumber(now.appSavedAt) or 0, e.s) end
        return "current"
    end
    -- A plan pasted in game after the app saved this one stays.
    if e.s <= used then return "current" end
    -- The plan was emptied in the app: drop the one in use.
    if e.t == "" or e.t:match("^%-*$") then
        if type(now) == "table" then
            p.simBuild = nil
            print("|cffd6aa5aFCC:|r The talent plan was cleared in the app.")
            return "cleared"
        end
        return "current"
    end
    local label = type(e.l) == "string" and e.l:gsub("[;=|]", " "):sub(1, 80) or "Talent plan"
    local build = ns.parseSimBuild("FCCSIM1;ctx=" .. label .. ";c=" .. class .. ";t=" .. e.t)
    if not build then return end
    build.importedAt = type(time) == "function" and time() or nil
    build.gameBuild = ns.gameBuild and ns.gameBuild() or nil
    build.appSavedAt = e.s
    p.simBuild = build
    print("|cffd6aa5aFCC:|r Talent plan from the app: " .. (build.context ~= "" and build.context or "Talent plan")
        .. ". Open the talent window: the next pick glows gold.")
    return "loaded"
end

-- Points normally start at level 10; the Legacy perk Talented moves that down to level 5 at rank 5.
-- Below 10 the game's unspent count decides when it can be read; otherwise level 5 is the earliest.
function ns.hasTalentPointsAt(level)
    if level >= 10 then return true end
    if level < 5 then return false end
    local unspent = plainNumber(call(_G.UnitCharacterPoints, "player")) or plainNumber(call(_G.GetUnspentTalentPoints))
    return unspent == nil or unspent > 0
end

-- A chat line when a level brings a new point, so the plan is followed without opening anything.
-- In combat the talents cannot be read, so the line waits for combat to end.
local announceAfterCombat
function ns.announceNextTalent()
    local status, state = ns.talentPlanState()
    if status == "unread" then announceAfterCombat = true; return end
    announceAfterCombat = nil
    if status == "ok" and (state.next or #state.plan.offPlan > 0) then
        print("|cffd6aa5aFCC:|r " .. ns.talentPlanSummary(status, state))
    end
end

if type(CreateFrame) == "function" then
    local events = CreateFrame("Frame")
    if events and events.RegisterEvent then
        pcall(events.RegisterEvent, events, "ADDON_LOADED")
        pcall(events.RegisterEvent, events, "PLAYER_LOGIN")
        pcall(events.RegisterEvent, events, "PLAYER_ENTERING_WORLD")
        pcall(events.RegisterEvent, events, "PLAYER_LEVEL_UP")
        pcall(events.RegisterEvent, events, "PLAYER_REGEN_ENABLED")
        events:SetScript("OnEvent", function(_, event, arg)
            if event == "ADDON_LOADED" and arg == "Blizzard_PlayerSpells" then ns.hookTalentFrame()
            elseif event == "PLAYER_LOGIN" or event == "PLAYER_ENTERING_WORLD" then
                pcall(ns.applyAppPlan)
                ns.hookTalentFrame()
            elseif event == "PLAYER_REGEN_ENABLED" then
                if announceAfterCombat then ns.announceNextTalent() end
                ns.updateTalentHighlight()
            elseif event == "PLAYER_LEVEL_UP" and type(arg) == "number" and ns.hasTalentPointsAt(arg) then
                local after = type(C_Timer) == "table" and C_Timer.After
                if type(after) == "function" then after(2, ns.announceNextTalent) else ns.announceNextTalent() end
            end
        end)
    end
end
