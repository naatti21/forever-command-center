"""Start the Forever Command Center local bridge."""

import argparse
import math
import threading
from pathlib import Path

from .discovery import DiscoveryError, discover_saved_variables
from .server import make_server
from .snapshot import SnapshotStore


def _watch(store, interval, stop):
    while not stop.wait(interval):
        store.refresh()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Serve Forever Command Center snapshots on this PC.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--saved-variables", type=Path, help="override the account SavedVariables file")
    source.add_argument("--wow-root", type=Path, help="search this WoW or _forever_ installation")
    parser.add_argument("--port", type=int, default=8765, help="loopback port (default 8765, 0 for automatic)")
    parser.add_argument("--poll-interval", type=float, default=1.0, help="file polling interval in seconds")
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    if not math.isfinite(args.poll_interval) or not 0.05 <= args.poll_interval <= 3600:
        parser.error("--poll-interval must be between 0.05 and 3600 seconds")
    try:
        path = discover_saved_variables(explicit_path=args.saved_variables, wow_root=args.wow_root)
    except DiscoveryError as error:
        parser.error(str(error))

    store = SnapshotStore(path)
    store.refresh()
    try:
        server = make_server(store, args.port)
    except OSError:
        parser.error("could not listen on the local port. Choose another --port.")

    stop = threading.Event()
    watcher = threading.Thread(target=_watch, args=(store, args.poll_interval, stop), daemon=True)
    with server:
        watcher.start()
        print(f"FCC Local Data Bridge at http://127.0.0.1:{server.server_port}", flush=True)
        print("Use /health or /api/snapshot. Press Ctrl+C to stop.", flush=True)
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
