"""Pack the Legacy atlas. Requires Pillow at build time only, no network access."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parents[1]
CELL = 56
COLUMNS = 7

# Original FCC sigils. Coordinates in a 56-unit square, drawn back to front.
# A triple is a disc (x, y, radius), longer tuples are closed contours.
SIGILS = {
    "well_rested": ("4064d7", (26,27,19), (34,20,17), (38,11,40,18,47,20,40,22,38,29,36,22,29,20,36,18)),
    "thrill_of_adventure": ("c96023", (8,8,19,12,43,42,40,45,11,18), (44,8,43,19,15,46,10,41), (9,29,12,25,30,43,26,47)),
    "talented": ("9564cf", (7,11,26,17,28,21,30,17,49,11,49,40,30,46,26,46,7,40),
                 (26,21,30,21,30,43,26,43), (12,18,22,21,22,24,12,21), (34,21,44,18,44,21,34,24)),
    "high_alert": ("953bb4", (4,28,15,17,28,13,41,17,52,28,41,39,28,43,15,39), (28,28,12), (28,28,7), (31,25,3)),
    "field_medicine": ("bc393c", (20,8,36,8,36,20,48,20,48,36,36,36,36,48,20,48,20,36,8,36,8,20,20,20)),
    "field_guide": ("238f65", (5,43,28,9,51,43), (19,43,28,25,37,43), (27,10,27,4,43,7,27,11)),
    "frequent_flier": ("3486c2", (8,38,12,24,24,17,50,7,42,19,26,25,43,22,35,31,21,34,32,35,15,44,7,48)),
    "working_overtime": ("bf7e32", (28,10,6), (28,31,16), (28,30,19), (28,30,14), (26,18,30,18,30,29,38,34,36,38,26,32)),
    "bountiful_harvest": ("669833", (25,46,25,35,12,32,6,16,20,20,27,29,30,19,47,9,44,26,31,34,30,46)),
    "bartering": ("d68b21", (22,23,16), (22,23,11), (34,33,16), (34,33,11), (34,25,40,33,34,41,28,33)),
    "master_chef": ("367faa", (15,23,10), (28,20,11), (41,23,10), (15,29,41,29,40,46,16,46), (28,18,12)),
    "performance_bonus": ("bc5328", (8,17,16,11,40,11,48,17,48,44,8,44), (8,24,48,24,48,28,8,28),
                          (22,22,34,22,34,34,22,34), (28,28,3)),
    "luremaster": ("247c98", (32,14,39,14,39,37,32,46,20,46,11,37,11,22,23,34,17,34,22,40,29,40,32,36),
                   (36,11,4), (36,11,7), (36,11,3)),
    "dedicated_study": ("6b57bf", (10,15,33,6,46,14,46,42,22,50,10,43), (13,18,20,22,20,45,13,41),
                        (24,23,43,16,43,20,24,27)),
    "gourmand": ("ba5438", (12,41,6), (14,33,5), (11,39,34,14,43,24,19,47), (36,21,14), (36,21,10)),
    "the_quick_and_the_dead": ("4774bf", (10,24,14,15,21,10,35,10,42,15,46,24,46,45,36,39,28,46,20,39,10,45),
                               (21,25,4), (35,25,4)),
    "reinforce": ("408b9c", (10,12,28,7,46,12,44,31,39,39,28,49,17,39,12,31), (16,16,28,13,40,16,38,31,28,42,18,31),
                  (26,13,30,13,30,40,28,43,26,40)),
    "permanence": ("a457a8", (28,28,19), (28,28,14), (28,5,32,23,47,28,32,33,28,51,24,33,9,28,24,23)),
    "diplomat": ("ae7133", (9,12,44,12,39,43,6,43), (12,9,48,9,48,16,12,16), (35,33,7),
                 (16,20,34,20,34,23,16,23), (36,34,43,47,37,45,33,49,31,35)),
    "for_great_honor": ("b7334b", (10,8,15,8,15,49,10,49), (15,10,48,10,40,20,48,31,15,31),
                        (26,13,32,20,26,27,20,20)),
    "reagent_economy": ("8452af", (16,46,20,24,37,24,40,46), (28,25,20,17,22,11,30,4,29,11,36,16,35,20),
                        (28,20,25,16,28,12,31,16)),
}


def sigil(key):
    color, *shapes = SIGILS[key]
    size = CELL * 4
    light = ImageOps.invert(Image.radial_gradient("L")).resize((size, size))
    tile = ImageOps.colorize(light, "#0b1021", "#"+color)
    pen = ImageDraw.Draw(tile)
    for i, shape in enumerate(shapes):
        ink = ("#fff0ae", "#241d32", "#fffbe1", "#382741")[i % 4]
        points = tuple(v * 4 for v in shape)
        if len(points) == 3:
            x, y, r = points
            pen.ellipse((x-r, y-r, x+r, y+r), ink, "#171625", 5)
        else:
            pen.polygon(points, ink, "#171625", 5)
    return tile.resize((CELL, CELL), Image.Resampling.LANCZOS)


def build(directory, output):
    catalog = json.loads((ROOT / "research/legacy-tree.json").read_text(encoding="utf-8"))
    perks = {p["icon"]: p["key"] for t in catalog["trees"] for p in t["perks"] if p.get("icon")}
    rows = (len(perks) + COLUMNS - 1) // COLUMNS
    atlas = Image.new("RGB", (CELL * COLUMNS, CELL * rows), "#101827")
    index = {}
    files = {f.stem.lower(): f for f in directory.iterdir() if f.suffix.lower() in {".jpg", ".png"}} if directory else {}
    for i, name in enumerate(sorted(perks)):
        if directory:
            if name not in files:
                raise ValueError(f"Missing {name}.png or .jpg")
            with Image.open(files[name]) as image:
                tile = ImageOps.fit(image.convert("RGB"), (CELL, CELL), Image.Resampling.LANCZOS)
        else:
            tile = sigil(perks[name])
        index[name] = (i % COLUMNS * CELL, i // COLUMNS * CELL)
        atlas.paste(tile, index[name])
    atlas.save(output / "legacy-icons.jpg", quality=94, subsampling=0, optimize=True)
    (output / "legacy-icons.json").write_text(json.dumps(index, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--icon-dir", type=Path, help="Local licensed icon set for private builds only")
    args = parser.parse_args()
    build(args.icon_dir, ROOT / "local_bridge/dashboard")
