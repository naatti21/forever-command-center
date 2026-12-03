"""Select patch validation groups from reviewed, typed evidence records."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Golden representatives, not the full historical research matrices. Group
# selectors include comparable controls for talent, set, and stat contrasts.
GROUPS = {
    'engine-gate': {'core', 'schema'},
    'gear-browser-and-export': {'item-data', 'gear-availability', 'talent-tree', 'schema'},
    'leveling-and-legacy': {'leveling', 'legacy', 'talent-tree', 'stamina'},
    'cat-stationary-and-rotation': {'cat', 'talent', 'combat-table', 'buff', 'racial', 'set', 'proc', 'item-data'},
    'cat-movement': {'movement', 'talent-tree', 'cat-pathing'},
    'attack-table': {'combat-table', 'rating', 'weapon-skill', 'racial'},
    'bear-stress-and-EHP': {'bear', 'stamina', 'healing', 'armor', 'combat-table', 'set', 'proc', 'item-data'},
    'consumable-pairs': {'consumable', 'healing', 'armor', 'buff'},
}


def select(event):
    tags = set(event.get('tags', ()))
    if event.get('state') not in ('engine_ready', 'live_only', 'indexed_metadata', 'already_validated'):
        raise ValueError(f"Unknown patch evidence state for {event['id']}")
    subjects = event.get('subjects', [])
    plans = []
    if not tags:
        raise ValueError(f"No classification for {event['id']}")
    if tags <= {'icon', 'docs', 'irrelevant-class'}:
        return {'id': event['id'], 'disposition': 'unchanged_results', 'groups': [], 'subjects': subjects}
    tags -= {'icon', 'docs', 'irrelevant-class'}
    known = set().union(*GROUPS.values())
    unclassified = sorted(tags - known)
    for group, dependencies in GROUPS.items():
        if intersection := sorted(tags & dependencies):
            plans.append({'group': group, 'because': intersection})
    disposition = {'engine_ready': 'queue_focused_checks', 'live_only': 'live_validation_or_engine_parity_pending',
                   'indexed_metadata': 'refresh_only', 'already_validated': 'reuse_referenced_evidence'}[event['state']]
    if unclassified:
        disposition = 'manual_review'
    return dict(id=event['id'], disposition=disposition, groups=plans, subjects=subjects, review_tags=unclassified)


def build_plan(changes):
    return {'schema_version': 1, 'source': changes['source'], 'from_commit': changes['from_commit'],
            'to_commit': changes['to_commit'], 'decisions': [select(event) for event in changes['events']]}


def canonical_rows(rows):
    result = defaultdict(list)
    for row in rows:
        if not isinstance(row, dict) or type(row.get('id')) is not int:
            return None
        result[row['id']].append(json.dumps(row, sort_keys=True, separators=(',', ':')))
    return {key: sorted(values) for key, values in result.items()}


def diff_database(old, new):
    tags_by_section = {'spellIcons': 'icon', 'itemIcons': 'icon', 'items': 'item-data',
                       'enchants': 'item-data', 'consumables': 'consumable', 'spellEffects': 'proc',
                       'setBonusProcRates': 'set', 'encounters': 'combat-table'}
    out = []
    for name in sorted(old.keys() | new.keys()):
        left, right = old.get(name), new.get(name)
        if left == right:
            continue
        changed_ids = None
        if isinstance(left, list) and isinstance(right, list):
            a, b = canonical_rows(left), canonical_rows(right)
            if a is not None and b is not None:
                changed_ids = sorted(i for i in a.keys() | b.keys() if a.get(i) != b.get(i))
                if not changed_ids:
                    continue
        tag = tags_by_section.get(name, 'unclassified-database-section')
        state = 'indexed_metadata' if tag == 'icon' else 'engine_ready'
        out.append(dict(id=f'db:{name}', state=state, tags=[tag], subjects=changed_ids or [name],
                        old_rows=len(left) if isinstance(left, list) else None,
                        new_rows=len(right) if isinstance(right, list) else None))
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('changes', type=Path)
    p.add_argument('--db', type=Path, nargs=2, metavar=('OLD_DB', 'NEW_DB'))
    opt = p.parse_args()
    changes = json.loads(opt.changes.read_text())
    if opt.db:
        old, new = (json.loads(path.read_text()) for path in opt.db)
        changes['events'] = changes['events'] + diff_database(old, new)
    print(json.dumps(build_plan(changes), indent=2, ensure_ascii=False))
