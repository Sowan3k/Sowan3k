#!/usr/bin/env python3
"""Draws the two pictures in the profile README out of text characters.

    pip install pillow fonttools brotli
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

from fontTools import subset
from fontTools.ttLib import TTFont

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets"
PORTRAIT = (TOOLS / "portrait.txt").read_text().splitlines()
RAMP = " .:;+ixoaXO#%@"  # same order as build_portrait.py
ADVANCE = 0.6  # width of a JetBrains Mono character, in ems

# GitHub's own colours. The tones are averaged from the photo.
THEMES = {
    "dark": dict(
        bg="#0d1117", text="#f0f6fc", muted="#9198a1", sun="#da3633", glint="#f85149", sea="#484f58", far="#30363d", stem="#196c2e", leaf="#2ea043", lamp="#d29922",
        tones=["#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"],
    ),
    "light": dict(
        bg="#ffffff", text="#1f2328", muted="#59636e", sun="#cf222e", glint="#cf222e", sea="#afb8c1", far="#d1d9e0", stem="#4ac26b", leaf="#1a7f37", lamp="#bf8700",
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


def picture(rows, size, x=0, y=0, cls="", fill=None):
    """Plain ASCII art. x, y is the bottom left corner."""
    return "".join(mono(x, y - (len(rows) - 1 - k) * size * 1.05, row, size, fill, cls) for k, row in enumerate(rows) if row.strip())


LEAVES = (
    ("  _,/", "=<-~-", "  `\\\\"),
    (" .-~", "<=--.", "  \\\\ `"),
    ("  //", "=<~", " `\\-."),
)
FLIP = str.maketrans("/\\<>`,", "\\/><,`")


def hem(w, h, body, fade):
    """Fades drawings out at the sides, so leaves and fish are not cut by the picture's edge."""
    a = n(fade / w)
    defs = (
        f'<linearGradient id="side"><stop offset="0" stop-color="#000"/><stop offset="{a}" stop-color="#fff"/><stop offset="{n(1 - fade / w)}" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
        f'<mask id="hem" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{h}"><rect width="{w}" height="{h}" fill="url(#side)"/></mask>'
    )
    return f'<g mask="url(#hem)">{body}</g>', defs


def bamboo(c, stalks, seed):
    """Stalks as (x, foot, height, letter size, near). Each leans in the wind from its foot."""
    rng = random.Random(seed)
    out, css = [], []
    for i, (x, foot, height, size, near) in enumerate(stalks):
        stem, leaf = (c["stem"], c["leaf"]) if near else (c["far"], c["far"])
        step, adv = size * 1.05, size * ADVANCE
        count, joint = int(height / step), rng.randint(5, 7)
        first = rng.randint(1, joint)
        body, side = [], rng.choice((0, 1))
        for r in range(count):
            y = foot - r * step
            knot = r % joint == first % joint
            body.append(mono(x, y, ("(=)" if knot else "| |") if near else ("+" if knot else "|"), size, stem))
            if knot and r > count * 0.35:
                side ^= 1
                for right in ((0, 1) if rng.random() < 0.35 else (side,)):
                    tuft = rng.choice(LEAVES)
                    wide = max(map(len, tuft))
                    if not right:
                        tuft = [t.ljust(wide)[::-1].translate(FLIP) for t in tuft]
                    left = x + (3 if near else 1) * adv if right else x - wide * adv
                    body.append(picture(tuft, size, left, y + step, fill=leaf))
        lean = rng.uniform(0.7, 1.5) * (1 if near else 0.7)
        out.append(f'<g class="s{i}">{"".join(body)}</g>')
        css.append(
            f".s{i} {{ transform-origin: {n(x)}px {n(foot)}px; animation: s{i} {n(rng.uniform(3.6, 6.2))}s ease-in-out -{n(rng.uniform(0, 6))}s infinite alternate; }} "
            f"@keyframes s{i} {{ from {{ transform: skewX({n(lean * 0.35)}deg); }} to {{ transform: skewX(-{n(lean * 1.5)}deg); }} }}"
        )
    return f'<g>{"".join(out)}</g>', "\n".join(css)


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


