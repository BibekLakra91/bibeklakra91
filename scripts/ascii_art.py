"""ASCII art for the left column: from a photo, or a generated black hole.

Every function returns exactly `height` lines of exactly `width` characters,
so the art can never push the layout around.

Run directly to preview:
    python scripts/ascii_art.py assets/photo.png --width 40 --height 32
    python scripts/ascii_art.py blackhole --width 40 --height 32
"""
from __future__ import annotations

import math
import random

# dark -> bright. Plain ASCII only: block/box glyphs have uneven widths in
# some fonts and would break the column alignment.
RAMP = " .:-=+*#%@"


def _shade(v: float) -> str:
    v = min(1.0, max(0.0, v))
    return RAMP[round(v * (len(RAMP) - 1))]


def from_image(img, width: int, height: int, *, contrast: float = 1.25,
               crop: float = 1.0, bright_is_dense: bool = True) -> list[str]:
    """Convert a PIL image. bright_is_dense=True suits light-on-dark text
    (dark theme); False suits dark-on-light text (light theme)."""
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(img).convert("L")
    # Centre-crop to the shape the text block will have. A character cell is
    # about twice as tall as it is wide, hence the 0.5.
    target = width / (height / 0.5)
    w, h = img.size
    cw, ch = (w, w / target) if w / h < target else (h * target, h)
    cw, ch = cw * crop, ch * crop
    left, top = (w - cw) / 2, (h - ch) / 2
    img = img.crop((round(left), round(top), round(left + cw), round(top + ch)))
    img = ImageOps.autocontrast(img.resize((width, height), Image.LANCZOS), cutoff=2)

    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            v = img.getpixel((x, y)) / 255.0
            v = (v - 0.5) * contrast + 0.5
            row.append(_shade(v if bright_is_dense else 1.0 - v))
        rows.append("".join(row))
    return rows


def load_image(path_or_url: str):
    from io import BytesIO
    from urllib.request import Request, urlopen

    from PIL import Image

    if path_or_url.startswith(("http://", "https://")):
        req = Request(path_or_url, headers={"User-Agent": "profile-card-builder"})
        with urlopen(req, timeout=30) as r:
            return Image.open(BytesIO(r.read()))
    return Image.open(path_or_url)


def blackhole(width: int, height: int, *, seed: int = 11) -> list[str]:
    """A lensed black hole with an accretion disk, procedurally drawn."""
    rng = random.Random(seed)
    cy = height * 0.48
    scale = width / 4.0          # columns per world unit
    tilt = 0.24                  # disk seen almost edge-on
    disk_in, disk_out = 1.25, 2.95
    rows = []
    for j in range(height):
        row = []
        for i in range(width):
            x = (i + 0.5 - width / 2) / scale
            y = (j + 0.5 - cy) / (scale * 0.5)
            r = math.hypot(x, y)
            v = 0.0
            if r > 1.0:
                above, below = max(0.0, -y / r), max(0.0, y / r)
                halo = math.exp(-((r - 1.38) / (0.30 + 0.25 * above)) ** 2)
                v = max(v, halo * (0.25 + 0.75 * above ** 1.5))
                v = max(v, 0.55 * below * math.exp(-((r - 1.18) / 0.12) ** 2))
                v = max(v, 0.9 * math.exp(-((r - 1.08) / 0.06) ** 2))  # photon ring
            rd = math.hypot(x, y / tilt)
            if disk_in < rd < disk_out and y > -tilt * 0.35 * rd:
                t = (rd - disk_in) / (disk_out - disk_in)
                d = (1.0 - t) ** 0.7 * min(1.0, t * 6.0)
                d *= 1.0 - 0.40 * (x / disk_out)        # doppler beaming
                d *= 0.80 + 0.20 * math.cos(rd * 11.0)  # streaks
                v = max(v, min(1.0, 1.1 * d))
            elif r < 1.0:
                v = 0.0
            if v < 0.03 and r > 2.2:                    # stars
                p = rng.random()
                v = 0.45 if p < 0.014 else 0.12 if p < 0.045 else v
            row.append(_shade(v))
        rows.append("".join(row))
    return rows


def fit(lines: list[str], width: int, height: int) -> list[str]:
    """Pad/crop ready-made art to exactly width x height, centred vertically."""
    lines = [l.rstrip("\n")[:width].ljust(width) for l in lines[:height]]
    pad = height - len(lines)
    blank = " " * width
    return [blank] * (pad // 2) + lines + [blank] * (pad - pad // 2)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="image path/URL, or 'blackhole'")
    ap.add_argument("--width", type=int, default=40)
    ap.add_argument("--height", type=int, default=32)
    ap.add_argument("--contrast", type=float, default=1.25)
    ap.add_argument("--crop", type=float, default=1.0)
    a = ap.parse_args()
    if a.source == "blackhole":
        out = blackhole(a.width, a.height)
    else:
        out = from_image(load_image(a.source), a.width, a.height, contrast=a.contrast, crop=a.crop)
    print("\n".join(out))
