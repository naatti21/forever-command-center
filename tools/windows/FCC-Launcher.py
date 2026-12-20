"""Windows desktop launcher for the installed FCC app, with automatic updates.

    FCC-Launcher.py alt|connected [--no-browser]   update, then start (or reuse) the bridge and open the app
    FCC-Launcher.py update [--no-browser]           install a newer release and restart the bridge on it
    FCC-Launcher.py stop                            stop the bridge this launcher started

Settings live in %LOCALAPPDATA%\\FCC: Apps\\current.json (written by local_bridge.updater), launcher.json
({"wowRoot": "<the _forever_ folder>", "autoUpdate": true}) and private-access.json (phone access).
Each run installs the newest GitHub release and brings the addon to the same version when compatible with the loaded file list.
the running bridge also asks for this every few hours, so the PC and the phone (which loads the app from
the PC) stay on the same release. A newer copy of this launcher inside the release replaces this file.
"""

import argparse
import ctypes
import http.client
import json
import msvcrt
import os
import re
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOME = Path(os.environ["LOCALAPPDATA"]) / "FCC"
APPS = HOME / "Apps"
PRIVATE_CONFIG = HOME / "private-access.json"
SETTINGS = HOME / "launcher.json"
RUNTIME = ROOT / "runtime"
STATE = RUNTIME / "bridge.json"
HOST, PORT = "127.0.0.1", 8765
URL = f"http://{HOST}:{PORT}"
VERSION = re.compile(r"\d{1,4}\.\d{1,4}\.\d{1,4}")
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
KERNEL.OpenProcess.restype = wintypes.HANDLE
KERNEL.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
KERNEL.GetProcessTimes.restype = wintypes.BOOL
KERNEL.CloseHandle.argtypes = (wintypes.HANDLE,)
KERNEL.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)
KERNEL.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)