def leap(c, x, y, size):
    """A fish that jumps out of the sea now and then."""
    fish = mono(x - 2.5 * size * ADVANCE, y - 26, "><(('>", size)
    css = f"""
.leap {{ opacity: 0; transform-origin: {n(x)}px {n(y + 8)}px; animation: leap 13s linear 9s infinite; }}
@keyframes leap {{ 0% {{ opacity: 0; transform: rotate(-75deg); }} 1% {{ opacity: 1; }} 9% {{ opacity: 1; }} 10%, 100% {{ opacity: 0; transform: rotate(75deg); }} }}
"""
    return f'<g class="leap" fill="{c["glint"]}">{fish}</g>', css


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


def birds(c, w, y, size):
    """Five birds that cross the sky, then leave it empty for a while."""
    out = []
    for k, (dx, dy) in enumerate(((0, 0), (-19, -9), (-22, 8), (-39, -17), (-45, 15))):
        up, down = (mono(dx, dy, s, size, cls=f"wing {v}") for s, v in (("v", "up"), ("-", "down")))
        out.append(f'<g style="--d:-{n(k * 0.23)}s">{up}{down}</g>')
    css = f"""
.birds {{ transform: translate(-30px, {n(y)}px); animation: birds 34s linear 6s infinite; }}
@keyframes birds {{ 0% {{ transform: translate(-30px, {n(y)}px); }} 60%, 100% {{ transform: translate({w + 70}px, {n(y - 46)}px); }} }}
.wing {{ animation: flap .9s steps(1) var(--d) infinite; }}
.down {{ opacity: 0; animation-name: flop; }}
@keyframes flap {{ 0% {{ opacity: 1; }} 55%, 100% {{ opacity: 0; }} }}
@keyframes flop {{ 0% {{ opacity: 0; }} 55%, 100% {{ opacity: 1; }} }}
"""
    return f'<g class="birds" fill="{c["text"]}">{"".join(out)}</g>', css


def boat(c, w, hz, size, name="boat", start=0.1, span=120, back=False):
    """A small sail on the horizon. It passes behind the figure."""
    rows = ("   /|", "  /_|", "\\____/") if back else ("  |\\", "  |_\\", "\\____/")
    home, out, over = (w * start, w + 10, -40) if not back else (w * start, -40, w + 10)
    turn = 100 * (abs(out - home) / (w + 50))
    css = f"""
.{name} {{ transform: translate({n(home)}px, {n(hz)}px); animation: {name} {span}s linear infinite; }}
@keyframes {name} {{ from {{ transform: translate({n(home)}px, {n(hz)}px); }} {n(turn)}% {{ transform: translate({n(out)}px, {n(hz)}px); }} {n(turn + 0.01)}% {{ transform: translate({n(over)}px, {n(hz)}px); }} to {{ transform: translate({n(home)}px, {n(hz)}px); }} }}
.bob {{ animation: bob 5s ease-in-out infinite alternate; }}
@keyframes bob {{ from {{ transform: rotate(-3deg); }} to {{ transform: translateY(1.5px) rotate(3deg); }} }}
"""
    return f'<g class="{name}" fill="{c["muted"]}"><g class="bob">{picture(rows, size)}</g></g>', css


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
    flock, css5 = birds(c, w, sy - sr * (0.3 if narrow else 0.35), 10 if narrow else 11)
    sail, css6 = boat(c, w, hz + 2, 6 if narrow else 7)
    small, css8 = boat(c, w, hz - 1, 4 if narrow else 4.5, "skiff", 0.42, 170, back=True)
    if narrow:
        stalks = [(388, hz + 4, 330, 6.5, 0), (424, hz + 4, 372, 8, 1), (408, hz + 4, 290, 7.5, 1)]
        shed = (370, 180, 420, 300)
    else:
        stalks = [(34, hz + 4, 400, 7, 0), (838, hz + 4, 350, 7, 0), (4, hz + 4, 470, 10, 1), (22, hz + 4, 415, 9, 1), (862, hz + 4, 440, 9.5, 1)]
        shed = (30, 40, 190, 200)
    reeds, css9 = bamboo(c, stalks, 5)
    reeds, sides = hem(w, h, reeds, w * 0.03)
    shedding, css10 = falling(c, 5 if narrow else 8, shed, 210, 3)
    jump, css11 = leap(c, w * (0.2 if narrow else 0.22), hz + 46, 8 if narrow else 9)
    css7 = ".line { animation: line 1.4s ease-out backwards; } @keyframes line { from { opacity: 0; transform: translateY(8px); } }"
    sky = f'<g clip-path="url(#sky)">{sun(c, sx, sy, sr, cw, ch)}</g>' + loose + reeds + flock + small + sail
    desc = "A portrait of Sowan in sunglasses, smiling, in front of a red sun that rises from a calm sea. Birds cross the sky boats pass, bamboo sways and a fish jumps. Everything is drawn in text characters. I build AI automation and the full-stack systems around it."
    css = "\n".join((css1, css2, css3, css4, css5, css6, css7, css8, css9, css10, css11))
    return document(w, h, "Noor Mohammad Sowan", desc, css, sky + man + water + jump + shedding + words, defs + clip + sides)


