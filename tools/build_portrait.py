#!/usr/bin/env python3
"""Turns a photo into the character grid the scene draws (tools/portrait.txt).

    python3 tools/build_portrait.py photo.jpg mask.png

The mask is white where the person is and black elsewhere. rembg makes one:
    rembg i -om -m isnet-general-use photo.jpg mask.png

Needs Pillow and numpy. The photo itself is not kept in this repo.
"""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageFilter

OUT = pathlib.Path(__file__).resolve().parent / "portrait.txt"
COLS, ROWS = 190, 110
CELL = 3.0 / 5.0  # width / height of one character cell in the scene
CENTRE_X, TOP, WIDTH = 0.565, 0.415, 0.372  # crop, as fractions of the photo
RAMP = " .:;+ixoaXO#%@"


def main(photo, mask):
    im = Image.open(photo).convert("L")
    mk = Image.open(mask).convert("L").resize(im.size)
    W, H = im.size
    w = W * WIDTH
    h = w * ROWS / COLS / CELL
    x, y = W * CENTRE_X - w / 2, H * TOP
    box = tuple(int(v) for v in (x, y, x + w, y + h))
    im, mk = im.crop(box), mk.crop(box)
    m = np.asarray(mk.resize((COLS, ROWS), Image.LANCZOS), float) / 255
    # Local contrast, so the glasses and the smile survive at this size.
    soft = im.filter(ImageFilter.GaussianBlur(w / 14))
    fine = im.filter(ImageFilter.GaussianBlur(w / COLS * 1.8))
    size = (COLS, ROWS)
    a, s, f = (np.asarray(v.resize(size, Image.LANCZOS), float) / 255 for v in (im, soft, fine))
    a = a + 0.45 * (a - s) + 1.5 * (a - f)
    lo, hi = np.percentile(a[m > 0.6], [6, 97])
    a = np.clip((a - lo) / (hi - lo), 0, 1) ** 0.72
    a = 0.09 + 0.91 * a  # keep dark hair faintly visible on a dark card
    a *= np.clip((m - 0.35) / 0.4, 0, 1)
    fade = np.clip((ROWS - np.arange(ROWS)) / 12, 0, 1)[:, None]
    a *= fade
    idx = np.clip(np.round(a * (len(RAMP) - 1)), 0, len(RAMP) - 1).astype(int)
    OUT.write_text("\n".join("".join(RAMP[i] for i in r).rstrip() for r in idx) + "\n")
    print(f"{COLS}x{ROWS} grid, {int((idx > 0).sum())} characters")


if __name__ == "__main__":
    main(*sys.argv[1:3])
