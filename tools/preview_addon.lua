-- Offline stand-in for the WoW client's frames: runs the real addon files, resolves anchors and prints a draw
-- list for tools/preview_addon.py. An approximation for reviewing layout, not proof of how the client draws.
-- lua5.1 tools/preview_addon.lua <scene file> <font metrics file> > draw list
local metrics = dofile(arg[2])
local SIZES = {Small=10, Normal=12, Large=16, Huge=20}
local COLORS = {Highlight={1, 1, 1}, Disable={0.5, 0.5, 0.5}, Normal={1, 0.82, 0}}
local LAYERS = {BACKGROUND=1, BORDER=2, ARTWORK=3, OVERLAY=4, HIGHLIGHT=5}
local all, noop = {}, function() end
PREVIEW_ALL = all
local M = {}

local function fontOf(name)
    name = name or "GameFontNormal"
    local size = name:find("Small") and SIZES.Small or name:find("Huge") and SIZES.Huge or name:find("Large") and SIZES.Large or SIZES.Normal
    return size, name:find("Highlight") and COLORS.Highlight or name:find("Disable") and COLORS.Disable or COLORS.Normal
end
local function glyphs(text)
    local out = {}
    for c in text:gmatch("[%z\1-\127\194-\244][\128-\191]*") do out[#out + 1] = c end
    return out
end
local function measure(text, size)
    local w = 0
    for _, c in ipairs(glyphs(text)) do w = w + (metrics[c] or metrics.n) end
    return w * size / 100
end
-- Runs of one color, words kept whole, wrapped at width.
local function layoutText(f, width)
    local lines, color = {{}}, nil
    local x = 0
    local function put(word)
        local w = measure(word, f._size)
        if width and x + w > width and x > 0 and f._wrap ~= false then
            lines[#lines + 1] = {}; x = 0
            word = word:gsub("^ +", ""); w = measure(word, f._size)
        end
        local line = lines[#lines]
        line[#line + 1] = {word, x, color}
        x = x + w; line.w = x
    end
    local text = f._text or ""
    local i = 1
    while i <= #text do
        local rest = text:sub(i)
        local hex = rest:match("^|c%x%x(%x%x%x%x%x%x)")
        if hex then color = hex; i = i + 10
        elseif rest:sub(1, 2) == "|r" then color = nil; i = i + 2
        elseif rest:sub(1, 2) == "||" then put("|"); i = i + 2
        elseif rest:sub(1, 1) == "\n" then lines[#lines + 1] = {}; x = 0; i = i + 1
        else
            local word = rest:match("^ *[^ |\n]+") or rest:match("^ +")
            put(word); i = i + #word
        end
    end
    if f._maxLines then while #lines > f._maxLines do lines[#lines] = nil end end
    if f._wrap == false and width and (lines[1].w or 0) > width then
        -- One line that does not fit ends in an ellipsis, as the client draws it.
        local out, used = {}, measure("...", f._size)
        for _, run in ipairs(lines[1]) do
            local kept = ""
            for _, c in ipairs(glyphs(run[1])) do
                local w = measure(c, f._size)
                if used + w > width then out.full = true; break end
                kept, used = kept .. c, used + w
            end
            out[#out + 1] = {kept .. (out.full and "..." or ""), run[2], run[3]}
            if out.full then break end
        end
        out.w = width; lines = {out}
    end
    return lines
end

local function frac(point)
    local x = point:find("LEFT") and 0 or point:find("RIGHT") and 1 or 0.5
    local y = point:find("TOP") and 0 or point:find("BOTTOM") and 1 or 0.5
    return x, y
end
local rect
local function solve(anchors, size, axis)
    -- anchors: {fraction, position}; two different fractions fix the size.
    local a, b = anchors[1], nil
    for i = 2, #anchors do if anchors[i][1] ~= a[1] then b = anchors[i] end end
    if b then
        local length = (b[2] - a[2]) / (b[1] - a[1])
        return a[2] - a[1] * length, length
    end
    size = size() or 0
    return a[2] - a[1] * size, size
end
function rect(f)
    if f == UIParent then return 0, 0, f._w, f._h end
    if f._solving then error("anchor loop") end
    f._solving = true
    local ax, ay = {}, {}
    for _, p in ipairs(f._points) do
        local rx, ry, rw, rh = rect(p.rel or f._parent)
        local fx, fy = frac(p.point); local gx, gy = frac(p.relPoint)
        ax[#ax + 1] = {fx, rx + gx * rw + p.x}; ay[#ay + 1] = {fy, ry + gy * rh - p.y}
        -- A side point leaves the other axis to the other anchors when there are any.
        ax[#ax].weak = not (p.point:find("LEFT") or p.point:find("RIGHT")); ay[#ay].weak = not (p.point:find("TOP") or p.point:find("BOTTOM"))
    end
    f._solving = nil
    if #ax == 0 then return 0, 0, 0, 0, true end
    local function strong(list)
        local out = {}
        for _, a in ipairs(list) do if not a.weak then out[#out + 1] = a end end
        return #out > 0 and out or {list[1]}
    end
    local x, w = solve(strong(ax), function() return f._w or (f._kind == "font" and (function()
        local most = 0
        for _, l in ipairs(layoutText(f)) do most = math.max(most, l.w or 0) end
        return most
    end)()) end)
    local y, h = solve(strong(ay), function() return f._h or (f._kind == "font" and #layoutText(f, w) * f._size * 1.2) end)
    return x, y, w, h
end

local function new(kind, parent, name)
    local f = setmetatable({_kind=kind, _parent=parent or false, _name=name, _points={}, _scripts={}, _shown=true, _alpha=1}, {__index=function(_, k) return M[k] or (type(k) == "string" and k:find("^%u") and noop) or nil end})
    f._index = #all + 1; all[f._index] = f
    if name then _G[name] = f end
    return f
end
function M:CreateTexture(_, layer, _, sub) local t = new("texture", self); t._layer, t._sub = layer or "ARTWORK", sub or 0; return t end
function M:CreateMaskTexture() return new("mask", self) end
function M:AddMaskTexture() self._round = true end
function M:CreateFontString(_, layer, font)
    local t = new("font", self); t._layer, t._sub = layer or "ARTWORK", 0
    t._size, t._color = fontOf(font); return t
end
function M:SetShadowOffset(x, y) self._flat = x == 0 and y == 0 end
function M:SetFontObject(name) self._size = fontOf(name) end
function M:SetPoint(point, a, b, c, d)
    local p = {point=point, relPoint=point, x=0, y=0}
    if type(a) == "table" then
        p.rel = a
        if type(b) == "string" then p.relPoint, p.x, p.y = b, c or 0, d or 0 else p.x, p.y = b or 0, c or 0 end
    elseif type(a) == "number" then p.x, p.y = a, b or 0 end
    for i, q in ipairs(self._points) do if q.point == point then self._points[i] = p; return end end
    self._points[#self._points + 1] = p
end
function M:SetAllPoints(other) self._points = {}; other = other or self._parent; self:SetPoint("TOPLEFT", other); self:SetPoint("BOTTOMRIGHT", other) end
function M:ClearAllPoints() self._points = {} end
function M:SetSize(w, h) self._w, self._h = w, h end
function M:SetWidth(w) self._w = w end
function M:SetHeight(h) self._h = h end
function M:GetWidth() local _, _, w = rect(self); return w end
function M:GetHeight() local _, _, _, h = rect(self); return h end
function M:GetStringHeight() local _, _, w = rect(self); return #layoutText(self, w) * self._size * 1.2 end
function M:GetStringWidth() local most = 0; for _, l in ipairs(layoutText(self)) do most = math.max(most, l.w or 0) end; return most end
function M:SetText(t)
    if self._kind == "font" then self._text = t ~= nil and tostring(t) or "" else self._value = t or "" end
end
function M:GetText() return self._kind == "font" and self._text or self._value or "" end
function M:SetTextColor(r, g, b) self._color = {r, g, b} end
function M:SetJustifyH(v) self._justify = v end
function M:SetWordWrap(v) self._wrap = v end
function M:SetMaxLines(n) self._maxLines = n end
function M:SetScript(k, v) self._scripts[k] = v end
function M:Show() self._shown = true; if self._scripts.OnShow then self._scripts.OnShow(self) end end
function M:Hide() self._shown = false end
function M:SetShown(v) self._shown = v and true or false end
function M:IsShown() return self._shown end
function M:SetAlpha(a) self._alpha = a end
function M:SetScale() end
function M:GetScale() return 1 end
function M:GetName() return self._name end
function M:SetFrameLevel(n) self._level = n end
function M:GetFrameLevel() return self._level or (self._parent and self._parent:GetFrameLevel() + 1) or 0 end
function M:SetTexture(t) self._file, self._solid = t, nil end
function M:SetColorTexture(r, g, b, a) self._solid, self._file = {r, g, b, a or 1}, nil end
function M:SetVertexColor(r, g, b, a) self._tint = {r, g, b, a or 1} end
function M:SetTexCoord(l, r, t, b) self._coord = {l, r, t, b} end
function M:SetDesaturated(v) self._gray = v end
function M:SetBackdrop(b) self._backdrop = b end
function M:SetBackdropColor(r, g, b, a) self._back = {r, g, b, a or 1} end
function M:SetBackdropBorderColor(r, g, b, a) self._edge = {r, g, b, a or 1} end
function M:SetScrollChild(c) self._child = c; c._points = {}; c:SetPoint("TOPLEFT", self, 0, 0); c._clip = self end
function M:SetVerticalScroll(y) self._offset = y; if self._child then self._child._points = {}; self._child:SetPoint("TOPLEFT", self, 0, y) end end
function M:GetVerticalScroll() return self._offset or 0 end
function M:SetNormalTexture(t) self._normal = self:CreateTexture(nil, "ARTWORK"); self._normal:SetAllPoints(); self._normal:SetTexture(t) end
function M:SetStatusBarTexture() self._bar = self:CreateTexture(nil, "ARTWORK"); self._isBar = true end
function M:SetStatusBarColor(r, g, b, a) self._bar:SetColorTexture(r, g, b, a) end
function M:SetMinMaxValues(a, b) self._min, self._max = a, b end
function M:SetThumbTexture(t) self._thumb = t end
function M:SetValue(v)
    self._val = v
    if not self._thumb then return end
    local _, _, _, h = rect(self)
    self._thumb._points = {}
    self._thumb:SetPoint("TOP", self, "TOP", 0, self._max > 0 and -(h - self._thumb._h) * v / self._max or 0)
end
function M:GetHighlightTexture() return nil end
function CreateFrame(kind, name, parent) return new("frame", parent or UIParent, name) end

UIParent = new("frame"); UIParent:SetSize(720, 552)
Minimap = new("frame", UIParent); Minimap:SetSize(140, 140); Minimap:SetPoint("TOPRIGHT", UIParent, "TOPRIGHT", 900, 0)
UISpecialFrames, SlashCmdList = {}, {}
issecretvalue = function() return false end
function InCombatLockdown() return false end
RAID_CLASS_COLORS = {DRUID={r=1, g=.49, b=.04}, MAGE={r=.25, g=.78, b=.92}, ROGUE={r=1, g=.96, b=.41}, HUNTER={r=.67, g=.83, b=.45}, PRIEST={r=1, g=1, b=1}}
ITEM_QUALITY_COLORS = {[0]={r=.62, g=.62, b=.62}, {r=1, g=1, b=1}, {r=.12, g=1, b=0}, {r=0, g=.44, b=.87}, {r=.64, g=.21, b=.93}}

dofile(arg[1])

local function q(s) return '"' .. tostring(s):gsub('[\\"]', "\\%0"):gsub("\n", "\\n") .. '"' end
local function list(t) local o = {}; for i, v in ipairs(t) do o[i] = string.format("%.4f", v) end; return "[" .. table.concat(o, ",") .. "]" end
local out = {}
for _, f in ipairs(all) do
    local shown, alpha, clip, p = true, 1, nil, f
    while p and p ~= UIParent do
        if not p._shown then shown = false end
        alpha = alpha * p._alpha; clip = clip or p._clip; p = p._parent
    end
    if shown and p == UIParent then
        local owner = f._kind == "frame" and f or f._parent
        local x, y, w, h, loose = rect(f)
        if f._parent and f._parent._isBar and f == f._parent._bar then
            local bar = f._parent
            x, y, w, h = rect(bar); w = w * math.max(0, math.min(1, ((bar._val or 0) - bar._min) / (bar._max - bar._min))); loose = false
        end
        local base = {"\"box\":" .. list({x, y, w, h}), "\"order\":" .. list({owner:GetFrameLevel(), owner._index, LAYERS[f._layer or "BACKGROUND"] or 0, f._sub or -9, f._index}), "\"alpha\":" .. alpha}
        if clip then base[#base + 1] = "\"clip\":" .. list({rect(clip)}) end
        local kind
        if f._kind == "frame" and f._backdrop then
            kind = "backdrop"
            if f._back then base[#base + 1] = "\"fill\":" .. list(f._back) end
            if f._edge then base[#base + 1] = "\"edge\":" .. list(f._edge) end
        elseif f._kind == "texture" and not loose and (f._solid or f._file) and f._layer ~= "HIGHLIGHT" then
            kind = "texture"
            if f._solid then base[#base + 1] = "\"fill\":" .. list(f._solid) else base[#base + 1] = "\"file\":" .. q(f._file) end
            if f._tint then base[#base + 1] = "\"tint\":" .. list(f._tint) end
            if f._coord then base[#base + 1] = "\"coord\":" .. list(f._coord) end
            if f._round then base[#base + 1] = "\"round\":true" end
            if f._gray then base[#base + 1] = "\"gray\":true" end
        elseif f._kind == "font" and f._text and f._text ~= "" and not loose then
            kind = "text"
            if f._flat then base[#base + 1] = "\"flat\":true" end
            local runs = {}
            for i, line in ipairs(layoutText(f, w)) do
                local free = w - (line.w or 0)
                local shift = f._justify == "LEFT" and 0 or f._justify == "RIGHT" and free or free / 2
                for _, run in ipairs(line) do
                    runs[#runs + 1] = "[" .. q(run[1]) .. "," .. (x + shift + run[2]) .. "," .. (y + (i - 1) * f._size * 1.2) .. "," .. q(run[3] or "") .. "]"
                end
            end
            base[#base + 1] = "\"size\":" .. f._size; base[#base + 1] = "\"color\":" .. list(f._color)
            base[#base + 1] = "\"runs\":[" .. table.concat(runs, ",") .. "]"
        end
        if kind then out[#out + 1] = "{\"kind\":\"" .. kind .. "\"," .. table.concat(base, ",") .. "}" end
    end
end
print("[" .. table.concat(out, ",\n") .. "]")
