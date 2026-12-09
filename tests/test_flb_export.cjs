const assert = require("node:assert/strict");
const {flbCatPawn} = require("../local_bridge/dashboard/flb-export.js");
const source = require("../research/mission-004/export-stat-weights.json");

assert.equal(flbCatPawn(source.dps_per_unit), '( Pawn: v1: "FCC Cat60 FLB": Agility=0.69128899, Strength=0.60035782, Ap=0.25028512, CritRating=7.62599600, HitRating=4.78134077, ExpertiseRating=0.47342114, HasteRating=0.20281116, MeleeDps=2.18558537 )');
assert.throws(()=>flbCatPawn({...source.dps_per_unit, hit:NaN}), /incomplete/);
assert.doesNotMatch(flbCatPawn(source.dps_per_unit), /feral.?skill/i);
console.log("FLB Pawn mixed-unit conversion and unsupported bonus skill omission passed");
