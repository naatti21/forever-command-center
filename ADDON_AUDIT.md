# FCC addon audit

The addon uses schema-2 account snapshots and schema-1 per-character settings, realm-qualified two-part identity, cautious talent reads, indexed Research Pack data, reusable window rows and optional item details. The current build adds a read-only Legacy view and a compact explanation in Overview.

| Area | Finding and change |
| --- | --- |
| Snapshot and field freshness | Reused Forever API guards and previous-observation semantics. The Bridge journals normalized facts. An unavailable or restricted field stays unknown. |
| Tooltip paths | Use the existing supported item post-call when present. Added compact/full detail, profession text and duplicate guards. Native links carry variant and enchant information. Research lines stay at item-ID context when the variant cannot be matched. |
| Dungeons | Manual indexed browsing stays available. A known matching party instance can open its briefing within FCC when the client reports its exact name. |
| Observations and combat | Legacy and quest reads use native observation APIs. The optional target tracker can hide during combat. |
| Historical data | Legacy session fields in SavedVariables are preserved without being processed by active workflows. |
| Research | Mission 007 is marked as a candidate in a separate pack overlay. The Patch view preserves uncertainty and previous advice. |

Actual Windows addon installation, the installed addon list, Auction House and merchant/quest/loot surfaces, live tooltip collisions, combat taint and UI scaling require device checks. No compatibility claim is made for DaylightUI, Polestar, Syndicator, Auctionator or talent and rotation helpers.
