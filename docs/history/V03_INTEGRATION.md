# Integration, persistence and rollback

## Sources and scopes

Live observations enter via the existing literal SavedVariables parser and loopback bridge. Source-file read time, character observation time and field-level last-known timestamps have different meanings. History is collected by an open v0.3 browser and stored at the current origin. A rolling 24 observations per character and 200 observations per browser omit repeated or older observations. Its export is separate from the existing personal goals backup. The AddOn still uses per-character SavedVariables for targets, readiness, scale and location.

Equipment links retain the original value alongside interpreted item, enchant and suffix identifiers. Those identifiers describe an observation. Verify the Forever layout against real links before resolving variants. Talent configuration IDs identify an observed API configuration. They do not prove active spec or unspent points. Race and level come from the snapshot wherever available. The account plan distinguishes player-reported choices from observed professions.

## Deployment

The bundled AddOn and Research Pack are independent WoW folders. Build locally with `python tools/build_research_pack.py --zip`. Check with `python tools/build_research_pack.py --check`. The manifest records the generated Lua checksum and source research commit. Restore a previously verified pair of addon directories while WoW is closed to roll back. The previous pack artifacts remain versioned in the repository. Preserve SavedVariables and keep a browser goals backup before changing ports or profiles.

Agent Exchange is user-initiated. The preview excludes gold, paths and internal browser preferences. FCC1 and FCCPLAN1 retain compatibility with the earlier addon. FCC1 is scoped to the character and matching build, accepts at most three recommendations and expires after 24 hours. FCCPLAN1 is an item-mark package applied to the active character on user confirmation. Personal Plan JSON checks the selected character before applying marks. Imports use bounded schemas and do not execute content.

## Future adapters

No verified local installation or supported data interface was available for Polestar, Syndicator, Auctionator, DBM or DaylightUI during this mission. Their compatibility remains open. Test adapter permissions and schemas from a targeted fixture before introducing any dependency. Native game item icons and tooltips continue to work in the addon when the supported item APIs resolve them. The desktop uses local text metadata and rarity colors. The external icon CDN could not be fetched in this environment, and localhost privacy rules were kept unchanged.
