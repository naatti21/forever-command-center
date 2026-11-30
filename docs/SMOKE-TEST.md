# v0.1 client smoke test

1. Download dev/addon-v0.1 branch as ZIP. Copy only addon/ForeverCommandCenter folder into World of Warcraft/_forever_/Interface/AddOns/ (TOC directly inside that folder).
2. Enable addon on character select; log in. Run /console scriptErrors 1 then /fcc and /fcc debug. Check level, professions and ranks against game UI. Verify interface 16001 or report the actual number.
3. Run /reload; inspect World of Warcraft/_forever_/WTF/Account/<ACCOUNT>/SavedVariables/ForeverCommandCenter.lua locally. FCCDB schemaVersion=1. Verify XP, race/class, timestamp, gold (copper), rested and professions. Missing rested XP means unknown, not zero.
4. Log in a second alt; run /fcc then /reload. Both GUID records should persist.
5. Report errors and mismatches (redact GUID, account and character names). Never upload actual SavedVariables to GitHub.
6. Verify no gameplay automation, messages or network behavior. /fcc only prints local chat status.

Mock: lua tests/addon_spec.lua. Mock is not actual client evidence.
