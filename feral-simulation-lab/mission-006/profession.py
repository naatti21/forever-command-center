"""Generate acquisition coverage, 36 pair classifications and account choices."""
from itertools import combinations
from common import HERE, SOURCE, REV, engine
from catalogs import DREAM,TWINS,CRAFT,RAID

LEGACY='https://worldofwarcraft.blizzard.com/en-gb/news/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system'
CAMP='https://worldofwarcraft.blizzard.com/en-us/news/24301516'
TRADES='https://foreverwow.com/professions/'
TRAINING='https://foreverbriefing.com/professions/enchanting'
PROF={
 'Alchemy':(1,[],['Herbalism','Fishing'],['Elixirs','Potions','Transmutes'],['Alchemy transmute cooldown; check recipe'],['Alchemy camp objects']),
 'Blacksmithing':(2,['Armorsmith','Weaponsmith','Axesmith','Hammersmith','Swordsmith'],['Mining'],['Weapons','Plate','Rods'],['Legionite Glaive 250619: personal craft, BoP evidence; post-unlearn equip unverified'],['Blacksmithing camp objects']),
 'Enchanting':(3,[],['Disenchanting','Tailoring','Leatherworking','Blacksmithing'],['Enchants','Relics','Disenchanting'],['Idol of the Dream BoP, Ursine Twins BoE'],['Enchanted Lute','Arcane Salvager','Arcane Forge']),
 'Engineering':(4,['Goblin','Gnomish'],['Mining','Leatherworking'],['Explosives','Gadgets','Scopes','Goggles'],['Engineer-only gadgets and shared explosive cooldown; individual items have separate eligibility'],['Reagent Bot','Repair Bot','Anarchist’s Workbench']),
 'Herbalism':(5,[],[],['Herbs','Scarce reagents'],[],['Herbalism camp objects']),
 'Leatherworking':(8,['Dragonscale','Elemental','Tribal'],['Skinning'],['Leather armor','Armor kits','Artisan’s Tier'],['Stormshroud armor is source-specialized; equip restriction must be checked separately'],['Tanning Rack']),
 'Mining':(9,[],[],['Ore','Bars','Stone','Scarce reagents'],[],['Mining camp objects']),
 'Skinning':(10,[],[],['Leather','Hides','Scales'],[],['Skinning camp objects']),
 'Tailoring':(11,[],['Cloth drops','Skinning'],['Cloth armor','Bags','Disenchant inputs','Artisan’s Tier'],['Rare cloth cooldowns depend on recipe; keep existing cooldown alts if used'],['Tailoring camp objects']),
}
GATHER={'Skinning','Mining','Herbalism'}
ROLES={'druid':'Nykyinen Night Elf Feral Druid','mage':'Gnome Frost Mage, Tailoring + Enchanting suunnitelma','hunter':'Hunter, ehdokas; olemassaolo ja taso varmistettava'}
PLANS=[
 ('minimal-current',{'Druid':['Leatherworking','Skinning'],'Mage':['Tailoring','Enchanting'],'Hunter':['Mining','Herbalism']},'Kuusi eri ammattia ilman mainin vaihtoa; Hunterin parempi pari, jos Druid ehtii kerätä nahat.'),
 ('minimal-transition',{'Druid':['Leatherworking','Enchanting'],'Mage':['Tailoring','Alchemy'],'Hunter':['Skinning','Mining']},'Kuusi eri ammattia. Mage Alchemy vain jos Enchantingia ei ole jo levutettu eikä omille BoP-crafteille ole tarvetta.'),
 ('minimal-keep-mage',{'Druid':['Leatherworking','Enchanting'],'Mage':['Tailoring','Enchanting'],'Hunter':['Skinning','Mining']},'Viisi ammattia. Säilyttää Magen tunnetut reseptit ja Disenchanting-työn.'),
 ('four',{'Druid':['Leatherworking','Enchanting'],'Mage':['Tailoring','Alchemy'],'Hunter':['Skinning','Mining'],'Shaman':['Herbalism','Engineering']},'Kahdeksan ammattia. Osta Blacksmithing-tuotteet tarpeen mukaan.'),
 ('full-five',{'Druid':['Leatherworking','Enchanting'],'Mage':['Tailoring','Alchemy'],'Hunter':['Skinning','Mining'],'Shaman':['Herbalism','Engineering'],'Warrior':['Blacksmithing','Mining']},'Yhdeksän. Viides hahmo kannattaa, jos reseptit tai oman käytön arvo maksavat levutus- ja ylläpitokulun.'),
 ('personal-utility',{'Druid':['Enchanting','Engineering'],'Mage':['Tailoring','Enchanting'],'Hunter':['Skinning','Mining'],'Shaman':['Leatherworking','Alchemy']},'Henkilökohtainen Dream ja Engineer-gadgetit. Siirtää BoE Leatherworkingin altille. Tarkista henkilökohtaiset reseptit ensin.'),
 ('main-personal-smith',{'Druid':['Enchanting','Blacksmithing'],'Mage':['Tailoring','Alchemy'],'Hunter':['Skinning','Mining'],'Shaman':['Leatherworking','Herbalism']},'Dream ja Legionite Glaive samalla hahmolla. Harkitse vain mitatun weapon-verrokin ja vaihtokustannuksen perusteella.'),
]
def write(name, data):
    engine.write(HERE/(name+'.json'),dict(schema_version=1,engine_commit=REV,game_patch='1.60.1',**data))

