#!/usr/bin/env python3
"""Draws the pictures in the profile README out of text characters.

    pip install pillow numpy fonttools brotli
    python3 tools/build_assets.py

scene   a portrait in front of a rising red sun, over a slow sea
grove   a path through a bamboo forest, under a red gate
garden  a pond with koi, a stone lantern, a maple and a bamboo fountain

Each comes in GitHub's light and dark themes, and in a desktop and a phone size.
The portrait is tools/portrait.txt, made from a photo by build_portrait.py.
The painting and the choice of characters are in scenery.py.

Things that move only slide or fade. Bending or turning thousands of characters
makes a browser redraw each one, and the pictures stutter.
"""
import base64
import html
import io
import itertools
import math
import multiprocessing
import pathlib
import random
import re

import numpy as np
from fontTools import subset
from fontTools.ttLib import TTFont

import scenery as sc
from scenery import GREEN, RED, n

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets"

# GitHub's own colours.
THEMES = {
    "dark": dict(bg="#0d1117", text="#f0f6fc", muted="#9198a1", sun="#da3633", glint="#f85149", lamp="#eac54f"),
    "light": dict(bg="#ffffff", text="#1f2328", muted="#59636e", sun="#cf222e", glint="#cf222e", lamp="#bf8700"),
}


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
        font = TTFont(TOOLS / "fonts" / name, recalcTimestamp=False)  # the same build every time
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


def figure(theme, x, y, cw, ch):
    """The portrait. Rows arrive from the top, each out of a few loose characters."""
    lines, size = (TOOLS / "portrait.txt").read_text().splitlines(), 110
    at = 0 if theme == "dark" else size * 2
    wide = max(map(len, lines))
    grid = lambda k: np.array([list(r.ljust(wide)) for r in lines[k : k + size]])
    letters, tone = grid(at), grid(at + size)
    tone = np.where(tone == " ", "0", tone).astype(int)
    rng, ground, rows = random.Random(7), [], []
    drawn = sc.rows_of((letters, tone, np.zeros_like(tone)), x, y, cw, ch)
    for r in range(0, size, 3):
        lit = [(q, np.flatnonzero(letters[q] != " ")) for q in range(r, min(r + 3, size)) if drawn[q]]
        if not lit:
            continue
        delay = f'style="animation-delay:{1.4 + r * 0.026:.2f}s"'
        # Bare paper behind the figure, a little wider than it, so the sun stops short.
        paper = "".join(f"M{n(x + ink[0] * cw - 4)} {n(y + q * ch - 1.5)}h{n((ink[-1] + 1 - ink[0]) * cw + 8)}v{n(ch + 0.4)}H{n(x + ink[0] * cw - 4)}z" for q, ink in lit)
        ground.append(f'<path class="row" {delay} d="{paper}"/>')
        rows.append(f'<g class="row" {delay}>{"".join(drawn[r : r + 3])}</g>')
        first, last = lit[0][1][0], lit[0][1][-1]
        loose = "".join(mono(x + rng.uniform(first - 8, last + 8) * cw, y + r * ch + rng.uniform(4, 30), rng.choice("01+x#%"), cls="c") for _ in range(6))
        rows.append(f'<g class="loose" style="animation-delay:{1.1 + r * 0.026:.2f}s">{loose}</g>')
    css = f"""
.c {{ font-size: {n(cw / 0.6)}px; }}
.row {{ animation: row .5s ease-out backwards; }}
@keyframes row {{ from {{ opacity: 0; }} }}
.loose {{ fill: {sc.INKS[theme][0][2]}; opacity: 0; animation: loose .8s ease-out; }}
@keyframes loose {{ 0% {{ opacity: 0; transform: translateY(14px); }} 40% {{ opacity: .9; }} 100% {{ opacity: 0; }} }}
"""
    return f'<g class="paper">{"".join(ground)}</g><g style="font-size:{n(cw / 0.6)}px">{"".join(rows)}</g>', css


