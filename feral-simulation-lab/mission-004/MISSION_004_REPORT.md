# Mission 004 · Integration & Independent Benchmark

**WoW Forever 1.60.1, 3.12.2026.** Tutkimus vahvisti käytännöllisen ja pienimuotoisen integraation. Vie leveling-järjestys Leveling Codexiin ja paikalliset painot Sharpie’s Gear Judgeen, säilytä simulaatiopyynnöt sekä patch-provenance omassa labissa. Gear Judge Talents sopii riippumattomaksi build-verrokiksi. [Integration audit](INTEGRATION_AUDIT.md) · [Kopioitavat exportit](export-samples.json)

## Mitä ajettiin

- **Talent Evolution** seuloi 216 pyyntöä 1 000 iteraatiolla ja varmisti 36 pyyntöä 20 000 iteraatiolla, 12 gear/stat/encounter-kontekstissa. Export-painojen kontrolli ja yhdeksän paikallista stat-perturbaatiota ajettiin 20 000 iteraatiolla. Jokaisen ajon request ja DPS-otokset säilyvät pakattuina. [Talent Evolution](talent-evolution.json) · [Talent-ajot](evolution-runs/) · [Painot](export-stat-weights.json) · [Painoajot](weight-runs/)
- **Sharpie-benchmark** ajoi kaksi engineä 11 samalla 20 000 iteraation requestilla, lisäsi kolme 20 000 iteraation Claw-ablaatiota ja toisti täydellisen 1 000 iteraation Mission 001 -referenssin labin enginellä. Vakioitu todellinen koe sekä yksi diagnosoitu fork-hylkäys tallennettiin. Erillinen `sgjsim`-smoke käytti tekijän Fury-skenaariota ja neljää stat-nudgea. [Benchmark](SHARPIE_BENCHMARK.md) · [Engine-data](sharpie-engine-benchmark.json)
- **Addonien offline-testit** käyttivät alkuperäisiä pinattuja Lua-parsereita. Leveling Codex säilytti kaikkien viiden polun 51 pisteen järjestyksen. Codex-loot ja Sharpie’s Laboratory palauttivat tuodun profiilin, ja SGJ Pawn tallensi custom-painot. Tulokset todennettiin fixture-ympäristössä. Kaikki 17 testiä läpäistiin. [Export capability matrix](export-capabilities.csv) · [Testiloki](tests.txt)

## Miten päätökset muuttuivat

| Asetelma | Varmistettu 20 000 iteraation tulos ja päätös |
| --- | --- |
| Pre-BiS, selusta, 180 s | Nature’s Reachin 1 pisteen siirto Thick Hideen **−9,47 ± 0,25 DPS** ja 2 pisteen **−19,18 ± 0,27 DPS**. Säilytä Hit-talentti tällä gearilla. |
| Sama control +45 Hit Rating | Nature’s Reachin yksi piste voidaan siirtää Thick Hideen täsmälleen samoilla DPS-otoksilla. Kahden pisteen siirto maksoi **−7,21 ± 0,24 DPS**. Seuraus on yhden pisteen tarjous juuri tässä gearissa. |
| Sama control +60 Hit Rating | Molemmat Nature’s Reach -pisteet voidaan siirtää Thick Hideen ilman muutosta DPS-otoksissa. Siirto Natural Shapeshifteriin tuotti **+2,20 ± 0,11 DPS** ja noin 3 464 vähemmän käytettyä Manaa per 180 s. Myös +56 Crit/+40 Expertise -yhdistelmässä hyöty oli **+1,41 ± 0,09 DPS**. |
| Pre-BiS, vain edestä | Shredding Attacks 3/3 → Thick Hide 3/3 mittasi **+0,02 ± 0,22 DPS** Claw-APL:llä. Valitse utilityn perusteella, jos hyökkäyskulma todella pysyy edessä. Vaihtuva hyökkäyskulma edellyttää erillistä mallia. |
| Pre-BiS, 6 × 5 s etäisyysjakso | Furor 5→3 ja Feral Swiftness 0→2 tuotti **+15,84 ± 0,25 DPS** liikkuvassa kokeessa ja **−1,40 ± 0,11 DPS** vastaavassa stationary-kokeessa. Hitillä kompensoidussa liikuntakontekstissa vaihtoehtoinen donor Nature’s Reach antoi **+15,75 ± 0,25 DPS** kontrolliin verrattuna. |
| Devilsaur 2p -variantti | Gearipari muuttaa vertailukohtaa, mutta ei tässä yksin vapauttanut molempia Reach-pisteitä. Sama siirto Thick Hideen maksoi **−18,59 ± 0,27 DPS**. Tarkista gear ja koko attack table ennen talent-vaihtoa. |

