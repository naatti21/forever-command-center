# Patch Impact · 4.12.2026

Blizzardin 3.12. hotfix-merkinnässä Eye for an Eye kohdistettiin takaisin iskuun syyllistyneeseen kohteeseen. Stranglethorn Fishing Extravaganzan Tastyfish-koulujen on tarkoitus jatkua tapahtuman loppuun. Ensimmäinen muutos koskee Paladinia, toinen Fishingiä ja tapahtuman ajoitusta. Ne eivät edellytä Feralin taistelumatriisin uudelleenajoa. [Blizzard](https://worldofwarcraft.blizzard.com/en-us/news/24315281/wow-forever-hotfixes-november-16-2026)

WoWSimsin tarkistettu julkaisu on v1.0.23. Ajot käyttävät uudempaa master-committia fe67265b. WoWSimsin item-aineiston client build on 1.60.1.71139 ja Druid-spelldatan build 1.60.1.71091. Build-numero ja palvelin-hotfixit voivat erota toisistaan. Cat- ja Bear-goldenit täsmäsivät Mission 005:een pyöristystarkkuudella. Tämä ei takaa jokaisen uuden varusteen vertailukelpoisuutta. [Lukko](ENGINE_LOCK.json) · [Moottorivertailu](ENGINE_VALIDATION.json)

## Ennen raideja

Feralheart 4p:n Energy- ja Rage-procit ovat moottorissa. Dream, Howling, Ferocity, Brutality ja Enraged ovat toteutettuja. Ursine Twinsin tietokannan sisäinen Mangle-nimi on jäljellä, mutta efekti 1306483 resetoi Go-toteutuksessa Primal Biten Laceraten suorasta osumasta. Täysin absorboituneen osuman kelpoisuus on simulaattorin oletus. Ursine Twins -ajo koskee raidimateriaalia edellyttävää vaihtoehtoa, erillään pre-raidista. [Relic-audit](relic-mechanic-audit.json)

## Ensimmäinen raid-tier 9.12.2026

Wowhead julkaisi 4.12. palvelimelle päivitetyt Tier 1 -bonukset. Grovekeeper Rage 3p vaihtui Challenging Roarin 300 sekunnin cooldown-alennukseen ja 5p Barkskinin 20 sekunnin alennukseen. Grovekeeper Raiment 3p:n uudeksi hyödyksi ilmoitettiin Rebirthin kantaman kasvu 15 yardia ja manakustannuksen puolitus. Lukittu engine sisältää Rage 2p:n Defense- ja 4p:n Expertise-bonukset. Se ei sisällä uusia Rage 3p- ja 5p-efektejä.

Barkskinin 15 sekunnin kestolla ja jatkuvalla enimmäiskäytöllä downtime-vapaan pitkän taistelun laskennallinen uptime-raja nousee 25 prosentista 37,5 prosenttiin. Lyhyen pullin lopputulos riippuu iskujen ja Barkskin-ikkunan ajoituksesta. Challenging Roarin 600 → 300 sekunnin cooldown voi mahdollistaa toisen käytön samassa 300–599 sekunnin add-taistelussa. Yhdessä lyhyessä trash-pullissa cooldown ei lisää käyttöjä. Utility riippuu todellisesta taunt-kelpoisuudesta ja addien ajoituksesta. Nämä ovat cooldown-laskelmia, eivät TPS- tai DTPS-mittauksia.

Grovekeeper Ferocity 5p ja Howling antaisivat additiivisesti 6,5 sekunnin Shifting Power -cooldownin. Tästä ei voi päätellä cast-määrää tai DPS:ää ilman kokonaista 5p-settiä ja mana-APL:n validointia. Indeksoidut neljä crafted-osaa jakavat Unique-Equipped-kategorian 708. Kokeissa käytettiin yhtä Artisan’s Tier -osaa kerrallaan. BoE-osan voi hankkia Leatherworkerilta, eikä siitä seuraa vaatimusta pitää ammattia Druidilla. Reseptin ja varusteen binding ovat eri tietoja. [Tier-hotfix](https://www.wowhead.com/news/tier-set-bonuses-updated-for-wow-forevers-first-raid-tier-384092) · [Crafted Tier](https://www.wowhead.com/forever/news/itemization-of-crafted-tier-sets-revealed-in-wow-forevers-first-raid-tier-383946) · [Raidaikataulu](https://worldofwarcraft.blizzard.com/en-us/news/24303862)

## Myöhempi progression

Uusinta-ajo rajataan neljään riippuvuuteen, kun niiden pelidata varmistuu. Tarkista Tier-osien todelliset hankintalähteet ja set-jäsenyys, testaa Bearin uudet 3p ja 5p erikseen, mittaa laillinen Howling × 5p Shifting Power ja varmista Ursine Twins raid-setissä. Säilytä M005:n ja M006:n tulokset niiden omilla lukituilla engineillä. [Tier-audit](tier-mechanic-audit.json) · [Testisuunnitelma](tier-relic-synergies.json)
