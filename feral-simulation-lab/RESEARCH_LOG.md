# Feral Simulation Lab · tutkimusloki

## 2.12.2026 · Phase 1

- Liitteen `Feral_Lab_Gate1.zip` (SHA-256 `d2b1a3e1efe73cb30fcb9d8a1e173234a8689a36dd4fe3e189aa566d248fefbd`) sisälsi replay-wrapperin ja synteettisen testin. Hyödynsin sen kiinteää seediä, CLI-replayta ja tarkistussummia. Toteutin puuttuneen lähdekoodiasennuksen, oikean upstream-referenssin, release-vertailuajon ja testit.
- Liitteen wrapper luki vanhan `errorResult`-kentän ja käytti puuttuvalle `stdev`:lle oletusarvoa 0. Phase 1 tarkistaa `RaidSimResult.error`:n, `iterationsDone`:n, pakolliset jakaumakentät ja koko DPS-otoksen. Go:n build info ja julkaisun SHA-256 tarkistavat binäärin alkuperän.
- Go 1.27.3 ja CI:n protoc 36.2 sekä protoc-gen-go 1.36.12 asennettiin projektin hakemistoon. Go-proxy ohjasi yhden Circl-moduulin ZIP-latauksen isäntään, jota ympäristön yhteys ei sallinut. Go:n suora Git-haku toimi samalla lukitulla moduulilla ja tarkistussummalla. Upstream-checkout pysyi puhtaana.
- Valitsin `v1.0.22`:n uusimman vakaaksi merkityn julkaisun ja varmistin PR #1256:n sisältymisen. Pinned pelidatan lähde osoitti erilliset item- ja Druid/racial-buildit. Aiemman paketin selaincommit ei tullut lukkoon. [Gate 1](QUALITY_GATE.md)

## Koeasetelma

Cat-vertailu käyttää Night Elf Druid level 60:ta, yhtä level 63 Demon -kohdetta, 180 s:n kiinteää kestoa, 3 731 lähtöarmoria ja Gate-profiilin buffeja/debuffeja. Demon valittiin vastaamaan upstreamin Cat-testikohdetta. Fights ajetaan erikseen koko ajan selustassa ja koko ajan edessä. Paino 80/20 yhdistää nämä erilliset pitkät ajot varustevertailun herkkyydeksi. Liikkeen, taunt-vaihdon tai kesken taistelun vaihtuvan facingin simulointi vaatii oman encounterin.

Adaptive Cat APL:n omat talent- ja idol-ehdot ovat käytössä. Kaikissa vertailun Cat-ajoissa on samat raid buffs, party buffs, individual buffs ja debuffs. Consumables, world buffs, item swap ja ulkoisen bleedin oletus jätettiin pois yhtä lailla kaikilta. Samat seed-sarjat per vertailu, seulonnassa 101 ja 20 000 iteraation varmistuksissa 50001. 95 %:n välit kuvaavat Monte Carlo -otantaa ja stat painoille käytetään paritettuja DPS-eroja.

### Valitut Cat-buildit

| Build | Furor | Shredding Attacks | Blood Frenzy | Erot |
|---|---:|---:|---:|---|
| shred | 3 | 3 | 2 | Upstream Cat |
| shred-furor5 | 5 | 3 | 2 | Kaksi Feral Swiftness -pistettä Furoriin |
| claw-furor5 | 5 | 0 | 2 | Lisäksi kolme Shredding Attacks -pistettä Feral Instinctiin |
| shred-no-frenzy | 3 | 3 | 0 | Kaksi Blood Frenzy -pistettä Feral Instinctiin |

Jokaisen buildin 51 pistettä, max rankit, tierit ja prerequisitet tarkistettiin pinned Druid-tree-dataa vasten. Buildit säilyttävät Shifting Powerin. Feral Swiftnessin muutos vaikuttaa liikkeeseen ja väistöön, joten Furor-pari tulkitaan stationary-DPS:n yhteydessä. Omen of Clarity rekisteröityy luokan spellinä. Sen 2 PPM:n arvo on upstreamin oma placeholder, ja Clearcasting-mittaus kuvaa moottoria tällä oletuksella. [Omen of Clarity](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/sim/druid/omen_of_clarity.go)

### Gear-profiilit

