#!/usr/bin/env python3
"""Turns a photo into the characters the scene draws (tools/portrait.txt).

    python3 tools/build_portrait.py photo.jpg mask.png

The mask is white where the person is and black elsewhere. rembg makes one:
    rembg i -om -m isnet-general-use photo.jpg mask.png

Needs Pillow and numpy. The photo itself is not kept in this repo. portrait.txt holds the
characters and then the ink of each character, for the dark theme and then the light one.
"""
import sys

import numpy as np
from PIL import Image, ImageFilter

import scenery as sc

OUT = sc.FONT.parents[1] / "portrait.txt"
COLS, ROWS = 190, 110
CELL = 3.0 / 5.0  # width / height of one character cell in the scene
CENTRE_X, TOP, WIDTH = 0.565, 0.415, 0.372  # crop, as fractions of the photo


def main(photo, mask):
    im = Image.open(photo).convert("L")
    mk = Image.open(mask).convert("L").resize(im.size)
    W, H = im.size
    w = W * WIDTH
    x, y = W * CENTRE_X - w / 2, H * TOP
    box = tuple(int(v) for v in (x, y, x + w, y + w * ROWS / COLS / CELL))
    im, mk = im.crop(box), mk.crop(box)
    size = (COLS * sc.PX, ROWS * sc.PY)
    grey = lambda r: np.asarray(im.filter(ImageFilter.GaussianBlur(r)).resize(size, Image.LANCZOS), float) / 255
    body = np.asarray(mk.resize(size, Image.LANCZOS), float) / 255
    # Local contrast, so the glasses and the smile survive at this size.
    a = grey(0.6)
    a = a + 0.6 * (a - grey(w / 10)) + 1.3 * (a - grey(w / COLS * 1.8))
    lo, hi = np.percentile(a[body > 0.6], [5, 97.5])
    a = np.clip((a - lo) / (hi - lo), 0, 1)
    rows = np.arange(size[1])[:, None]
    body = np.clip((body - 0.35) / 0.4, 0, 1) * np.clip((size[1] - rows) / (12 * sc.PY), 0, 1)
    out = []
    # Light is the ink on a dark page, shadow on a white one. Neither end is left bare.
    for theme, ink in (("dark", 0.10 + 0.90 * a**0.6), ("light", 0.13 + 0.87 * (1 - a**0.6) ** 0.9)):
        letters, tone, _ = sc.fit(ink * body, theme)
        out += ["".join(r).rstrip() for r in letters]
        out += ["".join(np.where(r == " ", " ", t.astype(str))).rstrip() for r, t in zip(letters, tone)]
        print(theme, int((letters != " ").sum()), "characters")
    OUT.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:3])
