# FCC v0.5 – visuaalinen suunnittelujärjestelmä

## Suunnittelusuunnat

A valittiin Desktopille, Mobilelle ja Addonille. Alla oleva vertailu kuvaa alkuperäistä suunnittelukierrosta. Selain käyttää tutkimuskatalogin item-kuvakkeista koostettua paikallista kuvaspriten tiedostoa, jotta kuvat toimivat myös offline-tilassa. Tuntemattomasta kuvakkeesta jää näkyviin itemin nimi.

| Ympäristö | A · Command Desk | B · Field Journal |
| --- | --- | --- |
| Desktop | Pysyvä navigaatio vasemmalla. Hahmolista ja valittu hahmo näkyvät rinnakkain, ja Legacy sekä profession-havainnot löytyvät samalta sivulta. | Päänavigaatio ylhäällä. Valittu hahmo ja havaintojen lukujärjestys ohjaavat sivua. Tilin milestoneilla on oma sivupalsta. |
| Mobile | Hahmolista. Level, rested-arvio ja tila näkyvät myös suljetussa rivissä. XP, skillit ja olennaiset havainnot avautuvat napauttamalla. | Yhden hahmon briefing kerrallaan, vaihto nimestä. Class, XP ja rested näkyvät heti. Professionit avautuvat tarvittaessa. |
| Addon | Kapea nykyisen hahmon näkymä. Gear ja Legacy ovat omat lyhyet näkymänsä. | Pysyvä hahmokonteksti ja osiot vasemmalla. Oikealla on valittu havainto tai itemin hankintatiedot. |

A auttaa vertaamaan useita alt-hahmoja yhdellä silmäyksellä. B antaa yksittäiselle hahmolle ja tutkimustuloksen tulkinnalle enemmän tilaa. Työpöydällä A:n rosteri sopii tiheään vertailuun, mutta B:n rakenne palkitsee pitkissä tutkimusnäkymissä. Puhelimessa A vaatii vähemmän napautuksia altien rested-poolien vertailuun. Addonissa A käyttää vähemmän pelitilaa. B:n kahden paneelin rakenne sopii hankintatiedon tarkistukseen, kun käytettävissä on riittävästi leveyttä.

## Yhteiset ratkaisut

- Navy-pohja `#0e1928`, kohopinta `#142235`, teksti `#f3f2eb`, sivuteksti `#aebdd0`, valinta `#e5c27b` ja rested-arvio `#91baf0`. Tilaa kuvaava teksti säilyy värin rinnalla.
- Otsikkoihin Georgia, käyttötekstiin Segoe UI. Pelissä käytetään natiiveja GameFont-tyylejä, item-kuvakkeita ja item-linkkejä.
- Pääotsikon jälkeen tärkein havainto. Lähteen laji ja ikä näkyvät havainnon yhteydessä. Mittaus, arvio, simulaatio, julkinen combat log ja tuntematon tieto saavat omat tekstimerkintänsä.
- Desktopissa itemin hankinta ja yhteenveto valinnan vieressä. Mobiilissa samat lisätiedot avataan koskettamalla. Näppäimistökohdistus näkyy ja tärkeissä mobiilipainikkeissa tavoite on vähintään 44 px.

Toimiva luonnos sisältää hahmon vaihdon, Legacy-tilat, item-haun, hankintatiedot, valittavat talentit ja addonin avaus-/sulkutoiminnon. Addon-luonnos on selaimessa renderöity mallinnus. Item-kuvat haettiin luonnoksen paikallisiin tiedostoihin Wowheadin kuvakejakelusta, varsinaisessa addonissa käytetään pelin kuvake- ja hyperlinkkidataa. Peliruudusta tarkistetaan vielä tekstiskaala, tooltipin sijainti ja muiden addonien samanaikaiset tooltipit.

## v0.4-pohjan alkuperäinen ohje

The Alliance roster supplies the dark navy and gold reference. Use deep navy for the application canvas, raised navy for working areas and gold for selection and primary actions. Borders and secondary text use cool slate. In-game surfaces share the same palette and retain WoW native item quality colors and icon resolution. Class colors label identity, with class text as the accessible equivalent.

Use compact rows, consistent horizontal padding, keyboard focus rings, visible labels and semantic headings. Keep item details activatable by keyboard and touch. Make secondary diagnostics expandable. Use the same display vocabulary across views: Observed, Estimate, Confirmed simulation, Screening, Theory and Unknown. Fit a two-column working area on wide screens and a stacked layout at narrower widths. Compact mode is a local preference.

Direct links use a view hash and optional item/dungeon identifier. Role, character selection, search text and compact mode survive navigation. User goals remain separate from observations and research.

## In-game addon (0.22)

`addon/ForeverCommandCenter/Style.lua` is the addon's kit: palette (`ns.ui.color`), button, tab, search box, portrait, scrollbar and shadow. Views use these controls and never style a frame themselves. Glyphs are FCC's own drawings from `tools/build_addon_media.py`, white and tinted at runtime. Item, spell and class icons come from the game.

- One window size on every view. Lists are paged to fit it.
- A tab's views sit on one strip under the tabs. Gold marks the open view and the chosen filter.
- A row reads left to right: glyph or icon, name, one muted line below, status on the right. An arrow means that it opens something.
- Hovering an item answers what it is and what it changes; a click is only for details. Use `ns.itemTip` in the addon; on the dashboard link to `#items/<id>` or set `data-item-id`.
- State is told in words and by a glyph: check for done, open ring for missing, dash for not observed.
- The Legacy route window (`LegacyRoute.lua`, `FCC_VIEW=popup`) is the one window that opens by itself: never in combat, closed until the next point once dismissed, with an Auto-open switch on it.
- Render views without the game: `FCC_VIEW=legacy python tools/preview_addon.py tests/fixtures/addon-preview.lua out.png`. Game icons show as placeholders. Before and after pictures are in `docs/design/addon-style/`.
