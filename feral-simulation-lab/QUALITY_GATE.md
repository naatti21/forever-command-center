# Quality Gate 1 · PASS

WoWSims Forever `v1.0.22` kääntyi Go 1.27.3:lla ja käyttöön otettiin julkaisun `with_db`-tagi. Käännöksen Go build info vahvistaa puhtaan lähdepuun ja commitin `d7a4d6760dc44264abc7cc1b43b9f0466c25f14d`. GitHub ilmoitti tarkistushetken uusimmaksi vakaaksi julkaisuksi `v1.0.22`. Tarkistushetken `master` oli `7c22e3492ad577256f00430064c1548f4caf2a3f`. Julkaisu on 119 committia PR:n #1256 merge-commitin `b138f086c47130565f80f9c73747e2fafc9a57f7` edellä ja sisältää sen. [Julkaisu](https://github.com/wowsims/forever/releases/tag/v1.0.22) · [PR #1256](https://github.com/wowsims/forever/pull/1256)

Game patch on `1.60.1`. Pinned checkoutin spell-store-manifesti määrittää uusimmaksi buildiksi `1.60.1.71139` (items). Druid, racials ja shared ovat `1.60.1.71091`. SHA-256-tarkistussummat sitovat myös db.bin- ja leftover_db.bin-tiedostot ajon lähdekoodiin. [ENGINE_LOCK.json](ENGINE_LOCK.json)

| Kriteeri | Näyttö |
|---|---|
| Käännetty moottori toimii | Release-konfiguraation mukainen CLI, paikallinen VCS commit ja riippuvuustiedot |
| Feral Cat oikeasti simuloitu | Julkaistu CLI ja itse käännetty CLI, 1 000 iteraatiota jokaisessa ajossa |
| JSON ja CSV | Pyyntö, koko RaidSimResult, ajojen JSON- ja CSV-yhteenvedot |
| Toistettava | Kaksi paikallista ajoa samalla seedillä ja samalla syötteellä |
| Vertailuprofiili tarkistettu | Cat suite tarkistettiin upstreamin omia .results-odotuksia vasten, tämän Gate-pyynnön mittarit täsmäsivät julkaisubinaarin kanssa |
| Smoke-tarkistus | Shred, Rake, Rip, Elune's Light sekä Energy ja Combo Points näkyvät mittareissa |

## Referenssi ja tulos

Night Elf Druid level 60, Cat gear, Cat talents ja Adaptive Cat APL ovat upstream-presetistä. Encounter ja buffit seurattiin upstreamin Cat `sweepRequest`-testiapurista. Yksi level 63 Demon, 180 s, kesto ilman vaihtelua, ilman ilmoitettua armoria, 250 ms reaction time, rear, ei consumables, seed 101 ja kolme kiinteää worker-splittiä. Upstream UI:n Cat-defaultissa ovat Tauren, 180 ± 5 s ja oletusconsumables. Gate-pyyntö seuraa Night Elf -testiprofiilia. [Cat test request](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/sim/druid/feralcat/request_test.go) · [Presets](https://github.com/wowsims/forever/blob/d7a4d6760dc44264abc7cc1b43b9f0466c25f14d/ui/specs/druid/feralcat/presets.ts)

| Ajo | DPS | Iteraatioiden SD | 95 % CI |
|---|---:|---:|---:|
| Julkaisubinaari | 903,928446 | 31,979215 | ±1,982092 |
| Paikallinen 1 | 903,928446 | 31,979215 | ±1,982092 |
| Paikallinen 2 | 903,928446 | 31,979215 | ±1,982092 |

Kaikki 1 000 DPS-otosta täsmäsivät samassa järjestyksessä. Suurin poikkeama oli 0 DPS. Jakauma, action- ja resource-mittarit täsmäsivät. Raaka JSON voi erota taulukoiden järjestyksessä, joten vertailu järjestää action- ja resource-tietueet tunnisteittain. [Ajojen vertailu](results/gate1-validation/comparison.json)

Upstreamin Druid-, Balance-, Cat-, Bear-, Restoration- ja CLI-testipaketit läpäistiin. Laboratorion 9 testiä läpäistiin. Setup-skriptin kautta tehty uusintakäännös ja Gate-replay läpäistiin samalla binäärin tarkistussummalla. [Setup](reports/setup-verification.txt) · [Gate-replay](results/gate1-replay-check/comparison.json) Gate validoi lukitun moottorin toteutuksen, simulaatioputken ja upstream-regression. Live-palvelimen vastaavuus vaatisi saman game buildin in-game combat logit. [Upstream-testit](reports/upstream-tests.txt) · [Laboratoriotestit](reports/lab-tests.txt)
