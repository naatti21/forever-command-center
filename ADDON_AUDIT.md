# FCC addon audit

The v0.3 addon already has schema-2 account snapshots and schema-1 per-character settings, realm-qualified two-part identity, cautious talent reads, indexed Research Pack data, reusable window rows, a minimap button and optional item details. Anywhere reuses these and adds a small session module in the same addon.

| Area | Finding and change |
| --- | --- |
| Snapshot and field freshness | Reused Forever API guards and previous-observation semantics. The Bridge journals normalized facts. An unavailable or restricted field stays unknown. |
| Tooltip paths | Use the existing supported item post-call when present. Added compact/full detail, profession text and duplicate guards. Native links carry variant and enchant information. Research lines stay at item-ID context when the variant cannot be matched. |
| Dungeons | Manual indexed browsing stays available. A known matching party instance can open its briefing within FCC when the client reports its exact name. |
| Plans and combat | User-initiated operations only. The session editor defers edits during combat and the optional tracker can hide. |
| Session persistence | The active plan belongs to a per-character record. A bounded account-wide journal provides the Bridge a read-only return channel. |
| Research | Mission 007 is marked as a candidate in a separate pack overlay. The Patch view preserves uncertainty and previous advice. |

Actual Windows addon installation, the installed addon list, Auction House and merchant/quest/loot surfaces, live tooltip collisions, combat taint and UI scaling require device checks. No compatibility claim is made for DaylightUI, Polestar, Syndicator, Auctionator or talent and rotation helpers.