“+45 Hit Rating” ja “+60 Hit Rating” ovat tämän varustesetin kontrolloituja lisäyksiä, eivät yleisiä pelin cap-arvoja. Rating-lisäykset eivät edusta nimettyjä tulevia raidesineitä. Seulonta valitsi kullekin testatulle buildille kahdesta soveltuvasta APL:stä parhaan ja varmisti kärkiehdokkaat sekä keskeiset donor-vaihtoehdot. `±` on paritetun per-iteration DPS-eron 95 %:n normaalivälin puolileveys. [Täydet tulokset ja setupit](talent-evolution.json)

## Riippumaton vertailu ja patch

Sharpie’s Talentsin Cat Raid -loppubuild oli sama kuin Mission 002–004:n lab-kontrolli. Julkinen fork ei hyväksynyt alkuperäisen Mission 001 -requestin buffirankkia. Yhteisen Claw-kontrollin DPS-eron suurin lähde oli 110 % vs. 140 % -weapon coefficient. Yhden kentän ablaatio poisti noin 88 % erosta. Feralheart-energian ja Devilsaurin set-kynnyksen erot paikannettiin erillisillä varusteajoilla ja lähdekoodilla. SimStudioon julkaistut taulukot ja lähdekoodikommentit eivät sisältäneet sen täydellistä leveling-mallia tai raid-gear-syötettä. [Sharpie Benchmark](SHARPIE_BENCHMARK.md)

Talented 0–5:n aikataulut siirtävät ensimmäisen pisteen leveleille 10–5 ja 51. pisteen tasoille 60–55. Well Rested rankkien 4–20 % kerroin tuotiin ehdolliseen rested-malliin. Thrillin ja profession-perkkien vaikutukset sekä Legacy Point -reitit perustuvat Forever-lähteisiin. Rested-kertymää, perk-refreshiä tai tuntinopeuksia ei mitattu live-clientissä. [Legacy-tutkimus](LEGACY_RESEARCH.md) · [Aikataulut](legacy-leveling-schedules.json)

WoWSimsissa uusin release ja master vastasivat Mission 003:n havaintoa. Tietokannan semanttinen vertailu löysi vain 140 spell-ikonin muutoksen. Patch-valitsin tuotti kohdennetun suunnitelman Blizzardin 1.12. hotfixuille ja säilytti Mission 003:n Stamina-validoinnin. Avoimet client-testit ja puuttuva engine-pariteetti on merkitty yhdessä lähteensä kanssa. [Patch Intelligence](PATCH_INTELLIGENCE.md) · [Uusinta-ajojen suunnitelma](patch-rerun-plan.json) · [Havaittu upstream](upstream-observation.json)

## Toisto

Aja labin juuresta `bash mission-002/engine.sh`, sitten `python3 mission-004/evolution.py`, `python3 mission-004/stat_weights.py` sekä `python3 -m unittest discover -s mission-004 -v`. Kun Lua 5.4 ja ulkoiset lähdecheckoutit ovat saatavilla, aseta testien ympäristöön `FCC_CODEX_SOURCE`, `FCC_SGJ_SOURCE` ja `FCC_SGJ_LAB_SOURCE` pinatuiksi kansioiksi. Tämä ajaa alkuperäiset parserit stubeilla vain paikallisissa Lua-tiloissa. Käyttökomennot ja lähdecommitit ovat auditoinneissa. [Export-ohjeet](INTEGRATION_AUDIT.md) · [Parseritestit](test_exports.py)

Fork-vertailuun käytä [pinattua forkkia](https://github.com/Supersharpie/Forever/tree/51c67d6eec05405fab3d8d2cb74615d0c8ec263d), Mission 002:n Go/protoc-työkaluja, forkissa `make sim/core/proto/api.pb.go` ja käännä `go build -tags=with_db -o /polku/sgjcli ./cmd/wowsimcli`. Aja labissa `python3 mission-004/benchmark.py --fork /polku/Forever --fork-cli /polku/sgjcli`. Ablaatio käyttää samaa forkkia tilapäisessä kopiokansiossa, jossa `sim/core/spelldata/spells_auto_gen.go` efektin 687219 base points muuttuu 110:stä 140:een. Kun tuo testibinaari on käännetty, `claw_ablation.py` toistaa kolme vertailevaa ajoa. Julkaistu fork, muut addon-asennukset ja FCC:n tuotantokoodi säilyivät ennallaan.
