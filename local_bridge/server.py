"""Loopback-only dashboard and JSON endpoints for the local bridge."""

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


_DASHBOARD = Path(__file__).with_name("dashboard")
_RESEARCH = _DASHBOARD.parents[1] / "research"
_RESEARCH_FILES = frozenset(json.loads((_RESEARCH / "manifest.json").read_text())["files"]) | {"manifest.json", "research-pack.json"}
_ASSETS = {
    "/unified.js": ("unified.js", "text/javascript; charset=utf-8"),
    "/connected": ("connected.html", "text/html; charset=utf-8"),
    "/connected.js": ("connected.js", "text/javascript; charset=utf-8"),
    "/connected.css": ("connected.css", "text/css; charset=utf-8"),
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
    server_version = "FCCBridge/0.2"
    sys_version = ""

    def _local_request(self):
        port = self.server.server_port
        allowed = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if port == 80:
            allowed.update(("127.0.0.1", "localhost"))
        hosts = self.headers.get_all("Host", [])
        origins = self.headers.get_all("Origin", [])
        return (
            len(hosts) == 1
            and hosts[0].lower() in allowed
            and (not origins or origins == [f"http://{hosts[0].lower()}"])
        )

    def _reply(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self._reply_bytes(status, body, "application/json; charset=utf-8")

    def _reply_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        if not self._local_request():
            self._reply(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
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
        status = HTTPStatus.SERVICE_UNAVAILABLE if payload["status"] == "unavailable" else HTTPStatus.OK
        self._reply(status, payload)

    def do_HEAD(self):
        self.do_GET()

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        ))
        super().end_headers()

    def log_message(self, format, *args):
        # Requests can contain personal data in paths or headers.
        pass


def make_server(store, port):
    server = _BridgeServer(("127.0.0.1", port), _RequestHandler)
    server.store = store
    return server
