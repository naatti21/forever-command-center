"""Draw the in-game addon window outside the game, for reviewing layout before a client check.

    python tools/preview_addon.py <scene.lua> <out.png> [--font FONT.ttf]

The scene file loads the addon and opens a view (see tests/fixtures/addon-preview.lua). The game's font and
item icons are not available here, so another font and plain tiles stand in for them. Needs Pillow and lua5.1.
"""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
ZOOM = 2


def color(values, alpha=1.0):
    r, g, b, *a = values
    return tuple(round(max(0, min(1, v)) * 255) for v in (r, g, b)) + (round((a[0] if a else 1) * alpha * 255),)


def picture(op, size):
    name = op["file"].replace("\\", "/").split("/")[-1]
    path = ROOT / "addon/ForeverCommandCenter/Media" / name
    path = path if path.suffix else path.with_suffix(".tga")
    if path.is_file():
        image = Image.open(path).convert("RGBA")
        if "coord" in op:
            l, r, t, b = op["coord"]
            w, h = image.size
            image = image.transform(size, Image.QUAD, (l * w, t * h, l * w, b * h, r * w, b * h, r * w, t * h), Image.BILINEAR)
        else:
            image = image.resize(size, Image.LANCZOS)
    elif name == "WHITE8X8":
        image = Image.new("RGBA", size, "white")
    else:
        hue = hashlib.md5(name.encode()).digest()
        image = Image.new("RGBA", size, tuple(60 + v % 90 for v in hue[:3]) + (255,))
        ImageDraw.Draw(image).ellipse([size[0] * .25, size[1] * .25, size[0] * .75, size[1] * .75], fill=tuple(120 + v % 100 for v in hue[3:6]))
    if op.get("gray"):
        image = Image.merge("RGBA", (*[ImageOps.grayscale(image)] * 3, image.getchannel("A")))
    if "tint" in op:
        image = ImageChops.multiply(image, Image.new("RGBA", size, color(op["tint"])))
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("scene"), parser.add_argument("out")
    parser.add_argument("--font", default="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
    args = parser.parse_args()
    ruler = ImageFont.truetype(args.font, 100)
    letters = [chr(c) for c in [*range(32, 127), *range(160, 256)]] + list("–—…•‘’“”")
    with tempfile.NamedTemporaryFile("w", suffix=".lua", encoding="utf-8") as metrics:
        metrics.write("return {" + ",".join(f"[{json.dumps(c, ensure_ascii=False)}]={ruler.getlength(c)}" for c in letters) + "}")
        metrics.flush()
        ops = json.loads(subprocess.run(["lua5.1", str(ROOT / "tools/preview_addon.lua"), args.scene, metrics.name],
                                        cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True).stdout)
    canvas = Image.new("RGBA", (720 * ZOOM, 552 * ZOOM), (62, 74, 60, 255))
    for op in sorted(ops, key=lambda o: o["order"]):
        x, y, w, h = (v * ZOOM for v in op["box"])
        box = [round(x), round(y), round(x + w), round(y + h)]
        size = (box[2] - box[0], box[3] - box[1])
        layer = Image.new("RGBA", canvas.size)
        draw = ImageDraw.Draw(layer)
        if op["kind"] == "text":
            font = ImageFont.truetype(args.font, op["size"] * ZOOM)
            for text, tx, ty, code in op["runs"]:
                ink = tuple(bytes.fromhex(code)) + (round(255 * op["alpha"]),) if code else color(op["color"], op["alpha"])
                if not op.get("flat"):
                    draw.text((tx * ZOOM + 2, ty * ZOOM + 2), text, font=font, fill=(0, 0, 0, round(170 * op["alpha"])))
                draw.text((tx * ZOOM, ty * ZOOM), text, font=font, fill=ink)
        elif size[0] <= 0 or size[1] <= 0:
            continue
        else:
            if "fill" in op:
                draw.rectangle([box[0], box[1], box[2] - 1, box[3] - 1], fill=color(op["fill"], op["alpha"]))
            if "file" in op:
                image = picture(op, size)
                image.putalpha(image.getchannel("A").point(lambda v: round(v * op["alpha"])))
                if op.get("round"):
                    disc = Image.new("L", size); ImageDraw.Draw(disc).ellipse([0, 0, size[0] - 1, size[1] - 1], fill=255)
                    image.putalpha(ImageChops.multiply(image.getchannel("A"), disc))
                layer.paste(image, box[:2])
            if "edge" in op:
                draw.rectangle([box[0], box[1], box[2] - 1, box[3] - 1], outline=color(op["edge"], op["alpha"]), width=ZOOM)
        if "clip" in op:
            cx, cy, cw, ch = (round(v * ZOOM) for v in op["clip"])
            window = Image.new("L", canvas.size); window.paste(255, (cx, cy, cx + cw, cy + ch))
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), window))
        canvas.alpha_composite(layer)
    canvas.convert("RGB").save(args.out)


if __name__ == "__main__":
    main()