def ripple(L, x, y, cw, ch, reach):
    """Water. Every other pair of rows slides its own way, further the nearer it is."""
    rows, rng, out = L.rows(x, y, cw, ch), random.Random(17), []
    for k, r in enumerate(range(0, len(rows), 2)):
        pair = "".join(rows[r : r + 2])
        if pair:
            far = 0.6 + reach * (r / len(rows))
            out.append(f'<g class="w{k % 4}" style="--a:{n(far)}px;animation-delay:-{n(rng.uniform(0, 9))}s">{pair}</g>')
    css = "\n".join(f".w{k} {{ animation: wave {v}s ease-in-out infinite alternate; }}" for k, v in enumerate((3.1, 4.3, 3.7, 5.2)))
    css += "\n@keyframes wave { from { transform: translateX(calc(var(--a) * -1)); } to { transform: translateX(var(--a)); } }"
    return f'<g style="font-size:{n(cw / 0.6)}px">{"".join(out)}</g>', css


def wind(name, rng, reach):
    """Slides a spray of leaves. It is fixed somewhere out of sight, so it seems to sway."""
    a, b = rng.uniform(0.7, 1) * reach, rng.uniform(0.2, 0.5) * reach
    return (
        f".{name} {{ animation: {name} {n(rng.uniform(5, 8))}s ease-in-out -{n(rng.uniform(0, 8))}s infinite alternate; }} "
        f"@keyframes {name} {{ from {{ transform: translate({n(-a)}px, {n(-b)}px); }} 40% {{ transform: translate({n(a * 0.3)}px, {n(b * 0.6)}px); }} 65% {{ transform: translate({n(-a * 0.2)}px, 0); }} to {{ transform: translate({n(a)}px, {n(b)}px); }} }}"
    )


def sprays(theme, w, places, cw, ch, seed):
    """Leaves close to the viewer, as (x, y, direction, size, visibility)."""
    rng, out, css = random.Random(seed), [], []
    for k, (x, y, way, size, vis) in enumerate(places):
        L = sc.Layer(theme, size * 1.75, size * 1.35)
        L.vis = vis
        ox, oy = size * (0.2 if way > 0 else 1.55), size * 0.35
        sc.spray(L, ox, oy, way, size, rng, 1.25)
        L.edge(w * 0.045, w, x - ox)
        out.append(f'<g class="b{k}">{L.text(x - ox, y - oy, cw, ch)}</g>')
        css.append(wind(f"b{k}", rng, size * 0.035 + 0.8))
    return "".join(out), "\n".join(css)


def falling(theme, kind, count, box, drop, seed):
    """Leaves let go somewhere in the box and drift down."""
    rng = random.Random(seed)
    x0, y0, x1, y1 = box
    out, css = [], [".l { opacity: 0; }"]
    for k in range(count):
        span, dx, turn = rng.uniform(8, 14), rng.uniform(24, 80), rng.uniform(60, 200)
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        move = lambda t, side: f"translate({n(x + dx * t + side * 14)}px, {n(y + drop * t)}px) rotate({n(turn * t + side * 25)}deg)"
        out.append(f'<g class="l l{k}">{sc.fallen(theme, kind, rng)}</g>')
        css.append(
            f".l{k} {{ animation: l{k} {n(span)}s linear {n(rng.uniform(0, span))}s infinite; }} "
            f"@keyframes l{k} {{ 0% {{ opacity: 0; transform: {move(0, 0)}; }} 8% {{ opacity: 1; }} 30% {{ transform: {move(0.3, 1)}; }} 55% {{ transform: {move(0.55, -0.6)}; }} 80% {{ opacity: 1; transform: {move(0.8, 0.8)}; }} 100% {{ opacity: 0; transform: {move(1, 0)}; }} }}"
        )
    return "".join(out), "\n".join(css)


def leap(theme, x, y, size):
    """A koi that jumps out of the sea now and then."""
    L = sc.Layer(theme, size * 1.2, size * 0.56)
    for part in ("tail", "body"):
        sc.koi(L, size * 0.14, size * 0.28, size, 3, part)
    css = f"""
.leap {{ opacity: 0; transform-origin: {n(x)}px {n(y + 8)}px; animation: leap 13s linear 9s infinite; }}
@keyframes leap {{ 0% {{ opacity: 0; transform: rotate(-75deg); }} 1% {{ opacity: 1; }} 9% {{ opacity: 1; }} 10%, 100% {{ opacity: 0; transform: rotate(75deg); }} }}
"""
    return f'<g class="leap">{L.text(x - size * 0.6, y - 42, 1.5, 2.5)}</g>', css


