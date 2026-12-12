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
-- Returns nil when the talent API is not readable (combat, secret values, missing API).
function ns.liveTalentRanks(trees)
    if call(InCombatLockdown) or type(C_ClassTalents) ~= "table" or type(C_Traits) ~= "table" then return end
    local config = plainNumber(call(C_ClassTalents.GetActiveConfigID))
    if not config or config == 0 then return end
    local info = call(C_Traits.GetConfigInfo, config)
    if type(info) ~= "table" or type(info.treeIDs) ~= "table" then return end
    local byDef, bySpell = {}, {}
    for i, tree in ipairs(trees) do
        for j, t in ipairs(tree.talents) do
            if t[DEF] > 0 then byDef[t[DEF]] = {i, j} end
            if t[SPELL] > 0 then bySpell[t[SPELL]] = {i, j} end
        end
    end
    local ranks, nodes, found = empty(trees), {}, 0
    for i = 1, #trees do nodes[i] = {} end
    for _, treeID in ipairs(info.treeIDs) do
        local ids = plainNumber(treeID) and call(C_Traits.GetTreeNodes, treeID)
        for _, id in ipairs(type(ids) == "table" and ids or {}) do
            local node = plainNumber(id) and call(C_Traits.GetNodeInfo, config, id)
            if type(node) == "table" then
                local entry = type(node.activeEntry) == "table" and node.activeEntry.entryID
                if not plainNumber(entry) and type(node.entryIDs) == "table" then entry = node.entryIDs[1] end
                local e = plainNumber(entry) and call(C_Traits.GetEntryInfo, config, entry)
                local def = type(e) == "table" and plainNumber(e.definitionID)
                local at = def and byDef[def]
                if not at and def then
                    local d = call(C_Traits.GetDefinitionInfo, def)
                    local spell = type(d) == "table" and plainNumber(d.spellID)
                    at = spell and bySpell[spell]
                end
                if at then
                    local rank = plainNumber(node.currentRank) or plainNumber(node.activeRank) or 0
                    ranks[at[1]][at[2]] = math.min(rank, trees[at[1]].talents[at[2]][MAX])
                    nodes[at[1]][at[2]] = id
                    found = found + 1
                end
            end
        end
    end
    if found == 0 then return end
    return ranks, nodes
end

-- The player's talents now: live from the game, else the last observed ranks, else nil.
function ns.talentRanksNow(trees, rows)
    local live = ns.liveTalentRanks(trees)
    if live then return live end
    if type(rows) == "table" then return ns.talentRanksFromRows(trees, rows) end
end

-- The saved plan for this character, checked against the player's class.
-- Returns status ("none", "class", "invalid", "unread", "ok"), and for "ok" a table with the plan details.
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
    local have, nodes = ns.liveTalentRanks(trees)
    if not have then
        if type(rows) ~= "table" then return "unread" end
        have = ns.talentRanksFromRows(trees, rows)
    end
    local plan = ns.talentPlanOrder(trees, want, have)
    local nextStep = plan.steps[1]
    local state = {trees=trees, want=want, have=have, nodes=nodes or {}, plan=plan, class=planClass}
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
    if status == "none" then return "No talent plan. In the FCC app, open Talents and press Copy for the addon, then /fcc sim." end
    if status == "class" then return "The talent plan is for " .. state.planClass:lower() .. ", this character is " .. state.class:lower() .. "." end
    if status == "invalid" then return "The talent plan does not fit this class's talent trees." end
    if status == "unread" then return "Talents cannot be read right now (in combat). The next pick shows after combat." end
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
-- Highlight in the game's talent window (Blizzard_PlayerSpells: PlayerSpellsFrame.TalentsFrame).
-- Only our own frames are created; the game's frames are hooked, never changed.
-- ---------------------------------------------------------------------------
local glow, banner, ticker, hooked

local function talentsFrame()
    local f = _G.PlayerSpellsFrame
    return type(f) == "table" and type(f.TalentsFrame) == "table" and f.TalentsFrame or nil
end

local function buttonFor(frame, nodeID)
    if not nodeID then return end
    if type(frame.GetTalentButtonByNodeID) == "function" then
        local b = call(frame.GetTalentButtonByNodeID, frame, nodeID)
        if b then return b end
    end
    if type(frame.EnumerateAllTalentButtons) == "function" then
        local ok, iter = pcall(frame.EnumerateAllTalentButtons, frame)
        if ok and type(iter) == "function" then
            for b in iter do
                local id = type(b.GetNodeID) == "function" and call(b.GetNodeID, b) or b.nodeID
                if id == nodeID then return b end
            end
        end
    end
