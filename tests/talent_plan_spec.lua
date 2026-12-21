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
    function w:SetTexture(t) if t == "missing" then return false end; self.texture = t; return true end
    function w:SetTexCoord() end
    function w:SetBlendMode() end
    function w:SetTextColor() end
    function w:SetVertexColor() end
    function w:SetHighlightTexture() end
    function w:SetShown(on) self.shown = on end
    function w:SetJustifyH() end
    function w:SetClampedToScreen() end
    function w:GetStringHeight() return 12 end
    function w:GetWidth() return 250 end
    function w:GetRight() return 900 end
    function w:GetLeft() return 100 end
    function w:GetEffectiveScale() return 1 end
    function w:SetText(t) self.text = t end
    function w:GetText() return self.text end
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
assert(loadfile(base .. "Style.lua"))("ForeverCommandCenter", ns)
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

-- The game's talent window: gold glow and number 1 on the next talent, number 2 on the one after,
-- dimmed talents outside the plan, a panel with the next picks, and a record for the app.
FCCPersonalDB = {schemaVersion=1, ui={}, simBuild={talents="-5520", class="DRUID", context="Talent plan", metric=""}}
FCCDB = {schemaVersion=2, characters={}}
ns.characterIdentity = function() return {key="realm:4:Testname:4:AnnaBear", legacyKey="name:4:AnnaBear"} end
ns.gameBuild = function() return "1.60.1.71346" end
function GetSpellTexture(id) return "icon-" .. id end
nodes[504] = {currentRank=0, activeRank=0, entryIDs={904}}                -- Feral Instinct: not in the plan
defs[904] = 134401
local treeNodes = {501, 502, 503, 504}
C_Traits.GetTreeNodes = function() return treeNodes end
local buttons = {[501]=widget("Button"), [502]=widget("Button"), [503]=widget("Button"), [504]=widget("Button")}
local talents = widget("Frame")
local function nodeButtons()
    local list = {}
    for id, b in pairs(buttons) do b.GetNodeID = function() return id end; list[#list + 1] = b end
    return list
end
-- The real window enumerates its pooled buttons; GetTalentButtonByNodeID is the fallback.
function talents:EnumerateAllTalentButtons() local list, k = nodeButtons(), 0; return function() k = k + 1; return list[k] end end
PlayerSpellsFrame = widget("Frame"); PlayerSpellsFrame.TalentsFrame = talents
talents.parent = PlayerSpellsFrame
for _, b in pairs(buttons) do b.parent = talents; b.shown = true end
local ticks = 0
C_Timer = {NewTicker=function(_, fn) ticks = ticks + 1; return {Cancel=function() end, fn=fn} end, After=function(_, fn) fn() end}
events.scripts.OnEvent(events, "ADDON_LOADED", "Blizzard_PlayerSpells")
assert(talents.hooks.OnShow and talents.hooks.OnHide and PlayerSpellsFrame.hooks.OnShow)
PlayerSpellsFrame:Show(); talents:Show()
talents.hooks.OnShow()
equal(ticks, 1)
local function markerOn(button)
    for _, w in ipairs(created) do if w.parent == button and w.dim and w.shown then return w end end
end
local m = assert(markerOn(buttons[502]), "marker on Furor")
assert(m.glow and m.glow.shown and m.pulse:IsPlaying(), "Furor glows")
equal(m.badge.text.text, "1"); assert(m.badge.shown and not m.dim.shown)
local second = assert(markerOn(buttons[503]), "marker on Feral Swiftness")
equal(second.badge.text.text, "2"); assert(not second.glow.shown)
assert(markerOn(buttons[504]).dim.shown, "Feral Instinct is dimmed")
equal(markerOn(buttons[501]), nil)  -- Ferocity is done: the game's own art shows it
local panel
for _, w in ipairs(created) do if w.rows then panel = w end end
assert(panel and panel.shown, "panel")
equal(panel.title.text, "FCC: Talent plan")
equal(panel.rows[1].name.text, "Furor  2-5/5"); equal(panel.rows[1].icon.texture, "icon-17056")
equal(panel.rows[2].name.text, "Feral Swiftness  1-2/2")
local check = FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"]
equal(check.status, "ok"); equal(check.next, "Furor 2/5"); equal(check.nextShown, true)
equal(check.matched, 4); equal(check.buttons, 4); equal(check.marked, 3); equal(check.plan, "-552-")
equal(check.gameBuild, "1.60.1.71346"); equal(check.offPlan, 0)
-- Without EnumerateAllTalentButtons the window is asked node by node.
talents.EnumerateAllTalentButtons = nil
function talents:GetTalentButtonByNodeID(id) return buttons[id] end
nodes[502].currentRank = 5   -- Furor bought to 5: the next pick is Feral Swiftness
ns.updateTalentHighlight()
m = assert(markerOn(buttons[503])); equal(m.badge.text.text, "1"); assert(m.glow.shown)
equal(markerOn(buttons[502]), nil)
-- Marks off: only the next pick keeps its glow.
FCCPersonalDB.ui.talentMarks = false
ns.updateTalentHighlight()
equal(markerOn(buttons[504]), nil); assert(markerOn(buttons[503]).glow.shown)
equal(panel.toggle.label.text, "Show marks")
panel.toggle.scripts.OnClick()
equal(FCCPersonalDB.ui.talentMarks, true); assert(markerOn(buttons[504]))
-- The next pick in a tree the window does not show: the panel says where it is.
buttons[503].shown = false
ns.updateTalentHighlight()
equal(FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"].nextShown, false)
assert(panel.note.text:find("in the Feral Combat tree", 1, true), panel.note.text)
buttons[503].shown = true
-- A client difference that raises an error hides the marks and is recorded, never thrown.
local realGroups = ns.talentPlanGroups
ns.talentPlanGroups = function() error("boom") end
ns.updateTalentHighlight()
ns.talentPlanGroups = realGroups
equal(FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"].status, "error")
assert(FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"].error:find("boom", 1, true))
assert(not panel.shown and not markerOn(buttons[503]))
-- Talents the game renumbered: found by spell id, then by spell name.
local realDefs = C_Traits.GetEntryInfo
C_Traits.GetEntryInfo = function(_, entry) return {definitionID=entry + 5000} end
C_Traits.GetDefinitionInfo = function(def) return {spellID=def == 5902 and 17056 or 900000 + def} end
C_Spell = {GetSpellName=function(id) return id == 905903 and "FERAL SWIFTNESS" or nil end}
local liveRanks, liveIds, read = ns.liveTalentRanks(druid)
equal(liveIds[2][2], 502); equal(liveIds[2][3], 503); equal(read.matched, 2); equal(read.nodes, 4)
C_Spell = nil
C_Traits.GetEntryInfo = function() return {definitionID=1} end
C_Traits.GetDefinitionInfo = function() return {} end
local st = ns.talentPlanState()
equal(st, "nomatch")
ns.updateTalentHighlight()
assert(panel.shown and panel.sub.text:find("does not recognise", 1, true))
equal(FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"].status, "nomatch")
C_Traits.GetEntryInfo = realDefs
C_Traits.GetDefinitionInfo = function() return {} end
-- Points outside the plan: red edge, no gold next pick, and the record says a respec is needed.
nodes[504].currentRank = 1
ns.updateTalentHighlight()
equal(FCCDB.talentWindow["realm:4:Testname:4:AnnaBear"].offPlan, 1)
local furorMark, instinctMark = markerOn(buttons[502]), markerOn(buttons[504])
assert(not (furorMark and furorMark.glow.shown) and instinctMark and not instinctMark.dim.shown, "red edge, no glow")
nodes[504].currentRank = 0
nodes[502].currentRank = 1
talents:Hide(); talents.hooks.OnHide()
assert(not panel.shown and not markerOn(buttons[502]))

-- Plans from the desktop app (AppPlans.lua): the newest one for this character replaces the plan in use.
assert(loadfile(base .. "AppPlans.lua"))("ForeverCommandCenter", ns)
equal(#ns.appPlans, 0)
function ns.parseSimBuild(text)
    local ctx, c, t = text:match("^FCCSIM1;ctx=(.-);c=(%u+);t=([%d%-]+)$")
    return ctx and {talents=t, class=c, context=ctx, metric="", ranks={}} or nil
end
local saved, realPrint = {}, print
print = function(s) saved[#saved + 1] = s end
ns.appPlans = {
    {k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-5502", l="Bear; leveling", s=2000},
    {k="realm:4:Testname:4:AnnaBear", c="MAGE", t="05", l="Wrong class", s=3000},
    {k="realm:4:Other:4:AnnaBear", c="DRUID", t="-55", l="Someone else", s=4000},
}
FCCPersonalDB.simBuild.importedAt = 1000
equal(ns.applyAppPlan(), "loaded")
equal(FCCPersonalDB.simBuild.talents, "-5502"); equal(FCCPersonalDB.simBuild.context, "Bear  leveling")
equal(FCCPersonalDB.simBuild.appSavedAt, 2000)
assert(saved[1]:find("Talent plan from the app: Bear  leveling", 1, true))
equal(ns.applyAppPlan(), "current")
-- A plan pasted in game later than the app's stays.
FCCPersonalDB.simBuild = {talents="-5", class="DRUID", context="Pasted", metric="", importedAt=2500}
equal(ns.applyAppPlan(), "current"); equal(FCCPersonalDB.simBuild.talents, "-5")
-- "Remove the talent plan" in game keeps app plans saved before it away; a newer one comes in.
FCCPersonalDB.simBuild, FCCPersonalDB.appPlanRemovedAt = nil, 2450
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-55", l="Before removal", s=2400}}
equal(ns.applyAppPlan(), "current"); equal(FCCPersonalDB.simBuild, nil)
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-55", l="After removal", s=2460}}
equal(ns.applyAppPlan(), "loaded")
FCCPersonalDB.simBuild, FCCPersonalDB.appPlanRemovedAt = {talents="-5", class="DRUID", context="Pasted", metric="", importedAt=2500}, nil
-- A pasted plan equal to an older app plan stays a pasted plan (no app save time is copied onto it).
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-5", l="Same", s=1500}}
equal(ns.applyAppPlan(), "current"); equal(FCCPersonalDB.simBuild.appSavedAt, nil)
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-55", l="Older than the paste", s=2400}}
equal(ns.applyAppPlan(), "current"); equal(FCCPersonalDB.simBuild.talents, "-5")
-- Legacy key (a profile saved before the realm was known).
ns.appPlans = {{k="name:4:AnnaBear", c="DRUID", t="-5501", l="Legacy key", s=3000}}
equal(ns.applyAppPlan(), "loaded"); equal(FCCPersonalDB.simBuild.talents, "-5501")
-- The realm key wins over a newer legacy-key plan.
ns.appPlans = {{k="name:4:AnnaBear", c="DRUID", t="-5502", l="Legacy key", s=3300},
    {k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-5503", l="Own realm", s=3200}}
equal(ns.applyAppPlan(), "loaded"); equal(FCCPersonalDB.simBuild.talents, "-5503")
-- A plan emptied in the app drops the one in use.
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="", l="New plan", s=3400}}
equal(ns.applyAppPlan(), "cleared"); equal(FCCPersonalDB.simBuild, nil)
equal(ns.applyAppPlan(), "current")
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-5501", l="Again", s=3450}}
equal(ns.applyAppPlan(), "loaded")
-- Without a readable name nothing is imported, not even the only plan for this class.
ns.characterIdentity = function() return nil end
ns.appPlans = {{k="realm:1:X:1:Ab", c="DRUID", t="-5503", l="Only plan", s=3500}}
equal(ns.applyAppPlan(), nil); equal(FCCPersonalDB.simBuild.talents, "-5501")
-- An app plan loaded later than a newer app plan was saved does not block that newer plan.
ns.characterIdentity = function() return {key="realm:4:Testname:4:AnnaBear"} end
FCCPersonalDB.simBuild.importedAt = 99999
ns.appPlans = {{k="realm:4:Testname:4:AnnaBear", c="DRUID", t="-5502", l="Newer", s=3460}}
equal(ns.applyAppPlan(), "loaded"); equal(FCCPersonalDB.simBuild.talents, "-5502")
print = realPrint
ns.characterIdentity = function() return {key="realm:4:Testname:4:AnnaBear"} end
FCCPersonalDB.simBuild = {talents="-5520", class="DRUID", context="Talent plan", metric=""}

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
