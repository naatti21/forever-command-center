# Legacy Intelligence · WoW Forever 1.60.1

Legacy Challenge antaa yhden Battle.net-accountille jaetun pisteen non-Hardcore-hahmoille. Jokainen hahmo käyttää ansaittuja pisteitä itsenäisesti. Julkaistu käyttökatto on 16 pistettä per hahmo. Talented 5/5:n voi siten virittää leveling-altille samaan aikaan, kun main käyttää pisteensä profession- tai endgame-tarpeisiin. [Blizzard Legacy System](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system)

## Talented ja pisteiden aikataulu

Talented 1–5 vaatii 5 Adventure-pistettä ja Well Rested 5/5:n. Ensimmäinen Talented-rank vaatii yhteensä kuusi käytettävissä olevaa Legacy Pointia. Kaikki viisi rankia maksavat Well Restedin kanssa yhteensä 10 pistettä. Kun rank `r` on aktiivinen ennen ensimmäistä class-pistettä, ensimmäinen piste tulee tasolla `10−r`, ja `min(51,max(0,level−9+r))` antaa käytettävissä olevan class-talent-budgetin. Ensimmäisen ja viimeisen pisteen väli säilyy 50 levelinä. [Wowhead, Talented](https://www.wowhead.com/forever/spell=1225474/talented) · [Icy Veins, Legacy tree](https://www.icy-veins.com/wow-forever/legacy-system)

| Talented | Ensimmäinen piste | Pisteitä lvl 10 | 51. piste |
| ---: | ---: | ---: | ---: |
| 0 | 10 | 1 | 60 |
| 1 | 9 | 2 | 59 |
| 2 | 8 | 3 | 58 |
| 3 | 7 | 4 | 57 |
| 4 | 6 | 5 | 56 |
| 5 | 5 | 6 | 55 |

`legacy.py` tuottaa kuusi aikataulua, jotka liittyvät kaikkiin viiteen Mission 003 -polkuun `order`-kentällä. Koska tierit riippuvat käytetyistä pisteistä ja prerequisiteista, saman pistejärjestyksen siirtäminen aikaisemmaksi säilyttää sen laillisuuden. Bear Form 10, Cat Form 20 ja spell-rankit säilyttävät omat unlockinsa. Feral Swiftness voi avautua Talented 5/5:llä jo levelillä 10, mutta Cat-liikenopeuden käytännön hyöty edellyttää Cat Formia. Erillinen arvio on testattava, jos Talented ostetaan kesken leveling-polkua tai poistetaan respecillä. Leveling Codex ja Sharpie’s Talents näyttävät lähteissään ensimmäisen pisteen tasona 10. Leveling-`LC1` säilyttää järjestyksen. Tarkka Talented-aikataulu kulkee JSON-datan mukana. [Aikataulut](legacy-leveling-schedules.json) · [Mission 003 -polut](../mission-003/leveling-paths.json)

## Well Rested ja Thrill of Adventure

Well Rested 0–5 kasvattaa rested-kertymän nopeutta ja kattoa tooltippohjaisesti kertoimella `1 + 0,04 × rank`. Alla on **ehdollinen laskelma**, kun Mission 003:ssa käytetty perusmalli innissä on 5 % XPMaxista / 8 h ja 150 % XPMaxista kattona. Molemmat skaalautuvat samalla kertoimella, joten oletettu aika nollasta täyteen pysyy 10 vuorokaudessa. Camp Tent, offline-tickit ja ulkoalueiden nopeus jäävät live-testiin. Issue #3:n mittauspöytäkirjaan kannattaa lisätä sama snapshot vertailulle rank 0 vs. rank 5. [Icy Veins, Well Rested](https://www.icy-veins.com/wow-forever/legacy-system) · [Mission 003 -mittauspöytäkirja](../mission-003/rested-xp-mechanics.md) · [FCC #3](https://github.com/naatti21/forever-command-center/issues/3)

| Rank | XPMaxia / 8 h | Katto XPMaxista |
| ---: | ---: | ---: |
| 0 | 5,0 % | 150 % |
| 1 | 5,2 % | 156 % |
| 2 | 5,4 % | 162 % |
| 3 | 5,6 % | 168 % |
| 4 | 5,8 % | 174 % |
| 5 | 6,0 % | 180 % |

Thrill of Adventure 1–5 palauttaa 1–5 % max Healthista ja Manasta 10 sekunnin aikana, kun hahmo tekee killing blow'n non-trivial-kohteeseen. Tooltip rajaa dungeonit, raidit ja battlegroundit pois. Tässä ei mitattu procien päällekkäisyyttä, refreshiä, ylitäyttöä eikä kill speediä. Valinta hyödyttää outdoor-reittiä erityisesti, kun omat last hitit ovat yleisiä ja mana/heal-downtimea ehtii poistua. Dungeon-painotteisella altilla Talented vaikuttaa talentti-unlockeihin; Thrillin tilalle voi valita oman activityn perkkejä. [Icy Veins, Adventure perks](https://www.icy-veins.com/wow-forever/legacy-system)

## Profession-perkit

- **Working Overtime** nostaa ilmoitettua skill-up-mahdollisuutta 4–20 %. Säästön mittaamiseen tarvitaan reseptin baseline skill-up chance ja craftiin käytetyt materiaalit. Tooltip ei yksin ratkaise absoluuttisen ja suhteellisen riskimuunnoksen yksityiskohtaa.
- **Bountiful Harvest** antaa 20–100 % enemmän Scarce-materiaaleja gather-keruussa. Mittaa Scarce yield erikseen koko materiaalikorista. Gathering voi silti rahoittaa muiden professionien 150/225/300-rajat.
- **Bartering** pienentää vendorien gold-hintoja 5/10 %. **Performance Bonus** antaa rankista riippuen 5/10/15 % mahdollisuuden kaksinkertaistaa crate-turn-inin Merchant's Favor ja vaatii Bountiful Harvest 5/5:n. **Master Chef** antaa 10–50 % mahdollisuuden lisätulokseen kelpoisissa resepteissä. **Luremaster** antaa 25/50 % mahdollisuuden lisäkalaan, kun lure on aktiivinen. **Dedicated Study** nostaa alinta soveltuvaa skillia päivittäisellä 23 tunnin cooldownilla, tai antaa rajat täytettyään Elemental Essenceä. Profession-perkit käyttävät samaa 16 pisteen budjettia kuin Adventure. Sijoita ne hahmolle, joka oikeasti craftaa tai kerää. [Blizzard, Professions](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system) · [Icy Veins, rankit](https://www.icy-veins.com/wow-forever/legacy-system)

## Käytännöllinen hankintapolku

1. **Ensimmäinen main.** Druid level 25 antaa yleensä ensimmäisen pisteen. Jos materiaalit ja trainer ovat jo saatavilla, non-gathering primary profession skill 150 on toinen aloitusreitti. Main level 25/45/60 tuottaa kolme pistettä. Yhdistä progression gear-farmi ennestään tarvittaviin dungeon-loppubosseihin. Kunkin tasovälin kaikki loppubossit vastaavat yhtä pistettä. Yksi dungeon ei yksin täytä ryhmää. [Blizzard Legacy Challenges](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system)
2. **Kuuden pisteen kynnys.** Mainin kolme level-pistettä sekä kahden jo harjoitetun non-gathering professionin 150-rajat tekevät viisi. Kuudes voi tulla halvemmasta 225-rajasta, valmiiksi lähes loppuun suoritetusta dungeon-sarjasta tai toisen classin level 25:stä. Kun Well Rested 5/5 ja Talented 1/5 voidaan ostaa, altin ensimmäinen piste siirtyy levelille 9. [Icy Veins, Challenges](https://www.icy-veins.com/wow-forever/legacy-system)
3. **Kymmenen pisteen kynnys.** Mainin level-pisteet 3 + kahden non-gathering professionin rajat 6 + yksi dungeon-ryhmä 1 tekee 10. Jos viimeisiä profession-rajoja ei kannata ostaa, vaihtoehdot ovat jo kertyneet seikkailu- tai PvP-challenget tai eri classin altti level 25/45. Pisteet ansaitaan per challenge, joten saman classin levelin toisto ei anna samaa pistettä uudelleen. [Blizzard Legacy Challenges](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system)
4. **Täytä 16 jo tehtävällä sisällöllä.** Mainin levelit 3 + kaksi professionia 6 + kaikki dungeon-ryhmät 3 + exploration ja Lord Valthalak 2 tekee 14, mikäli kaikki ovat vielä ansaitsematta ja sisältö on saatavilla. Kaksi eri classin level 25 -rajaa, tai jo käynnissä olevan PvP-polun asianmukaiset rewardit, voi täydentää 16:een. Raidipisteitä voi laskea vasta kun raid on avattu ja challenge valmis. Joulukuun 3. päivän reittiin ei laskettu 9.12. avautuvia raideja. Yhden hahmon 16 on Blizzardin mukaan mahdollinen myös muilla kategorioilla. [Blizzard Legacy](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system) · [Forever-sisältöaikataulu](https://news.blizzard.com/en-us/article/24303862/world-of-warcraft-forever-whats-next-panel-recap)

Valitse matkalla lähin saavuttamaton milestone, jonka Gold-, materiaali- ja ryhmäkustannus on omassa tilanteessa pienin. Näille reiteille ei mitattu tuntinopeutta eikä serverihintaa. Alle level 60 Legacy-aikataulu on perk- ja talenttidatasta laskettu, eikä se sisällä simuloitua XP/h:ta.
