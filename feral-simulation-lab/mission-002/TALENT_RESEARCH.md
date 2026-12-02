# Mission 002 · Dynamic Talent Value Engine

Kaikki tulokset ovat Night Elf level 60 Feral Cat -moottoriajoja. Mission 001:n engine-lukko, tulokset ja alkuperäiset ZIP-julkaisut säilyvät. Mission 002 käyttää omaa engine-lukkoa ja omaa tulosaineistoa.

## Patch Gate · 2.12.2026

WoWSims Foreverin viimeisin GitHub-julkaisu tarkistushetkellä oli `v1.0.22` (`d7a4d6760dc44`). Blizzard nosti 1.12. Staminan Health-kertoimen 10:stä 15:een 20 Staminan yläpuolella. Upstream toteutti muutoksen julkaisun jälkeen PR:ssä #1342. Mission 002 käyttää uutta käyttötarkoitukseen validoitua upstream-committia `eaf385d96a62657790529a5002896c7fba9604ca`. Lukittu checkout rakennettiin Go 1.27.3:lla, protoc 36.2:lla ja `with_db`-tagilla. [Blizzardin hotfixit](https://worldofwarcraft.blizzard.com/en-us/news/24315281/wow-forever-hotfixes-december-1-2026) · [WoWSims-julkaisu](https://github.com/wowsims/forever/releases/tag/v1.0.22) · [PR #1342](https://github.com/wowsims/forever/pull/1342) · [Commit](https://github.com/wowsims/forever/commit/eaf385d96a62657790529a5002896c7fba9604ca)

