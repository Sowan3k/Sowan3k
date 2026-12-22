#!/usr/bin/env python3
"""Draws the two pictures in the profile README out of text characters.

    pip install pillow numpy fonttools brotli
    python3 tools/build_assets.py

scene  a portrait in front of a rising red sun, over a slow sea, with birds and a boat
grove  a bamboo forest in the wind, with a red gate in the clearing
garden a pond with a bamboo fountain that fills and tips, a stone lantern and koi

Each comes in GitHub's light and dark themes, and in a desktop and a phone size.
The portrait is tools/portrait.txt, made from a photo by build_portrait.py.
"""
import base64
import html
import io
import math
import pathlib
import random
import re

import numpy as np
from fontTools import subset
from fontTools.ttLib import TTFont

import scenery as sc

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets"
PORTRAIT = (TOOLS / "portrait.txt").read_text().splitlines()
RAMP = " .:;+ixoaXO#%@"  # same order as build_portrait.py
ADVANCE = 0.6  # width of a JetBrains Mono character, in ems

# GitHub's own colours. The tones are averaged from the photo.
THEMES = {
    "dark": dict(
        bg="#0d1117", text="#f0f6fc", muted="#9198a1", sun="#da3633", glint="#f85149", sea="#484f58", leaf="#358545", lamp="#d29922",
        tones=["#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"],
    ),
    "light": dict(
        bg="#ffffff", text="#1f2328", muted="#59636e", sun="#cf222e", glint="#cf222e", sea="#afb8c1", leaf="#44834e", lamp="#bf8700",
        tones=["#bfbec3", "#a5a4a9", "#77767b", "#3a3b40", "#0c0c0e"],
    ),
}


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def mono(x, y, s, size=None, fill=None, cls=""):
    a = f'class="{("m " + cls).strip()}" x="{n(x)}" y="{n(y)}"'
    if size:
        a += f' font-size="{n(size)}"'
    if fill:
        a += f' fill="{fill}"'
    return f"<text {a}>{html.escape(s)}</text>"


def fonts(svg):
    """Embeds only the letters each font draws, so the picture is the same everywhere."""
    out = []
    for cls, family, weight, name in (
        ("m", "Mono", 400, "JetBrainsMono-Regular.ttf"), ("b", "Mincho", 600, "ShipporiMincho-SemiBold.ttf"), ("p", "Mincho", 400, "ShipporiMincho-Regular.ttf"),
    ):
        chars = "".join(html.unescape(b) for b in re.findall(rf'<text class="{cls}\b[^>]*>([^<]*)<', svg))
        if not chars:
            continue
        font = TTFont(TOOLS / "fonts" / name)
        sub = subset.Subsetter(subset.Options(layout_features=["kern"]))
        sub.populate(text=chars)
        sub.subset(font)
        font.flavor = "woff2"
        buf = io.BytesIO()
        font.save(buf)
        data = base64.b64encode(buf.getvalue()).decode()
        out.append(f"@font-face {{ font-family: {family}; font-weight: {weight}; font-display: swap; src: url(data:font/woff2;base64,{data}) format('woff2'); }}")
    return "\n".join(out)


def document(w, h, title, desc, css, body, defs=""):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{title}</title>
<desc id="d">{desc}</desc>
<defs>{defs}</defs>
<style>
@FONTS@
.m {{ font-family: Mono, ui-monospace, Menlo, Consolas, monospace; white-space: pre; }}
.b {{ font-family: Mincho, Georgia, serif; font-weight: 600; }}
.p {{ font-family: Mincho, Georgia, serif; font-weight: 400; }}
{css}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
</style>
{body}
</svg>
"""
    return svg.replace("@FONTS@", fonts(svg))


def sun(c, cx, cy, r, cw, ch):
    """A disc of letters that thins out towards the water."""
    rng = random.Random(4)
    out = []
    y = cy - r + ch * 1.5
    while y < cy + r:
        half = int(math.sqrt(r * r - (y - cy) ** 2) / cw)
        row = ""
        for k in range(-half, half + 1):
            dx, dy = k * cw / r, (y - cy) / r
            v = 0.62 + 0.22 * math.sin(3.1 * dx + 1.7 * dy + 1) * math.cos(2.6 * dy - 1.3 * dx) + 0.16 * math.sin(7 * dx - 4 * dy) * math.sin(5 * dy + 2)
            v += rng.uniform(-0.07, 0.07)
            row += "xoaXO"[max(0, min(4, int(v * 5)))] if rng.random() > max(0, dy - 0.35) * 1.1 else " "
        out.append(mono(cx - half * cw, y, row, cls="c"))
        y += ch
    return f'<g class="sun" fill="{c["sun"]}">{"".join(out)}</g>'


def hem(w, h, body, fade):
    """Fades drawings out at the sides, so leaves and fish are not cut by the picture's edge."""
    a = n(fade / w)
    defs = (
        f'<linearGradient id="side"><stop offset="0" stop-color="#000"/><stop offset="{a}" stop-color="#fff"/><stop offset="{n(1 - fade / w)}" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="hem" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="url(#side)"/></mask>'
    )
    return f'<g mask="url(#hem)">{body}</g>', defs


