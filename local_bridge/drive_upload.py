"""Opt-in, single-writer Drive backup of the phone's character view."""
import http.client
import json
from pathlib import Path
import re
import secrets
import threading
import time
from datetime import datetime
from urllib.parse import urlencode

_lock = threading.Lock()
_status = dict(state="starting", uploadedAt=None, channel=None, webClientId=None, fileId=None)
_FILES = "/drive/v3/files"
_LIMIT = 512 * 1024


def status():
    with _lock:
        return _status.copy()


def _publish(state, config=None, uploaded=None, file_id=None):
    config = config or {}
    with _lock:
        _status.update(state=state, uploadedAt=uploaded, fileId=file_id, channel=config.get("channel"),
                       webClientId=config.get("webClientId"))


def _view(channel, rows):
    characters = []
    for row in rows:
        if not row.get("capturedAt") or not row.get("classFile"):
            continue
        entry = {k: row[k] for k in ("id", "name", "classFile", "level", "capturedAt")}
        entry["equipment"] = sorted(
            ({"slot": i["slot"], "itemID": i["itemID"]} for i in row.get("equipment") or []),
            key=lambda i: i["slot"])
        characters.append(entry)
    if len(characters) > 200:
        raise ValueError("Too many characters")
    return dict(version=1, channel=channel, characters=sorted(characters, key=lambda c: c["id"]))


def _request(token, method, path, body=None, mime="application/json"):
    # Fixed origin, no redirects or automatic retries of non-idempotent creates.
    conn = http.client.HTTPSConnection("www.googleapis.com", timeout=12)
    try:
        conn.request(method, path, body, {"Authorization": "Bearer " + token, "Content-Type": mime})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError("Drive request failed")
        raw = response.read(_LIMIT + 1)
        if len(raw) > _LIMIT:
            raise ValueError("Drive response too large")
        return json.loads(raw)
    finally:
        conn.close()


def _timestamp(metadata):
    if not re.fullmatch("[A-Za-z0-9_-]+", metadata["id"]):
        raise ValueError("Invalid file ID")
    return metadata["id"], int(datetime.fromisoformat(metadata["modifiedTime"].replace("Z", "+00:00")).timestamp())


def _sync(config, view):
    from . import drive_auth

    channel = config["channel"]
    if not re.fullmatch("[0-9a-f]{32}", channel) or channel != view["channel"]:
        raise ValueError("Invalid channel")
    token = drive_auth.access_token(config)
    name = f"fcc-{channel}.json"
    query = urlencode({"spaces": "appDataFolder", "q": f"name = '{name}' and trashed = false",
                       "fields": "nextPageToken,incompleteSearch,files(id,modifiedTime)"})
    listing = _request(token, "GET", _FILES + "?" + query)
    files = listing["files"]
    if listing.get("nextPageToken") or listing.get("incompleteSearch") or len(files) > 1:
        raise ValueError("Ambiguous backup")
    if files:
        file_id = files[0]["id"]
        if not re.fullmatch("[A-Za-z0-9_-]+", file_id):
            raise ValueError("Invalid file ID")
        path = _FILES + "/" + file_id
        old = _request(token, "GET", path + "?alt=media")
        if old != _view(channel, old["characters"]):
            raise ValueError("Unexpected backup format")
        # A partial or older SavedVariables read must not roll back another alt.
        known = {c["id"]: c for c in old["characters"]}
        for row in view["characters"]:
            prior = known.get(row["id"])
            if prior is None or row["capturedAt"] >= prior["capturedAt"]:
                known[row["id"]] = row
        view = _view(channel, known.values())
        if old == view:
            return _timestamp(files[0])
    data = json.dumps(view, separators=(",", ":"), allow_nan=False).encode()
    if len(data) > _LIMIT:
        raise ValueError("Backup too large")
    if drive_auth.load_config() != config:
        raise ValueError("Backup configuration changed")
    if files:
        result = _request(token, "PATCH", "/upload" + path + "?uploadType=media&fields=id,modifiedTime", data)
    else:
        boundary = secrets.token_hex(24)
        marker = b"--" + boundary.encode()
        part = marker + b"\r\nContent-Type: application/json\r\n\r\n"
        meta = json.dumps({"name": name, "parents": ["appDataFolder"], "mimeType": "application/json"}).encode()
        body = part + meta + b"\r\n" + part + data + b"\r\n" + marker + b"--\r\n"
        result = _request(token, "POST", "/upload" + _FILES + "?uploadType=multipart&fields=id,modifiedTime",
                          body, "multipart/related; boundary=" + boundary)
    return _timestamp(result)


def run(stop, store):
    from . import drive_auth

    config = last = pending = uploaded = file_id = None
    first = changed = retry = 0
    delay = 5
    while not stop.is_set():
        try:
            current = drive_auth.load_config()
            # Bind consent to one canonical SavedVariables path. Test bridges and
            # other accounts must not reuse the current Windows user's grant.
            if current and Path(current["source"]) != store.path:
                current = None
            now = time.monotonic()
            if current != config:
                config, last, pending, uploaded, file_id = current, None, None, None, None
                retry, delay = 0, 5
            if not config:
                _publish("disabled")
            elif now >= retry:
                payload = store.payload()
                rows = payload["snapshot"]["characters"] if payload["status"] == "ready" else []
                view = _view(config["channel"], rows)
                if not rows or not view["characters"]:
                    pending = None
                    _publish("waiting", config, uploaded, file_id)
                elif view == last:
                    pending = None
                    _publish("uploaded", config, uploaded, file_id)
                else:
                    if pending is None:
                        first = now
                    if pending != view:
                        changed, pending = now, view
                    _publish("pending", config, uploaded, file_id)
                    if now >= min(changed + 1, first + 3):
                        file_id, uploaded = _sync(config, view)
                        last, pending, delay = view, None, 5
                        _publish("uploaded", config, uploaded, file_id)
        except Exception:
            # Never include OAuth responses, credentials or character data in status/logs.
            _publish("error", config, uploaded, file_id)
            last = None
            retry = time.monotonic() + delay
            delay = min(300, delay * 2)
        stop.wait(1 if config else 2)
