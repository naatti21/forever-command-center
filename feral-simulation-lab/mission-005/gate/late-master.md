## Uusi master tutkimuksen aikana

WoWSimsin master eteni 3.12.2026 iltapäivällä committiin `01e22f0426aac6e22129f51adddccb387716f222`. Olennaiset muutokset koskivat muun muassa Clearcastingin vapauttamaa castia ja Poised-buffia, leech-healien käsittelyä sekä itemien hotfix-dataa. Verrattu UI-databasen semanttinen muutos koski kolmea spell-ikonia. Go-toteutuksissa oli myös taistelumekaniikan muutoksia. [Upstream-erittely](late-master.json)

Käänsimme tämän commitin erilliseksi binääriksi. Toistimme Cat- ja Bear-goldenit ja samat 20 000 iteraation pyynnöt kahdelle Cat-finalistille sekä viidelle Bear-vaihtoehdolle. Jokaisen verratun otosparin DPS-ero oli täsmälleen nolla. Bearin TPS- ja DTPS-otokset täsmäsivät myös. Tämä rajaa muutoksen vaikutusta mitatuissa profiileissa. Muiden itemien, leech-vaikutusten ja Poised/Clearcasting-yhdistelmien tulokset ovat edelleen alkuperäisen lukon tuloksia. [Mittaukset](../patch-probes/comparison.json)
