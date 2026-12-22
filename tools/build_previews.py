#!/usr/bin/env python3
"""Frames real screenshots from the project repos for the gallery in the README.

    python3 tools/build_previews.py path/to/folder/of/cloned/repos

Needs Pillow. Writes assets/previews/*.webp at twice the size they are shown.
"""
import pathlib
import sys

from PIL import Image, ImageDraw

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets" / "previews"
W, H = 1200, 740
LINE = (129, 139, 152, 110)  # reads as a border on light and dark pages

# name: ([screenshots], crop box for wide shots as fractions)
SHOTS = {
    "docintel": (["AI-Powered-Document-Intelligence-System/docs/screenshots/document.webp"], (0.09, 0, 0.91)),
    "vindeshi-express": (["Project-V/docs/screenshots/landing.png"], (0, 0, 1)),
    "evently": (["usm_evently/docs/screenshots/01-home.png"], (0, 0, 1)),
    "chargewatch": (["chargewatch/docs/screenshots/main-dark.png", "chargewatch/docs/screenshots/alerts.png"], None),
    "notchclip": (["NotchClip/design/screenshots/screentext-copy.png", "NotchClip/design/screenshots/screentext-translate.png"], None),
}


def rounded(im, r):
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    return mask


def outlined(im, r):
    out = im.convert("RGBA")
    edge = Image.new("RGBA", im.size)
    ImageDraw.Draw(edge).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, outline=LINE, width=2)
    out = Image.alpha_composite(out, edge)
    out.putalpha(rounded(im, r))
    return out


def frame(shots, crop):
    if crop:
        x0, y0, x1 = crop
        s = shots[0]
        w = s.width * (x1 - x0)
        s = s.crop((int(s.width * x0), int(s.height * y0), int(s.width * x1), int(s.height * y0 + w * H / W)))
        return outlined(s.resize((W, H), Image.LANCZOS), 14)
    im = Image.new("RGBA", (W, H))  # phones sit on the page itself
    sized = []
    for s in shots:
        k = min((H - 20) / s.height, 430 / s.width)
        sized.append(outlined(s.resize((int(s.width * k), int(s.height * k)), Image.LANCZOS), 26))
    gap = 90
    x = (W - sum(s.width for s in sized) - gap * (len(sized) - 1)) // 2
    for s in sized:
        im.alpha_composite(s, (x, (H - s.height) // 2))
        x += s.width + gap
    return im


def main(repos):
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (files, crop) in SHOTS.items():
        shots = [Image.open(pathlib.Path(repos) / f).convert("RGB") for f in files]
        frame(shots, crop).save(OUT / f"{name}.webp", quality=84, method=6)
        print("wrote", name)


if __name__ == "__main__":
    main(sys.argv[1])
