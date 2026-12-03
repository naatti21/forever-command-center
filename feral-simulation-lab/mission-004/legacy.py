"""Apply Forever's Talented schedule to an independently legal point order."""
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PATHS = HERE.parent / 'mission-003' / 'leveling-paths.json'


def validate_rank(rank):
    if type(rank) is not int or rank not in range(6):
        raise ValueError('Legacy rank must be 0–5')


def point_budget(level, rank):
    validate_rank(rank)
    if type(level) is not int or level not in range(1, 61):
        raise ValueError('Character level must be 1–60')
    return min(51, max(0, level - (10 - rank) + 1))


def level_of_point(order, rank):
    validate_rank(rank)
    if type(order) is not int or order not in range(1, 52):
        raise ValueError('Talent point order must be 1–51')
    return 9 - rank + order


def schedules():
    previous = json.loads(PATHS.read_text())
    values = {str(rank): [dict(order=order, character_level=level_of_point(order, rank),
                               gear_profile=gear_checkpoint(level_of_point(order, rank)))
                          for order in range(1, 52)] for rank in range(6)}
    return dict(schema_version=1, game_patch=previous['patch'], engine_commit=previous['engine_commit'],
                path_source='../mission-003/leveling-paths.json', path_ids=list(previous['paths']),
                schedule_by_talented_rank=values, join_key='order',
                evidence='talented_tooltip_schedule; leveling talent orders from Mission 003',
                conditions='Talented rank active before first point; class spell/form unlocks unchanged',
                sources=['https://www.wowhead.com/forever/spell=1225474/talented',
                         'https://news.blizzard.com/en-gb/article/24307383/get-to-know-the-world-of-warcraft-forever-legacy-system',
                         '../mission-003/leveling-paths.json'])


def gear_checkpoint(level):
    return f'level-{max(1, level // 5 * 5)}'


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', default=HERE / 'legacy-leveling-schedules.json', type=Path)
    opts = cli.parse_args()
    opts.out.write_text(json.dumps(schedules(), ensure_ascii=False, indent=2) + '\n')
