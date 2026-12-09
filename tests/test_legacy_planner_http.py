"""Read-only Legacy planner entry point and same-origin API contract."""
import http.client
import json
import threading
import unittest

from local_bridge.server import make_server


class LegacyPlannerHTTPTests(unittest.TestCase):
    def setUp(self):
        self.server = make_server(None, 0)
        self.thread = threading.Thread(target=self.server.serve_forever,
                                       kwargs={"poll_interval": 0.01}, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers=None):
        with_connection = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            with_connection.request(method, path, body, headers or {})
            response = with_connection.getresponse()
            return response.status, response.read()
        finally:
            with_connection.close()

    def post(self, payload, **overrides):
        headers = {"Origin": f"http://127.0.0.1:{self.server.server_port}",
                   "X-FCC-Request": "1", "Content-Type": "application/json", **overrides}
        return self.request("POST", "/api/v1/legacy-simulate", payload, headers)

    def test_assets_and_reputation(self):
        for path in ("/legacy-planner", "/legacy-planner.js", "/legacy-planner.css"):
            self.assertEqual(self.request("GET", path)[0], 200)
        code, result = self.post(json.dumps({"mode": "reputation", "point_budget": 10, "inputs": {
            "remaining_reputation": 22000, "reputation_per_action": 1000, "minutes_per_action": 20}}))
        self.assertEqual(code, 200, result)
        result = json.loads(result)
        self.assertEqual(result["recommended"]["diplomat"], 5)
        self.assertEqual(result["value"], 40)

    def test_rejects_bad_request_and_cross_origin(self):
        self.assertEqual(self.post('{"mode":"reputation"}', Origin="http://foreign.example")[0], 403)
        self.assertEqual(self.post('{"mode":"reputation"}', **{"X-FCC-Request": "0"})[0], 403)
        self.assertEqual(self.post('{"mode":"reputation","unknown":true}')[0], 400)
        self.assertEqual(self.post('{"mode":"reputation","point_budget":NaN}')[0], 400)
        self.assertEqual(self.post('{"mode":"reputation","point_budget":17}')[0], 400)
        self.assertEqual(self.post(" " * 8193)[0], 413)
