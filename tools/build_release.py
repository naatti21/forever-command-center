"""Build the release files for one version: the app and the in-game addon.

    python tools/build_release.py [--out release]

FCC-<version>.zip   the desktop app (unzip anywhere and run INSTALL-FCC.cmd)
FCC-Addon-Pack-<version>.zip   ForeverCommandCenter + FCCResearchPack for Interface/AddOns
SHA256SUMS.txt
Archives are reproducible: fixed timestamps, sorted entries, tracked files only.
"""
import argparse
import hashlib
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
STAMP = (2026, 1, 1, 0, 0, 0)
# Old release archives and research history stay in the repository, not in the app download.
# Design pictures too: they were 10 of 13 MB, and every automatic update downloads the whole archive.
APP_EXCLUDE = ("dist/", ".github/", "tests/", "docs/design/", "docs/screenshots/")


def tracked() -> list[str]:
    out = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z"])
    return sorted(p for p in out.decode().split("\0") if p)


def write(zip_path: Path, entries: list[tuple[str, Path]]):
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as archive:
        for name, source in sorted(entries):
            info = ZipInfo(name, STAMP)
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, source.read_bytes())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "release")
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    files = tracked()
    app = args.out / f"FCC-{VERSION}.zip"
    write(app, [(f"FCC-{VERSION}/{p}", ROOT / p) for p in files if not p.startswith(APP_EXCLUDE)])
    addon = args.out / f"FCC-Addon-Pack-{VERSION}.zip"
    write(addon, [(p.removeprefix("addon/"), ROOT / p) for p in files
                  if p.startswith(("addon/ForeverCommandCenter/", "addon/FCCResearchPack/"))])
    sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in (app, addon))
    (args.out / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    print(sums, end="")


if __name__ == "__main__":
    main()
