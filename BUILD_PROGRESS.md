# Research Intelligence v0.2 · 5.12.2026

| Checkpoint | Tulos |
| --- | --- |
| A · Audit | Windows-asennus, lähtöhaara ja tutkimuslukot tarkistettu. Havaittujen talenttien, esinevarianttien ja statien luenta lisätty. Puuttuvat havainnot erotellaan viimeksi tunnetuista. Varmuuskopio tehty ennen ja jälkeen pelin sulkemisen. |
| B · Pack | Mission 001–006, 127 esinekorttia ja seitsemän dungeon-kohdetta. Lua ja JSON generoidaan samasta mallista. Erillinen Research Pack ZIP. |
| C · UI | Minimap-painike, kuusi välilehteä, haku, suodattimet, siirto, skaalaus ja valinnainen seuranta. Testattu Lua-kehyksillä. Oikea peliclient ja DaylightUI vielä avoinna. |
| D · Item | Esinehaku, hankintakortit, itemID, linkit, variantit, omat merkinnät ja tooltipit. Näytetään julkaistu hankintatieto ja tunnetut aukot. |
| E · Dungeon | Yhteinen indeksi, Cat/Bear, omistus ja erilliset etenemisvaiheet. Dungeon-reseptien lähdekattavuus on rajallinen. |
| F · Talents ja relic | Feral Hybrid 10–59, erilliset Cat- ja Bear-polut levelillä 60, havaitut talentit ja varovainen spellID-vertailu. Mission 006:n kontekstikokeet ja epävarmuudet näkyvissä. |
| G · Ammatit | Hahmoluokan ammattisuunnitelma, mitatut skillit, Dreamin resepti ja materiaalit, omat määrät ja siirtymän tarkistuslista. Syndicatorin dataa ei luettu. |
| H · App | Yhteinen Research Pack, luettava gear ja diagnostiikka, Agent Exchange, validoitu henkilökohtainen suunnitelma ja Advisor. Alt-dashboard säilyy omassa osoitteessa ja pikakuvakkeessa. |

Core 0.2.0 ja Research Pack 2026.12.05.1 asennettiin WoWin ollessa suljettuna. Windows App käyttää edelleen samaa paikallista porttia ja kahta työpöydän pikakuvaketta. Hahmotallenteet säilyivät. Pelissä tehtävät tarkistukset ovat hyväksymislistassa.

## Connected Intelligence v0.1

- A valmis. Pohjana alt-readiness-haaran 3792fd4. Se sisältää addonin ja Bridgen haarojen historian. Main on 3a7c75f. PR:t #1 ja #2 ovat auki. Issue #3 koskee Rested XP:tä. Sen laskentaa ei kopioida tähän. Tutkimushaarasta f1af3204 on poimittu julkaistut Mission 003–005:n aineistot. Mission 001–002:n merkitys on engine-, vertailu- ja talenttiperusta myöhemmissä julkaisuissa.
- B valmis. Connected-näkymä reitillä /connected. Alt-dashboard säilyy juurireitillä. Cat ja Bear, item-haku, roadmap ja synergiat käyttävät lukittua dataa.
- C valmis. Bridge hyväksyy vanhan snapshotin ja valinnaiset realm-, build-, equipment- ja stats-havainnot. Prosessin aikana vanhempi havainto ei korvaa uutta. Advisorin siirtokuori muodostetaan Appissa.
- D valmis. Read-only Advisor avautuu komennoilla /fcc advisor, /fcc talents ja /fcc dungeons. /fcc import avaa liitettävän paketin kentän. Tooltipit ovat valinnaiset. In-game UI:n live-varmennus on käyttäjätestauksen kohta.
- E valmis. Settings / Integration sisältää Agent Exchange -tiivistelmän, JSON-viennin ja analyysituonnin, SimulationRequestin, varmuuskopion sekä tutkimuksen addon-formaattien esimerkkiviennit.
- F valmis fixture-testaukseen asti. App, Bridge ja Advisor testattiin yhdessä Chromiumilla ja Lua-tulkilla. Windows ja Forever-client vaativat käyttäjätestauksen. Seuraava vaihe on suorittaa USER_ACCEPTANCE_CHECKLIST.md:n peliosuus, kirjata rajapintahavainnot ja täydentää snapshotin puuttuvat kentät.