def sway(name, x, foot, rng, bend=1.0):
    """Leans a stem in the wind, from its foot."""
    lean = rng.uniform(0.5, 1.0) * bend
    return (
        f".{name} {{ transform-origin: {n(x)}px {n(foot)}px; animation: {name} {n(rng.uniform(4.2, 7))}s ease-in-out -{n(rng.uniform(0, 7))}s infinite alternate; }} "
        f"@keyframes {name} {{ from {{ transform: skewX({n(lean * 0.4)}deg); }} to {{ transform: skewX(-{n(lean * 1.4)}deg); }} }}"
    )


def bamboo(theme, stalks, foot, seed, cw=2.4, ch=4):
    """Stems as (x, top, radius, mist). Each is its own painting, so each moves on its own."""
    rng = random.Random(seed)
    out, css = [], []
    for i, (x, top, rad, fog) in enumerate(stalks):
        wide = rad * 14 + 24
        L = sc.Layer(wide * 2, foot - top)
        sc.cane(L, wide, foot - top, 0, rad, sc.mist(theme, fog), rng)
        out.append(f'<g class="s{i}">{L.text(theme, x - wide, top, cw, ch)}</g>')
        css.append(sway(f"s{i}", x, foot, rng, 0.6 if fog > 0.4 else 1))
    return "".join(out), "\n".join(css)


def falling(c, count, box, drop, seed):
    """Leaves let go somewhere in the box and drift down."""
    rng = random.Random(seed)
    x0, y0, x1, y1 = box
    out, css = [], [".l { opacity: 0; }"]
    for k in range(count):
        span = rng.uniform(7, 12)
        dx, turn = rng.uniform(30, 90), rng.uniform(90, 260)
        out.append(mono(rng.uniform(x0, x1), rng.uniform(y0, y1), rng.choice("~,'"), rng.uniform(8, 11), cls=f"l l{k}"))
        css.append(
            f".l{k} {{ transform-box: fill-box; transform-origin: center; animation: l{k} {n(span)}s linear {n(rng.uniform(0, span))}s infinite; }} "
            f"@keyframes l{k} {{ 0% {{ opacity: 0; }} 10% {{ opacity: 1; }} 50% {{ transform: translate({n(dx * 0.7)}px, {n(drop * 0.45)}px) rotate({n(turn * 0.6)}deg); }} 85% {{ opacity: 1; }} 100% {{ opacity: 0; transform: translate({n(dx)}px, {n(drop)}px) rotate({n(turn)}deg); }} }}"
        )
    return f'<g fill="{c["leaf"]}">{"".join(out)}</g>', "\n".join(css)


def leap(theme, x, y, size):
    """A koi that jumps out of the sea now and then."""
    L = sc.Layer(size * 1.1, size * 0.56)
    for part in ("tail", "body"):
        sc.koi(L, size * 0.09, size * 0.28, size, 5, part)
    fish = L.text(theme, x - size / 2, y - 40, 1.5, 2.5)
    css = f"""
.leap {{ opacity: 0; transform-origin: {n(x)}px {n(y + 8)}px; animation: leap 13s linear 9s infinite; }}
@keyframes leap {{ 0% {{ opacity: 0; transform: rotate(-75deg); }} 1% {{ opacity: 1; }} 9% {{ opacity: 1; }} 10%, 100% {{ opacity: 0; transform: rotate(75deg); }} }}
"""
    return f'<g class="leap">{fish}</g>', css


def rise(r, hz, cy, w):
    """The sun comes up out of the water, hidden below the horizon until it clears it."""
    css = f"""
.sun {{ animation: rise 5s cubic-bezier(.2,.7,.2,1) backwards; }}
@keyframes rise {{ from {{ transform: translateY({n(hz - cy + r)}px); }} }}
"""
    return css, f'<clipPath id="sky"><rect width="{w}" height="{n(hz)}"/></clipPath>'