def pair_signature(pair):
    return {'enchanting': 'Enchanting' in pair, 'blacksmithing': 'Blacksmithing' in pair,
            'engineering': 'Engineering' in pair}

def generate():
    data=[engine.load(SOURCE/'assets/database'/p) for p in ('leftover_db.json','db.json')]
    items={i['id']:i for d in data for i in d['items']}
    summary=[]
    for name,(pid,spec,inputs,outputs,restrictions,camps) in PROF.items():
        recipes=[dict(item_id=i['id'],name=i['name'],required_level=i.get('reqLvl'),category=i.get('limitCategory'),
                     stats=i.get('scalingOptions'),item_effects=i.get('itemEffects'),
                     binding=None,equip_skill=None,sources=i['sources']) for i in items.values()
                 if any(x.get('crafted',{}).get('profession')==pid for x in i.get('sources',[]))]
        enchants=[e for d in data for e in d.get('enchants',[]) if
                  any(x.get('crafted',{}).get('profession')==pid for x in e.get('sources',[]))]
        summary.append(dict(name=name,specializations=spec,inputs=inputs,outputs=outputs,restrictions=restrictions,camp_objects=camps,
                          legacy_milestones=[] if name in GATHER else [150,225,300],
                          craftable_equipment=recipes,craftable_enchants=enchants,non_equipment_coverage='Selected source-based facts; not a full recipe scrape'))
    write('profession-universe',dict(rows=summary,sources=[TRADES,CAMP,LEGACY,CRAFT],known_boundaries=['Item DB primarily describes equipment; binding and required skill are not populated by inference','Artisan crafts share Unique-Equipped category 708','Forge class restrictions differ from equip requirements','Camp buff is shareable where supported by game; provider and recipient differ']))
    trials=engine.load(HERE/'profession-trials.json')['rows'] if (HERE/'profession-trials.json').exists() else []
    if (HERE/'combination-probes.json').exists():
        trials += engine.load(HERE/'combination-probes.json')['profession']
    pairs=[]
    for pair in combinations(PROF,2):
        a,b,c=pair_signature(pair).values()
        label= 'smith_dream' if a and b else 'engineer_dream' if a and c else 'dream' if a else 'smith_engineer' if b and c else 'smith' if b else 'engineer' if c else 'base'
        bear_label='smith_engineer' if b and c else 'smith' if b else 'engineer' if c else 'base'
        matches=lambda role,variant:[{k:r.get(k) for k in ('run','dps','threat','dtps','tmi','death_probability','delta','paired_ci95_half')} for r in trials if r['role']==role and r['variant']==variant and r['stage']=='holdout']
        pairs.append(dict(pair=pair,signature=pair_signature(pair),cat_context=label,bear_context=bear_label,
                cat=matches('cat',label),bear=matches('bear',bear_label),
                dungeon_utility='Explosives and gadget options' if c else 'Gear, services and materials per profession universe',
                wsg_utility='Potential gadgets depend on live item and flag restrictions' if c else None,
                leveling_utility='Shared logistics, material flow, recipe and training convenience',
                caveat='Conditional effects on tested setups. Unverified personal effects and baseline alternatives remain open.'))
    write('profession-pair-ranking',dict(pairs=pairs,axes=['conditional cat DPS','bear TPS','bear DTPS','TMI','acquisition','leveling','utility'],full_pair_count=len(pairs),eligibility='Enchanting unlocks BoP Dream craft. Ursine Twins is BoE and raid-gated, not counted as personal Enchanting.'))
    write('account-profession-plans',dict(character_status=ROLES,plans=[dict(id=k,assignments=a,unique_coverage=len({v for p in a.values() for v in p}),description=t) for k,a,t in PLANS],
        assumptions=['Magen ja Hunterin toteutuneet professionit tuntemattomia.','Muut altit skenaarioita.','Crafting Artisan standard threshold level 35 and skill 200 to train; verify trainer per profession.','Ei level- tai gold/hour-arvausta. Rested ja Legacy lyhentävät reittiä vain pelaajan todennetussa tilanteessa.'],
        recommendations={'low_maintenance':'minimal-current','performant_without_forced_mage_change':'minimal-keep-mage','full_coverage':'full-five','budget':'Compare each additional alt with buying inputs using profession-cost-model.json.'}))
    write('profession-material-flow',dict(edges=[
       ['Hunter Skinning','Druid Leatherworking','Leather, hides, scales'],
       ['Hunter Mining','Engineering/Blacksmithing','Ore, bars and stone'],
       ['Herbalist','Alchemy','Herbs and Scarce reagents'],
       ['Any cloth drops','Mage Tailoring','Cloth; bags and unbound disenchant fodder'],
       ['Enchanter','Druid Enchanting','Dust, essence and shards; send mats, not BoP relic'],
       ['Raid access','Leatherworking and Enchanting','Malleable Essence of Nature and required raid materials']
      ],dream_exact_reagents=DREAM,twins_exact_reagents=TWINS,storage='Dedicated bank slots for rare materials. Duplicate Skinning only with separate active travel/farm routes. Avoid duplicating recipe reputation absent personal gear need.'))
    write('legacy-profession-research',dict(source=LEGACY,milestones=[150,225,300],eligible_crafts=sorted(set(PROF)-GATHER),gathering_legacy_points=0,distinct_challenges=18,
       points_after_unlearn='Official account-wide challenge design supports persistence as inference. Direct before/after evidence unknown.',
       perks={'Working Overtime':'increased skill-up chance','Bountiful Harvest':'Scarce materials','Performance Bonus':'possible doubled Merchant’s Favor','Dedicated Study':'daily tradeskill gains','Bartering':'vendor discount'}))
    write('profession-cost-model',dict(currency='gold equivalent, user inputs',unknown_values=None,
       formulas={'leveling':'sum(expected crafts by stage × reagent quantities × marginal prices) + trainers + recipes + travel time × value of hour',
                 'expected crafts':'sum over required skill points of 1 / user observed skill-up probability',
                 'switch':'leveling + cost of lost recipes/spec + displaced Skinning supply + time before usable item − savings from retained services',
                 'alt versus buy':'alt fixed investment + upkeep < expected future net savings on bought inputs',
                 'break_even_units':'fixed investment / positive per-unit modeled savings'},
       sensitivity_axes=['material price × user-selected multiplier','Hunter readiness true/false','crafting cooldown utilization','same-class recipe duplicates','PV/threshold on personal DPS','no-market / zero-cost assumption is disallowed'],
       milestones=[1,75,150,225,300],leveling_materials_status='Use selected Forever recipe route and observed skill-up rates; see source. The item craft quantities are exact, leveling totals conditional.',sources=[TRAINING]))
    criteria=['Hunter Skinning output verified or priced alternative','Leatherworking plan stock including hides and class gear crafts','Real Enchanting 1–300 cost based on owned inventory and quotes','Alynsia formula and reputation/Favor requirements validated','Confirm 220606 use restriction with live tooltip','Control comparison with attainable alternative idol in actual gear']
    write('profession-transition-roadmap',dict(recommendation='Retain Leatherworking + Skinning until prerequisites pass. Earliest possible timing differs from optimal timing.',
      craft_training_level=35,dream_wear_level=55,required=[*criteria],dream_exact_reagents=DREAM,stages=[
      dict(timing='now',decision='Delay if no replacement leather source; earlier training gives preparation only.'),
      dict(timing='35',decision='Artisan training floor. Compare Hunter readiness and early opportunity cost.'),
      dict(timing='45',decision='Possible preparation if Hunter is working. Do not lose gathering while stocking LW.'),
      dict(timing='50',decision='Useful decision checkpoint for material and reputation stock.'),
      dict(timing='before 55',decision='Switch only if Dream is verified obtainable and personal gain matters for intended APL.'),
      dict(timing='60',decision='Compare fully geared current APL, currency idol and first raid drops before paying.'),
      dict(timing='never',decision='Valid if Dream gain is small or constrained and the Leatherworking pipeline matters.')
      ], irreversible_action='Player approval after evidence. No changes were made to characters.'))
    write('profession-value-by-progression',dict(pre_raid='Dream personal and optional, Howling/Ferocity alternatives, Engineering conditional utility',
        raid_1='Dec 9. BoE Artisan pieces are an account trade option, subject to materials and one equipped. BoE Ursine Twins can be outsourced.',
        later='Review raid-accessible relics, cooldowns and new equipment; no extrapolated rank.',source=RAID))
if __name__=='__main__':generate()
