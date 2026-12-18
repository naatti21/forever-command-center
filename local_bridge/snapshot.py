"""Validate schema 2 and publish a coherent, last-known-good snapshot."""

import math
import os
import stat
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from .saved_variables import MAX_FILE_BYTES, parse_saved_variables


class SnapshotError(ValueError):
    """A parsed file does not conform to the supported FCC snapshot schema."""


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _nonnegative(value):
    return (type(value) is int or (type(value) is float and math.isfinite(value))) and value >= 0


def _integer(value, low=1, high=2**31 - 1):
    return type(value) is int and low <= value <= high


def _talents(entries):
    if entries == {}:
        return []
    if not isinstance(entries, list) or len(entries) > 200:
        raise SnapshotError("Invalid talents")
    seen = set()
    for entry in entries:
        if (not isinstance(entry, dict) or not _integer(entry.get("nodeID"))
                or not _integer(entry.get("spellID")) or not _integer(entry.get("rank"), 1, 100)
                or entry["nodeID"] in seen or set(entry) - {"nodeID", "spellID", "rank", "name"}):
            raise SnapshotError("Invalid talent entry")
        _optional(entry, "name", lambda v: isinstance(v, str) and len(v) <= 256)
        seen.add(entry["nodeID"])
    return entries


def _equipment(entries):
    if not isinstance(entries, list) or len(entries) > 19:
        raise SnapshotError("Invalid equipment")
    slots, output = set(), []
    for item in entries:
        if not isinstance(item, dict):
            raise SnapshotError("Invalid equipment item")
        slot, iid = item.get("slot"), item.get("itemID")
        if not _integer(slot, 1, 19) or slot in slots or not _integer(iid):
            raise SnapshotError("Invalid item ID or slot")
        slots.add(slot)
        _optional(item, "link", lambda v: isinstance(v, str) and len(v) <= 1024)
        _optional(item, "enchantID", lambda v: _integer(v, 0))
        _optional(item, "suffixID", lambda v: _integer(v, -2**31))
        output.append({k: item[k] for k in ("slot", "itemID", "link", "enchantID", "suffixID") if k in item})
    return output


def _optional(row, field, valid):
    value = row.get(field)
    if value is not None and not valid(value):
        raise SnapshotError(f"Invalid {field} field.")
    return value


def _profession_rows(value):
    if value is None:
        return None
    if value == {}:
        return []
    if not isinstance(value, list):
        raise SnapshotError("Expected a professions array.")
    result = []
    for row in value:
        if not isinstance(row, dict):
            raise SnapshotError("Expected a profession record.")
        name, rank, max_rank = row.get("name"), row.get("rank"), row.get("maxRank")
        if not _text(name) or not _nonnegative(rank) or not _nonnegative(max_rank):
            raise SnapshotError("Invalid profession record.")
        result.append({
            "name": name,
            "rank": rank,
            "maxRank": max_rank,
            "skillLineID": _optional(row, "skillLineID", _nonnegative),
        })
    return result


_LEGACY_TREES = {"Adventure", "Professions", "Resourcefulness"}


