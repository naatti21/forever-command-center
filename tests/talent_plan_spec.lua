-- Run from repository root: lua5.1 tests/talent_plan_spec.lua
local base = "addon/ForeverCommandCenter/"
local ns = {}
local function equal(a, b, what) assert(a == b, (what or "") .. ": " .. tostring(a) .. " ~= " .. tostring(b)) end

-- Minimal frame stub: enough for the highlight to attach, pulse and hide.
local created = {}
local function widget(kind)
    local w = {kind=kind, shown=false, points={}, scripts={}, hooks={}}
    function w:Show() self.shown = true end
    function w:Hide() self.shown = false end
    function w:IsShown() return self.shown end
    function w:IsVisible() return self.shown and (not self.parent or self.parent:IsVisible()) end
    function w:SetParent(p) self.parent = p end
    function w:GetParent() return self.parent end
    function w:SetPoint(...) self.points[#self.points + 1] = {...} end
    function w:ClearAllPoints() self.points = {} end
    function w:SetAllPoints() end
    function w:SetSize() end
    function w:SetWidth() end
    function w:SetHeight() end
    function w:SetFrameLevel(n) self.level = n end
    function w:GetFrameLevel() return self.level or 1 end
    function w:SetColorTexture() end
    function w:SetText(t) self.text = t end
    function w:GetStringWidth() return 300 end
    function w:RegisterEvent(e) self.events = self.events or {}; self.events[e] = true end
    function w:SetScript(k, f) self.scripts[k] = f end
    function w:HookScript(k, f) self.hooks[k] = f end
    function w:CreateTexture() return widget("Texture") end
    function w:CreateFontString() return widget("FontString") end
    function w:CreateAnimationGroup()
        local g = {playing=false}
        function g:SetLooping() end
        function g:CreateAnimation() return {SetFromAlpha=function() end, SetToAlpha=function() end, SetDuration=function() end} end
        function g:Play() self.playing = true end
        function g:Stop() self.playing = false end
        function g:IsPlaying() return self.playing end
        return g
    end
    created[#created + 1] = w
    return w
end
function CreateFrame(kind, _, parent) local w = widget(kind); w.parent = parent; return w end

assert(loadfile(base .. "TalentTrees.lua"))("ForeverCommandCenter", ns)
assert(loadfile(base .. "TalentPlan.lua"))("ForeverCommandCenter", ns)
local events = created[1]
assert(events.events.ADDON_LOADED and events.events.PLAYER_LEVEL_UP)

-- Pick order: the same cases as tests/test_talent_plan.cjs.
for _, c in ipairs(dofile("tests/fixtures/talent-order.lua")) do
    local trees = ns.talentTrees[c.class].trees
    local want = assert(ns.talentPlanDecode(trees, c.want), c.want)
    local have = c.have ~= "" and assert(ns.talentPlanDecode(trees, c.have)) or nil
    local plan = ns.talentPlanOrder(trees, want, have)
    local seq = {}
    for _, s in ipairs(plan.steps) do seq[#seq + 1] = s.tree .. "." .. s.index end
    equal(table.concat(seq, " "), c.order, c.class .. " " .. c.want)
    equal(#plan.offPlan, c.offPlan, "offPlan")
    equal(plan.blocked, c.blocked, "blocked")
end
local druid = ns.talentTrees.DRUID.trees
assert(not ns.talentPlanDecode(druid, "9-9-9"))
assert(not ns.talentPlanDecode(druid, "1-1-1-1"))
assert(not ns.talentPlanDecode(druid, "0500220000000000000-5-5"))

-- Live ranks: the game's nodes matched by definition id (Ferocity 134399), staged ranks counted.
function UnitClass() return "Druid", "DRUID" end
function InCombatLockdown() return false end
local nodes = {
    [501] = {currentRank=5, activeRank=5, activeEntry={entryID=901}},     -- Ferocity
    [502] = {currentRank=1, activeRank=0, entryIDs={902}},                -- Furor, one staged click
    [503] = {currentRank=0, activeRank=0, entryIDs={903}},                -- Feral Swiftness
}
local defs = {[901]=134399, [902]=134400, [903]=134404}
C_ClassTalents = {GetActiveConfigID=function() return 77 end}
C_Traits = {
    GetConfigInfo=function() return {treeIDs={1}} end,
    GetTreeNodes=function() return {501, 502, 503} end,
    GetNodeInfo=function(_, id) return nodes[id] end,
    GetEntryInfo=function(_, entry) return {definitionID=defs[entry]} end,
    GetDefinitionInfo=function() return {} end,
}
local have, ids = ns.liveTalentRanks(druid)
equal(have[2][1], 5); equal(have[2][2], 1); equal(ids[2][3], 503)

-- A plan from the app: Furor is started, so it is finished before Feral Swiftness.
FCCPersonalDB = {simBuild={talents="-5520", class="DRUID", context="Talent plan", metric=""}}
local status, state = ns.talentPlanState()
equal(status, "ok")
equal(state.next.name, "Furor"); equal(state.next.rank, 2); equal(state.next.nodeID, 502)
equal(ns.talentPlanSummary(status, state), "Next talent: Furor 2/5 (Feral Combat)")
FCCPersonalDB.simBuild.class = "MAGE"
status, state = ns.talentPlanState()
equal(status, "class"); assert(ns.talentPlanSummary(status, state):find("for mage", 1, true))
FCCPersonalDB.simBuild = {talents="-0520", class="DRUID", context="x", metric=""}
status, state = ns.talentPlanState()
assert(ns.talentPlanSummary(status, state):find("Respec needed: Ferocity has 5", 1, true))

-- The game's talent window: the glow goes on the button for the next node and follows redraws.
FCCPersonalDB.simBuild = {talents="-5520", class="DRUID", context="Talent plan", metric=""}
local buttons = {[502]=widget("Button"), [503]=widget("Button")}
local talents = widget("Frame")
function talents:GetTalentButtonByNodeID(id) return buttons[id] end
PlayerSpellsFrame = widget("Frame"); PlayerSpellsFrame.TalentsFrame = talents
talents.parent = PlayerSpellsFrame
local ticks = 0
C_Timer = {NewTicker=function(_, fn) ticks = ticks + 1; return {Cancel=function() end, fn=fn} end, After=function(_, fn) fn() end}
events.scripts.OnEvent(events, "ADDON_LOADED", "Blizzard_PlayerSpells")
assert(talents.hooks.OnShow and talents.hooks.OnHide)
PlayerSpellsFrame:Show(); talents:Show()
talents.hooks.OnShow()
equal(ticks, 1)
local glow
for _, w in ipairs(created) do if w.parent == buttons[502] and w.kind == nil then glow = w end end
glow = glow or (function() for _, w in ipairs(created) do if w.parent == buttons[502] then return w end end end)()
assert(glow and glow.shown, "glow on Furor")
nodes[502].currentRank = 5   -- Furor bought to 5: the next pick is Feral Swiftness
ns.updateTalentHighlight()
equal(glow.parent, buttons[503])
talents:Hide(); talents.hooks.OnHide()
assert(not glow.shown)

-- The chat line on a level up.
local lines = {}
local realPrint = print
print = function(s) lines[#lines + 1] = s end
nodes[502].currentRank = 1
events.scripts.OnEvent(events, "PLAYER_LEVEL_UP", 22)
print = realPrint
assert(lines[1] and lines[1]:find("Next talent: Furor 2/5", 1, true), lines[1])

-- Talented (Legacy) gives points from level 5: announce then when the game reports unspent points.
assert(ns.hasTalentPointsAt(10)); assert(not ns.hasTalentPointsAt(4)); assert(ns.hasTalentPointsAt(6))
function UnitCharacterPoints() return 0 end
assert(not ns.hasTalentPointsAt(6))
function UnitCharacterPoints() return 1 end
assert(ns.hasTalentPointsAt(6))
UnitCharacterPoints = nil

-- Combat: nothing is read; with snapshot rows they are used, without them nothing is guessed.
function InCombatLockdown() return true end
equal(ns.liveTalentRanks(druid), nil)
status, state = ns.talentPlanState()
equal(status, "unread"); assert(ns.talentPlanSummary(status, state):find("in combat", 1, true))
lines = {}
print = function(s) lines[#lines + 1] = s end
events.scripts.OnEvent(events, "PLAYER_LEVEL_UP", 23)
equal(#lines, 0)
function InCombatLockdown() return false end
events.scripts.OnEvent(events, "PLAYER_REGEN_ENABLED")
print = realPrint
assert(lines[1] and lines[1]:find("Next talent: Furor 2/5", 1, true), tostring(lines[1]))
function InCombatLockdown() return true end
status, state = ns.talentPlanState(nil, {{spellID=16934, rank=5}})
equal(state.next.name, "Feral Swiftness"); equal(state.next.rank, 1); equal(state.next.nodeID, nil)
print("FCC talent plan Lua tests passed")
