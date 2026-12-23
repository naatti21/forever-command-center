"""Build simulation base profiles for every class from a WoWSims Forever checkout.

    python tools/build_sim_profiles.py --wowsims ../forever [--wowsimcli path] [--check]

Each WoWSims spec test suite (sim/<class>/..._test.go) holds a full, tested setup: race,
gear set, talents, rotation, buffs and consumables. This script adds a temporary hook to the
checkout, runs each suite once with the hook (which writes the suite's default RaidSimRequest
as JSON and exits before any test runs), restores the checkout and writes
local_bridge/simulation/profiles/<preset>.json. Cat and Bear keep FCC's research profiles.

DERIVED presets reuse one of those exported requests (race, buffs, encounter) with another WoWSims
preset's talents, gear and rotation from ui/specs, for builds upstream ships without a test suite.

Healer suites build their raid-healing request in the package's own raidHealingRequest helper
(nine raid members to heal), so for them a temporary test in that package writes the request.

Needs Go and the generated protos in the checkout (`make sim/core/proto/api.pb.go`).
With --wowsimcli every profile is also simmed once to prove the engine accepts it.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from local_bridge.classes import PRESETS  # noqa: E402

PROFILES = ROOT / "local_bridge" / "simulation" / "profiles"
SOURCES = PROFILES / "SOURCES.json"
FCC_OWN = {"cat", "bear"}
# Upstream dropped the SM/Ruin suite; the committed profile still runs on the current engine.
FROZEN = {"warlock-affliction"}

# preset -> (Go package under sim/, test function, export file the hook writes)
SUITES = {
    "balance": ("druid/balance", "TestBalance", "Druid__Standard__default__default.json"),
    "hunter": ("hunter", "TestHunter", "Hunter__Default__prebis_weave__default.json"),
    "hunter-turret": ("hunter", "TestHunterPets", "Hunter__Bat__prebis_weave__turret.json"),
    "mage-arcane": ("mage", "TestArcane", "Mage__Default__preraid__arcane.json"),
    "mage-fire": ("mage", "TestFire", "Mage__Default__preraid__deepFire.json"),
    "mage-frost": ("mage", "TestFrost", "Mage__Default__preraid__frost.json"),
    "mage-ffb": ("mage", "TestFFB", "Mage__Default__preraid__ffb.json"),
    "protection-paladin": ("paladin/protection", "TestProtection", "Paladin__Protection__default__default.json"),
    "retribution": ("paladin/retribution", "TestRetribution", "Paladin__Default__default__default.json"),
    "retribution-shock": ("paladin/retribution", "TestRetribution", "Paladin__HolyShock__holy_shock__holy_shock.json"),
    "shadow": ("priest", "TestShadowPriest", "Priest__Shadow__default__default.json"),
    "rogue": ("rogue", "TestRogue", "Rogue__Rogue__muti__default.json"),
    "elemental": ("shaman/elemental", "TestElemental", "Shaman__Standard__default__default.json"),
    "enhancement": ("shaman/enhancement", "TestEnhancement", "Shaman__Windfury__default__default.json"),
    "warlock-wrack": ("warlock", "TestAfflictionWrack", "Warlock__Wrack__aff_wrack__aff_wrack.json"),
    "warlock-destruction": ("warlock", "TestDestruction", "Warlock__Destruction__destro__destro.json"),
    "warlock-demo-fire": ("warlock", "TestDemonologyFireBrand", "Warlock__Fire_Brand__demo_fire_brand__demo_fire_brand.json"),
    "warlock-demo-shadow": ("warlock", "TestDemonologyShadowBrand", "Warlock__Shadow_Brand__demo_shadow_brand__demo_shadow_brand.json"),
    "dps-warrior": ("warrior/dps", "TestDpsWarrior", "Warrior__Fury__p1_fury__fury.json"),
    "protection-warrior": ("warrior/protection", "TestProtectionWarrior", "Warrior__Protection__prebis_balanced__default.json"),
}

# Healer presets: preset -> (Go package under sim/, build file, talents variable). The package's test file
# defines raidHealingRequest(build, talents), as sim/priest/healer and sim/paladin/holy do.
HEALER_SUITES = {
    "holy-paladin": ("paladin/holy", "holy_testing", "StandardTalents"),
    "priest-holy": ("priest/healer", "holy_testing", "HolyTalents"),
    "priest-disc": ("priest/healer", "disc_testing", "DiscTalents"),
}

# preset -> (exported preset to start from, what replaces its player's settings). Paths are under ui/specs.
# "siml" is a whole upstream build (talents, gear, rotation, consumables); "vars" sets rotation variables.
DERIVED = {
    # The suite's own P1 set is unenchanted and behind the pre-raid set every other build here uses.
    "dps-warrior": ("dps-warrior", {"gear": "warrior/dps/gear_sets/prebis_fury.gear.json"}),
    "hunter-mm": ("hunter-turret", {"siml": "hunter/dps/builds/mm.siml"}),
    "hunter-sv": ("hunter-turret", {"siml": "hunter/dps/builds/sv.siml"}),
    "rogue-assassination": ("rogue", {"talents": "00530311231251031-32030302020103-001",
                                      "gear": "rogue/dps/gear_sets/muti/muti_preraid.gear.json",
                                      "vars": {"Use Slice and Dice": "true"}}),
    "rogue-combat": ("rogue", {"talents": "00530320201-3200132202012321551",
                               "gear": "rogue/dps/gear_sets/sinister/sinister_preraid.gear.json",
                               "vars": {"Use Slice and Dice": "true"}}),
    "rogue-subtlety": ("rogue", {"talents": "005320012-320002-025210231321101151",
                                 "gear": "rogue/dps/gear_sets/hemo/hemo_preraid.gear.json",
                                 "vars": {"Use Slice and Dice": "false"}}),
    "warrior-arms": ("dps-warrior", {"talents": "30303213132215201-05050005012-1",
                                     "gear": "warrior/dps/gear_sets/prebis_arms.gear.json",
                                     "apl": "warrior/dps/apls/arms.apl.json"}),
    "warrior-fury-2h": ("dps-warrior", {"talents": "30303213032-050500350122110231",
                                        "gear": "warrior/dps/gear_sets/prebis_fury_2h.gear.json",
                                        "apl": "warrior/dps/apls/fury_2h.apl.json"}),
    # Upstream has the rotation and talents but no gear set: FCC's own pre-raid pick stands in, in the raid-healing
    # setup of the Holy Priest.
    "restoration-shaman": ("priest-holy", {"talents": "--5533523315513151", "apl": "shaman/restoration/rotations/chain_heal.apl.json",
                                           "player": "restoration-shaman-player.json"}),
}

HEALER_HOOK = '''package {name}

import (
	"os"
	"path/filepath"
	"testing"

	"google.golang.org/protobuf/encoding/protojson"
)

// Temporary test written by FCC tools/build_sim_profiles.py; removed again when it finishes.
func TestFCCExportHealing(t *testing.T) {{
	for preset, request := range map[string]func() []byte{{
{rows}
	}} {{
		if err := os.WriteFile(filepath.Join(os.Getenv("FCC_EXPORT_DIR"), "healer__"+preset+".json"), request(), 0o644); err != nil {{
			t.Fatal(err)
		}}
	}}
}}
'''
HEALER_ROW = '''		"{preset}": func() []byte {{
			out, err := protojson.MarshalOptions{{Indent: " "}}.Marshal(raidHealingRequest("{build}", {talents}))
			if err != nil {{
				panic(err)
			}}
			return out
		}},'''

HOOK = '''package core

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"

	"github.com/wowsims/forever/sim/core/proto"
	"google.golang.org/protobuf/encoding/protojson"
)

// Temporary hook written by FCC tools/build_sim_profiles.py; removed again when it finishes.
func init() {
	fccExportHook = func(configs []CharacterSuiteConfig) {
		dir := os.Getenv("FCC_EXPORT_DIR")
		if dir == "" {
			return
		}
		clean := func(s string) string {
			return strings.Map(func(r rune) rune {
				if r == ' ' || r == '/' {
					return '_'
				}
				return r
			}, s)
		}
		for _, config := range configs {
			_, raid := config.defaultPlayerAndRaid()
			encounter := config.Encounter.Encounter
			if encounter == nil {
				encounter = MakeSingleTargetEncounter(0)
			}
			request := &proto.RaidSimRequest{Raid: raid, Encounter: encounter,
				SimOptions: &proto.SimOptions{Iterations: 1000, RandomSeed: 101}}
			out, err := protojson.MarshalOptions{Indent: " "}.Marshal(request)
			if err != nil {
				panic(err)
			}
			name := fmt.Sprintf("%s__%s__%s__%s.json", strings.TrimPrefix(config.Class.String(), "Class"),
				clean(config.SpecOptions.Label), clean(config.GearSet.Label), clean(config.Rotation.Label))
			if err := os.WriteFile(filepath.Join(dir, name), out, 0o644); err != nil {
				panic(err)
			}
		}
		os.Exit(0)
	}
}
'''
HOOK_VAR = "\n// FCC export hook (temporary).\nvar fccExportHook func([]CharacterSuiteConfig)\n"
GENERATOR = "func FullCharacterTestSuiteGenerator(configs []CharacterSuiteConfig) []TestGenerator {\n"


def export(wowsims: Path, out: Path) -> None:
    generators = wowsims / "sim" / "core" / "test_generators.go"
    hook = wowsims / "sim" / "core" / "zz_fcc_export_test_hook.go"
    original = generators.read_text(encoding="utf-8")
    if GENERATOR not in original:
        raise SystemExit("FullCharacterTestSuiteGenerator changed upstream; update this script")
    patched = original.replace(GENERATOR, GENERATOR + "\tif fccExportHook != nil {\n\t\tfccExportHook(configs)\n\t}\n", 1)
    try:
        generators.write_text(patched + HOOK_VAR, encoding="utf-8")
        hook.write_text(HOOK, encoding="utf-8")
        env = dict(os.environ, FCC_EXPORT_DIR=str(out), GOTOOLCHAIN=os.environ.get("GOTOOLCHAIN", "auto"))
        for package, test, _ in sorted(set(SUITES.values())):
            subprocess.run(["go", "test", "-tags", "with_db", f"./sim/{package}", "-run", f"^{test}$", "-count=1"],
                           cwd=wowsims, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False)
    finally:
        generators.write_text(original, encoding="utf-8")
        hook.unlink(missing_ok=True)
    export_healers(wowsims, out)


def export_healers(wowsims: Path, out: Path) -> None:
    env = dict(os.environ, FCC_EXPORT_DIR=str(out), GOTOOLCHAIN=os.environ.get("GOTOOLCHAIN", "auto"))
    packages: dict[str, list[str]] = {}
    for preset, (package, build, talents) in HEALER_SUITES.items():
        packages.setdefault(package, []).append(HEALER_ROW.format(preset=preset, build=build, talents=talents))
    for package, rows in sorted(packages.items()):
        hook = wowsims / "sim" / package / "zz_fcc_export_healing_test.go"
        try:
            hook.write_text(HEALER_HOOK.format(name=package.rsplit("/", 1)[-1], rows="\n".join(rows)), encoding="utf-8")
            subprocess.run(["go", "test", "-tags", "with_db", f"./sim/{package}", "-run", "^TestFCCExportHealing$", "-count=1"],
                           cwd=wowsims, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False)
        finally:
            hook.unlink(missing_ok=True)


def derive(preset: str, request: dict, wowsims: Path, cli: str | None) -> dict:
    """The base request with another upstream preset's player settings."""
    change, specs = DERIVED[preset][1], wowsims / "ui" / "specs"
    request = json.loads(json.dumps(request))
    player = request["raid"]["parties"][0]["players"][0]

    def read(name):
        return json.loads((specs / name).read_text(encoding="utf-8"))
    if "player" in change:
        own = json.loads((Path(__file__).resolve().parent / "sim_presets" / change["player"]).read_text(encoding="utf-8"))
        keep = {k: player[k] for k in ("buffs", "reactionTimeMs", "reactionTimeMaxMs", "distanceFromTarget", "healingModel") if k in player}
        player.clear()
        player.update({**own, **keep})
    if "siml" in change:
        if not cli:
            raise SystemExit(f"{preset}: pass --wowsimcli, it reads {change['siml']}")
        parsed = json.loads(subprocess.run([cli, "siml", "parse", "-json", str(specs / change["siml"])], check=True,
                                           capture_output=True, text=True, encoding="utf-8").stdout)["player"]
        parsed.pop("class", None)
        player.update(parsed)
    if "talents" in change:
        player["talentsString"] = change["talents"]
    if "gear" in change:
        player["equipment"] = read(change["gear"])
    if "apl" in change:
        player["rotation"] = read(change["apl"])
    variables = {v["name"]: v for v in player["rotation"].get("valueVariables", [])}
    for name, value in change.get("vars", {}).items():
        variables[name]["value"] = {"const": {"val": value}}  # KeyError: the rotation changed upstream
    return request