- `fresh` on level 60 -saapumisprofiili quest-, Leatherworking- ja BoE-tavaralla. Ei enchanteja. Yksi trinket ja idol puuttuvat tarkoituksella.
- `dungeon` on UBRS-, BRD-, Stratholme- ja Dire Maul -painotteinen profiili. Mukana on Leatherworkingia (mm. Devilsaur-pari) ja quest rewardeja. Ei PvP-reputaatioita eikä enchanteja.
- `prebis` lukitsee Phase 2–3:n varustepisteen upstreamin täyteen Cat-presettiin. `optimized` on Phase 4:n tutkittujen yhdistelmien paras vahvistettu ehdokas.
- `method` on erillinen kontrolli. Vertaillun sivun itemit mapattiin pinned DB:hen ja enchant-pohja tuli upstream Cat -presetistä. [Method Pre-Raid BIS](https://www.method.gg/wow-forever/class-guides/feral-dps-druid/bis-gear-and-stats)
- Tarkastelupäivänä ensimmäinen raid-avaus oli Blizzardin mukaan 9.12.2026. Hankinnan luokka tulee DB-lähteistä tai lähteessä nimetystä quest-/reputation-vaatimuksesta. Hinnat, drop rate, jonot ja tilikohtainen hankinta-aika vaihtelevat. [Blizzardin aikataulu](https://news.blizzard.com/en-us/article/24303862/world-of-warcraft-forever-whats-next-panel-recap)

## Phase 2 · Cat DPS Baseline

Seulonta kattoi 24 ajoa, 4 buildia × 3 gear-profiilia × 2 facing-asentoa. Taulukossa ovat 20 000 iteraation varmistukset. Sulkeissa on 95 %:n CI:n puolileveys.

| Gear | Rear · Furor 3 Shred | Rear · Furor 5 Shred | Front · Furor 5 Claw |
|---|---:|---:|---:|
| Fresh | 512,86 (0,25) | 514,33 (0,25) | 456,43 (0,24) |
| Dungeon | 692,74 (0,32) | 694,59 (0,31) | 619,16 (0,31) |
| Pre-raid | 816,10 (0,40) | 817,70 (0,39) | 709,05 (0,37) |

Selustassa Furor 5 / Shred voitti Furor 3 / Shredin kaikilla gear-profiileilla. Shredding Attacks -variantin selustaedusta huolimatta etupuolen seulonnassa Claw-painotteinen build johti. Shred, Ravage ja Pounce vaativat moottorissa selustan. Ilman Blood Frenzyä selustan DPS laski noin 13–18 gearista riippuen, ja procien tuottamat Combo Points katosivat. [Seulonta](reports/baseline-screen.csv) · [Varmistukset](reports/baseline-final.csv) · [Paritetut build-erot](reports/build-effects.csv)

Mekaniikka-ajoissa käytettiin Pre-raid-profiilia ja Furor 5 / Shrediä. Shifting Powerin poisjättö pudotti DPS:ää 127,72 ± 1,19. Lisätty Cat Formin manuaalinen cancel/re-entry alle 15 Energyllä pudotti 22,12 ± 1,19 DPS ja nosti Cat Form -castit noin 0,80:stä 6,84:ään taistelua kohti. Furor säilyttää tai palauttaa mallissa osan Energy-poolista. Shifting Power tuottaa mallissa erillisen Energy-lisän, jolla on mana- ja threat-kustannus.

Elune's Lightin yhden käytön poisto maksoi 5,89 ± 0,63 DPS. Racial antaa mallissa +10 prosenttiyksikköä physical ja spell critiä 15 sekunniksi ja sen cooldown on 3 min. Night Elf -passiivit ovat tässä enginessä +1 prosenttiyksikkö Dodgea ja +2 % liikkumisnopeutta. Shadowmeldin osuus tässä APL:ssä oli nolla ja upstreamin Ravage/Pounce tarkistavat Prowlin. Clearcasting aktivoitui kontrolliajossa noin 5,48 kertaa / 180 s. Ajo mittaa proceja moottorin käyttämällä 2 PPM:n oletuksella. [Mekaniikka-ajot](reports/mechanics.csv) · [Racial-toteutus](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/sim/core/racials.go)

## Phase 3 · Dynamic Stat Weights

Paino on lisä-DPS / yksi piste mitatulla matalalla askelvälillä. Crit, Hit, Expertise ja Haste ovat rating-pisteitä. Mitatut lisäykset olivat Agility ja Strength +10/+20, Attack Power ja ratingit +20/+40 sekä Weapon DPS ja Feral Combat Skill +5/+10. Vaihtoehtoisen jakson marginal on kunkin +2× pisteen ja +1× pisteen erotus jaettuna askeleella. [Kaikki painot ja CI:t](reports/stat-weights.csv)

| Stat | Fresh | Dungeon | Pre-raid |
|---|---:|---:|---:|
| Agility | 0,545 | 0,628 | 0,694 |
| Strength | 0,517 | 0,566 | 0,592 |
| Attack Power | 0,215 | 0,236 | 0,247 |
| Crit Rating | 0,380 | 0,481 | 0,532 |
| Hit Rating | 0,308 | 0,282 | 0,470 |
| Expertise Rating | 0,298 | 0,376 | 0,466 |
| Haste Rating | 0,052 | 0,098 | 0,209 |
| Weapon DPS | 1,888 | 2,085 | 2,144 |
| Feral Combat Skill | 2,951 | 3,760 | 5,074 |

Feral Combat Skillin seuraavan +5 pisteen hyöty oli 1,321 / 1,462 / 2,356 DPS per piste. Dungeon Hit putosi ensimmäisen askeleen 0,282:sta seuraavan 0,009:ään. Pre-raid-profiilissa +40 Hit Rating riitti poistamaan havaitut missit kummassakin facingissa. +65 Expertise Rating poisti dodget. Selustan DPS sen jälkeen pysyi 847,82:ssa kaikissa tutkituissa pisteissä. Etupuolella DPS nousi +65:n 774,30:sta +150:n 810,95:een parryn laskiessa 23,47:stä nollaan per fight. Nämä ovat testatut pisteet suhteessa kyseisen profiilin lähtöarvoihin. [Cap-sweep](reports/cap-sweep.csv)

Crit-sweep lisäsi 0, 100, 200, 300 ja 450 Crit Ratingia. Moottorin muunnos on 14 rating / 1 prosenttiyksikkö, joten laajin piste tarkoittaa noin +32,14 prosenttiyksikköä. Yläpään pisteet ovat herkkyysajoja. Yksittäisessä facingissa buildin järjestys säilyi koko seulonnan alueella. 20 000 iteraation varmistuksissa kääntöpiste oli noin 11,9–12,5 % rear-osuudesta. Kunkin Crit-pisteen alapuolella Claw voitti kahden facingin painotuksessa ja yläpuolella Shred. 80/20-painotus yhdistää staattiset facingit. Läpimenon vaihtumiskohta voidaan laskea kokeellisten DPS-arvojen painotuksella ja riippuu encounterin rear-osuudesta. [Crit-sweep](reports/crit-sweep.csv) · [Buildien erot](reports/crit-build-effects.csv)

Prepull Clearcastingin varmistus nosti DPS:n 817,70:stä 822,20:een (+4,50 ± 0,27). Clearcasting-procien taistelukohtainen keskiarvo nousi 5,59:stä 6,28:aan. Asetus olettaa, että proc on saatu ennen pullia ja ICD on kulunut upstreamin mallin mukaisesti. [20 000 iteraation Clearcasting-varmistus](reports/mechanics-confirm.csv)

Crit-sweepin selustassa Furor 5 / Shredin +450-pisteessä melee-critit nousivat 96,25:stä 159,45:een per fight. Käyttöön saadut Combo Points nousivat 72,96:sta 85,02:een ja ylivuoto 9,28:sta 13,37:ään. Blood Frenzyltä saatiin 16,79:n sijaan 31,46 käyttökelpoista Combo Pointia, ja Ferocious Bite -castit nousivat 5,00:sta 7,85:een. Energy-kulutus pysyi noin 3 074:ssä per fight ja ylivuoto noin 14–15:ssä. Crit muutti tässä ennen kaikkea Combo Point -tuottoa ja -kysyntää. [Resource-mittarit](reports/crit-sweep.csv)

Etupuolen Claw-buildin APL:n Rip-rajan muutos viidestä neljään Combo Pointiin tuotti +200 Crit Ratingilla −0,31 ± 0,23 DPS. +300:n ja +375:n erot olivat +0,14 ± 0,24 ja +0,21 ± 0,24 DPS. +450:ssä ero oli +0,40 ± 0,25 DPS. Etupuolen APL:n ensimmäinen vahvistettu etu osui siis +450-pisteeseen. Välin +200–450 sisällä tarkkaa rajaa ei pysty määrittämään. Absoluuttinen hyöty jäi alle 0,05 %:iin, joten oletus-APL säilytettiin käytännön profiileissa. [Varmistettu rotaatiosweep](reports/rotation-confirm.csv) · [Lisäpisteet](reports/rotation-boundary.csv)

## Phase 4 · Pre-raid Gear Optimization

43 gear-yhdistelmää seulottiin kummassakin facingissa. Ehdokkaat kattoivat yksittäiset vaihdot, crafted-setit, usean slotin hankintavaihtoehdot ja koko enchant-paketin poiston. Kahdeksan nimettyä ehdokasta ajettiin 20 000 iteraatiolla kummassakin facingissa. Paras oli upstream Cat -kokoonpano. Yhdistettyjen slot-parannusten haku palautti saman kokoonpanon. Haku kattoi dokumentoidun ehdokasjoukon. [Kaikki seulonnat](reports/gear-screen.csv) · [Vahvistettu järjestys](reports/gear-ranking.csv)

| Gear | 80/20 DPS | Ero parhaaseen | Hankinta |
|---|---:|---:|---|
| Upstream Cat | 795,97 | 0 | Neljä Feralheart-osaa sekä kaksi AV Exalted -itemiä |
| No-PvP | 785,80 | −10,17 ± 0,14 (−1,28 %) | Bonecrusher ja Tarnished Elven Ring korvaavat AV Exalted -itemit |
| AV-quest-vaihtoehto | 781,88 | −14,09 ± 0,12 (−1,77 %) | Ice Barbed Spear ja Blackstone Ring, ilman AV Exalted -vaatimusta |
| Method-kontrolli | 765,16 | −30,81 ± 0,24 (−3,87 %) | Feralheart, Stormshroud ja PvP-reputaatioita |
| Easy | 760,33 | −35,64 ± 0,22 (−4,48 %) | Ei T0.5-ketjua eikä AV Exalted -vaatimusta |

80/20-taulukossa selustaskenaario käyttää Shred-buildia ja etuskenaario Claw-buildia. Erillinen fixed-build-taulukko pitää Shred-buildin kummassakin facingissa. Tässä vertailussa No-PvP sai 785,07 ja upstream-gear 795,21 DPS. Ero oli −10,14 ± 0,14 DPS. Molemmat laskelmat painottavat kahta erillistä taistelua. No-PvP:n Bonecrusher-aseen ja Tarnished Elven Ringin lähteet ovat Dire Maul -quest ja drop. Käyttökelpoinen kompromissi vaihtaa kaksi reputation-itemiä kahteen Dire Maul -hankintaan. Easy-paketti piirtää kauempana olevan vaihtoehdon myös ilman T0.5-ketjua. [Yhden buildin vertailu](reports/fixed-build-facing.csv) · [Gearin itemit ja lähteet](reports/gear-acquisition.json)

Stormshroud-paketin seulottu 80/20-tulos oli 770,06. Stormshroudin lightning- ja Energy-procit ovat enginessä mukana. Devilsaur-parin 787,75 oli lähempänä. Pääprofiilin kaikkien enchantien poisto laski painotetun seulontatuloksen 795,01:stä 738,46:een. Ero mittaa koko enchant-pakettia. Behemoth Bones antaa staattista Attack Poweria ja sen on-use on heal. Heart of Wyrmthalak ja Hand of Justice ajettiin myös samaan slottiin. The Unstoppable Forcen 1 sekunnin stun on merkitty upstreamissa käsintoteutusta odottavaksi. Käytetty level 63 -kohde on enginen default-säännön mukaan stun-immuuni. [Proc-testit](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/sim/common/forever/items_sets_test.go) · [Weapon-procin tila](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/sim/common/forever/stat_bonus_procs_auto_gen.go)

Behemoth Bonesin vaihtaminen Heart of Wyrmthalakiin maksoi selustassa 1,12 ± 0,04 DPS ja Hand of Justiceen 2,02 ± 0,21 DPS. Ero on pieni käytännön hankintapäätöksessä. Hand of Justice -extra attack ja Heart of Wyrmthalakin Fire-proc ovat moottorissa käytössä. Dwarf- ja Orc-kohteille on omat creature family -ehdot, joten Demon-tulosta ei voi yleistää näihin kohteisiin. [Trinket-varmistukset](reports/gear-procs.csv)

Gearin raid- ja PvP-saatavuus perustuu Blizzardin aikatauluun, simun DB:hen ja listattuihin lähteisiin. Kaikkien itemien aktiivisia drop rateja ja kauppojen live-valikoimaa ei varmistettu. Undead-herkkyysajo säilytti encounterin muuten samana. No-PvP-paketti parani Bonecrusherin Undead-bonuksen vuoksi ja jäi noin 4,14 DPS päähän selustassa. Edessä ero kutistui seulonnassa 0,14 DPS:ään. [Undead-vertailu](reports/gear-undead.csv)

## Phase 5 · Bear/Cat Crossover

Cat DPS -ajoissa kaikki neljä talent/gear-yhdistelmää pelasivat Cat-agentilla ja Adaptive Cat -APL:llä 180 s selustassa. Erillinen tankkiajo käytti samoja talent/gear-yhdistelmiä Dire Bear Formissa, Bear-agentilla ja Adaptive Bear -APL:llä. Bear Talents oli upstreamin dedicated Bear -preset. Tankkitesti oli 60 s edessä, level 63 Demon 2 s:n swingillä, 2 601 min base damagella, 320 Attack Powerilla, parry haste ja crushing blows päällä. Healing model antoi 800 HPS kahden sekunnin välein ja TMI-ikkuna oli 6 s. Kukin taulukon DPS- tai tankkitulos perustuu 20 000 iteraatioon.

| Talentit / gear | Cat DPS (95 % CI) | Bear DPS (95 % CI) | Bear TPS | Bear DTPS | TMI | Kuolemia |
|---|---:|---:|---:|---:|---:|---:|
| Cat / Cat | 817,70 (±0,39) | 343,77 (±0,63) | 1 252 | 777,9 | 33,79 | 24,48 % |
| Cat / Bear | 587,71 (±0,27) | 288,73 (±0,47) | 1 033 | 560,8 | 6,88 | 0 / 20 000 |
| Bear / Cat | 669,57 (±0,37) | 511,21 (±0,75) | 2 495 | 698,4 | 29,10 | 8,83 % |
| Bear / Bear | 467,94 (±0,26) | 415,44 (±0,56) | 2 030 | 499,8 | 5,96 | 0 / 20 000 |

30 s:n lisäseulonnassa Cat/Cat kuoli 5,0 %:ssa ajoista samalla heal-mallilla. Cat/Bear ja Bear/Bear selvisivät kaikissa 1 000 ajossa. Cat-talenteilla Bear gearissa tämän mallin tilapäinen tankkaus oli elinkelpoinen, mutta 60 s:n threathavainto oli noin 51 % Bear/Bearin TPS:stä. Bear-talenteilla Cat gearissa Cat DPS jäi 18,1 % täyteen Cat/Cat-kokoonpanoon nähden. Tankkiarvot riippuvat encounterista ja heal-mallista. Ajo mittaa tankkausta pullista ja kohde on osoitettu tankille. Se ei sisällä kesken taistelun tehtyä form- tai taunt-vaihtoa eikä toisen pelaajan threat-kilpailua. [20 000 iteraation crossover](reports/bear-cat.csv) · [30 s tankkiseulonta](reports/tank-30s.csv)

## Päätökset ja rajaukset

- Selustan oletusbuildiksi valittiin Furor 5 / Shred. Koko taistelun edessä pelaamiseen Claw oli tutkituista buildeista parempi. Live-facing-osuus jäi mittaamatta.
- Shifting Power ja Elune's Light pidettiin Cat-APL:ssä. Toistuva Cat Form -re-entry jätettiin pois. Prepull Clearcasting kannattaa arvioida ehdollisena asetuksena fightin valmistelun mukaan, koska laboratoriossa se toi 4,50 DPS.
- Expertise pidetään position mukaan muuttuvana statina. Yksi koko gear-polun EP-taulukko kadottaisi Hitin, Expertisen ja Feral Combat Skillin mitatut cap- ja askelvaikutukset.
- Cat gear suosii Cat DPS:ää. Täysipainoisessa tankkauksessa Bear talentit ja Bear gear antavat vahvemman yhdistelmän survivabilitya ja threatia. Tilapäisessä tankkauksessa Bear gear oli Cat-talenteilla tärkein mitattu suoja.
- Moottorin pelitarkkuutta rajaavat Omen of Clarityn placeholder-rate, The Unstoppable Forcen puuttuva stun sekä staattiset facingit. Proc- ja racial-löydökset ovat lukitun moottoriversion tuloksia. Live-hotfixit, raidikohtaiset kohtaamiset, markkinahinnat ja kattava kaikkien itemiyhdistelmien haku jäivät tämän mittauksen ulkopuolelle.
