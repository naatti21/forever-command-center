"""Generate the Finnish decision report from published holdouts."""
import csv
import gzip
import json
import statistics
from common import HERE,REV, engine,bear
from relic_lab import ci
from profession import write

def main():
    rows=engine.load(HERE/'relic-results.json')
    def pair(ctx,a,b,metric):
        run=[next(x for x in rows if (x['context'],x['item_id'],x['variant'],x['stage'])==(ctx,i,'base','holdout')) for i in [a,b]]
        d=[x-y for x,y in zip(*(bear.measurements(bear.read(q['run']),metric) for q in run),strict=True)]
        return dict(context=ctx,metric=metric,first=a,second=b,delta=statistics.mean(d),ci95_half=ci(d),runs=[r['run'] for r in run])
    comparisons=[
      pair('raid-rear-180',220606,272427,'dps'),pair('raid-front-180',22397,220606,'dps'),
      pair('raid-mt',272428,279251,'threat'),pair('raid-mt',263435,0,'dtps')]
    write('relic-head-to-head',dict(rows=comparisons))
    files=list((HERE/'runs').glob('*.json.gz'))
    iterations=0
    for p in files:
        with gzip.open(p) as f: r=json.load(f)
        assert r['engine_commit']==REV
        iterations+=r['request']['simOptions']['iterations']
    outf=lambda v:f'{v:,.2f}'.replace(',',' ').replace('.',',')
    fmt=lambda x:outf(x['delta'])+' ± '+outf(x['ci95_half'])
    text=['# Mission 006 · Profession & Relic Intelligence','',
       '**Säilytä toistaiseksi Leatherworking + Skinning.** Dreamin hyöty on mitattavissa, mutta se vaihtelee hyökkäyskulman ja rotaation mukaan. Tarkista Hunterin valmius, varastoi Leatherworking-materiaalit ja varmista reseptin saatavuus ennen kuin maksat Enchanting-reitin. Tee uusi päätös noin levelillä 50–55. Collection ja progression eivät edellytä professionin vaihtoa tässä vaiheessa.',
       '',f'Laboratorio arkistoi {len(files)} erillistä pyyntöä ja {iterations:,} iteraatiota. Lisäksi Cat- ja Bear-goldenit toistettiin. Moottori on WoWSims Forever {REV}. Peliversio on 1.60.1. [Moottorilukko](ENGINE_LOCK.json) · [Patch-tarkistus](PATCH_IMPACT_REPORT.md)',
       '', '## Relicit ja rotaatio','',
       '- **Cat, 180 s selusta.** Idol of the Dream ja bleed-pool tuottivat 816,91 DPS. Howling Idol ja adaptive tuottivat 810,61 DPS. Paritettu ero oli '+fmt(comparisons[0])+' DPS, noin 0,77 % Dream-setin tuloksesta. Howling nosti Shifting Powerin 21,95:stä 23,95 castiin verrattuna tyhjään slottiin kyseisten APL:ien välillä.',
       '- **Cat, 180 s edestä.** Idol of Ferocity voitti Dreamin '+fmt(comparisons[1])+' DPS samalla Claw-APL:llä. Dream pidensi Ripin kestoa, mutta rear-kokeessa keskimääräiset Rip-castit vähenivät 14,90 → 12,66 ja uptime 162,70 → 160,67 s. Debuff-uptime ja kesto mittaavat eri asioita.',
       '- **Bear, raid MT.** Enraged Idol ja Ursine Twins olivat TPS:ssä käytännössä tasoissa ('+fmt(comparisons[2])+' TPS). Ursine Twins nosti Primal Biten 9,97:stä 10,55 castiin 60 sekunnissa. Enraged on hankittavissa ennen raidimateriaalia. Brutality johti simuloidussa dungeon-packissa. Mark of Urs’endris vähensi DTPS:ää '+fmt(comparisons[3])+' verrattuna tyhjään slottiin. Sen todellinen hankintalähde jäi avoimeksi.',
       '- **Feralheart 4p.** Isoloitu testi piti kaulakorun, APL:n ja talentit ennallaan. Feralheartin neljännen palan kontekstissa Dreamin lisähyöty muuttui '+fmt(engine.load(HERE/'isolated-feralheart.json')['contrast'])+' DPS verrattuna 3p-kontekstiin. Bracer-vaihto muuttaa myös sen statsit.',
       '', '[Cat-ranking](cat-relic-ranking.csv) · [Bear-ranking](bear-relic-ranking.csv) · [Paritetut idolivertailut](relic-head-to-head.json) · [Talentti- ja gear-synergiat](relic-talent-gear-synergies.json)',
       '', '## Professionit ja tili','',
       'Tilin pienin vähän ylläpitoa vaativa vaihtoehto säilyttää Druidin nykyiset ammatit, pitää Magen Tailoring + Enchanting -suunnitelman avoinna ja käyttää Hunterilla Mining + Herbalismia, jos Druid ehtii kerätä Leatherworkingin nahat. Jos Druid vaihtaa Enchantingiin, Hunterin Skinning + Mining pitää materiaalivirran käynnissä. Jos Mage on jo investoinut Enchantingiin, säilytä sen reseptit ja Disenchanting. BoE Artisan’s Tier ja Ursine Twins voidaan hankkia toiselta crafterilta, kun raidimateriaalit ovat saatavilla. BoP Dreamin craft ja trade-mahdollisuus tarkistetaan ennen vaihtoa.',
       '', '36 paria luokiteltiin henkilökohtaisten mitattujen vaihtoehtojen, ammatin erikoishyötyjen ja hankintakulujen mukaan. Ase- ja explosive-vaihtoehdoille on kohdennettuja ajoja. Kaupattavia craft-palveluita ja materiaaleja voi verrata ostohintaan erikseen. Täyden kattavuuden viides hahmo kannattaa, jos vältetty ostokustannus ja todellinen käyttö kattavat leveling- ja ylläpitokulun. AH-hinnat, levutusaika ja gold/hour jätettiin käyttäjän syötteiksi.',
       '', '[36 paria](profession-pair-ranking.json) · [Tilivaihtoehdot](account-profession-plans.json) · [Vaihtokriteerit ja materiaalit](profession-transition-roadmap.json) · [Kustannusmalli](profession-cost-model.json)',
       '', '## Raid-horisontti ja avoimet kohdat','',
       'Tier 1:n luotettava kokonaisrankkaus odottaa raidien avautumista ja 4.12. Grovekeeper Rage 3p/5p -muutosten mekanismitukea. Yhden laillisen Artisan’s Tier -osan sekasetit simuloitiin erillään pre-raid-rankingista. Barkskin- ja Challenging Roar -tulokset ovat cooldown-pohjaisia arvioita. Hakukattavuus on rajattu testattuihin APL:iin, varusteperheisiin ja encountereihin. 1 000 iteraation synergia- ja stat-herkkyystulokset ovat seulontaa. Live-asiakkaan bind- ja unlearn-käytöstä, koko profession-reseptikirjasta, pakotetusta powershiftingistä ja uusien aitojen raidikontekstien proceista jäi avoimia kohtia.',
       '', '[Tier- ja patch-näyttö](PATCH_IMPACT_REPORT.md) · [Sekasetit](mixed-set-ranking.json) · [Raaka-ajot](runs) · [Testit](tests.txt)']
    (HERE/'MISSION_006_REPORT.md').write_text('\n'.join(text).replace(f'{iterations:,}',f'{iterations:,}'.replace(',',' '))+'\n')
if __name__=='__main__':main()
