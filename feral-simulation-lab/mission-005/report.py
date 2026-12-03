"""Generate Finnish research notes from complete versioned outputs."""
from collate import get,HERE
import csv

def fmt(x):return f'{x:.2f}'.replace('.',',')
def main():
    coverage=get('search-coverage')
    cat=get('cat-bis')['contexts']['raid-rear-180']
    leader=next(p for p in cat['candidates'] if p['id']==cat['locked_leader'])
    bear=get('bear-bis')
    refs=set(bear['pareto']['raid-mt/holdout'])
    front=[r for r in bear['profiles'] if r['run'] in refs]
    tests=get('factorial-holdout')['rows']
    notes=['# Synergiat', '', 'Yhteisvaikutus on paritettu erotusten erotus. Alla käytetään riippumatonta 20 000 iteraation seedisarjaa. Positiivinen arvo tarkoittaa, että ensimmäinen muutos hyödyttää enemmän toisen muutoksen ollessa mukana.', '',
           '| Vertailu | Yhteisvaikutus DPS | 95 % välin puolileveys |','|---|---:|---:|']
    labels={'frenzy':'Blood Frenzy 0 → 2 × +56 Crit Rating','naturalist':'Naturalist 2 → 5 × +12 Weapon DPS','heart':'Heart of the Wild 2 → 5 × +40 Strength','rend':'Rend and Tear 2 → 5 × ulkoinen bleed (omat Rake ja Rip pois)','feralheart':'Feralheart Bands × Feralheart Walkers, kaksi muuta setin osaa','devilsaur0':'Devilsaur Gauntlets × Devilsaur Leggings, perus-Hit','devilsaur90':'Sama Devilsaur-pari, +90 Hit Rating','devilsaur-by-hit':'Hit-lisän vaikutus Devilsaur-parin yhteishyötyyn','furor-by-shapeshifter-by-shifting-power':'Furor × Natural Shapeshifter, Shifting Power päällä vs pois'}
    for r in tests:
        if r['group'] in labels: notes.append(f"| {labels[r['group']]} | {fmt(r['delta_dps'])} | ±{fmt(r['ci95_halfwidth_dps'])} |")
    notes+=['','Talenttiriveillä molemmat buildit käyttävät 51 pistettä. Vaihtopisteet, varusteet, APL ja ajotunnisteet löytyvät [koemäärityksestä](factorial.py) ja [tuloksista](talent-gear-synergies.json). Taulukon kahdeksan tai neljän solun erot sisältävät kyseisen rotaation reaktion resurssimuutokseen.',
            '', '### Nature’s Reach ja Hit Rating','']
    for r in tests:
        if r['group']=='reach':notes.append(f"- +{r['added_hit_rating']} Hit Rating. Nature’s Reachin toisen pisteen arvo Thick Hideen verrattuna oli {fmt(r['delta_dps'])} ±{fmt(r['ci95_halfwidth_dps'])} DPS.")
    notes+=['','Jokainen Hit-lisä on suhteessa samaan Mark of Fordring -settiin. Testipisteiden välinen raja ja hyökkäyskulman painotusherkkyys löytyvät [respec-aineistosta](respec-triggers.json).']
    (HERE/'SYNERGY_DISCOVERIES.md').write_text('\n'.join(notes)+'\n')
    doc=['# Mission 005 — Feral Synergy Lab','',f"Level 60 Night Elf Druid. Tutkimuksessa suoritettiin {coverage['total_simulated_iterations']:,} iteraatiota ja kuusi erillistä golden-ajoa. Engine on WoWSims Forever `{coverage['engine_commit']}`, patch 1.60.1. Blizzardin viimeisin tarkistuksessa löytynyt hotfix oli 1.12.2026. Julkaisun v1.0.23 jälkeinen master päivitti Icy Chillin ja kaksi item-procia. [Patch Gate](ENGINE_VALIDATION.json) · [Blizzard](https://worldofwarcraft.blizzard.com/en-us/news/24315281)",
         '', '## Cat','',f"180 sekunnin raid-Demonilla selustasta kärkeen valitun kokonaisuuden riippumaton tulos oli **{fmt(leader['holdout']['mean'])} ±{fmt(leader['holdout']['ci95_halfwidth'])} DPS**. Talentit `{leader['build']}`, APL `{leader['apl']}`. Tulos koskee kokeiltuja kokonaisuuksia. [Koko gear, enchantit ja verrokit](cat-bis.json) · [Yhteisvaikutukset](SYNERGY_DISCOVERIES.md)",
         '', '## Bear','', '60 sekunnin raid-MT, yksi level 63 Demon. Alla ovat riippumattoman otoksen Pareto-vaihtoehdot. HPS, cadence ja iskujen parametrit määrittelevät, kuinka paljon riskiä tämä testi näyttää. [Healer ja encounter](bear-contexts.json) · [EHP, Rage, TMI ja luottamusvälit](bear-bis.json)','',
         '| Gear | Talentit | TPS | DTPS | Death % |','|---|---|---:|---:|---:|']
    for r in sorted(front,key=lambda r:r['metrics']['tps'],reverse=True):
        m=r['metrics']; doc.append(f"| {r['family']} | `{r['talents']}` | {fmt(m['tps'])} | {fmt(m['dtps'])} | {fmt(100*m['death_probability'])} |")
    doc+=['','## Hakukattavuus','','| Koe | Pyyntöjä | Iteraatioita |','|---|---:|---:|']
    for k,v in coverage['by_store'].items():doc.append(f"| {k} | {v['requests']} | {v['iterations']} |")
    doc+=['','Vain rajattu osa gear-universumista päätyi kokonaisiin simuloituihin setteihin. Yhden slotin ranking käyttää täydellistä vertailusettiä. Sen ensimmäisiä rivejä ei voi yhdistää suoraan parhaaksi setiksi. Live-saatavuus, tuntematon proc ja puuttuva hankintahinta vaativat kohdekohtaista tarkistusta. Dynaamisen hyökkäyskulman tulokset ovat staattisten encounterien sekoitusarvioita. [Kattavuus](search-coverage.json) · [Gear-universumi](gear-universe.json)',
        '', '## Käyttö','', 'Sormusten ja trinkettien parit, ase- ja enchant-kokeet sekä slot-vaihdot ovat hakemiston CSV-tiedostoissa. [Smart BiS](smart-bis.json), [yhteinen hankintapolku](dual-spec-progression.json) ja [dungeonit](dungeon-roadmap.json) kokoavat käytännön vaihtoehdot. [Toisto ja vienti](OPTIMIZER_ARCHITECTURE.md) · [Testit](tests.txt)']
    smart=get('smart-bis')['cat']
    winner=smart['restricted']['default_pool']['winner']
    default=next(r for r in smart['profiles'] if r['id']==winner)
    doc+=['','## Käytännön hankinta', '',f"Valinnaisen Darkmoon-reitin sisältävässä kärjessä oli Amulet of the Darkmoon. Oletushaun vahvistettu ehdokas tuotti **{fmt(default['holdout']['mean'])} ±{fmt(default['holdout']['ci95_halfwidth'])} DPS**. Sen kaulakorun item ID on {default['gear']['items'][1]['id']}. Idol of the Dream vaatii hahmon oman Enchantingin. [Profiilit ja hankintavaiva](smart-bis.json) · [Lähteet](gear-source-supplement.json)",
        '', '## Pari- ja slottikokeet','']
    for kind,label in [('ring','Sormukset'),('trinket','Trinketit')]:
        with (HERE/(kind+'-combinations.csv')).open() as f:
            rows=list(csv.DictReader(f))
        confirm=[r for r in rows if r['context']=='cat-raid' and r['phase']=='confirm']
        best=max(confirm,key=lambda r:float(r['dps']))
        hold=next(r for r in rows if r['phase']=='holdout' and r['context']==best['context'] and
                  all(r[k]==best[k] for k in ['first_id','second_id','on_use_order']))
        doc.append(f"- {label}. Varmistusajon kärkeen valittiin {hold['first']} + {hold['second']}. Holdout-ero saman tutkimuksen verrokkipariin oli {fmt(float(hold['delta_dps']))} ±{fmt(float(hold['ci95_half_dps']))} DPS. [Kaikki parit]({kind}-combinations.csv)")
    doc+=['','Slottitaulukot pitävät muut varusteet ja talentit vakiona. Pari- ja slottikokeiden voittajia ei ole kaikkia ristiin optimoitu yhdessä Cat-kärkisetin kanssa. Hankintavaivan mallin hinnat ja tuntemattomat drop ratet ovat käyttäjän syötteitä.','',
          '## Iltapäivän patch-tarkistus','','Master eteni haun käynnistymisen jälkeen. Uuden commitin kahdessa golden-ajossa, kahdessa Cat-finalistissa ja viidessä Bear-finalistissa verratut otosparit täsmäsivät. Julkaistut rankingit käyttävät aamun yhteistä lukkoa. [Muutos ja yhdeksän kontrolliajoa](gate/late-master.md)']
    (HERE/'MISSION_005_REPORT.md').write_text('\n'.join(doc)+'\n')
if __name__=='__main__':main()
