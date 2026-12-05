local Advisor = {}
FCCAdvisor = Advisor

local function hex(text, length)
    if not text or #text > length*2 or #text%2 ~= 0 or text:find("[^0-9a-f]") then return nil end
    local decoded = text:gsub("..", function(pair) return string.char(tonumber(pair,16)) end)
    if decoded:find("[%z\1-\31\127|]") then return nil end
    return decoded
end

function Advisor.validate(packet, identity, build, now, previous)
    if type(packet)~="string" or #packet>4000 or not identity or not identity.realm or not build then return nil end
    local signature, body = packet:match("^FCC1:(%d+):(.+)$")
    if not signature or body:find("[^a-zA-Z0-9.,;]") then return nil end
    local sum=1
    for i=1,#body do sum=(sum*33+body:byte(i))%65521 end
    if sum~=tonumber(signature) then return nil end
    local fields={}
    for field in (body..";"):gmatch("(.-);") do fields[#fields+1]=field end
    if #fields<5 or #fields>7 or hex(fields[1],256)~=identity.key or fields[2]~=build or fields[3]~="M005" then return nil end
    local timestamp = fields[4]:match("^%d+$") and tonumber(fields[4])
    if not timestamp or timestamp<now-86400 or timestamp>now+300 or (previous and previous.timestamp>timestamp) then return nil end
    local rows, seen = {}, {}
    for i=5,#fields do
        local id,kind,name,reason=fields[i]:match("^(%d+),(%a+),([a-f0-9]+),([a-f0-9]+)$")
        id=tonumber(id)
        name,reason=hex(name,140),hex(reason,220)
        if not id or not name or not reason or id>2147483647 or
            not ((kind=="talent" and id==0) or ((kind=="item" or kind=="equip") and id>0)) or
            (id>0 and seen[id]) then return nil end
        seen[id]=true
        rows[#rows+1]={itemID=id, kind=kind, name=name, reason=reason}
    end
    return {timestamp=timestamp,gameBuild=build,researchVersion=fields[3],rows=rows}
end

local function currentBuild()
    if type(GetBuildInfo)~="function" then return end
    local ok, version, build=pcall(GetBuildInfo)
    if not ok or (issecretvalue and (issecretvalue(version) or issecretvalue(build))) then return end
    if type(version)=="string" and type(build)=="string" then return version.."."..build end
end

local function now() return (type(time)=="function" and time()) or 0 end
local function message(text) print("FCC Advisor · "..text) end
local active

function Advisor.import(packet, identity)
    if type(FCCDB)~="table" or FCCDB.schemaVersion~=2 or type(FCCDB.characters)~="table" then return false end
    local packages=type(FCCDB.advisor)=="table" and FCCDB.advisor or {}
    local data=Advisor.validate(packet,identity,currentBuild(),now(),identity and packages[identity.key])
    if not data then return false end
    packages[identity.key]=data
    FCCDB.advisor=packages
    active=data
    return true
end

local function fresh()
    return active and active.timestamp>=now()-86400 and active.gameBuild==currentBuild()
end

function Advisor.setCharacter(identity)
    active=identity and type(FCCDB)=="table" and type(FCCDB.advisor)=="table" and FCCDB.advisor[identity.key]
    if type(active)~="table" or type(active.timestamp)~="number" or type(active.rows)~="table" then active=nil end
end

local function show(identity, mode)
    Advisor.setCharacter(identity)
    if not fresh() then message("Suositus puuttuu tai on vanhentunut."); return end
    for _,r in ipairs(active.rows) do
        if mode=="advisor" or (mode=="talents" and r.kind=="talent") or (mode=="dungeons" and r.itemID>0) then
            local prefix=r.kind=="equip" and "Harkitse varustamista" or (r.kind=="talent" and "Talent" or "Target item")
            message(prefix.." · "..r.name.." · "..r.reason)
        end
    end
end

local function prompt(identity)
    if not identity or not StaticPopupDialogs or not StaticPopup_Show then message("Import-näkymä ei ole käytettävissä."); return end
    StaticPopupDialogs.FCC_ADVISOR_IMPORT = {
        text="Liitä FCC Appin Advisor-paketti", button1=ACCEPT, button2=CANCEL,
        hasEditBox=true, maxLetters=4000, timeout=0, hideOnEscape=true, whileDead=true,
        OnAccept=function(dialog)
            local edit=dialog.editBox or dialog.EditBox
            if edit and Advisor.import(edit:GetText(),identity) then show(identity,"advisor")
            else message("Paketti hylättiin. Aiempi paketti säilyi.") end
        end,
    }
    StaticPopup_Show("FCC_ADVISOR_IMPORT")
end

function Advisor.command(msg, identity)
    if type(msg)~="string" then return false end
    local command=msg:match("^%s*(%a+)")
    if command=="advisor" or command=="talents" or command=="dungeons" then show(identity,command)
    elseif command=="import" then prompt(identity)
    elseif command=="tooltips" and type(FCCDB)=="table" and FCCDB.schemaVersion==2 then
        FCCDB.advisorTooltips = FCCDB.advisorTooltips == false
        message(FCCDB.advisorTooltips and "Tooltipit näkyvät." or "Tooltipit piilotettu.")
    else return false end
    return true
end

if TooltipDataProcessor and Enum and Enum.TooltipDataType and TooltipDataProcessor.AddTooltipPostCall then
    TooltipDataProcessor.AddTooltipPostCall(Enum.TooltipDataType.Item,function(tooltip,data)
        if not fresh() or not FCCDB or FCCDB.advisorTooltips==false or (issecretvalue and issecretvalue(data)) or type(data)~="table" then return end
        local id=data.id
        if (issecretvalue and issecretvalue(id)) or type(id)~="number" then return end
        for _,r in ipairs(active.rows) do
            if r.itemID==id then tooltip:AddLine("FCC · Target item",0.76,0.87,0.60); return end
        end
    end)
end
