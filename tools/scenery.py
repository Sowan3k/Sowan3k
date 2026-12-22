"""Paints the bamboo, gate, garden, boats and animals, for build_assets.py.

Everything is painted small and grey first, with light, shadow and mist. Then it is
read off cell by cell as characters, the same way build_portrait.py treats the photo.
"""
import html
import math
import random

import numpy as np
from PIL import Image, ImageDraw

RAMP = " .:;+ixoaXO#%@"
SS = 3  # painted pixels per unit of the picture
STONE, GREEN, RED, AMBER = range(4)
# Five steps each. Dark theme: dim to bright light. Light theme: thin to heavy ink.
INKS = {
    "dark": (
        ("#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"),
        ("#1c4427", "#2b7439", "#41a052", "#7cc784", "#ccefc6"),
        ("#5a1b18", "#96281f", "#da3633", "#f0655c", "#ffb9b0"),
        ("#5c4110", "#8f6613", "#d29922", "#eac54f", "#fbe6a2"),
    ),
    "light": (
        ("#bfbec3", "#a5a4a9", "#77767b", "#3a3b40", "#0c0c0e"),
        ("#a8cfa8", "#74ab78", "#44834e", "#265c32", "#10311a"),
        ("#f2aaa4", "#e2665e", "#cf222e", "#931821", "#4b0c12"),
        ("#eac54f", "#d4a72c", "#bf8700", "#7d4e00", "#4d2d00"),
    ),
}


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


