# Käyttäjätestaus Foreverissa

## Research Intelligence 0.2.0

- [ ] Kirjaudu druidille. Tarkista AddOns-listasta `Forever Command Center 0.2.0` ja `FCC Research Pack 2026.12.05.1`. Varmista, että `/fcc` ja minimap-painike avaavat ja sulkevat ikkunan DaylightUI:n kanssa.
- [ ] Siirrä ja skaalaa ikkuna. Testaa käytössä olevilla resoluutioilla ja kirjaudu uudelleen. Tarkista sijainti, skaala ja suodattimet.
- [ ] Hae `220606` sekä `Idol of Ferocity`. Vertaa hankintapaikkaa, reseptiä ja pelin omaa item-tooltipia. Testaa `/fcc tooltips` ja tarkista valinnan säilyminen.
- [ ] Valitse Cat ja Bear vuorotellen. Selaa Blackrock Depthsiä ja Stratholmea. Merkitse esine tavoitteeksi, omistetuksi tai sivuutetuksi. Tarkista, että ruutu muistaa valinnat ja toinen hahmo saa omat merkintänsä.
- [ ] Vertaa Talents-välilehteä oikeaan talenttipaneeliin. Tarkista `/fcc debug`. Kirjaa mahdolliset puuttuvat tai rankeissaan poikkeavat spellID:t.
- [ ] Vertaa varusteita, linkkejä, suffixia ja enchantia pelin omaan tooltipiin. Tallenna uloskirjautumalla tai `/reload`-komennolla. Tarkista, että uusi havainto näkyy Bridgessä eikä aiemmin mitattu tieto katoa vanhentuessaan.
- [ ] Sulje Bridge ja varmista, että Research, haku, Dungeons ja tavoitemerkinnät toimivat edelleen. Kokeile Craftingissa Dreamin materiaalimäärää ja valmiusehtoa.
- [ ] Avaa App uudelleen työpöydältä. Tarkista Gear Intelligence sekä Mission 006. Kokeile Agent Exchangea ja henkilösuunnitelman tuontia omalle hahmolle. Advisor-tuonti tarvitsee yhteensopivan buildin ja realm-tiedon.

## Connected Intelligence v0.1

- [ ] Windows käynnistää Appin loopback-osoitteeseen.
- [ ] Druidin etunimi, sukunimi, realm ja build täsmäävät pelissä ja Appissa.
- [ ] Tarkista gear ja item-linkin variantti. Vertaa ammatteja, XP:tä ja Rested XP:tä.
- [ ] Vaihda gearia ja tee /reload. Tarkista tiedot myös toisella hahmolla.
- [ ] Vie Advisor-paketti ja tuo se komennolla /fcc import. Tarkista /fcc advisor ja itemin tooltip.
- [ ] Kytke tooltip pois. Tarkista asetusten säilyminen ja väärän paketin hylkäys.
- [ ] Vertaa Cat Maximumia ja No Darkmoonia sekä Bearin TPS/DTPS-vaihtoehtoja.
- [ ] Vie backup, muuta tavoitetta ja palauta backup.

## Anywhere 0.4 device acceptance

- [ ] Run the Windows desktop audit and compare all old shortcuts and planner data.
- [ ] Verify and migrate v0.3 browser goals and legacy history at the original browser origin.
- [ ] Create the single FCC shortcut and archive only verified redundant shortcuts.
- [ ] Back up the current addon plus research pack and install with WoW closed.
- [ ] Confirm private Tailscale Serve access from the authorized phone and denial outside the authorized access.
- [ ] Install the PWA and check cached research and plans in airplane mode.
- [ ] Compare the same 20-, 40- or 60-minute window on desktop and phone after synchronization.
- [ ] Compare `Y → Legacy Challenges` with `/fcc legacy` and the desktop Legacy tab after `/reload`.
- [ ] Verify a completed and a missing criterion, the advisory level band on two eligible characters and its exclusion on an out-of-range character.
- [ ] Check the current trainer quote and realm-specific Talented reset status before considering a paid change, without submitting a reset.
- [ ] Inspect a live quest reward, merchant, inventory item and chat link with the normal addon set.
- [ ] Confirm combat tracker behavior, restored panel positions and scaling.
- [ ] Restore a disposable backup to validate recovery and offline conflict handling.
- [ ] Review Mission 007 candidate separately before selecting it for active recommendations.
