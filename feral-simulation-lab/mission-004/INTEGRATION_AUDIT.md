# Integration Audit

Suositeltu ylläpidettävä kokonaisuus on **versionoitu tutkimusdata + pienet exportit**. Käytä Leveling Codexia pistejärjestyksen näyttämiseen, Sharpie’s Gear Judgea paikallisille varustepainoille ja Sharpie’s Laboratorya varustesettien tarkasteluun. `export.py` tulostaa tiedonsiirtoon sopivia merkkijonoja. Varsinaisista talenttipisteistä ja pelitoiminnoista päättää pelaaja. [Kyvykkyysmatriisi](export-capabilities.csv) · [Kopioitavat esimerkit](export-samples.json)

| Kohde | Todettu tuonti ja raja |
| --- | --- |
| Leveling Codex | `LC1` tuo tarkan pistejärjestyksen. Viisi Mission 003 -polkua palautui samassa järjestyksessä addonin Lua-parserista. `LCL1` tuo loot-painot. Todennettu Feral-loot scorer ohittaa weapon DPS:n `feral=1`-profiilissa ja ilmoittaa set-bonuksen puuttuvan pisteytyksestään. Expertise sekä Feral Combat Skill jätetään tästä formaatista pois. |
| TalentCodex | Oma CurseForge-addon, eri projekti kuin Leveling Codexin ”Talent Codex code”. Dokumentoi nykyisen buildin tallennuksen ja valmiit buildit. Ulkoiselle importille ei löytynyt näyttöä. |
| Sharpie’s Gear Judge | `Pawn v1` ja Sixty Upgrades dokumentoitu. Tässä testattiin Pawn-parseri, custom-profiilin tallennus, rating-yksiköt sekä helperien cap-käyrä ja gearpoint-tunnistus. |
| Sharpie’s Gear Judge Talents | Julkinen lähde rekisteröi bundleen kirjoitetut buildit `T.RegisterBuild`-kutsulla. Käyttäjälle näkyvää ulkoisen talent-buildin importia ei löytynyt. |
| zTalentPlanner | Tekijä ilmoittaa URL-importin useilta Forever-laskureilta. Useimmat linkit voivat säilyttää järjestyksen silloin, kun linkki sisältää sen. Chromie-linkistä luodaan uusi järjestys. Pelkkää WoWSims-rankkimerkkijonoa ei todennettu. |
| Lazy Talents | Tekijä ilmoittaa Classic-tyylisen rankkikoodin ja yhden talentin per rivi -tuonnin. `wowsims` ja `names` ovat vientiehdokkaat. Parseria tai clientin indeksejä ei testattu tässä addonissa. |
| SimGearForever | Tekijä ilmoittaa Pawn-tuonnin ja weight editorin. Perus-Pawn on vientiehdokas. Käytettyä Rating-asteikkoa ja custom-pipelinea ei voitu testata. |
| Sharpie’s Laboratory | `SGJ:1` tuo varustelistat kahteen vertailuslottiin. Lua-testissä kaikki 16 optimoidun setin täytettyä slottia palautuivat täsmälleen. Clientin tulkitsemat enchantit ja suffixit vaativat pelivarmennuksen. |

## Käyttö ja yksiköt

Aja labin juuresta `bash mission-002/engine.sh`, jos paikallinen engine-checkout puuttuu. Exportin talenttivalidointi käyttää saman WoWSims-commitin Druid-talenttidataa. Jokaisessa pisteessä tarkistetaan classin puu, indeksi, spell ID, `definitionId`, rank, tier ja prerequisite. Codexille poimitaan kohteen järjestys sen omasta `TalentTreeData.lua`-tiedostosta. `LC1` sitoo koodin juuri tämän class-taulukon hashin avulla, ja export torjuu muuttuneet koordinaatit tai rankit. Pistejärjestyksen Lua-testi käyttää alkuperäistä parseria ja pelirajapintojen stubeja. Version vaihtuessa kokeile ensin kopiointia ja takaisinlukua. Codexissa custom pathin vaihto voi myös päivittää sen omia macroja, jos automaattiset macrot ovat päällä. [Codex Talents](https://github.com/mikertm/LevelingCodex/blob/6fa04000c1bf4277be34f41aec2f769075589df6/Talents.lua#L457)

```bash
python3 mission-004/export.py talent solo-cat --format wowsims
python3 mission-004/export.py talent solo-cat --format order --talented 5
python3 mission-004/export.py talent solo-cat --format codex --codex-source /polku/LevelingCodex
python3 mission-004/export.py weights mission-004/export-stat-weights.json --format sgj
python3 mission-004/export.py weights mission-004/export-stat-weights.json --format codex
python3 mission-004/export.py gear gear/optimized.json --format wowsims
python3 mission-004/export.py gear gear/optimized.json --format sgj-lab --item-link-fields
```

Painojen lähde on 20 000 iteraation level 60 Night Elf Cat, Adaptive APL, pre-BiS, level 63:n kohde, 180 s ja selusta. Pawn-oletus tulostaa DPS per rating point. `--format sgj` muuntaa Critin 14 ratingia/prosenttiyksikköön sekä Hitin, Expertisen ja Hasten 10 ratingia/prosenttiyksikköön. Kohteen `GetItemScore` muuntaa item ratingin takaisin prosenttiyksiköiksi ennen kertolaskua. Main-hand weapon DPS on per yksi aseen DPS. Feral Combat Skill säilytetään lähdedatassa, sillä testatussa Pawn-parserissa sille ei ollut nimenomaista mappingia. Käännekohtien yli käytetään vertailusimulaatiota. [Painot ja luottamusvälit](export-stat-weights.json) · [WoWSims ratingit](https://github.com/wowsims/forever/blob/eaf385d96a62657790529a5002896c7fba9604ca/sim/core/base_stats_auto_gen.go) · [SGJ scorer](https://github.com/Supersharpie/SharpiesGearJudge/blob/f28dad8e040a209b3b71fa163afcb421e8ffafcd/Helpers.lua#L2937)

WoWSims-gear export säilyttää equipment JSON:n. SGJ Laboratoryssa optional `--item-link-fields` kirjoittaa myös syntaktiset enchant/suffix-kentät. Parserikierros säilytti ne merkkitasolla. `GetItemInfo` oli testissä stub, joten todellisen item linkin kenttämerkitys ja itemien saatavuus jäävät client-testiin. Graafisiin näkymiin tai muiden addonien asennuksiin ei tehty muutoksia. [Laboratory-parseri](https://github.com/Supersharpie/SharpiesGearJudge_Laboratory/blob/4352fb73acff18c998481cb1b4273759d3db3593/Laboratory.lua#L882)