def birds(theme, w, y, size):
    """Five birds that cross the sky, then leave it empty for a while."""
    poses = []
    for lift in (1, 0.15, -0.8):
        L = sc.Layer(theme, size, size * 0.8)
        sc.bird(L, size, size * 0.8, lift)
        poses.append(L.text(-size / 2, -size * 0.4, 1.1, 1.83, backed=False))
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
    L = sc.Layer(theme, size, size)
    sc.boat(L, size, size)
    flip = f' transform="translate({n(size)} 0) scale(-1 1)"' if back else ""
    art = f"<g{flip}>{L.text(0, -size, 1.3, 2.17)}</g>"
    home, out, over = (w * start, w + 10, -60) if not back else (w * start, -60, w + 10)
    turn = 100 * (abs(out - home) / (w + 70))
    css = f"""
.{name} {{ transform: translate({n(home)}px, {n(hz)}px); animation: {name} {span}s linear infinite; }}
@keyframes {name} {{ from {{ transform: translate({n(home)}px, {n(hz)}px); }} {n(turn)}% {{ transform: translate({n(out)}px, {n(hz)}px); }} {n(turn + 0.01)}% {{ transform: translate({n(over)}px, {n(hz)}px); }} to {{ transform: translate({n(home)}px, {n(hz)}px); }} }}
.bob {{ animation: bob 5s ease-in-out infinite alternate; }}
@keyframes bob {{ from {{ transform: rotate(-3deg); }} to {{ transform: translateY(1.5px) rotate(3deg); }} }}
"""
    return f'<g class="{name}"><g class="bob">{art}</g></g>', css


def scene(theme, narrow):
    c = THEMES[theme]
    if narrow:
        w, h, cw, ch = 440, 660, 2.05, 3.42
        px, py, sx, sy, sr, hz = 42, 178, 178, 326, 146, 532
        lines = [("b", 28, 58, 34, "Noor Mohammad"), ("b", 28, 95, 34, "Sowan"), ("p", 28, 125, 17, "I build AI automation and the"), ("p", 28, 148, 17, "full-stack systems around it.")]
        stems = [(396, 210, 3, 0.45), (425, 172, 6, 1)]
        near = [(446, 214, -1, 66, 1), (446, 318, -1, 54, 1), (446, 410, -1, 46, 0.8)]
        drops, fall = (340, 200, 390, 290), 240
        streaks = [(-60, 172, 250, 34), (210, 236, 260, 30)]
    else:
        w, h, cw, ch = 880, 590, 2.4, 4
        px, py, sx, sy, sr, hz = 400, 50, 560, 214, 178, 462
        lines = [("b", 48, 334, 34, "Noor Mohammad"), ("b", 48, 370, 34, "Sowan"), ("p", 48, 401, 16, "I build AI automation and the"), ("p", 48, 423, 16, "full-stack systems around it.")]
        stems = [(38, 0, 3.4, 0.4), (842, 40, 3.4, 0.4), (15, 0, 8, 1), (866, 0, 6.5, 1)]
        near = [(-8, 26, 1, 118, 1), (-6, 118, 1, 92, 1), (-6, 214, 1, 66, 0.75), (890, 20, -1, 84, 1), (888, 118, -1, 62, 1), (888, 214, -1, 50, 0.75)]
        drops, fall = (20, 40, 200, 160), 250
        streaks = [(150, 92, 330, 40), (330, 268, 250, 30), (560, 28, 330, 36)]
    parts, css = [], []

    def add(drawn):
        parts.append(drawn[0])
        css.append(drawn[1])

    rule, clip = rise(sr, hz, sy, w)
    add((f'<g clip-path="url(#sky)">{sun(c, sx, sy, sr, cw, ch)}</g>', rule))
    add(flecks(c, sx, sy, sr))
    for k, (x, y, wide, tall) in enumerate(streaks):
        L = sc.Layer(theme, wide, tall)
        sc.cloud(L, random.Random(k + 2))
        add((f'<g class="k{k}">{L.text(x, y, cw, ch, backed=False)}</g>', f".k{k} {{ animation: k{k} {70 + 23 * k}s ease-in-out infinite alternate; }} @keyframes k{k} {{ from {{ transform: translateX(-{30 + 8 * k}px); }} to {{ transform: translateX({60 - 9 * k}px); }} }}"))
    L = sc.Layer(theme, w, hz + 2)
    for x, top, rad, vis in stems:
        L.vis = vis
        sc.cane(L, x, hz + 2, top, rad, random.Random(int(x)), 0.004)
    parts.append(L.text(0, 0, cw, ch))
    add(birds(theme, w, sy - sr * (0.3 if narrow else 0.35), 24 if narrow else 28))
    add(boat(theme, w, hz, 20 if narrow else 23, "skiff", 0.14 if narrow else 0.42, 170, back=True))
    add(boat(theme, w, hz + 3, 30 if narrow else 36, start=0.02 if narrow else 0.1))
    add(figure(theme, px, py, cw, ch))
    water = sc.Layer(theme, w, h - hz)
    sc.sea(water, sx, sr * 0.8, 4)
    add(ripple(water.edge(w * 0.1), 0, hz, cw, ch, 9))
    add(leap(theme, w * (0.2 if narrow else 0.24), hz + 50, 58 if narrow else 66))
    add(sprays(theme, w, near, cw, ch, 5))
    add(falling(theme, GREEN, 5 if narrow else 7, drops, fall, 3))
    parts.append("".join(
        f'<g class="line" style="animation-delay:{n(3.2 + k * 0.45)}s"><text class="{v[0]}" x="{v[1]}" y="{v[2]}" font-size="{v[3]}" fill="{c["text"] if v[0] == "b" else c["muted"]}">{v[4]}</text></g>'
        for k, v in enumerate(lines)
    ))
    css.append(".line { animation: line 1.4s ease-out backwards; } @keyframes line { from { opacity: 0; transform: translateY(8px); } }")
    desc = "A portrait of Sowan in glasses, smiling, in front of a red sun that rises from a calm sea. Birds cross the sky, boats pass, bamboo sways and a koi jumps. Everything is drawn in text characters. I build AI automation and the full-stack systems around it."
    return document(w, h, "Noor Mohammad Sowan", desc, "\n".join((*css, sc.style(theme))), "".join(parts), clip)


