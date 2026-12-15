"""Desktop simulation runner: engine install, one background job at a time, saved results.

The bridge exposes this through /api/v1/sim/*. Jobs run wowsimcli on this PC.
Nothing here changes the game or the addon.
"""
from __future__ import annotations

import io
import json
import os
import platform
import re
import subprocess
import threading
import time
import urllib.request
import zipfile
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev
from uuid import uuid4

from ..classes import CLASSES, PRESETS, SPECS, fights, registry
from .engine import Cancelled, WowsimsEngine, equipment_from_observation, load_profile
from .optimize import BUDGETS, optimize
from .race import race
from .space import Config, Trees, load_thresholds
from .weights import pawn_string, stat_weights

RELEASES = "https://github.com/wowsims/forever/releases/latest/download/"
LATEST_RELEASE = "https://api.github.com/repos/wowsims/forever/releases/latest"
WATCH_ISSUES = "https://api.github.com/repos/naatti21/forever-command-center/issues?labels=sim-watch&state=open&per_page=1"
FRESHNESS_EVERY = 6 * 3600
# Every preset's fights, Cat and Bear first ("cat-raid", "bear-tank", ... as before).
CONTEXTS = [fight for preset_id in PRESETS for fight in fights(preset_id)]
_CONTEXTS = {c["id"]: c for c in CONTEXTS}
MODES = ("single", "compare", "optimize", "weights")
_TALENTS = re.compile(r"[0-5]{0,30}(-[0-5]{0,30}){0,2}")


def _asset_name() -> str:
    system = {"Windows": "windows", "Linux": "linux", "Darwin": "darwin"}.get(platform.system())
    machine = platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "amd64"
    if not system:
        raise RuntimeError("This operating system has no published wowsimcli build")
    return f"wowsimcli_{system}_{arch}.zip"


def _profile_thresholds(spec: str) -> tuple[tuple[str, float], ...]:
    names = {t.name for t in load_thresholds(spec)}
    player = load_profile(spec)["raid"]["parties"][0]["players"][0]
    values = {}
    for row in player["rotation"].get("valueVariables", []):
        val = row["value"].get("const", {}).get("val")
        if row["name"] in names and val is not None:
            try:
                values[row["name"]] = float(str(val).rstrip("s%"))
            except ValueError:
                pass
    return tuple(sorted(values.items()))


def _weight_keys(spec_id: str):
    from .weights import BY_SPEC
    return BY_SPEC[spec_id]


def _class_of(preset_id: str) -> str:
    return SPECS[PRESETS[preset_id][0]][0]


def _describe(config: Config, spec: str) -> dict:
    by_name = {t.name: t for t in load_thresholds(spec)}
    return {"talents": config.talents,
            "thresholds": {k: (by_name[k].render(v) if k in by_name else f"{v:g}") for k, v in config.thresholds}}


