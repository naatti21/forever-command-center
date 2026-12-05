dofile("addon/ForeverCommandCenter/Advisor.lua")
local file=assert(io.open(assert(arg[1]),"r"))
local package=file:read("*l")
file:close()
local id={key="realm:4:Testname:5:FeralDruid",realm="Test"}
function GetBuildInfo() return "1.60.1","71139" end
function time() return tonumber(package:match(";M005;(%d+);")) end
FCCDB={schemaVersion=99,characters={}}
assert(not FCCAdvisor.import(package,id) and FCCDB.advisor==nil)
FCCDB.schemaVersion=2
assert(FCCAdvisor.import(package,id))
local stored=FCCDB.advisor[id.key]
assert(#stored.rows>=1 and stored.rows[1].itemID>0)
assert(not FCCAdvisor.import(package.."x",id))
assert(FCCDB.advisor[id.key]==stored)
assert(not FCCAdvisor.import(package,{key=id.key.."x",realm="Test"}))
assert(not FCCAdvisor.validate(package,id,"1.60.1.0",time()))
assert(not FCCAdvisor.validate(package,id,"1.60.1.71139",time()+86401))
assert(FCCAdvisor.command("advisor",id))
assert(FCCAdvisor.command("tooltips",id) and FCCDB.advisorTooltips==false)
print("Advisor round trip passed")