def grove(theme, narrow):
    w, h, cw, ch = (440, 250, 2.05, 3.42) if narrow else (880, 320, 2.4, 4)
    L = sc.Layer(theme, w, h)
    sc.forest(L, w / 2, h * 0.5, random.Random(21), narrow)
    if narrow:
        places = [(-10, -8, 1, 104, 1), (-12, 74, 1, 70, 1), (450, -6, -1, 98, 1), (452, 84, -1, 66, 1)]
    else:
        places = [(-10, -10, 1, 150, 1), (-14, 92, 1, 104, 1), (150, -34, 1, 96, 0.9), (892, -8, -1, 146, 1), (894, 104, -1, 100, 1), (738, -36, -1, 92, 0.9)]
    leaves, css = sprays(theme, w, places, cw, ch, 8)
    loose, css2 = falling(theme, GREEN, 6 if narrow else 11, (20, -10, w - 110, h * 0.3), h * 0.62, 6)
    rng, sparks = random.Random(12), ""
    if theme == "dark":  # fireflies
        for _ in range(9 if narrow else 16):
            x, y = rng.uniform(0.06, 0.94) * w, rng.uniform(0.42, 0.86) * h
            sparks += f'<g class="spark" style="--x:{n(rng.uniform(-26, 26))}px;--y:{n(rng.uniform(-22, 6))}px;animation-duration:{n(rng.uniform(4, 8))}s;animation-delay:-{n(rng.uniform(0, 8))}s">{mono(x, y, "*", 6)}</g>'
    css3 = f""".spark {{ fill: {THEMES[theme]["lamp"]}; opacity: 0; animation: spark 6s ease-in-out infinite; }}
@keyframes spark {{ 0%, 100% {{ opacity: 0; }} 25% {{ opacity: 1; }} 45% {{ opacity: .3; }} 60% {{ opacity: 1; }} 85% {{ opacity: 0; transform: translate(var(--x), var(--y)); }} }}"""
    body = L.edge(w * 0.045).text(0, 0, cw, ch, backed=False) + sparks + leaves + loose
    return document(w, h, "Bamboo forest", "A stone path runs through a misty bamboo forest and under a red torii gate. Leaves sway and fall. Drawn in text characters.", "\n".join((css, css2, css3, sc.style(theme))), body)


