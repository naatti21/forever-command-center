#!/usr/bin/env python3
"""Aja lukittu WoWSims Forever CLI ja tallenna Phase 1 -vertailu."""
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / ".engine"


def load(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write(path, data):
    serialized = json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as file:
        file.write(serialized)
    Path(file.name).replace(path)


def only_player(raid):
    players = [player for party in raid["parties"] for player in party["players"]]
    if len(players) != 1:
        raise ValueError("Odotettiin yhtä pelaajaa")
    return players[0]


def validate(result, iterations):
    if result["error"] is not None:
        raise ValueError(f"RaidSimResult.error = {result['error']['message']}")
    if result["iterationsDone"] != iterations:
        raise ValueError("Vajaa simulaatioajo")
    unit = only_player(result["raidMetrics"])
    dist = unit["dps"]
    avg, sd = dist["avg"], dist["stdev"]
    values = dist["allValues"]
    if not (math.isfinite(avg) and avg > 0 and math.isfinite(sd) and sd >= 0):
        raise ValueError("Virheellinen DPS-jakauma")
    if len(values) != iterations or not all(math.isfinite(x) and x >= 0 for x in values):
        raise ValueError("DPS-otos puuttuu tai sisältää virheen")
    if not math.isclose(math.fsum(values) / iterations, avg, rel_tol=1e-10):
        raise ValueError("DPS-otos ja keskiarvo poikkeavat toisistaan")
    return unit


def run(cli, request_path, out, lock, kind="local"):
    request = load(request_path)
    player = only_player(request["raid"])
    options = request["simOptions"]
    iterations = options["iterations"]
    if iterations < 1000 or not int(options["randomSeed"]) or not options["saveAllValues"]:
        raise ValueError("Ajo vaatii vähintään 1000 iteraatiota, kiinteän seedin ja DPS-otoksen")
    out.mkdir(parents=True, exist_ok=False)
    snapshot = out / "request.json"
    snapshot.write_bytes(request_path.read_bytes())
    raw = out / "result.json"
    cmd = [str(cli), "sim", "--infile", str(snapshot), "--outfile", str(raw)]
    with (out / "stdout.txt").open("w") as stdout, (out / "stderr.txt").open("w") as stderr:
        subprocess.run(cmd, stdout=stdout, stderr=stderr, check=True, timeout=600,
                       env={**os.environ, "GOMAXPROCS": "3"})
    result = load(raw)
    unit = validate(result, iterations)
    resources = {}
    for entry in unit["resources"]:
        totals = resources.setdefault(entry["type"], {"gained": 0.0, "wasted": 0.0, "spent": 0.0})
        if entry["gain"] > 0:
            totals["gained"] += entry["actualGain"] / iterations
            totals["wasted"] += (entry["gain"] - entry["actualGain"]) / iterations
        else:
            totals["spent"] -= entry["actualGain"] / iterations
    dps = unit["dps"]
    row = {
        "schema_version": 1, "run_id": out.name, "binary_kind": kind,
        "engine_commit": lock["engine_commit"], "engine_release": lock["release"],
        "game_patch": lock["game_patch"], "game_build": lock["game_build"],
        "binary_sha256": sha(cli), "request_sha256": sha(snapshot), "result_sha256": sha(raw),
        "iterations": iterations, "seed": options["randomSeed"], "dps": dps["avg"],
        "dps_stdev": dps["stdev"], "dps_ci95_halfwidth": 1.96 * dps["stdev"] / math.sqrt(iterations),
        "tps": unit["threat"]["avg"], "dtps": unit["dtps"]["avg"],
        "tmi": unit["tmi"]["avg"], "chance_of_death": unit["chanceOfDeath"],
    }
    write(out / "summary.json", {**row, "request": request,
                                 "resources_per_iteration": resources})
    with (out / "summary.csv").open("w", newline="") as file:
        csv_row = {**row, "race": player["race"], "talents": player["talentsString"],
                   "gear_json": json.dumps(player["equipment"]),
                   "rotation_json": json.dumps(player["rotation"]),
                   "buffs_debuffs_json": json.dumps({**{k: v for k, v in request["raid"].items() if k != "parties"},
                                                    "party": request["raid"]["parties"][0].get("buffs", {}),
                                                    "player": player.get("buffs", {})}),
                   "encounter_json": json.dumps(request["encounter"]),
                   "resources_json": json.dumps(resources)}
        writer = csv.DictWriter(file, fieldnames=csv_row)
        writer.writeheader()
        writer.writerow(csv_row)
    return result, row


def verify_binary(cli, lock, published=False):
    if published and sha(cli) != lock["reference_binary_sha256"]:
        raise ValueError("Julkaisubinaarin SHA-256 poikkeaa lukosta")
    go = ENGINE / "go/bin/go"
    info = subprocess.check_output([go, "version", "-m", cli], text=True)
    if f"\tvcs.revision={lock['engine_commit']}\n" not in info:
        raise ValueError("CLI-binäärin commit poikkeaa lukosta")
    if "\tvcs.modified=true\n" in info:
        raise ValueError("CLI-binääri sisältää paikallisia upstream-muutoksia")
    version = subprocess.check_output([cli, "version"], text=True).strip()
    if version != lock["release"]:
        raise ValueError("CLI-binäärin julkaisuversio poikkeaa lukosta")


def compare(reference, candidate):
    left = only_player(reference["raidMetrics"])
    right = only_player(candidate["raidMetrics"])
    for key in ("avg", "stdev", "min", "max"):
        if not math.isclose(left["dps"][key], right["dps"][key], rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(f"DPS-jakauman {key} poikkeaa referenssistä")
    a, b = left["dps"]["allValues"], right["dps"]["allValues"]
    maximum = max(abs(x - y) for x, y in zip(a, b, strict=True))
    if maximum > 1e-8 or left["dps"]["hist"] != right["dps"]["hist"]:
        raise ValueError("DPS-otos poikkeaa referenssistä")
    for group in ("resources", "actions"):
        by_id = lambda value: json.dumps(value["id"], sort_keys=True) + value.get("type", "")
        xs, ys = (sorted(unit[group], key=by_id) for unit in (left, right))
        for x, y in zip(xs, ys, strict=True):
            compare_metrics(x, y)
    return maximum


def compare_metrics(left, right):
    if isinstance(left, dict) and isinstance(right, dict) and left.keys() == right.keys():
        for key in left:
            compare_metrics(left[key], right[key])
    elif isinstance(left, list) and isinstance(right, list):
        for x, y in zip(left, right, strict=True):
            compare_metrics(x, y)
    elif type(left) is float and type(right) is float:
        if not math.isclose(left, right, rel_tol=1e-10, abs_tol=1e-8):
            raise ValueError(f"Mittari poikkeaa referenssistä ({left}, {right})")
    elif left != right:
        raise ValueError(f"Mittari poikkeaa referenssistä ({left}, {right})")


def gate(output, lock, cli):
    reference_cli = ENGINE / "release/wowsimcli"
    verify_binary(reference_cli, lock, published=True)
    request = ROOT / "profiles/reference-cat.json"
    published, reference_row = run(reference_cli, request, output / "published", lock, "published")
    first, first_row = run(cli, request, output / "local-1", lock)
    second, second_row = run(cli, request, output / "local-2", lock)
    deltas = {"published_to_local": compare(published, first), "local_repeat": compare(first, second)}
    unit = only_player(first["raidMetrics"])
    casts = {entry["id"].get("spellId"): sum(t["casts"] for t in entry["targets"])
             for entry in unit["actions"] if "spellId" in entry["id"]}
    for spell in (9830, 9904, 9896, 1259799):
        if not casts.get(spell):
            raise ValueError(f"Referenssin odotettu spell {spell} puuttuu")
    for resource in ("ResourceTypeEnergy", "ResourceTypeComboPoints"):
        if not any(r["type"] == resource and r["actualGain"] > 0 for r in unit["resources"]):
            raise ValueError(f"Referenssin {resource} puuttuu")
    write(output / "comparison.json", {"status": "PASS", "max_sample_delta": deltas,
                                       "runs": [reference_row, first_row, second_row]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("gate", "run"))
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--request", type=Path)
    args = parser.parse_args()
    lock = load(ROOT / "ENGINE_LOCK.json")
    cli = ENGINE / "bin/wowsimcli"
    verify_binary(cli, lock)
    if args.mode == "gate":
        output = args.out.resolve()
        output.mkdir(parents=True, exist_ok=False)
        try:
            gate(output, lock, cli)
        except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
            write(output / "comparison.json", {"status": "FAIL", "error": str(error)})
            raise
    else:
        if args.request is None:
            parser.error("--request vaaditaan run-ajoon")
        run(cli, args.request.resolve(), args.out.resolve(), lock)


if __name__ == "__main__":
    main()
