# FCCSESSION1 and the addon journal

From a synchronized session, select **Show addon import** and copy the packet. In WoW use /fcc session import. The packet contains an ASCII header and rolling checksum, session ID, server revision, realm-qualified character key, playtime, objective, research version, notes, database generation and up to 12 task rows. Text fields are lower-case hex encoded UTF-8. Task rows hold a stable ID, category code, pending/done/deferred state, optional item ID, label and note.

The addon validates the envelope, bounds, unique task IDs and exact character identity before changing the active plan. It stores the local import time. Re-importing the same revision keeps local edits. Older revisions and revisions that disagree with unsynchronized task changes are rejected. After restoring an older database, preserve pending progress and create a new session ID.

Changes returned in FCCDB.sessionProgress have an event ID, character, session, generation, prior state, new state and timestamp. The Bridge applies a task change only when the character, generation, known label and prior state still match. Duplicate events are harmless. Conflicts stay reviewable on Next Session. A newer confirming import can clear acknowledged addon events for that session.

The /fcc note command writes a bounded private note to FCCDB.quickNotes, with character, timestamp and optional active-session ID. The Bridge collects it after logout or reload and the app labels it as manual. FCCPLAN1 personal marks and the legacy Advisor package remain supported.
