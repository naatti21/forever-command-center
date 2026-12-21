local _, ns = ...
if not ns then return end

-- The addon's look in one place: colors, FCC's own glyphs (tools/build_addon_media.py) and the few controls
-- every view is built from. Views ask for a control here instead of styling frames themselves.
local ui = {}
ns.ui = ui

ui.WHITE = "Interface\\Buttons\\WHITE8X8"
ui.color = {
    bg={0.043, 0.063, 0.102, 0.98}, header={0.078, 0.112, 0.176, 1}, panel={0.082, 0.114, 0.173, 0.95}, field={0.02, 0.03, 0.055, 0.9},
    edge={0.2, 0.245, 0.325, 1}, gold={0.898, 0.761, 0.482}, onGold={0.06, 0.08, 0.12}, text={0.945, 0.945, 0.92},
    dim={0.72, 0.77, 0.84}, muted={0.54, 0.6, 0.69}, done={0.42, 0.83, 0.62}, rested={0.45, 0.62, 0.94}, xp={0.6, 0.4, 0.9}, warn={0.98, 0.7, 0.35},
}
local C = ui.color

function ui.media(name)
    return "Interface\\AddOns\\ForeverCommandCenter\\Media\\" .. name .. ".tga"
end

-- Wraps text in a palette color.
function ui.paint(name, text)
    local c = C[name]
    return string.format("|cff%02x%02x%02x%s|r", c[1] * 255 + 0.5, c[2] * 255 + 0.5, c[3] * 255 + 0.5, text)
end

function ui.flat(frame, color, edge)
    if not frame.SetBackdrop then return end
    frame:SetBackdrop({bgFile=ui.WHITE, edgeFile=ui.WHITE, edgeSize=1})
    frame:SetBackdropColor(unpack(color or C.panel))
    frame:SetBackdropBorderColor(unpack(edge or C.edge))
end

function ui.glyph(parent, name, size, color, layer)
    local t = parent:CreateTexture(nil, layer or "ARTWORK")
    t:SetSize(size, size)
    if name then t:SetTexture(ui.media(name)) end
    if color then t:SetVertexColor(unpack(color)) end
    return t
end

function ui.highlight(button, alpha)
    button:SetHighlightTexture(ui.WHITE)
    local hl = button.GetHighlightTexture and button:GetHighlightTexture()
    if hl and hl.SetVertexColor then hl:SetVertexColor(1, 1, 1, alpha or 0.07) end
end

-- Hover help: every header control says what a click does.
function ui.tip(frame, title, text)
    frame:SetScript("OnEnter", function(self)
        if not GameTooltip then return end
        GameTooltip:SetOwner(self, "ANCHOR_BOTTOM")
        GameTooltip:SetText(title, 1, 0.82, 0)
        if text then GameTooltip:AddLine(text, 0.9, 0.9, 0.9, true) end
        GameTooltip:Show()
    end)
    frame:SetScript("OnLeave", function() if GameTooltip then GameTooltip:Hide() end end)
end

-- A small button. SetActive lights it, so the same control serves as an action, a filter and a choice.
function ui.button(parent, label, width)
    local b = CreateFrame("Button", nil, parent, "BackdropTemplate")
    b:SetSize(width or 80, 24)
    ui.flat(b, C.panel, C.edge)
    b.label = b:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
    b.label:SetPoint("CENTER", 0, 0)
    b.SetText = function(self, text) self.label:SetText(text) end
    b.SetActive = function(self, on)
        ui.flat(self, on and {C.gold[1], C.gold[2], C.gold[3], 0.16} or C.panel, on and C.gold or C.edge)
        self.label:SetTextColor(unpack(on and C.gold or C.dim))
    end
    b:SetActive(false)
    b:SetText(label or "")
    ui.highlight(b)
    return b
end

function ui.iconButton(parent, name, size)
    local b = CreateFrame("Button", nil, parent)
    b:SetSize(size or 24, size or 24)
    b.icon = ui.glyph(b, name, 14, C.dim)
    b.icon:SetPoint("CENTER", 0, 0)
    ui.highlight(b, 0.1)
    return b
end

-- A main tab: glyph and label over a gold line while it is open.
function ui.tab(parent, glyph, label, width)
    local b = CreateFrame("Button", nil, parent)
    b:SetSize(width, 30)
    b.icon = ui.glyph(b, glyph, 14)
    b.icon:SetPoint("LEFT", 9, 0)
    b.label = b:CreateFontString(nil, "OVERLAY", "GameFontNormal")
    b.label:SetPoint("LEFT", b.icon, "RIGHT", 6, 0)
    b.label:SetText(label)
    b.line = b:CreateTexture(nil, "ARTWORK")
    b.line:SetPoint("BOTTOMLEFT", 0, 0); b.line:SetPoint("BOTTOMRIGHT", 0, 0); b.line:SetHeight(2)
    b.line:SetColorTexture(C.gold[1], C.gold[2], C.gold[3], 1)
    b.SetActive = function(self, on)
        self.line:SetShown(on)
        self.icon:SetVertexColor(unpack(on and C.gold or C.muted))
        self.label:SetTextColor(unpack(on and C.text or C.muted))
    end
    ui.highlight(b, 0.05)
    return b
end

