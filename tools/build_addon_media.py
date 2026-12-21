"""Draw the addon's own glyphs and soft shapes into addon/ForeverCommandCenter/Media.

Every image is FCC's own drawing: white on transparent, so the addon tints it at runtime. The WoW client
reads uncompressed 32-bit TGA files with power-of-two sizes. Needs Pillow; run it only when a drawing changes.
"""
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "addon/ForeverCommandCenter/Media"
GRID, SCALE = 32, 8  # glyphs are drawn on a 32-unit grid, 8 times larger, then reduced


class Pen:
    """White strokes with round ends on an alpha mask."""

    def __init__(self):
        self.mask = Image.new("L", (GRID * SCALE,) * 2)
        self.draw = ImageDraw.Draw(self.mask)

    def line(self, *points, width=3.2, fill=255):
        points = [(x * SCALE, y * SCALE) for x, y in points]
        self.draw.line(points, fill=fill, width=round(width * SCALE), joint="curve")
        r = width * SCALE / 2
        for x, y in (points[0], points[-1]):
            self.draw.ellipse((x - r, y - r, x + r, y + r), fill=fill)

    def circle(self, x, y, r, width=None, fill=255):
        box = [(x - r) * SCALE, (y - r) * SCALE, (x + r) * SCALE, (y + r) * SCALE]
        if width:
            self.draw.ellipse(box, outline=fill, width=round(width * SCALE))
        else:
            self.draw.ellipse(box, fill=fill)

    def arc(self, x, y, r, start, end, width=3.2):
        box = [(x - r) * SCALE, (y - r) * SCALE, (x + r) * SCALE, (y + r) * SCALE]
        self.draw.arc(box, start, end, fill=255, width=round(width * SCALE))

    def shape(self, *points, fill=255):
        self.draw.polygon([(x * SCALE, y * SCALE) for x, y in points], fill=fill)


def glyphs():
    p = Pen(); p.line((9, 9), (23, 23)); p.line((23, 9), (9, 23)); yield "close", p
    p = Pen(); p.line((8, 16), (24, 16)); p.line((16, 8), (16, 24)); yield "plus", p
    p = Pen(); p.line((8, 16), (24, 16)); yield "minus", p
    p = Pen(); p.line((19, 7), (10, 16), (19, 25)); yield "back", p
    p = Pen(); p.line((13, 7), (22, 16), (13, 25)); yield "next", p
    p = Pen(); p.circle(14, 14, 8.5, 3); p.line((20.5, 20.5), (26, 26)); yield "search", p
    p = Pen(); p.line((6, 17), (13, 24), (26, 9), width=3.8); yield "check", p
    p = Pen(); p.circle(16, 16, 9.5, 2.8); yield "open", p
    p = Pen(); p.line((10, 16), (22, 16), width=3.4); yield "unseen", p
    p = Pen()
    p.arc(16, 16, 10, 200, 340); p.arc(16, 16, 10, 20, 160)
    p.shape((27.5, 6), (27.5, 15), (19.5, 12)); p.shape((4.5, 26), (4.5, 17), (12.5, 20)); yield "sync", p
    # Tabs
    p = Pen(); p.circle(16, 10, 6); p.circle(16, 28, 11.5); p.shape((0, 27), (32, 27), (32, 32), (0, 32), fill=0); yield "briefing", p
    p = Pen(); p.shape((16, 3), (27, 7), (26, 18), (16, 29), (6, 18), (5, 7))
    p.shape((16, 7), (23.5, 9.8), (22.6, 16.8), (16, 24.2), fill=0); yield "gear", p
    p = Pen()
    p.line((16, 9), (16, 16), (8, 23), width=2.8); p.line((16, 16), (24, 23), width=2.8)
    p.circle(16, 7, 4.2); p.circle(8, 24.5, 4.2); p.circle(24, 24.5, 4.2); yield "talents", p
    p = Pen()
    p.shape((9, 4), (23, 4), (22, 14), (18, 18.5), (14, 18.5), (10, 14)); p.arc(8.5, 9, 4.6, 80, 280, 2.4)
    p.arc(23.5, 9, 4.6, 260, 100, 2.4); p.shape((14.6, 18), (17.4, 18), (17.4, 24), (14.6, 24))
    p.shape((9.5, 24), (22.5, 24), (22.5, 28), (9.5, 28)); yield "legacy", p
    p = Pen()
    p.line((7, 26), (18.5, 14.5), width=4); p.shape((12.5, 8), (19, 3.5), (28.5, 13), (24, 19.5)); yield "professions", p
    # Rows
    p = Pen()
    p.circle(16, 14, 11); p.shape((5, 14), (27, 14), (27, 28), (5, 28))
    p.circle(16, 16, 5.5, fill=0); p.shape((10.5, 16), (21.5, 16), (21.5, 28), (10.5, 28), fill=0); yield "dungeon", p


def white(mask):
    image = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    image.putalpha(mask)
    return image


def radial(size, inner, outer):
    """Alpha 1 inside `inner`, falling smoothly to 0 at `outer` (shares of the half size)."""
    mask, half = Image.new("L", (size, size)), size / 2
    for y in range(size):
        for x in range(size):
            t = (outer - math.hypot(x + .5 - half, y + .5 - half) / half) / (outer - inner)
            t = max(0, min(1, t))
            mask.putpixel((x, y), round(255 * t * t * (3 - 2 * t)))
    return mask


def main():
    OUT.mkdir(exist_ok=True)
    for name, pen in glyphs():
        white(pen.mask.resize((GRID, GRID), Image.LANCZOS)).save(OUT / f"{name}.tga")
    # Shadow under the window (its four quadrants are the corners), portrait mask and ring, vertical fade.
    white(radial(64, 0, 1)).save(OUT / "shadow.tga")
    disc = Pen(); disc.circle(16, 16, 15); disc = disc.mask.resize((64, 64), Image.LANCZOS)
    white(disc).save(OUT / "disc.tga")
    hole = Pen(); hole.circle(16, 16, 13.4); hole = hole.mask.resize((64, 64), Image.LANCZOS)
    full = Pen(); full.circle(16, 16, 15.6); full = full.mask.resize((64, 64), Image.LANCZOS)
    white(ImageChops.subtract(full, hole)).save(OUT / "ring.tga")
    fade = Image.new("L", (8, 64))
    for y in range(64):
        fade.paste(round(255 * (1 - y / 63) ** 1.6), (0, y, 8, y + 1))
    white(fade).save(OUT / "fade.tga")


if __name__ == "__main__":
    main()
