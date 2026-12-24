"""Build the FCC v0.5 addon and versioned Mission 007 Research Pack."""
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT/"VERSION").read_text(encoding="utf-8").strip()


def pack(name, source):
    out = ROOT/"dist"/name
    with ZipFile(out,"w",ZIP_DEFLATED) as z:
        for path in sorted(source.rglob("*")):
            if path.is_file():
                info=ZipInfo(f"{source.name}/{path.relative_to(source).as_posix()}",(2026,12,6,0,0,0))
                info.compress_type=ZIP_DEFLATED
                z.writestr(info,path.read_bytes())
    return hashlib.sha256(out.read_bytes()).hexdigest()


def refresh_cache_version():
    dashboard=ROOT/"local_bridge/dashboard"
    shell=dashboard/"connected.html"
    html=shell.read_text(encoding="utf-8")
    shell.write_text(re.sub(r'data-fcc-version="[^"]+"', f'data-fcc-version="{VERSION}"', html, count=1), encoding="utf-8")
    research=ROOT/"research"
    manifest=json.loads((research/"manifest.json").read_text(encoding="utf-8"))
    paths=[dashboard/name for name in ("connected.html","connected.css","connected.js","drive.js","simulation.js","talent-plan.js","talent-page.js","talent-trees.json","gear-model.js","gear-catalog.json","spec-guides.json","research-page.js","unified.js","item-hover.js","anywhere.js","briefing-model.js","legacy-model.js","alts-model.js","briefing.js",
            "manifest.webmanifest","fcc-192.png","fcc-512.png","legacy-planner.html","legacy-planner.css","legacy-planner.js","flb-export.js","item-icons.jpg","item-icons.json","legacy-icons.jpg","legacy-icons.json","gear-names.json")]
    paths.extend(research/name for name in ("manifest.json","research-pack.json","mission-007/candidate.json","builds.json","legacy-dungeons.json","legacy-tree.json","legacy-route.json",*sorted(manifest["files"])))
    worker=dashboard/"sw.js"
    content=worker.read_text(encoding="utf-8")
    template=re.sub(r'const version="fcc-anywhere-[^"]+";', 'const version="<CACHE_VERSION>";',content,count=1)
    if template==content:
        raise ValueError("Missing versioned service worker.")
    digest=hashlib.sha256(template.encode())
    for path in paths:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    worker.write_text(template.replace("<CACHE_VERSION>","fcc-anywhere-"+VERSION+"-"+digest.hexdigest()[:16]),encoding="utf-8")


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


ROUTE_BEGIN="-- BEGIN GENERATED legacy-route (tools/build_anywhere.py from research/legacy-route.json)\n"
ROUTE_END="-- END GENERATED legacy-route\n"


def legacy_route_lua():
    """Lua table mirroring the numbers of research/legacy-route.json for the addon."""
    data=json.loads((ROOT/"research/legacy-route.json").read_text(encoding="utf-8"))
    def lua(value):
        if isinstance(value,dict):
            return "{"+", ".join(f"{key}={lua(v)}" for key,v in value.items())+"}"
        if isinstance(value,list):
            return "{"+", ".join(lua(v) for v in value)+"}"
        return json.dumps(value)
    lines=["ns.legacyRouteData = {"]
    for key in ("target","hoursLeft","shortHours","mainHours","cheapGold","pvpHours","levels","skills"):
        lines.append(f"    {key}={lua(data[key])},")
    lines.append("    crafts={")
    lines.extend(f"        {lua(row)}," for row in data["crafts"])
    lines.extend(["    },","}"])
    return "\n".join(lines)+"\n"


def with_legacy_route(source):
    start=source.index(ROUTE_BEGIN)+len(ROUTE_BEGIN)
    return source[:start]+legacy_route_lua()+source[source.index(ROUTE_END):]


def refresh_legacy_route():
    path=ROOT/"addon/ForeverCommandCenter/LegacyRoute.lua"
    path.write_text(with_legacy_route(path.read_text(encoding="utf-8")),encoding="utf-8")


def main():
    refresh_legacy_dungeons()
    refresh_legacy_route()
    refresh_cache_version()
    research=ROOT/"research/mission-007/candidate.json"
    pack_dir=ROOT/"addon/FCCResearchPack"
    candidate=json.loads(research.read_text(encoding="utf-8"))
    lines=["-- Static candidate data. Simulation evidence is displayed separately from live observations.",
           "if not FCCResearchPackData then return end","FCCResearchPackData.mission007Candidate = {",
           '    status = "candidate",',
           f'    version = "{candidate["researchVersion"]}",',
           f'    packVersion = "{candidate["packVersion"]}",',
           f'    gameBuild = "{candidate["gameBuild"]}",',
           "    findings = {"]
    for row in candidate["findings"]:
        label = f"{row['display']} [{row['status']}]"
        lines.append("        "+json.dumps(label,ensure_ascii=False)+",")
    lines.extend(["    },","    bearRelicHighlights = {"])
    for item_id, label in candidate["bearRelicHighlights"].items():
        lines.append(f"        [{int(item_id)}] = "+json.dumps(label,ensure_ascii=False)+",")
    lines.extend(["    },","}",""])
    (pack_dir/"Mission007Candidate.lua").write_text("\n".join(lines),encoding="utf-8")
    outputs={
        f"FCC-Addon-{VERSION}.zip":ROOT/"addon/ForeverCommandCenter",
        f'FCC-Research-Pack-{candidate["packVersion"]}.zip':pack_dir,
    }
    (ROOT/f"dist/SHA256SUMS-{VERSION}.txt").write_text("".join(
        f"{pack(name,source)}  {name}\n" for name,source in outputs.items()))


if __name__=="__main__":
    main()