def flecks(c, cx, cy, r):
    """Letters that come loose from the thin edge of the sun and blow away."""
    rng = random.Random(11)
    out, css = [], []
    for k in range(16):
        a = math.radians(rng.uniform(105, 205))  # lower left, where the disc thins out
        d = r * rng.uniform(0.86, 1.0)
        span = rng.uniform(8, 14)
        out.append(mono(cx + d * math.cos(a), cy + d * math.sin(a), rng.choice("xoaX"), rng.uniform(4.5, 7), cls=f"f f{k}"))
        css.append(
            f".f{k} {{ animation: f{k} {n(span)}s linear {n(5 + rng.uniform(0, span))}s infinite; }} "
            f"@keyframes f{k} {{ 0% {{ opacity: 0; }} 12% {{ opacity: .9; }} 100% {{ opacity: 0; transform: translate({n(rng.uniform(-150, -60))}px, {n(rng.uniform(-110, -30))}px) rotate({n(rng.uniform(-20, 20))}deg); }} }}"
        )
    return f'<g fill="{c["glint"]}">{"".join(out)}</g>', ".f { opacity: 0; }\n" + "\n".join(css)


def birds(theme, w, y, size):
    """Five birds that cross the sky, then leave it empty for a while."""
    poses = []
    for lift in (1, 0.15, -0.8):
        L = sc.Layer(size, size * 0.8)
        sc.bird(L, size, size * 0.8, lift)
        poses.append(L.text(theme, -size / 2, -size * 0.4, 1.1, 1.83, backed=False))
    out = []
    for k, (dx, dy, scale) in enumerate(((0, 0, 1), (-1.3, -0.5, 0.9), (-1.5, 0.6, 0.95), (-2.7, -0.9, 0.8), (-3.0, 1.1, 0.85))):
        wings = "".join(f'<g class="wing p{q}">{pose}</g>' for q, pose in enumerate(poses))
        out.append(f'<g transform="translate({n(dx * size)} {n(dy * size)}) scale({scale})" style="--d:{n(k * 0.17)}s">{wings}</g>')
    css = f"""
.birds {{ transform: translate(-30px, {n(y)}px); animation: birds 34s linear 6s infinite; }}
@keyframes birds {{ 0% {{ transform: translate(-30px, {n(y)}px); }} 60%, 100% {{ transform: translate({n(w + size * 5)}px, {n(y - 46)}px); }} }}
.wing {{ opacity: 0; animation: flap .8s steps(1) infinite; }}
.p1 {{ opacity: 1; animation-delay: calc(-.6s - var(--d)); }}
.p0 {{ animation-delay: calc(0s - var(--d)); }}
.p2 {{ animation-delay: calc(-.4s - var(--d)); }}
.wing.p1 {{ animation-name: glide; }}
@keyframes flap {{ 0% {{ opacity: 1; }} 25%, 100% {{ opacity: 0; }} }}
@keyframes glide {{ 0%, 50% {{ opacity: 1; }} 25%, 75% {{ opacity: 0; }} }}
"""
    return f'<g class="birds">{"".join(out)}</g>', css


def boat(theme, w, hz, size, name="boat", start=0.1, span=120, back=False):
    """A small sail on the horizon. It passes behind the figure."""
    L = sc.Layer(size, size)
    sc.boat(L, size, size)
    flip = f' transform="translate({n(size)} 0) scale(-1 1)"' if back else ""
    art = f"<g{flip}>{L.text(theme, 0, -size, 1.3, 2.17)}</g>"
    home, out, over = (w * start, w + 10, -60) if not back else (w * start, -60, w + 10)
    turn = 100 * (abs(out - home) / (w + 70))
    css = f"""
.{name} {{ transform: translate({n(home)}px, {n(hz)}px); animation: {name} {span}s linear infinite; }}
@keyframes {name} {{ from {{ transform: translate({n(home)}px, {n(hz)}px); }} {n(turn)}% {{ transform: translate({n(out)}px, {n(hz)}px); }} {n(turn + 0.01)}% {{ transform: translate({n(over)}px, {n(hz)}px); }} to {{ transform: translate({n(home)}px, {n(hz)}px); }} }}
.bob {{ animation: bob 5s ease-in-out infinite alternate; }}
@keyframes bob {{ from {{ transform: rotate(-3deg); }} to {{ transform: translateY(1.5px) rotate(3deg); }} }}
"""
    return f'<g class="{name}"><g class="bob">{art}</g></g>', css


def ink(theme):
    """The grid stores light. On white paper the ink has to be the shadow instead.

    The brightest skin keeps a quarter of the ink, or the face would dissolve into the page.
    """
    if theme == "dark":
        return PORTRAIT
    top, rows = len(RAMP) - 1, []
    for r, row in enumerate(PORTRAIT):
        fade = min(1, (len(PORTRAIT) - r) / 12)  # build_portrait.py fades the last rows
        rows.append("".join(" " if ch == " " else RAMP[round(top * (1 - 0.74 * min(1, RAMP.index(ch) / fade / top) ** 1.25) * fade)] for ch in row))
    return rows


