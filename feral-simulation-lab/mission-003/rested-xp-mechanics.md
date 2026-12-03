# Forever Rested XP

## Näyttö 3.12.2026

- Blizzard kuvaa Foreverin Camp Tentin voivan antaa Rested XP:tä enintään 5 % seuraavan levelin XP-vaatimuksesta. Hahmon suurempi oleva saldo ei saa tästä rajasta lisäbonusta. Lähde ei määritä tentille offline-kertymänopeutta. [Blizzard, Campfires](https://news.blizzard.com/en-us/article/24301516/gather-around-the-campfire-in-world-of-warcraft-forever)
- Warcraft Tavernin Forever-opas ilmoittaa rested-alueen perusvauhdiksi 5 % XPMaxista kahdeksassa tunnissa ja katoksi 150 % XPMaxista. 24 h tuottaa tällä oletuksella 15 %, viisi vuorokautta 75 % ja kymmenen vuorokautta 150 %, jos lähtösaldo on nolla, XPMax säilyy ja oletukset pätevät. Kyseessä on Forever-oppaan arviointiperuste. Tämän tutkimuksen live-snapshoteja ei ole. [Warcraft Tavern, Experience](https://www.warcrafttavern.com/forever/guides/experience)
- Blizzard kuvaa **Well Rested** Legacy-perkin nostavan kattoa ja nopeuttavan kertymää. Tarkkaa rankkikaavaa, tick-väliä, logout-paikan ja buffin yhteisvaikutusta, ulkotilan kertymää, XPMax-vaihdon käsittelyä ja palvelineroja ei todennettu. Issue #3:n perusparametrit kannattaa pitää konfiguroitavina ja tuntemattomat ehdot jättää avoimiksi. [Blizzard, Legacy System](https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system) · [FCC #3](https://github.com/naatti21/forever-command-center/issues/3)

## Issue #3:n mittauspöytäkirja

1. Kirjaa `GetXPExhaustion()`, `UnitXPMax('player')`, level, `IsResting()`, aikaleima, client build, kartta tai vyöhyke jos saatavilla, ja Well Rested -rank. Säilytä erot todellisen nollan, `nil`-arvon ja API-rajoituksen välillä. Käytä saman levelin XPMaxia yhden mittausvälin ajan.
2. Testaa saman levelin hahmoja innissä ja ulkona, vähintään kahdella eripituisella offline-välillä. Toista lähtösaldolta nolla ja osittaiselta saldolta. Kontrolloi Well Rested -rank ja toista valituilla eri rankeilla, jos käytettävissä. Tentin mittaus tehdään omassa parissa ilman offline-oletusta.
3. Mittaa ensimmäinen XP-snapshot kirjautumisessa ennen tappoja tai questeja. Tarkista erikseen, miten kill XP, quest XP ja level-up vaikuttavat saldoon tai XPMaxiin. Lyhyet mittausvälit auttavat tunnistamaan tickin, paljon pidempi väli erottaa kallistuksen katosta. `IsResting()` on kirjautumishetken tila. Tallenna logoutissa erillinen havainto, jos API on käytettävissä.
4. Jos parametrit vahvistuvat, issue #3:n `min(cap × XPMax, observed + rate × XPMax × hours)` voidaan toteuttaa niiden version alla. Tuntemattomalle paikan, Legacy-rankin tai XPMaxin yhdistelmälle näytetään mitattu saldo ja mittausikä. Tuore snapshot korvaa projektion. Täyttymisaika ilmaistaan vain vahvistetuilla parametreilla. 150 % levelistä ja 100 % Rested-kapasiteetista ovat eri suureita.
5. Alttien vertailun hyvä ensimmäinen mittari on luettu Rested-saldo ja snapshotin ikä. Kun reitille on mitattu eligible kill XP ja siihen käytetty aika, bonuksen potentiaali voidaan suhteuttaa `min(rested budget, eligible kill XP)` -arvona tunnissa. Quest-painotteisten ja kill-painotteisten reittien kokonaistehokkuus tarvitsee omat havaintonsa.

Offline-estimaattori ja alt rotation kuuluvat olemassa olevaan issueen. Mission 003 toimittaa lähteet ja mittauspöytäkirjan. [FCC #3](https://github.com/naatti21/forever-command-center/issues/3)
