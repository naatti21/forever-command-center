# Arkkitehtuuri

WoW kerää havainnot → SavedVariables → Python Bridge → paikallinen selain. App lukee lukittuja tutkimustiedostoja ja pitää pelaajan suunnitelman erillään selaimen tallennustilassa. App muodostaa tekstipaketin → pelaaja kopioi paketin → Lua Advisor validoi ja näyttää sen. Ulkoiset agentit vaihtavat JSON-tiedostoja käyttäjän kautta. Engine ja raakadata elävät tutkimushaarassa.

Alt-dashboard, turvallinen SavedVariables-parseri, loopback-palvelin, Windows-käynnistin sekä olemassa olevat testit säilyvät. Snapshotin skeema 2 saa valinnaisia kenttiä. Samannimisten hahmojen erottaminen vaatii todennetun realmin. Vanhojen rivien realmin arvo on tuntematon.
