# Synergiat

Yhteisvaikutus on paritettu erotusten erotus. Alla käytetään riippumatonta 20 000 iteraation seedisarjaa. Positiivinen arvo tarkoittaa, että ensimmäinen muutos hyödyttää enemmän toisen muutoksen ollessa mukana.

| Vertailu | Yhteisvaikutus DPS | 95 % välin puolileveys |
|---|---:|---:|
| Blood Frenzy 0 → 2 × +56 Crit Rating | 2,58 | ±0,18 |
| Naturalist 2 → 5 × +12 Weapon DPS | 1,41 | ±0,00 |
| Heart of the Wild 2 → 5 × +40 Strength | 1,48 | ±0,00 |
| Rend and Tear 2 → 5 × ulkoinen bleed (omat Rake ja Rip pois) | 26,23 | ±0,02 |
| Feralheart Bands × Feralheart Walkers, kaksi muuta setin osaa | 9,21 | ±0,28 |
| Devilsaur Gauntlets × Devilsaur Leggings, perus-Hit | 8,82 | ±0,24 |
| Sama Devilsaur-pari, +90 Hit Rating | -0,52 | ±0,00 |
| Hit-lisän vaikutus Devilsaur-parin yhteishyötyyn | -9,34 | ±0,24 |
| Furor × Natural Shapeshifter, Shifting Power päällä vs pois | -1,27 | ±0,09 |

Talenttiriveillä molemmat buildit käyttävät 51 pistettä. Vaihtopisteet, varusteet, APL ja ajotunnisteet löytyvät [koemäärityksestä](factorial.py) ja [tuloksista](talent-gear-synergies.json). Taulukon kahdeksan tai neljän solun erot sisältävät kyseisen rotaation reaktion resurssimuutokseen.

### Nature’s Reach ja Hit Rating

- +0 Hit Rating. Nature’s Reachin toisen pisteen arvo Thick Hideen verrattuna oli 9,24 ±0,24 DPS.
- +40 Hit Rating. Nature’s Reachin toisen pisteen arvo Thick Hideen verrattuna oli 0,00 ±0,00 DPS.
- +60 Hit Rating. Nature’s Reachin toisen pisteen arvo Thick Hideen verrattuna oli 0,00 ±0,00 DPS.
- +90 Hit Rating. Nature’s Reachin toisen pisteen arvo Thick Hideen verrattuna oli 0,00 ±0,00 DPS.

Jokainen Hit-lisä on suhteessa samaan Mark of Fordring -settiin. Testipisteiden välinen raja ja hyökkäyskulman painotusherkkyys löytyvät [respec-aineistosta](respec-triggers.json).
