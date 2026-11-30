# v0.1 client smoke test

1. Download dev/addon-v0.1 branch as ZIP. Copy only addon/ForeverCommandCenter folder into World of Warcraft/_forever_/Interface/AddOns/ (TOC directly inside that folder).
2. Enable addon on character select; log in. Run /console scriptErrors 1 then /fcc and /fcc debug. Check level, professions and ranks against game UI. Verify interface 16001 or report the actual number.
3. Run /reload; inspect World of Warcraft/_forever_/WTF/Account/<ACCOUNT>/SavedVariables/ForeverCommandCenter.lua locally. FCCDB schemaVersion=1. Verify XP, race/class, timestamp, gold (copper), rested and professions. Missing rested XP means unknown, not zero.
4. Log in a second alt; run /fcc then /reload. Both GUID records should persist.
5. Report errors and mismatches (redact GUID, account and character names). Never upload actual SavedVariables to GitHub.
6. Verify no gameplay automation, messages or network behavior. /fcc only prints local chat status.

Mock: lua tests/addon_spec.lua. Mock is not actual client evidence.

## Source review for Forever 1.60.1, build 71139

The Forever UI mirror identifies this build and uses the internal game-type token
`camelot` on the Legacy System TOC. FCC uses that same filter. The installed
client must still confirm addon discovery and the fourth GetBuildInfo return
against interface 16001. [Forever UI revision](https://github.com/Gethe/wow-ui-source/commit/d9c22e32cb240afb82bb2ecefbb78ef935333f59) · [Legacy System TOC](https://github.com/Gethe/wow-ui-source/blob/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_LegacySystem/Blizzard_LegacySystem.toc)

The Camelot profession book uses the first two GetProfessions returns for primary
slots. GetProfessionInfo supplies name, rank, maximum rank and skill line in
positions 1, 3, 4 and 7. Two nil slots can also be observed before skill data
arrives. Check an untrained alt and a trained alt immediately after login and
after opening the profession book. Check unlearning, localized names and rank
changes. A failed lookup leaves the current professions unknown and retains the
previous observation separately. [Profession book](https://github.com/Gethe/wow-ui-source/blob/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_ProfessionsBook/Camelot/Blizzard_ProfessionsBook.lua)

GetXPExhaustion returns a nullable number and IsResting returns a boolean.
Compare the raw XP and resting flag while entering and leaving an inn and after
gaining XP. Check a capped character too. Nil, a failed call and a restricted
result all leave the amount unknown. No offline accumulation is inferred.
[Player API](https://github.com/Gethe/wow-ui-source/blob/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_APIDocumentationGenerated/PlayerScriptDocumentation.lua)

All ten registered event names occur in the mirrored generated documentation.
Their ordering, availability on individual installations, and restrictions during
play require the client smoke test. Compare the snapshot after a level gain,
money change and skill rank change, then reload normally. Check XP, maximum XP,
copper, identity, class/race tokens and timestamp alongside the character UI.
Mocks cover initialization, multiple GUIDs and malformed or future-schema roots;
only a client run establishes that WoW actually flushed and reloaded the account
file. Record the build number and results locally with synthetic or redacted
examples. [API documentation](https://github.com/Gethe/wow-ui-source/tree/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_APIDocumentationGenerated)
