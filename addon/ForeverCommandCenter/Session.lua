local _, ns = ...
local stateCodes = {p="pending", d="done", f="deferred"}
local kindCodes = {g="Gear target", d="Dungeon target", r="Profession task", c="Checklist"}

local function safeInput(value, limit, required)
    return type(value) == "string" and #value <= limit and
        not value:find("[%z\001-\009\011-\031\127]") and
        (not required or value:match("%S") ~= nil)
end

local function safeDisplay(value)
    return (value:gsub("|", "||"))
end
ns.sessionDisplay = safeDisplay

local function split(value, separator)
    local result = {}
    for part in (value .. separator):gmatch("(.-)" .. separator) do result[#result+1] = part end
    return result
end

local function hex(value, limit, required)
    if #value % 2 ~= 0 or #value > limit * 2 or value:find("[^0-9a-f]") then return end
    local output = value:gsub("..", function(digits) return string.char(tonumber(digits,16)) end)
    if safeInput(output,limit,required) then return output end
end

local function token(value)
    return value and #value > 0 and #value <= 80 and value:match("^[%w._-]+$") ~= nil
end

local function integer(value, low, high)
    if not value or #value > 15 or not value:match("^%d+$") then return end
    local number=tonumber(value)
    if number >= low and number <= high then return number end
end

function ns.parseSession(text)
    if type(text) ~= "string" or #text > 16000 then return end
    local claimed, body=text:match("^FCCSESSION1:(%d+):([%w,;._-]+)$")
    if not claimed then return end
    local expected=integer(claimed,0,65520)
    local sum=1
    for i=1,#body do sum=(sum*33+body:byte(i))%65521 end
    if sum~=expected then return end
    local fields=split(body,";")
    if #fields<8 or #fields>20 or not token(fields[1]) or not token(fields[8]) then return end
    local revision=integer(fields[2],1,2^53-1)
    local id=hex(fields[3],400,true)
    local minutes=integer(fields[4],1,1440)
    local objective=hex(fields[5],200,true)
    local research=hex(fields[6],64,true)
    local notes=hex(fields[7],400,false)
    if not (revision and id and id:match("^realm:") and minutes and objective and research and notes) then return end
    local plan={id=fields[1],revision=revision,characterId=id,minutes=minutes,objective=objective,researchVersion=research,
        notes=notes,generation=fields[8],tasks={}}
    local seen={}
    for i=9,#fields do
        local t=split(fields[i],",")
        if #t~=6 or not token(t[1]) or seen[t[1]] or not kindCodes[t[2]] or not stateCodes[t[3]] then return end
        local item=integer(t[4],0,2147483647)
        local label,note=hex(t[5],180,true),hex(t[6],240,false)
        if not (item and label and note) then return end
        seen[t[1]]=true
        plan.tasks[#plan.tasks+1]={id=t[1],kind=kindCodes[t[2]],status=stateCodes[t[3]],itemId=item>0 and item or nil,label=label,note=note}
    end
    return plan
end

local function storage()
    if type(FCCPersonalDB)~="table" or FCCPersonalDB.schemaVersion~=1 then return end
    return FCCPersonalDB
end

local function stamp()
    local t=type(GetServerTime)=="function" and GetServerTime() or time()
    return type(t)=="number" and t or 0
end

function ns.activeSession()
    local p=storage()
    return p and p.activeSession
end

function ns.acceptSession(package, identity)
    local plan=ns.parseSession(package)
    local p=storage()
    if not p or not plan then return false,"Invalid session package." end
    if not identity or plan.characterId~=identity.key then return false,"This package belongs to another character." end
    local active=p.activeSession
    if active and active.id==plan.id then
        if plan.generation~=active.generation then return false,"The server database changed. Preserve pending progress and create a new session." end
        if plan.revision==active.revision then return true,"Session already imported. Local progress retained." end
        if plan.revision<active.revision then return false,"This revision is older than the active session." end
    end
    local events=type(FCCDB)=="table" and FCCDB.sessionProgress
    if type(events)=="table" then
        local incoming, latest={},{ }
        for _,task in ipairs(plan.tasks) do incoming[task.id]=task end
        for key,event in pairs(events) do
            if type(event)=="table" and event.sessionId==plan.id and event.characterId==identity.key then
                local previous=latest[event.taskId]
                if not previous or key>previous then latest[event.taskId]=key end
            end
        end
        for id,key in pairs(latest) do
            local event, task=events[key], incoming[id]
            if not task or plan.generation~=event.generation or plan.revision<=event.revision or task.status~=event.status or task.note~=event.note or task.label~=event.label then
                return false,"Local progress differs from this revision. Sync and resolve the task on desktop first."
            end
        end
        for key,event in pairs(events) do
            if type(event)=="table" and event.sessionId==plan.id and event.characterId==identity.key then events[key]=nil end
        end
    end
    plan.importedAt=stamp()
    p.activeSession=plan
    return true,"Session imported."
end

local function packText(popup)
    local edit=popup.EditBox or popup.editBox
    return edit and edit:GetText()
end

function ns.showSessionImport(identity)
    if not StaticPopupDialogs or not StaticPopup_Show or (InCombatLockdown and InCombatLockdown()) then return end
    if not FCCPersonalDB then FCCPersonalDB={schemaVersion=1} end
    StaticPopupDialogs.FCC_SESSION_IMPORT={
        text="Paste the FCCSESSION1 package exported by FCC.",button1="Import",button2="Cancel",
        hasEditBox=true,maxLetters=16000,timeout=0,hideOnEscape=true,
        OnAccept=function(dialog)
            local _,message=ns.acceptSession(packText(dialog),identity)
            print("FCC: "..message)
            if ns.showSection then ns.showSection("Session") end
        end,
    }
    StaticPopup_Show("FCC_SESSION_IMPORT")
end

local function sequence(tbl, limit)
    local count=0
    for _ in pairs(tbl) do count=count+1 end
    if count>=limit then return end
    local nextId=(tonumber(FCCDB.sessionSequence) or 0)+1
    FCCDB.sessionSequence=nextId
    return string.format("%012d-%010d",stamp(),nextId)
end

function ns.recordSessionTask(task, status, note)
    if InCombatLockdown and InCombatLockdown() then return false,"Leave combat before editing the session." end
    local plan=ns.activeSession()
    if not plan or type(FCCDB)~="table" or not safeInput(note,240,false) or
        (status~="pending" and status~="done" and status~="deferred") then return false,"Invalid task update." end
    local belongs=false
    for _,candidate in ipairs(plan.tasks) do if candidate==task then belongs=true end end
    if not belongs then return false,"The task is no longer active." end
    if task.status==status and task.note==note then return true end
    FCCDB.sessionProgress=FCCDB.sessionProgress or {}
    local key=sequence(FCCDB.sessionProgress,160)
    if not key then return false,"Progress buffer is full. Sync and re-import its confirmed revision." end
    FCCDB.sessionProgress[key]={sessionId=plan.id,characterId=plan.characterId,revision=plan.revision,generation=plan.generation,
        taskId=task.id,label=task.label,baseStatus=task.status,baseNote=task.note,status=status,note=note,at=stamp()}
    task.status,task.note=status,note
    return true
end

function ns.sessionNoteDialog(task)
    if not StaticPopupDialogs or not StaticPopup_Show or (InCombatLockdown and InCombatLockdown()) then return end
    StaticPopupDialogs.FCC_SESSION_NOTE={
        text="Manual note for this task",button1="Save",button2="Cancel",
        hasEditBox=true,maxLetters=240,timeout=0,hideOnEscape=true,
        OnAccept=function(dialog)
            local ok,message=ns.recordSessionTask(task,task.status,packText(dialog))
            if not ok then print("FCC: "..message) end
            if ns.showSection then ns.showSection("Session") end
        end,
    }
    StaticPopup_Show("FCC_SESSION_NOTE")
end

function ns.quickNoteDialog(identity)
    if not identity or not StaticPopupDialogs or not StaticPopup_Show or (InCombatLockdown and InCombatLockdown()) then return end
    StaticPopupDialogs.FCC_QUICK_NOTE={
        text="Record a private FCC observation",button1="Save",button2="Cancel",
        hasEditBox=true,maxLetters=240,timeout=0,hideOnEscape=true,
        OnAccept=function(dialog)
            local note=packText(dialog)
            if not safeInput(note,240,true) or type(FCCDB)~="table" then return end
            FCCDB.quickNotes=FCCDB.quickNotes or {}
            local key=sequence(FCCDB.quickNotes,80)
            if not key then print("FCC: Quick-note buffer is full. Keep a backup before clearing it.");return end
            local plan=ns.activeSession()
            FCCDB.quickNotes[key]={characterId=identity.key,note=note,at=stamp(),sessionId=plan and plan.id or nil}
            print("FCC: Note recorded. Log out or reload to send it to the Bridge.")
        end,
    }
    StaticPopup_Show("FCC_QUICK_NOTE")
end

function ns.sessionCommand(msg, identity)
    local cmd=type(msg)=="string" and msg:match("^%s*(.-)%s*$") or ""
    if cmd=="session import" then ns.showSessionImport(identity)
    elseif cmd=="session" and ns.showSection then ns.showSection("Session")
    elseif cmd=="note" then ns.quickNoteDialog(identity)
    elseif cmd=="gear" and ns.showSection then ns.showSection("Gear")
    elseif cmd=="dungeons" and ns.showSection then ns.showSection("Dungeons")
    elseif cmd=="talents" and ns.showSection then ns.showSection("Talents")
    elseif cmd=="crafting" and ns.showSection then ns.showSection("Crafting")
    elseif cmd=="tooltip detail" and ns.toggleTooltipDetail then ns.toggleTooltipDetail()
    elseif cmd=="patch" and ns.showSection then ns.showSection("Patch")
    elseif cmd=="research" and ns.showSection then ns.showSection("Research")
    elseif cmd=="help" or cmd=="?" then
        for _,line in ipairs({
            "FCC commands:",
            "/fcc · open or close the window (also the minimap button)",
            "/fcc session · today's plan · /fcc session import · paste a plan from the app",
            "/fcc gear · /fcc talents · /fcc dungeons · /fcc crafting · /fcc legacy · /fcc research",
            "/fcc note · quick note for the app · /fcc tooltip detail · short or full item tooltips",
            "/fcc status · capture check · /fcc debug · details for troubleshooting",
        }) do print(line) end
    else return false end
    return true
end
