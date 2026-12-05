# Testiraportti

## Research Intelligence v0.2 · 5.12.2026

| Testi | Tulos |
| --- | --- |
| Python 3.12.16 Windowsissa | 24/24. Mukana vanha schema 2, trait- ja equipment-kentät, tuntemattoman tiedon käsittely, itemID- ja dungeon-viitteet sekä Mission 005/006 -lähdemalli. |
| Lua 5.1 | Core-smoke, Research-kehystesti ja selaimen muodostaman Advisor-paketin tuonti läpäisivät. Testit kattavat rajoitetut API-palautukset, talentin, esinevariantin, viimeisen mittauksen, minimapin, välilehdet, haun, Cat/Bear-suodatuksen, tooltipit ja merkkien säilymisen. |
| Chrome, synteettinen aineisto | Kapeat ja isot näkymät, Mission 006, gear-variantit, hyväksytty ja hylätty suunnitelma, Advisor-kierros, Bridge-aineiston palautuminen vajaan kirjoituksen jälkeen. Ei JS-virheitä tai ulospäin lähteviä pyyntöjä. |
| Asennettu App Windowsissa | `/`, `/connected`, `/health` ja Research Pack vastasivat localhostissa. Molemmat käynnistystavat käyttävät samaa palvelinprosessia. Connected-näkymät ja Alt Dashboard tarkistettu Chrome-selaimella aidoilla paikallisilla tallenteilla. Hahmoaineistoa ei tulostettu tai lähetetty. |
| Asennettu addon | Core 0.2.0 ja Research Pack 2026.12.05.1 on asennettu pelin ollessa suljettuna. Seitsemän asennetun tiedoston tarkistussummat vastasivat ZIPiä. SavedVariables ja `.bak` säilyivät bitintarkasti. |

Auditissa tuoreessa tiedostossa oli kolme hahmoa ja game build. Sen `.bak`-versiossa oli varuste- ja yksi lepo-XP-havainto, joita tuoreimmassa tiedostossa ei enää ollut. Uloskirjautumiskorjaus validoitiin Lua-testissä. Aiempaa `.bak`-tiedostoa ei siirretty varsinaiseen tallenteeseen. Realm puuttui kolmesta tallenteesta. Advisor tarvitsee aidon realm-tunnuksen, yhteensopivan buildin ja tuoreen tallenteen. Vienti ja tuonti varmennettiin synteettisellä tunnuksella.

Oikeassa clientissä ovat avoinna AddOn-lataus, talentti-API:n todellinen palautus ja spellID-variantit, DaylightUI:n yhteiselo, ikkunan ja minimapin sijoittelu, tooltipit, pelisession ja uudelleenkirjautumisen kierros sekä eri resoluutiot. Valmiiden korttien hankintakattavuus riippuu julkaistusta tutkimuksesta. Dungeon-reseptejä, harvinaisia materialeja ja rep-vaatimuksia puuttuu, kun lähde ei varmista niitä.

## Connected Intelligence v0.1

Testiympäristössä käytettiin Linuxia, Chromiumia, Pythonia ja Luaa (texlua). Fixture kulki Python Bridgen kautta Chromiumiin ja Appin Advisor-vienti luettiin addonin Lua-koodilla. Selain tarkisti mobiilileveyden, Cat Maximumin 817,14 DPS, No Darkmoonin 811,57 DPS, Bearin erilliset mittarit, Idol of the Dreamin Enchanting-vaatimuksen ja agenttianalyysin tuonnin Estimate-luokassa. Lua tarkisti väärän hahmon, väärän buildin, vanhentumisen, vioittuneen kopion, viimeisen paketin säilymisen ja tooltip-asetuksen. Pythonin testit kattavat vakaan tiedostonluvun, vioittuneen snapshotin, loopback-rajoitukset ja vanhan skeeman.

Windows-käynnistintä ja WoW Foreverin oikeaa clientia ei suoritettu. StaticPopupin, item-tooltipin, gear-API:n ja SavedVariables-päivityksen live-yhteensopivuus tarkistetaan käyttäjätestissä.

Snapshotin talentit, aktiivinen spec, bag ja bank jäävät tuntemattomiksi. Variantin item-linkki säilyy, mutta siitä ei poimita enchant- ja suffix-ID:tä yleispätevästi. Asetukset ja suunnitelma säilyvät selaimessa. Bridge säilyttää uusimman havainnon hahmoittain prosessin ajan. Tavoitevalinta käyttää tutkittuja referenssiprofiileja, nykyistä gearia, käsin merkittyä omistusta ja saatavilla olevia ammattitietoja. Käyttäjäkohtainen simulaatiotarve viedään strukturoituna pyyntönä. Täydellinen talenttiero, automaattinen dungeon-tunnistus, englanninkielinen käännöstiedosto, LAN-julkaisu ja WoWSimsin suora paikallisajo jäävät jatkoon. Uusia simulaatioita ei ajettu.
