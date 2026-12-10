"""Write local_bridge/dashboard/gear-names.json (enchant and random-suffix names) from a WoWSims Forever db.json.

    curl -L -o /tmp/db.json https://raw.githubusercontent.com/wowsims/forever/master/assets/database/db.json
    python tools/build_gear_names.py /tmp/db.json
"""
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "local_bridge" / "dashboard" / "gear-names.json"


def nonzero(stats):
    return {str(i): v for i, v in enumerate(stats or []) if v}


def main(path):
    db = json.loads(Path(path).read_text(encoding="utf-8"))
    names = {"source": "wowsims/forever assets/database/db.json",
             # Boots and bracer enchants can share one effect, so drop the "Enchant Boots - " part.
             "enchants": {str(e["effectId"]): re.sub(r"^Enchant [^-]+ - ", "", e["name"]) for e in sorted(db["enchants"], key=lambda e: e["effectId"]) if e.get("effectId")},
             "suffixes": {str(r["id"]): r["name"] for r in sorted(db["randomSuffixes"], key=lambda r: r["id"])},
             # Suffix stats are per 10000 random-property points: value = stat * randPropPoints / 10000.
             "suffixStats": {str(r["id"]): nonzero(r.get("stats")) for r in sorted(db["randomSuffixes"], key=lambda r: r["id"]) if nonzero(r.get("stats"))},
             "enchantStats": {str(e["effectId"]): nonzero(e.get("stats")) for e in sorted(db["enchants"], key=lambda e: e["effectId"])
                              if e.get("effectId") and nonzero(e.get("stats"))}}
    OUT.write_text(json.dumps(names, indent=0, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{OUT.name}: {len(names['enchants'])} enchants, {len(names['suffixes'])} suffixes")


if __name__ == "__main__":
    main(sys.argv[1])
