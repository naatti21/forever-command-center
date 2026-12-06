# Arkkitehtuuri

WoW kerää havainnot → SavedVariables → Python Bridge → paikallinen selain. App lukee lukittuja tutkimustiedostoja ja pitää pelaajan suunnitelman erillään selaimen tallennustilassa. App muodostaa tekstipaketin → pelaaja kopioi paketin → Lua Advisor validoi ja näyttää sen. Ulkoiset agentit vaihtavat JSON-tiedostoja käyttäjän kautta. Engine ja raakadata elävät tutkimushaarassa.

Alt-dashboard, turvallinen SavedVariables-parseri, loopback-palvelin, Windows-käynnistin sekä olemassa olevat testit säilyvät. Snapshotin skeema 2 saa valinnaisia kenttiä. Samannimisten hahmojen erottaminen vaatii todennetun realmin. Vanhojen rivien realmin arvo on tuntematon.

## Anywhere 0.4

The stdlib Python Bridge stays bound to localhost. Its background watcher loads stable SavedVariables files even when every browser is closed. SQLite WAL stores observations, imported legacy history, plan entities, addon journal events and research references. Game observations come from the validated file and are disjoint from browser-written goals. The user-facing roster uses the latest observed values and explicitly labels cached or stale observations.

Desktop and mobile share the existing navy and gold shell. The service worker caches versioned research and application assets. IndexedDB stores the latest normalized snapshot, authoritative plan copies and durable drafts. Device UI preferences keep their existing local browser storage. The server enforces revision comparisons and idempotent writes and can reset the synchronization generation after a restore.

Optional private HTTPS uses Tailscale Serve on the same Bridge process. The addon operates offline. A player pastes an FCCSESSION1 packet and WoW writes bounded task progress and manual notes to SavedVariables on logout or reload. The Bridge journals and validates them. Mission 007 remains an independent research candidate and prior research remains active.

The Anywhere builder hashes the application assets and independent research files to stamp the service worker cache key. Re-run tools/build_anywhere.py when updating either pack or application assets. A worker only activates after its complete version has been cached.
