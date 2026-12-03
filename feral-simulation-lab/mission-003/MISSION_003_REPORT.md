# Mission 003 · Progression Intelligence & Addon Benchmark

**3.12.2026 · WoW Forever 1.60.1.** Patch Gate läpäistiin lukitulla WoWSims Forever -commitilla `eaf385d96a62657790529a5002896c7fba9604ca`. Level 60:n analyysit perustuvat 185 yksilölliseen CLI-ajoon ja 527 000 iteraatioon, joista 18 ajoa käytti 20 000 iteraatiota. Patch Gaten replay ja periodia koskeva level-kentän koe ovat tämän matriisin ulkopuolella. Leveling-aineistossa on viisi laillista 51 pisteen Night Elf Druid -polkua ja 13 gear-checkpointia. Addon-katselmus kattaa 33 projektia. [Ajot](runs/) · [Leveling-tutkimus](LEVELING_RESEARCH.md) · [Addon-benchmark](ADDON_BENCHMARK.md) · [Account-benchmark](ACCOUNT_ADDON_BENCHMARK.md)

## Patch Gate

Uusin WoWSims-julkaisu oli tarkistushetkellä `v1.0.22`, julkaistu 2.12.2026. `master` oli `f0f0bb09d0f1a4118f3e4c5dddd0139fc5cc5288`, 20 committia käytetyn lukon edellä. Erot koskivat muun muassa Shaman-toteutusta, muiden luokkien presettejä sekä spell-ikoneita. Druid-, core-, racial- ja spell store -toteutukset säilyivät verratussa diffissä. Tietokannan kaikki 7 424 itemiä, 248 enchantia, 441 consumablea ja set-efektirivit täsmäsivät. Spell-ikoneja oli 2 256 → 2 396. Vertailin myös Blizzardin 1.12.2026 hotfix-julkaisua. Vertailu puolsi aiemman Stamina-päivityksen sisältävän engine-lukon säilyttämistä. [Mission 002 engine lock](../mission-002/ENGINE_LOCK.json) · [Release](https://github.com/wowsims/forever/releases/tag/v1.0.22) · [Upstream diff](evidence/upstream-diff.json) · [DB diff](evidence/database-diff.json) · [Forever-hotfixit](https://news.blizzard.com/en-us/article/24315281/wow-forever-hotfixes-december-1-2026)

Cat-replay palautti 903,9284 DPS ja kaikki 1 000 DPS-otosta täsmäsivät Mission 002:een. Ylimääräinen `player.level=20` jäi CLI:ssä huomiotta. Mission 002:n Stamina-kokeessa 314 Staminalle saatiin 4 443 → 5 913 Health ja yhden lisä-Staminan arvo 10 → 15 Health. Viiden Druid-paketin ja CLI:n Go-regressiot läpäistiin. Ensimmäisen koko `core`-ajon `TestProtoVersioning` kaatui ulkoisen `npx buf breaking` -komennon exit-koodiin 1. Muu `core` läpäisi erillisessä ajossa, jossa kyseinen testi ohitettiin. Kaikki kahdeksan Mission 003:n testitapausta läpäisivät. [Patch Gate](evidence/patch-gate.json) · [Ensimmäinen Go-ajo](evidence/upstream-tests.txt) · [Go-regressiot](evidence/upstream-regression.txt) · [Mission 003 -testit](evidence/local-tests.txt)

Joulukuun 1. päivän live-hotfix korjasi Demoralizing Roarin tapin, sekä Feral Charge (Cat) -yrityksen Prowl-käytöksen tilanteissa, joissa polku tai line of sight puuttuu. Nämä eivät tulleet tässä käytetyn encounter- ja APL-matriisin mitatuiksi. Outdoor-vihollisvahinko nousi 20 % ja drinkien mana sekä foodin, bandagejen ja healing potionien Health 25 %. Nämä vaikuttavat leveling-mittauksiin ja pitää kirjata uusien havaintojen patchiin. Live-footnoteina Don Julio's Band ja Don Rodrigo's Band jakavat unique-equip-kategorian, ja Plated Armorfishin Armor ei skaalaudu Bear-muodon mukana. Testatut gearit eivät yhdistä sormuksia ja consumable-matriisissa ei käytetty Armorfishia. Racial-muutos koski Undeadin Touch of the Gravea. Night Elf Elune's Lightin 10 % crit -regressio kuuluu läpäisseeseen core-pakettiin. [Blizzard-hotfix](https://news.blizzard.com/en-us/article/24315281/wow-forever-hotfixes-december-1-2026) · [Racial-testi](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/racials_test.go)

## Leveling ja gear progression

Gear-checkpointit kattavat levelit 1, 5 ja 10–60 viiden levelin välein. Level 60:n vertailuun otettiin Fresh 60, Dungeon, Easy pre-raid, No-PvP ja optimoitu pre-BiS. Bear-kuorma on mukana crossoverissa. Alle 60:n polut käyttävät Foreverin spell-, talent- ja item-dataa sekä oppaita. Koko polun optimointiperusteiksi valittiin Cat Form 20, dungeon-tankkaus, Feral Swiftness, keskeisten tierien avaaminen ja laillinen 51 pisteen päätepiste. DPS-, kill speed- ja downtime-hyödyt jäävät tyhjiksi, sillä tarvittavia live-mittauksia tai validia alle 60 -simulaattoria ei ollut. [Leveling-tutkimus](LEVELING_RESEARCH.md) · [Pistepolut](leveling-paths.json) · [Talent-arvot](leveling-talent-values.csv) · [Gear progression](gear-progression.json)

Level 60 -malli suosii no-PvP-varustepolkua, jos Alterac Valleyyn käytetty aika on ratkaiseva. Dungeon-quest **Bonecrusher** ja dungeon-drop **Tarnished Elven Ring** jäivät samassa 20 000 iteraation Cat-kontekstissa **11,19 ± 0,15 DPS** optimoidusta 827,30 DPS:n kontrollista, eli noin 1,35 %. **Heart of Wyrmthalak** jäi **0,85 ± 0,04 DPS** kontrollin trinketistä. Suosi näitä vaihtoehtoja erityisesti, kun dungeonissa käydään muutenkin. Drop- ja PvP-hankinta-ajat riippuvat pelaajasta ja serveristä. **Devilsaur Gauntlets + Leggings** tuotti 1 000 iteraation seulonnassa **+10,49 ± 1,12 DPS** yli osien erillisten vaikutusten. Kontrollenchantin poisto maksoi 19,51 ± 0,05 DPS kyseisessä aseessa. Nämä tulokset ohjaavat vertaamaan gearipareja, erityisesti set- ja Hit-kynnysten kohdalla. [Gear ranking](gear-upgrade-ranking.csv)

## Crit cap ja Feral Combat Skill

Cat-kontrollin White attack käyttää yhtä heittoa, jossa miss, dodge, glancing sekä edestä parry ja block syövät critille jäävää tilaa. Upstream soveltaa weapon skilliin, kohteen leveliin ja crit-lähteisiin perustuvaa suppressiota. Saman level 63 -kohteen kontrollissa White attackin glancing-osuus oli noin 40 %. +10 Feral Combat Skill laski selustassa miss- ja dodge-laskureita, samalla kun glancingin osuus säilyi lähellä 40 %:a. White attackin havaittu normal-hit extinction vahvistui selustassa välille **+280–420** ja edestä välille **+0–140 Crit Rating**. +80 Hit Rating ja +150 Expertise Rating siirsivät seulonnan välit +420–560 ja +280–420, koska avoidancea jäi vähemmän. Skill-lisä ei siirtänyt karkeaa rating-väliä tässä sweepissä. [Combat sweep](combat-table-breakpoints.json) · [Attack table](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/spell_outcome.go) · [Suppression](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/target.go)

Yellow Shred/Claw heittää critin erikseen avoidance-tarkistuksen jälkeen, ja edestä myös block voi vaikuttaa. Tavalliset Yellow-osumat loppuivat vasta +840–980 lisäratingin välissä. Luvut ovat kontrollin päälle lisättyä ratingia ja Elune's Light -ikkunat sisältyvät kokonaisuuteen. Elune's Lightin poistaminen laski samalla selustakierrolla DPS:ää 6,15 ± 0,61 lähtöpisteessä ja 5,50 ± 0,68 kohdassa +420, karkeat White-välit säilyivät samoina. Blood Frenzy 2/2 → Feral Swiftness 2/2 menetti selustassa 11,01 ± 1,04 DPS ilman lisäcritiä ja 35,29 ± 1,18 DPS +420 ratingilla. Combo Pointien hukka kontrollissa kasvoi 9,36 → 12,82 per fight. Seulonta ei määritä tarkkaa live-capia, Elune-ikkunan omaa capia tai liikkuvan encounterin DPS:ää. [Combat sweep](combat-table-breakpoints.json) · [Crit outcome code](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/spell_result.go)

## Bear 2.0

| Talentit ja gear | Cat DPS | Bear TPS | Bear DTPS | Simuloitu kuolema, 60 s |
| --- | ---: | ---: | ---: | ---: |
| Cat + Cat | 817,70 | 1 256 | 781,0 | 5,76 % |
| Cat + Bear | 587,71 | 1 039 | 561,1 | 0 / 20 000 |
| Bear + Cat | 669,57 | 2 508 | 704,5 | 0,98 % |
| Bear + Bear | 467,94 | 2 035 | 499,9 | 0 / 20 000 |

Samat requestit ja seedit kuin Mission 001:ssä. Cat DPS -ajot kestivät 180 s. Tankkikontrollissa on 60 s, level 63 ja requestin 800 HPS. Vanhan enginen Cat + Cat -kuolemat olivat 24,48 %, Bear + Cat 8,83 %. Uudet 95 % Wilson-välit olivat vastaavasti 5,45–6,09 % ja 0,85–1,13 %. Nollahavainnon yläraja oli 0,0192 %. [Crossover CSV](bear-crossover-v2.csv) · [Mission 001 -vertailu](evidence/mission-001-crossover.json.gz)

Heikommalla 450 HPS -mallilla Cat + Cat kuoli 91,4 %:ssa ja Bear + Cat 68,2 %:ssa 1 000 ajosta. Samaan malliin Cat + Bear kirjasi 0,1 % ja Bear + Bear ei havainnut kuolemia. EHP level 63:n landed physical -iskuja vastaan oli Cat + Cat noin 16 551, Cat + Bear 33 219 ja Bear + Bear 35 725 ennen avoidancea ja healeja. Cat + Bearin Thick Hide 2/3 -build nosti EHP:n noin 34 888:aan, Swiftness-variantin sheet Dodge oli 15,97 % vs. Cat + Bear 11,97 %. Varianttien talenttiero sisältää koko mitatun buildin. Trash-skenaariot kattavat yhden ja kolmen kohteen, lyhyt bossijakso 15 s ja heavy boss nostaa swing damagea. CSV sisältää rage generationin, Ragen hukan, threatin, DTPS:n ja TMI:n. TMI kuvaa simuloitua damage spike -kuormaa. Healerin todellisia reaktioita, tankinvaihtoa kesken taistelun ja valmiiksi matalan HP:n emergency pullia ei mallinnettu. Satunnaisesta alt-tankkaamisesta ei voi tehdä turvallisuuslupausta näistä ajoista. [Bear sheet ja fyysinen EHP](bear-sheet.json) · [Armor-kaava](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/spell_resistances.go)

## Consumablet

Cat-kontrolliin **Flask of Natural Aggression + Swiftstrike Steak + Dense Weightstone** toi **47,19 ± 0,19 DPS** 20 000 iteraation vahvistuksessa. **Elixir of the Mongoose** toi seulonnassa 32,44 ± 0,89 DPS ja **Dense Weightstone** 17,35 ± 0,04 DPS. Bearille **Flask of the Titans + Rumsey Rum Black Label + Greater Stoneshield Potion** laski vahvistuksessa DTPS:n 499,6 → 451,9 ja TMI:n 3,42 → 2,12. Yksittäiset flask-, elixir-, food-, weapon imbue-, potion- ja enchant-vaihdot löytyvät CSV:stä. Flaskin ja kahden elixirin yhteinen request vaikutti engine-simulaatiossa. Pidä yhteensopivuus engine-havaintona, ja varmista pelissä stackaussäännöt sekä potionin käyttö omalla APL:llä. Pelissä mitattuja hintoja ja hankintavaivaa ei saatu. World buffien yksilöityjä Forever-syötteitä ei ajettu tässä matriisissa. [Consumable ranking](consumable-ranking.csv)

## FCC-aineisto ja benchmarkit

[Versionoitu talent-schema](FCC_TALENT_DATA_SCHEMA.json) sisältää evidence- ja uncertainty-kentät sekä laillisen next-point/respec-neuvon muodon. [Account schema](profession-data-schema.json) erottaa reseptin tunnettuuden, materiaalin skannauspaikan, siirrettävyyden ja snapshotin iän. [FCC Feature Gap](FCC_FEATURE_GAP_ANALYSIS.md) osoittaa read-only-kentät ja mihin adapteriin on näyttöä. [Feature matrix](feature-matrix.csv) · [Account feature matrix](account-feature-matrix.csv) · [Rested XP -mekaniikka](rested-xp-mechanics.md) · [Avoin issue #3](https://github.com/naatti21/forever-command-center/issues/3)

## Toisto ja tulosformaatti

Aja komennot `feral-simulation-lab/`-hakemistosta. Käytä Mission 002:n engine-setuppia ja lukkoa. Mission 001:n crossoverista on mukana tarkistussummatut 8 kontrollipyyntöä ja DPS-otokset, joten `bear` ei tarvitse ZIP-tulosten purkamista. `runs/` palauttaa olemassa olevan pyynnön tuloksen hashilla. Riippumattomaan uusintakierrokseen käytä erillistä lab-checkoutia ja siirrä Mission 003:n `runs/` sivuun ennen ajoja. [Mission 002 -tutkimus](../mission-002/TALENT_RESEARCH.md)

```bash
bash mission-002/engine.sh
python3 mission-003/progression.py
for stage in gate bear gear combat consumables; do
  python3 mission-003/simulations.py "$stage" || exit
done
# Paikalliset testit käyttävät Pythonin jsonschema-pakettia.
python3 -m unittest discover -s mission-003 -v
```

Bear-sheetin Go-probe ajetaan M2-engine checkoutin työhakemistosta tagilla `with_db`. Esimerkiksi `go run -tags=with_db /polku/lab/mission-003/bear_sheet.go /polku/lab/mission-003/evidence/bear-sheet-inputs.json`. `runs/<sha>.json.gz` sisältää engine commitin, patchin, koko RaidSimRequestin, seedit, DPS-otokset, ability damage breakdownin, aura- ja resurssitiedot, Combo Point- ja Energy-wasten sekä tankkimittareita. CSV:n `run` ja `control_run` osoittavat näihin tuloksiin tai nimettyyn vanhaan kontrolliin. `±` tarkoittaa paritetun DPS-eron 95 % normaalilikiarvon puolileveyttä. Tankin kuolemalle on Wilson-väli. Tämän tutkimuksen vertailukohtaiset erot eivät kata kaikkia buildeja, consumable-yhdistelmiä, geariyhdistelmiä tai encountereita.
