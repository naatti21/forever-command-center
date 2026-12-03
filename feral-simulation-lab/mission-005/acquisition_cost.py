"""Lähteistetyt kulutusmäärät ja ehdollinen hankintamalli. Hinnat ovat copper-yksiköissä."""
from argparse import ArgumentParser
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
WH = 'https://www.wowhead.com/forever/'
DMF = WH + 'guide/darkmoon-faire-event-overview-guide'
TIER = WH + 'guide/tier-05-dungeon-set-2-quest-locations-rewards'
REAL = WH + 'guide/currency/tarnished-undermine-real-overview'
ROUTES = [
    ('Dense Grinding Stone', 8, {'Dense Stone':4}, 16639),
    ('Thorium Widget', 6, {'Thorium Bar':3, 'Runecloth':1}, 19791),
    ('Rugged Armor Kit', 8, {'Rugged Leather':5}, 19058),
    ('Evil Bat Eye', 10, {}, None),
    ('Glowing Scorpid Blood', 10, {}, None),
]
CRAFTS = {
    252484:(1255014,{'Enchanted Leather':6,'Powerful Mojo':20,'Living Essence':20,'Pristine Scale':10,'Cured Rugged Hide':4,'Rune Thread':10,'Fel Leather':20}),
    220606:(1249128,{'Large Brilliant Shard':2,'Greater Eternal Essence':4,'Illusion Dust':6,'Viridian Dye':8,'Magenta Dye':4,'Cerulean Dye':2,'Star Wood':4}),
    15063:(19084,{'Rugged Leather':30,'Devilsaur Leather':8,'Rune Thread':1}),
    15062:(19097,{'Rugged Leather':30,'Devilsaur Leather':14,'Cured Rugged Hide':1,'Rune Thread':1}),
    15065:(19080,{'Rugged Leather':24,'Warbear Leather':14,'Rune Thread':1}),
    19049:(23704,{'Enchanted Leather':8,'Powerful Mojo':6,'Living Essence':6,'Cured Rugged Hide':2,'Ironweb Spider Silk':2}),
}
DROPS = [
    (17713, 'Princess Theradras', 1778, 4108),
    (22340, 'Lord Valthalak', 123, 453),
    (22321, 'Overlord Wyrmthalak', 503, 3296),
    (18717, 'Grand Crusader Dathrohan', 303, 1609),
]


def read(name):
    return json.loads((HERE / name).read_bytes())


