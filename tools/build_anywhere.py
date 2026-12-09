"""Build the active v0.3 Research Pack with an independent Mission 007 candidate overlay."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def pack(name, source):
    out = ROOT/"dist"/name
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        for path in sorted(source.glob("*")):
            if path.is_file():
                info=ZipInfo(f"{source.name}/{path.name}",(2026,12,6,0,0,0))
                info.compress_type=ZIP_DEFLATED
                z.writestr(info,path.read_bytes())
    return hashlib.sha256(out.read_bytes()).hexdigest()


def refresh_cache_version():
    dashboard=ROOT/"local_bridge/dashboard"
    research=ROOT/"research"
    manifest=json.loads((research/"manifest.json").read_text())
    paths=[dashboard/name for name in ("connected.html","connected.css","connected.js","simulation.js","unified.js","anywhere.js",
            "manifest.webmanifest","fcc-192.png","fcc-512.png","legacy-planner.html","legacy-planner.css","legacy-planner.js")]
    paths.extend(research/name for name in ("manifest.json","research-pack.json","mission-007/candidate.json","legacy-dungeons.json",*sorted(manifest["files"])))
    worker=dashboard/"sw.js"
    content=worker.read_text()
    template=re.sub(r'const version="fcc-anywhere-[^"]+";', 'const version="<CACHE_VERSION>";',content,count=1)
    if template==content:
        raise ValueError("Missing versioned service worker.")
    digest=hashlib.sha256(template.encode())
    for path in paths:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    worker.write_text(template.replace("<CACHE_VERSION>","fcc-anywhere-0.4.0-"+digest.hexdigest()[:16]),encoding="utf-8")


LEGACY_BEGIN="-- BEGIN GENERATED legacy-dungeons (tools/build_anywhere.py from research/legacy-dungeons.json)\n"
LEGACY_END="-- END GENERATED legacy-dungeons\n"


def legacy_dungeon_lua():
    """Lua table mirroring research/legacy-dungeons.json for the addon."""
    data=json.loads((ROOT/"research/legacy-dungeons.json").read_text(encoding="utf-8"))
    def text(value):
        return json.dumps(value,ensure_ascii=False)
    lines=["ns.legacyDungeonData = {"]
    for row in data["dungeons"]:
        if not (isinstance(row["low"],int) and isinstance(row["high"],int) and 1<=row["low"]<=row["high"]<=60):
            raise ValueError("Invalid level band for "+row["name"])
        parts=[f"name={text(row['name'])}",f"low={row['low']}",f"high={row['high']}"]
        if row.get("aliases"):
            parts.append("aliases={"+",".join(text(a) for a in row["aliases"])+"}")
        if row.get("assetIDs"):
            parts.append("assetIDs={"+",".join(str(int(i)) for i in row["assetIDs"])+"}")
        lines.append("    {"+", ".join(parts)+"},")
    lines.append("}")
    return "\n".join(lines)+"\n"


def with_legacy_dungeons(source):
    start=source.index(LEGACY_BEGIN)+len(LEGACY_BEGIN)
    end=source.index(LEGACY_END)
    return source[:start]+legacy_dungeon_lua()+source[end:]


def refresh_legacy_dungeons():
    path=ROOT/"addon/ForeverCommandCenter/Legacy.lua"
    path.write_text(with_legacy_dungeons(path.read_text(encoding="utf-8")),encoding="utf-8")


def main():
    refresh_legacy_dungeons()
    refresh_cache_version()
    research=ROOT/"research/mission-007/candidate.json"
    pack_dir=ROOT/"addon/FCCResearchPack"
    candidate=json.loads(research.read_text())
    lines=["-- Static candidate data. Active advice continues to use ResearchData.lua.",
           "if not FCCResearchPackData then return end","FCCResearchPackData.mission007Candidate = {",
           '    status = "candidate",',
           f'    version = "{candidate["researchVersion"]}",',
           f'    gameBuild = "{candidate["gameBuild"]}",',
           "    findings = {"]
    for row in candidate["findings"]:
        label = f"{row['display']} [{row['status']}]"
        lines.append("        "+json.dumps(label,ensure_ascii=False)+",")
    lines.extend(["    },","}",""])
    (pack_dir/"Mission007Candidate.lua").write_text("\n".join(lines),encoding="utf-8")
    outputs={
        "FCC-Addon-0.4.1.zip":ROOT/"addon/ForeverCommandCenter",
        "FCC-Research-Pack-2026.12.06.1-M007-Candidate.zip":pack_dir,
    }
    (ROOT/"dist/SHA256SUMS-0.4.txt").write_text("".join(
        f"{pack(name,source)}  {name}\n" for name,source in outputs.items()))


if __name__=="__main__":
    main()