def settings():
    try:
        value = json.loads(SETTINGS.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def wow_root():
    configured = settings().get("wowRoot")
    candidates = [configured] if isinstance(configured, str) else []
    candidates += [str(Path(os.environ.get(name, "")) / "World of Warcraft" / "_forever_")
                   for name in ("ProgramFiles", "ProgramFiles(x86)") if os.environ.get(name)]
    for candidate in candidates:
        if (Path(candidate) / "Interface" / "AddOns").is_dir():
            return Path(candidate)


def app_folder():
    """The app named by Apps\\current.json, else the newest Anywhere-x.y.z folder."""
    try:
        current = json.loads((APPS / "current.json").read_text(encoding="utf-8"))
        folder = APPS / current["app"]
        if VERSION.fullmatch(current["version"]) and current["app"] == "Anywhere-" + current["version"] and (folder / "VERSION").is_file():
            return folder
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found = []
    for folder in APPS.glob("Anywhere-*"):
        version = folder.name.removeprefix("Anywhere-")
        if VERSION.fullmatch(version) and (folder / "VERSION").is_file():
            found.append((tuple(map(int, version.split("."))), folder))
    if not found:
        raise RuntimeError(f"No installed FCC app in {APPS}. Run INSTALL-FCC.cmd from a release.")
    return max(found)[1]


def started_at(handle):
    times = [wintypes.FILETIME() for _ in range(4)]
    if not KERNEL.GetProcessTimes(handle, *(ctypes.byref(value) for value in times)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime


def stop_owned_bridge():
    if not STATE.is_file():
        return False
    identity = json.loads(STATE.read_text(encoding="utf-8"))
    handle = KERNEL.OpenProcess(0x00101001, False, identity["pid"])
    stopped = False
    if handle:
        try:
            if started_at(handle) == identity["startedAt"]:
                if not KERNEL.TerminateProcess(handle, 0):
                    raise ctypes.WinError(ctypes.get_last_error())
                if KERNEL.WaitForSingleObject(handle, 5000) != 0:
                    raise RuntimeError("The bridge did not stop within five seconds.")
                stopped = True
        finally:
            KERNEL.CloseHandle(handle)
    STATE.unlink(missing_ok=True)
    return stopped


def served_version():
    """The release the running bridge reports in its Server header (FCCBridge/<version>), or None."""
    connection = http.client.HTTPConnection(HOST, PORT, timeout=1)
    try:
        connection.request("GET", "/health")
        response = connection.getresponse()
        response.read(64 * 1024)
        server = response.getheader("Server", "")
        return server.split()[0].removeprefix("FCCBridge/") if server.startswith("FCCBridge/") else ""
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


def simulation_running():
    """True while the running bridge has a simulation or engine install in progress (restarting would lose it)."""
    connection = http.client.HTTPConnection(HOST, PORT, timeout=2)
    try:
        connection.request("GET", "/api/v1/sim/status")
        response = connection.getresponse()
        if response.status != 200:
            return False
        status = json.loads(response.read(32 * 1024 * 1024))
        return (status.get("job") or {}).get("state") == "running" or (status.get("install") or {}).get("state") == "running"
    except (OSError, ValueError, AttributeError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def bridge_arguments(wow):
    # Research mode when no game data is found yet (app-only setup), without opening a browser.
    args = [sys.executable, "-m", "local_bridge", "--research-fallback"] + (["--wow-root", str(wow)] if wow else [])
    if not PRIVATE_CONFIG.is_file():
        return args
    config = json.loads(PRIVATE_CONFIG.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("FCC private-access settings are invalid. Run the setup again.")
    host, login = config.get("host"), config.get("login")
    if (not isinstance(host, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.-]{2,130}\.ts\.net", host)
            or not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9_.+@-]{1,160}", login)):
        raise ValueError("FCC private-access settings are invalid. Run the setup again.")
    return args + ["--tailscale-host", host, "--tailscale-login", login]


def update(app, wow):
    """Run the installed app's updater. Returns the app folder to run afterwards."""
    if settings().get("autoUpdate") is False or not (app / "local_bridge" / "updater.py").is_file():
        return app
    command = [sys.executable, "-m", "local_bridge.updater", "apply", "--home", str(HOME)]
    if wow:
        command += ["--wow-root", str(wow)]
    try:
        done = subprocess.run(command, cwd=app, capture_output=True, text=True, timeout=300,
                              creationflags=subprocess.CREATE_NO_WINDOW)
        (RUNTIME / "update.log").write_text(done.stdout or f"Updater exited with code {done.returncode}\n", encoding="utf-8")
    except (OSError, subprocess.TimeoutExpired) as error:
        # No paths in the log (SECURITY.md); the updater's own output is already path-free.
        (RUNTIME / "update.log").write_text(f"Update did not finish: {type(error).__name__}\n", encoding="utf-8")
    return app_folder()


def replace_launcher(app):
    """Take the launcher shipped with the app, keeping a backup; it is used from the next run."""
    shipped = app / "tools" / "windows" / "FCC-Launcher.py"
    mine = Path(__file__).resolve()
    if shipped.is_file() and shipped.read_bytes() != mine.read_bytes():
        shutil.copy2(mine, mine.with_name(mine.name + time.strftime(".bak-%Y%m%d-%H%M%S")))
        shutil.copy2(shipped, mine)


def ensure_bridge(app, wow, background=False):
    expected = (app / "VERSION").read_text(encoding="utf-8").strip()
    running = served_version()
    if running is not None and running != expected and background and simulation_running():
        # A background update never cuts a simulation short; the bridge asks again later.
        return False
    if running is not None and running != expected and stop_owned_bridge():
        running = None
    if running is None:
        environment = dict(os.environ, FCC_LAUNCHER_SCRIPT=str(Path(__file__).resolve()))
        with (RUNTIME / "bridge.log").open("wb") as output, (RUNTIME / "bridge-error.log").open("wb") as errors:
            process = subprocess.Popen(
                bridge_arguments(wow),
                cwd=app, env=environment, stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
        handle = KERNEL.OpenProcess(0x1000, False, process.pid)
        if handle:
            try:
                STATE.write_text(json.dumps({"pid": process.pid, "startedAt": started_at(handle)}), encoding="utf-8")
            finally:
                KERNEL.CloseHandle(handle)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and process.poll() is None:
            time.sleep(0.15)
            running = served_version()
            if running is not None:
                break
    if running is None:
        raise RuntimeError(f"The bridge did not answer. See {RUNTIME / 'bridge-error.log'}.")
    if running != expected:
        raise RuntimeError("Another app version answers on port 8765. Close it from its own window and retry.")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("alt", "connected", "update", "stop"))
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    try:
        RUNTIME.mkdir(exist_ok=True)
        with (RUNTIME / "launcher.lock").open("a+b") as lock:
            if lock.tell() == 0:
                lock.write(b"\0")
                lock.flush()
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            try:
                if args.mode == "stop":
                    stop_owned_bridge()
                    return 0
                wow = wow_root()
                app = update(app_folder(), wow)
                ensure_bridge(app, wow, background=args.mode == "update")
                replace_launcher(app)
            finally:
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
        if not args.no_browser and args.mode != "update":
            os.startfile(URL + ("/connected" if args.mode == "connected" else "/#roster"))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"FCC: {error}", file=sys.stderr)
        if not args.no_browser:
            ctypes.windll.user32.MessageBoxW(None, str(error), "FCC", 0x10)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
