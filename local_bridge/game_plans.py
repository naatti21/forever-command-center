"""Hand the Talents page's saved plans to the addon without copy and paste.

The addon folder ships AppPlans.lua (listed in the TOC, empty). The bridge rewrites it from the shared
profiles whenever a saved plan changes; the game reads it at login and on the addon's Sync reload.
The file holds data only: every string is checked against a strict pattern and written with decimal
escapes for anything outside printable ASCII, so nothing from a profile can become Lua code.
"""

import json
import os
import re
from pathlib import Path

from .updater import addon_version
from .anywhere_db import TALENT_CLASSES, TALENT_STRING
from .classes import GUIDES

FILE_NAME = "AppPlans.lua"
ADDON_FOLDER = "ForeverCommandCenter"
MAX_PLANS = 200
HEADER = (
    "-- Talent plans from the FCC desktop app. The app rewrites this file when a plan is saved on its\n"
    "-- Talents page; the game reads it at login and when the FCC Sync button reloads the interface.\n"
    "-- Data only: one table of plain strings and numbers.\n"
    "local _, ns = ...\n"
)


def _lua_string(text):
    out = []
    for byte in text.encode("utf-8"):
        char = chr(byte)
        out.append(char if 32 <= byte < 127 and char not in '"\\' else f"\\{byte:03d}")
    return '"' + "".join(out) + '"'


def character_keys(profile_key):
    """The addon's FCCDB character keys for a profile key ('["Realm","First","Surname"]').

    Same rule as snapshot._character and the addon: name:<bytes of first>:<first><surname>, with
    realm:<bytes>:<realm> in front when the realm is known. Returns [] for a key that does not parse."""
    try:
        realm, first, surname = json.loads(profile_key)
    except (ValueError, TypeError):
        return []
    if not all(isinstance(x, str) and x for x in (first, surname)) or (realm is not None and not (isinstance(realm, str) and realm)):
        return []
    name = f"name:{len(first.encode('utf-8'))}:{first}{surname}"
    # A profile with a realm gets only its realm key: a same-named character on another realm must
    # never match it through the shorter legacy key.
    return [f"realm:{len(realm.encode('utf-8'))}:{realm}{name}"] if realm else [name]


def plans_from_profiles(profiles):
    """[(key, class, talents, label, savedAt)] for every saved plan, newest first, at most MAX_PLANS."""
    out = []
    for profile_key, profile in profiles.items():
        plans = profile.get("talentPlans") if isinstance(profile, dict) else None
        if not isinstance(plans, dict):
            continue
        keys = character_keys(profile_key)
        for cls, plan in plans.items():
            if cls not in TALENT_CLASSES or not isinstance(plan, dict):
                continue
            talents, saved = plan.get("talents"), plan.get("savedAt")
            if not isinstance(talents, str) or not TALENT_STRING.match(talents):
                continue
            # An emptied plan is sent too (t=""), so the addon drops the plan it had.
            talents = talents if talents.strip("-") else ""
            if type(saved) is not int or not 0 < saved < 2**31:
                continue
            label = re.sub(r"[^A-Za-z0-9 .,()'#+/&-]", " ", str(plan.get("label") or "Talent plan"))
            label = re.sub(r"\s+", " ", label).strip()[:80] or "Talent plan"
            for key in keys:
                out.append((key, cls, talents, label, saved))
    out.sort(key=lambda p: (-p[4], p[0], p[1]))
    return out[:MAX_PLANS]


def guides_from_profiles(profiles):
    """[(key, guide)] for every character whose gear build was chosen by hand on the Equipment page."""
    return sorted((key, profile["guide"]) for profile_key, profile in profiles.items()
                  if isinstance(profile, dict) and isinstance(profile.get("guide"), str) and profile["guide"] in GUIDES
                  for key in character_keys(profile_key))[:MAX_PLANS]


def render(plans, guides=()):
    lines = [HEADER, "ns.appPlans = {\n"]
    for key, cls, talents, label, saved in plans:
        lines.append(f"    {{k={_lua_string(key)}, c={_lua_string(cls)}, t={_lua_string(talents)}, "
                     f"l={_lua_string(label)}, s={saved}}},\n")
    lines.append("}\n")
    if guides:
        lines.append("ns.appGuides = {\n")
        lines += [f"    [{_lua_string(key)}] = {_lua_string(guide)},\n" for key, guide in guides]
        lines.append("}\n")
    return "".join(lines)


def addon_folder(saved_variables):
    """<client>/Interface/AddOns/ForeverCommandCenter for <client>/WTF/Account/<account>/SavedVariables/<file>."""
    try:
        client = Path(saved_variables).parents[4]
    except IndexError:
        return None
    folder = client / "Interface" / "AddOns" / ADDON_FOLDER
    return folder if (folder / f"{ADDON_FOLDER}.toc").is_file() else None


def addon_reads_plans(folder):
    """True when the installed addon's TOC loads AppPlans.lua (0.15.0 and later). An older addon is
    still installed while WoW was open during an update, and it would ignore the file."""
    try:
        toc = (Path(folder) / f"{ADDON_FOLDER}.toc").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    return any(line.strip() == FILE_NAME for line in toc.splitlines())


def write(folder, text):
    """Write AppPlans.lua when its content differs. Returns True when the file changed."""
    target = Path(folder) / FILE_NAME
    try:
        if target.read_text(encoding="ascii") == text:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    temporary = target.with_name(FILE_NAME + ".tmp")
    temporary.write_text(text, encoding="ascii", newline="\n")
    os.replace(temporary, target)
    return True


class GamePlans:
    """Keeps AppPlans.lua in step with the saved plans; status() feeds the Talents page."""

    def __init__(self, database, saved_variables):
        self.database = database
        self.saved_variables = saved_variables
        self.state = {"status": "waiting", "plans": 0, "writtenAt": None}

    def profiles(self):
        with self.database.transaction() as db:
            rows = db.execute("SELECT object_key, body FROM entities WHERE kind='profile'").fetchall()
        return {row["object_key"]: json.loads(row["body"]) for row in rows}

    def refresh(self, now):
        folder = addon_folder(self.saved_variables)
        if folder is None:
            self.state = {"plans": 0, "writtenAt": None, "status": "no-addon"}
            return self.state
        if not addon_reads_plans(folder):
            self.state = {"plans": 0, "writtenAt": None, "status": "addon-update"}
            return self.state
        try:
            profiles = self.profiles()
            plans = plans_from_profiles(profiles)
            changed = write(folder, render(plans, guides_from_profiles(profiles)))
        except (OSError, ValueError):
            self.state = {"plans": 0, "writtenAt": None, "status": "error"}
            return self.state
        self.state = {"status": "ready", "plans": len(plans),
                      "receipts": [[key, cls, talents, saved] for key, cls, talents, _, saved in plans],
                      "writtenAt": now if changed else self.state.get("writtenAt")}
        return self.state

    def status(self):
        result = dict(self.state)
        folder = addon_folder(self.saved_variables)
        version = addon_version(folder) if folder else None
        if version and re.fullmatch(r"[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}", version):
            result["installedVersion"] = version
        return result
