# FCC v0.5 – kehitysvaihe

Haara `dev/fcc-refinement-v0.5` alkaa paikallisesti asennetusta Briefing-commitista `cac18a9`. Käyttäjä valitsi A-suunnan kaikille kolmelle alustalle.

- Asennettu työpöytänäkymä ja yksityinen PWA auditoitu. Tarkastettu käytössä ollut Research Pack ja Mission 007 -ehdokas addonin tiedostoista.
- Kuusi FLB-aineistoa luettu ja Mission 001–007:n näkyvyys kirjattu. Toteutettu rajattu Cat-vienti FLB:n Pawn-parserille.
- Korjattu Well Rested -rankin puuttuvan tiedon tulkinta. Lisätty PWA:n välimuistin päivitys, kun uusi offline-paketti on kokonaan ladattu.
- Valmisteltu Mission 007 -ehdokkaan toinen versio ja erotettu nykyinen Bear-ehdokas historiallisesta vertailusta. Tulokset erotellaan simulaatioista ja osittaisesta live-lokinäytöstä.
- A-suunnan työpöytä näyttää hahmolistan ja valitun hahmon rinnakkain. Puhelimessa hahmolista avautuu riveittäin, ja alareunassa ovat Briefing, Legacy ja More. Pelissä kompakti Briefing avautuu ilman hakua ja tutkimus suodattimineen on syvemmällä.
- Equipment käyttää valittavia slotteja, paikallisia item-kuvakkeita ja hankintatietoja. Talents näyttää tierit ja valitun noden tiedot. Tekniset lisätoiminnot, tilisuunnitelma ja synkronoinnin hallinta löytyvät Settingsistä. Historiallinen vertailu ja käyttäjän tavoitteet säilyvät.
- Paketit `FCC-Addon-0.5.0.zip` ja `FCC-Research-Pack-2026.12.08.1.zip` rakennetaan samalla työkalulla. Research Packin pohja on Mission 001–006, ja siihen sisältyy Mission 007.2 -aineisto. Bearin live-soveltuvuus pysyy erillisenä simulaationäytöstä.

## v0.4:n aiemmat vaiheet

Base revision `7ea0dfc` from `dev/unified-command-center-v0.3`.

- A. Audited the v0.3 shell, legacy roster, desktop launchers, addon modules and uploaded Alliance planner. Linux workspace has no mounted Windows drive, running Forever client, or second device.
- B. Added transactional SQLite with revisioned plans, explicit browser migration, Bridge observation persistence, and backup and rollback. The original 25 Python v0.3 tests pass.
- C–H. Implemented the private Serve boundary, offline shell, shared session and outgoing and returning addon protocol. The Mission 007 candidate stays separate from active advice.
- I–J. Browser, fixture, packaging and documentation checks recorded below as completed.
- Verified the two-browser offline conflict and session round trip, including Lua, the real parser, Bridge shutdown and reopening the session from cache.
- Added rendered desktop and phone-viewport screens, reproducible packages, Windows audit/install script, and setup and recovery documentation.
- Final checks passed for 32 Python tests, both legacy Lua suites, all three Chromium suites, and both distribution checksums. The current reference remains Mission 006. Mission 007 candidate state is explicit.
- Windows installation, a real phone on the tailnet, and WoW-client compatibility/profiling remain acceptance steps. Test fixtures never altered installed addons or player data.
