"""Start the Forever Command Center local bridge."""

import argparse
import math
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
import webbrowser
import urllib.request
from pathlib import Path

from .discovery import DiscoveryError, discover_saved_variables
from .server import make_server
from .snapshot import SnapshotStore
from .anywhere_db import Database
from .simulation.service import SimulationService
from .game_plans import GamePlans


def _watch(store, interval, stop, plans=None, plan_interval=5.0):
    next_plans = 0.0
    while not stop.wait(interval):
        store.refresh()
        # Saved talent plans go to the addon's AppPlans.lua; a few seconds of delay is fine.
        if plans is not None and time.monotonic() >= next_plans:
            next_plans = time.monotonic() + plan_interval
            plans.refresh(int(time.time()))


def _addon_waiting(updater, wow_root):
    """Retry with the new updater even if the previous launcher deferred while WoW was running."""
    if not wow_root:
        return False
    addons = Path(wow_root) / "Interface" / "AddOns"
    return (addons.is_dir() and not updater.addons_current(addons, updater.own_version())
            and (not updater.wow_running() or updater.live_compatible(updater.ROOT, addons)))


def _auto_update(stop, wow_root=None, first=120, interval=3 * 3600, tick=600):
    """Ask the desktop launcher to install a newer release, or to finish an addon update that waited for WoW
    to close; the launcher restarts this bridge on the new version.

    Only runs when the launcher started the bridge (FCC_LAUNCHER_SCRIPT) and FCC_AUTO_UPDATE is not "0".
    GitHub is asked every `interval` seconds; the local addon check runs every `tick`.
    """
    launcher = os.environ.get("FCC_LAUNCHER_SCRIPT", "")
    if os.environ.get("FCC_AUTO_UPDATE") == "0" or not launcher.endswith(".py") or not Path(launcher).is_file():
        return
    from . import updater
    wait, next_check, quiet_until = first, 0.0, 0.0
    while not stop.wait(wait):
        wait = tick
        reason = None
        if time.monotonic() < quiet_until:
            continue
        if time.monotonic() >= next_check:
            next_check = time.monotonic() + interval
            try:
                latest = updater.latest_release()
                if updater.parse_version(latest["version"]) > (updater.parse_version(updater.own_version()) or (0, 0, 0)):
                    reason = f"FCC {latest['version']} is available"
            except (OSError, ValueError):
                pass
        if reason is None and _addon_waiting(updater, wow_root):
            reason = "The addon update can now be installed"
        if reason:
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen([sys.executable, launcher, "update", "--no-browser"], stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True)
            print(f"{reason}; the launcher is updating.", flush=True)
            # Keep watching: an addon-only update keeps this bridge running, and a failed download leaves
            # it in place too. Wait an hour before asking again so a failing update does not loop.
            quiet_until = time.monotonic() + 3600


def main(argv=None):
    parser = argparse.ArgumentParser(description="Serve Forever Command Center snapshots on this PC.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--saved-variables", type=Path, help="override the account SavedVariables file")
    source.add_argument("--wow-root", type=Path, help="search this WoW or _forever_ installation")
    parser.add_argument("--port", type=int, default=8765, help="loopback port (default 8765, 0 for automatic)")
    parser.add_argument("--poll-interval", type=float, default=1.0, help="file polling interval in seconds")
    parser.add_argument("--research-only", action="store_true", help="start without a game account")
    parser.add_argument("--open", action="store_true", help="open the Connected dashboard")
    parser.add_argument("--research-fallback", action="store_true",
                        help="start in research mode when no game account is found (used by the desktop launcher)")
    default_db = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / ("FCC" if os.name == "nt" else ".fcc") / "anywhere.sqlite3"
    parser.add_argument("--database", type=Path, default=default_db)
    parser.add_argument("--wowsimcli", type=Path, help="use this wowsimcli executable for desktop simulations")
    parser.add_argument("--tailscale-host", help="exact private HTTPS hostname")
    parser.add_argument("--tailscale-login", help="the authorized tailnet user login")
    args = parser.parse_args(argv)
    if bool(args.tailscale_host) != bool(args.tailscale_login) or (args.tailscale_host and not re.fullmatch(
            r"[a-z0-9][a-z0-9.-]{2,130}\.ts\.net",args.tailscale_host)):
        parser.error("Provide a private .ts.net hostname and its authorized login together.")
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    if not math.isfinite(args.poll_interval) or not 0.05 <= args.poll_interval <= 3600:
        parser.error("--poll-interval must be between 0.05 and 3600 seconds")
    try:
        if args.research_only:
            path = Path.home() / ".fcc" / "research-mode-no-snapshot"
        else:
            path = discover_saved_variables(explicit_path=args.saved_variables, wow_root=args.wow_root)
    except DiscoveryError as error:
        if not args.research_fallback and (not args.open or args.saved_variables or args.wow_root):
            parser.error(str(error))
        path = Path.home() / ".fcc" / "research-mode-no-snapshot"
        print("Game account not selected. Starting research mode. Use --wow-root or --saved-variables to connect observations.", flush=True)

    db = Database(args.database)
    db.register_research("2026.12.06.1", {"status":"active","file":"research/research-pack.json"})
    db.register_research("mission-007.1", {"status":"candidate","file":"research/mission-007/candidate.json"})
    def collect(rows):
        try:
            db.observe(rows)
        except sqlite3.Error as err:
            raise OSError("Shared database unavailable") from err

    store = SnapshotStore(path, collect)
    store.refresh()
    plans = GamePlans(db, path)
    plans.refresh(int(time.time()))
    try:
        simulation = SimulationService(args.database.parent / "simulation", args.wowsimcli, check_updates=True)
        server = make_server(store, args.port, db, args.tailscale_host, args.tailscale_login, simulation, plans)
    except OSError:
        if args.open and args.port:
            url=f"http://127.0.0.1:{args.port}"
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                response=opener.open(url+"/api/v1/sync",timeout=1)
                with response:
                    if response.headers.get("Server","").startswith("FCCBridge/"):
                        webbrowser.open(url+"/connected")
                        return 0
            except OSError:
                pass
        parser.error("could not listen on the local port. Choose another --port.")

    stop = threading.Event()
    watcher = threading.Thread(target=_watch, args=(store, args.poll_interval, stop, plans), daemon=True)
    updates = threading.Thread(target=_auto_update, args=(stop, args.wow_root), daemon=True)
    with server:
        from .drive_upload import run as drive_run
        threading.Thread(target=drive_run, args=(stop, store), daemon=True).start()
        watcher.start()
        updates.start()
        print(f"FCC Local Data Bridge at http://127.0.0.1:{server.server_port}", flush=True)
        print(f"Connected dashboard at http://127.0.0.1:{server.server_port}/connected", flush=True)
        if args.open:
            webbrowser.open(f"http://127.0.0.1:{server.server_port}/connected")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
            watcher.join(timeout=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
