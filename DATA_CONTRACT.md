# Data Contract v1

| Tyyppi | Toteutus |
|---|---|
| CharacterSnapshot | Bridge JSON, schemaVersion 2, nimi ja valinnainen realm/build, capturedAt Unix-sekunteina |
| EquipmentSnapshot | Snapshotin equipment, pelin slot ID, itemID, item link varianttien säilyttämiseksi |
| TalentSnapshot | Snapshotin talents, null kun API-havaintoa ei ole |
| ResearchManifest | research/manifest.json, tutkimuscommit, engineCommit ja SHA-256 |
| SimulationProfile | Alkuperäinen labin profiili ja ajotunniste |
| AdvisorRecommendation | Appin kontekstuaalinen suunnitelma ja FCC1-siirtokuori |
| ProgressionPlan | Selaimen versionoitu omistus-, tavoite-, hinta- ja asetustallennus |
| PatchStatus | Engine-lockin build, tutkimusversio ja snapshotin build |
| AgentExchangePackage | Versionoitu JSON-vienti ja erillinen analyysin tuonti |

Tuntematon kenttä on null tai puuttuva. Snapshotin identity säilyttää Foreverin etu- ja sukunimen. Player snapshot ja simulaatioprofiili ovat eri lähteitä.

FCC1 on ASCII-kuori `FCC1:checksum:body`. Body sisältää puolipiste-eroteltuina UTF-8-hex-muotoisen Bridge ID:n, buildin, tutkimusversion M005, Unix-ajan ja 1–3 riviä. Rivi on item ID (0 talentille), item/equip/talent, otsikon hex ja perustelun hex pilkuilla eroteltuina. Tarkistussumma alkaa arvosta 1 ja toistaa seuraavan kaavan body-tavuille `(sum * 33 + byte) % 65521`. Se havaitsee vahingossa vioittuneen kopion. Lua hyväksyy vain nykyisen hahmon ja buildin ja enintään vuorokauden vanhan paketin.

Agentin analyysin tuonti käyttää kenttiä `schemaVersion: 1`, `kind: "AgentAnalysis"`, `characterId` ja `analysis` (enintään 5 000 merkkiä). Se tallentuu estimate-arviona. SimulationRequest kuvaa puuttuvat syötteet ennen WoWSims-ajon muodostamista. Patch Guardianin lähtöaineisto on ResearchManifest, engine lock ja versioitu PatchStatus, jonka build-ero käynnistää arvioinnin. Kaikki siirto tapahtuu käyttäjän toimesta.