def profile(raw: dict) -> dict:
    request = {"encounter": raw["encounter"], "raid": raw["raid"], "simOptions": raw.get("simOptions", {})}
    request["simOptions"] = {"iterations": 1000, "randomSeed": "101"}
    return request


def sim_once(cli: str, request: dict) -> float:
    with tempfile.TemporaryDirectory() as tmp:
        inp, outp = Path(tmp) / "in.json", Path(tmp) / "out.json"
        inp.write_text(json.dumps(dict(request, simOptions={"iterations": 200, "randomSeed": "1"})), encoding="utf-8")
        subprocess.run([cli, "sim", "--infile", str(inp), "--outfile", str(outp)], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=300)
        result = json.loads(outp.read_text(encoding="utf-8"))
    if result.get("error"):
        raise RuntimeError(result["error"])
    player = result["raidMetrics"]["parties"][0]["players"][0]
    return max(player["dps"]["avg"], (player.get("hps") or {}).get("avg", 0.0))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--wowsims", type=Path, required=True, help="WoWSims Forever checkout")
    parser.add_argument("--wowsimcli", help="sim each profile once with this wowsimcli")
    parser.add_argument("--check", action="store_true", help="fail if a committed profile differs")
    args = parser.parse_args()
    missing = set(PRESETS) - FCC_OWN - set(SUITES) - set(HEALER_SUITES) - set(DERIVED) - FROZEN
    if missing:
        raise SystemExit(f"No WoWSims suite mapped for: {', '.join(sorted(missing))}")
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=args.wowsims, capture_output=True,
                            text=True).stdout.strip() or "unknown"
    with tempfile.TemporaryDirectory() as tmp:
        export(args.wowsims.resolve(), Path(tmp))
        changed, sources = [], {"wowsims": commit, "presets": {}}
        suites = {**{k: (p, t, n) for k, (p, t, n) in SUITES.items()},
                  **{k: (p, f"raidHealingRequest({b})", f"healer__{k}.json") for k, (p, b, _) in HEALER_SUITES.items()}}
        exported = {}

        def save(preset, request, source):
            sources["presets"][preset] = source
            if args.wowsimcli:
                print(f"{preset:22} {sim_once(args.wowsimcli, request):8.1f} DPS/HPS", flush=True)
            text = json.dumps(request, indent=1, ensure_ascii=False) + "\n"
            target = PROFILES / f"{preset}.json"
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                changed.append(preset)
                if not args.check:
                    target.write_text(text, encoding="utf-8")
        for preset, (package, test, name) in suites.items():
            path = Path(tmp) / name
            if not path.exists():
                raise SystemExit(f"{preset}: {package} {test} wrote no {name}")
            request = profile(json.loads(path.read_text(encoding="utf-8")))
            exported[preset] = request
            if preset not in DERIVED:
                save(preset, request, f"sim/{package} {test}")
        for preset, (base, change) in DERIVED.items():
            save(preset, derive(preset, exported[base], args.wowsims.resolve(), args.wowsimcli),
                 f"{base} with ui/specs " + (change.get("siml") or change.get("gear") or change["apl"]))
        for preset in sorted(FROZEN):
            sources["presets"][preset] = "kept from wowsims 037681a; the suite is gone upstream"
    if args.check:
        if changed:
            print("Profiles differ from WoWSims " + commit + ": " + ", ".join(changed))
            return 1
        return 0
    SOURCES.write_text(json.dumps(sources, indent=1) + "\n", encoding="utf-8")
    print(f"{len(changed)} profile(s) updated from WoWSims {commit}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