class SimulationService:
    def __init__(self, data_dir: Path, cli: Path | None = None, launcher: tuple[str, ...] = (), check_updates=False):
        self.data_dir = Path(data_dir)
        self.launcher = list(launcher)  # tests run a Python stand-in for wowsimcli
        self.results_dir = self.data_dir / "results"
        self.cli_override = Path(cli) if cli else None
        self._trees: dict[str, Trees] = {}
        self._lock = threading.Lock()
        self._job: dict | None = None
        self._cancel = threading.Event()
        self._install = {"state": "idle"}
        self._version_cache: tuple | None = None
        self.check_updates = check_updates  # the desktop bridge asks GitHub; tests stay offline
        self._freshness: dict = {}
        self._freshness_at = 0.0

    def trees(self, class_file: str = "DRUID") -> Trees:
        if class_file not in self._trees:
            self._trees[class_file] = Trees.for_class(class_file)
        return self._trees[class_file]

    # -- engine ----------------------------------------------------------
    def engine_path(self) -> Path | None:
        candidates = [self.cli_override, os.environ.get("FCC_WOWSIMCLI")]
        exe = "wowsimcli.exe" if os.name == "nt" else "wowsimcli"
        candidates.append(self.data_dir / "engine" / exe)
        for c in candidates:
            if c and Path(c).is_file():
                return Path(c)
        return None

    def engine_info(self) -> dict:
        path = self.engine_path()
        if not path:
            return {"available": False}
        stamp = (str(path), path.stat().st_mtime_ns)
        if not self._version_cache or self._version_cache[0] != stamp:
            try:
                flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
                out = subprocess.run([*self.launcher, str(path), "version"], capture_output=True, text=True, timeout=20,
                                     creationflags=flags)
                version = (out.stdout or "").strip().splitlines()[-1:] or ["unknown"]
                self._version_cache = (stamp, version[0][:80])
            except (OSError, subprocess.SubprocessError):
                return {"available": False, "path": str(path), "error": "wowsimcli did not start"}
        return {"available": True, "path": str(path), "version": self._version_cache[1]}

    def install_engine(self) -> dict:
        with self._lock:
            if self._install.get("state") == "running":
                return dict(self._install)
            if self._job and self._job["state"] == "running":
                raise RuntimeError("Wait for the running simulation to finish")
            self._install = {"state": "running", "message": "Downloading the simulator"}
        threading.Thread(target=self._download, daemon=True).start()
        return dict(self._install)

    def _download(self):
        try:
            asset = _asset_name()
            opener = urllib.request.build_opener()
            with opener.open(RELEASES + asset, timeout=60) as response:
                tag = response.geturl().split("?")[0]
                raw = response.read(80 * 1024 * 1024 + 1)
            if len(raw) > 80 * 1024 * 1024:
                raise RuntimeError("The download is unexpectedly large")
            exe = "wowsimcli.exe" if os.name == "nt" else "wowsimcli"
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                member = next((n for n in archive.namelist() if n.rsplit("/", 1)[-1] == exe), None)
                if not member:
                    raise RuntimeError("The release archive has no " + exe)
                data = archive.read(member)
            target = self.data_dir / "engine" / exe
            target.parent.mkdir(parents=True, exist_ok=True)
            partial = target.with_name(exe + ".partial")
            partial.write_bytes(data)
            if os.name != "nt":
                partial.chmod(0o755)
            partial.replace(target)
            (target.parent / "release.json").write_text(json.dumps({"source": tag, "asset": asset,
                                                                   "installedAt": int(time.time())}))
            self._version_cache = None
            version = self.engine_info().get("version")
            self._install = {"state": "done", "message": f"Installed wowsimcli {version}" if version else "Installed the latest wowsimcli"}
        except Exception as error:  # reported in the UI, never raised into the server
            self._install = {"state": "failed", "message": f"Install failed: {error}"[:300]}

    # -- freshness -------------------------------------------------------
    def freshness(self) -> dict:
        """Newest wowsimcli release and the nightly watch issue, refreshed in the background every 6 hours."""
        if self.check_updates and time.time() - self._freshness_at > FRESHNESS_EVERY:
            self._freshness_at = time.time()
            threading.Thread(target=self._check_freshness, daemon=True).start()
        return dict(self._freshness)

    def _check_freshness(self):
        found = {"checkedAt": int(time.time())}
        headers = {"User-Agent": "FCCBridge", "Accept": "application/vnd.github+json"}
        try:
            with urllib.request.urlopen(urllib.request.Request(LATEST_RELEASE, headers=headers), timeout=20) as r:
                tag = str(json.loads(r.read(500_000)).get("tag_name", ""))
            if re.fullmatch(r"v?\d+(\.\d+)+", tag):
                found["latestEngine"] = tag
        except Exception:  # offline is normal; the page just shows no update hint
            pass
        try:
            with urllib.request.urlopen(urllib.request.Request(WATCH_ISSUES, headers=headers), timeout=20) as r:
                issues = json.loads(r.read(200_000))
            if isinstance(issues, list):
                top = issues[0] if issues else None
                found["watch"] = {"open": bool(top), "url": top.get("html_url") if top else None,
                                  "updatedAt": top.get("updated_at") if top else None}
        except Exception:
            pass
        self._freshness = found

    # -- jobs ------------------------------------------------------------
    def status(self) -> dict:
        if not hasattr(self, "_defaults"):
            self._defaults = {p: {"talents": load_profile(p)["raid"]["parties"][0]["players"][0]["talentsString"],
                                  "thresholds": [t.__dict__ for t in load_thresholds(p)]} for p in PRESETS}
        defaults = self._defaults
        job = None
        if self._job:
            job = {k: v for k, v in self._job.items() if k not in ("thread",)}
        return {"engine": self.engine_info(), "install": dict(self._install), "contexts": CONTEXTS, "trees": self.tree_view(),
                "treesByClass": {c: self.tree_view(c) for c in CLASSES},
                "defaults": defaults, "registry": registry(), "budgets": list(BUDGETS), "job": job, "results": self.results(),
                "freshness": self.freshness()}

    def tree_view(self, class_file: str = "DRUID") -> list[dict]:
        """Talent tree layout for the dashboard, in talent-string order."""
        views = self.__dict__.setdefault("_trees_view", {})
        if class_file not in views:
            name = CLASSES[class_file]["tree"]
            raw = json.loads((Path(__file__).resolve().parent / "data" / f"{name}-talents.json").read_text(encoding="utf-8"))
            views[class_file] = [{"name": tree["name"], "talents": [
                {"key": t["fieldName"], "name": t["fancyName"], "row": t["location"]["rowIdx"], "col": t["location"]["colIdx"],
                 "max": t["maxPoints"], "spellId": t.get("spellId")} for t in tree["talents"]]} for tree in raw]
        return views[class_file]

    def results(self, limit=12) -> list[dict]:
        if not self.results_dir.is_dir():
            return []
        rows = []
        for path in sorted(self.results_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:limit]:
            try:
                rows.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return rows

    def _check_talents(self, text, full: bool, class_file: str = "DRUID") -> str:
        if not isinstance(text, str) or not _TALENTS.fullmatch(text):
            raise ValueError("Talents must look like 050021-532000321230121-055")
        trees = self.trees(class_file)
        try:
            build = trees.decode(text)
        except ValueError:
            raise ValueError(f"The talent build does not fit the {CLASSES[class_file]['name']} talent trees") from None
        if any(r > t.max_rank for r, t in zip(build, trees.talents)):
            raise ValueError("A talent has more points than its maximum rank")
        if full and not trees.legal(build):
            raise ValueError("Optimization starts from a legal 51-point build")
        if not full and (sum(build) > 51 or not trees.legal(build, sum(build))):
            raise ValueError("The talent build is not legal")
        return trees.encode(build)

    def start(self, body: dict) -> dict:
        if not isinstance(body, dict) or set(body) - {"mode", "context", "talents", "iterations", "budget", "gear"}:
            raise ValueError("Unknown field")
        mode = body.get("mode")
        if mode not in MODES:
            raise ValueError("Unknown mode")
        context = _CONTEXTS.get(body.get("context"))
        if not context:
            raise ValueError("Unknown fight")
        talents = body.get("talents")
        if not isinstance(talents, list) or not 1 <= len(talents) <= (6 if mode == "compare" else 1):
            raise ValueError("Choose talent builds")
        class_file = _class_of(context["spec"])
        talents = list(dict.fromkeys(self._check_talents(t, mode == "optimize", class_file) for t in talents))
        iterations = body.get("iterations", 5000)
        if not isinstance(iterations, int) or not 500 <= iterations <= 50000:
            raise ValueError("Iterations must be between 500 and 50000")
        budget = body.get("budget", "standard")
        if budget not in BUDGETS:
            raise ValueError("Unknown search depth")
        gear = body.get("gear") or {"source": "reference"}
        if not isinstance(gear, dict) or gear.get("source") not in ("reference", "observed"):
            raise ValueError("Unknown gear source")
        gear_label = "Research reference gear" if context["spec"] in ("cat", "bear") else "Preset gear"
        engine_gear = {}
        gear_owner = {}
        if gear["source"] == "observed":
            # Never infer the character (or realm) from the human-readable gear label.
            owner, level = gear.get("characterId"), gear.get("level")
            if isinstance(owner, str) and 0 < len(owner) <= 400 and type(level) is int and 1 <= level <= 60:
                gear_owner = {"characterId": owner, "observedLevel": level}
            items = gear.get("equipment")
            if not isinstance(items, list) or len(items) > 19 or not all(isinstance(i, dict) for i in items):
                raise ValueError("Observed equipment is missing")
            engine_gear = {"equipment": equipment_from_observation(items)}
            name = gear.get("character")
            gear_label = "Observed gear" + (f" of {name}" if isinstance(name, str) and len(name) <= 60 else "")
        info = self.engine_info()
        if not info.get("available"):
            raise RuntimeError("Install the simulator first")
        with self._lock:
            if self._job and self._job["state"] == "running":
                raise RuntimeError("A simulation is already running")
            if self._install.get("state") == "running":
                raise RuntimeError("Wait for the simulator install to finish")
            self._cancel = threading.Event()
            job = {"id": uuid4().hex[:12], "state": "running", "mode": mode, "context": context["id"],
                   "contextLabel": context["label"], "spec": context["spec"], "specId": context["specId"],
                   "classFile": class_file, "metric": context["metric"],
                   "gear": gear_label, "gearSource": gear["source"], "modelLevel": 60, **gear_owner,
                   "engine": info.get("version"), "startedAt": int(time.time()),
                   "progress": {"iterations": 0, "total": None, "stage": "Starting"}, "log": []}
            self._job = job
        args = (job, context, talents, iterations, BUDGETS[budget], engine_gear, Path(info["path"]), class_file)
        threading.Thread(target=self._run, args=args, daemon=True).start()
        return {k: v for k, v in job.items()}

    def cancel(self) -> dict:
        self._cancel.set()
        return {"cancelling": bool(self._job and self._job["state"] == "running")}

    def _run(self, job, context, talents, iterations, budget, gear, cli, class_file="DRUID"):
        spec, metric = context["spec"], context["metric"]
        thresholds = load_thresholds(spec)
        progress = job["progress"]

        def counted(n):
            progress["iterations"] += n

        def log(text):
            progress["stage"] = text
            job["log"] = (job["log"] + [text])[-12:]

        engine = WowsimsEngine([*self.launcher, str(cli)], job["engine"] or "unknown", self.data_dir / "cache", thresholds,
                               cancel=self._cancel, on_run=counted)
        start = _profile_thresholds(spec)
        race_kw = {}
        if context.get("survival"):
            race_kw = {"reference": Config(talents[0], start), "survival_metric": context["survival"],
                       "survival_tol": 0.0}
        try:
            if job["mode"] == "single":
                progress["total"] = iterations
                log("Simulating")
                sample = engine.run(context, Config(talents[0], start), gear, 101, iterations)
                rows = [self._single_row(Config(talents[0], start), sample, metric, spec)]
                rows[0]["meanCi95"] = rows[0]["ci95"]
                summary = {"rows": rows}
            elif job["mode"] == "weights":
                stats = len(_weight_keys(context["specId"])) + 1
                progress["total"] = iterations * stats
                log("Weighing stats on shared seeds")
                config = Config(talents[0], start)
                weights = stat_weights(engine, context, config, gear, iterations=iterations, block=min(iterations, 5000), log=log)
                name = f"FCC {PRESETS[spec][1]} {context['id'].rsplit('-', 1)[-1]}"
                summary = {**weights, "build": _describe(config, spec), "pawnName": name,
                           "pawn": pawn_string(name, weights["rows"], context["specId"])}
            elif job["mode"] == "compare":
                progress["total"] = 20000 * len(talents)
                log(f"Comparing {len(talents)} builds on shared seeds")
                result = race(engine, context, [Config(t, start) for t in talents], gear, metric=metric,
                              block=1000, cap=20000, z=3.0, **race_kw)
                summary = {"rows": [self._race_row(r, spec) for r in result.ranking]}
            else:
                log("Starting the search")
                result = optimize(engine, context, [Config(talents[0], start)], gear, self.trees(class_file), thresholds,
                                  metric=metric, budget=budget, log=log, **race_kw)
                summary = {"rows": [self._race_row(r, spec) for r in result["holdout"]],
                           "best": _describe(result["best"], spec),
                           "startingBuild": _describe(Config(talents[0], start), spec),
                           "generations": len(result["history"]) - 1}
            if engine.missing:
                summary["missingThresholds"] = sorted(engine.missing)
            job.update(state="done", result=summary)
            log("Finished")
        except Cancelled:
            job.update(state="cancelled")
            log("Cancelled")
        except Exception as error:  # shown in the UI
            job.update(state="failed", error=str(error)[:400])
            log("Failed")
        job["finishedAt"] = int(time.time())
        if job["state"] == "done":
            self.results_dir.mkdir(parents=True, exist_ok=True)
            record = {k: v for k, v in job.items() if k != "log"}
            (self.results_dir / f"{job['finishedAt']}-{job['id']}.json").write_text(
                json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")

    @staticmethod
    def _single_row(config, sample, metric, spec):
        values = sample.metrics.get(metric) or sample.metrics["dps"]
        sd = stdev(values) if len(values) > 1 else 0.0
        row = {**_describe(config, spec), "mean": fmean(values), "sd": sd,
               "ci95": 1.96 * sd / sqrt(len(values)), "iterations": len(values), "diff": 0.0}
        if metric != "dps":
            row["dps"] = fmean(sample.metrics["dps"])
        if "dtps" in sample.metrics:
            row["dtps"] = fmean(sample.metrics["dtps"])
        row["death"] = sample.death
        return row

    @staticmethod
    def _race_row(r, spec):
        row = {**_describe(r["config"], spec), "mean": r["mean"], "diff": r["diff"], "ci95": r["ci95"], "meanCi95": r.get("meanCi95"),
               "iterations": r["iterations"], "alive": r["alive"], "reason": r["reason"]}
        if "dtps" in r:
            row["dtps"] = r["dtps"]
        return row
