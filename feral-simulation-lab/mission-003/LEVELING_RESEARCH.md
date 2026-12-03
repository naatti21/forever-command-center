# Night Elf Druid 1–60

WoWSims Foreverin `Player`-syötteessä ei ole hahmon level-kenttää. `character.go` käyttää moottorin kiinteää `CharacterLevel = 60` -arvoa. Kokeessa CLI hyväksyi ylimääräisen `player.level: 20` -kentän ja palautti samat 1 000 DPS-otosta kuin level 60 -kontrolli. Vihollisen level on säädettävissä henkilökohtaisen levelin pysyessä 60. Tämän vuoksi myöskään spell rankia, levelikohtaista gearia tai alhaisen levelin talentteja ei voi käsitellä normaalina 1–59-simulaationa. [Patch Gate](evidence/patch-gate.json) · [Player proto](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/proto/api.proto) · [Character source](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/character.go)

## Hahmon luominen ja muodot

| Level | Hanki tai tarkista | Etenemisen painotus |
| --- | --- | --- |
| 1–3 | Wrath, Healing Touch ja Mark of the Wild | Teldrassil, spell-pull, ase ja käytettävissä oleva quest-gear. Stamina pienentää kuolemariskiä, Intellect pidentää cast-jaksoa. |
| 4–5 | Moonfire, Rejuvenation | Käytä Moonfirea harkiten lyhyissä taisteluissa, joissa DoT jää kesken. Huomioi mana ja seuraavan pullin etäisyys. |
| 6–7 | Thorns ja Wrath Rank 2 | Itemilevelin rinnalla selviytymistä ja manaa, erityisesti usean vihollisen tilanteissa. |
| 8–9 | Entangling Roots ja Healing Touch Rank 2 | Roots tarjoaa etäisyyden hallintaa ulkona. Varaudu Bear Form -questiin. |
| 10 | Bear Form, Darnassus ja Moonglade; Maul ja Growl | Ensimmäinen talenttipiste. Bear mahdollistaa tankkauksen ja manan säästön formissa. |
| 14 ja 16 | Cure Poison -quest 14, Aquatic Form -quest ja Swipe 16 | Aqua parantaa vesireittejä, Swipe lisää Bear-työkaluja usealle mobille. |
| 20 ja 24 | Cat Form -quest 20, Prowl, Claw, Shred ja Rip 20, Rake 24 | Suorita Cat Form -quest ja tarkista trainer-rankit. Cat on vahvimmillaan kun vältät turhat formivaihdot ja saat hyökkäykset perille ennen kohteen kuolemaa. |
| 30 ja 40 | Travel Form trainerilta 30, Dire Bear Form trainerilta 40 | Travel helpottaa välimatkoja. Dire Bear tukee dungeon-painotusta. |

