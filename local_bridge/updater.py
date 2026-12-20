"""Keep the installed FCC app and addon on the newest GitHub release.

    python -m local_bridge.updater check
    python -m local_bridge.updater apply [--wow-root <_forever_ dir>]

Layout under the FCC home (%LOCALAPPDATA%\\FCC on Windows):
    Apps/Anywhere-<version>/   one unpacked release per version
    Apps/current.json          {"version": "0.7.0", "app": "Anywhere-0.7.0"}
    Downloads/                 release archives, kept until verified
    Backups/addons-<stamp>/    addon folders replaced by an update

Only the repository's own releases are fetched, over HTTPS, and each archive is checked against the
release's SHA256SUMS.txt before it is unpacked. While WoW runs, only existing addons with unchanged
load manifests can be updated for the next UI reload. Everything here is stdlib so the launcher can call it from any version.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

REPO = "naatti21/forever-command-center"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
DOWNLOAD = f"https://github.com/{REPO}/releases/download/"
# The main TOC is the completion marker, so install it last.
ADDONS = ("FCCResearchPack", "ForeverCommandCenter")
VERSION_RE = re.compile(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})")
MAX_ARCHIVE = 200 * 1024 * 1024
ROOT = Path(__file__).resolve().parents[1]


def parse_version(text):
    match = VERSION_RE.fullmatch(str(text or "").strip().removeprefix("v"))
    return tuple(int(x) for x in match.groups()) if match else None


def fcc_home():
    base = os.environ.get("LOCALAPPDATA")
    return Path(base) / "FCC" if base else Path.home() / ".fcc"


def own_version():
    return (ROOT / "VERSION").read_text(encoding="utf-8").strip()


def _get(url, opener, limit, accept="application/octet-stream"):
    if not url.startswith(("https://api.github.com/repos/" + REPO + "/", DOWNLOAD)):
        raise ValueError(f"Refusing to download from {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "FCCUpdater", "Accept": accept})
    with opener(request, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError(f"{url} is larger than expected")
    return data


def latest_release(opener=urllib.request.urlopen):
    """The newest published release: {"version", "app", "sums"} with exact download URLs."""
    payload = json.loads(_get(LATEST, opener, 1024 * 1024, "application/vnd.github+json"))
    tag = payload.get("tag_name", "")
    version = parse_version(tag)
    if not version or payload.get("draft") or payload.get("prerelease"):
        raise ValueError(f"Latest release has an unexpected tag: {tag!r}")
    text = ".".join(map(str, version))
    assets = {a.get("name"): a.get("browser_download_url") for a in payload.get("assets", []) if isinstance(a, dict)}
    app, sums = f"FCC-{text}.zip", "SHA256SUMS.txt"
    expected = {name: f"{DOWNLOAD}{tag}/{name}" for name in (app, sums)}
    for name, url in expected.items():
        if assets.get(name) != url:
            raise ValueError(f"Release {tag} has no {name}")
    return {"version": text, "app": expected[app], "sums": expected[sums], "archive": app}


def installed(home):
    """Version and folder the launcher should run: current.json, else the newest Anywhere-x.y.z folder."""
    apps = home / "Apps"
    try:
        data = json.loads((apps / "current.json").read_text(encoding="utf-8"))
        folder = apps / data["app"]
        if parse_version(data["version"]) and data["app"] == f"Anywhere-{data['version']}" and (folder / "VERSION").is_file():
            return data["version"], folder
    except (OSError, ValueError, KeyError, TypeError):
        pass
    best = None
    for folder in apps.glob("Anywhere-*") if apps.is_dir() else ():
        version = parse_version(folder.name.removeprefix("Anywhere-"))
        if version and (folder / "VERSION").is_file() and (best is None or version > best[0]):
            best = (version, folder)
    return (".".join(map(str, best[0])), best[1]) if best else (None, None)


SAFE_PART = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_.+ -]{0,127}")


def _safe_extract(archive, prefix, target):
    root = target.resolve()
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            path = PurePosixPath(info.filename)
            # Plain names only: no drive letters (C:..), backslashes, absolute paths or "..".
            if (path.is_absolute() or not path.parts or path.parts[0] != prefix
                    or not all(SAFE_PART.fullmatch(part) and part not in (".", "..") for part in path.parts[1:])):
                raise ValueError(f"Unexpected archive entry {info.filename!r}")
            if info.is_dir() or len(path.parts) == 1:
                continue
            out = target.joinpath(*path.parts[1:])
            if not out.resolve().is_relative_to(root):
                raise ValueError(f"Unexpected archive entry {info.filename!r}")
            out.parent.mkdir(parents=True, exist_ok=True)
            with bundle.open(info) as source, out.open("wb") as sink:
                shutil.copyfileobj(source, sink)


def install_app(home, release, opener=urllib.request.urlopen):
    """Download, verify and unpack one release; point current.json at it. Returns the app folder."""
    version = release["version"]
    apps, downloads = home / "Apps", home / "Downloads"
    folder = apps / f"Anywhere-{version}"
    if not (folder / "VERSION").is_file():
        downloads.mkdir(parents=True, exist_ok=True)
        data = _get(release["app"], opener, MAX_ARCHIVE)
        sums = _get(release["sums"], opener, 64 * 1024).decode("utf-8")
        wanted = {name: digest for digest, name in (line.split(None, 1) for line in sums.splitlines() if line.strip())}
        if wanted.get(release["archive"], "").strip().lower() != hashlib.sha256(data).hexdigest():
            raise ValueError(f"{release['archive']} does not match SHA256SUMS.txt")
        archive = downloads / release["archive"]
        archive.write_bytes(data)
        partial = apps / f"Anywhere-{version}.partial"
        shutil.rmtree(partial, ignore_errors=True)
        partial.mkdir(parents=True)
        _safe_extract(archive, f"FCC-{version}", partial)
        if (partial / "VERSION").read_text(encoding="utf-8").strip() != version:
            raise ValueError("The archive's VERSION does not match the release")
        shutil.rmtree(folder, ignore_errors=True)
        partial.rename(folder)
    current = apps / "current.json"
    current.with_suffix(".tmp").write_text(json.dumps({"version": version, "app": folder.name}), encoding="utf-8")
    current.with_suffix(".tmp").replace(current)
    return folder


def wow_running():
    if os.name != "nt":
        return False
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, check=False).stdout
    return any(line.strip('"').lower().startswith("wow") for line in out.splitlines())


def addon_version(folder):
    try:
        for line in (folder / "ForeverCommandCenter.toc").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("## Version:"):
                return line.split(":", 1)[1].strip()
    except OSError:
        return None


def live_compatible(app, addons):
    """ReloadUI can reload scripts, but the client discovers addons and their TOCs at startup."""
    for name in ADDONS:
        old, new = addons / name, app / "addon" / name
        try:
            def manifest(folder):
                lines = (folder / (name + ".toc")).read_text(encoding="utf-8-sig").splitlines()
                return [line for line in lines if not line.startswith("## Version:")]

            lines = manifest(new)
            if manifest(old) != lines:
                return False
            files = [line.strip() for line in lines if line.strip() and not line.lstrip().startswith("#")]
            if not files or not all((folder / f).is_file() for folder in (old, new) for f in files):
                return False
        except (OSError, UnicodeError):
            return False
    return True


def addons_current(addons, want):
    return (addon_version(addons / "ForeverCommandCenter") == want
            and (addons / "FCCResearchPack" / "FCCResearchPack.toc").is_file())


def install_addons(app, wow_root, home, running=wow_running):
    """Stage both addons before touching the installed pair. Sync reloads the new scripts."""
    addons = Path(wow_root) / "Interface" / "AddOns"
    if not addons.is_dir():
        raise ValueError("Interface/AddOns was not found in the WoW folder")
    want = (app / "VERSION").read_text(encoding="utf-8").strip()
    if addons_current(addons, want):
        return "current"
    if running() and not live_compatible(app, addons):
        return "waiting-for-wow"
    with tempfile.TemporaryDirectory(dir=addons, prefix=".fcc-stage-") as directory:
        stage = Path(directory)
        for name in ADDONS:
            shutil.copytree(app / "addon" / name, stage / name)
        compatible = live_compatible(app, addons)
        if not compatible and running():
            return "waiting-for-wow"
        backups = home / "Backups"
        backups.mkdir(parents=True, exist_ok=True)
        backup = Path(tempfile.mkdtemp(dir=backups, prefix=time.strftime("addons-%Y%m%d-%H%M%S-")))
        # On a compatible upgrade keep swaps on the game volume even if FCC lives on another drive.
        rollback = backup
        if compatible:
            for name in ADDONS:
                shutil.copytree(addons / name, backup / name)
            rollback = stage / "previous"
            rollback.mkdir()
        moved, installed_names = [], []
        try:
            for name in ADDONS:
                if (addons / name).exists():
                    if compatible:
                        (addons / name).rename(rollback / name)
                    else:
                        shutil.move(str(addons / name), str(backup / name))
                    moved.append(name)
                if not compatible and running():
                    raise RuntimeError("WoW opened during the addon update")
                # Take the last plan written by the bridge, not the release placeholder.
                plans = rollback / name / "AppPlans.lua"
                if name == "ForeverCommandCenter" and plans.is_file():
                    shutil.copy2(plans, stage / name / plans.name)
                (stage / name).rename(addons / name)
                installed_names.append(name)
        except Exception:
            for name in reversed(installed_names):
                (addons / name).rename(stage / name)
            for name in moved:
                shutil.move(str(rollback / name), str(addons / name))
            raise
    return "installed"


def describe(error):
    """A message for logs: our own ValueErrors carry no paths; OS errors keep only their type and reason,
    never the file names Windows puts in str(error)."""
    if isinstance(error, OSError):
        return f"{type(error).__name__}: {error.strerror or 'operating system error'}"
    if isinstance(error, ValueError):
        return str(error)
    return type(error).__name__


def check(home, opener=urllib.request.urlopen):
    current, _ = installed(home)
    latest = latest_release(opener)
    newer = parse_version(latest["version"]) > (parse_version(current) or (0, 0, 0))
    return {"installed": current, "latest": latest["version"], "updateAvailable": newer}


def apply(home, wow_root=None, opener=urllib.request.urlopen, running=wow_running):
    """Install the newest release if it is newer, then bring the addon to the app's version."""
    result = {"changed": False}
    current, folder = installed(home)
    try:
        latest = latest_release(opener)
        result["latest"] = latest["version"]
        if parse_version(latest["version"]) > (parse_version(current) or (0, 0, 0)):
            folder = install_app(home, latest, opener)
            current, result["changed"] = latest["version"], True
    except (OSError, ValueError) as error:
        result["error"] = f"Update check failed: {describe(error)}"
    result["version"], result["app"] = current, str(folder) if folder else None
    if folder and wow_root:
        try:
            result["addon"] = install_addons(folder, wow_root, home, running)
        except (OSError, ValueError, RuntimeError) as error:
            result["addon"] = f"failed: {describe(error)}"
    return result


