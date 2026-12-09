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
    paths=[dashboard/name for name in ("connected.html","connected.css","connected.js","unified.js","anywhere.js",
            "manifest.webmanifest","fcc-192.png","fcc-512.png","legacy-planner.html","legacy-planner.css","legacy-planner.js")]
    paths.extend(research/name for name in ("manifest.json","research-pack.json","mission-007/candidate.json",*sorted(manifest["files"])))
    worker=dashboard/"sw.js"
    content=worker.read_text()
    template=re.sub(r'const version="fcc-anywhere-[^"]+";', 'const version="<CACHE_VERSION>";',content,count=1)
    if template==content:
        raise ValueError("Missing versioned service worker.")
    digest=hashlib.sha256(template.encode())
    for path in paths:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    worker.write_text(template.replace("<CACHE_VERSION>","fcc-anywhere-0.4.0-"+digest.hexdigest()[:16]),encoding="utf-8")


def main():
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
        "FCC-Addon-0.4.0.zip":ROOT/"addon/ForeverCommandCenter",
        "FCC-Research-Pack-2026.12.06.1-M007-Candidate.zip":pack_dir,
    }
    (ROOT/"dist/SHA256SUMS-0.4.txt").write_text("".join(
        f"{pack(name,source)}  {name}\n" for name,source in outputs.items()))


if __name__=="__main__":
    main()
