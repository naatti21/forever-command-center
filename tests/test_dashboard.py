"""HTTP contract for the dashboard's fixed, same-origin local entry point."""

import http.client
import threading
import unittest

from local_bridge.server import make_server


class DashboardHTTPTests(unittest.TestCase):
    def setUp(self):
        # Static entry must load even before any character file is available.
        self.server = make_server(None, 0)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self._stop)

    def _stop(self):
        self.server.shutdown()
        self.thread.join(timeout=2)

    def http(self, path, *, headers=None, method="GET"):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            client.request(method, path, headers=headers or {})
            response = client.getresponse()
            return response.status, response.headers, response.read()
        finally:
            client.close()

    def test_dashboard_and_fixed_asset_routes_keep_privacy_headers(self):
        for path, mime, content in (
            ("/", "text/html", b"<h1>Forever Command Center</h1>"),
            ("/legacy-roster", "text/html", b"<h1>Characters</h1>"),
            ("/dashboard.css", "text/css", b".roster"),
            ("/dashboard.js", "text/javascript", b'/api/snapshot'),
        ):
            with self.subTest(path=path):
                code, headers, body = self.http(path)
                self.assertEqual(code, 200)
                self.assertTrue(headers["Content-Type"].startswith(mime))
                self.assertIn(content, body)
                self.assertEqual(headers["Cache-Control"], "no-store")
                self.assertEqual(headers["Cross-Origin-Resource-Policy"], "same-origin")
                self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
                self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
                code, head, body = self.http(path, method="HEAD")
                self.assertEqual(code, 200)
                self.assertEqual(head["Content-Length"], headers["Content-Length"])
                self.assertEqual(body, b"")

    def test_assets_reject_foreign_origins_and_hosts_and_unlisted_routes(self):
        for path in ("/", "/dashboard.css", "/dashboard.js"):
            for headers in ({"Host": "foreign.example"}, {"Origin": "http://foreign.example"}):
                code, _, body = self.http(path, headers=headers)
                self.assertEqual(code, 403)
                self.assertEqual(body, b'{"error": "forbidden"}')
        for path in ("/dashboard/../server.py", "/dashboard/../snapshot.py", "/%2e%2e/server.py"):
            code, _, _ = self.http(path)
            self.assertEqual(code, 404)
