"""Generate relic and set inventories from both locked DB tables with reviewed live overrides."""
import gzip
import json
from common import HERE, LAB, SOURCE, REV, engine
from relic_lab import db, ITEMS

NEWS='https://www.wowhead.com/news/tier-set-bonuses-updated-for-wow-forevers-first-raid-tier-384092'
CRAFT='https://www.wowhead.com/forever/news/itemization-of-crafted-tier-sets-revealed-in-wow-forevers-first-raid-tier-383946'
HOTFIX='https://worldofwarcraft.blizzard.com/en-us/news/24315281'
RAID='https://worldofwarcraft.blizzard.com/en-us/news/24303862'
DIRECT='https://www.wowhead.com/forever/item='
DREAM={'Large Brilliant Shard':2,'Greater Eternal Essence':4,'Illusion Dust':6,'Viridian Dye':8,'Magenta Dye':4,'Cerulean Dye':2,'Star Wood':4}
TWINS={'Malleable Essence of Nature':1,'Nexus Crystal':1,'Greater Eternal Essence':2,'Illusion Dust':12}
CATALOG={
 220606:dict(binding='BoP',skill_to_craft=300,recipe=249529,materials=DREAM,when='pre_raid',effect='Rip +2 s',mechanism='Tier-independent Rip duration; upstream focused test',equip_after_unlearn=None,sources=['https://www.wowhead.com/forever/item=249529','https://endgametools.com/en/wow-forever/items/220606'],skill_to_equip='Public item tooltip lists level 55 and no equip skill. 320 is the recipe yellow threshold, not an equip requirement. Whether an already crafted item can still be equipped after unlearning is not tested.'),
 22397:dict(binding='BoP',when='pre_raid',effect='Claw and Rake cost reduction',mechanism='Equip trigger 27851'),
 23198:dict(binding='BoP',when='pre_raid',effect='Maul and Swipe cost reduction',mechanism='Equip trigger 28855'),
 272427:dict(binding=None,when='pre_raid_vendor',effect='Shifting Power cooldown −0.5 s',mechanism='Equip trigger 1291059; upstream focused test',price_real=50),
 272428:dict(binding=None,when='pre_raid_vendor',effect='Enrage +10 Rage over duration',price_real=50,mechanism='Equip trigger 1291060, applied on ticks; upstream focused test'),
 279251:dict(binding='BoE',skill_to_craft=300,skill_to_equip=None,recipe=279300,materials=TWINS,when='raid_material_gate',effect='10% on landed Lacerate direct hit to reset Primal Bite',mechanism='Equip trigger 1306483 uses lacerateHitSpellID and PrimalBite.CD.Reset; internal buff label still Mangle',caveat='Fully absorbed hits count in sim, live unknown. Live test after raid unlock.',sources=['https://www.wowhead.com/forever/item=279300']),
 263411:dict(binding='BoP',when='quest_db_route',effect='Shapeshift mana cost −40 before percent modifiers',mechanism='Equip trigger 1270470; upstream focused test'),
 263435:dict(binding='BoP',when='unresolved',effect='+4% Armor contribution from items; equip aura 1270490',mechanism='Core item effect; source missing'),
 249396:dict(binding=None,when='crafted',effect='Spirit +5%',mechanism='Equip trigger 1248751'),
}
def catalogs():
    store=json.load(gzip.open(SOURCE/'assets/db_inputs/spell_store_inputs.json'))
    source=(SOURCE/'sim/druid/item_idols.go').read_text()
    game=engine.load(SOURCE/'assets/database/db.json')
    relics=[]
    for i in db().values():
        if i.get('rangedWeaponType')!=6:continue
        effects=[{**e,'spell_name':store['Names'].get(str(e.get('buffId'))),'description':store['Descriptions'].get(str(e.get('buffId')))} for e in i.get('itemEffects',[])]
        extra=CATALOG.get(i['id'],{})
        relics.append(dict(item=i,tooltips=[DIRECT+str(i['id']),*extra.get('sources',[])],evidence='public_tooltip_and_game_db' if extra.get('sources') else 'engine_db_and_linked_tooltip_reference',
                           indexed_effects=effects,registered_in_idol_file=str(i['id']) in source,review=extra,
                           role_tests=[r for r,ids in ITEMS.items() if i['id'] in ids]))
    data=dict(schema_version=1,engine_commit=REV,patch='1.60.1',client_item_build=store['Builds']['items'],items=relics)
    engine.write(HERE/'relic-universe.json',data)
    engine.write(HERE/'relic-mechanic-audit.json',dict(**data, reconciliation='Mangle is the legacy database name. Current tooltip and Go target Primal Bite.',
        live_client_direct_test=False, supported_tests='upstream-tests.txt', controls='relic_lab.py', forbidden_interpretation='Unresolved sources, an inert APL or an unsupported effect cannot establish zero utility.'))
    old=engine.load(LAB/'mission-005/gear-universe.json')
    routes={i['id']:i['routes'] for i in old['items']}
    sets={}
    for i in db().values():
        if not i.get('setId') or i.get('armorType',0)>2 or i.get('classAllowlist') and 11 not in i['classAllowlist']:continue
        if not i.get('type') or i.get('factionRestriction')==2:continue
        set_id=i['setId']
        tags=sorted({x['category'] for x in routes.get(i['id'],[])})
        if i.get('limitCategory')==708:tags=['artisan_raid_gated']
        if not tags:tags=['unresolved_source']
        sets.setdefault(set_id,dict(name=i.get('setName'),items=[]))['items'].append(dict(item=i,pools=tags,artisan_binding='BoE per published crafted item tooltips' if i.get('limitCategory')==708 else None))
    engine.write(HERE/'tier-set-universe.json',dict(schema_version=1,engine_commit=REV,raid_open='2026-12-09',sources=[NEWS,CRAFT,RAID],sets=sets,
            proc_records=game['setBonusProcRates'],artisan_limit={'category':708,'max_equipped':1},caveat='Indexed item stats are snapshots; pools and drop availability require live verification after unlocking.' ))
    audit={
      '2115':{'title':'Grovekeeper Ferocity','thresholds':{'2':'1% attack/casting speed, implemented','3':'Hibernate in Cat Form, utility and outside sim','4':'+36 melee AP vs Demon, implemented','5':'Shifting Power −1 s implemented, acquisition gate for complete tier'},
              'howling':'Static CD estimate 8−1−0.5 = 6.5 s if additive; pending legal complete set, no fabricated profile.'},
      '2113':{'title':'Grovekeeper Rage','thresholds':{'2':'+7 Defense, implemented','3':'Challenging Roar −300 s live hotfix, absent in lock','4':'+12 Expertise Rating, implemented','5':'Barkskin −20 s live hotfix, absent in lock (previous placeholder Berserk)'},'review_required':['3p repeated add waves and forced targeting','5p Barkskin readiness/uptime and spike alignment','Ursine Twins proc with tier']},
      '2112':{'title':'Grovekeeper Raiment','live_3':'Rebirth +15 yd and 50% lower mana cost replaces Barkskin'},
      'Feralheart':{'4':'4 Energy/sec for 5 sec in Cat, 10 Rage on strike in Bear (proc), upstream implementation and focused test'},
      'Devilsaur':{'2':'Hit-dependent joint gain, Mission 005 factorial; old result preserved'},
      'Stormshroud':{'2':'Nature damage proc','3':'3% ×18 Energy per Blizzard Nov 23 hotfix, compare engine rates','4':'Check set data and item sources independently'},
      'Cenarion':{'status':'variant-specific raw items indexed; cross-variant set membership belongs to current item set ID only'}
    }
    engine.write(HERE/'tier-mechanic-audit.json',dict(engine_commit=REV,sources=[NEWS,CRAFT,HOTFIX],audit=audit,known_obstacles=['4 crafted choices, shared limit 708; wearing all four is illegal','Noncrafted slots and live Tier 1 drops pending acquisition verification','Live Rage 3p and 5p lack implementation in pinned engine']))
if __name__=='__main__':catalogs()
