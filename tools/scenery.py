"""Paints the scenes and turns paintings into characters, for build_assets.py.

A Layer is a small painting made with light, shadow and mist. fit() then reads it off
cell by cell. For every cell it tries each character in each ink and keeps the one that
looks most like that piece of the painting, so an edge becomes a slash and a stem a bar.
"""
import functools
import html
import math
import pathlib
import random
import re

import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT = pathlib.Path(__file__).resolve().parent / "fonts" / "JetBrainsMono-Regular.ttf"
CHARS = "".join(map(chr, range(33, 127)))
PX, PY = 6, 10  # points compared in each cell
BASE = 0.8  # where a row's baseline sits in its cell
SS = 3  # painted pixels per unit of the picture
STONE, GREEN, RED, AMBER = range(4)
GROUND = {"dark": "#0d1117", "light": "#ffffff"}
# Five inks each, from faint to strong against the theme's background.
INKS = {
    "dark": (
        ("#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"),
        ("#1c4427", "#2b7439", "#41a052", "#7cc784", "#ccefc6"),
        ("#5a1b18", "#96281f", "#da3633", "#f0655c", "#ffb9b0"),
        ("#5c4110", "#8f6613", "#d29922", "#eac54f", "#fbe6a2"),
    ),
    "light": (
        ("#bfbec3", "#a5a4a9", "#77767b", "#3a3b40", "#0c0c0e"),
        ("#a3cfa5", "#6fae78", "#3f8a4c", "#1f5f2e", "#0b2e15"),
        ("#f2aaa4", "#e2665e", "#cf222e", "#931821", "#4b0c12"),
        ("#eac54f", "#d4a72c", "#bf8700", "#7d4e00", "#4d2d00"),
    ),
}


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


# Characters


def soft(a, r=0.8):
    q = np.arange(-3, 4)
    k = np.exp(-q * q / (2 * r * r))
    k /= k.sum()
    for axis in (0, 1):
        pad = np.pad(a, [(3, 3) if i == axis else (0, 0) for i in (0, 1)], mode="edge")
        a = sum(w * np.take(pad, range(i, i + a.shape[axis]), axis=axis) for i, w in enumerate(k))
    return a


@functools.cache
def shapes():
    font, out = ImageFont.truetype(FONT, 40), []
    for ch in CHARS:
        im = Image.new("L", (72, 120), 0)
        ImageDraw.Draw(im).text((24, 40 + 40 * BASE), ch, font=font, fill=255, anchor="ls")
        a = np.asarray(im.resize((PX * 3, PY * 3), Image.BOX), float) / 255
        out.append(soft(a)[PY : 2 * PY, PX : 2 * PX].ravel())
    return np.array(out)


def one_way(a):
    """How strongly a mark runs in a single direction, from 0 for a dot to 1 for a bar."""
    y, x = np.gradient(np.pad(a, 1))
    xx, yy, xy = (x * x).sum(), (y * y).sum(), (x * y).sum()
    return math.hypot(xx - yy, 2 * xy) / (xx + yy)


@functools.cache
def strengths(theme, hue):
    grey = lambda c: sum(int(c[i : i + 2], 16) * q for i, q in ((1, 0.3), (3, 0.59), (5, 0.11)))
    v = [abs(grey(c) - grey(GROUND[theme])) for c in INKS[theme][hue]]
    return [q / v[-1] for q in v]


def fit(ink, theme, hue=None, variety=2.5, seed=0):
    """ink is a painting, 0 for bare ground to 1 for the strongest mark, PX by PY points a cell."""
    rows, cols = ink.shape[0] // PY, ink.shape[1] // PX
    P = soft(ink)[: rows * PY, : cols * PX].reshape(rows, PY, cols, PX).swapaxes(1, 2).reshape(-1, PY * PX)
    hue = np.zeros(len(P), int) if hue is None else hue.ravel()
    G, rng = shapes(), np.random.default_rng(seed)
    cover = G.mean(1)
    top = np.sort(cover)[-4:].mean()
    lines = np.array([one_way(g.reshape(PY, PX)) for g in G])
    glyph, tone = np.full(len(P), -1), np.zeros(len(P), int)
    for h in np.unique(hue):
        at = np.flatnonzero((hue == h) & (P.mean(1) > 0.012))
        if not len(at):
            continue
        patch = P[at] * top
        match, best = patch @ G.T, np.zeros(len(at))
        # Flat tone has no direction, so bars and slashes should not fill it.
        flat = np.clip(1 - 2.5 * patch.std(1) / (patch.mean(1) + 1e-6), 0, 1)
        stray = lines * (flat * patch.mean(1))[:, None] * 5
        for k, c in enumerate(strengths(theme, h)):
            # Squared difference, plus a push to pair thin characters with faint inks.
            cost = c * c * (G**2).sum(1) - 2 * c * match + variety * PX * PY * (cover - top * c) ** 2 / 4
            j = (cost + stray + rng.normal(0, 0.04, match.shape) * patch.mean(1)[:, None]).argmin(1)
            v = cost[np.arange(len(at)), j]
            m = v < best - 1e-4
            best[m] = v[m]
            glyph[at[m]], tone[at[m]] = j[m], k
    letters = np.array(list(CHARS) + [" "])
    return letters[glyph].reshape(rows, cols), tone.reshape(rows, cols), hue.reshape(rows, cols)