def garden(theme, narrow):
    c = THEMES[theme]
    w, h, cw, ch = (440, 290, 2.05, 3.42) if narrow else (880, 340, 2.4, 4)
    bank = 182 if narrow else 200
    lx, px = (92, 212) if narrow else (186, 452)  # the lantern, and the pivot of the fountain
    py, rad, back, front = bank - 66, 8, 62, 74
    land, rng = sc.Layer(theme, w, bank + 8), random.Random(3)
    sc.garden(land, bank, lx, px, rng, narrow)
    # The spout stands on a thick stem. Its mouth is above the open end of the tube.
    mouth = px + front - 14
    post = mouth + (48 if narrow else 62)
    sc.cane(land, post, bank - 3, 14, 8.5, random.Random(4), 0)
    sc.tube(land, mouth, post - 6, 42, 5.5, rng)
    for side in (-10, 10):
        sc.cane(land, px + side, bank - 3, py - 14, 3.6, random.Random(9), 0)
    # A maple leans in from the right.
    if narrow:
        limbs = [((452, 150), (420, 108), (392, 82), (360, 66), (336, 62)), ((416, 104), (396, 100), (374, 104))]
        clouds = [(392, 26, 62, 17, 110), (430, 60, 50, 16, 90), (356, 58, 44, 13, 80), (394, 98, 40, 11, 66)]
    else:
        limbs = [((900, 178), (846, 126), (790, 92), (722, 72), (658, 66)), ((838, 120), (800, 122), (758, 132)), ((786, 90), (770, 58), (744, 34))]
        clouds = [(740, 26, 92, 20, 190), (842, 34, 80, 24, 190), (664, 62, 62, 16, 120), (804, 80, 84, 20, 170), (756, 128, 60, 14, 100), (862, 122, 50, 17, 100)]
    for pts in limbs:
        sc.branch(land, pts, 9 if pts is limbs[0] else 4.5)
    parts, css = [], []

    def add(drawn):
        parts.append(drawn[0])
        css.append(drawn[1])

    side, ink = w * 0.045, land.ink.copy()
    shown = land.edge(side).text(0, 0, cw, ch, backed=False)
    land.ink = ink
    leaves = []
    for k, (x, y, wide, tall, count) in enumerate(clouds):
        # Painted once into the view, for its reflection, and once on its own, to sway.
        sc.pad(land, x, y, wide, tall, count, random.Random(k), 4.6)
        L = sc.Layer(theme, wide * 2.4, tall * 3.4)
        sc.pad(L, wide * 1.2, tall * 1.5, wide, tall, count, random.Random(k), 4.6)
        L.edge(side, w, x - wide * 1.2)
        leaves.append((f'<g class="t{k}">{L.text(x - wide * 1.2, y - tall * 1.5, cw, ch)}</g>', wind(f"t{k}", rng, 2.2)))
    parts.append(shown)
    add(ripple(sc.mirror(land, h - bank - 6).edge(side), 0, bank + 6, cw, ch, 5))
    # Koi
    school = ((bank + 42, 64, 74, 0, 0.16), (bank + 72, 82, 96, 1, 0.60), (bank + 104, 72, 86, 0, 0.36))
    for k, (y, span, size, turned, start) in enumerate(school):
        size *= 0.8 if narrow else 1
        y = bank + (y - bank) * (0.78 if narrow else 1)
        fish = ""
        for part in ("tail", "body"):
            L = sc.Layer(theme, size * 1.2, size * 0.56)
            sc.koi(L, size * 0.14, size * 0.28, size, (3, 8, 5)[k], part)
            fish += f'<g class="{part}">{L.text(-size * 0.6, y - size * 0.28, 1.5, 2.5)}</g>'
        a, b, flip = (w + 90, -90, " scale(-1, 1)") if turned else (-90, w + 90, "")
        bob = lambda t: f"translate({n(a + (b - a) * t)}px, {n(5 * math.sin(t * 19 + k))}px){flip}"
        at = abs(w * start - a) / (w + 180)
        steps = " ".join(f"{n(t * 100)}% {{ transform: {bob(t)}; }}" for t in np.linspace(0, 1, 13))
        add((f'<g class="f{k}">{fish}</g>', f".f{k} {{ transform: {bob(at)}; animation: f{k} {span}s linear -{n(span * at)}s infinite, edge {span}s linear -{n(span * at)}s infinite; }} @keyframes f{k} {{ {steps} }} .f{k} .tail {{ transform-origin: {n(-size * 0.26)}px {n(y)}px; }}"))
    # The fountain
    pipe = sc.Layer(theme, back + front, rad * 2 + 2)
    sc.tube(pipe, 0, back + front, rad + 1, rad, rng, cut=True)
    tube = pipe.text(px - back, py - rad - 1, 1.8, 3)
    fall = lambda x, y0, y1, seed: "".join(
        mono(x + r.uniform(-1.8, 1.8), y0 + (y1 - y0) * k / 29, r.choice("|!;:'|"), 6, cls=f"d{k % 3}") for r in (random.Random(seed),) for k in range(30)
    )
    drops, spill = fall(mouth, 50, py - 27, 1), fall(px + front - 4, py + 36, bank - 22, 2)
    splash = "".join(mono(px + front - 4 + rng.uniform(-18, 18), bank - 24 - rng.uniform(0, 14), rng.choice(".':"), 6) for _ in range(14))
    rx, ry = px + front + 4, bank + 26
    hoop = "".join(mono(rx + 15 * math.cos(a) - 1.5, ry + 4.4 * math.sin(a) + 1.5, "~" if abs(math.sin(a)) > 0.5 else ".", 5) for a in np.linspace(0, 6.28, 26, endpoint=False))
    ring = "".join(f'<g class="ring r{k}">{hoop}</g>' for k in range(2))
    tall = 122 if narrow else 142
    glow = "".join(mono(lx + tall * 0.075 * u - 1, bank - 6 - tall * (0.61 - 0.045 * v), "#", 4) for u in np.linspace(-0.8, 0.8, 7) for v in (-1, 0, 1))
    parts.append(f"""{ring}<g fill="{c["text"]}">{drops}</g><g class="pipe">{tube}</g><g class="spill" fill="{c["text"]}">{spill}{splash}</g><g class="flame">{glow}</g>""")
    css.append(f"""
@keyframes edge {{ 0%, 8% {{ opacity: 0; }} 15%, 85% {{ opacity: 1; }} 92%, 100% {{ opacity: 0; }} }}
.tail {{ animation: beat 1s ease-in-out infinite alternate; }}
@keyframes beat {{ from {{ transform: skewY(-14deg); }} to {{ transform: skewY(14deg); }} }}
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
@keyframes flame {{ 0% {{ opacity: .15; }} 35% {{ opacity: 1; }} 55% {{ opacity: .4; }} 100% {{ opacity: .9; }} }}
""")
    for drawn in leaves:
        add(drawn)
    add(falling(theme, RED, 5 if narrow else 9, (w * 0.62, 40, w * 0.9, 120), bank - 30, 12))
    add(sprays(theme, w, [(-10, 0, 1, 62, 1), (-12, 58, 1, 44, 0.9)] if narrow else [(-12, 0, 1, 124, 1), (-14, 84, 1, 86, 0.9), (290, -30, 1, 70, 0.6)], cw, ch, 13))
    desc = "A garden pond at dusk. Koi swim past a glowing stone lantern, a red maple drops its leaves, and a bamboo fountain fills with water and tips. Drawn in text characters."
    return document(w, h, "Garden", desc, "\n".join((*css, sc.style(theme))), "".join(parts))


def make(job):
    name, theme, narrow = job
    path = OUT / f"{name}-{theme}{'-narrow' if narrow else ''}.svg"
    path.write_text(globals()[name](theme, narrow), encoding="utf-8")
    return f"{path.name}  {path.stat().st_size // 1024} KB"


def main():
    OUT.mkdir(exist_ok=True)
    with multiprocessing.Pool() as pool:
        for line in pool.imap(make, itertools.product(("scene", "grove", "garden"), THEMES, (False, True))):
            print(line)


if __name__ == "__main__":
    main()
