# Mission 005 — Feral Synergy Lab

Level 60 Night Elf Druid. Tutkimuksessa suoritettiin 6,078,000 iteraatiota ja kuusi erillistä golden-ajoa. Engine on WoWSims Forever `6d9f826e21a1a0f5b0a93c79e26f63917aa77cf9`, patch 1.60.1. Blizzardin viimeisin tarkistuksessa löytynyt hotfix oli 1.12.2026. Julkaisun v1.0.23 jälkeinen master päivitti Icy Chillin ja kaksi item-procia. [Patch Gate](ENGINE_VALIDATION.json) · [Blizzard](https://worldofwarcraft.blizzard.com/en-us/news/24315281)

## Cat

180 sekunnin raid-Demonilla selustasta kärkeen valitun kokonaisuuden riippumaton tulos oli **817,14 ±0,37 DPS**. Talentit `050022-55000032023012125001-055`, APL `bleed-pool`. Tulos koskee kokeiltuja kokonaisuuksia. [Koko gear, enchantit ja verrokit](cat-bis.json) · [Yhteisvaikutukset](SYNERGY_DISCOVERIES.md)

## Bear

60 sekunnin raid-MT, yksi level 63 Demon. Alla ovat riippumattoman otoksen Pareto-vaihtoehdot. HPS, cadence ja iskujen parametrit määrittelevät, kuinka paljon riskiä tämä testi näyttää. [Healer ja encounter](bear-contexts.json) · [EHP, Rage, TMI ja luottamusvälit](bear-bis.json)

| Gear | Talentit | TPS | DTPS | Death % |
|---|---|---:|---:|---:|
| offense | `050022-5023020212310212501-055` | 2365,92 | 646,69 | 0,31 |
| mixed | `050022-5023020212310212501-055` | 2276,33 | 595,04 | 0,00 |
| dungeon-quest | `050022-5023020212310212501-055` | 2126,38 | 584,35 | 0,01 |
| feralheart | `050022-5023030212310112501-055` | 2090,71 | 522,30 | 0,00 |
| feralheart | `050022-5023030212310112051-055` | 1866,22 | 483,29 | 0,00 |

## Hakukattavuus

| Koe | Pyyntöjä | Iteraatioita |
|---|---:|---:|
| acquisition-runs | 36 | 492000 |
| bear-runs | 137 | 650000 |
| cat-runs | 327 | 1695000 |
| factorial-runs | 119 | 1525000 |
| pair-runs | 625 | 1347000 |
| slot-runs | 179 | 369000 |

Vain rajattu osa gear-universumista päätyi kokonaisiin simuloituihin setteihin. Yhden slotin ranking käyttää täydellistä vertailusettiä. Sen ensimmäisiä rivejä ei voi yhdistää suoraan parhaaksi setiksi. Live-saatavuus, tuntematon proc ja puuttuva hankintahinta vaativat kohdekohtaista tarkistusta. Dynaamisen hyökkäyskulman tulokset ovat staattisten encounterien sekoitusarvioita. [Kattavuus](search-coverage.json) · [Gear-universumi](gear-universe.json)

## Käyttö

Sormusten ja trinkettien parit, ase- ja enchant-kokeet sekä slot-vaihdot ovat hakemiston CSV-tiedostoissa. [Smart BiS](smart-bis.json), [yhteinen hankintapolku](dual-spec-progression.json) ja [dungeonit](dungeon-roadmap.json) kokoavat käytännön vaihtoehdot. [Toisto ja vienti](OPTIMIZER_ARCHITECTURE.md) · [Testit](tests.txt)
