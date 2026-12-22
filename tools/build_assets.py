#!/usr/bin/env python3
"""Draws the two pictures in the profile README out of text characters.

    pip install pillow fonttools brotli
    python3 tools/build_assets.py

scene  a portrait in front of a red sun, over a slow sea
tide   a strip of the same sea, for the end of the page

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
        bg="#0d1117", text="#f0f6fc", muted="#9198a1", sun="#da3633", glint="#f85149", sea="#484f58",
        tones=["#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"],
    ),
    "light": dict(
        bg="#ffffff", text="#1f2328", muted="#59636e", sun="#cf222e", glint="#cf222e", sea="#afb8c1",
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
        ("m", "Mono", 400, "JetBrainsMono-Regular.ttf"), ("b", "Sans", 700, "Inter-Bold.otf"), ("p", "Sans", 500, "Inter-Medium.otf"),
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
.b {{ font-family: Sans, Helvetica, Arial, sans-serif; font-weight: 700; }}
.p {{ font-family: Sans, Helvetica, Arial, sans-serif; font-weight: 500; }}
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
        # Bare paper behind the figure, a little wider than it, so the sun stops short.
        ground.append(f'<rect x="{n(x + first * cw - 4)}" y="{n(y + r * ch - 2.4)}" width="{n((last - first) * cw + 8)}" height="{n(ch + 0.4)}"/>')
        by, delay = y + (r + 1) * ch, 0.6 + r * 0.024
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
.sun {{ animation: sun 2.4s ease-out backwards; }}
@keyframes sun {{ from {{ opacity: 0; }} }}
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
        body += f'<g mask="url(#glint)" fill="{c["glint"]}">{water}</g>'
    return body, "\n".join(css), defs


def scene(theme, narrow):
    c = THEMES[theme]
    if narrow:
        w, h, cw, ch = 440, 660, 2.05, 3.42
        px, py, sx, sy, sr, hz, rows, near = 42, 178, 178, 326, 146, 532, 15, 9
        lines = [("b", 28, 58, 29, "Noor Mohammad"), ("b", 28, 93, 29, "Sowan"), ("p", 28, 123, 16, "I build AI automation and the"), ("p", 28, 145, 16, "full-stack systems around it.")]
    else:
        w, h, cw, ch = 880, 590, 2.4, 4
        px, py, sx, sy, sr, hz, rows, near = 400, 50, 560, 214, 178, 462, 17, 9.5
        lines = [("b", 48, 352, 28, "Noor Mohammad"), ("b", 48, 386, 28, "Sowan"), ("p", 48, 416, 15, "I build AI automation and the"), ("p", 48, 437, 15, "full-stack systems around it.")]
    man, css1 = figure(c, theme, px, py, cw, ch)
    water, css2, defs = sea(c, w, hz, rows, near, 4, (sx, 150))
    words = "".join(f'<text class="{k}" x="{x}" y="{y}" font-size="{s}" fill="{c["text"] if k == "b" else c["muted"]}">{v}</text>' for k, x, y, s, v in lines)
    desc = "A portrait of Sowan in sunglasses, smiling, in front of a red sun over a calm sea. Everything is drawn in text characters. I build AI automation and the full-stack systems around it."
    return document(w, h, "Noor Mohammad Sowan", desc, css1 + css2, sun(c, sx, sy, sr, cw, ch) + man + water + words, defs)


def tide(theme, narrow):
    w, h = (440, 84) if narrow else (880, 96)
    body, css, defs = sea(THEMES[theme], w, 12, 10, 6.5 if narrow else 8, 9)
    return document(w, h, "Sea", "A strip of calm sea drawn in text characters.", css, body, defs)


def main():
    OUT.mkdir(exist_ok=True)
    for theme in THEMES:
        for name, draw in (("scene", scene), ("tide", tide)):
            for narrow in (False, True):
                path = OUT / f"{name}-{theme}{'-narrow' if narrow else ''}.svg"
                path.write_text(draw(theme, narrow), encoding="utf-8")
                print(f"{path.name}  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
