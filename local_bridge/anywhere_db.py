"""Transactional shared plans and validated game observations."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import time
from uuid import uuid4

from .classes import GUIDES, SPECS

MAX_BODY = 262144
ID = re.compile(r"[a-zA-Z0-9._-]{1,80}\Z")
KINDS = {"profile", "account", "project"}
PROTECTED = {"constructor", "prototype", "__proto__"}
SCHEMA_VERSION = 3


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def text(value, limit, empty=False):
    return (isinstance(value, str) and len(value.encode("utf-8")) <= limit
            and (empty or bool(value.strip())) and not any((ord(c) < 32 and c != "\n") or ord(c)==127 for c in value))


def integer(value, low=0, high=2**53-1):
    return type(value) is int and low <= value <= high


def shape(value, required, optional=()):
    return isinstance(value, dict) and set(required) <= value.keys() <= set(required) | set(optional)


def valid_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None


def character(value):
    return text(value, 400) and (value.startswith("realm:") or value.startswith("name:"))


def mapping(value, validate, limit=400):
    return isinstance(value, dict) and len(value) <= limit and all(
        text(k, 500) and k not in PROTECTED and validate(k, v) for k, v in value.items())


def item_id(key):
    return re.fullmatch(r"[1-9][0-9]{0,9}", key) is not None and int(key) <= 2147483647


def profile_key(key):
    if not text(key, 500):
        return False
    try:
        parts = json.loads(key)
    except ValueError:
        return False
    return (isinstance(parts, list) and len(parts) == 3 and
            (parts[0] is None or text(parts[0], 128)) and all(text(x, 128) for x in parts[1:]))


def equipment(value):
    if value is None:
        return True
    if not shape(value, ("items",), ("observedAt",)) or not isinstance(value["items"], list) or len(value["items"]) > 19:
        return False
    if value.get("observedAt") is not None and not integer(value["observedAt"]):
        return False
    slots = set()
    for row in value["items"]:
        if not shape(row, ("slot", "itemID"), ("link", "enchantID", "suffixID")):
            return False
        if not integer(row["slot"], 1, 19) or not integer(row["itemID"], 1, 2147483647) or row["slot"] in slots:
            return False
        if not all(row.get(k) is None or integer(row[k], -2147483648, 2147483647) for k in ("enchantID", "suffixID")):
            return False
        if row.get("link") is not None and not text(row["link"], 1024):
            return False
        slots.add(row["slot"])
    return True


def valid_profile(value):
    return (shape(value, ("role","items","prices","decisions"), ("materials","savedEquipment","agentAnalysis","equipmentSets","comparison","statWeights","gearSpec","talentPlans","guide"))
            and value["role"] in ("cat","bear")  # Druid research role; other specs use statWeights keys
            and mapping(value["items"], lambda k,v: item_id(k) and v in ("Unknown","Owned","Equipped","Target","In progress","Skip"))
            and mapping(value["prices"], lambda k,v: integer(v))
            and mapping(value["decisions"], lambda k,v: v in ("accepted","dismissed","later"))
            and mapping(value.get("materials", {}), lambda k,v: integer(v, 0, 1000000))
            and equipment(value.get("savedEquipment"))
            and mapping(value.get("equipmentSets",{}),lambda k,v:text(k,100) and equipment(v),12)
            and valid_comparison(value.get("comparison",{}))
            and valid_stat_weights(value.get("statWeights",{}))
            and ("gearSpec" not in value or (isinstance(value["gearSpec"], str)
                 and value["gearSpec"] in value.get("statWeights", {})))
            and ("guide" not in value or (isinstance(value["guide"], str) and value["guide"] in GUIDES))
            and valid_talent_plans(value.get("talentPlans",{}))
            and ("agentAnalysis" not in value or (shape(value["agentAnalysis"], ("analysis",), ("confidence","receivedAt"))
                 and all(text(v, 20000 if k == "analysis" else 80, True) for k,v in value["agentAnalysis"].items()))))


TALENT_CLASSES = ("DRUID","HUNTER","MAGE","PALADIN","PRIEST","ROGUE","SHAMAN","WARLOCK","WARRIOR")
TALENT_STRING = re.compile(r"[0-5]{0,30}(-[0-5]{0,30}){0,2}\Z")


def valid_talent_plans(value):
    """{"<CLASS>": {"talents": "050022-5220...-055", "label": text, "savedAt": unix time}} from the Talents page."""
    return mapping(value, lambda k, v: k in TALENT_CLASSES and shape(v, ("talents",), ("label", "savedAt"))
                   and isinstance(v["talents"], str) and bool(TALENT_STRING.match(v["talents"]))
                   and text(v.get("label", ""), 120, True) and ("savedAt" not in v or integer(v["savedAt"])), 9)


def valid_stat_weights(value):
    """{"<spec id>": {"w": {"<stat index>": weight}, "label": text, "at": unix time}}"""
    def weight(k, v):
        return (isinstance(k, str) and k.isdigit() and int(k) < 43 and type(v) in (int, float)
                and math.isfinite(v) and -100 <= v <= 100)

    def scale(spec, entry):
        # Unscoped scales remain readable for old devices but no longer drive scores.
        if spec not in SPECS or not shape(entry, ("w", "at"), ("label", "scope")):
            return False
        if "scope" in entry:
            scope = entry["scope"]
            if not (shape(scope, ("character", "classFile", "level", "spec", "job"))
                    and character(scope["character"]) and scope["classFile"] == SPECS[spec][0]
                    and scope["level"] == 60 and scope["spec"] == spec
                    and valid_id(scope["job"])):
                return False
        return (mapping(entry["w"], weight, 40) and integer(entry["at"])
                and text(entry.get("label", ""), 120, True))
    return mapping(value, scale, 4)


def valid_comparison(value):
    def bounded_range(v):
        return isinstance(v,list) and len(v)==2 and all(integer(n,0,10000000) for n in v) and v[0]<=v[1]

    def duration(v):
        return "minutes" not in v or bounded_range(v["minutes"])

    if not shape(value,(),("killXPPerHour","dungeons","crafting","reputation")):
        return False
    if "killXPPerHour" in value and not bounded_range(value["killXPPerHour"]):
        return False
    if not mapping(value.get("dungeons",{}),lambda k,v: text(k,80) and shape(v,(),("minutes","access","includesQueue"))
            and duration(v) and v.get("access") in (None,"confirmed","unavailable")
            and type(v.get("includesQueue",False)) is bool,30):
        return False
    if "crafting" in value:
        entry=value["crafting"]
        if not (shape(entry,("label","profession","skill","complete"),("materialsKnown","minutes")) and duration(entry)
                and text(entry["label"],100) and text(entry["profession"],80) and integer(entry["skill"],1,1000)
                and entry["complete"] is False and type(entry.get("materialsKnown",False)) is bool):
            return False
    if "reputation" in value:
        entry=value["reputation"]
        if not (shape(entry,("label","remaining","complete"),("minutes",)) and duration(entry)
                and text(entry["label"],100) and integer(entry["remaining"],1,10000000) and entry["complete"] is False):
            return False
    return True


def valid_entity(kind, key, value):
    if kind == "profile":
        if not profile_key(key) or not valid_profile(value):
            return False
        realm, first, surname = json.loads(key)
        owner = f"name:{len(first.encode('utf-8'))}:{first}{surname}"
        if realm:
            owner = f"realm:{len(realm.encode('utf-8'))}:{realm}{owner}"
        return all("scope" not in entry or entry["scope"]["character"] == owner
                   for entry in value.get("statWeights", {}).values())
    if kind == "account":
        return key == "personal" and shape(value, ("notes","professions"), ("created",)) and text(value["notes"], 4000, True) and mapping(
            value["professions"], lambda k,v: re.fullmatch("[A-Z]+", k) and text(v, 200), 12) and mapping(
            value.get("created",{}), lambda k,v: re.fullmatch("[A-Z]+",k) and type(v) is bool,12)
    if kind == "project":
        return valid_id(key) and shape(value, ("characterId","label","materials","notes")) and character(
            value["characterId"]) and text(value["label"], 180) and text(value["notes"], 1000, True) and mapping(
            value["materials"], lambda k,v: integer(v, 0, 1000000), 40)
    return False


class Conflict(ValueError):
    def __init__(self, value):
        self.current = value
        super().__init__("The server has a newer revision.")


SCHEMA_V1 = (
    "CREATE TABLE meta (name TEXT PRIMARY KEY, value TEXT NOT NULL)",
    "CREATE TABLE changes (revision INTEGER PRIMARY KEY AUTOINCREMENT, domain TEXT NOT NULL, object_key TEXT NOT NULL)",
    """CREATE TABLE entities (kind TEXT, object_key TEXT, revision INTEGER NOT NULL, body TEXT NOT NULL,
        PRIMARY KEY(kind, object_key))""",
    "CREATE TABLE operations (op TEXT PRIMARY KEY, digest TEXT NOT NULL, result TEXT NOT NULL)",
    """CREATE TABLE observations (id TEXT, captured REAL, revision INTEGER NOT NULL, body TEXT NOT NULL,
        PRIMARY KEY(id, captured))""",
    "CREATE TABLE legacy_history (digest TEXT PRIMARY KEY, body TEXT NOT NULL)",
    "CREATE TABLE addon_events (event_id TEXT PRIMARY KEY, status TEXT NOT NULL, body TEXT NOT NULL)",
    "CREATE TABLE research_versions (version TEXT PRIMARY KEY, provenance TEXT NOT NULL)",
)


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.execute("PRAGMA journal_mode=WAL")
        with self.transaction(write=True) as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                for statement in SCHEMA_V1:
                    db.execute(statement)
                db.execute("INSERT INTO meta VALUES ('generation', ?)", (uuid4().hex,))
                db.execute("PRAGMA user_version=1")
                version = 1
            if version == 1:
                db.execute("CREATE TABLE quick_notes (event_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
                db.execute("PRAGMA user_version=2")
                version = 2
            if version == 2:
                db.execute("ALTER TABLE observations RENAME TO observations_v2")
                db.execute("""CREATE TABLE observations (id TEXT, captured REAL, revision INTEGER NOT NULL,
                    body TEXT NOT NULL, PRIMARY KEY(id,captured,revision))""")
                db.execute("INSERT INTO observations SELECT * FROM observations_v2")
                db.execute("DROP TABLE observations_v2")
                db.execute("PRAGMA user_version=3")
            elif version != SCHEMA_VERSION:
                raise ValueError("This database requires a newer FCC version.")

    def connect(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        return db

    @contextmanager
    def transaction(self, write=False):
        with closing(self.connect()) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    @staticmethod
    def generation(db):
        return db.execute("SELECT value FROM meta WHERE name='generation'").fetchone()[0]

    @staticmethod
    def revision(db, domain, key):
        return db.execute("INSERT INTO changes(domain,object_key) VALUES (?,?)", (domain,key)).lastrowid

    @staticmethod
    def entity(db, kind, key):
        row = db.execute("SELECT revision,body FROM entities WHERE kind=? AND object_key=?", (kind,key)).fetchone()
        return dict(kind=kind, key=key, revision=row["revision"], value=json.loads(row["body"])) if row else None

    def put(self, db, kind, key, value):
        revision = self.revision(db,kind,key)
        db.execute("INSERT OR REPLACE INTO entities VALUES (?,?,?,?)", (kind,key,revision,encode(value)))
        return dict(kind=kind,key=key,revision=revision,value=value)

    def sync(self, after, generation):
        with self.transaction() as db:
            current = self.generation(db)
            latest = db.execute("SELECT COALESCE(MAX(revision),0) FROM changes").fetchone()[0]
            reset = generation != current or after > latest
            entities = [dict(kind=r["kind"],key=r["object_key"],revision=r["revision"],value=json.loads(r["body"]))
                        for r in db.execute("SELECT * FROM entities WHERE revision>? AND kind IN ('profile','account','project') ORDER BY revision",(0 if reset else after,))]
            return dict(version=1,generation=current,cursor=latest,reset=reset,entities=entities,
                        syncedAt=now(), observationsChanged=reset or db.execute(
                            "SELECT 1 FROM changes WHERE revision>? AND domain='observation' LIMIT 1",(after,)).fetchone() is not None)

    def retired_sessions(self):
        """Export historical data without reactivating its old synchronization protocol."""
        with self.transaction() as db:
            sessions = [dict(key=r["object_key"],revision=r["revision"],value=json.loads(r["body"]))
                        for r in db.execute("SELECT object_key,revision,body FROM entities WHERE kind='session' ORDER BY revision")]
            events = [dict(id=r["event_id"],status=r["status"],value=json.loads(r["body"]))
                      for r in db.execute("SELECT event_id,status,body FROM addon_events ORDER BY event_id")]
            notes = [dict(id=r["event_id"],value=json.loads(r["body"]))
                     for r in db.execute("SELECT event_id,body FROM quick_notes ORDER BY event_id")]
            return {"schemaVersion":1,"sessions":sessions,"events":events,"notes":notes}

    def mutate(self, op):
        if not (shape(op, ("operationId","generation","kind","key","baseRevision","value"))
                and valid_id(op["operationId"]) and valid_id(op["generation"])
                and isinstance(op["kind"],str) and op["kind"] in KINDS and integer(op["baseRevision"])
                and valid_entity(op["kind"],op["key"],op["value"])):
            raise ValueError("Invalid plan update.")
        kind,key,value = op["kind"],op["key"],op["value"]
        digest = hashlib.sha256(encode(op).encode()).hexdigest()
        with self.transaction(write=True) as db:
            if op["generation"] != self.generation(db):
                raise Conflict(self.entity(db,kind,key))
            previous = db.execute("SELECT digest,result FROM operations WHERE op=?", (op["operationId"],)).fetchone()
            if previous:
                if previous["digest"] != digest:
                    raise ValueError("Operation ID already has a different payload.")
                return json.loads(previous["result"])
            current = self.entity(db,kind,key)
            if op["baseRevision"] != (current["revision"] if current else 0):
                raise Conflict(current)
            result = self.put(db,kind,key,value)
            db.execute("INSERT INTO operations VALUES (?,?,?)", (op["operationId"],digest,encode(result)))
            return result

    def migrate_browser(self, data):
        if not shape(data, ("profiles","history")) or not mapping(data["profiles"],lambda k,v: valid_entity("profile", k, v),100):
            raise ValueError("Invalid browser backup.")
        history=data["history"]
        if not isinstance(history,list) or len(history)>200 or any(
            not shape(h,("id","capturedAt","facts")) or not profile_key(h["id"])
            or not integer(h["capturedAt"],1) or not isinstance(h["facts"],dict)
            or len(encode(h["facts"]).encode())>10000 for h in history):
            raise ValueError("Invalid browser history.")
        with self.transaction(write=True) as db:
            collisions=[key for key,v in data["profiles"].items()
                        if (row:=self.entity(db,"profile",key)) and row["value"]!=v]
            if collisions:
                raise Conflict({"profiles":collisions})
            for key, v in data["profiles"].items():
                if not self.entity(db,"profile",key):
                    self.put(db,"profile",key,v)
            for row in history:
                raw=encode(row)
                db.execute("INSERT OR IGNORE INTO legacy_history VALUES (?,?)",
                           (hashlib.sha256(raw.encode()).hexdigest(),raw))
        return {"verified":True,"profiles":len(data["profiles"]),"history":len(history)}

    def observe(self, rows):
        with self.transaction(write=True) as db:
            for row in rows:
                captured=row.get("capturedAt")
                if not captured or captured>time.time()+300:
                    continue
                key=row["id"]
                body=encode(row)
                previous=db.execute("""SELECT body FROM observations WHERE id=? AND captured=?
                    ORDER BY revision DESC LIMIT 1""",(key,captured)).fetchone()
                if previous and previous["body"]==body:
                    continue
                revision=self.revision(db,"observation",key)
                db.execute("INSERT INTO observations VALUES (?,?,?,?)",(key,captured,revision,body))

    def observations(self, history=False):
        with self.transaction() as db:
            if history:
                rows=db.execute("SELECT body FROM observations ORDER BY captured DESC,revision DESC LIMIT 200")
                observed=[json.loads(r[0]) for r in rows]
                legacy=[json.loads(r[0]) for r in db.execute("SELECT body FROM legacy_history ORDER BY rowid DESC LIMIT 200")]
                return dict(observed=observed,legacyImported=legacy)
            rows=db.execute("""SELECT body FROM (SELECT body,id, ROW_NUMBER() OVER
                (PARTITION BY id ORDER BY captured DESC,revision DESC) AS position FROM observations)
                WHERE position=1 ORDER BY id""")
            return [json.loads(r[0]) for r in rows]

    def register_research(self, version, provenance):
        with self.transaction(write=True) as db:
            db.execute("INSERT OR IGNORE INTO research_versions VALUES (?,?)",(version, encode(provenance)))

    def backup(self,destination):
        destination=Path(destination)
        if destination.exists():
            raise ValueError("Backup destination already exists.")
        with destination.open("xb"):
            pass
        try:
            with closing(self.connect()) as source, closing(sqlite3.connect(destination)) as target:
                source.backup(target)
                if target.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise ValueError("Backup integrity check failed.")
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