def rows_of(cells, x, y, cw, ch):
    """The characters as SVG text, one string per row, with an element for each ink."""
    letters, tone, hue = cells
    out = []
    for r in range(len(letters)):
        line = []
        key = np.where(letters[r] == " ", -1, hue[r] * 5 + tone[r])
        for q in np.unique(key[key >= 0]):
            row = "".join(np.where(key == q, letters[r], " "))
            for run in re.finditer(r"\S+(?: {1,20}\S+)*", row):  # long gaps are slow to draw
                line.append(f'<text class="m z{q // 5}{q % 5}" x="{n(x + run.start() * cw)}" y="{n(y + (r + BASE) * ch)}">{html.escape(run[0])}</text>')
        out.append("".join(line))
    return out


def style(theme):
    return f".paper {{ fill: {GROUND[theme]}; }}\n" + "\n".join(f".z{h}{k} {{ fill: {v}; }}" for h, inks in enumerate(INKS[theme]) for k, v in enumerate(inks))


# Paint


class Layer:
    """A painting. vis is how clearly things show through the mist, from 1 near to 0 far."""

    def __init__(self, theme, w, h):
        self.theme, self.w, self.h, self.vis = theme, w, h, 1.0
        size = (math.ceil(w * SS) + 1, math.ceil(h * SS) + 1)
        self.ink, self.hue, self.on = (Image.new("L", size, 0) for _ in range(3))
        self.pens = [ImageDraw.Draw(i) for i in (self.ink, self.hue, self.on)]

    def mark(self, lum, hue, vis=None):
        """Light on a dark page is ink. On a white page the shadow is, but colours keep some."""
        lum = np.clip(lum, 0, 1)
        if self.theme == "light":
            most, span = ((1, 0.93), (1, 0.88), (0.95, 0.62), (0.8, 0.45))[hue]
            lum = 1.12 * (most - span * lum)  # thin letters look paler on white
        return np.clip(lum * (self.vis if vis is None else vis), 0, 1)

    def flat(self, pts, lum, hue):
        pts = [(x * SS, y * SS) for x, y in pts]
        for pen, v in zip(self.pens, (int(self.mark(lum, hue) * 255), hue, 255)):
            pen.polygon(pts, fill=v)

    def shade(self, pts, light, hue, vis=None):
        """Fills an outline. light(x, y) gives the brightness at each point, or below 0 for none."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        x0, y0 = max(0, int(min(xs) * SS)), max(0, int(min(ys) * SS))
        x1, y1 = min(self.ink.width, int(max(xs) * SS) + 2), min(self.ink.height, int(max(ys) * SS) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        mask = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(mask).polygon([(x * SS - x0, y * SS - y0) for x, y in pts], fill=255)
        Y, X = np.mgrid[y0:y1, x0:x1] / SS
        v = np.broadcast_to(light(X, Y), X.shape)
        hit = Image.fromarray((np.asarray(mask) > 0) & (v >= 0))
        self.ink.paste(Image.fromarray((self.mark(v, hue, vis and vis(X, Y)) * 255).astype("uint8")), (x0, y0), hit)
        self.hue.paste(hue, (x0, y0, x1, y1), hit)
        self.on.paste(255, (x0, y0, x1, y1), hit)

    def wash(self, ink, hue=STONE):
        """Lays ink straight onto the ground, for mist, water and glow."""
        Y, X = np.mgrid[0 : self.ink.height, 0 : self.ink.width] / SS
        v = np.clip(ink(X, Y), 0, 1)
        hit = Image.fromarray(v > 0.004)
        self.ink.paste(Image.fromarray((v * 255).astype("uint8")), (0, 0), hit)
        self.hue.paste(hue, (0, 0, *self.hue.size), hit)

    def edge(self, fade, w=None, x=0):
        """Thins the ink towards the sides of a picture w wide, with this painting at x in it."""
        at = np.arange(self.ink.width) / SS + x
        near = np.clip(np.minimum(at, (w or self.w) - at) / fade, 0, 1)
        self.ink = Image.fromarray((np.asarray(self.ink) * near).astype("uint8"))
        return self

    def rows(self, x, y, cw=2.4, ch=4, seed=0, variety=2.5):
        cols, lines = int(self.w / cw), int(self.h / ch)
        box = (0, 0, cols * cw * SS, lines * ch * SS)
        small = lambda a, size: np.asarray(Image.fromarray(a.astype("float32")).resize(size, Image.BOX, box))
        ink, hue = np.asarray(self.ink, float) / 255, np.asarray(self.hue)
        kinds = np.stack([small(ink * (hue == h), (cols, lines)) for h in range(4)])
        self.cover = small(np.asarray(self.on, float) / 255, (cols, lines))
        return rows_of(fit(small(ink, (cols * PX, lines * PY)), self.theme, kinds.argmax(0), variety, seed), x, y, cw, ch)

    def text(self, x, y, cw=2.4, ch=4, backed=True, seed=0):
        """The painting as characters, over bare ground so nothing shows through it."""
        rows, paper = self.rows(x, y, cw, ch, seed), []
        if backed:
            for r, line in enumerate(self.cover > 0.5):
                edge = np.flatnonzero(np.diff(np.r_[0, line, 0]))
                paper += [f"M{n(x + a * cw)} {n(y + r * ch)}h{n((b - a) * cw)}v{n(ch + 0.1)}h{n((a - b) * cw)}z" for a, b in zip(edge[::2], edge[1::2])]
        back = f'<path class="paper" d="{"".join(paper)}"/>' if paper else ""
        return f'<g style="font-size:{n(cw / 0.6)}px">{back}{"".join(rows)}</g>'


def noise(rng, scale=1.0, waves=7):
    a = [(rng.uniform(0.12, 1.1) * scale * rng.choice((-1, 1)), rng.uniform(0.12, 1.1) * scale, rng.uniform(0, 6.3)) for _ in range(waves)]
    return lambda X, Y: sum(np.sin(p * X + q * Y + s) for p, q, s in a) / waves**0.5 / 1.4


def grit(rng, size=64):
    """Speckle, for moss and gravel."""
    table = np.random.default_rng(rng.randrange(1 << 30)).uniform(-1, 1, (size, size))

    def at(u, v):
        a, b = np.floor(u), np.floor(v)
        s, t = u - a, v - b
        s, t, a, b = s * s * (3 - 2 * s), t * t * (3 - 2 * t), a.astype(int), b.astype(int)
        g = lambda i, j: table[(a + i) % size, (b + j) % size]
        return (g(0, 0) * (1 - s) + g(1, 0) * s) * (1 - t) + (g(0, 1) * (1 - s) + g(1, 1) * s) * t

    return at


# Bamboo


def leaf(L, x, y, angle, length, width, lum, hue=GREEN):
    """A pointed blade with a lit half and a shaded half."""
    c, s = math.cos(angle), math.sin(angle)
    at = lambda u, v: (x + u * c - v * s, y + u * s + v * c)
    tip, mid = at(length, length * 0.1), at(length * 0.45, length * 0.015)
    L.flat([at(0, 0), at(length * 0.22, -width / 2), at(length * 0.55, -width * 0.38), tip, mid], lum, hue)
    L.flat([at(0, 0), mid, tip, at(length * 0.55, width * 0.45), at(length * 0.22, width / 2)], lum * 0.55, hue)


def spray(L, x, y, way, size, rng, fullness=1.0):
    """A thin branch that arcs out from a joint, with blades hanging from it in fans."""
    rise, pts = rng.uniform(0.15, 0.55), []
    for t in np.linspace(0, 1, 7):
        pts.append((x + way * size * t, y - size * (rise * t - 0.42 * t * t)))
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        t = max(0.35, size * 0.012)
        L.flat([(ax, ay - t), (bx, by - t), (bx, by + t), (ax, ay + t)], 0.5, GREEN)
    for bx, by in pts[2:]:
        for _ in range(max(2, round(rng.uniform(3, 5) * fullness))):
            droop = math.radians(rng.triangular(-12, 95, 42))
            leaf(L, bx + rng.uniform(-1, 1), by + rng.uniform(-1, 1), droop if way > 0 else math.pi - droop, size * rng.uniform(0.32, 0.6), size * rng.uniform(0.055, 0.085) + 0.7, rng.triangular(0.25, 1.0, 0.62))


def cane(L, x, foot, top, rad, rng, lean=None):
    """One stem lit from the left, with a pale ring and a dark band at each joint. Returns the joints."""
    lean = rng.uniform(-0.03, 0.03) if lean is None else lean
    joints, y = [], foot + rng.uniform(0, 30)
    while y > top - 60:
        joints.append(y)
        y -= rad * rng.uniform(7.5, 9.5) + 12
    J, tint = np.array(joints[::-1]), rng.uniform(0.8, 1.1)
    grain = noise(rng, 0.25)

    def light(X, Y):
        u = (X - (x + lean * (foot - Y))) / rad
        body = (0.14 + 0.76 * np.clip(1 - (u + 0.36) ** 2 * 1.1, 0, 1)) * tint + 0.09 * grain(X * 3, Y)
        body = body + 0.3 * np.clip(u - 0.7, 0, 1)  # light from behind catches the far edge
        near = J[np.clip(np.searchsorted(J, Y), 0, len(J) - 1)]
        above = J[np.clip(np.searchsorted(J, Y) - 1, 0, len(J) - 1)]
        d = np.minimum(np.abs(Y - near), np.abs(Y - above))
        ring = max(0.7, rad * 0.22)
        body = np.where((Y - above > 0) & (Y - above < ring * 5), body * (0.45 + 0.11 * (Y - above) / ring), body)
        body = np.where(d < ring, np.maximum(body, 0.4) * 1.3, body)
        return np.where(np.abs(u) <= 1 + 0.18 * (d < ring), np.clip(body, 0.02, 1), -1)

    reach = rad * 1.3 + abs(lean) * (foot - top)
    L.shade([(x - reach, top), (x + reach, top), (x + reach, foot), (x - reach, foot)], light, GREEN)
    return [(x + lean * (foot - j), j) for j in joints if top - 20 < j < foot]


def tube(L, x0, x1, y, rad, rng, cut=False):
    """A lying length of bamboo, lit from above."""
    marks = np.arange(x0 + rng.uniform(14, 24), x1 - 6, rad * 5.2)

    def light(X, Y):
        u = (Y - y) / rad
        v = 0.12 + 0.84 * np.clip(1 - (u + 0.42) ** 2 * 1.15, 0, 1)
        d = np.min(np.abs(X[..., None] - marks), axis=-1)
        return np.where(d < 1.2, np.minimum(1, v * 1.3 + 0.15), np.where(d < 4, v * 0.6, v))

    end = rad * 1.7 if cut else 0  # the slanted mouth
    L.shade([(x0, y - rad), (x1 - end, y - rad), (x1, y + rad), (x0, y + rad)], light, GREEN)
    if cut:
        L.flat([(x1 - end, y - rad * 0.9), (x1 - rad * 0.2, y + rad * 0.8), (x1 - end * 0.8, y + rad * 0.45)], 0.05, GREEN)


# Stone and wood


def boulder(L, cx, base, w, h, rng, moss=0.0):
    bumps = [rng.uniform(0.84, 1.08) for _ in range(11)]
    pts = [(cx + math.cos(a) * w / 2 * b, base - max(0, math.sin(a)) ** 0.8 * h * b) for a, b in zip(np.linspace(0, math.pi, 11), bumps)]
    grain, tilt = noise(rng, 0.9), rng.uniform(0.2, 0.6)

    def light(X, Y):
        u, v = (X - cx) / (w / 2), (base - Y) / h
        face = np.where(u > tilt - v * 0.5, 0.55, 1)  # one side turns away from the light
        return np.clip((0.26 + 0.62 * v - 0.18 * u) * face + 0.13 * grain(X, Y), 0.04, 1)

    L.shade(pts, light, STONE)
    if moss:
        L.shade(pts, lambda X, Y: np.where((base - Y) / h + 0.2 * grain(X * 1.5, Y * 1.5) > 1 - moss, light(X, Y) * 0.8, -1), GREEN)


def torii(L, cx, base, height):
    """The red gate: two leaning pillars, a tie beam, a rope, and a curved lintel with a dark cap."""
    half, r = height * 0.40, height * 0.042

    def pillar(side):
        def light(X, Y):
            u = (X - (cx + side * (half + (Y - base) * 0.045))) / r
            v = np.where(np.abs(u) <= 1, 0.16 + 0.78 * np.clip(1 - (u + 0.4) ** 2 * 1.1, 0, 1), -1)
            return np.where(v < 0, -1, v * np.where(Y > base - height * 0.07, 0.3, 1) * np.where((Y > base - height * 0.90) & (Y < base - height * 0.83), 0.5, 1))

        edge = cx + side * half
        L.shade([(edge - r * 2.5, base - height * 0.9), (edge + r * 2.5, base - height * 0.9), (edge + r * 2.5, base), (edge - r * 2.5, base)], light, RED)

    def beam(y, thick, reach, curve, top, bottom, hue):
        xs = np.linspace(-reach, reach, 25)
        up = lambda x: curve * (np.abs(x) / reach) ** 2.4
        pts = [(cx + x, y - up(x)) for x in xs] + [(cx + x * 0.985, y + thick - up(x)) for x in xs[::-1]]
        L.shade(pts, lambda X, Y: top + (bottom - top) * np.clip((Y - y + up(X - cx)) / thick, 0, 1), hue)

    pillar(-1)
    pillar(1)
    beam(base - height * 0.66, height * 0.055, half * 1.22, 0, 0.85, 0.2, RED)
    L.flat([(cx - r, base - height * 0.86), (cx + r, base - height * 0.86), (cx + r, base - height * 0.66), (cx - r, base - height * 0.66)], 0.45, RED)
    beam(base - height * 0.90, height * 0.055, half * 1.42, height * 0.04, 0.8, 0.25, RED)
    beam(base - height * 0.965, height * 0.065, half * 1.55, height * 0.055, 1.0, 0.35, RED)
    beam(base - height * 0.995, height * 0.03, half * 1.6, height * 0.06, 0.45, 0.1, STONE)
    # A straw rope under the tie beam, with folded paper.
    sag = lambda x: base - height * 0.60 + height * 0.05 * (1 - (x / half) ** 2)
    xs = np.linspace(-half, half, 21)
    t = height * 0.013
    L.shade([(cx + x, sag(x) - t) for x in xs] + [(cx + x, sag(x) + t) for x in xs[::-1]], lambda X, Y: (0.7 if L.theme == "dark" else 0.4) + 0.25 * np.sin((X + Y) * 9 / t / 3), STONE)
    for k in (-0.6, -0.2, 0.2, 0.6):
        x, y, s = cx + k * half, sag(k * half) + t, height * 0.022
        for q in range(3):
            dx = s * 0.5 * (q % 2)
            L.flat([(x - s * 0.6 + dx, y + q * s * 1.5), (x + s * 0.5 + dx, y + q * s * 1.5), (x + s * 0.8 + dx, y + (q + 1) * s * 1.5), (x - s * 0.3 + dx, y + (q + 1) * s * 1.5)], (1.0 if q % 2 else 0.85) - (0 if L.theme == "dark" else 0.35), STONE)


def lantern(L, cx, base, height, rng):
    """A stone garden lantern with a lit window."""
    grain, u = noise(rng, 1.0), height / 100

    def block(top_y, bottom_y, top_w, bottom_w, bow=0.0, tone=1.0):
        a, b = base - top_y * u, base - bottom_y * u
        pts = [(cx - top_w * u, a), (cx + top_w * u, a), (cx + bottom_w * u, b), (cx + bottom_w * u * 0.5, b + bow * u), (cx - bottom_w * u * 0.5, b + bow * u), (cx - bottom_w * u, b)]
        w = max(top_w, bottom_w) * u
        L.shade(pts, lambda X, Y: np.clip(tone * (0.68 - 0.36 * (X - cx) / w - 0.25 * (Y - a) / (b - a + 1) + 0.1 * grain(X, Y)), 0.05, 1), STONE)

    block(8, 0, 20, 24, 2)
    block(14, 8, 14, 19, 1, 0.8)
    block(46, 14, 8, 10, 0, 0.95)
    block(53, 46, 19, 10, 0)
    block(72, 53, 12.5, 12.5, 0, 0.7)
    block(84, 71, 9, 30, 3, 1.15)
    L.flat([(cx - 13 * u, base - 71 * u), (cx + 13 * u, base - 71 * u), (cx + 13 * u, base - 68 * u), (cx - 13 * u, base - 68 * u)], 0.08, STONE)
    block(87, 82, 6, 10, 0, 0.9)
    block(100, 86, 1.5, 6, 1, 1.05)
    L.flat([(cx - 7 * u, base - 67 * u), (cx + 7 * u, base - 67 * u), (cx + 7 * u, base - 55 * u), (cx - 7 * u, base - 55 * u)], 0.95 if L.theme == "dark" else 0.25, AMBER)
    L.flat([(cx - 0.7 * u, base - 67 * u), (cx + 0.7 * u, base - 67 * u), (cx + 0.7 * u, base - 55 * u), (cx - 0.7 * u, base - 55 * u)], 0.1, STONE)


# Maple


def branch(L, pts, thick):
    for (ax, ay), (bx, by), t in zip(pts, pts[1:], np.linspace(1, 0.35, len(pts) - 1)):
        t = thick * t / 2
        L.flat([(ax, ay - t), (bx, by - t), (bx, by), (ax, ay)], 0.55, STONE)
        L.flat([(ax, ay), (bx, by), (bx, by + t), (ax, ay + t)], 0.2, STONE)


def maple_leaf(L, x, y, r, turn, lum):
    pts = []
    for k, reach in enumerate((1, 0.4, 0.85, 0.35, 0.6, 0.3, 0.6, 0.35, 0.85, 0.4)):
        a = turn + k * math.pi / 5
        pts.append((x + math.cos(a) * r * reach, y + math.sin(a) * r * reach * 0.8))
    L.flat(pts, lum, RED)


def pad(L, cx, cy, wide, tall, count, rng, size=4.2):
    """A flat cloud of maple leaves, bright on top and dark underneath."""
    spots = sorted(((rng.gauss(0, 0.42), rng.gauss(0, 0.42)) for _ in range(count)), key=lambda p: -p[1])
    for u, v in spots:
        if abs(u) < 1.1 and abs(v) < 1.1:
            lum = 0.52 - 0.5 * v + rng.uniform(-0.2, 0.22)
            maple_leaf(L, cx + u * wide, cy + v * tall + abs(u) * tall * 0.45, size * rng.uniform(0.75, 1.25), rng.uniform(0, 6.3), min(1, max(0.12, lum)))


# Animals and boats


def koi(L, x, y, size, seed, part):
    """A koi from above, swimming right. Its tail is painted apart, so it can beat."""
    rng, day = random.Random(seed), L.theme == "light"
    grain, s = noise(rng, 0.2, 5), size / 100
    at = lambda px, py: (x + px * s, y + py * s)
    if part == "tail":
        for way in (-1, 1):
            L.shade([at(26, 0), at(16, way * 4), at(6, way * 9), at(-4, way * 12), at(-13, way * 12.5), at(-8, way * 7), at(-1, way * 3), at(3, 0)], lambda X, Y: 0.55 + 0.35 * (X - x) / (22 * s) - 0.2 * (np.sin((Y - y) * 5 / s / 4) > 0.4), STONE)
        return
    for way in (-1, 1):
        L.shade([at(78, way * 9), at(72, way * 15), at(65, way * 20), at(57, way * 22.5), at(51, way * 21), at(50, way * 17), at(56, way * 12), at(62, way * 8)], lambda X, Y: (0.55 if day else 0.8) - 0.4 * np.abs(Y - y) / (24 * s), STONE)
        L.flat([at(42, way * 6), at(36, way * 13), at(29, way * 14), at(33, way * 5)], 0.5, STONE)
    spine = [(16, 1.8), (24, 3.8), (36, 7.2), (50, 10.6), (62, 12.2), (74, 12), (84, 10), (92, 7), (98, 3.4), (100, 1)]
    pts = [at(a, -b) for a, b in spine] + [at(a, b) for a, b in spine[::-1]]

    def light(X, Y):
        across = (Y - y) / (12.2 * s)
        scales = 0.05 * np.sin((X - x) * 2.2 / s / 2) * np.sin((Y - y) * 2.6 / s / 2)
        return np.clip(1.0 - (0.95 if day else 0.6) * (across + 0.15) ** 2 + scales, 0.15, 1)

    L.shade(pts, light, STONE)
    L.shade(pts, lambda X, Y: np.where(grain((X - x) / s, (Y - y) / s) > 0.02, light(X, Y) * (0.5 if day else 0.8), -1), RED)
    L.flat([at(38, -1), at(54, -1.8), at(66, -0.8), at(66, 0.8), at(54, 1.8), at(38, 1)], 0.95, STONE)
    for way in (-1, 1):
        L.flat([at(90, way * 6.6), at(93.5, way * 5.6), at(93.5, way * 3.6), at(90, way * 4.4)], 0.0, STONE)


def boat(L, w, h):
    """A wooden boat under one full sail."""
    mast, deck, ribs = w * 0.52, h * 0.78, h * 0.115
    sail = [(mast - w * 0.30, h * 0.06), (mast + w * 0.10, h * 0.02), (mast + w * 0.32, h * 0.30), (mast + w * 0.30, h * 0.52), (mast + w * 0.14, h * 0.70), (mast - w * 0.30, h * 0.70), (mast - w * 0.20, h * 0.38)]
    L.shade(sail, lambda X, Y: np.where((Y % ribs) < 0.8, 0.35, 0.5 + 0.48 * np.sin(np.clip((X - mast + w * 0.3) / (w * 0.62), 0, 1) * 2.6)), STONE)
    L.flat([(mast - 0.5, 0), (mast + 0.5, 0), (mast + 0.5, deck), (mast - 0.5, deck)], 0.35, STONE)
    hull = [(0, deck - h * 0.06), (w * 0.14, deck + h * 0.02), (w * 0.8, deck + h * 0.02), (w, deck - h * 0.12), (w * 0.86, h), (w * 0.16, h)]
    L.shade(hull, lambda X, Y: 0.75 - 0.65 * (Y - deck) / (h - deck), STONE)


def bird(L, w, h, lift):
    """A bird from the side with its wings at lift, from 1 (up) to -1 (down)."""
    tone = 0.95 if L.theme == "dark" else 0.05
    c, m, t = w / 2, h / 2, 0.05 * w
    L.flat([(c - 0.22 * w, m + t * 0.2), (c, m - t), (c + 0.2 * w, m - t * 0.4), (c + 0.3 * w, m + t * 0.2), (c + 0.1 * w, m + t), (c - 0.1 * w, m + t)], tone, STONE)
    for way in (-1, 1):
        a, b = (c + way * 0.24 * w, m - lift * 0.30 * h), (c + way * 0.48 * w, m - lift * 0.36 * h + 0.10 * h)
        L.flat([(c - 0.06 * w, m), a, b, (a[0] - way * 0.02 * w, a[1] + 0.13 * h), (c + 0.08 * w, m + t * 0.5)], tone, STONE)


# Places


def forest(L, mid, sky, rng, narrow):
    """A path through tall bamboo, drawn in perspective. z is how many steps away something is."""
    w, h = L.w, L.h
    deep, road, dark = h - sky, 84 if not narrow else 58, L.theme == "dark"
    clear = lambda z: np.exp(-(z - 1) * (0.28 if dark else 0.44))
    if dark:  # light hangs in the mist at the end of the path
        L.wash(lambda X, Y: 0.2 * np.exp(-(((X - mid) / (w * 0.2)) ** 2) - ((Y - sky) / (h * 0.3)) ** 2) + 0.04 * np.exp(-(((X - mid) / (w * 0.4)) ** 2)), GREEN)
    litter, worn = grit(rng), noise(rng, 0.5)

    def across(X, Y):
        z = deep / np.maximum(Y - sky, 0.5)
        wx = (X - mid) * z
        return z, wx, np.abs(wx) < road + 5 * worn(z * 9, wx * 0.05)

    def moss(X, Y):
        z, wx, on_path = across(X, Y)
        fine = litter(wx * 0.3, z * 34) + litter(wx * 0.07, z * 9 + 20)
        shadow = 0.12 * np.clip(np.abs(wx) / road - 1, 0, 1.5)
        return np.where(on_path, -1, np.clip((0.34 if dark else 0.86) + (0.19 if dark else 0.24) * fine - shadow, 0.05, 1))

    def slabs(X, Y):
        z, wx, on_path = across(X, Y)
        joints = ((z * 5.5) % 1 < 0.13) | (((wx + 40 * (np.floor(z * 5.5) % 2)) % 56) < 2.4)
        stone = (0.72 if dark else 0.84) + 0.16 * worn(wx * 0.4, z * 14) - 0.14 * (np.abs(wx) / road)
        return np.where(on_path, np.where(joints, 0.2, stone), -1)

    far = lambda X, Y: clear(deep / np.maximum(Y - sky, 0.5))
    floor = [(0, sky), (w, sky), (w, h), (0, h)]
    L.shade(floor, moss, GREEN, far)
    L.shade(floor, slabs, STONE, far)

    def fence(side, z1, z0):
        post = road + 10
        x_far, x_near = mid + side * post / z1, mid + side * post / z0
        tall = 30

        def light(X, Y):
            z = post / np.maximum(np.abs(X - mid), 0.5)
            up = (sky + deep / z - Y) * z / tall
            reed = 0.5 + 0.35 * np.sin(z * 95) + 0.1 * np.sin(z * 233)
            return np.where((up < 0) | (up > 1), -1, np.where((np.abs(up - 0.9) < 0.07) | (np.abs(up - 0.45) < 0.05), 0.7, reed * (0.3 + 0.45 * up)))

        L.shade([(x_far, sky + (deep - tall) / z1), (x_near, sky + (deep - tall) / z0), (x_near, sky + deep / z0), (x_far, sky + deep / z1)], light, AMBER if dark else STONE)

    gate, stops, prev = 1.75, [], 9.0
    z = 8.0
    while z > 1.12:
        stops.append(z)
        z *= 0.86
    done = False
    for z in stops:
        if not done and z < gate:
            L.vis = 1.0 if dark else 0.95
            torii(L, mid, sky + deep / gate, (168 if not narrow else 124))
            done = True
        L.vis = float(clear(z))
        for side in (-1, 1):
            edge = (road + 34) / z
            if z < gate:  # nothing stands in front of the gate
                edge = max(edge, 118 if not narrow else 88)
            for _ in range(round(0.9 + z * 0.55 if narrow else 1.4 + z * 0.9)):
                x = mid + side * (edge + rng.uniform(0, 1) ** 0.85 * (w / 2 + 14 - edge))
                if -20 < x < w + 20:
                    rad = 11 * rng.uniform(0.75, 1.15) / z
                    foot = sky + deep / z
                    joints = cane(L, x, foot, 0, rad, rng)
                    if z < 5:  # grass and fallen sheaths hide where it meets the ground
                        for _ in range(9):
                            leaf(L, x + rng.uniform(-2.2, 2.2) * rad, foot + rng.uniform(0, 3) / z, math.radians(-90 + rng.uniform(-62, 62)), rng.uniform(9, 24) / z, 3.2 / z + 0.4, rng.uniform(0.25, 0.85))
                    if z < 5.5:
                        for jx, jy in joints:
                            if jy < sky * rng.uniform(0.35, 0.95):
                                for way in (-1, 1):
                                    if rng.random() < 0.62:
                                        spray(L, jx + way * rad, jy, way, rng.uniform(50, 86) / z**0.8, rng, 0.8)
        L.vis = float(clear((z + prev) / 2))
        for side in (-1, 1):
            fence(side, prev, z if z > 1.2 else 0.9)
        prev = z
    L.vis = 1.0
    for x, rad in ((w * 0.055, 15), (w * 0.93, 13)):  # two stems close to the viewer
        cane(L, x, h + 40, 0, rad * (1 if not narrow else 0.75), rng)


def garden(L, bank, lx, fx, rng, narrow):
    """The far shore of a pond: a lantern, rocks, and the frame of the bamboo fountain."""
    w, dark = L.w, L.theme == "dark"
    if dark:
        L.wash(lambda X, Y: 0.13 * np.exp(-(((Y - bank + 40) / 60) ** 2)), GREEN)
        L.wash(lambda X, Y: 0.55 * np.exp(-(((X - lx) / 44) ** 2) - ((Y - bank + 84) / 38) ** 2) - 0.05, AMBER)
    for vis, count, rad in ((0.3, w / 15, 1.8), (0.5, w / 32, 2.8)):
        L.vis = vis
        for k in range(int(count)):
            x = (k + rng.uniform(0.1, 0.9)) * w / int(count)
            for jx, jy in cane(L, x, bank - 14, 0, rad, rng):
                if jy < bank * 0.5 and rad > 2 and rng.random() < 0.7:
                    spray(L, jx, jy, rng.choice((-1, 1)), rng.uniform(20, 32), rng, 0.7)
    grain = noise(rng, 1.4)
    for vis, lift in ((0.55, 20), (0.9, 8)):
        L.vis = vis
        top = [(x, bank - lift - 9 * math.sin(x / w * 7 + lift) - 4 * math.sin(x / 23 + lift)) for x in np.linspace(0, w, 40)]
        L.shade(top + [(w, bank + 4), (0, bank + 4)], lambda X, Y: np.clip(0.42 + 0.3 * grain(X, Y * 1.5) - 0.013 * (Y - bank + lift), 0.05, 1), GREEN)
    L.vis = 1.0
    lantern(L, lx, bank - 6, 122 if narrow else 142, rng)
    boulder(L, fx + 84, bank + 4, 104, 34, rng, 0.25)
    boulder(L, fx - 74, bank + 4, 70, 38, rng, 0.5)
    x = -14
    while x < w + 14:
        big = rng.uniform(18, 46)
        if not fx - 110 < x < fx + 134:
            boulder(L, x, bank + 7, big * 1.25, big * rng.uniform(0.35, 0.65), rng, rng.choice((0, 0, 0.35)))
        x += big * 0.9


def mirror(L, deep, squeeze=1.6):
    """What still water shows: the painting upside down, darker with depth and broken by ripples."""
    out = Layer(L.theme, L.w, deep)
    H, W = out.ink.height, out.ink.width
    r = np.arange(H)
    source = np.clip(L.ink.height - 1 - (r * squeeze).astype(int), 0, None)
    drift = np.sin(r / 2.4 + 8 * np.sqrt(r / H)) * (1 + 6 * r / H) + np.sin(r / 6.1) * 2
    take = np.clip(np.arange(W)[None, :] + drift.astype(int)[:, None], 0, L.ink.width - 1)
    pick = lambda im: np.asarray(im)[source[:, None], take]
    X, Y = np.meshgrid(np.arange(W), r)
    glide = np.sin(X / 41 + Y / 2.6) + np.sin(X / 67 - Y / 3.9) + 0.6 * np.sin(X / 23 + Y / 5.3)
    keep = np.clip(1.1 + glide * 0.55 - 0.7 * r[:, None] / H, 0, 1) * (0.72 - 0.4 * r[:, None] / H)
    out.ink = Image.fromarray((pick(L.ink) * keep).astype("uint8"))
    out.hue = Image.fromarray(pick(L.hue))
    return out


def sea(L, sx, wide, seed):
    """Waves in perspective. Each slope that faces the sun catches it."""
    rng, h, dark = random.Random(seed), L.h, L.theme == "dark"
    waves = [(rng.uniform(-0.05, 0.05), f, rng.uniform(0, 6.3), 1 / f**0.3) for f in (1.3, 2.1, 3.2, 4.7, 6.6, 9.2)]
    swells = [(rng.uniform(0.03, 0.13) * rng.choice((-1, 1)), rng.uniform(0.3, 1.6), rng.uniform(0, 6.3)) for _ in range(7)]

    def slope(X, Y):
        z = 60 / (Y + 5)
        wx, wz = (X - sx) * z, z * 9
        bend = sum(np.sin(a * wx + b * wz + c) for a, b, c in swells)
        return sum(q * np.sin(a * wx + f * wz * 1.7 + c + bend * 0.55) for a, f, c, q in waves) / 2.4, z

    def path(X, Y):
        return np.exp(-(((X - sx) / (wide * (0.55 + 0.6 * Y / h))) ** 2))

    def crest(X, Y):
        v, z = slope(X, Y)
        return np.clip((v - 0.12) * 1.5, 0, 1) * np.clip(Y / 5, 0, 1)

    L.wash(lambda X, Y: crest(X, Y) * (0.42 if dark else 0.5) * (1 - path(X, Y)), STONE)
    L.wash(lambda X, Y: np.where(path(X, Y) > 0.22, np.clip(crest(X, Y) * 1.5, 0, 1) * path(X, Y), 0), RED)


def fallen(theme, kind, rng):
    """One loose leaf, small enough to drift."""
    L = Layer(theme, 15, 12)
    if kind == RED:
        maple_leaf(L, 7.5, 6, 5.6, rng.uniform(0, 6.3), rng.uniform(0.55, 0.95))
    else:
        leaf(L, 1, 5, rng.uniform(0, 0.3), 13, 3.4, rng.uniform(0.7, 1.0))
    return L.text(-7.5, -6, 1.3, 2.17, backed=False)


def cloud(L, rng):
    """A thin streak of cloud."""
    a, b = noise(rng, 0.09), noise(rng, 0.03)
    w, h = L.w, L.h

    def ink(X, Y):
        body = np.exp(-(((Y - h / 2 - 4 * b(X, X * 0)) / (h * 0.22)) ** 2)) * np.sin(np.clip(X / w, 0, 1) * math.pi) ** 1.2
        return np.clip(body * (0.75 + 0.7 * a(X * 0.6, Y * 5)) - 0.22, 0, 1) * (0.55 if L.theme == "dark" else 0.42)

    L.wash(ink, STONE)