Aikataulu perustuu Foreverin spell-dataan ja class quest -lähteisiin. [WoWSims spell data](https://github.com/wowsims/forever/tree/eaf385d96a62657790529a5002896c7fba9604ca/sim/core) · [Icy Veins, Druid Quests](https://www.icy-veins.com/wow-forever/druid-class-quests) · [Icy Veins, Shapeshift Forms](https://www.icy-veins.com/wow-forever/druid-shapeshift-forms) · [Warcraft Tavern, Cat Form](https://www.warcrafttavern.com/forever/guides/druid-cat-form-quests/)

## Viisi pistepolkua

- **Solo Cat** suosii Ferocitya ennen Cat Formia, ottaa Feral Swiftnessin varhain ja kasvattaa Claw/Rake- sekä bleed-hyötyä myöhemmin. Sopii selustaan pääsyn vaihdellessa ja liikuttaessa usein. Tavoite sisältää Feral Swiftness 2/2 ja Furor 3/5.
- **Dungeon Bear** valitsee ensin Ferocityn sekä Bearin armor- ja threat-työkalut sekä etenee Bear-tavoitteeseen. Suosi gearia, joka tasaa healerin kuormaa. Bearin threat-tilanne vaihtuu ryhmän DPS:n ja pullin koon mukaan.
- **Mixed** tasapainottaa Bearin tankkaustyökalut ja Cat leveling -liikkumisen. Polku tarjoaa Feral Chargea, kestävyyttä ja myöhemmin Cat-capstonea. Se sopii vuorotteluun, jossa Cat-endgamen viimeiset DPS-pisteet eivät vielä ratkaise.
- **Cat endgame** päätyy Mission 002:n vahvistettuun Cat-tavoitteeseen. Ferocity valmistuu levelillä 14 ja Furor levelillä 19. Polkua puoltaa se, että respec jää tarpeettomaksi, jos nykyinen build ja tavoite vastaavat toisiaan.
- **Bear endgame** päätyy samaan 51 pisteen Bear-tavoitteeseen kuin Dungeon Bear eri tasonvalintajärjestyksellä. Polku tuo Feral Chargen yhden levelin aiemmin, jos Bear on tason 60 päärooli.

Jokaisella polulla on 51 järjestysnumeroa, legal tree -validointi ja vaihtoehtoja. `before` ja `after` sisältävät lailliset välitilat. Seuraava piste valitaan nykyisestä buildista, sen käytetyistä pisteistä ja tier-/prerequisite-säännöistä. Jos täsmällinen tavoite tarvitsee poikkeavan pisteen tilalle toisen, suunnittelija ilmoittaa respec-tarpeen ja voi silti näyttää laillisen seuraavan pisteen. Tarkista suunta levelillä 20, 40 ja 60 roolin muuttuessa. [Pistepolut](leveling-paths.json) · [Talent-arvot](leveling-talent-values.csv) · [Polkualgoritmi](progression.py) · [Method Leveling](https://www.method.gg/wow-forever/wow-forever-druid-leveling-guide-and-talents)

Method ja Warcraft Tavern puoltavat Ferocityn, Feral Swiftnessin ja muiden varhaisten Feral-valintojen käytännön hyötyä. Sharpie’s Gear Judge Talents julkaisee leveling-mallin, jossa mukana ovat myös gear ja downtime tekijän mukaan. Yhteiset varhaiset valinnat tukevat polun käytännöllisyyttä. Reittien tai täsmällisten pistejärjestysten paremmuutta ei mitattu samalla datasetillä. [Warcraft Tavern, Druid Leveling](https://www.warcrafttavern.com/forever/guides/druid-leveling-guide/) · [Sharpie’s Gear Judge Talents](https://www.curseforge.com/wow/addons/sharpiesgearjudge-talents)

## Mitä optimoidaan ennen leveliä 60

Mittaa aika pullista viimeisen kohteen kuolemaan ja erottele seuraavan pullin siirtymä, loot/quest sekä lisätauot, jotka eivät mahdu siirtymän sisään. Tallenna vastustajan level, mobien määrä, miss/dodge/parry, damage taken, HP/mana/energy ennen ja jälkeen, käytetty heal sekä juoma- ja ruokailuaika. Näin Cat-single, Cat-multipull ja Bear-pull voidaan verrata samoilla reittiosuuksilla. `1 / (1 + movement bonus)` arvioi vain saman matkan juoksuaikaa. Feral Swiftness 2/2:n 30 %:n liikenopeus tekee siitä noin 23,1 % lyhyemmän, kun bonus on aktiivinen. Kokonaishyöty riippuu matkan osuudesta. Mana- ja heal-taukojen kohdalla vain muun tekemisen ulkopuolelle jäänyt aika kasvattaa kiertoa. Pelistä puuttuvat mittaussyötteet jätettiin tyhjiksi, joten aineisto ei sisällä arvioitua XP/h:ta, kill speediä eikä downtime-sekunteja. [Druid talent data](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/ui/sim/talents/trees/druid.json)

## Gearinäytön tulkinta

[Gear progression](gear-progression.json) sisältää 13 checkpointia ja kuusi täyttä level 60 -kuormaa, mukana Bear. Gear-listat tarkistavat item ID:n ja minimum equip levelin. Lyhyet listat täydentävät käytössä olevaa gearia, arvioi silti faction, quest prerequisite, drop-, craft- ja Auction House -saatavuus. Weapon DPS tai Feral Combat Skill voi vaihtaa arvoa formissa ja kohteen levelin mukaan. Feral-proc, set-kynnys, enchant, Hit ja Expertise arvioidaan kutakin level 60 -requestia vasten. Alle level 60 gear-lähtötiedot ovat checkpoint-ehdokkaita. Serverihintoja ja hankinta-aikoja ei mitattu. [Gear ranking](gear-upgrade-ranking.csv)
