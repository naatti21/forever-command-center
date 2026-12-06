#!/usr/bin/env bash
set -euo pipefail
stage=${1:?checkpoint stage required}
repo=${2:?FCC branch checkout path required}
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
dst="$repo/feral-simulation-lab/mission-007"
[[ $(git -C "$repo" branch --show-current) == feral-simulation-lab ]]
mkdir -p "$dst/runs"
case "$stage" in
 B) files=(mechanic-isolation.json upstream-mechanics-tests.txt); msg="Isolate the Bear tuning and run focused upstream mechanics tests" ;;
 C) files=(benchmark-runs.json); msg="Archive paired Bear encounter benchmarks and opening windows" ;;
 D) files=(optimization-screen.json); msg="Screen legal Bear talent swaps and independent APL policies" ;;
 E) files=(gear-relic-screen.json optimization-holdouts.json); msg="Validate Bear gear, relic and rotation optimization finalists" ;;
 F) files=(); msg="Publish Mission 007 results and the FCC research delta" ;;
 *) exit 2 ;;
esac
cp "$src/BUILD_PROGRESS.md" "$dst/"
if [[ "$stage" == F ]]; then
    find "$src" -maxdepth 1 -type f -exec cp {} "$dst/" \;
    cp "$src"/runs/*.json.gz "$dst/runs/"
else
    for name in "${files[@]}"; do cp "$src/$name" "$dst/"; done
    python3 - "$src" "$dst" "${files[@]}" <<'PY'
import json,re,shutil,sys
from pathlib import Path
src,dst=map(Path,sys.argv[1:3])
for file in sys.argv[3:]:
    if not file.endswith('.json'):
        continue
    for uid in set(re.findall(r'"run"\s*:\s*"([0-9a-f]{64})"',(src/file).read_text())):
        name=uid+'.json.gz'
        shutil.copyfile(src/'runs'/name,dst/'runs'/name)
PY
fi
git -C "$repo" add -- feral-simulation-lab/mission-007
git -C "$repo" commit -qm "$msg"
git -C "$repo" show --no-patch --format='%h %s'
