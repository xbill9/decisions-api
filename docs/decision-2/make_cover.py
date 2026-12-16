"""Textless cover: two lenses. The left spreads its beam into a wide glow, the
right focuses it to a point. Drawn at 2x, then cropped to both destinations
and named by a hash of the bytes.

    python3 docs/decision-2/make_cover.py
"""

from __future__ import annotations

import hashlib
import io
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent
SURFACE = (26, 26, 25)
RULE = (58, 58, 55)
BLUE = (57, 135, 229)
ORANGE = (217, 89, 38)
S = 2
W, H = 1376 * S, 768 * S


def glow(size, xy, radius, colour, blur):
    layer = Image.new("RGB", size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    x, y = xy
    d.ellipse((x - radius, y - radius, x + radius, y + radius), fill=colour)
    return layer.filter(ImageFilter.GaussianBlur(blur))


def _add(a, b):
    return ImageChops.add(a, b)


def lens(d, cx, cy, h, w, frosted):
    # a biconvex lens: two arcs, filled pale glass
    pts = []
    for i in range(61):
        t = -math.pi / 2 + math.pi * i / 60
        pts.append((cx + w * math.cos(t), cy + h * math.sin(t)))
    for i in range(61):
        t = math.pi / 2 + math.pi * i / 60
        pts.append((cx + w * math.cos(t), cy + h * math.sin(t)))
    fill = (70, 92, 120) if frosted else (110, 160, 220)
    d.polygon(pts, fill=fill, outline=(190, 220, 255) if not frosted else (120, 140, 160))
    d.line([(cx, cy - h + 20 * S), (cx, cy + h - 20 * S)], fill=(230, 240, 255) if not frosted else (140, 155, 170),
           width=2 * S)


def main():
    img = Image.new("RGB", (W, H), SURFACE)
    d = ImageDraw.Draw(img)
    for x in range(0, W, 64 * S):
        d.line([(x, 0), (x, H)], fill=(31, 31, 30), width=S)
    for y in range(0, H, 64 * S):
        d.line([(0, y), (W, y)], fill=(31, 31, 30), width=S)

    cy = H // 2
    left_x, right_x = int(W * 0.22), int(W * 0.62)
    plate_l, plate_r = int(W * 0.42), int(W * 0.88)
    beam_h = 70 * S

    light = Image.new("RGB", (W, H), (0, 0, 0))
    ld = ImageDraw.Draw(light)
    for lx, px, focused in ((left_x, plate_l, False), (right_x, plate_r, True)):
        src = lx - int(W * 0.17)
        # incoming parallel beam
        for k in range(-4, 5):
            yy = cy + k * beam_h // 4
            ld.line([(src, yy), (lx, yy)], fill=tuple(int(c * 0.55) for c in BLUE), width=3 * S)
        # outgoing rays
        for k in range(-4, 5):
            y0 = cy + k * beam_h // 4
            y1 = cy + (k * 2 if not focused else 0) * beam_h // 4 * (3 if not focused else 1)
            col = BLUE if not focused else ORANGE
            ld.line([(lx, y0), (px, y1)], fill=tuple(int(c * 0.7) for c in col), width=3 * S)
    light = light.filter(ImageFilter.GaussianBlur(3 * S))
    img = _add(img, light)
    # wide soft spot on the left plate, tight point on the right
    img = _add(img, glow((W, H), (plate_l, cy), 150 * S, (40, 80, 140), 70 * S))
    img = _add(img, glow((W, H), (plate_r, cy), 26 * S, (255, 140, 70), 10 * S))
    img = _add(img, glow((W, H), (plate_r, cy), 80 * S, (120, 50, 20), 40 * S))

    d = ImageDraw.Draw(img)
    for px in (plate_l, plate_r):
        d.rectangle((px + 6 * S, cy - 190 * S, px + 16 * S, cy + 190 * S), fill=RULE)
    lens(d, left_x, cy, 150 * S, 34 * S, frosted=True)
    lens(d, right_x, cy, 150 * S, 34 * S, frosted=False)
    img = img.resize((W // S, H // S), Image.LANCZOS)

    for name, (tw, th) in {"devto-cover": (1376, 578), "builder-cover": (1200, 675)}.items():
        sw, sh = img.size
        scale = max(tw / sw, th / sh)
        r = img.resize((round(sw * scale), round(sh * scale)), Image.LANCZOS)
        left, top = (r.width - tw) // 2, (r.height - th) // 2
        out = r.crop((left, top, left + tw, top + th))
        buf = io.BytesIO()
        out.save(buf, "JPEG", quality=90)
        h = hashlib.sha256(buf.getvalue()).hexdigest()[:8]
        p = OUT / f"{name}.{h}.jpg"
        p.write_bytes(buf.getvalue())
        print(f"wrote {p.name} {tw}x{th}")


if __name__ == "__main__":
    main()