class Layer:
    """A small painting: how light each point is, what it is made of, and where there is anything."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        size = (math.ceil(w * SS) + 1, math.ceil(h * SS) + 1)
        self.lum, self.hue, self.on = (Image.new("L", size, 0) for _ in range(3))
        self.pens = [ImageDraw.Draw(i) for i in (self.lum, self.hue, self.on)]

    def flat(self, pts, lum, hue):
        pts = [(x * SS, y * SS) for x, y in pts]
        for pen, v in zip(self.pens, (int(np.clip(lum, 0, 1) * 255), hue, 255)):
            pen.polygon(pts, fill=v)

    def shade(self, pts, light, hue):
        """Fills an outline. light(x, y) gives the brightness at each point, or below 0 for none."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0 = max(0, int(min(xs) * SS)), max(0, int(min(ys) * SS))
        x1, y1 = min(self.lum.width, int(max(xs) * SS) + 2), min(self.lum.height, int(max(ys) * SS) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        mask = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(mask).polygon([(x * SS - x0, y * SS - y0) for x, y in pts], fill=255)
        Y, X = np.mgrid[y0:y1, x0:x1] / SS
        v = np.broadcast_to(light(X, Y), X.shape)
        hit = Image.fromarray((np.asarray(mask) > 0) & (v >= 0))
        self.lum.paste(Image.fromarray((np.clip(v, 0, 1) * 255).astype("uint8")), (x0, y0), hit)
        self.hue.paste(hue, (x0, y0, x1, y1), hit)
        self.on.paste(255, (x0, y0, x1, y1), hit)

    def text(self, theme, x, y, cw=2.4, ch=4, backed=True, dim=1.0):
        """The painting as rows of characters, over bare paper so nothing shows through it."""
        cols, rows = int(self.w / cw), int(self.h / ch)
        box = (0, 0, cols * cw * SS, rows * ch * SS)
        lum = np.asarray(self.lum, float) / 255
        on = np.asarray(self.on, float) / 255
        small = lambda a: np.asarray(Image.fromarray(a.astype("float32")).resize((cols, rows), Image.BOX, box))
        cover = small(on)
        light = small(lum * on) / np.maximum(cover, 1e-3)
        hue = np.asarray(self.hue.resize((cols, rows), Image.NEAREST, box))
        ink = light**0.82 if theme == "dark" else np.clip(1 - light, 0, 1) ** 0.58
        idx = np.round(ink * dim * 13).astype(int)
        idx = np.where(cover > 0.34, np.clip(idx, 1 if theme == "dark" else 0, 13), 0)
        out, paper = [], []
        for r in range(rows):
            for h in np.unique(hue[r][idx[r] > 0]):
                for k in range(5):
                    row = "".join(RAMP[i] if i and q == h and (i - 1) * 5 // 13 == k else " " for i, q in zip(idx[r], hue[r])).rstrip()
                    if row:
                        lead = len(row) - len(row.lstrip())
                        out.append(f'<text class="m z{h}{k}" x="{n(x + lead * cw)}" y="{n(y + (r + 1) * ch)}">{html.escape(row.lstrip())}</text>')
            if backed:
                solid = np.flatnonzero(np.diff(np.r_[0, cover[r] > 0.34, 0]))
                paper += [f"M{n(x + a * cw)} {n(y + r * ch + 0.6)}h{n((b - a) * cw)}v{n(ch + 0.2)}h{n((a - b) * cw)}z" for a, b in zip(solid[::2], solid[1::2])]
        back = f'<path class="paper" d="{"".join(paper)}"/>' if paper else ""
        return f'<g style="font-size:{n(cw / 0.6)}px">{back}{"".join(out)}</g>'


def style(theme, bg):
    return f".paper {{ fill: {bg}; }}\n" + "\n".join(f".z{h}{k} {{ fill: {v}; }}" for h, inks in enumerate(INKS[theme]) for k, v in enumerate(inks))


def mist(theme, amount, glow=0.0):
    """Far things sink into the background: night in the dark theme, pale morning in the light one."""
    far = 0.03 + glow if theme == "dark" else 1.0
    return lambda v: v * (1 - amount) + far * amount


def noise(rng, scale=1.0):
    a = [(rng.uniform(0.15, 1.1) * scale, rng.uniform(0.15, 1.1) * scale, rng.uniform(0, 6.3)) for _ in range(5)]
    return lambda X, Y: sum(np.sin(p * X + q * Y + s) for p, q, s in a) / 5


def leaf(L, x, y, angle, length, width, lum, fog, hue=GREEN):
    c, s = math.cos(angle), math.sin(angle)
    at = lambda u, v: (x + u * c - v * s, y + u * s + v * c)
    tip, sag = at(length, length * 0.08), at(length * 0.35, 0)
    L.flat([at(0, 0), at(length * 0.3, -width / 2), at(length * 0.6, -width * 0.36), tip, sag], fog(lum), hue)
    L.flat([at(0, 0), sag, tip, at(length * 0.6, width * 0.36), at(length * 0.3, width / 2)], fog(lum * 0.62), hue)


def cane(L, x, foot, top, rad, fog, rng, leaves=True):
    """One bamboo stem lit from the left, with pale rings at its joints and hanging leaves."""
    lean = rng.uniform(-0.025, 0.025)
    joints, y = [], foot + rng.uniform(0, 30)
    while y > top - 60:
        joints.append(y)
        y -= rad * rng.uniform(7.5, 9.5) + 12
    J, tint = np.array(joints[::-1]), rng.uniform(0.85, 1.1)

    def light(X, Y):
        u = (X - (x + lean * (foot - Y))) / rad
        body = 0.16 + 0.74 * np.clip(1 - (u + 0.38) ** 2 * 1.15, 0, 1) * tint
        body = body + 0.10 * np.clip(u - 0.72, 0, 1) * 3  # a little light from behind
        d = np.min(np.abs(Y[..., None] - J), axis=-1)
        below = Y - J[np.clip(np.searchsorted(J, Y) - 1, 0, len(J) - 1)]
        body = np.where((below > 0) & (below < 9), body * (0.55 + below * 0.05), body)
        body = np.where(d < 1.5, np.maximum(body, 0.42) * 1.25, body)
        return np.where(np.abs(u) <= 1 + 0.16 * (d < 1.8), fog(np.clip(body, 0, 1)), -1)

    reach = rad * 1.3 + abs(lean) * (foot - top)
    L.shade([(x - reach, top), (x + reach, top), (x + reach, foot), (x - reach, foot)], light, GREEN)
    if not leaves:
        return
    side = rng.choice((-1, 1))
    for y in joints:
        if y > top + (foot - top) * 0.62 or y < top - 30:
            continue
        side = -side
        for way in ((side, -side) if rng.random() < 0.45 else (side,)):
            x0, reach = x + lean * (foot - y) + way * rad, rad * rng.uniform(4, 7.5)
            x1, y1 = x0 + way * reach, y - reach * rng.uniform(0.25, 0.8)
            L.flat([(x0, y - 0.7), (x1, y1 - 0.5), (x1, y1 + 0.5), (x0, y + 0.7)], fog(0.45), GREEN)
            for t in (0.45, 0.75, 1.0):
                bx, by = x0 + (x1 - x0) * t, y + (y1 - y) * t
                for _ in range(rng.randint(3, 5)):
                    droop = math.radians(rng.uniform(5, 78))
                    a = droop if way > 0 else math.pi - droop
                    leaf(L, bx, by, a, rad * rng.uniform(2.6, 4.6) + 6, rad * 0.42 + 2.1, rng.uniform(0.4, 1.0), fog)


def tube(L, x0, x1, y, rad, rng, cut=False):
    """A lying length of bamboo, lit from above."""
    marks = np.arange(x0 + rng.uniform(14, 24), x1, rad * 5.2)

    def light(X, Y):
        u = (Y - y) / rad
        v = 0.15 + 0.8 * np.clip(1 - (u + 0.4) ** 2 * 1.1, 0, 1)
        d = np.min(np.abs(X[..., None] - marks), axis=-1)
        return np.where(d < 1.3, np.minimum(1, v * 1.3 + 0.12), np.where(d < 4, v * 0.7, v))

    end = rad * 1.5 if cut else 0  # the slanted mouth
    L.shade([(x0, y - rad), (x1 - end, y - rad), (x1, y + rad), (x0, y + rad)], light, GREEN)
    if cut:
        L.flat([(x1 - end, y - rad), (x1, y + rad), (x1 - end * 0.75, y + rad * 0.5)], 0.12, GREEN)


def boulder(L, cx, base, w, h, rng, moss=0.0, fog=lambda v: v):
    bumps = [rng.uniform(0.86, 1.08) for _ in range(9)]
    pts = [(cx + math.cos(a) * w / 2 * b, base - max(0, math.sin(a)) * h * b) for a, b in zip(np.linspace(0, math.pi, 9), bumps)]
    grain = noise(rng, 0.8)

    def light(X, Y):
        u, v = (X - cx) / (w / 2), (base - Y) / h
        return fog(np.clip(0.2 + 0.55 * v - 0.3 * u + 0.16 * grain(X, Y), 0.05, 1))

    L.shade(pts, light, STONE)
    if moss:
        L.shade([(px, py) for px, py in pts if py < base - h * (1 - moss)] or pts, lambda X, Y: np.where(grain(X * 1.7, Y * 1.7) > -0.05, light(X, Y) * 0.85, -1), GREEN)


def torii(L, cx, base, height, fog=lambda v: v):
    """The red gate: two leaning pillars, a tie beam, and a curved lintel with a dark cap."""
    half, r = height * 0.40, height * 0.042

    def pillar(side):
        def light(X, Y):
            u = (X - (cx + side * (half + (Y - base) * 0.045))) / r
            v = np.where(np.abs(u) <= 1, 0.18 + 0.72 * np.clip(1 - (u + 0.4) ** 2 * 1.1, 0, 1), -1)
            return np.where(v < 0, -1, fog(v * np.where(Y > base - height * 0.07, 0.35, 1)))
        edge = cx + side * half
        L.shade([(edge - r * 2.5, base - height * 0.9), (edge + r * 2.5, base - height * 0.9), (edge + r * 2.5, base), (edge - r * 2.5, base)], light, RED)

    def beam(y, thick, reach, curve, top, bottom, hue):
        xs = np.linspace(-reach, reach, 25)
        up = lambda x: curve * (abs(x) / reach) ** 2.4
        pts = [(cx + x, y - up(x)) for x in xs] + [(cx + x * 0.985, y + thick - up(x)) for x in xs[::-1]]
        lift = lambda X: curve * (np.abs(X - cx) / reach) ** 2.4
        L.shade(pts, lambda X, Y: fog(top + (bottom - top) * np.clip((Y - y + lift(X)) / thick, 0, 1)), hue)

    pillar(-1)
    pillar(1)
    beam(base - height * 0.66, height * 0.055, half * 1.22, 0, 0.8, 0.25, RED)
    L.flat([(cx - r, base - height * 0.86), (cx + r, base - height * 0.86), (cx + r, base - height * 0.66), (cx - r, base - height * 0.66)], fog(0.5), RED)
    beam(base - height * 0.90, height * 0.055, half * 1.42, height * 0.04, 0.75, 0.3, RED)
    beam(base - height * 0.965, height * 0.065, half * 1.55, height * 0.055, 0.95, 0.4, RED)
    beam(base - height * 0.995, height * 0.03, half * 1.6, height * 0.06, 0.3, 0.12, STONE)


def lantern(L, cx, base, height, rng):
    """A stone garden lantern. The caller lights the window."""
    grain, u = noise(rng, 1.0), height / 100

    def block(top_y, bottom_y, top_w, bottom_w, bow=0.0, tone=1.0):
        a, b = base - top_y * u, base - bottom_y * u
        pts = [(cx - top_w * u, a), (cx + top_w * u, a), (cx + bottom_w * u, b), (cx, b + bow * u), (cx - bottom_w * u, b)]
        w = max(top_w, bottom_w) * u
        L.shade(pts, lambda X, Y: np.clip(tone * (0.66 - 0.3 * (X - cx) / w - 0.22 * (Y - a) / (b - a + 1) + 0.13 * grain(X, Y)), 0.06, 1), STONE)

    block(8, 0, 20, 24, 2)
    block(14, 8, 14, 19, 1, 0.85)
    block(46, 14, 6.5, 8.5, 0, 0.9)
    block(53, 46, 19, 10, 0, 1.0)
    block(72, 53, 12.5, 12.5, 0, 0.75)
    block(84, 71, 9, 29, 3, 1.1)
    block(87, 82, 6, 10, 0, 0.9)
    block(100, 86, 1.5, 6, 1, 1.05)


def koi(L, x, y, size, seed, part):
    """A koi from above, swimming right. body and tail are painted apart so the tail can beat."""
    rng = random.Random(seed)
    grain = noise(rng, 0.35)
    s = size / 100
    at = lambda px, py: (x + px * s, y + py * s)
    if part == "tail":
        for way in (-1, 1):
            L.shade([at(22, 0), at(8, way * 7), at(-8, way * 15), at(-2, way * 4)], lambda X, Y: 0.5 + 0.35 * (X - x) / (22 * s), STONE)
        return
    for way in (-1, 1):
        L.shade([at(76, way * 8), at(62, way * 17), at(50, way * 21), at(47, way * 18), at(60, way * 8)], lambda X, Y: 0.72 - 0.5 * np.abs(Y - y) / (21 * s), STONE)
    spine = [(18, 2.2), (30, 5.5), (45, 9), (60, 11.5), (74, 11.5), (86, 9), (94, 6), (99, 2)]
    pts = [at(a, -b) for a, b in spine] + [at(a, b) for a, b in spine[::-1]]
    light = lambda X, Y: np.clip(1.02 - 0.55 * (np.abs(Y - y) / (12 * s)) ** 2 - 0.12 * np.clip((Y - y) / (12 * s), 0, 1), 0.25, 1)
    L.shade(pts, light, STONE)
    L.shade(pts, lambda X, Y: np.where(grain((X - x) / s, (Y - y) / s) > -0.05, light(X, Y) * 0.72, -1), RED)
    for way in (-1, 1):
        L.flat([at(90, way * 5), at(93, way * 5), at(93, way * 3.2), at(90, way * 3.2)], 0.05, STONE)


def boat(L, w, h):
    """A wooden boat under one full sail."""
    mast, deck = w * 0.52, h * 0.78
    ribs = h * 0.115
    sail = [(mast - w * 0.30, h * 0.06), (mast + w * 0.10, h * 0.02), (mast + w * 0.32, h * 0.30), (mast + w * 0.30, h * 0.52), (mast + w * 0.14, h * 0.70), (mast - w * 0.30, h * 0.70), (mast - w * 0.20, h * 0.38)]
    L.shade(sail, lambda X, Y: np.where((Y % ribs) < 0.7, 0.45, 0.55 + 0.42 * np.sin(np.clip((X - mast + w * 0.3) / (w * 0.62), 0, 1) * 2.6)), STONE)
    L.flat([(mast - 0.5, 0), (mast + 0.5, 0), (mast + 0.5, deck), (mast - 0.5, deck)], 0.35, STONE)
    hull = [(0, deck - h * 0.06), (w * 0.14, deck + h * 0.02), (w * 0.8, deck + h * 0.02), (w, deck - h * 0.12), (w * 0.86, h), (w * 0.16, h)]
    L.shade(hull, lambda X, Y: 0.72 - 0.6 * (Y - deck) / (h - deck), STONE)


def bird(L, w, h, lift):
    """A bird from the side with its wings at lift, from 1 (up) to -1 (down)."""
    c, m, t = w / 2, h / 2, 0.05 * w
    L.flat([(c - 0.20 * w, m + t * 0.2), (c, m - t), (c + 0.2 * w, m), (c + 0.27 * w, m + t * 0.4), (c + 0.1 * w, m + t), (c - 0.1 * w, m + t)], 0.92, STONE)
    for way, tone in ((-1, 0.7), (1, 1.0)):
        a, b = (c + way * 0.24 * w, m - lift * 0.30 * h), (c + way * 0.48 * w, m - lift * 0.36 * h + 0.10 * h)
        L.flat([(c - 0.06 * w, m), a, b, (a[0] - way * 0.02 * w, a[1] + 0.13 * h), (c + 0.08 * w, m + t * 0.5)], tone, STONE)
