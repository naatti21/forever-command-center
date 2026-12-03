"""Check serialized Gear Judge talent presets against the lab's Druid tree."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from export import HERE, PATHS, ENGINE_TREE, build_string


def inspect(source):
    p = json.dumps(str(source.resolve()/'Builds.lua'))
    chunk = f'''local ids={{DRUID_SOLO=true,DRUID_CAT_RAID=true,DRUID_BEAR_DUNGEON=true}}
local talents={{}}
function talents.RegisterBuild(b)
    if ids[b.id] then for _, step in ipairs(b.order) do print(b.id,step[1],step[2],talents.TalentIDs.DRUID[step[1]]) end end
end
assert(loadfile({p}))("Offline", talents)
'''
    result = subprocess.run([sys.executable, HERE/'lua_runner.py'], input=chunk, capture_output=True, text=True, check=True)
    return [line.split('\t') for line in result.stdout.splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    source = parser.parse_args().source
    data = json.loads(ENGINE_TREE.read_text())
    ours = json.loads(PATHS.read_text())['paths']
    by_name = {r['fancyName']: r for tree in data for r in tree['talents']}
    selection = {'DRUID_SOLO': 'solo-cat', 'DRUID_CAT_RAID': 'cat-endgame', 'DRUID_BEAR_DUNGEON': 'dungeon-bear'}
    raw = inspect(source)
    out = {}
    for key, path in selection.items():
        rows = [(by_name[name], int(rank), int(spell)) for k, name, rank, spell in raw if key == k]
        if any(spell != row['spellId'] for row, _, spell in rows):
            raise ValueError(f'Talent IDs differ for {key}')
        picks = [row['fieldName'] for row, count, _ in rows for _ in range(count)]
        ranks = {k: picks.count(k) for k in set(picks)}
        final = build_string([{'key': key, 'rank': val} for key,val in ranks.items()], data)
        changed = [(p['character_level'], p['key'], other) for p, other in zip(ours[path], picks, strict=True) if p['key'] != other]
        out[key] = dict(compared_path=path, matching_final_ranks=final==ours[path][-1]['after'],
                        final_string=final, first_different_level=changed[0][0] if changed else None,
                        first_lab_pick=changed[0][1] if changed else None,
                        first_sharpie_pick=changed[0][2] if changed else None, differing_order_positions=len(changed))
    commit = subprocess.check_output(['git', '-C', source, 'rev-parse', 'HEAD'], text=True).strip()
    print(json.dumps(dict(source_commit=commit, cases=out), indent=2))


if __name__ == '__main__':
    main()