def _legacy_observation(value):
    """Preserve native booleans; absent evidence is not an incomplete challenge."""
    def rows(raw, limit):
        if raw == {}:
            return []
        if not isinstance(raw, list) or len(raw) > limit or any(not isinstance(row, dict) for row in raw):
            raise SnapshotError("Invalid Legacy rows.")
        return raw

    def unique(records, key, high):
        seen = set()
        for row in records:
            field = row.get(key)
            if not _integer(field, 1, high) or field in seen:
                raise SnapshotError("Invalid or duplicate Legacy ID.")
            seen.add(field)

    def label(v):
        return _text(v) and len(v) <= 240

    if (not isinstance(value, dict) or set(value) - {"capturedAt", "hardcore", "challenges", "allocations", "challengeCapturedAt", "allocationCapturedAt", "pointBudget"}
            or not _integer(value.get("capturedAt"), 1, 2**53-1)):
        raise SnapshotError("Invalid Legacy observation.")
    _optional(value, "hardcore", lambda v: type(v) is bool)
    for field in ("challengeCapturedAt", "allocationCapturedAt"):
        _optional(value, field, lambda v: _integer(v, 1, value["capturedAt"]))
    _optional(value, "pointBudget", lambda v: _integer(v,0,100))
    result = {k: value[k] for k in ("capturedAt", "hardcore", "challengeCapturedAt", "allocationCapturedAt", "pointBudget") if k in value}
    if "challenges" in value:
        challenges = rows(value["challenges"], 120)
        unique(challenges, "id", 2**31-1)
        result["challenges"] = []
        for challenge in challenges:
            if (set(challenge) - {"id", "name", "category", "points", "complete", "earnedHere", "criteria"}
                    or not _integer(challenge.get("points"), 1, 100) or not label(challenge.get("name"))):
                raise SnapshotError("Invalid Legacy challenge.")
            _optional(challenge, "category", label)
            for key in ("complete", "earnedHere"):
                _optional(challenge, key, lambda v: type(v) is bool)
            challenge = dict(challenge)
            if "criteria" in challenge:
                criteria = rows(challenge["criteria"], 100)
                unique(criteria, "index", 100)
                for criterion in criteria:
                    if set(criterion) - {"index", "name", "id", "assetID", "complete"}:
                        raise SnapshotError("Invalid Legacy criterion.")
                    _optional(criterion, "name", label)
                    _optional(criterion, "complete", lambda v: type(v) is bool)
                    for key in ("id", "assetID"):
                        _optional(criterion, key, _integer)
                challenge["criteria"] = criteria
            result["challenges"].append(challenge)
    if "allocations" in value:
        allocations = rows(value["allocations"], 100)
        unique(allocations, "nodeID", 2**31-1)
        for allocation in allocations:
            tree = allocation.get("tree")
            if (set(allocation) - {"tree", "nodeID", "rank", "name", "spellID"}
                    or not isinstance(tree, str) or tree not in _LEGACY_TREES
                    or not _integer(allocation.get("rank"), 1, 100)):
                raise SnapshotError("Invalid Legacy allocation.")
            _optional(allocation, "name", label)
            _optional(allocation, "spellID", _integer)
        result["allocations"] = allocations
    return result


def _inventory(value):
    """Bags or bank capture; None (dropped) when malformed so one bad field never hides a character."""
    if not isinstance(value, dict) or not isinstance(value.get("items", []), (list, dict)):
        return None
    items = [] if value.get("items") in ({}, None) else value["items"]
    if not isinstance(items, list) or len(items) > 300:
        return None
    clean = []
    for item in items:
        if not isinstance(item, dict) or not _integer(item.get("id")) or not _integer(item.get("count")):
            return None
        entry = {"id": int(item["id"]), "count": int(item["count"])}
        if _text(item.get("name")) and len(item["name"]) <= 120:
            entry["name"] = item["name"]
        clean.append(entry)
    result = {"items": clean}
    for field in ("capturedAt", "used", "slots"):
        if _nonnegative(value.get(field)):
            result[field] = int(value[field])
    return result


def _recipes(value):
    """Last recipe list per profession; None when malformed."""
    if not isinstance(value, dict) or len(value) > 12:
        return None
    result = {}
    for name, entry in value.items():
        if not _text(name) or len(name) > 60 or not isinstance(entry, dict):
            return None
        rows = [] if entry.get("recipes") in ({}, None) else entry["recipes"]
        if not isinstance(rows, list) or len(rows) > 400:
            return None
        recipes = []
        for r in rows:
            if (not isinstance(r, dict) or not _text(r.get("name")) or len(r["name"]) > 120
                    or r.get("difficulty") not in ("optimal", "medium", "easy", "trivial")
                    or not _nonnegative(r.get("available", 0))):
                return None
            recipes.append({"name": r["name"], "difficulty": r["difficulty"], "available": int(r.get("available", 0))})
        clean = {"recipes": recipes}
        for field in ("capturedAt", "rank", "maxRank"):
            if _nonnegative(entry.get(field)):
                clean[field] = int(entry[field])
        result[name] = clean
    return result


