"""Transactional shared plans and validated game observations."""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
from uuid import uuid4

MAX_BODY = 262144
ID = re.compile(r"[a-zA-Z0-9._-]{1,80}\Z")
KINDS = {"profile", "account", "project", "session"}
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
    return (shape(value, ("role","items","prices","decisions"), ("materials","savedEquipment","agentAnalysis","equipmentSets"))
            and value["role"] in ("cat","bear")
            and mapping(value["items"], lambda k,v: item_id(k) and v in ("Unknown","Owned","Equipped","Target","In progress","Skip"))
            and mapping(value["prices"], lambda k,v: integer(v))
            and mapping(value["decisions"], lambda k,v: v in ("accepted","dismissed","later"))
            and mapping(value.get("materials", {}), lambda k,v: integer(v, 0, 1000000))
            and equipment(value.get("savedEquipment"))
            and mapping(value.get("equipmentSets",{}),lambda k,v:text(k,100) and equipment(v),12)
            and ("agentAnalysis" not in value or (shape(value["agentAnalysis"], ("analysis",), ("confidence","receivedAt"))
                 and all(text(v, 20000 if k == "analysis" else 80, True) for k,v in value["agentAnalysis"].items()))))


def valid_session(value):
    if not (shape(value, ("characterId","objective","minutes","tasks","researchVersion"), ("notes",))
            and character(value["characterId"]) and text(value["objective"], 200)
            and integer(value["minutes"], 1, 1440)
            and text(value["researchVersion"], 64) and text(value.get("notes", ""), 400, True)
            and isinstance(value["tasks"], list) and len(value["tasks"]) <= 12):
        return False
    ids = set()
    for task in value["tasks"]:
        if not (shape(task, ("id","label","status","kind"), ("itemId","note")) and valid_id(task["id"])
                and task["id"] not in ids and text(task["label"], 180) and task["status"] in ("pending","done","deferred")
                and task["kind"] in ("gear","dungeon","profession","checklist")
                and text(task.get("note", ""), 240, True)
                and (task.get("itemId") is None or integer(task["itemId"], 1, 2147483647))):
            return False
        ids.add(task["id"])
    return True


def valid_entity(kind, key, value):
    if kind == "profile":
        return profile_key(key) and valid_profile(value)
    if kind == "session":
        return valid_id(key) and valid_session(value)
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
                        for r in db.execute("SELECT * FROM entities WHERE revision>? ORDER BY revision",(0 if reset else after,))]
            return dict(version=1,generation=current,cursor=latest,reset=reset,entities=entities,
                        syncedAt=now(), observationsChanged=reset or db.execute(
                            "SELECT 1 FROM changes WHERE revision>? AND domain='observation' LIMIT 1",(after,)).fetchone() is not None)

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
            if kind == "session" and current and value["characterId"] != current["value"]["characterId"]:
                raise ValueError("Session character is immutable.")
            result = self.put(db,kind,key,value)
            db.execute("INSERT INTO operations VALUES (?,?,?)", (op["operationId"],digest,encode(result)))
            return result

    def migrate_browser(self, data):
        if not shape(data, ("profiles","history")) or not mapping(data["profiles"],lambda k,v: profile_key(k) and valid_profile(v),100):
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

    def record_notes(self, entries, known_characters):
        if not isinstance(entries,dict) or len(entries)>80:
            return
        with self.transaction(write=True) as db:
            for key, row in entries.items():
                if (valid_id(key) and shape(row,("characterId","note","at"),("sessionId",))
                        and character(row["characterId"]) and row["characterId"] in known_characters
                        and text(row["note"],240) and integer(row["at"],1,int(time.time())+300)
                        and ("sessionId" not in row or valid_id(row["sessionId"]))):
                    db.execute("INSERT OR IGNORE INTO quick_notes VALUES (?,?)",(key,encode(row)))

    def quick_notes(self):
        with self.transaction() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT body FROM quick_notes ORDER BY event_id DESC LIMIT 100")]

    def record_progress(self, entries, known_characters):
        if not isinstance(entries, dict) or len(entries) > 160:
            return
        fields=("sessionId","characterId","revision","generation","taskId","label","baseStatus","baseNote","status","note","at")
        with self.transaction(write=True) as db:
            for event_id,event in sorted(entries.items(),key=lambda i:str(i[0])):
                if not (valid_id(event_id) and shape(event,fields) and valid_id(event["sessionId"])
                        and valid_id(event["taskId"]) and valid_id(event["generation"]) and character(event["characterId"])
                        and event["characterId"] in known_characters and integer(event["revision"],1)
                        and text(event["label"],180) and event["baseStatus"] in ("pending","done","deferred") and event["status"] in ("pending","done","deferred")
                        and text(event["baseNote"],240,True) and text(event["note"],240,True)
                        and integer(event["at"],1,int(time.time())+300)):
                    continue
                if db.execute("SELECT 1 FROM addon_events WHERE event_id=?",(event_id,)).fetchone():
                    continue
                row=self.entity(db,"session",event["sessionId"])
                state="conflict"
                if (row and self.generation(db)==event["generation"] and row["value"]["characterId"]==event["characterId"]
                        and row["revision"]>=event["revision"]):
                    for t in row["value"]["tasks"]:
                        if t["id"]!=event["taskId"] or t["label"]!=event["label"]:
                            continue
                        before=(event["baseStatus"],event["baseNote"])
                        after=(event["status"],event["note"])
                        actual=(t["status"],t.get("note",""))
                        if actual==after:
                            state="applied"
                        elif actual==before:
                            t.update(status=event["status"],note=event["note"])
                            self.put(db,"session",row["key"],row["value"])
                            state="applied"
                        break
                db.execute("INSERT INTO addon_events VALUES (?,?,?)",(event_id,state,encode(event)))

    def progress_conflicts(self):
        with self.transaction() as db:
            return [dict(id=r["event_id"],event=json.loads(r["body"])) for r in db.execute(
                "SELECT event_id,body FROM addon_events WHERE status='conflict' ORDER BY rowid DESC LIMIT 50")]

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