def save(name, value):
    (HERE / name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def darkmoon(tickets, prices):
    if type(tickets) is not int or tickets < 0:
        raise ValueError('tickets needs a nonnegative integer')
    if any(type(x) is not int or x < 0 for x in prices.values()):
        raise ValueError('prices must be nonnegative integer copper per item')
    batches = math.ceil(max(1200-tickets,0)/20)
    rows=[]
    for name, size, recipe, spell in ROUTES:
        units=batches*size
        mats={k:qty*units for k,qty in recipe.items()}
        purchased=0 if units==0 else units*prices[name] if name in prices else None
        raw=None
        if mats and (not units or mats.keys() <= prices.keys()):
            raw=sum(count*prices.get(k,0) for k,count in mats.items())
        rows.append(dict(item=name, units_per_turnin=size, tickets_per_turnin=20,
                         batches=batches, units_total=units, raw_materials=mats,
                         finished_cost_copper=purchased, materials_cost_copper_before_craft_fee=raw,
                         sources=[DMF]+([WH+'spell='+str(spell)] if spell else [])))
    return rows


def geometric(p, win):
    if not (0 < p <= 1 and 0 < win <= 1):
        raise ValueError('probabilities must be in (0,1]')
    q=p*win
    def percentile(x):
        return 1 if q==1 else math.ceil(math.log1p(-x)/math.log1p(-q))
    return dict(p_personal_per_eligible_kill=q, mean_eligible_kills=1/q,
                median_kills=percentile(.5), p90_kills=percentile(.9), p95_kills=percentile(.95))


def wilson(p, n, z=1.959963984540054):
    den=1+z*z/n
    radius=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    center=(p+z*z/(2*n))/den
    return [max(0,center-radius),min(1,center+radius)]


def model(inputs):
    prices=inputs.get('unit_prices_copper',{})
    if prices and not all(inputs.get(k) for k in ('price_origin','price_observed_at','realm')):
        raise ValueError('Hintoihin tarvitaan hintalähde, ajankohta ja realm.')
    groups=inputs.get('equal_rollers_scenarios',[1, 2, 3])
    if not groups or any(type(n) is not int or n<1 for n in groups):
        raise ValueError('equal_rollers_scenarios must be a non-empty list of positive integers')
    drop_rows=[]
    for item,npc,looted,seen in DROPS:
        p=looted/seen
        low, high=wilson(p,seen)
        drop_rows.append(dict(item_id=item,boss=npc,reported_with_item=looted,reported_sample_size=seen,
                         observed_fraction=p,wilson_ci95=[low,high],source=WH+'item='+str(item),
                         scenarios=[dict(equal_rollers=n,mean_kills_sampling_ci95=[n/high,n/low],
                                         **geometric(p,1/n)) for n in groups]))
    return dict(schema_version=1,patch='1.60.1', evidence_reviewed='2026-12-03', inputs=inputs,
        currency='copper', drop_rate_evidence='Wowhead Foreverin loottitaulukon osallistujanäyte. Valikoituminen ja patchien sekoittuminen voivat vaikuttaa osuuteen.',
        runs_model='Yksi kelvollinen boss kill / käynti, vakioitu drop chance ja tasapuolinen roll osallistujien kesken. Geometrinen jakauma ensimmäiseen voittoon. Summon-, quest-, lockout- ja matka-ajat tulevat tämän lisäksi. Eri bossien käyntiodotuksia ei lasketa yhteen.',
        observed_loot_samples=drop_rows,
        crafting_by_item={i:dict(spell_id=spell,materials=mats,source=WH+'spell='+str(spell),
                            raw_material_value_copper=sum(n*prices[k] for k,n in mats.items()) if mats.keys()<=prices.keys() else None)
                          for i,(spell,mats) in CRAFTS.items()},
        darkmoon=dict(id=19491,reward='Amulet of the Darkmoon',ticket_price=1200,vendor='Gelvas Grimegate',
          eligibility='Tier 5, level 40+, 20 ticketin toistettava palautus avoinna. Tarkista questketju, reputation-vaihe ja NPC. Malli alkaa nykyisellä ticket-saldolla. Materiaalit voi ostaa, teettää tai kerätä.',
          event='Joulukuun 7. päivän Mulgore-jakso on oppaassa ilmoitettu päivämäärä. Tarkista oman realmin kalenteri.',
          event_source='https://www.icy-veins.com/wow-forever/news/damage-buff-and-14-slot-bag-the-forever-darkmoon-faire-is-in-town/',
          observed_vendor_source='https://heimdallstudios.com/games/wow-forever/darkmoon-faire-grinding/',
          mix='Kokonaiset 20 ticketin erät eri reiteistä voi yhdistää. Ostohinta ja raaka-ainehinta lasketaan erikseen ja crafting fee lisätään erikseen.',
          routes=darkmoon(inputs.get('owned_tickets',0),prices)),
        dungeon_currency=dict(name='Tarnished Undermine Real', vendor='Pix Xizzix', per_item_verified={272396:100,272408:75},
          sources=[REAL,WH+'item=272396',WH+'item=272408'],
          earning='Kelvollisesta level 52+ dungeon bossista kerran päivässä. Tavallinen boss 1, kelvollinen loppuboss 3. Talletettu currency ja bossikohtaiset lukitukset vaikuttavat hankintaan.'),
        tier_half=dict(source=TIER,starting_level=58,faction='Alliance',npc='Deliana',
          milestones=[
          dict(stage=1,slots=['wrist'],materials={'Winterspring Blood Sample':15}),
          dict(stage=2,slots=['waist','hands'],materials={'Delicate Arcanite Converter':1,'Greater Eternal Essence':4,'Stonescale Oil':10},vendor_items=['Fel Elemental Rod']),
          dict(stage=3,slots=['feet','legs','shoulder'],materials={'Dark Iron Bar':3,'Mooncloth':3,'Enchanted Leather':20,'Cured Rugged Hide':4,'Large Brilliant Shard':8,'Dark Rune':4}),
          dict(stage=4,slots=['head','chest'],materials={'Flask of Supreme Power':1},vendor_items=['Hallowed Brazier'],reputation='Argent Dawn – Honored, Hallowed Brazier')],
          calculation='Etappiin lisätään aiemmat vaiheet ja vastaavat Wildheart-osat. Osalista valmisteltavista materiaaleista. Pakolliset instanssikäynnit, tilanteiset quest itemit ja kiinteät maksut ovat lisäksi. Ketju voi avata useita slotteja yhdellä etenemisellä.'),
        missing='Realm-hinnat, omat stockit, farmitunnit, enchant fee ja useimpien loottien mitatut pudotustiheydet puuttuvat. Tyhjä hinta jää null-arvoksi.')


if __name__=='__main__':
    ap=ArgumentParser()
    ap.add_argument('--inputs',type=Path,help='JSON: realm, price_origin, price_observed_at, unit_prices_copper, owned_tickets, equal_rollers_scenarios')
    ap.add_argument('--output',type=Path,default=HERE/'acquisition-cost-model.json')
    args=ap.parse_args()
    args.output.write_text(json.dumps(model(json.loads(args.inputs.read_bytes()) if args.inputs else {}),ensure_ascii=False,indent=2,allow_nan=False)+'\n')