def _character(key, row):
    if not isinstance(row, dict):
        raise SnapshotError("Expected a character record.")
    first, surname, name = row.get("firstName"), row.get("surname"), row.get("name")
    if not _text(first) or not _text(surname) or name != f"{first} {surname}":
        raise SnapshotError("Invalid character name.")
    legacy_key = f"name:{len(first.encode('utf-8'))}:{first}{surname}"
    realm = _optional(row, "realm", lambda v: _text(v) and len(v) <= 128)
    expected = f"realm:{len(realm.encode('utf-8'))}:{realm}{legacy_key}" if realm else legacy_key
    if key != expected:
        raise SnapshotError("Character key does not match the recorded name.")
    level = row.get("level")
    if not _nonnegative(level) or level < 1 or level != int(level):
        raise SnapshotError("Invalid character level.")

    record = {"id": key, "name": name, "firstName": first, "surname": surname,
              "level": int(level)}
    for field in ("className", "classFile", "raceName", "raceFile", "faction", "professionStatus"):
        record[field] = _optional(row, field, lambda value: isinstance(value, str))
    for field in ("xp", "xpMax", "restedXP", "goldCopper", "capturedAt", "lastKnownProfessionsAt"):
        record[field] = _optional(row, field, _nonnegative)
    if record["xp"] is not None and record["xpMax"] and record["xp"] >= record["xpMax"]:
        # This can occur across a level-up or during initialization.
        record["xpStatus"] = "inconsistent"
    record["isResting"] = _optional(row, "isResting", lambda value: type(value) is bool)
    for field in ("professions", "lastKnownProfessions"):
        record[field] = _profession_rows(row.get(field))
    for field in ("realm", "gameBuild"):
        if field in row:
            record[field] = _optional(row, field, lambda v: _text(v) and len(v) <= 128)
    for field in ("equipment", "lastKnownEquipment"):
        if field in row:
            record[field] = _equipment(row[field])
    for field in ("lastKnownEquipmentAt", "lastKnownRestedXP", "lastKnownRestedXPAt"):
        if field in row:
            record[field] = _optional(row, field, _nonnegative)
    if "stats" in row:
        stats = row["stats"]
        valid_stats = {"health", "crit", "dodge", "strength", "agility", "stamina", "intellect", "spirit"}
        if not isinstance(stats, dict) or any(k not in valid_stats or not _nonnegative(v) for k,v in stats.items()):
            raise SnapshotError("Invalid stats")
        record["stats"] = stats
    if "talentStatus" in row:
        record["talentStatus"] = _optional(row, "talentStatus", lambda v: v in ("ok", "deferred", "unavailable", "incomplete"))
    for field in ("talentConfigID", "activeFormID"):
        if field in row:
            record[field] = _optional(row, field, lambda v: _integer(v, 0))
    if "talents" in row:
        record["talents"] = _talents(row["talents"])
    if "legacy" in row:
        record["legacy"] = _legacy_observation(row["legacy"])
    for field in ("bags", "bank"):
        if field in row and (inventory := _inventory(row[field])) is not None:
            record[field] = inventory
    if "recipes" in row and (recipes := _recipes(row["recipes"])) is not None:
        record["recipes"] = recipes
    if "quests" in row:
        source = [] if row["quests"] == {} else row["quests"]
        if not isinstance(source,list) or len(source)>200:
            raise SnapshotError("Invalid quest observations.")
        seen = set()
        for quest in source:
            if (not isinstance(quest,dict) or set(quest)-{"id","ready"} or not _integer(quest.get("id"))
                    or quest["id"] in seen or ("ready" in quest and type(quest["ready"]) is not bool)):
                raise SnapshotError("Invalid quest observation.")
            seen.add(quest["id"])
        record["quests"] = source
    return record


_WINDOW_STATUS = ("ok", "none", "class", "invalid", "unread", "nomatch", "noapi", "error")


def _talent_window(value):
    """What the addon saw the last time this character opened the game's talent window, or None.

    Written by TalentPlan.lua into FCCDB.talentWindow; a record that does not fit is dropped rather
    than failing the whole snapshot."""
    if not isinstance(value, dict) or value.get("status") not in _WINDOW_STATUS or not _nonnegative(value.get("seenAt")):
        return None
    out = {"status": value["status"], "seenAt": value["seenAt"]}
    for field in ("buttons", "marked", "nodes", "matched", "total", "planAt", "offPlan"):
        if field in value:
            if not _integer(value[field], 0):
                return None
            out[field] = value[field]
    for field in ("frame", "nextShown"):
        if field in value:
            if type(value[field]) is not bool:
                return None
            out[field] = value[field]
    for field, limit in (("next", 80), ("plan", 100), ("class", 16), ("gameBuild", 40), ("error", 160)):
        if field in value:
            if not isinstance(value[field], str) or len(value[field]) > limit:
                return None
            out[field] = value[field]
    return out


