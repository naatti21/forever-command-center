"""Loopback-only dashboard and JSON endpoints for the local bridge."""

from . import __version__

import json
import os
import sqlite3
from urllib.parse import parse_qs, urlsplit
from .anywhere_db import MAX_BODY, Conflict, valid_id
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


_DASHBOARD = Path(__file__).with_name("dashboard")
_RESEARCH = _DASHBOARD.parents[1] / "research"
_RESEARCH_FILES = frozenset(json.loads((_RESEARCH / "manifest.json").read_text())["files"]) | {"manifest.json", "research-pack.json", "mission-007/candidate.json", "builds.json", "legacy-dungeons.json", "legacy-tree.json", "legacy-route.json"}
_ASSETS = {
    "/briefing-model.js": ("briefing-model.js", "text/javascript; charset=utf-8"),
    "/legacy-model.js": ("legacy-model.js", "text/javascript; charset=utf-8"),
    "/alts-model.js": ("alts-model.js", "text/javascript; charset=utf-8"),
    "/briefing.js": ("briefing.js", "text/javascript; charset=utf-8"),
    "/flb-export.js": ("flb-export.js", "text/javascript; charset=utf-8"),
    "/anywhere.js": ("anywhere.js", "text/javascript; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
    "/fcc-192.png": ("fcc-192.png", "image/png"),
    "/fcc-512.png": ("fcc-512.png", "image/png"),
    "/item-icons.jpg": ("item-icons.jpg", "image/jpeg"),
    "/legacy-icons.jpg": ("legacy-icons.jpg", "image/jpeg"),
    "/item-icons.json": ("item-icons.json", "application/json; charset=utf-8"),
    "/legacy-icons.json": ("legacy-icons.json", "application/json; charset=utf-8"),
    "/gear-names.json": ("gear-names.json", "application/json; charset=utf-8"),
    "/gear-model.js": ("gear-model.js", "text/javascript; charset=utf-8"),
    "/gear-catalog.json": ("gear-catalog.json", "application/json; charset=utf-8"),
    "/spec-guides.json": ("spec-guides.json", "application/json; charset=utf-8"),
    "/unified.js": ("unified.js", "text/javascript; charset=utf-8"),
    "/item-hover.js": ("item-hover.js", "text/javascript; charset=utf-8"),
    "/research-page.js": ("research-page.js", "text/javascript; charset=utf-8"),
    "/simulation.js": ("simulation.js", "text/javascript; charset=utf-8"),
    "/talent-plan.js": ("talent-plan.js", "text/javascript; charset=utf-8"),
    "/talent-page.js": ("talent-page.js", "text/javascript; charset=utf-8"),
    "/talent-trees.json": ("talent-trees.json", "application/json; charset=utf-8"),
    "/connected": ("connected.html", "text/html; charset=utf-8"),
    "/drive.js": ("drive.js", "text/javascript; charset=utf-8"),
    "/connected.js": ("connected.js", "text/javascript; charset=utf-8"),
    "/connected.css": ("connected.css", "text/css; charset=utf-8"),
    "/legacy-planner": ("legacy-planner.html", "text/html; charset=utf-8"),
    "/legacy-planner.css": ("legacy-planner.css", "text/css; charset=utf-8"),
    "/legacy-planner.js": ("legacy-planner.js", "text/javascript; charset=utf-8"),
    "/": ("connected.html", "text/html; charset=utf-8"),
    "/legacy-roster": ("index.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


class _BridgeServer(ThreadingHTTPServer):
    allow_reuse_address = os.name != "nt"

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address


class _RequestHandler(BaseHTTPRequestHandler):
    server_version = "FCCBridge/" + __version__
    sys_version = ""

    def _request_origin(self):
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            allowed.update(("127.0.0.1", "localhost"))
        hosts = self.headers.get_all("Host", [])
        if len(hosts) != 1:
            return None
        name = hosts[0].lower()
        proxy_headers = any(k.lower().startswith(("tailscale-", "x-forwarded-")) for k in self.headers)
        if name in allowed and not proxy_headers:
            return f"http://{name}"
        if (self.server.remote_host and name in (self.server.remote_host,self.server.remote_host+":443")
                and self.headers.get_all("Tailscale-User-Login", []) == [self.server.remote_login]
                and self.headers.get_all("X-Forwarded-Proto", []) == ["https"]):
            return f"https://{self.server.remote_host}"
        return None

    def _authorized(self, write=False):
        origin = self._request_origin()
        origins = self.headers.get_all("Origin", [])
        if origin is None or (origins and origins != [origin]):
            return False
        return not write or (origins == [origin] and self.headers.get_all("X-FCC-Request", []) == ["1"])

    def _reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._reply_bytes(status, body, "application/json; charset=utf-8")

    def _reply_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_GET(self):
        if not self._authorized():
            self._reply(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
            return
        if self.path == "/api/v1/sim/status":
            if self.server.simulation is None or not self._request_origin().startswith("http://"):
                self._reply(HTTPStatus.NOT_FOUND, {"error": "Simulation runs only on the desktop app."})
            else:
                self._reply(HTTPStatus.OK, self.server.simulation.status())
            return
        if self.path.startswith("/api/v1/") and self.server.database:
            try:
                self._get_api()
            except (ValueError,TypeError):
                self._reply(HTTPStatus.BAD_REQUEST, {"error":"Invalid request."})
            except sqlite3.Error:
                self._reply(HTTPStatus.SERVICE_UNAVAILABLE, {"error":"Local database unavailable."})
            return
        if self._request_origin().startswith("https://") and self.path in ("/health","/legacy-roster"):
            self._reply(HTTPStatus.NOT_FOUND, {"error":"not found"})
            return
        if self.path in _ASSETS:
            filename, content_type = _ASSETS[self.path]
            try:
                body = (_DASHBOARD / filename).read_bytes()
            except OSError:
                self._reply(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "dashboard unavailable"})
            else:
                self._reply_bytes(HTTPStatus.OK, body, content_type)
            return
        research_file = self.path.removeprefix("/research/")
        if self.path.startswith("/research/") and research_file in _RESEARCH_FILES:
            try:
                body = (_RESEARCH / research_file).read_bytes()
            except OSError:
                self._reply(HTTPStatus.SERVICE_UNAVAILABLE, {"error": "research unavailable"})
            else:
                mime = "text/csv" if research_file.endswith(".csv") else "application/json"
                self._reply_bytes(HTTPStatus.OK, body, mime + "; charset=utf-8")
            return
        if self.path not in ("/health", "/api/snapshot"):
            self._reply(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return
        payload = self.server.store.payload(include_snapshot=self.path == "/api/snapshot")
        if self.path == "/api/snapshot" and self.server.database:
            rows = self.server.database.observations()
            if rows:
                payload["snapshot"] = {"schemaVersion":2,"characters":rows}
                if payload["status"] == "unavailable":
                    payload["status"] = "stale"
        status = HTTPStatus.SERVICE_UNAVAILABLE if payload["status"] == "unavailable" else HTTPStatus.OK
        self._reply(status, payload)

    def _get_api(self):
        parsed=urlsplit(self.path)
        db=self.server.database
        if parsed.path=="/api/v1/sync":
            fields=parse_qs(parsed.query)
            if set(fields)-{"after","generation"} or any(len(v)!=1 for v in fields.values()):
                raise ValueError
            after=int(fields.get("after",["0"])[0])
            generation=fields.get("generation",[""])[0]
            if not 0<=after<2**53 or (generation and not valid_id(generation)):
                raise ValueError
            payload=db.sync(after,generation)
            payload["bridge"]=self.server.store.payload(include_snapshot=False)
            from .drive_upload import status as drive_status
            payload["drive"] = drive_status()
            payload["appVersion"]=__version__
            plans=getattr(self.server,"game_plans",None)
            if plans is not None:
                # Whether saved talent plans reach the addon: status and written plan identities. No paths or labels.
                payload["gamePlans"]=plans.status()
        elif parsed.path=="/api/v1/history" and not parsed.query:
            payload=db.observations(history=True)
        elif parsed.path=="/api/v1/retired-sessions" and not parsed.query and self._request_origin().startswith("http://"):
            payload=db.retired_sessions()
        else:
            self._reply(HTTPStatus.NOT_FOUND,{"error":"not found"})
            return
        self._reply(HTTPStatus.OK,payload)

    def _plan_legacy(self):
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 5
                or self.headers.get_all("Content-Type", []) != ["application/json"]):
            self._reply(HTTPStatus.BAD_REQUEST, {"error": "A bounded JSON body is required."})
            return
        size = int(lengths[0])
        if size > 8192:
            self._reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Scenario exceeds size limit."})
            return
        def reject(_):
            raise ValueError("Non-finite number")
        try:
            from .legacy_optimizer import simulate
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Truncated scenario")
            data = json.loads(raw.decode("utf-8"), parse_constant=reject)
            if not isinstance(data, dict) or set(data) - {"mode", "inputs", "point_budget", "current", "allow_respec", "respec_gold", "reset_verified"}:
                raise ValueError("Unknown field")
            payload = simulate(**data)
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError, OSError):
            self._reply(HTTPStatus.BAD_REQUEST, {"error": "Invalid scenario. Check your inputs and point budget."})
            return
        self._reply(HTTPStatus.OK, payload)

    def _simulation(self):
        sim = self.server.simulation
        if sim is None or not self._request_origin().startswith("http://"):
            self._reply(HTTPStatus.NOT_FOUND, {"error": "Simulation runs only on the desktop app."})
            return
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0]) > 5
                or self.headers.get_all("Content-Type", []) != ["application/json"]):
            self._reply(HTTPStatus.BAD_REQUEST, {"error": "A bounded JSON body is required."})
            return
        size = int(lengths[0])
        if size > 16384:
            self._reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "Request exceeds the size limit."})
            return
        def reject(_):
            raise ValueError("Non-finite number")
        try:
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError("Truncated request")
            data = json.loads(raw.decode("utf-8"), parse_constant=reject)
            action = self.path.rsplit("/", 1)[-1]
            if action == "start":
                payload = sim.start(data)
            elif action == "cancel":
                payload = sim.cancel()
            else:
                payload = sim.install_engine()
        except RuntimeError as error:
            self._reply(HTTPStatus.CONFLICT, {"error": str(error)})
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as error:
            message = str(error) if isinstance(error, ValueError) and str(error) else "Invalid simulation request."
            self._reply(HTTPStatus.BAD_REQUEST, {"error": message})
        else:
            self._reply(HTTPStatus.OK, payload)

    def do_POST(self):
        if self.path in ("/api/v1/sim/start", "/api/v1/sim/cancel", "/api/v1/sim/install"):
            if self._authorized(write=True):
                self._simulation()
            else:
                self._reply(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
            return
        if self.path == "/api/v1/legacy-simulate":
            if self._authorized(write=True):
                self._plan_legacy()
            else:
                self._reply(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
            return
        if self.path not in ("/api/v1/operations","/api/v1/migrate-browser") and self._authorized():
            self._reply(HTTPStatus.METHOD_NOT_ALLOWED,{"error":"method not allowed"})
            return
        if not self._authorized(write=True):
            self._reply(HTTPStatus.FORBIDDEN,{"error":"forbidden"})
            return
        db=self.server.database
        migrate=self.path=="/api/v1/migrate-browser" and self._request_origin().startswith("http://")
        if not db or (self.path!="/api/v1/operations" and not migrate):
            self._reply(HTTPStatus.NOT_FOUND,{"error":"not found"})
            return
        lengths=self.headers.get_all("Content-Length",[])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths)!=1 or
                not lengths[0].isascii() or not lengths[0].isdigit() or len(lengths[0])>9 or
                self.headers.get_all("Content-Type",[])!=["application/json"]):
            self._reply(HTTPStatus.BAD_REQUEST,{"error":"A bounded JSON body is required."})
            return
        size=int(lengths[0])
        if size>MAX_BODY:
            self._reply(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,{"error":"Request exceeds the size limit."})
            return
        try:
            raw=self.rfile.read(size)
            if len(raw)!=size:
                raise ValueError("Truncated request.")
            def reject(value):
                raise ValueError("Only finite JSON values are supported.")
            data=json.loads(raw.decode("utf-8"), parse_constant=reject)
            payload=db.migrate_browser(data) if migrate else db.mutate(data)
        except Conflict as err:
            self._reply(HTTPStatus.CONFLICT,{"error":str(err),"current":err.current})
        except (ValueError,TypeError,RecursionError,OverflowError,OSError):
            self._reply(HTTPStatus.BAD_REQUEST,{"error":"Invalid or incomplete request."})
        except sqlite3.Error:
            self._reply(HTTPStatus.SERVICE_UNAVAILABLE,{"error":"Local database unavailable."})
        else:
            self._reply(HTTPStatus.OK,payload)

    def do_HEAD(self):
        self.do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        # Only the HTTPS phone shell reads its private appData file directly.
        drive = " https://www.googleapis.com/drive/v3/files/" if (
            self.path in ("/", "/connected") and (self._request_origin() or "").startswith("https://")
        ) else ""
        self.send_header("Content-Security-Policy", (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'" + drive + "; img-src 'self' data:; manifest-src 'self'; worker-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        ))
        super().end_headers()

    def log_message(self, format, *args):
        # Requests can contain personal data in paths or headers.
        pass


def make_server(store, port, database=None, remote_host=None, remote_login=None, simulation=None, game_plans=None):
    server = _BridgeServer(("127.0.0.1", port), _RequestHandler)
    server.simulation = simulation
    server.game_plans = game_plans
    server.store = store
    server.database = database
    server.remote_host = remote_host
    server.remote_login = remote_login
    return server
