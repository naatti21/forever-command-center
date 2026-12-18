# FCC v0.5 – Legacy-havainnot

**Pelistä luettu tieto.** Addon lukee saavutukset ja kriteerit pelin natiivista Legacy-puusta ja achievement-rajapinnoista. Ostetut rankit tulevat hahmokohtaisista `C_Traits`-konfiguraatioista. Ostettujen pisteiden katto ja Renown auttavat johtamaan pistebudjetin, kun molemmat tiedot palautuvat. Tallennettu kriteeri voi olla Complete, Missing tai Unknown. Bridge kuljettaa aikaleimat ja ymmärtää myös vanhoja tallenteita.

**Rajaukset.** Tunnetut account-wide tulokset yhdistyvät vain samassa rulesetissa. Tilin challenge-havainnoista ei johdeta toisen hahmon perk-rankeja. Staged-muutokset tai puutteellinen tree eivät vahvista rankeja. Havaitun tyhjän commitin voi tulkita nollaksi.

| Kohde | Missä vaikuttaa | Auki |
| --- | --- | --- |
| Well Rested | Briefing ja Roster näyttävät mitatun XP:n ja ehdollisen pool-arvion erikseen. Skenaariovaihtoehto voi mainita viimeisen mittauksen. | Pelin cap ja offline-kertymä ovat paikallinen malli. Tuntiarviota ei näytetä ilman havaittua rankia. |
| Talented | Laskuri näyttää nykyisen allokaation. Maksullinen respec edellyttää näyttöä hinnasta ja toimivuudesta. | Tarkista tämän clientin trainer-quote ja rankit. Älä käytä pelivaluuttaa tarkistukseen. |
| Diplomat | Laskuri vertaa kokonaisia toistoja ja tunnistaa rajakohdan, jossa seuraava rank ei säästä ajoa. | Payout ja rounding edellyttävät käyttökelpoista havaintoa. |
| Working Overtime ja Bountiful Harvest | Laskuri käyttää rajattuja yritys-, materiaali- ja saatavuusarvioita. Profession-korteissa näkyy havaittu skill cap. | Todelliset materiaalikustannukset ja hyöty eivät ilmene pelkästä perk-rankista. |
| Challenge-milestonet | Dungeon-havainto tulee vain vahvistetusti puuttuvasta kriteeristä suositellulla levelillä. | Suosituslevel, todellinen sisäänpääsy ja ryhmän saatavuus ovat eri tietoja. |

Auditointi luotti asennettuun API-lukijaan ja käytössä oleviin Bridge-tallenteisiin. Tässä vaiheessa ei verrattu pelissä auki olevaa `Y → Legacy Challenges` -paneelia. Testaa seuraavassa live-passissa sama kriteeri, tuore import ja toisen hahmon ostetut rankit. [Native API -toteutus ja live-tarkistus](docs/LEGACY_TRACKER.md)