def normalize_snapshot(parsed: object) -> dict:
    """Map the current account-wide schema to the bridge's JSON record shape."""
    if not isinstance(parsed, dict) or parsed.get("schemaVersion") != 2:
        raise SnapshotError("Unsupported FCC schema version.")
    characters = parsed.get("characters")
    if not isinstance(characters, dict) or any(not isinstance(key, str) for key in characters):
        raise SnapshotError("Expected characters keyed by full name.")
    rows = [_character(key, characters[key]) for key in sorted(characters)]
    windows = parsed.get("talentWindow")
    if isinstance(windows, dict):
        for row in rows:
            check = _talent_window(windows.get(row["id"]))
            if check:
                row["talentWindow"] = check
    return {"schemaVersion": 2, "characters": rows}


def _signature(info):
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


@dataclass(frozen=True)
class _State:
    snapshot: dict | None = None
    issue: str | None = None
    loaded_at: str | None = None
    source_modified_at: str | None = None


class SnapshotStore:
    """Replace the in-memory snapshot only after a stable, valid read."""

    def __init__(self, path: Path, on_observation=None):
        self.path = path
        self.on_observation = on_observation
        self._refresh_lock = Lock()
        self._state_lock = Lock()
        self._state = _State()
        self._loaded_signature = None

    def _set_issue(self, issue):
        with self._state_lock:
            self._state = replace(self._state, issue=issue)

    def refresh(self) -> None:
        with self._refresh_lock:
            try:
                info = self.path.lstat()
                signature = _signature(info)
                if signature == self._loaded_signature and self._state.issue is None:
                    return
                if not stat.S_ISREG(info.st_mode):
                    self._set_issue("unreadable")
                    return
                if info.st_size > MAX_FILE_BYTES:
                    self._set_issue("invalid")
                    return
                with self.path.open("rb") as source:
                    opened_signature = _signature(os.fstat(source.fileno()))
                    raw = source.read(MAX_FILE_BYTES + 1)
                    read_signature = _signature(os.fstat(source.fileno()))
                # Windows can report different ctime values for the path and its open handle.
                if (
                    signature != _signature(self.path.lstat())
                    or opened_signature != read_signature
                    or signature[:4] != opened_signature[:4]
                ):
                    self._set_issue("changed")
                    return
            except FileNotFoundError:
                self._set_issue("missing")
                return
            except OSError:
                self._set_issue("unreadable")
                return

            try:
                if len(raw) > MAX_FILE_BYTES:
                    raise SnapshotError("SavedVariables file exceeds the bridge limit.")
                parsed = parse_saved_variables(raw.decode("utf-8"))
                payload = normalize_snapshot(parsed)
                modified_at = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
            except (OverflowError, OSError, ValueError):
                self._set_issue("invalid")
                return

            if self.on_observation:
                try:
                    self.on_observation(payload["characters"])
                except OSError:
                    self._set_issue("storage")
                    return

            with self._state_lock:
                previous = (self._state.snapshot or {}).get("characters", [])
                known = {row["id"]: row for row in previous}
                for row in payload["characters"]:
                    old = known.get(row["id"])
                    if old is None or old["capturedAt"] is None or (row["capturedAt"] is not None and row["capturedAt"] >= old["capturedAt"]):
                        known[row["id"]] = row
                payload["characters"] = sorted(known.values(), key=lambda row: row["id"])
                self._state = _State(
                    snapshot=payload,
                    loaded_at=datetime.now(timezone.utc).isoformat(),
                    source_modified_at=modified_at,
                )
            self._loaded_signature = signature

    def payload(self, *, include_snapshot: bool = True) -> dict:
        with self._state_lock:
            state = self._state
        status = "unavailable"
        if state.snapshot is not None:
            status = "stale" if state.issue else "ready"
        response = {
            "status": status,
            "issue": state.issue,
            "loadedAt": state.loaded_at,
            "sourceModifiedAt": state.source_modified_at,
        }
        if include_snapshot:
            response["snapshot"] = deepcopy(state.snapshot)
        return response
