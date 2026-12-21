import base64
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from local_bridge import drive_auth as auth


class DriveAuthTest(unittest.TestCase):
    client = dict(client_id="desktop.apps.googleusercontent.com", client_secret="sample",
                  token_uri="https://invalid.example/")
    web = "web.apps.googleusercontent.com"

    def test_opt_in_and_disconnect(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "drive.dpapi"
            source = Path(folder) / "client.json"
            source.write_text(json.dumps({"installed": self.client}), encoding="utf-8")
            with patch.object(auth, "_path", return_value=path), patch.object(auth, "_dpapi", side_effect=lambda b, _: b[::-1]), patch.object(auth, "_authorize", return_value="sample-refresh"):
                self.assertIsNone(auth.load_config())
                auth._connect(path, source, self.web, path.parent / "saved.lua")
                cfg = auth.load_config()
                self.assertEqual(cfg["webClientId"], self.web)
                self.assertRegex(cfg["channel"], "^[0-9a-f]{32}$")
                self.assertNotIn(b"sample-refresh", path.read_bytes())
                with patch("sys.argv", ["drive_auth", "disconnect"]), patch("builtins.print"):
                    auth.main()
                self.assertIsNone(auth.load_config())
                path.write_bytes(b"broken")
                self.assertIsNone(auth.load_config())

    def test_pkce_and_state_without_network(self):
        with patch.object(auth, "HTTPServer") as server, patch.object(auth.webbrowser, "open") as browser, patch.object(auth, "_token", return_value={"refresh_token": "saved"}) as exchange:
            listener = server.return_value.__enter__.return_value
            listener.server_port = 41234
            def callback():
                query = parse_qs(urlsplit(browser.call_args.args[0]).query)
                handler = server.call_args.args[1]
                req = object.__new__(handler)
                req.wfile = io.BytesIO()
                req.requestline = "GET /"
                req.request_version = "HTTP/1.1"
                req.command = "GET"
                state = "wrong" if listener.handle_request.call_count == 1 else query["state"][0]
                req.path = "/?code=attempt" + str(listener.handle_request.call_count) + "&state=" + state
                req.do_GET()
            listener.handle_request.side_effect = callback
            self.assertEqual(auth._authorize(self.client), "saved")
            server.assert_called_once_with(("127.0.0.1", 0), server.call_args.args[1])
            query = parse_qs(urlsplit(browser.call_args.args[0]).query)
            self.assertEqual(query["scope"], ["https://www.googleapis.com/auth/drive.appdata"])
            self.assertEqual(query["redirect_uri"], ["http://127.0.0.1:41234/"])
            self.assertEqual(query["access_type"], ["offline"])
            self.assertEqual(exchange.call_args.kwargs["code"], "attempt2")
            verifier = exchange.call_args.kwargs["code_verifier"]
            digest = hashlib.sha256(verifier.encode()).digest()
            self.assertEqual(query["code_challenge"], [base64.urlsafe_b64encode(digest).decode().rstrip("=")])

    def test_refresh_fixed_endpoint_and_reject_broader_scope(self):
        with patch.object(auth, "build_opener") as opener:
            send = opener.return_value.open
            send.return_value = io.BytesIO(b'{"access_token":"sample-access"}')
            cfg = dict(self.client, refresh_token="sample-refresh")
            self.assertEqual(auth.access_token(cfg), "sample-access")
            request = send.call_args.args[0]
            self.assertEqual(request.full_url, "https://oauth2.googleapis.com/token")
            self.assertEqual(parse_qs(request.data.decode())["grant_type"], ["refresh_token"])
            send.return_value = io.BytesIO(b'{"access_token":"sample-access","scope":"drive"}')
            with self.assertRaises(RuntimeError):
                auth.access_token(cfg)
