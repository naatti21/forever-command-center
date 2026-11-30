# v0.1.1 client smoke test

1. Download dev/addon-v0.1 branch as ZIP. Copy only addon/ForeverCommandCenter folder into World of Warcraft/_forever_/Interface/AddOns/ (TOC directly inside that folder).
2. Enable the addon on character select and log in. Run `/fcc` and `/fcc debug`. Check the displayed full name, level, professions and ranks against the game UI. Record the version, build, interface, identity API statuses and snapshot status. The debug status lines should be available even if a capture fails.
3. Run `/reload` and inspect `World of Warcraft/_forever_/WTF/Account/<ACCOUNT>/SavedVariables/ForeverCommandCenter.lua` locally. Check schema version 2, a record with both name components, XP, race/class, timestamp, gold (copper), rested XP and professions. A missing rested XP value represents an unknown amount.
4. Log out normally and log in on a second existing character. Run `/fcc` and `/reload`. Verify two distinct active records in `FCCDB.characters` and confirm that both still exist after another login. The Lua suite also exercises two characters that share a first name.
5. Report errors and mismatches with account and character identifiers redacted. Keep actual SavedVariables local.

The synthetic suite runs with `lua5.1 tests/addon_spec.lua`.

## Windows client results, 2026-11-30

- Forever 1.60.1, build 71139, interface 16001. FCC 0.1.1 loaded and both slash commands worked. Debug reported `UnitNameUnmodified=ok` and confirmed an in-memory capture after `/reload`.
- A read-only probe observed two public, nonempty strings from `UnitName("player")`, an empty string from `GetRealmName()` and a public, nonempty string from `UnitGUID("player")`. The empty realm was sufficient to reject the old snapshot.
- `/reload` and normal logout flushed a schema 2 snapshot. On the second character, `/fcc` reported two characters. A second `/reload` wrote two distinct rows to the account-wide SavedVariables file, each with a key and display name matching its own name components. The first row matched the previous on-disk copy field for field.
- The checked client logs and error directory contained no FCC errors. A live restricted-identity state, renames, name reuse and profession rank changes remain untested.

## Forever 1.60.1, build 71139 sources

The Forever UI mirror identifies this build and uses the internal game-type token
`camelot` on the Legacy System TOC. FCC uses that same filter. The installed
client can report its interface in the fourth GetBuildInfo return.
[Forever UI revision](https://github.com/Gethe/wow-ui-source/commit/d9c22e32cb240afb82bb2ecefbb78ef935333f59) · [Legacy System TOC](https://github.com/Gethe/wow-ui-source/blob/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_LegacySystem/Blizzard_LegacySystem.toc)

Blizzard's Forever UI compares both `UnitNameUnmodified("player")` results
when identifying the player. It also handles a joined result from `UnitName`.
The complete name is unique within a region. FCC prefers the unmodified tuple
and uses the public `UnitName` result when the unmodified call is missing,
fails or is incomplete. Restricted values prevent capture. Schema 1 rows
remain available in `FCCDB.legacyCharacters` when present.
[Blizzard's Forever name announcement](https://worldofwarcraft.blizzard.com/en-us/news/24304161) · [Forever NameUtil](https://github.com/Gethe/wow-ui-source/blob/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_FrameXMLUtil/Camelot/NameUtil.lua#L3-L45)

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

The registered event names occur in the mirrored generated documentation.
Their ordering, availability on individual installations, and restrictions during
play require the client smoke test. Compare the snapshot after a level gain,
money change and skill rank change, then reload normally. Check XP, maximum XP,
copper, identity, class/race tokens and timestamp alongside the character UI.
Mocks cover initialization, multiple full names, reload and malformed or
future-schema roots. The client smoke test verifies disk persistence in WoW.
[API documentation](https://github.com/Gethe/wow-ui-source/tree/d9c22e32cb240afb82bb2ecefbb78ef935333f59/Interface/AddOns/Blizzard_APIDocumentationGenerated)