- Game patch on `1.60.1`. Items pysyi buildissa `1.60.1.71139`, ja dataan kirjattu hotfix-tunniste nousi 114497:stä 114510:een. Druid pysyi buildissa `1.60.1.71091`, tunnisteessa 114408, ja racialit samassa buildissa tunnisteessa 114405. Talent-puun ja Adaptive Cat -presetin lähdetiedostoissa ei ollut näiden commitien välillä muutoksia. Ferocious Biten rank-rekisteröinti vaihtoi kovakoodatuista ID:istä ladder-hakuun. Uudempi branch sisältää myös item bleed -armor-muutoksia. [Lukko](ENGINE_LOCK.json) · [Game data](patch/game-data-comparison.json) · [PR #1343](https://github.com/wowsims/forever/pull/1343)
- Uusintatarkistuksessa julkaisu oli edelleen `v1.0.22`. Tuolloin näkyneet kolme lukon jälkeistä committia koskivat Shamanin Fire Novan rankeja ja SIML-nimitaulua. Tutkituissa Cat-profiileissa ei ole Fire Novaa, joten Cat-ajot pidettiin samalla lukitulla commitilla. [Uusintatarkistus](patch/upstream-recheck.json) · [Tiedostodiffi](patch/upstream-change-audit.json) · [Lopputarkistus](patch/upstream-final-observation.json)
- Kaksi uutta 1 000 iteraation Cat-replayta täsmäsivät otos otokselta. Vanha ja uusi antoivat samalla syötteellä 903,928446 DPS. Fresh-, Dungeon-, Easy-, No-PvP- ja Pre-BiS-baselinet täsmäsivät. Pre-BiS:n erillinen 20 000 iteraation uusintavertailu täsmäsi myös. [Gate](patch/gate.json) · [Viiden profiilin vertailu](patch/baseline-comparison.csv)
- Sama Cat character sheet antoi 314 Staminalla 4 443 Healthia vanhassa ja 5 913 uudessa enginessä. Bonus-Staminan kokeessa toteutunut lisäkerroin oli 10 ja 15. Upstreamin Health/Stamina-, Druid- ja CLI-testit läpäistiin. [Vanha sheet](patch/health-forever.json) · [Uusi sheet](patch/health-mission-002.json) · [Upstream-testit](patch/upstream-tests.txt)
- Kaikki viisi gear-profiilia tarkistettiin uuden item DB:n ID- ja tasotietoja vasten. Tulevia raid-tierejä ei lisätty. Gear-kuormien saatavuuden pohjana ovat Mission 001:n pre-raid-lähteet. Raakadatassa säilyy kunkin ajon tarkka equipment-payload. [Itemtarkistus](patch/gear-verification.json)

## Pistearvot ja vaihtoehtoiskustannus

A käyttää jokaiselle talentille laillista yhteistä taustabuildia. Sen muut rankit, gear, encounter ja APL pysyvät samoina koko 0 → max-rank-asteikolla. Jos tier vaatii lisäpisteitä, taustaan lisätään etukäteen kontrollipisteitä ja vapautetaan muualla paikka täydelle rankille. Sammuva suora prerequisite-ketju poistetaan yhteisestä taustasta. Lailliseen A-buildiin voi jäädä käyttämättömiä pisteitä.

B pitää aina 51 pistettä. Se nostaa kohderankkia ja valitsee yhden nimetyn donor-pisteen, kun laillinen vaihto on mahdollinen. Jos donor-vaihto ei riitä, B tallentaa koko laillisen muutoksen `changes`-kenttään. B:n delta on vaihdon nettohyöty. Sen arvo on ehdollinen nimetylle donorille ja APL:lle. Eri donorit voivat tuottaa eri hinnan. [A-pistearvot](talent-rank-values.csv) · [B-vaihdot](talent-swap-values.csv) · [Riippuvien talenttien poistokokeet](talent-dependency-bundles.csv)

Kaikkien 34 tutkitun talentin jokainen rank testattiin peräkkäisenä yhden pisteen lisäyksenä. Katalogi sisältää jokaisen pelidatan talentin, tarkan nimen, spell- ja definition-ID:n, tierin, max rankin, prerequisiten ja rank-kohtaiset effect-parametrit. Mittaus kattaa koko Feral-puun ja valitut Balance- ja Restoration-talentsit, joilla on damage-, resource-, utility- tai caster-weaving-yhteys. Pure Cat -APL:n ulkopuoliset caster- ja healer-talentsit eivät kuulu DPS-hakuun. Omen of Clarity rekisteröityy moottorissa luokan passiivina ja sen upstreamin 2 PPM on yhä placeholder. [Talent-katalogi](talent-catalog.json)

## Koeasetelma

- Seulonnassa oli 1 000 iteraatiota lähtöseedillä 101. Varmistuksissa oli 20 000 iteraatiota erillisellä lähtöseedillä 95001. Vertailujen DPS-erot laskettiin iteraatiokohtaisesti, ja 95 % CI on paritetun eron normaalilikiarvo. Prosentit ja niiden CI:t on skaalattu referenssin keskiarvolla. Seulonnan välit ovat nimellisiä useiden vertailujen vuoksi.
- Gearit ovat Fresh 60, Dungeon, Easy pre-raid, No-PvP ja optimoitu Pre-BiS. Talentin pistearvo määritettiin kaikilla viidellä. Erillinen stat-sweep muuttaa Agilitya, Strengthiä, Critiä, Hitiä, Expertisea, Hastea tai Weapon DPS:ää yhdellä akselilla kerrallaan. Lisä-Crit on ratingia, 14 rating / 1 prosenttiyksikkö. [Gear scaling](talent-gear-scaling.csv)
- APL-vertailu 0/3–3/3 sisältää Adaptive, Shred, Claw, Shred vain Clearcastingilla, Bleed ja Bite -suuntaiset APL:t. Lupaaville buildeille kokeiltiin myös erillistä Energy-poolin ja Shifting Power -rajan viritystä. [Builder-seulonta](builder-ranking.csv) · [Builder-varmistukset](builder-confirmation.csv)
- Synergia on 2 × 2 -asetelman erotusten erotus `D11 − D10 − D01 + D00`. Molempien tekijöiden erillisvaikutukset lasketaan samasta `D00`-kontrollista. Rend and Tear -koe vaihtaa puuttuvan ja jatkuvan ulkoisen bleedin välillä samalla APL:llä, jonka omat bleedit on poistettu. Elune's Light otettiin pois erikseen ja Night Elf pysyi rotuna. [Synergiat](talent-synergies.csv)
- Encounter-seulonta käyttää yhtä level 63 Demonia 3 731 lähtöarmorilla ja pituuksia 30, 60, 180 ja 300 sekuntia. Raid-buffit seuraavat Mission 001:tä. Dungeon-versiossa on Mark of the Wild, Battle Shout ja Sunder Armor. Solo-versiossa ulkoiset buffit ja debuffit puuttuvat. Kolmen kohteen kokeessa Rake kohdistuu enintään kolmeen kohteeseen. Katkonaisen uptime-kokeen APL liikkuu määräaikoina 25 yardiin ja takaisin 5 yardiin. Kävely ja GCD voivat siirtää tauon toteutunutta pituutta. Encounterin 51 pisteen `shred3` on Mission 001:n täysi baseline. `shred0` ja `shred2` ovat swap-ladderin vaihtoehtoja, joissa myös donor-pisteet voivat erota. Yksittäisen talentin kausaalinen vertailu on erillisessä talenttisensitiivisyystaulukossa. Facing on moottorissa staattinen, joten erillisiä rear/front-ajoja ei tulkita kesken taistelun vaihtuvaksi kulmaksi. [Encounterit](encounter-sensitivity.csv) · [Talenttien encounter-herkkyys](encounter-talent-sensitivity.csv)

## Hakualgoritmi

Haku käynnistyy Mission 001:n buildeista, Shred-rankien laillisista buildeista, eri utility-profiileista ja pistevertailujen lupaavista 51 pisteen tuloksista. Kaksi hakukierrosta laajentaa parhaita ja eri utility-rooleja edustavia ehdokkaita. Jokainen kierros kokeilee sekä rank-tulosten perusteella priorisoituja että satunnaisotannalla valittuja laillisia yhden pisteen siirtoja. Mukana on 2–4 siirron hyppyjä. Parhaat arvioidaan kaikilla viidellä gearilla, ja finalistit varmennetaan erillisillä 20 000 iteraation seedeillä. Utility-tagit kuvaavat talenttijakoa. Cat/Bear-tankkimittaukset ovat Mission 001:n aineistossa. Haku on rajattu mitattuun ehdokasjoukkoon. [Hakuloki](search-audit.json) · [Build ranking](build-ranking.csv) · [Optimoidut buildit](optimized-builds.json)

## Pistearvot ja synergiat käytännössä

Pre-BiS:n kiinteällä Adaptive APL:llä Shredding Attacksin rank 1 maksoi **28,97 ± 1,15 DPS**. Sen omistaminen käynnisti maksetun Shredin liian varhain tällä APL:llä. Rank 2 palautti **23,44 ± 1,11 DPS** ja rank 3 lisäsi **31,76 ± 1,18 DPS**. Rankille 1 valittu Clearcasting-Shred nosti seulonnassa 751,47 DPS:n tuloksen 780,37 DPS:ään. Rank 0:n 780,44 DPS antaa mittakaavan tälle rotaatiovalinnalle. Rankin ja APL:n yhteensopivuus ratkaisee, miten 1 000 iteraation rank-arvoa tulkitaan. [A-pistearvot](talent-rank-values.csv) · [Builder-seulonta](builder-ranking.csv)

| Talentti ja rank-väli | Fresh 60 · DPS | Pre-BiS · DPS |
|---|---:|---:|
| Shifting Power 0 → 1 | +102,40 ± 0,83 | +127,70 ± 1,19 |
| Naturalist 0 → 5 | +45,69 ± 0,09 | +73,04 ± 0,16 |
| Rend and Tear 0 → 5 | +44,99 ± 0,12 | +68,05 ± 0,19 |
| Shredding Attacks 0 → 3 | +10,31 ± 0,68 | +26,23 ± 1,11 |
| Heart of the Wild 0 → 5 | +4,78 ± 0,45 | +15,70 ± 0,61 |
| Nature's Reach 0 → 2 | +12,67 ± 0,75 | +19,31 ± 1,21 |
| Blood Frenzy 0 → 2 | +14,50 ± 0,66 | +11,00 ± 1,03 |

Taulukko näyttää laillisen A-ladderin päätepisteet ja 95 % CI:t. Eri talenttien taustabuildit voivat erota, joten luvut ovat käyttökelpoisia oman rivinsä kontrolliin. Pre-BiS:llä yhden Feral Swiftness -pisteen vaihto Nature's Reachin rankiin 1 tuotti staattisessa rear-skenaariossa **+9,91 ± 1,11 DPS (+1,23 %)**. Vaihto Shredding Attacksin rankiin 1 tuotti Adaptive APL:llä **−28,97 ± 1,15 DPS (−3,71 %)**. [Päätepisteet](talent-value-summary.csv) · [51 pisteen vaihdot](talent-swap-values.csv)

Pre-BiS:n 1 000 iteraation synergiaseulonnassa Blood Frenzyn ja +112 Crit Ratingin yhteisvaikutus oli **+4,70 ± 1,02 DPS** erillisvaikutusten lisäksi. Nature's Reach ja +40 Hit Rating päällekkäistyivät **−9,12 ± 1,93 DPS**. Naturalist moninkertaisti +10 Weapon DPS:n vaikutusta **+1,95 ± 0,01 DPS** ja Heart of the Wild vahvisti +40 Strengthin hyötyä **+1,85 ± 0,02 DPS**. Rend and Tearin ulkoisen bleedin kontrollissa yhteisvaikutus oli **+42,41 ± 0,15 DPS**. Tämä kontrolli vertaa bleedittömyyttä jatkuvaan bleediin samalla APL:llä ja mittaa kahta ääripistettä. [Synergiat](talent-synergies.csv)

Mission 001:n täysi baseline tuotti 60 s rear-raid-encounterissa **848,61 DPS**. Samalla buildilla kolmen kohteen Rake-kokeessa mitattiin **792,25 DPS** ja aikataulutetuilla range-tauoilla **738,67 DPS**. Rake todella osui kaikkiin kolmeen kohteeseen. Multidot on tässä erillinen testattu APL, jonka tulos sisältää muiden kykyjen menetetyn käyttöajan. Aikataulutetut range-tauot näkyivät erillisessä debug-ajossa sekä poistumisena että paluuna. [Encounterit](encounter-sensitivity.csv)

## Varmistetut Shred-rajat ja encounter-herkkyys

Pre-BiS:n 20 000 iteraation varmistuksissa kullekin Shred-rankille valittiin oma APL. Selustassa Bleed + Pool tuotti rank 3:lla **808,97 DPS**. Clearcasting-Shred + Pool tuotti rankeilla 0–2 **782,46–782,80 DPS**. Ero rank 3:een oli **26,17–26,51 DPS**, jonka paritetun CI:n puolileveys jäi alle 0,25 DPS:ään. Nämä ovat Shredding Attacks -swap-ladderin tuloksia. Erillinen optimizer voi löytää korkeamman kokonais-DPS:n muulla talenttitaustalla.

Edessä Shred ei ole sallittu. Samassa rank-ladderissa rank 0:n Adaptive APL antoi **695,41 DPS**, ja rankit 1–3 Clearcasting-Shred + Pool -APL:llä **695,26 DPS**. Ero rank 3:een oli **+0,15 ± 0,23 DPS**, joten valinta edessä perustuu talentin donor-arvoon ja utilityyn. Testatuissa rear-kokeissa +0–336 Crit Rating ei kääntänyt rank 3:n ja rank 0:n järjestystä millään viidestä gearista. Pre-BiS:n +336:ssa rank 3 johti **24,64 ± 1,33 DPS**. [Varmistukset](builder-confirmation.csv) · [Crit-sweep](breakpoints.json)

Blood Frenzyn koko 0 → 2 hyöty oli samassa rajatussa rear-raid-APL:ssä **+41,82 ± 2,78 DPS** 30 sekunnin ja **+8,51 ± 0,81 DPS** 300 sekunnin encounterissa. Shifting Powerin hyöty 180 sekunnissa oli solo-buffeilla **+43,10 ± 0,75 DPS**, dungeon-buffeilla **+62,03 ± 0,99 DPS** ja raid-buffeilla **+127,70 ± 1,19 DPS**. Feral Swiftness 0 → 2 antoi liike-encounterissa **+17,55 ± 1,16 DPS** ja oli liikkumattomassa kontrollissa täsmälleen nolla. [Talenttien encounter-herkkyys](encounter-talent-sensitivity.csv)

Täydellä 51 pisteen Pre-BiS-buildilla kaksi pistettä Furorista Feral Swiftnessiin maksoi liikkumattomassa 180 s kontrollissa **1,66 ± 0,11 DPS (0,20 %)** ja toi range-taukoja sisältävässä encounterissa **16,41 ± 0,26 DPS (2,30 %)**. Molemmat olivat 20 000 iteraation varmistuksia. Tämä on mitattu liikkuvuusvaihtoehto 51 pisteen oletusbuildille. [Utility-varmistus](utility-confirmation.csv)

Erillinen 20 000 iteraation synergiavarmistus mittasi Blood Frenzy × +112 Crit Rating -yhteisvaikutukseksi **+4,98 ± 0,23 DPS**. Shredding Attacks × Blood Frenzy -yhteisvaikutus oli **−0,72 ± 0,24 DPS** käytetyssä laillisessa kontrollitaustassa. Kummankin talentin erillisvaikutukset pysyivät positiivisina, noin **+12,92** ja **+27,40 DPS**. Pienen interaction-arvon käytännön merkitys riippuu talentti- ja gear-kontekstista. [Synergiavarmistukset](talent-synergies-confirmed.csv)

## 51 pisteen build-haun tulos

Haku seuloi 245 laillista buildia Pre-BiS-lähtöasetelmassa. Viiden gear-profiilin shortlist arvioitiin omilla APL-kokeilla. Alla on kunkin gearin korkein vahvistettu keskiarvo ja paritettu ero Mission 001:n Furor 5 / Shred -ankkuriin. Kaikki rivit käyttävät 20 000 iteraatiota.

| Gear | Talent string | APL ja viritys | DPS | Δ DPS ± 95 % CI | Δ % |
|---|---|---|---:|---:|---:|
| Fresh 60 | `050022-55000032023012125001-055` | adaptive / default | 520,47 | 5,73 ± 0,16 | 1,11 % |
| Dungeon | `050022-55000032023012125001-055` | adaptive / default | 700,90 | 6,06 ± 0,18 | 0,87 % |
| Easy pre-raid | `050022-55000032023012125001-055` | adaptive / default | 788,82 | 8,83 ± 0,23 | 1,13 % |
| No-PvP pre-raid | `050022-55000032023012125001-055` | bleed / default | 815,86 | 9,30 ± 0,25 | 1,15 % |
| Optimoitu pre-BiS | `050022-55000032023012125001-055` | bleed / pool | 828,37 | 10,54 ± 0,26 | 1,29 % |

Sama talent string johti kaikilla viidellä gearilla. Muutos Mission 001:n ankkuriin oli yksi piste Feral Chargesta Nature’s Reachin rankiin 2. APL vaihtui kahdella gear-tasolla samaan aikaan. Pre-BiS:n liikkuvuusvaihtoehto, jossa on Feral Swiftness 1, jäi stationary-kontrollissa parhaasta **0,40 ± 0,07 DPS**. Thick Hide 2 -vaihtoehto jäi **0,83 ± 0,08 DPS**. Lähes yhtä tehokkaat ehdokkaat ja utility-rankit ovat build-taulukossa. Ranking erottaa kärkikeskiarvon tilastollisesti tasan olevista ehdokkaista. [Varmistettu ranking](build-ranking.csv) · [51 pisteen buildit ja APL:t](optimized-builds.json)

## Aineiston hyväksyntä

Ajoindeksissä on **1 947** yksilöllistä engine-pyyntöä ja **2 650 000** iteraatiota. Näistä **37** oli 20 000 iteraation ajoja. Patch Gaten kaksi erillistä replayta ovat patch-hakemistossa. Kunkin indeksoidun syötteen hash, moottorilukko, otoksen pituus, keskiarvo ja laillisuus tarkistettiin. Taulukoiden riviluvut ja run-viitteet täsmäsivät. Laboratorion kahdeksan testiä läpäistiin. [Eheystarkistus](validation.json) · [Testiloki](patch/lab-tests.txt)

## Tulosten käyttö FCC:ssä

`schema_version: 1` -run tietue säilyttää WoWSims ProtoJSON -pyynnön, lukitun commitin, seedin, iteraatiokohtaisen DPS-otoksen, vahingon ja castit abilityittäin sekä Energy- ja Combo Point -resurssit ja ylivuodot. Ajot ovat `runs/<id>.json.gz`. ID lasketaan engine commitista ja kanonisesti järjestetystä pyynnöstä. CSV:t viittaavat run ID:ihin. Pistearvoilla on referenssi- ja candidate-build, gear, DPS, prosentti ja 95 % CI. `optimized-builds.json` sisältää myös ehdokkaiden APL:n, talent-rankit ja utility-tagit. [Ajoindeksi](run-index.csv) · [Ability-erittely](ability-breakdown.csv) · [Breakpoints](breakpoints.json) · [Aineiston eheyden tarkistus](validation.json)

Käännös ja replay tehdään tämän hakemiston `engine.sh`- ja `run-matrix.sh`-skripteillä. Mission 001:n raakadataa käyttävä Patch Gate tarvitsee vanhan `results/`-hakemiston. GitHub-haarassa Mission 001:n ZIP-osat ovat `../downloads/`-hakemistossa ja ne puretaan repositorion juureen. Ajon eteneminen jatkuu valmiiden, samalla hashilla tallennettujen request-cachejen yli.