def private_free(result, home, wow_root=None):
    """The result without local paths (SECURITY.md: no local paths in logs): only versions and states."""
    def clean(text):
        text = str(text)
        for path, label in ((wow_root, "<WoW folder>"), (home, "<FCC folder>"), (Path.home(), "~")):
            if path:
                # Also the escaped form (C:\\Users\\...) that repr() puts in Windows error messages.
                for form in {str(path), str(path).replace("\\", "\\\\"), repr(str(path))[1:-1]}:
                    text = text.replace(form, label)
        return text
    return {key: clean(value) if isinstance(value, str) else value for key, value in result.items() if key != "app"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Update the installed FCC app and addon from GitHub releases.")
    parser.add_argument("command", choices=("check", "apply"))
    parser.add_argument("--home", type=Path, default=fcc_home(), help="FCC home folder (default %%LOCALAPPDATA%%\\FCC)")
    parser.add_argument("--wow-root", type=Path, help="the _forever_ folder whose addons are kept current")
    args = parser.parse_args(argv)
    try:
        result = check(args.home) if args.command == "check" else apply(args.home, args.wow_root)
    except (OSError, ValueError) as error:
        result = {"error": describe(error)}
    print(json.dumps(private_free(result, args.home, args.wow_root)))
    return 1 if "error" in result and args.command == "check" else 0


if __name__ == "__main__":
    sys.exit(main())
