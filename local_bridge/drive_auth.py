"""Opt-in Google Drive appDataFolder credentials for the current Windows user."""
import argparse
import base64
import ctypes
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import webbrowser

_SCOPE = "https://www.googleapis.com/auth/drive.appdata"
_CLIENT = r"[A-Za-z0-9_-]+\.apps\.googleusercontent\.com"


def _path():
    if os.name != "nt" or not os.environ.get("LOCALAPPDATA"):
        return None
    return Path(os.environ["LOCALAPPDATA"]) / "FCC" / "drive.dpapi"


def _dpapi(data, protect):
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]

    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.addressof(buffer))
    output = Blob()
    api = ctypes.windll.crypt32
    call = api.CryptProtectData if protect else api.CryptUnprotectData
    # CRYPTPROTECT_UI_FORBIDDEN, without CRYPTPROTECT_LOCAL_MACHINE.
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


def load_config():
    path = _path()
    if path:
        try:
            cfg = json.loads(_dpapi(path.read_bytes(), False))
            if (isinstance(cfg, dict) and re.fullmatch("[0-9a-f]{32}", cfg["channel"])
                    and re.fullmatch(_CLIENT, cfg["webClientId"]) and re.fullmatch(_CLIENT, cfg["client_id"])
                    and all(isinstance(cfg[k], str) and cfg[k] for k in ("client_secret", "refresh_token", "source"))):
                return cfg
        except (OSError, KeyError, TypeError, ValueError):
            pass
    return None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _token(client, **fields):
    body = urlencode(dict(fields, client_id=client["client_id"], client_secret=client["client_secret"]))
    request = Request("https://oauth2.googleapis.com/token", data=body.encode("ascii"))
    try:
        with build_opener(_NoRedirect()).open(request, timeout=15) as response:
            result = json.load(response)
        if (result.get("scope", _SCOPE) == _SCOPE and isinstance(result.get("access_token"), str)
                and result["access_token"]):
            return result
    except (OSError, ValueError, AttributeError):
        pass
    raise RuntimeError("Drive authorization failed. Check the connection or reconnect.")


def access_token(config):
    return _token(config, grant_type="refresh_token", refresh_token=config["refresh_token"])["access_token"]


def _authorize(client):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    code = None

    class Callback(BaseHTTPRequestHandler):
        timeout = 3

        def log_message(self, *args):
            pass  # The request line contains a one-time credential.

        def do_GET(self):
            nonlocal code
            url = urlsplit(self.path)
            params = parse_qs(url.query)
            if url.path != "/" or params.get("state") != [state]:
                self.send_error(400)
                return
            code = params.get("code", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(b"Return to FCC to check the connection. You can close this tab.")

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/"
        query = urlencode(dict(client_id=client["client_id"], redirect_uri=redirect, response_type="code",
                               scope=_SCOPE, access_type="offline", prompt="consent", state=state,
                               code_challenge=challenge, code_challenge_method="S256"))
        if not webbrowser.open("https://accounts.google.com/o/oauth2/v2/auth?" + query):
            raise RuntimeError("Browser unavailable.")
        server.timeout = 1
        deadline = time.monotonic() + 180
        while code is None and time.monotonic() < deadline:
            server.handle_request()
    if not code:
        raise RuntimeError("Authorization cancelled or expired.")
    result = _token(client, grant_type="authorization_code", code=code, code_verifier=verifier, redirect_uri=redirect)
    refresh = result.get("refresh_token")
    if not isinstance(refresh, str) or not refresh:
        raise RuntimeError("No offline access.")
    return refresh


def _connect(path, client_file, web_id, source):
    client = json.loads(client_file.read_text(encoding="utf-8"))["installed"]
    if not (re.fullmatch(_CLIENT, client["client_id"]) and re.fullmatch(_CLIENT, web_id)
            and client["client_id"] != web_id and isinstance(client["client_secret"], str) and client["client_secret"]):
        raise ValueError("Invalid OAuth clients.")
    config = dict(source=str(source), client_id=client["client_id"], client_secret=client["client_secret"],
                  channel=secrets.token_hex(16), webClientId=web_id, refresh_token=_authorize(client))
    encrypted = _dpapi(json.dumps(config).encode(), True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        temp = Path(out.name)
        try:
            out.write(encrypted)
            out.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    connect = commands.add_parser("connect")
    connect.add_argument("desktop_client_json", type=Path)
    connect.add_argument("web_client_id")
    source = connect.add_mutually_exclusive_group()
    source.add_argument("--saved-variables", type=Path)
    source.add_argument("--wow-root", type=Path)
    commands.add_parser("disconnect")
    args = parser.parse_args()
    path = _path()
    if not path:
        parser.exit(1, "Windows user storage required.\n")
    try:
        if args.action == "disconnect":
            path.unlink(missing_ok=True)
            print("Local credentials removed. Revoke access separately in your Google account.")
        else:
            from .discovery import discover_saved_variables
            source = discover_saved_variables(explicit_path=args.saved_variables, wow_root=args.wow_root)
            if not source.is_file():
                parser.exit(1, "Save a character in WoW before connecting Drive.\n")
            _connect(path, args.desktop_client_json, args.web_client_id, source)
            print("Google Drive connected.")
    except Exception:
        parser.exit(1, "Drive setup failed. Check the client settings, consent and Windows user storage.\n")


if __name__ == "__main__":
    main()
