"""Bounded FCCSESSION1 export. No executable payloads."""
from .anywhere_db import character, integer, valid_id, valid_session

STATUS_CODE = {"pending":"p", "done":"d", "deferred":"f"}
KIND_CODE = {"gear":"g", "dungeon":"d", "profession":"r", "checklist":"c"}


def export_session(entity, generation):
    s=entity["value"]
    if not valid_session(s) or not valid_id(entity["key"]) or not integer(entity["revision"],1) or not valid_id(generation):
        raise ValueError("Invalid session.")
    if not s["characterId"].startswith("realm:"):
        raise ValueError("A realm-qualified character is required for addon export.")
    def hextext(v):
        return v.encode("utf-8").hex()
    fields=[entity["key"], str(entity["revision"]), hextext(s["characterId"]), str(s["minutes"]),
            hextext(s["objective"]), hextext(s["researchVersion"]), hextext(s.get("notes","")),generation]
    for t in s["tasks"]:
        fields.append(",".join((t["id"], KIND_CODE[t["kind"]], STATUS_CODE[t["status"]], str(t.get("itemId") or 0),
                                hextext(t["label"]), hextext(t.get("note","")))))
    body=";".join(fields)
    checksum=1
    for byte in body.encode("ascii"):
        checksum=(checksum*33+byte)%65521
    return f"FCCSESSION1:{checksum}:{body}"