def grove(theme, narrow):
    c = THEMES[theme]
    w, h = (440, 190) if narrow else (880, 220)
    rng = random.Random(21)
    foot, mid, gap = h - 14, w * 0.5, 78 if narrow else 118
    stalks = []
    for near, pitch in ((0, 19), (1, 33 if narrow else 37)):
        x = 6
        while x < w - 14:
            if abs(x + 6 - mid) > gap * (1 if near else 0.72):
                stalks.append((x, foot, rng.uniform(0.72, 1.0) * h * (1 if near else 0.95), rng.uniform(8.5, 10.5) if near else rng.uniform(6, 7.5), near))
            x += pitch * rng.uniform(0.6, 1.35)
    trees, css = bamboo(c, stalks, 8)
    leaves, css2 = falling(c, 9 if narrow else 16, (10, 10, w - 90, h * 0.4), h * 0.55, 6)
    size = 7 if narrow else 9
    gate = (
        "\\=====================/",
        "  \\__||__________||__/",
        "     ||    ||    ||",
        "   ==||==========||==",
        "     ||          ||",
        "     ||          ||",
        "     ||          ||",
        "     ||          ||",
        "    [==]        [==]",
    )
    art = picture(gate, size, mid - 11.5 * size * ADVANCE, foot, fill=c["sun"])
    turf = "".join(rng.choice("..,,__'\"-.") for _ in range(int(w / (8 * ADVANCE)) + 1))
    ground = mono(0, foot + 8, turf, 8, c["sea"])
    flock, css3 = birds(c, w, h * 0.3, 9)
    return document(w, h, "Bamboo forest", "A bamboo forest swaying in the wind, with a red torii gate in the clearing. Drawn in text characters.", "\n".join((css, css2, css3)), *hem(w, h, flock + trees + art + ground + leaves, w * 0.05))


