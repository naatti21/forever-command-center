"""Adapter from a Config, a context and gear to a wowsimcli RaidSimRequest.

Every run uses common random numbers: the same seed and iteration give every
Config the same random stream, so paired differences are precise. Identical
requests on the same engine are cached and never run twice.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import threading
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from .space import Config, Threshold

PROFILES = Path(__file__).resolve().parent / "profiles"

# WoW inventory slot (1-19) -> wowsims 17-slot equipment order. Shirt and tabard are not simulated.
SLOT_ORDER = {1: 0, 2: 1, 3: 2, 15: 3, 5: 4, 9: 5, 10: 6, 6: 7, 7: 8, 8: 9, 11: 10, 12: 11,
              13: 12, 14: 13, 16: 14, 17: 15, 18: 16}


class Cancelled(Exception):
    pass


@dataclass
class Sample:
    metrics: dict[str, list[float]]  # per iteration: "dps", "tps", "dtps", "hps"
    death: float = 0.0
    engine: str = ""


def _sha(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def load_profile(spec: str) -> dict:
    return json.loads((PROFILES / f"{spec}.json").read_text(encoding="utf-8"))


def equipment_from_observation(items: list[dict]) -> dict:
    """Convert addon equipment rows ({slot,itemID,enchantID,suffixID}) to wowsims EquipmentSpec."""
    out = [{} for _ in range(17)]
    for item in items:
        index = SLOT_ORDER.get(item.get("slot"))
        if index is None or not isinstance(item.get("itemID"), int) or item["itemID"] <= 0:
            continue
        spec = {"id": item["itemID"]}
        if isinstance(item.get("enchantID"), int) and item["enchantID"] > 0:
            spec["enchant"] = item["enchantID"]
        if isinstance(item.get("suffixID"), int) and item["suffixID"] != 0:
            spec["randomSuffix"] = item["suffixID"]
        out[index] = spec
    if not any(out):
        raise ValueError("No simulated equipment slots were observed")
    return {"items": out}


class WowsimsEngine:
    """Runs wowsimcli. gear = {"equipment": EquipmentSpec} or {} for the profile's reference gear."""

    def __init__(self, cli: Path | list[str], version: str, cache: Path, thresholds=(), base_requests=None,
                 cancel: threading.Event | None = None, on_run=None, timeout=900):
        self.command = [str(c) for c in cli] if isinstance(cli, (list, tuple)) else [str(cli)]
        self.commit = version
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.thresholds = {t.name: t for t in thresholds}
        self.base = base_requests or {}
        self.cancel = cancel or threading.Event()
        self.on_run = on_run
        self.timeout = timeout
        self.missing: set[str] = set()

    def _base(self, spec):
        if spec not in self.base:
            self.base[spec] = load_profile(spec)
        return self.base[spec]

    def request(self, context, config: Config, gear, seed, iterations) -> dict:
        req = deepcopy(self._base(context["spec"]))
        player = req["raid"]["parties"][0]["players"][0]
        player["talentsString"] = config.talents
        if gear.get("equipment"):
            player["equipment"] = deepcopy(gear["equipment"])
        if context.get("duration"):
            req["encounter"]["duration"] = context["duration"]
        if context.get("bonusStats"):
            player["bonusStats"] = {"stats": list(context["bonusStats"])}
        if "front" in context:
            player["inFrontOfTarget"] = bool(context["front"])
        if context.get("targets", 1) > 1:
            first = req["encounter"]["targets"][0]
            req["encounter"]["targets"] = [dict(first, name=f"target {i + 1}") for i in range(context["targets"])]
        variables = {v["name"]: v for v in player.get("rotation", {}).get("valueVariables", [])}
        for name, value in config.thresholds:
            if name not in variables or "const" not in variables[name]["value"]:
                self.missing.add(name)
                continue
            text = self.thresholds[name].render(value) if name in self.thresholds else f"{value:g}"
            variables[name]["value"] = {"const": {"val": text}}
        req["simOptions"].update(iterations=iterations, randomSeed=str(seed), saveAllValues=True)
        return req

    def run(self, context, config, gear, seed, iterations) -> Sample:
        if self.cancel.is_set():
            raise Cancelled()
        req = self.request(context, config, gear, seed, iterations)
        key = _sha({"engine": self.commit, "request": req})
        out = self.cache / f"{key}.json"
        if not out.exists():
            inp = self.cache / f"{key}.request.json"
            inp.write_text(json.dumps(req), encoding="utf-8")
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
            tmp = self.cache / f"{key}.partial.json"
            try:
                subprocess.run([*self.command, "sim", "--infile", str(inp), "--outfile", str(tmp)], check=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=self.timeout,
                               creationflags=flags)
                tmp.replace(out)
            except subprocess.CalledProcessError as error:
                detail = (error.stderr or b"").decode("utf-8", "replace").strip().splitlines()[-1:] or ["no output"]
                raise RuntimeError(f"wowsimcli failed: {detail[0][:300]}") from None
            finally:
                inp.unlink(missing_ok=True)
                tmp.unlink(missing_ok=True)
        result = json.loads(out.read_text(encoding="utf-8"))
        if result.get("error"):
            message = result["error"].get("message") if isinstance(result["error"], dict) else result["error"]
            raise RuntimeError(f"Simulation error: {message}")
        unit = result["raidMetrics"]["parties"][0]["players"][0]
        metrics = {"dps": [float(v) for v in unit["dps"].get("allValues") or [unit["dps"]["avg"]]]}
        for name, key_name in (("threat", "tps"), ("dtps", "dtps"), ("hps", "hps")):
            values = (unit.get(name) or {}).get("allValues")
            if values:
                metrics[key_name] = [float(v) for v in values]
        if self.on_run:
            self.on_run(iterations)
        return Sample(metrics, float(unit.get("chanceOfDeath") or 0.0), self.commit)
