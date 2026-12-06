-- Static candidate data. Active advice continues to use ResearchData.lua.
if not FCCResearchPackData then return end
FCCResearchPackData.mission007Candidate = {
    status = "candidate",
    version = "mission-007.1",
    gameBuild = "1.60.1.71309",
    findings = {
        "Matched Feralheart raid control lost 489 TPS. Physical DTPS fell by 6.5. [CHANGED]",
        "apl-only reached 1601 TPS and 515 DTPS in the tested raid-mt model. [CHANGED]",
        "joint-screen-constrained reached 1581 TPS and 656 DTPS in the tested heavy-mt model. [CHANGED]",
        "joint-screen-constrained reached 1371 TPS and 0 DTPS in the tested ot-idle model. [CHANGED]",
        "joint-screen-constrained reached 1007 TPS and 60 DTPS in the tested rage-starved model. [CHANGED]",
        "joint-screen-constrained reached 1339 TPS and 472 DTPS in the tested dungeon-pack model. [CHANGED]",
        "Natural Reaction adds avoidance with encounter-dependent rage and threat costs. Compare legal swaps and the separate survival frontier. [CHANGED]",
        "Use separate relic rankings for raid and dungeon and keep raid-material and acquisition-unresolved items out of pre-raid recommendations. [CHANGED]",
        "Finite differences are local to the Feralheart baseline and screened at 1,000 iterations. [PREVIEW_ONLY]",
        "Three Cat references stayed within the predeclared ±0.5% DPS band. Keep a separate Bear build. [STILL_VALID]",
        "Bear gear reduces physical damage in the tested Cat-talents pickup. Live form handoff and external threat require separate verification. [CHANGED]",
        "Grovekeeper Rage 5-piece exists in engine code but the catalog contains four pieces. [BLOCKED]",
    },
}
