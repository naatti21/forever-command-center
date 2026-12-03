# Feral Synergy Labin toistaminen

Kohde on level 60 Night Elf Druid. WoWSimsin lähdekoodi, databasen binääri ja Go-versio on lukittu. Simulaation toistoon tarvitaan labin koko tutkimushakemisto. Hakujen Python-koodi käyttää standardikirjastoa.

1. Suorita laboratorion juuresta `bash mission-002/engine.sh` ja `bash mission-005/build-engine.sh`. Ensimmäinen rakentaa vanhan vertailumoottorin. Toinen rakentaa joulukuun 3. päivän master-commitin rinnalle.
2. Siirry hakemistoon `mission-005`. Aja `python gate.py` ja `python validate_patch.py`. Jälkimmäinen tarkistaa lukon ja jo arkistoidun Go-testituloksen. Go-testien uusinnassa käytä uuden checkoutin moduulia, lockin Go-versiota ja build tagia `with_db`. Testatut paketit ja tulokset ovat tiedostossa [upstream-tests.txt](gate/upstream-tests.txt).
3. Roolikohtaiset haut käynnistyvät komennoilla `python cat_optimizer.py` ja `python bear_optimizer.py`. Cat aloittaa useista kokonaisista seteistä, säilyttää perhekohtaisia ehdokkaita ja yhdistää lupaavia weapon-, enchant-, talent- ja APL-muutoksia. Bear seuloo roolikohtaisia vaihtoehtoja ja muodostaa Pareto-rintaman TPS:n, DTPS:n ja kuolematodennäköisyyden perusteella. Rintaman pistemäärä voi muuttua otoskoon mukana.
4. Suorita `python pair_lab.py`, `python slot_lab.py`, `python shared_items.py` ja `FCC_TALENT_WORKERS=1 python factorial.py all`. Pari- ja slottitulokset ovat ehdollisia dokumentoidulle ympäröivälle setille. Factorial-haku mittaa yhteisvaikutuksen vähentämällä kahden muutoksen yhteistuloksesta niiden yksittäiset vaikutukset. Stat-lisät ovat kontrolloituja kokeita.
5. Kun sarjat ovat valmistuneet, suorita `python collate.py` ja `python -m unittest discover`. Tiedosto search-coverage.json laskee toteutuneet ajot pakkauksista ja encounter-profiles.json yksilöi kontekstit. Simulaatiopyyntö sisältää myös käytetyt buffit ja APL:n.
6. Komento `python export_profile.py cat AJOTUNNISTE --cli-request > request.json` vie yhden ajoasetelman. Vaihda tutkimuksen nimeksi tarvittaessa bear, slot, pair, acquisition tai factorial. Uusi ajo onnistuu komennolla `../.engine/bin/wowsimcli-m005 sim --infile request.json --outfile result.json`. Ilman CLI-valitsinta vienti sisältää version, lähteen ja engine-commitin.

## Tulosten tulkinta

Seulonta käyttää tavallisesti 1 000 iteraatiota. Yksittäisten kilpailijoiden 95 prosentin välit lasketaan saman seedin iteraatioparien erotuksista, kun molemmat otokset ovat käytettävissä. Erillinen holdout vähentää parhaan seulontatuloksen valintaan liittyvää harhaa. Useita vertailuja sisältävien taulukoiden välit ovat nimellisiä. Hyvin lähekkäisiä tuloksia kannattaa lukea yhtenä vaihtoehtojen ryhmänä.

DPS mittaa koko taistelun keskiarvoa. Bear-rintamaa tulkittaessa tarkista myös kuolemien epävarmuusväli, healer-malli, TMI ja fyysinen Effective Health. Satunnaismallin kuolematodennäköisyys koskee pyynnössä kuvattua isku- ja parannussarjaa. Vastustajan live-kyvyt ja pelaajan reagointi vaativat erillistä näyttöä.

## Kelpoisuuden tarkistus

`audit_trials.py` tarkistaa arkistoidut setit yhteisellä gear-universumin validaattorilla. Cat-slottitutkimuksen pyyntöjen eristämisen korjaus testataan `test_isolation.py`-tiedostossa. Raid-reputaatioon luokitellut Warden’s Signet -variantit rajattiin sormusvertailusta. [Kelpoisuustulos](equipment-audit.json)

Lopputarkistuksessa verrattiin lisäksi iltapäivän masteria yhdeksällä kohdennetulla pyynnöllä. [Patch-tarkistus](gate/late-master.md)

Uudemman commitin erillisvertailu toistuu komennoilla `bash build-engine.sh --patch-probe` ja `python patch_probe.py`. Pakettien kokoaminen käyttää Mission 002:n asentamaa Go-työkaluketjua. Smart BiS -aineiston voi generoida uudelleen komennoilla `python dungeon_only.py` ja `python acquisition.py`. Lähdeluokituksen tuottaa `python universe.py`.