def garden(theme, narrow):
    c = THEMES[theme]
    w, h = (440, 216) if narrow else (880, 224)
    bank = 132
    size = 9
    adv = size * ADVANCE
    water, css, defs = sea(c, w, bank + 14, 11 if not narrow else 10, 6, 9)
    fx = 196 if narrow else 520  # pivot of the fountain
    py = bank - 34
    # The spout, its post, and the water that runs into the open end of the tube.
    mouth = fx + 9 * adv
    spout = picture(("(=====(=====|", ), size, mouth - 2, py - 38, fill=c["stem"])
    post = "".join(mono(mouth + 11 * adv, bank - r * size * 1.05, "(=)" if r % 5 == 3 else "| |", size, c["stem"]) for r in range(12))
    drops = "".join(mono(mouth - 3, py - 32 + k * 7, "|" if k % 2 else ":", 8, cls=f"d{k % 3}") for k in range(4))
    tube = mono(fx - 7 * adv, py + 3, "[====(=====(=====/", size, c["leaf"])
    stand = picture(("/|\\", " | ", "/_\\"), size, fx - 1.5 * adv, bank, fill=c["muted"])
    spill = "".join(mono(mouth + 4 + (k % 3) * 4, py + 16 + k * 6, s, 8) for k, s in enumerate(":|;|:'"))
    rock = picture(("  _.--._", ".(______)._"), size, fx - 12 * adv, bank, fill=c["sea"])
    fountain = f"""{rock}{post}{spout}{stand}<g fill="{c["text"]}">{drops}<g class="spill">{spill}</g></g><g class="tube">{tube}</g>"""
    ring = "".join(f'<g class="ring r{k}">{mono(mouth + 8 - 3.5 * adv, bank + 24, "(     )", size)}</g>' for k in range(2))
    lx = 44 if narrow else 150
    lamp = picture(("    _/\\_", " __/____\\__", "   |    |", "   |____|", "    |  |", "    |  |", "  _/____\\_"), size, lx, bank, fill=c["muted"])
    flame = f'<g class="flame" fill="{c["lamp"]}">{mono(lx + 4.5 * adv, bank - 4 * size * 1.05, "()", size)}</g>'
    stalks = [(w - 14, bank, 128, 9, 1), (w - 34, bank, 112, 7, 0), (w - 52, bank, 122, 8.5, 1), (4, bank, 124, 9, 1), (22, bank, 100, 7, 0)]
    if not narrow:
        stalks += [(w - 86, bank, 105, 7, 0), (w - 108, bank, 116, 8.5, 1), (46, bank, 114, 8.5, 1), (72, bank, 96, 7, 0)]
    trees, css2 = bamboo(c, stalks, 13)
    rng = random.Random(2)
    turf = mono(0, bank + 7, "".join(rng.choice("..,,__-.'") for _ in range(int(w / (8 * ADVANCE)) + 1)), 8, c["sea"])
    koi = []
    for k, (y, span, sz, back, start) in enumerate(((bank + 40, 46, 10, 0, 0.3), (bank + 57, 60, 12, 1, 0.72), (bank + 73, 52, 11, 0, 0.5))):
        body = "<')))><" if back else "><((('>"
        a, b = (w + 20, -80) if back else (-80, w + 20)
        koi.append(f'<g class="koi k{k}"><g class="wag" style="animation-delay:-{n(k * 0.7)}s">{mono(0, y, body, sz)}</g></g>')
        css += f"\n.k{k} {{ transform: translateX({n(w * start)}px); animation: k{k} {span}s linear -{n(span * abs(w * start - a) / (w + 100))}s infinite; }} @keyframes k{k} {{ from {{ transform: translateX({a}px); }} to {{ transform: translateX({b}px); }} }}"
    leaves, css3 = falling(c, 5 if narrow else 8, (w - 190, 10, w - 60, 60), 110, 12)
    css4 = f"""
.koi {{ fill: {c["glint"]}; }}
.wag {{ animation: wag 2.2s ease-in-out infinite alternate; }}
@keyframes wag {{ from {{ transform: translateY(-2px); }} to {{ transform: translateY(2px); }} }}
.tube {{ transform: rotate(-16deg); transform-origin: {n(fx)}px {n(py)}px; animation: tube 9s infinite; }}
@keyframes tube {{ 0%, 62% {{ transform: rotate(-16deg); animation-timing-function: ease-in; }} 68%, 78% {{ transform: rotate(20deg); animation-timing-function: ease-in; }} 82% {{ transform: rotate(-16deg); }} 84% {{ transform: rotate(-12deg); }} 86%, 100% {{ transform: rotate(-16deg); }} }}
.spill {{ opacity: 0; animation: spill 9s infinite; }}
@keyframes spill {{ 0%, 66% {{ opacity: 0; transform: translateY(-8px); }} 69% {{ opacity: 1; }} 78% {{ opacity: 1; }} 81%, 100% {{ opacity: 0; transform: translateY(14px); }} }}
.d0, .d1, .d2 {{ animation: drip .6s steps(1) infinite; }}
.d1 {{ animation-delay: -.2s; }}
.d2 {{ animation-delay: -.4s; }}
@keyframes drip {{ 0% {{ opacity: 1; }} 60% {{ opacity: .25; }} }}
.ring {{ fill: {c["muted"]}; opacity: 0; transform-origin: {n(mouth + 8)}px {n(bank + 21)}px; animation: ring 9s ease-out infinite; }}
.r1 {{ animation-delay: .5s; }}
@keyframes ring {{ 0%, 70% {{ opacity: 0; transform: scale(.3); }} 73% {{ opacity: 1; }} 92%, 100% {{ opacity: 0; transform: scale(3.4, 1.5); }} }}
.flame {{ animation: flame 1.7s ease-in-out infinite alternate; }}
@keyframes flame {{ 0% {{ opacity: .55; }} 35% {{ opacity: 1; }} 55% {{ opacity: .7; }} 100% {{ opacity: 1; }} }}
"""
    body, sides = hem(w, h, trees + lamp + flame + turf + water + ring + "".join(koi) + fountain + leaves, w * 0.05)
    desc = "A pond with koi, a stone lantern, bamboo, and a bamboo fountain that fills with water and tips. Drawn in text characters."
    return document(w, h, "Garden", desc, "\n".join((css, css2, css3, css4)), body, defs + sides)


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
