# Tutkimusaineisto

## Research Pack 2026.12.05.1

`RESEARCH_PACK_MANIFEST.json` lukitsee skeeman, pelin buildin, tutkimuscommitin, moottorit, lähdemissiot ja generoituun Lua-tiedostoon sidotun SHA-256:n. `tools/build_research_pack.py` yhdistää repoissa julkaistut yhteenvedot yhdeksi malliksi ja tuottaa JSON- ja Lua-näkymät. Vuoden 2026 joulukuun 5. päivän versio käyttää Forever-buildia `1.60.1.71139`. Tarkempi build vaihtelee moottorin sisäisissä aineistoissa, kuten Mission 006:n ENGINE_LOCK osoittaa.

- Mission 001:n baseline ja Mission 002:n talenttitulokset näkyvät kontekstiin sidottuina johtopäätöksinä. Mission 003 antaa leveling- ja endgame-polut. Mission 004 antaa patch- ja siirtorajoja.
- Mission 005 antaa varustefinalistit, slottivertailut ja dungeonien polut. Enchant ja suffix kuuluvat kyseiseen ajoon. Slot-rankingin DPS/TPS-sija ei korvaa kokonaisen setin arviota eikä Bearin selviytymismittareita.
- Mission 006:n alkuperäiset idoliluettelo, engine lock, head-to-head ja kaksi idolirankingia on poimittu lukitusta tutkimuscommitista. Parierot ja luottamusvälit säilyvät. Täyden Tier 1 -setin toiminta, todelliset raidihankinnat ja osa profession-vaatimuksista vaativat lisää näyttöä.
- Pelistä saatu itemID on ensisijainen. Item-linkin variantti säilyy erikseen. Hankintakortit käyttävät Forever-aineistoa. Drop chance, kenttä tai ehto jätetään tuntemattomaksi, kun lähde ei vahvista sitä. Recipe-nimi, sitoutuminen tai rep-vaatimus voivat jäädä pelissä tarkistettaviksi.
- Vahvistettu simulaatiotulos, alustava seulonta, teoreettinen arvio, live-varmennettu, tuntematon ja mahdollisesti vanhentunut ovat erilliset näyttöluokat. Tämä julkaisu ei korota simulaatioita live-havainnoiksi. Paketti ei sisällä simulaatioiden raakadataa eikä henkilökohtaisia SavedVariables-tietoja.

`FCCResearchPack` on Coresta erillinen addon. Täytä `dist/FCC-Research-Pack-2026.12.05.1.zip`-paketista vain `FCCResearchPack`-kansio WoWin ollessa suljettuna. Varmuuskopioi vanha kansio ensin. Älä kopioi `WTF`-hakemistoon. Jos paketti puuttuu tai build poikkeaa, Core näyttää tilan ja säilyttää henkilökohtaisen suunnitelman. Sovelluksen ja addonin tutkimusversion voi verrata niiden versionäyttöjen kautta.

## Connected Intelligence v0.1

Manifestin git-commit ja tiedostokohtainen SHA-256 viittaavat tutkimushaaran alkuperäisiin tiedostoihin. Mission 005:n vertailukokeet, gear- ja encounter-metatiedot sekä run ID:t säilyvät. Mission 004:n esimerkkiviennit säilyttävät omat formaattinsa ja kontekstinsa. Tiedostot poimittiin ilman uusia simulaatioita. Alkuperäiset raakapyynnöt ovat tutkimushaarassa.
