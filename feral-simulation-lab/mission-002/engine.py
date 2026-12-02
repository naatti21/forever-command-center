"""Pinned engine, request cache, and paired comparisons."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from functools import lru_cache
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from lab import ENGINE, ROOT, compare, load, only_player, run, sha, validate, verify_binary, write
from study import research_request, bonus

SOURCE = ENGINE / "mission-002"
CLI = ENGINE / "bin/wowsimcli-m002"
LOCK = load(HERE / "ENGINE_LOCK.json")
CACHE = Path(os.environ.get("FCC_TALENT_CACHE", HERE / "runs"))
GEAR = {name: load(ROOT / "gear" / (filename + ".json")) for name, filename in
        (("fresh", "fresh"), ("dungeon", "dungeon"), ("easy", "candidate-easy"),
         ("no-pvp", "candidate-no-pvp"), ("prebis", "optimized"))}
REFERENCE = load(ROOT / "profiles/cat-talents.json")["shred-furor5"]
SEEDS = {1000: 101, 20000: 95001}


def verify():
    verify_binary(CLI, LOCK)
    for name, expected in LOCK["pinned_file_sha256"].items():
        if sha(SOURCE / name) != expected:
            raise ValueError(f"Pin differs for {name}")


def paired(terms):
    identity = {(run["iterations"], run["seed"]) for _, run in terms}
    if len(identity) != 1:
        raise ValueError("Comparisons require the same labelled seed sequence")
    n, _ = identity.pop()
    draws = [math.fsum(weight * value for (weight, _), value in zip(terms, row, strict=True))
             for row in zip(*(run["samples"] for _, run in terms), strict=True)]
    if len(draws) != n:
        raise ValueError("Incomplete paired sample")
    return statistics.mean(draws), 1.96 * statistics.stdev(draws) / math.sqrt(n)


def bytes_json(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode()


def request(build, gear="prebis", duration=180, facing="rear", buffs="raid", apl=None, stats=(),
            iterations=1000, targets=1, assume_bleed=False, seed=None):
    raid_sim = research_request(GEAR[gear], build, facing, iterations, seed or SEEDS[iterations])
    player = only_player(raid_sim["raid"])
    if apl is not None:
        player["rotation"] = deepcopy(apl)
    if assume_bleed:
        player["feralCatDruid"]["options"]["assumeBleedActive"] = True
    for stat, change in stats:
        bonus(raid_sim, stat, change)
    raid = raid_sim["raid"]
    if buffs != "raid":
        raid.pop("buffs", None)
        raid.pop("debuffs", None)
        raid["parties"][0].pop("buffs", None)
        player.pop("buffs", None)
        if buffs == "dungeon":
            raid["buffs"] = {"markOfTheWild": True, "battleShout": 1}
            raid["debuffs"] = {"sunderArmor": True}
    raid_sim["encounter"]["duration"] = duration
    target = raid_sim["encounter"]["targets"][0]
    raid_sim["encounter"]["targets"] = [dict(deepcopy(target), name=f"target-{i+1}") for i in range(targets)]
    return raid_sim


def compact(result, request_payload, request_id):
    opts = request_payload["simOptions"]
    n = opts["iterations"]
    unit = validate(result, n)
    resources = {}
    detail = []
    for metric in unit["resources"]:
        gains = resources.setdefault(metric["type"], dict(gained=0, spent=0, wasted=0))
        if metric["gain"] > 0:
            gains["gained"] += metric["actualGain"] / n
            gains["wasted"] += (metric["gain"] - metric["actualGain"]) / n
        else:
            gains["spent"] -= metric["actualGain"] / n
        detail.append(dict(id=metric["id"], type=metric["type"], gain=metric["gain"] / n,
                           actual_gain=metric["actualGain"] / n, events=metric["events"] / n))
    actions = []
    for action in unit["actions"]:
        metrics = action["targets"]
        fields = {k: sum(target.get(k, 0) for target in metrics) / n
                  for k in ("casts", "damage", "crits", "hits", "dodges", "parries", "misses", "ticks")}
        if any(fields.values()):
            targets = [dict(unit_index=target["unitIndex"], damage=target["damage"] / n,
                            casts=target["casts"] / n) for target in metrics
                       if target.get("damage") or target.get("casts")]
            actions.append(dict(id=action["id"], targets=targets, **fields))
    return dict(schema_version=1, engine_commit=LOCK["engine_commit"], id=request_id, request=request_payload,
                iterations=n, seed=opts["randomSeed"], mean=unit["dps"]["avg"],
                sd=unit["dps"]["stdev"], samples=unit["dps"]["allValues"], actions=actions,
                resources=resources, resource_actions=detail, oom_seconds=unit["secondsOomAvg"],
                auras=unit["auras"], duration=result["avgIterationDuration"], warnings=[])


def _cached_path(payload):
    key = hashlib.sha256(LOCK["engine_commit"].encode() + b"\0" + payload).hexdigest()
    return CACHE / f"{key}.json.gz"


def simulate(payload):
    path = _cached_path(payload)
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as scratch:
            tmp = Path(scratch)
            source, raw = tmp / "request.json", tmp / "result.json"
            source.write_bytes(payload)
            process = subprocess.run([CLI, "sim", "--infile", source, "--outfile", raw],
                                     capture_output=True, timeout=600, check=True,
                                     env={**os.environ, "GOMAXPROCS": "1"})
            record = compact(load(raw), json.loads(payload), path.name.split(".")[0])
            record["warnings"] = process.stderr.decode().splitlines()
            packed = tmp / "record.json.gz"
            packed.write_bytes(gzip.compress(bytes_json(record), compresslevel=3, mtime=0))
            packed.replace(path)
    return read_cache(path)


@lru_cache(maxsize=96)
def read_cache(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def evaluate(cases):
    mapped = {name: bytes_json(req) for name, req in cases.items()}
    unique = dict.fromkeys(mapped.values())
    done = 0
    workers = int(os.environ.get("FCC_TALENT_WORKERS", "2"))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for record in pool.map(simulate, unique):
            done += 1
            if done % 25 == 0 or done == len(unique):
                print(f"{done}/{len(unique)} | {record['iterations']} iterations", flush=True)
    return {name: _cached_path(payload) for name, payload in mapped.items()}


def gate():
    verify()
    out = HERE / "patch"
    old = load(ROOT / "results/gate1-validation/local-1/result.json")
    archived = ROOT / "profiles/reference-cat.json"
    runs = []
    for name in ("gate-new-1", "gate-new-2"):
        location = out / name
        if not location.exists():
            run(CLI, archived, location, LOCK, "mission-002")
        runs.append(load(location / "result.json"))
    exact = compare(*runs)
    old_record = compact(old, load(archived), "mission-001-reference")
    new_record = compact(runs[0], load(archived), "mission-002-reference")
    delta, ci = paired([(1, new_record), (-1, old_record)])
    write(out / "gate.json", dict(status="pass", previous_engine=LOCK["prior_engine"],
                                  engine_commit=LOCK["engine_commit"], repeat_max_sample_delta=exact,
                                  old_dps=old_record["mean"], new_dps=new_record["mean"],
                                  delta_dps=delta, ci95_halfwidth=ci, iterations=1000, seed="101",
                                  binary_sha256=sha(CLI)))


if __name__ == "__main__":
    gate()
