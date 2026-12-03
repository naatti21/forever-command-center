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
