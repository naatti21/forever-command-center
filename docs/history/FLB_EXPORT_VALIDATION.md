# FCC v0.5 – FLB-viennin varmennus

Luettu tutkimusbranch `research/flb-evaluation`, commit `c14898dfbc3672aa3ca99f4c28537810484b47d3`. Auditointi kattoi API-auditin, benchmarkin, integraatioehdotuksen, UX-katsauksen, weight-yhteensopivuuden ja capability-taulukon. FCC:n vastaus on rajattu, käsin kopioitava export. FLB hoitaa oman item-scoren, leveling-suositukset ja plannerin. FCC:n export ei kutsu FLB:n APIa, lue sen SavedVariables-tiedostoa tai sisällä sen oletuspainoja ja tietokantoja. [FLB-tutkimuspaketti](https://github.com/naatti21/forever-command-center/tree/c14898dfbc3672aa3ca99f4c28537810484b47d3/research/external-providers/flb)

| FCC:n lähdeyksikkö | Vientikenttä | Muunnos |
| --- | --- | --- |
| DPS per stat-piste | Agility, Strength, Ap | Säilytä |
| DPS per Hit Rating | HitRating | Kerro 10:llä |
| DPS per Crit Rating | CritRating | Kerro 14:llä |
| DPS per Expertise Rating | ExpertiseRating | Säilytä. FLB tekee muunnoksen |
| DPS per Haste Rating | HasteRating | Säilytä |
| DPS per equipped weapon DPS | MeleeDps | Säilytä |
| DPS per bonus Feral Combat Skill | Ei tuettua kenttää | Jätä pois ja merkitse vienti osittaiseksi |

Vertailu koskee Mission 004:n level-60 pre-BiS rear Cat -asetelmaa, 180 s ja 20 000 iteraatiota. FLB 1.14.0:n Pawn-parseri käytti tutkimuksessa näitä sekoitettuja yksiköitä ja normalisoi positiivisen AP:n arvoon 1. Expertise pysyy lineaarisena. FLB:n score ei kuvaa rear/front-asetelman dodge- ja parry-rajoja. Feral Combat Skillin tutkimus kuvaa varusteiden lisäbonusta. Harjoiteltavan weapon skillin etenemistä ei mitata. Pidä Bearin TPS, DTPS ja TMI erillisinä tutkimusmittareina. [Yksikkötutkimus](https://github.com/naatti21/forever-command-center/blob/c14898dfbc3672aa3ca99f4c28537810484b47d3/research/external-providers/flb/FLB_WEIGHT_COMPATIBILITY.md)

Node-testin odotettu merkkijono on sama tutkimusfixture, jonka kentät testattiin FLB 1.14.0:lla. Chromium-testissä App tuottaa sen oikeasta tutkimusdatasta. Live-pastea ei tässä ympäristössä tehty.
