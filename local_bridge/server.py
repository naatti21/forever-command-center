"""Loopback-only JSON endpoints for the local bridge."""

import json
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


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
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        if not self._local_request():
            self._reply(HTTPStatus.FORBIDDEN, {"error": "forbidden"})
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
        super().end_headers()

    def log_message(self, format, *args):
        # Requests can contain personal data in paths or headers.
        pass


def make_server(store, port):
    server = _BridgeServer(("127.0.0.1", port), _RequestHandler)
    server.store = store
    return server
