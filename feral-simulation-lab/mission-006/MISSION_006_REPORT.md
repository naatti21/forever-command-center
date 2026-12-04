# Mission 006 · Profession & Relic Intelligence

**Säilytä toistaiseksi Leatherworking + Skinning.** Dreamin hyöty on mitattavissa, mutta se vaihtelee hyökkäyskulman ja rotaation mukaan. Tarkista Hunterin valmius, varastoi Leatherworking-materiaalit ja varmista reseptin saatavuus ennen kuin maksat Enchanting-reitin. Tee uusi päätös noin levelillä 50–55. Collection ja progression eivät edellytä professionin vaihtoa tässä vaiheessa.

Laboratorio arkistoi 290 erillistä pyyntöä ja 1 392 000 iteraatiota. Lisäksi Cat- ja Bear-goldenit toistettiin. Moottori on WoWSims Forever fe67265b77c8c5ccda0ca425a96d56590222aee1. Peliversio on 1.60.1. [Moottorilukko](ENGINE_LOCK.json) · [Patch-tarkistus](PATCH_IMPACT_REPORT.md)

## Relicit ja rotaatio

- **Cat, 180 s selusta.** Idol of the Dream ja bleed-pool tuottivat 816,91 DPS. Howling Idol ja adaptive tuottivat 810,61 DPS. Paritettu ero oli 6,31 ± 0,24 DPS, noin 0,77 % Dream-setin tuloksesta. Howling nosti Shifting Powerin 21,95:stä 23,95 castiin verrattuna tyhjään slottiin kyseisten APL:ien välillä.
- **Cat, 180 s edestä.** Idol of Ferocity voitti Dreamin 0,69 ± 0,23 DPS samalla Claw-APL:llä. Dream pidensi Ripin kestoa, mutta rear-kokeessa keskimääräiset Rip-castit vähenivät 14,90 → 12,66 ja uptime 162,70 → 160,67 s. Debuff-uptime ja kesto mittaavat eri asioita.
- **Bear, raid MT.** Enraged Idol ja Ursine Twins olivat TPS:ssä käytännössä tasoissa (0,38 ± 1,45 TPS). Ursine Twins nosti Primal Biten 9,97:stä 10,55 castiin 60 sekunnissa. Enraged on hankittavissa ennen raidimateriaalia. Brutality johti simuloidussa dungeon-packissa. Mark of Urs’endris vähensi DTPS:ää -11,49 ± 0,03 verrattuna tyhjään slottiin. Sen todellinen hankintalähde jäi avoimeksi.
- **Feralheart 4p.** Isoloitu testi piti kaulakorun, APL:n ja talentit ennallaan. Feralheartin neljännen palan kontekstissa Dreamin lisähyöty muuttui -0,87 ± 0,30 DPS verrattuna 3p-kontekstiin. Bracer-vaihto muuttaa myös sen statsit.

[Cat-ranking](cat-relic-ranking.csv) · [Bear-ranking](bear-relic-ranking.csv) · [Paritetut idolivertailut](relic-head-to-head.json) · [Talentti- ja gear-synergiat](relic-talent-gear-synergies.json)

## Professionit ja tili

Tilin pienin vähän ylläpitoa vaativa vaihtoehto säilyttää Druidin nykyiset ammatit, pitää Magen Tailoring + Enchanting -suunnitelman avoinna ja käyttää Hunterilla Mining + Herbalismia, jos Druid ehtii kerätä Leatherworkingin nahat. Jos Druid vaihtaa Enchantingiin, Hunterin Skinning + Mining pitää materiaalivirran käynnissä. Jos Mage on jo investoinut Enchantingiin, säilytä sen reseptit ja Disenchanting. BoE Artisan’s Tier ja Ursine Twins voidaan hankkia toiselta crafterilta, kun raidimateriaalit ovat saatavilla. BoP Dreamin craft ja trade-mahdollisuus tarkistetaan ennen vaihtoa.

36 paria luokiteltiin henkilökohtaisten mitattujen vaihtoehtojen, ammatin erikoishyötyjen ja hankintakulujen mukaan. Ase- ja explosive-vaihtoehdoille on kohdennettuja ajoja. Kaupattavia craft-palveluita ja materiaaleja voi verrata ostohintaan erikseen. Täyden kattavuuden viides hahmo kannattaa, jos vältetty ostokustannus ja todellinen käyttö kattavat leveling- ja ylläpitokulun. AH-hinnat, levutusaika ja gold/hour jätettiin käyttäjän syötteiksi.

[36 paria](profession-pair-ranking.json) · [Tilivaihtoehdot](account-profession-plans.json) · [Vaihtokriteerit ja materiaalit](profession-transition-roadmap.json) · [Kustannusmalli](profession-cost-model.json)

## Raid-horisontti ja avoimet kohdat

Tier 1:n luotettava kokonaisrankkaus odottaa raidien avautumista ja 4.12. Grovekeeper Rage 3p/5p -muutosten mekanismitukea. Yhden laillisen Artisan’s Tier -osan sekasetit simuloitiin erillään pre-raid-rankingista. Barkskin- ja Challenging Roar -tulokset ovat cooldown-pohjaisia arvioita. Hakukattavuus on rajattu testattuihin APL:iin, varusteperheisiin ja encountereihin. 1 000 iteraation synergia- ja stat-herkkyystulokset ovat seulontaa. Live-asiakkaan bind- ja unlearn-käytöstä, koko profession-reseptikirjasta, pakotetusta powershiftingistä ja uusien aitojen raidikontekstien proceista jäi avoimia kohtia.

[Tier- ja patch-näyttö](PATCH_IMPACT_REPORT.md) · [Sekasetit](mixed-set-ranking.json) · [Raaka-ajot](runs) · [Testit](tests.txt)

## Kohdennetut profession- ja Tier-varmistukset

- **Cat, samalla 180 s vertailulla.** Blacksmithing + Enchanting saavutti 822,34 DPS Legionite Glaivella ja Dreamilla. Enchanting + Engineering saavutti 820,54 DPS Goblin Sapper Chargella ja Dreamilla. Sapper-vertailussa syntyi myös 3,15 DTPS. Näillä ajoilla vertaillaan käytössä olevaa itemiä tai gadgetia. Ammattiosaamisen laajempi arvo riippuu niitä koskevista hankintakuluista ja käytöstä.
- **Bear, raid MT.** Legionite Glaive nosti Brutality-profiilin 2 095,96 → 2 193,95 TPS. DTPS nousi 530,95 → 568,70. Engineering ja Glaive yhdessä saavuttivat 2 234,14 TPS ja 578,19 DTPS.
- **Vastaava idoli ja APL, yksi Tier-osa.** Grovekeeper Mitts maksoi Catille **5,19 ± 0,07 DPS** Dreamin kanssa. Grovekeeper Gauntlets antoi Bearille Enraged Idolin kanssa **78,69 ± 1,24 TPS** ja nosti DTPS:ää **2,81 ± 0,30**. Vaikutukset sisältävät varusteen stat- ja set-muutokset. Ne kuvaavat yksittäistä laillista Artisan-osaehdokasta raidiavaamisen jälkeen.
- **Shifting Power pois APL:stä.** Howling Idol ja tyhjä slotti tuottivat identtiset 661,89 DPS samoilla 20 000 iteraation syötteillä. Dream tuotti 687,74 DPS. Howlingin tehokkuus edellyttää, että APL todella käyttää Shifting Poweria.

[Profession-ajot](profession-trials.json) · [Yhdistelmäkokeet](combination-probes.json) · [Vakioidut Tier-osavertailut](matched-tier-holdouts.json)
