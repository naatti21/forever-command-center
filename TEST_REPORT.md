# FCC v0.5 – testiraportti

Suunnittelun tarkistuspiste ja A-suunnan varmennus 8.12.2026.

| Tarkistus | Tulos |
| --- | --- |
| Python | 49 testiä läpäisty. Bridge, SQLite, snapshots, rajapinnat, tutkimuspaketin lähde ja Legacy-laskuri. |
| Lua 5.1 | Addon snapshot, Research, Legacy capture sekä Advisor-paketin validointi ja tuonti läpäisty synteettisellä paketilla. |
| Node | Briefing-mallin ja FLB-viennin testit läpäisty. Mukana puuttuva rank, havaittu nolla ja tunnistamaton positiivinen rank sekä mitatun rested XP:n erillinen käsittely. |
| Chromium | Desktop- ja 390 px -näkymät, puhelimen hahmorivin avaus, alavalikko ja ensimmäinen sisältöotsikko, varusteslotit ja kuvakkeet, talenttivalinta, PWA:n päivitys vanhan välilehden ollessa auki, offline-uudelleenlataus, vanhojen session-draftien arkistointi, Legacy-tilat, Mission 007 ja FLB-vienti synteettisellä datalla. |
| Asennettu FCC | Paikallisen ja yksityisen Bridge-osoitteen App-, worker- ja tutkimustiedostot tarkistettu. Havaittu selaimeen jäänyt v0.4 Next Session -välimuisti. v0.5-korjaus testattu erillisessä ympäristössä. |
| Luonnokset | Kahden suunnan näkymät renderöity. Item-haku, lähteeseen valinta, talentit ja addonin näkymän vaihto sekä avaus ja sulku tarkistettu selaimessa. |
| Live WoW ja puhelin | Asennettujen addon-tiedostojen ja yksityisen mobiilileveyden näkymän tarkistus tehty. Pelipaneelin kuva, asennettu PWA oikealla puhelimella, FLB:n live-tuonti ja alueellinen Mission 007 -varmennus ovat auki. |

Testit käyttivät erillistä synteettistä Lua-tiedostoa ja SQLite-tietokantaa. Auditointi luki asennetun sovelluksen näkymät. Peliä ei avattu tässä vaiheessa. Tutkimusnäyttö luettiin olemassa olevista tuloksista.

## v0.4:n aiempi varmennus

The historical v0.1–v0.3 test records remain available at the base revision. [Base validation record](https://github.com/naatti21/forever-command-center/blob/7ea0dfc2393a23d58ebe2f0bbc593be3a53adc16/TEST_REPORT.md)

| Environment | Checks |
| --- | --- |
| Python 3.12 on Linux | Original bridge and dashboard regression suite, SQLite migrations, transactional rollback, concurrent conflict, duplicate operations, stable game-file reads, backup integrity, database generation changes, protected game facts, addon journal merge and hostile HTTP request handling. |
| Chromium and Playwright | v0.3 Dashboard and Connected suites, authentic served assets, 320px legacy roster, desktop and 390px rendered mobile, tap-to-open item details, explicit browser data migration, offline reload, persisted drafts, reconnect, conflicting desktop and mobile edits, Bridge shutdown and restart. |
| Lua via texlua and actual Addon source | Existing snapshot and research fixtures, legacy Advisor export/import, corrupt and wrong-character FCCSESSION1 import, repeat import, combat write guard, progress transition and return through a real SavedVariables-format file. |
| Build and artifacts | Research Pack generator checks, Lua syntax, Python compile, package contents and SHA-256 checksums. |
| Deployment | One server process was exercised in Linux. Windows shortcut and PowerShell installation, native Forever add-on behavior, real Tailscale access, phone installation and live addon performance remain acceptance checks. |

The browser test plans on a phone-sized touch context, updates a real SQLite service, exports the plan, runs the addon Lua parser and progress recorder, writes the fixture and reads back the result in the browser. The concurrent desktop edit stays on the server while the offline phone draft is retained for review. The phone context opens its cached shell again when the Bridge is stopped. The captured screens use synthetic character data. [Rendered phone session](docs/screenshots/phone-session.png) · [Touch item details](docs/screenshots/phone-item.png) · [Desktop session](docs/screenshots/desktop-session.png)

Run the Python tests with python -m unittest discover -s tests -p test_*.py. Browser tests are tests/anywhere_browser.cjs, tests/connected_browser.cjs and tests/dashboard_browser.cjs. They require a Playwright module and Chromium. Set PLAYWRIGHT_MODULE and CHROMIUM_EXECUTABLE for existing installations, and LUA to the installed Lua runner if needed.

No simulations were run. The Mission 007 candidate is derived from the published research branch and leaves existing active results available.