-- Round picture with a ring: the class icon in the window, the Briefing and on the minimap.
function ui.portrait(parent, size)
    local f = CreateFrame("Frame", nil, parent)
    f:SetSize(size, size)
    f.icon = f:CreateTexture(nil, "ARTWORK")
    f.icon:SetPoint("TOPLEFT", 1, -1); f.icon:SetPoint("BOTTOMRIGHT", -1, 1)
    local mask = f.CreateMaskTexture and f:CreateMaskTexture()
    if mask and f.icon.AddMaskTexture then
        mask:SetAllPoints(f.icon)
        mask:SetTexture(ui.media("disc"), "CLAMPTOBLACKADDITIVE", "CLAMPTOBLACKADDITIVE")
        f.icon:AddMaskTexture(mask)
    end
    f.ring = f:CreateTexture(nil, "OVERLAY")
    f.ring:SetAllPoints(f)
    f.ring:SetTexture(ui.media("ring"))
    f.ring:SetVertexColor(unpack(C.gold))
    return f
end

function ui.searchBox(parent, width, hint)
    local e = CreateFrame("EditBox", nil, parent, "BackdropTemplate")
    e:SetSize(width, 24)
    e:SetAutoFocus(false)
    e:SetFontObject("GameFontHighlightSmall")
    if e.SetTextInsets then e:SetTextInsets(24, 8, 0, 0) end
    ui.flat(e, C.field, C.edge)
    local icon = ui.glyph(e, "search", 12, C.muted)
    icon:SetPoint("LEFT", 7, 0)
    e.hint = e:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
    e.hint:SetPoint("LEFT", 24, 0)
    e.hint:SetText(hint)
    e:SetScript("OnEditFocusGained", function(self) ui.flat(self, C.field, C.gold) end)
    e:SetScript("OnEditFocusLost", function(self) ui.flat(self, C.field, C.edge) end)
    e:SetScript("OnEscapePressed", function(self) self:ClearFocus() end)
    return e
end

-- Soft shadow so the window lifts off the game world: the round shadow's quarters at the corners, its middle
-- stretched along the sides.
function ui.shadow(frame, size)
    local function part(left, right, top, bottom)
        local t = frame:CreateTexture(nil, "BACKGROUND", nil, -8)
        t:SetTexture(ui.media("shadow")); t:SetVertexColor(0, 0, 0, 0.7)
        t:SetTexCoord(left, right, top, bottom)
        return t
    end
    for _, v in ipairs({{"TOP", 0, 0.5, 1}, {"BOTTOM", 0.5, 1, -1}}) do
        for _, h in ipairs({{"LEFT", 0, 0.5, -1}, {"RIGHT", 0.5, 1, 1}}) do
            local t, corner = part(h[2], h[3], v[2], v[3]), v[1] .. h[1]
            t:SetSize(size, size)
            t:SetPoint(corner, frame, corner, h[4] * size, v[4] * size)
        end
        local t = part(0.49, 0.51, v[2], v[3])
        t:SetHeight(size)
        t:SetPoint((v[1] == "TOP" and "BOTTOM" or "TOP") .. "LEFT", frame, v[1] .. "LEFT", 0, 0)
        t:SetPoint((v[1] == "TOP" and "BOTTOM" or "TOP") .. "RIGHT", frame, v[1] .. "RIGHT", 0, 0)
    end
    for _, h in ipairs({{"LEFT", 0, 0.5, "RIGHT"}, {"RIGHT", 0.5, 1, "LEFT"}}) do
        local t = part(h[2], h[3], 0.49, 0.51)
        t:SetWidth(size)
        t:SetPoint("TOP" .. h[4], frame, "TOP" .. h[1], 0, 0); t:SetPoint("BOTTOM" .. h[4], frame, "BOTTOM" .. h[1], 0, 0)
    end
end

-- Thin scrollbar beside a ScrollFrame, hidden while everything fits. The wheel works over the whole list; with
-- nothing to scroll it calls `flip` with 1 (down) or -1 (up).
function ui.scrollBar(scroll, parent, flip)
    local bar = CreateFrame("Slider", nil, parent)
    bar:SetWidth(6)
    if bar.EnableMouse then bar:EnableMouse(true) end
    bar:SetPoint("TOPLEFT", scroll, "TOPRIGHT", 6, 0); bar:SetPoint("BOTTOMLEFT", scroll, "BOTTOMRIGHT", 6, 0)
    local track = bar:CreateTexture(nil, "BACKGROUND")
    track:SetAllPoints(bar); track:SetColorTexture(1, 1, 1, 0.05)
    local thumb = bar:CreateTexture(nil, "ARTWORK")
    thumb:SetSize(6, 40); thumb:SetColorTexture(C.muted[1], C.muted[2], C.muted[3], 0.8)
    if bar.SetOrientation then bar:SetOrientation("VERTICAL") end
    if bar.SetObeyStepOnDrag then bar:SetObeyStepOnDrag(false) end
    bar:SetThumbTexture(thumb)
    bar.offset, bar.range = 0, 0
    bar:SetMinMaxValues(0, 0)
    bar:SetScript("OnValueChanged", function(self, value)
        self.offset = value
        scroll:SetVerticalScroll(value)
    end)
    function bar:Go(value)
        value = math.max(0, math.min(self.range, value))
        self.offset = value
        scroll:SetVerticalScroll(value)
        self:SetValue(value)
    end
    -- Call after the content changed: its height and the visible height.
    function bar:Fit(total, visible)
        -- A few pixels over is only the space under the last row.
        self.range = total - visible > 8 and total - visible or 0
        local offset = self.offset
        self:SetMinMaxValues(0, self.range)
        thumb:SetHeight(math.max(28, visible * visible / math.max(total, visible)))
        self:SetShown(self.range > 0)
        self:Go(offset)
    end
    if scroll.EnableMouseWheel then scroll:EnableMouseWheel(true) end
    scroll:SetScript("OnMouseWheel", function(_, delta)
        if bar.range > 0 then bar:Go(bar.offset - delta * 60) elseif flip then flip(delta > 0 and -1 or 1) end
    end)
    return bar
end