end

local function makeGlow()
    glow = CreateFrame("Frame")
    glow:SetSize(10, 10)
    local edges = {}
    for _, side in ipairs({"TOP", "BOTTOM", "LEFT", "RIGHT"}) do
        local t = glow:CreateTexture(nil, "OVERLAY")
        t:SetColorTexture(1, 0.82, 0.2, 1)
        if side == "TOP" or side == "BOTTOM" then
            t:SetPoint(side .. "LEFT"); t:SetPoint(side .. "RIGHT"); t:SetHeight(3)
        else
            t:SetPoint("TOP" .. side); t:SetPoint("BOTTOM" .. side); t:SetWidth(3)
        end
        edges[#edges + 1] = t
    end
    local label = glow:CreateFontString(nil, "OVERLAY", "GameFontNormalSmall")
    label:SetPoint("BOTTOM", glow, "TOP", 0, 2)
    label:SetText("FCC next")
    glow.label = label
    local pulse = glow:CreateAnimationGroup()
    pulse:SetLooping("BOUNCE")
    local fade = pulse:CreateAnimation("Alpha")
    fade:SetFromAlpha(1); fade:SetToAlpha(0.35); fade:SetDuration(0.7)
    glow.pulse = pulse
    glow:Hide()
end

local function makeBanner(frame)
    banner = CreateFrame("Frame", nil, frame)
    banner:SetSize(520, 22)
    banner:SetPoint("BOTTOM", frame, "TOP", 0, 4)
    local bg = banner:CreateTexture(nil, "BACKGROUND")
    bg:SetAllPoints(); bg:SetColorTexture(0.05, 0.08, 0.12, 0.85)
    banner.text = banner:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    banner.text:SetPoint("CENTER")
    banner:Hide()
end

function ns.updateTalentHighlight()
    local frame = talentsFrame()
    if not frame or not call(frame.IsVisible, frame) then
        if glow then glow:Hide(); glow.pulse:Stop() end
        if banner then banner:Hide() end
        return
    end
    if not banner then makeBanner(frame) end
    local status, state = ns.talentPlanState()
    if status == "none" then banner:Hide() else
        banner.text:SetText("|cffd6aa5aFCC|r  " .. ns.talentPlanSummary(status, state))
        banner:SetWidth(math.max(260, (banner.text:GetStringWidth() or 400) + 24))
        banner:Show()
    end
    local button = status == "ok" and state.next and #state.plan.offPlan == 0 and buttonFor(frame, state.next.nodeID)
    if not button then
        if glow then glow:Hide(); glow.pulse:Stop() end
        return
    end
    if not glow then makeGlow() end
    glow:SetParent(button)
    glow:ClearAllPoints()
    glow:SetPoint("TOPLEFT", button, "TOPLEFT", -4, 4)
    glow:SetPoint("BOTTOMRIGHT", button, "BOTTOMRIGHT", 4, -4)
    glow:SetFrameLevel((call(button.GetFrameLevel, button) or 1) + 10)
    glow:Show()
    if not glow.pulse:IsPlaying() then glow.pulse:Play() end
end

local function startTicker()
    if ticker or type(C_Timer) ~= "table" or type(C_Timer.NewTicker) ~= "function" then return end
    -- The talent window reuses its buttons as it redraws, so the glow follows it while open.
    ticker = C_Timer.NewTicker(0.5, ns.updateTalentHighlight)
end

local function stopTicker()
    if ticker then ticker:Cancel(); ticker = nil end
    ns.updateTalentHighlight()
end

function ns.hookTalentFrame()
    local frame = talentsFrame()
    if hooked or not frame or type(frame.HookScript) ~= "function" then return end
    hooked = true
    frame:HookScript("OnShow", function() ns.updateTalentHighlight(); startTicker() end)
    frame:HookScript("OnHide", stopTicker)
    if call(frame.IsVisible, frame) then ns.updateTalentHighlight(); startTicker() end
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
        pcall(events.RegisterEvent, events, "PLAYER_LEVEL_UP")
        pcall(events.RegisterEvent, events, "PLAYER_REGEN_ENABLED")
        events:SetScript("OnEvent", function(_, event, arg)
            if event == "ADDON_LOADED" and arg == "Blizzard_PlayerSpells" then ns.hookTalentFrame()
            elseif event == "PLAYER_LOGIN" then ns.hookTalentFrame()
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
