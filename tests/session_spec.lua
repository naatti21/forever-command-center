local ns = {}
assert(loadfile("addon/ForeverCommandCenter/Session.lua"))("FCC",ns)
local file=assert(io.open(arg[1],"r"))
local package=file:read("*l")
file:close()
GetServerTime=function() return os.time() end
FCCPersonalDB={schemaVersion=1}
FCCDB={schemaVersion=2}
local who={key="realm:4:Testname:5:FeralDruid"}
assert(not ns.acceptSession(package,{key="realm:5:Othername:5:FeralDruid"}))
assert(not ns.acceptSession(package.."x",who))
assert(ns.acceptSession(package,who))
local active=assert(ns.activeSession())
local task=assert(active.tasks[1])
InCombatLockdown=function() return true end
assert(not ns.recordSessionTask(task,"done","Quest reward checked"))
InCombatLockdown=function() return false end
assert(ns.recordSessionTask(task,"done","Quest reward checked"))
assert(ns.acceptSession(package,who))
assert(ns.activeSession().tasks[1].status=="done")
local key,event=next(FCCDB.sessionProgress)
local function quoted(v) return type(v)=="number" and tostring(v) or string.format("%q",v) end
local fields={}
for k,v in pairs(event) do fields[#fields+1]=k.."="..quoted(v) end
local row=string.format('[%q]={firstName="Feral",surname="Druid",name="Feral Druid",realm="Test",level=22,capturedAt=%d}',who.key,os.time()+1)
print("FCCDB={schemaVersion=2,characters={"..row.."},sessionProgress={["..quoted(key).."]={"..table.concat(fields,",").."}}}")
