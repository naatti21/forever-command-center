# Tutkimusaineisto

## Legacy route estimates

`research/legacy-route.json` lists the sources of the point rules, challenge names, median leveling hours, profession costs and level limits. They were read on 2026-12-24 from community pages and are estimates, except the point rules, which are Blizzard's. PvP hours are FCC's own guess. The hours between level 1 and 25 (2026-12-31) are FCC's: level times that the Polestar addon measured on nine characters of one account, scaled to the source's 29 hours. Nothing else was measured in the game.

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

## Legacy perks · 2026-12-18

All 21 English names matched exactly across the two sources below. Spell IDs are
confirmed in [ClassicUA's Forever spell table][spells] and cross-checked against
[TalentEmu's Forever entries][traits]. Only the IDs were compared. FCC's existing
ranks, prerequisites and layout remain authoritative here. Icon filenames are
[Forever beta client references reported by the calculator][beta], pending a live
game check. Wowhead links are lookup targets, not independent observations in this
pass (HTTP 403). No ID was inferred from ordering or a neighbouring spell.

| Perk | Spell ID · source | Icon filename · source | Forever lookup |
| --- | --- | --- | --- |
| Well Rested | [1225478](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L561) | [`spell_nature_sleep`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L100) | [Wowhead](https://www.wowhead.com/forever/spell=1225478) |
| Thrill of Adventure | [1225472](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L557) | [`ability_hunter_huntervswild`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L102) | [Wowhead](https://www.wowhead.com/forever/spell=1225472) |
| Talented | [1225474](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L558) | [`ability_marksmanship`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L106) | [Wowhead](https://www.wowhead.com/forever/spell=1225474) |
| High Alert | [1225477](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L560) | [`spell_shadow_detectlesserinvisibility`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L104) | [Wowhead](https://www.wowhead.com/forever/spell=1225477) |
| Field Medicine | [1225475](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L559) | [`inv_misc_bandage_05`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L110) | [Wowhead](https://www.wowhead.com/forever/spell=1225475) |
| Field Guide | [1225479](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L562) | [`inv_fishingchair`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L108) | [Wowhead](https://www.wowhead.com/forever/spell=1225479) |
| Frequent Flier | [1225490](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L564) | [`achievement_guild_ridelikethewind`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L112) | [Wowhead](https://www.wowhead.com/forever/spell=1225490) |
| Working Overtime | [1225451](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L551) | [`inv_misc_pocketwatch_03`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L115) | [Wowhead](https://www.wowhead.com/forever/spell=1225451) |
| Bountiful Harvest | [1225435](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L550) | [`inv_misc_bag_18`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L117) | [Wowhead](https://www.wowhead.com/forever/spell=1225435) |
| Bartering | [1225459](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L555) | [`inv_misc_coin_06`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L119) | [Wowhead](https://www.wowhead.com/forever/spell=1225459) |
| Master Chef | [1225457](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L554) | [`achievement_profession_chefhat`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L123) | [Wowhead](https://www.wowhead.com/forever/spell=1225457) |
| Performance Bonus | [1225456](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L553) | [`racial_dwarf_findtreasure`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L121) | [Wowhead](https://www.wowhead.com/forever/spell=1225456) |
| Luremaster | [1225455](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L552) | [`inv_misc_basket_04`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L127) | [Wowhead](https://www.wowhead.com/forever/spell=1225455) |
| Dedicated Study | [1225469](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L556) | [`inv_misc_book_08`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L125) | [Wowhead](https://www.wowhead.com/forever/spell=1225469) |
| Gourmand | [1225499](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L566) | [`inv_misc_food_64`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L130) | [Wowhead](https://www.wowhead.com/forever/spell=1225499) |
| The Quick and the Dead | [1225500](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L567) | [`spell_shadow_deadofnight`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L132) | [Wowhead](https://www.wowhead.com/forever/spell=1225500) |
| Reinforce | [1225497](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L565) | [`inv_misc_armorkit_17`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L134) | [Wowhead](https://www.wowhead.com/forever/spell=1225497) |
| Permanence | [1225502](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L569) | [`spell_misc_emotionhappy`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L138) | [Wowhead](https://www.wowhead.com/forever/spell=1225502) |
| Diplomat | [1225485](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L563) | [`inv_scroll_03`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L140) | [Wowhead](https://www.wowhead.com/forever/spell=1225485) |
| For Great Honor | [1225501](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L568) | [`achievement_bg_winwsg`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L136) | [Wowhead](https://www.wowhead.com/forever/spell=1225501) |
| Reagent Economy | [1225503](https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L570) | [`inv_misc_candle_02`](https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L142) | [Wowhead](https://www.wowhead.com/forever/spell=1225503) |

[spells]: https://github.com/greenya/ClassicUA/blob/3904c6b6e8c017a57ba7cb4be3f3b00a299c943a/entries/forever/spell.lua#L550-L570
[traits]: https://github.com/alexqu0822/TalentEmu/blob/e877d7a7945358a075c5355dd8b58b4bd7fdc215/Data/classic-forever.lua#L595-L615
[beta]: https://github.com/githnja/legacy_calc/blob/d7069f0981203f0c5ec2e9f8f4f709e593297cbd/index.html#L92

**Artwork.** The checked-in 56 px cells are original FCC symbols drawn by
`tools/build_legacy_icons.py`. The identifiers above refer to game filenames,
not permission to redistribute game textures. To use a locally authorised set,
run `python tools/build_legacy_icons.py --icon-dir PATH` with the named PNG or
JPG files, then `python tools/build_anywhere.py` in a private checkout. Do not
commit or distribute the resulting private sprite or archives. Run both commands
again without arguments to restore the FCC set. Pillow is only needed to draw or
pack a sprite. The dashboard contacts no image host.

## Gear catalogue and build weights · 2026-12-23

- `gear-catalog.json` and `GearCatalog.lua`: item facts (stats, level, who can wear it, sources) from `assets/database/db.json` of WoWSims Forever, commit `0c3357a`, MIT. Built by `tools/build_gear_catalog.py`. Items without a level requirement in that data get item level - 5 and are marked as estimated. No icons or other artwork are included.
- `spec-guides.json` and `SpecGuides.lua`: FCC's own stat-weight runs with `wowsimcli` built from the same commit, on the presets in `simulation/profiles/`. `tools/build_spec_guides.py` states what is measured and what is FCC's choice (Stamina, tank scoring, the two healer estimates).
- `research/builds.json` and `BuildResearch.lua`: FCC's own simulations (`tools/build_research_builds.py`) with the same `wowsimcli` and presets. Gear search, slot ranking, talent worth and fight lengths per build; results are for level 60 with full raid buffs. Restoration Druid and Discipline Priest are ranked by estimated points only.
