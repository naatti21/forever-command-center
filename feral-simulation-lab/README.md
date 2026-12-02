# FCC Feral Simulation Lab

Itsenäinen WoW Forever -simulaatiolaboratorio. CLI ajetaan paikallisesta WoWSims Forever -checkoutista. Ajotiedostot soveltuvat myöhempään FCC-käyttöön versionoidun JSON-rakenteen kautta.

334 oikeaa CLI-ajoa tuotti 1 626 000 iteraatiota. Mukana on 266 seulonta- tai gate-ajoa ja 68 varmistusajoa. [Ajoindeksi](reports/run-index.csv) · [Tulostiedostojen tarkistus](reports/artifact-verification.txt)

## Toisto Linux amd64:llä

Tarvitset Gitin, curlin, tarin, unzipin, GNU coren työkalut, maken ja Python 3.11+:n. Setup asentaa Go 1.27.3:n, protoc 36.2:n ja protoc-gen-go 1.36.12:n projektin `.engine/`-hakemistoon. Ensimmäinen käännös hakee lukitut Go-moduulit. Pidä projektihakemisto eri paikassa kuin FCC:n tuotantokoodi.

```bash
./scripts/setup.sh --test
python3 scripts/lab.py gate --out results/gate1-replay
python3 -m unittest discover -s tests -v
```

Täsmälleen tämä Gate-pyyntö on [profiles/reference-cat.json](profiles/reference-cat.json). Ajo käyttää julkaisubinaaria vertailuun, kääntämääsi CLI:tä kahteen paikalliseen ajoon ja kirjoittaa vertailun `comparison.json`-tiedostoon. Käytä uutta tuloshakemistoa uusintakierroksella. Tutkimusmatriisin käynnistys käyttää mukana toimitettua [Gate-vertailua](results/gate1-validation/comparison.json).

```bash
for stage in baseline baseline-confirm mechanics mechanics-confirm stats crit gear gear-fixed-front gear-procs gear-undead crossover-screen crossover tank-30s crit-confirm rotation rotation-confirm rotation-boundary; do
  python3 scripts/study.py "$stage" || exit
done
python3 scripts/report.py
```

Yksittäisen koneellisesti luettavan pyynnön voi ajaa komennolla `python3 scripts/lab.py run --request profiles/reference-cat.json --out results/custom-001`. Matriisiajot voivat jatkua valmiiden, tarkistussummaltaan täsmäävien ajojen jälkeen. Riippumatonta uusinta-ajoa varten siirrä aiemmat vaihehakemistot ja säilytä `results/gate1-validation/`. Setup voi ladata Go-moduulit uudelleen puhtaalla koneella. Circl haetaan suoraan versionhallinnasta ja tarkistetaan upstreamin `go.sum`:lla.

## Tiedostot

| Polku | Sisältö |
|---|---|
| [ENGINE_LOCK.json](ENGINE_LOCK.json) | Release, commit, työkalut, patch, game-file buildit ja tarkistussummat |
| [QUALITY_GATE.md](QUALITY_GATE.md) | Gate 1:n hyväksyntä, riippumaton julkaisuvertailu ja rajaukset |
| [RESEARCH_LOG.md](RESEARCH_LOG.md) | Ajot, päätökset, havainnot ja puuttuva näyttö |
| [profiles/](profiles/) | Referenssipyyntö, talent-stringit ja APL-variantti |
| [gear/](gear/) | Upstream- ja laboratorioprofiilit sekä testatut gear-vaihtoehdot |
| [results/](results/) | CLI:n pyyntö ja tulos, raakadata, JSON- ja CSV-yhteenvedot |
| [reports/](reports/) | Vertailutaulukot ja testitulokset |
| [scripts/](scripts/) ja [tests/](tests/) | Asennus, tutkimusmatriisit, raportointi ja regressiotestit |

## Ajon tietomalli

`request.json` on upstreamin protobuf `RaidSimRequest` ProtoJSON-muodossa. Se sisältää raidan, pelaajan, encounterin ja simulaatioasetukset. `raid.parties[0].players[0]` sisältää specin, gearin, talentit ja APL:n. Gear seuraa upstreamin 17 slotin järjestystä, myös tyhjät slotit. Seed on ProtoJSONissa `int64`-merkkijono.

`result.json` on `RaidSimResult`. Pelaajan metrics-polku on `raidMetrics.parties[0].players[0]`. `iterationsDone` kertoo toteutuneen ajon laajuuden ja `error` on onnistuneessa ajossa `null`. `dps.avg` ja `dps.stdev` ovat jakauman tunnuslukuja. `dps.allValues` sisältää saman seed-järjestyksen kuin vertailuajot. `actions`, `auras`, `resources`, `threat`, `dtps` ja `chanceOfDeath` tulevat samasta tuloksesta. Action- ja resource-laskurit ovat kumulatiivisia, ja laboratorio jakaa ne ajon iteraatioilla tarpeen mukaan.

`summary.json` kantaa `schema_version: 1` -version, engine- ja gear-datan jäljitettävyyden, request- ja result-tarkistussummat, DPS:n sekä sen epävarmuuden. Se sisältää koko ajopyynnön ja resource-aggregaatit per iteraatio. Vastaava CSV sisältää gear-, APL-, buffs/debuffs-, encounter- ja resource-JSON-kentät. Pidä `run_id` yhdessä vaihehakemiston kanssa tai tunnista ajo `request_sha256` ja `binary_sha256` -kentillä. Vertailutaulukoiden epävarmuus on 95 %:n normaalilikiarvo vertailukelpoisten seedien paritetuista DPS-eroista. Yksittäisen ajon 95 %:n väli on `mean ± 1.96 × SD / sqrt(n)`.

Jaettu ZIP sisältää lähdeskriptit, profiilit ja ajotulokset. Setup rakentaa CLI:n paikallisesti ja lataa upstreamin työkalut. Upstreamin datan ja APL:n lisenssi on MIT. Käännöksen mukana käytetty upstream-lisenssi on [UPSTREAM_LICENSE](UPSTREAM_LICENSE).

## Mission 002

[Dynamic Talent Value Engine](mission-002/TALENT_RESEARCH.md) sisältää oman engine-lukon, pistekohtaiset talent- ja swap-arvot, synergiat, APL- ja encounter-vertailut sekä 51 pisteen build-haun.