def figure(c, theme, x, y, cw, ch):
    """The portrait. Rows arrive from the top, each out of a few loose characters."""
    rng = random.Random(7)
    ground, rows = [], []
    tones = c["tones"]
    for r, (light, row) in enumerate(zip(PORTRAIT, ink(theme))):
        if not light.strip():
            continue
        first, last = len(light) - len(light.lstrip()), len(light)
        by, delay = y + (r + 1) * ch, 1.4 + r * 0.026
        # Bare paper behind the figure, a little wider than it, so the sun stops short.
        ground.append(f'<rect class="row" style="animation-delay:{delay:.2f}s" x="{n(x + first * cw - 4)}" y="{n(y + r * ch - 2.4)}" width="{n((last - first) * cw + 8)}" height="{n(ch + 0.4)}"/>')
        parts = []
        for k in range(len(tones)):
            keep = "".join(a if a != " " and (RAMP.index(a) - 1) * len(tones) // (len(RAMP) - 1) == k else " " for a in row).rstrip()
            if keep:
                lead = len(keep) - len(keep.lstrip())
                parts.append(mono(x + lead * cw, by, keep.lstrip(), cls=f"c t{k}"))
        rows.append(f'<g class="row" style="animation-delay:{delay:.2f}s">{"".join(parts)}</g>')
        loose = "".join(mono(x + rng.uniform(first - 8, last + 8) * cw, by + rng.uniform(0, 26), rng.choice("01+x#%"), cls="c") for _ in range(4))
        rows.append(f'<g class="loose" style="animation-delay:{delay - 0.3:.2f}s">{loose}</g>')
    css = "\n".join(f".t{k} {{ fill: {v}; }}" for k, v in enumerate(tones)) + f"""
.c {{ font-size: {n(cw / ADVANCE)}px; }}
.row {{ animation: row .5s ease-out backwards; }}
@keyframes row {{ from {{ opacity: 0; }} }}
.loose {{ fill: {tones[2]}; opacity: 0; animation: loose .8s ease-out; }}
@keyframes loose {{ 0% {{ opacity: 0; transform: translateY(14px); }} 40% {{ opacity: .9; }} 100% {{ opacity: 0; }} }}
"""
    return f'<g fill="{c["bg"]}">{"".join(ground)}</g>' + "".join(rows), css


def sea(c, w, top, rows, near, seed, glint=None):
    """Rows of waves. They grow towards the viewer and each drifts at its own pace."""
    rng = random.Random(seed)
    out, css, y = [], [], top
    for k in range(rows):
        d = k / max(1, rows - 1)
        size = 4.2 + d**1.25 * near
        adv = size * ADVANCE
        count = int(420 / adv) + 6
        waves = [(rng.randint(a, b), rng.uniform(0, 6.28), v) for a, b, v in ((2, 4, 1), (5, 8, 0.7), (11, 17, 0.45))]
        s = ""
        for j in range(count):
            v = sum(v * math.sin(2 * math.pi * q * j / count + p) for q, p, v in waves) + rng.uniform(-0.25, 0.25)
            s += "~" if v > 1.05 else "-" if v > 0.62 else "." if v > 0.25 else " "
        period = count * adv
        out.append(mono(0, y, s * (math.ceil(w / period) + 1), size, cls=f"w{k}"))
        css.append(f".w{k} {{ animation: w{k} {n(95 - d * 45)}s linear infinite; }} @keyframes w{k} {{ to {{ transform: translateX(-{n(period)}px); }} }}")
        y += size * 0.72 + 1.2
    water = "".join(out)
    box = f'x="0" y="{n(top - 12)}" width="{w}" height="{n(y - top + 24)}"'
    defs = (
        '<linearGradient id="edge"><stop offset="0" stop-color="#000"/><stop offset=".12" stop-color="#fff"/><stop offset=".88" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="shore" maskUnits="userSpaceOnUse" {box}><rect {box} fill="url(#edge)"/></mask>'
    )
    body = f'<g mask="url(#shore)" fill="{c["sea"]}">{water}</g>'
    if glint:
        gx, gr = glint
        defs += (
            f'<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="0" cy="0" r="1" gradientTransform="translate({gx} {top + 40}) scale({n(gr * 0.75)} {gr})"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
            f'<mask id="glint" maskUnits="userSpaceOnUse" {box}><rect {box} fill="url(#glow)"/></mask>'
        )
        body += f'<g mask="url(#glint)" fill="{c["glint"]}"><g class="glint">{water}</g></g>'
        css.append(".glint { animation: glint 5s ease-out backwards, shimmer 4s ease-in-out 5s infinite alternate; } @keyframes glint { from { opacity: 0; } } @keyframes shimmer { to { opacity: .55; } }")
    return body, "\n".join(css), defs


def scene(theme, narrow):
    c = THEMES[theme]
    if narrow:
        w, h, cw, ch = 440, 660, 2.05, 3.42
        px, py, sx, sy, sr, hz, rows, near = 42, 178, 178, 326, 146, 532, 15, 9
        lines = [("b", 28, 58, 34, "Noor Mohammad"), ("b", 28, 95, 34, "Sowan"), ("p", 28, 125, 17, "I build AI automation and the"), ("p", 28, 148, 17, "full-stack systems around it.")]
    else:
        w, h, cw, ch = 880, 590, 2.4, 4
        px, py, sx, sy, sr, hz, rows, near = 400, 50, 560, 214, 178, 462, 17, 9.5
        lines = [("b", 48, 334, 34, "Noor Mohammad"), ("b", 48, 370, 34, "Sowan"), ("p", 48, 401, 16, "I build AI automation and the"), ("p", 48, 423, 16, "full-stack systems around it.")]
    man, css1 = figure(c, theme, px, py, cw, ch)
    water, css2, defs = sea(c, w, hz, rows, near, 4, (sx, 150))
    words = "".join(
        f'<g class="line" style="animation-delay:{n(3.2 + k * 0.45)}s"><text class="{v[0]}" x="{v[1]}" y="{v[2]}" font-size="{v[3]}" fill="{c["text"] if v[0] == "b" else c["muted"]}">{v[4]}</text></g>'
        for k, v in enumerate(lines)
    )
    css3, clip = rise(sr, hz, sy, w)
    loose, css4 = flecks(c, sx, sy, sr)
    flock, css5 = birds(theme, w, sy - sr * (0.3 if narrow else 0.35), 24 if narrow else 28)
    sail, css6 = boat(theme, w, hz + 3, 30 if narrow else 36)
    small, css8 = boat(theme, w, hz, 20 if narrow else 23, "skiff", 0.42, 170, back=True)
    if narrow:
        stalks, shed = [(398, 196, 3, 0.6), (424, 166, 5.5, 0)], (360, 190, 410, 300)
    else:
        stalks, shed = [(44, 60, 3.5, 0.62), (846, 90, 3.5, 0.62), (16, -8, 7.5, 0), (868, 20, 6, 0)], (30, 40, 190, 200)
    reeds, css9 = bamboo(theme, stalks, hz + 2, 5)
    reeds, sides = hem(w, h, reeds, w * 0.03)
    shedding, css10 = falling(c, 5 if narrow else 8, shed, 210, 3)
    jump, css11 = leap(theme, w * (0.2 if narrow else 0.24), hz + 50, 46 if narrow else 54)
    css7 = ".line { animation: line 1.4s ease-out backwards; } @keyframes line { from { opacity: 0; transform: translateY(8px); } }"
    sky = f'<g clip-path="url(#sky)">{sun(c, sx, sy, sr, cw, ch)}</g>' + loose + reeds + flock + small + sail
    desc = "A portrait of Sowan in sunglasses, smiling, in front of a red sun that rises from a calm sea. Birds cross the sky boats pass, bamboo sways and a fish jumps. Everything is drawn in text characters. I build AI automation and the full-stack systems around it."
    css = "\n".join((css1, css2, css3, css4, css5, css6, css7, css8, css9, css10, css11, sc.style(theme, c["bg"])))
    return document(w, h, "Noor Mohammad Sowan", desc, css, sky + man + water + jump + shedding + words, defs + clip + sides)


def grove(theme, narrow):
    c = THEMES[theme]
    w, h = (440, 230) if narrow else (880, 300)
    cw, ch = (2.05, 3.42) if narrow else (2.4, 4)
    rng = random.Random(21)
    foot, mid, gap = h - 34, w / 2, 74 if narrow else 122
    far = sc.Layer(w, h)
    glow = lambda x: 0.30 * math.exp(-(((x - mid) / (w * 0.2)) ** 2))
    # Rows of stems, from the ones lost in mist to the ones you could touch.
    for count, rad, fog in ((int(w / 11), 1.5, 0.84), (int(w / 17), 2.3, 0.68), (int(w / 30), 3.2, 0.5)):
        for k in range(count):
            x = (k + rng.uniform(0.1, 0.9)) * w / count
            if fog < 0.6 and abs(x - mid) < gap * 0.8:
                continue
            sc.cane(far, x, foot - (fog - 0.5) * 24, 0, rad, sc.mist(theme, fog, glow(x)), rng, leaves=fog < 0.8)
    grain = sc.noise(rng, 1.3)
    day = theme == "light"

    def floor(X, Y):
        t = (Y - foot) / (h - foot)
        path = np.exp(-(((X - mid) / (26 + 120 * t)) ** 4))
        slab = np.where((np.log(np.clip(t, 0, 1) * 5 + 1) * 3.2) % 1 < 0.16, 0.35, 1)
        soil = 0.16 + 0.2 * grain(X, Y * 2)
        return np.clip(path * slab * (0.62 + 0.14 * grain(X, Y)) + (1 - path) * (soil + (0.45 if day else 0)), 0.02, 1)

    far.shade([(0, foot), (w, foot), (w, h), (0, h)], floor, sc.STONE)
    sc.torii(far, mid, foot + 9, 126 if narrow else 172)
    back = far.text(theme, 0, 0, cw, ch, backed=False)
    if narrow:
        stalks = [(20, 0, 6, 0), (66, 0, 4.2, 0.28), (112, 0, 5, 0.12), (338, 0, 4.4, 0.25), (380, 0, 6.2, 0), (420, 0, 4.6, 0.2)]
    else:
        stalks = [(66, 0, 5, 0.3), (178, 0, 5.4, 0.26), (292, 0, 4.6, 0.32), (590, 0, 4.8, 0.32), (700, 0, 5.4, 0.26), (812, 0, 5, 0.3), (24, 0, 9, 0), (124, 0, 7.5, 0.08), (236, 0, 8.4, 0), (646, 0, 7.6, 0.06), (756, 0, 9, 0), (854, 0, 8, 0)]
    trees, css = bamboo(theme, stalks, foot + 14, 8, cw, ch)
    leaves, css2 = falling(c, 9 if narrow else 16, (10, 10, w - 90, h * 0.4), h * 0.55, 6)
    return document(w, h, "Bamboo forest", "A misty bamboo forest swaying in the wind, with a red torii gate at the end of a stone path. Drawn in text characters.", "\n".join((css, css2, sc.style(theme, c["bg"]))), *hem(w, h, back + trees + leaves, w * 0.05))


def garden(theme, narrow):
    c = THEMES[theme]
    w, h = (440, 270) if narrow else (880, 310)
    cw, ch = (2.05, 3.42) if narrow else (2.4, 4)
    bank = 176 if narrow else 188
    rng = random.Random(3)
    lx, px = (76, 236) if narrow else (214, 560)  # lantern, and the pivot of the fountain
    py, rad, near, far_end = bank - 62, 8, 62, 74
    land = sc.Layer(w, bank + 8)
    for count, r, fog in ((int(w / 13), 1.6, 0.86), (int(w / 26), 2.4, 0.72)):
        for k in range(count):
            sc.cane(land, (k + rng.uniform(0.1, 0.9)) * w / count, bank - 10, 0, r, sc.mist(theme, fog), rng, leaves=fog < 0.8)
    grain = sc.noise(rng, 1.4)
    day = 0.3 if theme == "light" else 0
    hill = [(0, bank - 14), (w * 0.2, bank - 22), (w * 0.45, bank - 12), (w * 0.7, bank - 20), (w, bank - 12), (w, bank + 4), (0, bank + 4)]
    land.shade(hill, lambda X, Y: np.clip(0.3 + day + 0.26 * grain(X, Y * 1.6) - 0.012 * (Y - bank + 14), 0.05, 1), sc.GREEN)
    sc.lantern(land, lx, bank - 8, 118 if narrow else 134, rng)
    # The spout stands on a thick stem; its mouth is above the open end of the tube.
    mouth = px + far_end - 14
    post = mouth + (46 if narrow else 62)
    sc.cane(land, post, bank - 4, 20, 8, lambda v: v, random.Random(4), leaves=False)
    sc.tube(land, mouth, post - 4, 46, 5.5, rng)
    sc.boulder(land, px + 78, bank + 2, 92, 26, rng, 0.0)
    sc.boulder(land, px - 66, bank + 2, 58, 30, rng, 0.5)
    for side in (-9, 9):
        sc.cane(land, px + side, bank - 2, py - 12, 3.4, lambda v: v * (0.8 if side > 0 else 1), random.Random(9), leaves=False)
    x = -10
    while x < w + 10:
        big = rng.uniform(16, 40)
        if not px - 100 < x < px + 130:
            sc.boulder(land, x, bank + 6, big * 1.3, big * rng.uniform(0.35, 0.6), rng, rng.choice((0, 0.4)))
        x += big
    view = land.text(theme, 0, 0, cw, ch, backed=False)
    # The lantern again, in smaller characters, over its rougher self.
    tall = 118 if narrow else 134
    stone = sc.Layer(80, tall + 4)
    sc.lantern(stone, 40, tall + 1, tall, random.Random(6))
    view += stone.text(theme, lx - 40, bank - 9 - tall, 1.5, 2.5)
    # The pond holds the same view upside down, squeezed, darker and broken by ripples.
    deep = h - bank - 8
    pool = sc.Layer(w, deep)
    H = pool.lum.height
    rows = np.arange(H)
    source = np.clip(land.lum.height - 1 - (rows * 1.7).astype(int), 0, land.lum.height - 1)
    wave = np.sin(rows / 2.6 + 9 * np.sqrt(rows / H)) + 0.6 * np.sin(rows / 5.1)
    cols = np.arange(pool.lum.width)
    take = np.clip(cols[None, :] + (wave * (2 + 9 * rows / H)).astype(int)[:, None], 0, len(cols) - 1)
    mirror = lambda im: np.asarray(im)[source[:, None], take]
    fade = (0.62 - 0.38 * rows / H)[:, None]
    lum, on = mirror(land.lum) / 255, mirror(land.on) > 0
    lum = lum * fade if theme == "dark" else 1 - (1 - lum) * fade
    stripes = np.sin(cols[None, :] / 37 + rows[:, None] / 2.3) + np.sin(cols[None, :] / 61 - rows[:, None] / 3.7)
    on = on & (stripes > -0.75 + 0.9 * (rows / H)[:, None])
    for name, a in (("lum", (np.clip(lum, 0, 1) * 255)), ("hue", mirror(land.hue)), ("on", on * 255)):
        setattr(pool, name, sc.Image.fromarray(a.astype("uint8")))
    glass = pool.text(theme, 0, bank + 6, cw, ch, backed=False)
    water, css, defs = sea(c, w, bank + 18, 11, 6, 9)
    # The moving parts.
    pipe = sc.Layer(near + far_end, rad * 2 + 2)
    sc.tube(pipe, 0, near + far_end, rad + 1, rad, rng, cut=True)
    tube = pipe.text(theme, px - near, py - rad - 1, 1.8, 3)
    fall = lambda x, y0, y1, seed: "".join(
        mono(x + r.uniform(-2.2, 2.2), y0 + (y1 - y0) * k / 16, r.choice("|:!;'"), 6, cls=f"d{k % 3}") for r in (random.Random(seed),) for k in range(17)
    )
    drops, spill = fall(mouth - 1, 54, py - 26, 1), fall(px + far_end - 5, py + 34, bank - 18, 2)
    splash = "".join(mono(px + far_end - 5 + rng.uniform(-16, 16), bank - 20 - rng.uniform(0, 14), rng.choice(".':"), 6) for _ in range(12))
    rx, ry = px + far_end + 4, bank + 30
    hoop = "".join(mono(rx + 15 * math.cos(a) - 1.5, ry + 5 * math.sin(a) + 1.5, "~" if abs(math.sin(a)) > 0.5 else ".", 5) for a in np.linspace(0, 6.28, 26, endpoint=False))
    ring = "".join(f'<g class="ring r{k}">{hoop}</g>' for k in range(2))
    glowing = "".join(mono(lx - 8 + 2.1 * k, bank - 8 - tall * (0.57 + 0.028 * q), "@" if 1 < k < 6 else "#", 3.5) for k in range(8) for q in range(5))
    halo = "".join(mono(lx + r * math.cos(a), bank - 8 - tall * 0.62 + r * 0.8 * math.sin(a), ".", 5) for r in (26, 34, 43, 53) for a in np.linspace(0, 6.28, int(r / 1.9), endpoint=False))
    school = []
    for k, (y, span, size, back, start) in enumerate(((bank + 44, 64, 58, 0, 0.18), (bank + 66, 80, 72, 1, 0.62), (bank + 88, 72, 64, 0, 0.44))):
        size *= 0.8 if narrow else 1
        parts = []
        for part in ("tail", "body"):
            L = sc.Layer(size * 1.12, size * 0.56)
            sc.koi(L, size * 0.1, size * 0.28, size, k + 2, part)
            parts.append(f'<g class="{part}">{L.text(theme, -size * 0.1, y - size * 0.28, 1.5, 2.5)}</g>')
        css += f"\n.f{k} .tail {{ transform-origin: {n(size * 0.2)}px {n(y)}px; }} .f{k} .fish {{ transform-origin: {n(size * 0.6)}px {n(y)}px; }}"
        a, b = (w + 90, -90) if back else (-90, w + 90)
        turn = " scale(-1, 1)" if back else ""
        school.append(f'<g class="f{k}"><g class="fish" style="animation-delay:-{n(k * 0.7)}s">{"".join(parts)}</g></g>')
        css += f"\n.f{k} {{ transform: translateX({n(w * start)}px){turn}; animation: f{k} {span}s linear -{n(span * abs(w * start - a) / (w + 180))}s infinite; }} @keyframes f{k} {{ from {{ transform: translateX({a}px){turn}; }} to {{ transform: translateX({b}px){turn}; }} }}"
    front = [(14, 0, 6, 0), (424, 0, 6.5, 0)] if narrow else [(58, 0, 5, 0.3), (806, 0, 5, 0.3), (22, 0, 8.5, 0), (108, 0, 6.5, 0.1), (762, 0, 6.5, 0.1), (850, 0, 8.5, 0)]
    trees, css2 = bamboo(theme, front, bank - 2, 13, cw, ch)
    leaves, css3 = falling(c, 5 if narrow else 9, (w * 0.1, 10, w - 90, 70), 150, 12)
    css4 = f"""
.fish {{ animation: glide 2.4s ease-in-out infinite alternate; }}
@keyframes glide {{ from {{ transform: rotate(-2.5deg); }} to {{ transform: rotate(2.5deg); }} }}
.tail {{ animation: beat 1.1s ease-in-out infinite alternate; }}
@keyframes beat {{ from {{ transform: skewY(-13deg); }} to {{ transform: skewY(13deg); }} }}
.pipe {{ transform: rotate(-15deg); transform-origin: {n(px)}px {n(py)}px; animation: tube 9s infinite; }}
@keyframes tube {{ 0%, 62% {{ transform: rotate(-15deg); animation-timing-function: ease-in; }} 68%, 78% {{ transform: rotate(21deg); animation-timing-function: ease-in; }} 82% {{ transform: rotate(-15deg); }} 84% {{ transform: rotate(-11deg); }} 86%, 100% {{ transform: rotate(-15deg); }} }}
.spill {{ opacity: 0; animation: spill 9s infinite; }}
@keyframes spill {{ 0%, 66% {{ opacity: 0; }} 69%, 78% {{ opacity: 1; }} 81%, 100% {{ opacity: 0; }} }}
.d0, .d1, .d2 {{ animation: drip .36s steps(1) infinite; }}
.d1 {{ animation-delay: -.12s; }}
.d2 {{ animation-delay: -.24s; }}
@keyframes drip {{ 0% {{ opacity: 1; }} 33% {{ opacity: .75; }} 66% {{ opacity: .4; }} }}
.ring {{ fill: {c["muted"]}; opacity: 0; transform-origin: {n(rx)}px {n(ry)}px; animation: ring 9s ease-out infinite; }}
.r1 {{ animation-delay: .6s; }}
@keyframes ring {{ 0%, 69% {{ opacity: 0; transform: scale(.3); }} 73% {{ opacity: 1; }} 94%, 100% {{ opacity: 0; transform: scale(3.6); }} }}
.flame {{ fill: {c["lamp"]}; animation: flame 1.7s ease-in-out infinite alternate; }}
.halo {{ fill: {c["lamp"]}; opacity: .35; }}
@keyframes flame {{ 0% {{ opacity: .6; }} 35% {{ opacity: 1; }} 55% {{ opacity: .75; }} 100% {{ opacity: 1; }} }}
"""
    body = f"""<g class="halo">{halo}</g>{view}<g class="flame">{glowing}</g>{glass}{water}{ring}{"".join(school)}<g fill="{c["text"]}">{drops}</g><g class="pipe">{tube}</g><g class="spill" fill="{c["text"]}">{spill}{splash}</g>{trees}{leaves}"""
    body, sides = hem(w, h, body, w * 0.05)
    desc = "A garden pond at dusk. Koi swim past a glowing stone lantern, and a bamboo fountain fills with water and tips. Drawn in text characters."
    return document(w, h, "Garden", desc, "\n".join((css, css2, css3, css4, sc.style(theme, c["bg"]))), body, defs + sides)


def main():
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        for name, draw in (("scene", scene), ("grove", grove), ("garden", garden)):
            for narrow in (False, True):
                path = OUT / f"{name}-{theme}{'-narrow' if narrow else ''}.svg"
                path.write_text(draw(theme, narrow), encoding="utf-8")
                print(f"{path.name}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
