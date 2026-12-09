"use strict";

// FLB v1.14.0 reads mixed units from Pawn fields before normalizing to AP.
function flbCatPawn(weights) {
    const mapping = [
        ["Agility","agility",1], ["Strength","strength",1], ["Ap","attack-power",1],
        ["CritRating","crit",14], ["HitRating","hit",10], ["ExpertiseRating","expertise",1],
        ["HasteRating","haste",1], ["MeleeDps","weapon-dps",1],
    ];
    const entries = mapping.map(([field, source, scale]) => {
        const weight = weights?.[source];
        if (!Number.isFinite(weight) || weight <= 0) throw new Error("FCC Cat research weights are incomplete.");
        return `${field}=${(weight * scale).toFixed(8)}`;
    });
    return `( Pawn: v1: "FCC Cat60 FLB": ${entries.join(", ")} )`;
}

if (typeof module !== "undefined") module.exports = {flbCatPawn};
