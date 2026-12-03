import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from export import (ENGINE_TREE, HERE, LAB, PATHS, RATING_PER_PERCENT, build_string, codex_code, codex_loot_code,
                    gear_links, pawn_string, read_codex_tree, validate_path)
from legacy import level_of_point, point_budget


def quote(value):
    return json.dumps(str(value), ensure_ascii=False)


def lua(script):
    result = subprocess.run([sys.executable, HERE / 'lua_runner.py'], input=script, text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(result.stderr)
    return result.stdout.strip()


class Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        deck = json.loads(PATHS.read_text())['paths']
        cls.raw = deck
        cls.tree = json.loads(ENGINE_TREE.read_text())
        cls.nodes = {name: list(validate_path(path, cls.tree)) for name, path in deck.items()}

    def test_build_and_indices_round_trip(self):
        for name, points in self.nodes.items():
            value = build_string(points, self.tree)
            self.assertEqual(value, self.raw[name][-1]['after'])
            for p in points:
                node = self.tree[p['tab']-1]['talents'][p['index']-1]
                self.assertEqual(node['spellId'], p['spell'])
                self.assertEqual(node['definitionId'], p['definition'])

    def test_talent_rank_is_validated(self):
        path = [dict(p) for p in self.raw['solo-cat']]
        path[0]['talent_id'] += 1
        with self.assertRaises(ValueError):
            list(validate_path(path, self.tree))

    def test_talented_all_ranks_and_cap(self):
        for rank in range(6):
            self.assertEqual(level_of_point(1, rank), 10-rank)
            self.assertEqual(level_of_point(51, rank), 60-rank)
            self.assertEqual(point_budget(60, rank), 51)
            self.assertEqual(point_budget(9-rank, rank), 0)
            for point in range(1, 52):
                self.assertEqual(point_budget(level_of_point(point, rank), rank), point)
        with self.assertRaises(ValueError):
            point_budget(60, 6)

    def test_gear_slots_are_explicit(self):
        items = [{'id': 100 + i} for i in range(17)]
        code = gear_links(items, link_fields=False)
        for i, label in ((0, 'HeadSlot'), (14, 'MainHandSlot'), (16, 'RangedSlot')):
            self.assertIn(f'{label}=item:{100+i}', code)
        items[14]['enchant'] = 1896
        with self.assertRaises(ValueError):
            gear_links(items, link_fields=False)
        self.assertIn('MainHandSlot=item:114:1896:0:0:0:0:0', gear_links(items, link_fields=True))

    def test_pawn_unit_modes(self):
        weights = {'crit': 0.75, 'hit': 0.25, 'expertise': 0.15, 'weapon-dps': 1.7, 'feral-skill': 2}
        plain = pawn_string('FCC Test', weights)
        for key, token in (('crit', 'CritRating'), ('hit', 'HitRating'), ('expertise', 'ExpertiseRating')):
            self.assertIn(f'{token}={weights[key]:.8f}', plain)
            self.assertIn(f'{token}={weights[key]*RATING_PER_PERCENT[key]:.8f}', pawn_string('FCC Test', weights, sgj=True))
        self.assertNotIn('Skill', plain)

    @unittest.skipUnless(os.getenv('FCC_CODEX_SOURCE'), 'No Codex source checkout configured')
    def test_codex_paths_with_original_lua_parser(self):
        codex = Path(os.environ['FCC_CODEX_SOURCE'])
        codex_tree = read_codex_tree(codex)
        for name, points in self.nodes.items():
            with self.subTest(path=name):
                code = codex_code(points, codex_tree)
                names = ','.join(quote(p['name']) for p in points)
                self.assertEqual(lua(f'''
local ns={{D={{spec="Feral",plan={{}}}},charDB=function() return LevelingCodexCharDB end}}
LevelingCodexCharDB={{}}
function CreateFrame() return setmetatable({{}},{{__index=function() return function() end end}}) end
UnitClass=function() return "Druid", "DRUID" end
assert(loadfile({quote(codex / 'TalentTreeData.lua')}))("Test", ns)
assert(loadfile({quote(codex / 'Talents.lua')}))("Test", ns)
local code={quote(code)}
assert(ns.readTalentCode(code))
local expected={{{names}}}
local imported=ns.customPoints()
assert(#imported==#expected)
for i,t in ipairs(expected) do assert(imported[i]==t, i) end
assert(not ns.readTalentCode(code:gsub("^LC1%-DRUID%-%w%w%w%w%-", "LC1-DRUID-0000-")))
assert(ns.talentCode()==code)
print("ok")
'''), 'ok')

    @unittest.skipUnless(os.getenv('FCC_CODEX_SOURCE'), 'No Codex source checkout configured')
    def test_codex_loot_with_original_lua_parser(self):
        codex = Path(os.environ['FCC_CODEX_SOURCE'])
        code = codex_loot_code('FCC Feral 60', {'crit': 0.55, 'hit': 0.20, 'expertise': 0.40, 'weapon-dps': 2.0})
        self.assertEqual(lua(f'''
local char={{}}
local ns={{charDB=function() return char end, loot={{refresh=function() end}}}}
UnitClass=function() return "Druid", "DRUID" end
assert(loadfile({quote(codex / 'LootProfiles.lua')}))("Test", ns)
local L=ns.loot
local code={quote(code)}
assert(L.readProfileCode(code))
local p=char.lootProfile
assert(p.weights.crit==0.55 and p.weights.hit==0.2 and p.weights.expertise==nil)
assert(p.weapon.feral and p.weapon.melee==nil)
local saved=L.profileCode()
assert(L.readProfileCode(saved))
assert(char.lootProfile.weights.crit==0.55)
assert(not L.readProfileCode(code.."1"))
print("ok")
'''), 'ok')

    @unittest.skipUnless(os.getenv('FCC_SGJ_SOURCE'), 'No SGJ source checkout configured')
    def test_sharpie_pawn_with_original_lua_parser(self):
        src = Path(os.environ['FCC_SGJ_SOURCE'])
        val = pawn_string('FCC Feral 60', {'crit': 0.5, 'hit': 0.2, 'expertise': 0.1, 'weapon-dps': 2}, sgj=True)
        self.assertEqual(lua(f'''
local m={{L=setmetatable({{}},{{__index=function(_,k) return k end}})}}
StaticPopup_Show=function() end
local actualPrint=print
print=function() end
assert(loadfile({quote(src / 'Parsers/PawnParser.lua')}))("Test", m)
function m:ShowSpecSelectionUI(name,weights) self:SavePawnProfile(name,weights,"CAT_RAID") end
assert(m:ImportAndSavePawnString({quote(val)}))
local p=SharpiesGearJudgeDB.customWeights["Pawn: FCC Feral 60"]
assert(p.BaseSpec=="CAT_RAID")
assert(p.weights.ITEM_MOD_CRIT_RATING_SHORT==7)
assert(p.weights.ITEM_MOD_HIT_RATING_SHORT==2)
assert(p.weights.ITEM_MOD_EXPERTISE_RATING_SHORT==1)
assert(p.weights.MSC_WEAPON_DPS==2)
actualPrint("ok")
'''), 'ok')

    @unittest.skipUnless(os.getenv('FCC_SGJ_LAB_SOURCE'), 'No SGJ Laboratory source checkout configured')
    def test_sharpie_gear_with_original_lua_parser(self):
        src = Path(os.environ['FCC_SGJ_LAB_SOURCE'])
        items = json.loads((LAB / 'gear' / 'optimized.json').read_text())['items']
        code = gear_links(items, link_fields=True)
        self.assertEqual(lua(f'''
MSC={{L=setmetatable({{}},{{__index=function(_,k) return k end}})}}
function CreateFrame() return setmetatable({{}},{{__index=function() return function() end end}}) end
function GetItemInfo() end
local m={{}}
assert(loadfile({quote(src / 'Laboratory.lua')}))("Test", m)
m.UpdateLabSlot=function() end
m.CalculateLabScore=function() end
local p=print
print=function() end
m.DeserializeSet({quote(code)})
local first=m.LabItems[1]
assert(first.MainHandSlot=="item:19323:1896:0:0:0:0:0")
local restored=m.SerializeSet()
m.DeserializeSet(restored)
for k,v in pairs(first) do assert(m.LabItems[1][k]==v,k) end
for k,v in pairs(m.LabItems[1]) do assert(first[k]==v,k) end
p("ok")
'''), 'ok')

    @unittest.skipUnless(os.getenv('FCC_SGJ_SOURCE'), 'No SGJ source checkout configured')
    def test_sharpie_custom_gearpoint_and_caps(self):
        src = Path(os.environ['FCC_SGJ_SOURCE'])
        self.assertEqual(lua(f'''
local m={{L=setmetatable({{}},{{__index=function(_,k) return k end}}),IsForever=true}}
UnitClass=function() return "Druid", "DRUID" end
UnitLevel=function() return 60 end
GetLocale=function() return "enUS" end
function CreateFrame() return setmetatable({{}},{{__index=function() return function() end end}}) end
assert(loadfile({quote(src / 'Helpers.lua')}))("Test",m)
assert(loadfile({quote(src / 'Classes/Forever/GearPoints.lua')}))("Test",m)
local hit,exp="ITEM_MOD_HIT_RATING_SHORT","ITEM_MOD_EXPERTISE_RATING_SHORT"
local builtin, custom = {{[hit]=18.7,[exp]=18.9}}, {{[hit]=4.8,[exp]=4.7}}
m.CurrentClass={{Name="DRUID",Weights={{CAT_RAID=builtin}}}}
m.GetGearPower=function() return (1914.32+2277.03)/2 end
local blended, factor = m.GearPointBlend(builtin)
assert(math.abs(factor-0.5)<1e-8 and math.abs(blended[hit]-19.25)<1e-8)
assert(m.GearPointBlend(custom)==custom and m.GetGearPoint(custom)==nil)
m.GetForeverHitPercent=function() return 9 end
m.IsPvPWeightsActive=function() return false end
m.ApplyForeverHitCap(custom,hit,"MELEE",0.1,"Hit",{{}})
assert(math.abs(custom[hit]-0.48)<1e-8)
m.GetGearExpertiseRating=function() return 65 end
m.GetRingRole=function() return "melee" end
m.ApplyForeverExpertise(custom,custom,"CAT_RAID")
assert(custom[exp]==0)
print("ok")
'''), 'ok')


if __name__ == '__main__':
    unittest.main()
