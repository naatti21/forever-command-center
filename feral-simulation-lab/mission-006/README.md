# Toistaminen

Aja bash build-engine.sh ja python gate006.py. Python käyttää Mission 002:n ja 005:n versioituja request-rakentajia. Engine löytyy Mission 005:n kanssa samasta .engine-hakemistosta. Käytä Python 3.10+ ja lukon Go/protoc-versioita.

Aja python catalogs.py, python relic_lab.py, python equipment_trials.py, python isolated_set.py ja python combination_probe.py. Ajaminen käyttää runs-hakemiston jo valmiita sisältöhashiin sidottuja tiedostoja. Vältä saman tutkimuskomennon käynnistämistä kahdesti samaan hakemistoon. Python publish_results.py muodostaa profiilit, EHP:n ja synergiat. Python profession.py muodostaa luettelot ja suunnitelmat. Python -m unittest -v tarkistaa kriittiset rajat.

Tulospakkauksen request on WoWSims RaidSimRequest. Bearin archive-funktio deduplikoi JSON-otossarjat. Bearin expand_values palauttaa ne. CSV:n run- ja reference-kentät viittaavat runs/<id>.json.gz -tiedostoihin. 1 000 iteraation seulonta käyttää seediä 620061, 20 000 iteraation riippumaton varmennus seediä 620062. Erot raportoidaan paritetun per-iteraatioeron nimellisellä 95 % normaalivälillä. DPS- ja TPS-päätemittarit ovat roolikohtaisia. Bearin EHP käyttää vain landed physical -osumia. Suosituksia arvioitaessa katso myös DTPS, TMI ja kuolematodennäköisyyden väli.

Kustannusmalli ottaa JSON-tiedoston, jossa on materials, quotes sekä valinnaiset training, recipe, displaced_gathering, lost_recipes, hours, value_per_hour ja savings_per_unit. Aja python cost.py <polku>. Tuntematon hinta säilyy tuntemattomana.

Julkaisun ensimmäiset setti- ja relic-havainnot kannattaa tarkistaa live-palvelimelta raidien avauduttua. Katso PATCH_IMPACT_REPORT.md.
