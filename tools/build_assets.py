#!/usr/bin/env python3
"""Draws every graphic in assets/ for the profile README.

Run from the repo root:  python3 tools/build_assets.py

Everything is plain SVG with CSS animation, so GitHub can show it as an image.
Each graphic comes in two widths, 880 for desktop and 440 for phones, and in
GitHub's light and dark themes.

Text is set in Inter, the terminal in JetBrains Mono. Each SVG carries the few
letters it uses, so it looks the same on every device. The fonts are in tools/fonts.
The portrait comes from tools/portrait.txt (see build_portrait.py).

Needs:  pip install pillow fonttools brotli
"""
import base64
import html
import io
import pathlib
import random
import re

from fontTools import subset
from fontTools.ttLib import TTFont
from PIL import ImageFont

TOOLS = pathlib.Path(__file__).resolve().parent
OUT = TOOLS.parent / "assets"

# Colours from GitHub's Primer design system. Blue is the accent. Green is kept for
# contribution squares (G1 to G4) and for success.
THEMES = {
    "dark": dict(
        BG="#0d1117", PANEL="#151b23", EMPTY="#1c232c", TEXTCELL="#2a313c", LINE="#3d444d",
        FG="#f0f6fc", MUTED="#9198a1", ACC="#4493f8", OK="#3fb950",
        G1="#033a16", G2="#196c2e", G3="#2ea043", G4="#56d364", HI="#aff5b4", BTN="#238636", BTN2="#212830", PILL="#1f6feb",
    ),
    "light": dict(
        BG="#ffffff", PANEL="#f6f8fa", EMPTY="#eff2f5", TEXTCELL="#d1d9e0", LINE="#d1d9e0",
        FG="#1f2328", MUTED="#59636e", ACC="#0969da", OK="#1a7f37",
        G1="#aceebb", G2="#4ac26b", G3="#2da44e", G4="#116329", HI="#4ac26b", BTN="#1f883d", BTN2="#f6f8fa", PILL="#0969da",
    ),
}
THEME = "dark"


def use_theme(name):
    globals().update(THEMES[name], THEME=name)


use_theme("dark")

# ---------------------------------------------------------------- text ----

FILES = {
    ("sans", False): "Inter-Medium.otf",
    ("sans", True): "Inter-Bold.otf",
    ("mono", False): "JetBrainsMono-Regular.ttf",
    ("mono", True): "JetBrainsMono-Bold.ttf",
}
FALLBACK = {"sans": "Helvetica, Arial, sans-serif", "mono": "ui-monospace, Menlo, Consolas, monospace"}
FACES = {k: ImageFont.truetype(str(TOOLS / "fonts" / f), 200) for k, f in FILES.items()}


def measure(s, size, b=False, mono=False):
    return FACES[("mono" if mono else "sans", b)].getlength(s) * size / 200


def font_css(svg):
    """Embeds only the characters each font draws in this SVG."""
    used = {}
    for attrs, body in re.findall(r"<text ([^>]*)>([^<]*)</text>", svg):
        fam = "mono" if re.search(r'class="[^"]*\bm\b', attrs) else "sans"
        used.setdefault((fam, 'font-weight="700"' in attrs), set()).update(html.unescape(body))
    out = [f"text {{ font-family: S, {FALLBACK['sans']}; font-weight: 500; }}", 'text[font-weight="700"] { font-weight: 700; }', f".m {{ font-family: M, {FALLBACK['mono']}; }}", '.m:not([font-weight]) { font-weight: 400; }']
    for (fam, bold), chars in sorted(used.items()):
        font = TTFont(TOOLS / "fonts" / FILES[(fam, bold)])
        opt = subset.Options(flavor="woff2", layout_features=["kern"], notdef_outline=False)
        sub = subset.Subsetter(opt)
        sub.populate(unicodes=[ord(c) for c in chars])
        sub.subset(font)
        font.flavor = "woff2"
        buf = io.BytesIO()
        font.save(buf)
        weight = 700 if bold else (400 if fam == "mono" else 500)
        data = base64.b64encode(buf.getvalue()).decode()
        out.append(f"@font-face {{ font-family: {'M' if fam == 'mono' else 'S'}; font-weight: {weight}; src: url(data:font/woff2;base64,{data}) format('woff2'); font-display: swap; }}")
    return "\n".join(out)


def esc(s):
    return html.escape(str(s), quote=True)


def n(v):
    return f"{v:.2f}".rstrip("0").rstrip(".")


def T(x, y, s, size, *, b=False, i=False, fill=None, anchor="start", cls="", extra="", mono=False, raw=False):
    """One line of text. Returns (svg, width). i marks a small side note.

    Inter looks larger than its point size, so sizes are trimmed unless raw is set.
    """
    fill = fill or FG
    if not raw:
        size *= 0.86 if i else 0.9
    w = measure(s, size, b, mono)
    a = f'x="{n(x)}" y="{n(y)}" font-size="{n(size)}" fill="{fill}"'
    if b:
        a += ' font-weight="700"'
    if anchor != "start":
        a += f' text-anchor="{anchor}"'
    cls = f"m {cls}".strip() if mono else cls
    if cls:
        a += f' class="{cls}"'
    if extra:
        a += " " + extra
    return f"<text {a}>{esc(s)}</text>", w


def t(*args, **kw):
    return T(*args, **kw)[0]


def cell(x, y, size, fill=None, cls="", style="", rx=None):
    a = f'x="{n(x)}" y="{n(y)}" width="{n(size)}" height="{n(size)}" rx="{n(rx if rx is not None else size * 0.24)}"'
    if fill:
        a += f' fill="{fill}"'
    if cls:
        a += f' class="{cls}"'
    if style:
        a += f' style="{style}"'
    return f"<rect {a}/>"


def doc(w, h, title, desc, css, body, defs=""):
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-labelledby="t d">
<title id="t">{esc(title)}</title>
<desc id="d">{esc(desc)}</desc>
<defs>
<linearGradient id="pulse" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{ACC}" stop-opacity="0"/><stop offset="1" stop-color="{ACC}"/></linearGradient>
{defs}</defs>
<style>
@FONTS@
.pulse {{ animation: pulse 2s ease-in-out infinite; }}
@keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: .3; }} }}
{css}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .motion {{ display: none; }} }}
</style>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="{BG}"/>
<rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="12" fill="none" stroke="{LINE}"/>
{body}
</svg>
"""
    return svg.replace("@FONTS@", font_css(svg))


def chip(x_right, y, label, dot=False, left=None):
    """A pill like a GitHub label. Anchored by its right edge, or its left edge if given."""
    txt, w = T(0, 0, label, 13, b=True, fill=ACC)
    pad = 25 if dot else 12
    pw = w + pad + 12
    x = left if left is not None else x_right - pw
    out = [f'<rect x="{n(x)}" y="{n(y)}" width="{n(pw)}" height="24" rx="12" fill="none" stroke="{PILL}"/>']
    if dot:
        out.append(f'<circle class="pulse" cx="{n(x + 14)}" cy="{n(y + 12)}" r="3.2" fill="{OK}"/>')
    out.append(t(x + pad, y + 16.3, label, 13, b=True, fill=ACC))
    return "\n".join(out)


# ---------------------------------------------------------------- hero ----

GLYPH = {
    "S": [".###.", "#...#", "#....", ".###.", "....#", "#...#", ".###."],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"],
}

# Tones averaged from the photo itself. It keeps them, on its own dark ground, in both themes.
TONES = ["#3a3b40", "#626368", "#8d8c91", "#bfbec3", "#eae9ed"]
PHOTO_BG = "#0d1117"

PORTRAIT = (TOOLS / "portrait.txt").read_text().splitlines()
RAMP = " .:;+ixoaXO#%@"  # same order as build_portrait.py

TERMINAL = [
    ("docintel", "91/91 synthetic invoices correct"),
    ("bahasabot", "78 s \u2192 280 ms on repeat courses"),
    ("award", "Silver, PIXEL 2026"),
    ("status", "open to AI engineering roles"),
]


def portrait(x, y, cw, chh):
    """The photo as text. Rows arrive top down, each out of a few loose characters."""
    rng = random.Random(7)
    size = cw / 0.6
    out, count = [], 0
    for r, row in enumerate(PORTRAIT):
        if not row.strip():
            continue
        count += len(row.replace(" ", ""))
        by, delay = y + (r + 1) * chh, 0.3 + r * 0.024
        parts = []
        for tone in range(len(TONES)):
            keep = "".join(ch if ch != " " and (RAMP.index(ch) - 1) * len(TONES) // (len(RAMP) - 1) == tone else " " for ch in row).rstrip()
            if keep:
                lead = len(keep) - len(keep.lstrip())
                parts.append(f'<text class="m p{tone}" x="{n(x + lead * cw)}" y="{n(by)}">{esc(keep.lstrip())}</text>')
        out.append(f'<g class="row" style="animation-delay:{delay:.2f}s">{"".join(parts)}</g>')
        first, last = len(row) - len(row.lstrip()), len(row)
        loose = "".join(
            f'<text class="m" x="{n(x + rng.uniform(first - 8, last + 8) * cw)}" y="{n(by + rng.uniform(0, 26))}">{rng.choice("01+x#%")}</text>' for _ in range(5)
        )
        out.append(f'<g class="loose motion" style="animation-delay:{max(0, delay - 0.3):.2f}s">{loose}</g>')
    css = (
        f".row text, .loose text {{ font-size: {n(size)}px; white-space: pre; }}\n"
        + "\n".join(f".p{k} {{ fill: {c}; }}" for k, c in enumerate(TONES))
        + f"""
.row {{ animation: row .5s ease-out backwards; }}
@keyframes row {{ from {{ opacity: 0; }} }}
.loose {{ fill: {TONES[2]}; opacity: 0; animation: loose .8s ease-out both; }}
@keyframes loose {{ 0% {{ opacity: 0; transform: translateY(14px); }} 40% {{ opacity: .9; }} 100% {{ opacity: 0; transform: translateY(0); }} }}
"""
    )
    return out, css, count


def terminal(x, y, w, size):
    """A small window that types out real results."""
    lh = size * 1.95
    h = 30 + lh * (len(TERMINAL) + 1) + 14
    out = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{n(h)}" rx="6" fill="{PANEL}" stroke="{LINE}"/>',
        f'<path d="M{x} {y + 30} h{w}" stroke="{LINE}"/>',
    ]
    out.append(t(x + 15, y + 19.5, "results.sh", size, mono=True, raw=True))
    tx, cw, delay = x + 15, size * 0.6, 0.8

    def typed(parts, by, chars):
        nonlocal delay
        g = f'<g class="ty" style="animation-duration:{chars * 0.022:.2f}s;animation-delay:{delay:.2f}s;animation-timing-function:steps({chars})">{"".join(parts)}</g>'
        delay += chars * 0.022 + 0.18
        return g

    by = y + 30 + lh * 0.95
    out.append(typed([t(tx, by, "$", size, b=True, fill=ACC, mono=True, raw=True), t(tx + 2 * cw, by, "./sowan --results", size, fill=FG, mono=True, raw=True)], by, 19))
    for k, (key, val) in enumerate(TERMINAL):
        by += lh
        last = k == len(TERMINAL) - 1
        out.append(
            typed([t(tx, by, key, size, fill=ACC, mono=True, raw=True), t(tx + 11 * cw, by, val, size, b=last, fill=OK if last else FG, mono=True, raw=True)], by, 11 + len(val))
        )
    out.append(f'<rect class="cur" x="{n(tx + (12 + len(TERMINAL[-1][1])) * cw)}" y="{n(by - size * 0.85)}" width="{n(cw)}" height="{n(size * 1.1)}" fill="{FG}"/>')
    css = f"""
.ty {{ animation: ty 1s both; }}
@keyframes ty {{ from {{ clip-path: inset(-4px 100% -4px 0); }} to {{ clip-path: inset(-4px -20px -4px 0); }} }}
.cur {{ animation: cur 1.1s {delay:.2f}s steps(1) infinite backwards; }}
@keyframes cur {{ 0% {{ opacity: 0; }} 50%, 100% {{ opacity: 1; }} }}
"""
    return out, css, h


def hero(narrow=False):
    if narrow:
        W, H = 440, 836
        art, css1, count = portrait(11, 201, 2.2, 3.64)
        ground = (12, 212, 416, 388)
        term, css2, _ = terminal(24, 612, 392, 12)
        body = [
            t(24, 50, "Software engineer \u00b7 Dhaka, UTC+6", 15, fill=MUTED),
            t(22, 98, "Noor Mohammad", 45, b=True),
            t(22, 142, "Sowan", 45, b=True),
            t(24, 174, "I build AI automation and the", 18.5, fill=FG),
            t(24, 197, "full-stack systems around it.", 18.5, fill=FG),
        ] + term
        body.append(t(W / 2, H - 22, f"{count:,} characters, drawn by a script in this repo", 13, i=True, fill=MUTED, anchor="middle"))
    else:
        W, H = 880, 490
        art, css1, count = portrait(409, 18, 2.4, 4)
        ground = (408, 14, 458, 462)
        term, css2, h = terminal(40, 262, 356, 11.4)
        body = [
            t(40, 66, "Software engineer \u00b7 Dhaka, UTC+6", 15, fill=MUTED),
            t(38, 120, "Noor Mohammad", 47, b=True),
            t(38, 167, "Sowan", 47, b=True),
            t(40, 204, "I build AI automation and the", 19, fill=FG),
            t(40, 228, "full-stack systems around it.", 19, fill=FG),
        ] + term
        body.append(t(W - 40, H - 21, f"{count:,} characters, drawn by a script in this repo", 13, i=True, fill=THEMES["dark"]["MUTED"], anchor="end"))
    if THEME == "light":
        x, y, w, h = ground
        art.insert(0, f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{PHOTO_BG}"/>')
    body = art + body
    desc = (
        "A portrait of Sowan in sunglasses, smiling, drawn in text characters. Software engineer in Dhaka, open to AI engineering roles. "
        "I build AI automation and the full-stack systems around it. A terminal lists results: "
        + ". ".join(f"{a}, {b_}" for a, b_ in TERMINAL) + "."
    )
    return doc(W, H, "Noor Mohammad Sowan", desc, css1 + css2, "\n".join(body))


# --------------------------------------------------------------- method ----

STEPS = [
    ("Requirements", "what it must do", ["#######", "#.....#", "#.###.#", "#.....#", "#.###.#", "#.....#", "#######"]),
    ("Rules", "CLAUDE.md", ["..###..", ".#...#.", ".#...#.", "#######", "###.###", "###.###", "#######"]),
    ("Phases", "PHASES.md", [".....##", ".....##", "...####", "...####", ".######", ".######", "#######"]),
    ("Build", "Claude Code", [".......", "..#.#..", ".#...#.", "#.....#", ".#...#.", "..#.#..", "......."]),
    ("Log", "STATUS · DECISIONS", [".......", "#.#####", ".......", "#.#####", ".......", "#.#####", "......."]),
    ("Test, ship", "CI, then deploy", [".......", "......#", ".....##", "#...##.", "##.##..", ".###...", "..#...."]),
]


def method(narrow=False):
    if narrow:
        W, H = 440, 372
        centers = [(80 + (k % 3) * 140, 104 + (k // 3) * 152) for k in range(6)]
    else:
        W, H = 880, 212
        centers = [(92 + k * 139.2, 104) for k in range(6)]
    cycle = 7.0
    body = [t(24 if narrow else 40, 46, "Spec first, then phase by phase", 15, fill=MUTED)]
    if not narrow:
        body.append(t(W - 40, 46, "nothing gets built before it is written down", 14, i=True, fill=MUTED, anchor="end"))
        x0, x1 = centers[0][0], centers[-1][0]
        body.append(f'<path d="M{n(x0)} 104 H{n(x1)}" stroke="{LINE}" stroke-width="2"/>')
        body.append(
            f'<clipPath id="track"><rect x="{n(x0)}" y="100" width="{n(x1 - x0)}" height="8"/></clipPath>'
            f'<g clip-path="url(#track)"><rect class="runner motion" x="{n(x0 - 70)}" y="103" width="70" height="2" fill="url(#pulse)"/></g>'
        )
    span = centers[-1][0] - centers[0][0] if not narrow else 1
    for k, (title, sub, icon) in enumerate(STEPS):
        cx, cy = centers[k]
        delay = (centers[k][0] - centers[0][0]) / (span + 70) * cycle * 0.85 if not narrow else k * 1.0
        body.append(
            f'<rect class="pan" style="animation-delay:{delay:.2f}s" x="{n(cx - 29)}" y="{n(cy - 29)}" width="58" height="58" rx="6"/>'
        )
        for r, row in enumerate(icon):
            for c, bit in enumerate(row):
                if bit == "#":
                    body.append(cell(cx - 20.5 + c * 6, cy - 20.5 + r * 6, 5, cls="ic", style=f"animation-delay:{delay:.2f}s", rx=1.2))
        body.append(t(cx, cy - 37, f"0{k + 1}", 13.5, fill=MUTED, anchor="middle"))
        body.append(t(cx, cy + 51, title, 16.5, b=True, anchor="middle"))
        body.append(t(cx, cy + 70, sub, 13, i=True, fill=MUTED, anchor="middle"))
    css = f"""
.pan {{ fill: {PANEL}; stroke: {LINE}; stroke-width: 1.2; animation: pan {cycle}s linear infinite backwards; }}
.ic {{ fill: {MUTED}; animation: ic {cycle}s linear infinite backwards; }}
@keyframes pan {{ 0% {{ stroke: {LINE}; }} 2%, 16% {{ stroke: {ACC}; }} 30%, 100% {{ stroke: {LINE}; }} }}
@keyframes ic {{ 0% {{ fill: {MUTED}; }} 2%, 16% {{ fill: {FG}; }} 30%, 100% {{ fill: {MUTED}; }} }}
.runner {{ animation: go {cycle}s linear infinite; }}
@keyframes go {{ 0% {{ transform: translateX(0); opacity: 1; }} 85% {{ transform: translateX({n(span + 70)}px); opacity: 1; }} 86%, 100% {{ transform: translateX({n(span + 70)}px); opacity: 0; }} }}
"""
    desc = "Six steps in order: requirements, rules in CLAUDE.md, phases in PHASES.md, build with Claude Code, log in STATUS.md and DECISIONS.md, then test in CI and ship."
    return doc(W, H, "How I build", desc, css, "\n".join(body))


# ---------------------------------------------------------------- cards ----


def metrics(items, W, y, narrow, first_green=True):
    out = []
    if narrow:
        for k, (big, cap) in enumerate(items):
            x = 24 + (k % 2) * 200
            yy = y + (k // 2) * 62
            out.append(t(x, yy, big, 26, b=True, fill=OK if (k == 0 and first_green) else FG))
            out.append(t(x, yy + 19, cap, 12.5, fill=MUTED))
    else:
        xs = [40, 250, 460, 670]
        for k, (big, cap) in enumerate(items):
            out.append(t(xs[k], y, big, 28, b=True, fill=OK if (k == 0 and first_green) else FG))
            out.append(t(xs[k], y + 19, cap, 12.5, fill=MUTED))
    return out


def docintel(narrow=False):
    rng = random.Random(5)
    W, H = (440, 758) if narrow else (880, 362)
    L = 24 if narrow else 40
    body = []
    if narrow:
        body.append(t(L, 46, "Featured build · November 2026", 15, fill=MUTED))
        body.append(chip(0, 62, "Built in 5 days, on a phone", left=L))
        body.append(t(L - 1, 136, "DocIntel", 40, b=True))
        body.append(t(L, 166, "Reads invoices from PDFs, scans,", 17.5, fill=FG))
        body.append(t(L, 188, "phone photos, Excel and CSV.", 17.5, fill=FG))
        body.append(t(L, 214, "Gemini reads the fields.", 17.5, i=True, fill=MUTED))
        body.append(t(L, 236, "Python checks every number.", 17.5, i=True, fill=MUTED))
        px, py, pw, ph, pitch, size, cols, rows = L, 256, 392, 104, 14, 9, 26, 6
    else:
        body.append(t(L, 50, "Featured build · November 2026", 15, fill=MUTED))
        body.append(chip(W - 40, 31, "Built in 5 days, on a phone"))
        body.append(t(L - 1, 102, "DocIntel", 40, b=True))
        body.append(t(L, 131, "Reads invoices from PDFs, scans, phone photos, Excel and CSV.", 17.5, fill=FG))
        body.append(t(L, 154, "Gemini reads the fields. Python checks every number.", 17.5, i=True, fill=MUTED))
        px, py, pw, ph, pitch, size, cols, rows = 612, 72, 228, 92, 8, 5, 26, 9

    # The invoice: dim squares are text, brighter ones are the eight fields.
    ox = px + (pw - (cols * pitch - (pitch - size))) / 2
    oy = py + (ph - (rows * pitch - (pitch - size))) / 2
    body.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="{PANEL}" stroke="{LINE}"/>')
    field_rows = [0, 1, 2, 3, 5, 6, 7, 8] if rows == 9 else [0, 1, 1, 2, 3, 4, 5, 5]
    fields, used = {}, {}
    for k, r in enumerate(field_rows):
        ln = rng.choice([3, 4, 5])
        left_side = used.get(r, 0) == 1
        c0 = rng.randint(1, 4) if left_side else cols - ln - rng.randint(0, 2)
        used[r] = used.get(r, 0) + 1
        for c in range(c0, c0 + ln):
            fields[(r, c)] = k
    cycle, t_start, t_len = 8.0, 0.4, 3.2
    css_rows = []
    for r in range(rows):
        p = (t_start + (r + 0.5) / rows * t_len) / cycle * 100
        css_rows.append(
            f".f{r} {{ animation: f{r} {cycle}s linear infinite; }}\n"
            f"@keyframes f{r} {{ 0%, {p:.1f}% {{ fill: {TEXTCELL}; }} {p + 1.5:.1f}% {{ fill: {HI}; }} {p + 5:.1f}%, 90% {{ fill: {G4}; }} 95%, 100% {{ fill: {TEXTCELL}; }} }}"
        )
        length = rng.randint(cols // 3, cols - 2)
        for c in range(cols):
            x, y = ox + c * pitch, oy + r * pitch
            if (r, c) in fields:
                body.append(cell(x, y, size, fill=G4, cls=f"f{r}", rx=size * 0.22))
            elif c < length and rng.random() > 0.22 and not any((r, cc) in fields for cc in (c - 1, c + 1)):
                body.append(cell(x, y, size, fill=TEXTCELL, rx=size * 0.22))
    move = rows * pitch - (pitch - size)
    body.append(
        f'<rect class="scan motion" x="{n(ox - 4)}" y="{n(oy - 2)}" width="{n(cols * pitch - (pitch - size) + 8)}" height="1.6" rx=".8" fill="{HI}"/>'
    )

    stages = [("Ingest", "PyMuPDF · OpenCV"), ("OCR", "Tesseract, vision"), ("Extract", "Gemini + evidence"), ("Validate", "11 Decimal rules"), ("Review, search", "queue · pgvector")]
    if narrow:
        body.append(t(W - L, py + ph + 20, "eight fields, each checked against its source", 12.5, i=True, fill=MUTED, anchor="end"))
        y0 = py + ph + 38
        for k, (a, b_) in enumerate(stages):
            y = y0 + k * 42
            body.append(f'<rect class="box" style="animation-delay:{k * 0.9:.2f}s" x="{L}" y="{y}" width="{W - 2 * L}" height="34" rx="6"/>')
            body.append(t(L + 14, y + 22, a, 15.5, b=True))
            body.append(t(W - L - 14, y + 22, b_, 13, i=True, fill=MUTED, anchor="end"))
        my = y0 + 5 * 42 + 44
        body.append(f'<path d="M{L} {my - 34} H{W - L}" stroke="{LINE}"/>')
    else:
        body.append(t(W - 40, py + ph + 18, "eight fields, each checked against its source text", 12.5, i=True, fill=MUTED, anchor="end"))
        body.append(f'<path d="M40 228 H840" stroke="{LINE}" stroke-width="2"/>')
        body.append(
            '<clipPath id="track"><rect x="40" y="224" width="800" height="8"/></clipPath>'
            '<g clip-path="url(#track)"><rect class="runner motion" x="-40" y="227" width="80" height="2" fill="url(#pulse)"/></g>'
        )
        for k, (a, b_) in enumerate(stages):
            x = 40 + k * 163
            body.append(f'<rect class="box" style="animation-delay:{k * 0.89:.2f}s" x="{x}" y="198" width="148" height="60" rx="6"/>')
            body.append(t(x + 14, 224, a, 15.5, b=True))
            body.append(t(x + 14, 243, b_, 12.5, i=True, fill=MUTED))
        my = 315
        body.append(f'<path d="M40 280 H840" stroke="{LINE}"/>')
    body += metrics(
        [("91 / 91", "synthetic invoices correct"), ("439", "tests in CI, 95% coverage"), ("12 / 12", "planted errors caught"), ("~$0.0015", "per invoice, paid tier")],
        W, my, narrow,
    )
    css = f"""
{chr(10).join(css_rows)}
.scan {{ animation: scan {cycle}s linear infinite; }}
@keyframes scan {{ 0%, 5% {{ transform: translateY(0); opacity: 0; }} 6% {{ opacity: .9; }} 45% {{ transform: translateY({n(move + 3)}px); opacity: .9; }} 46%, 100% {{ transform: translateY({n(move + 3)}px); opacity: 0; }} }}
.box {{ fill: {PANEL}; stroke: {LINE}; stroke-width: 1.2; animation: box 6s linear infinite backwards; }}
@keyframes box {{ 0% {{ stroke: {LINE}; }} 3%, 18% {{ stroke: {ACC}; }} 34%, 100% {{ stroke: {LINE}; }} }}
.runner {{ animation: go 6s linear infinite; }}
@keyframes go {{ 0% {{ transform: translateX(0); opacity: 1; }} 80% {{ transform: translateX(880px); opacity: 1; }} 81%, 100% {{ transform: translateX(880px); opacity: 0; }} }}
"""
    desc = (
        "Reads invoices from PDFs, scans, phone photos, Excel and CSV. A scan line passes over an invoice and eight fields "
        "turn green. Pipeline: ingest, OCR, extract, validate, review and search. All fields correct on 91 of 91 synthetic "
        "invoices, 439 tests in CI with 95% coverage, 12 of 12 planted errors caught, about 0.0015 US dollars per invoice."
    )
    return doc(W, H, "DocIntel, an AI document intelligence system", desc, css, "\n".join(body))


def bahasabot(narrow=False):
    W, H = (440, 712) if narrow else (880, 362)
    L = 24 if narrow else 40
    body = []
    if narrow:
        body.append(t(L, 46, "Final-year project", 15, fill=MUTED))
        body.append(t(L, 64, "Silver Award, PIXEL 2026", 15, fill=MUTED))
        body.append(chip(0, 80, "Live demo", dot=True, left=L))
        body.append(t(L - 1, 154, "BahasaBot", 40, b=True))
        body.append(t(L, 184, "A Malay tutor for international", 17.5, fill=FG))
        body.append(t(L, 206, "students at Malaysian public", 17.5, fill=FG))
        body.append(t(L, 228, "universities.", 17.5, fill=FG))
        px, py, pw, ph, pitch, size = L, 250, 392, 104, 9.6, 7
    else:
        body.append(t(L, 50, "Final-year project · Silver Award, PIXEL 2026", 15, fill=MUTED))
        body.append(chip(W - 40, 31, "Live demo", dot=True))
        body.append(t(L - 1, 102, "BahasaBot", 40, b=True))
        body.append(t(L, 131, "A Malay tutor for international students", 17.5, fill=FG))
        body.append(t(L, 154, "at Malaysian public universities.", 17.5, i=True, fill=MUTED))
        px, py, pw, ph, pitch, size = 540, 72, 300, 92, 6.9, 5

    # The race: 39 squares are 78 seconds, one square is the cached repeat.
    body.append(f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" fill="{PANEL}" stroke="{LINE}"/>')
    ix = px + (pw - (39 * pitch - (pitch - size))) / 2
    r1, r2 = py + ph * 0.24, py + ph * 0.68
    body.append(t(ix, r1, "a new course", 13, i=True, fill=MUTED))
    body.append(t(px + pw - (ix - px), r1, "78 s", 13, b=True, anchor="end"))
    body.append(t(ix, r2, "the same topic again", 13, i=True, fill=MUTED))
    body.append(t(px + pw - (ix - px), r2, "280 ms", 13, b=True, fill=OK, anchor="end"))
    cycle, t0 = 10.0, 0.6
    frames = []
    for k in range(39):
        p = (t0 + k * 0.1) / cycle * 100
        frames.append(
            f".c{k} {{ animation: c{k} {cycle}s linear infinite; }}\n"
            f"@keyframes c{k} {{ 0%, {p:.1f}% {{ fill: {TEXTCELL}; }} {p + 0.8:.1f}% {{ fill: {HI}; }} {p + 3:.1f}%, 86% {{ fill: {G3}; }} 92%, 100% {{ fill: {TEXTCELL}; }} }}"
        )
        body.append(cell(ix + k * pitch, r1 + 8, size, fill=G3, cls=f"c{k}", rx=size * 0.22))
        if k:
            body.append(cell(ix + k * pitch, r2 + 8, size, fill=EMPTY, rx=size * 0.22))
    p = (t0 + 0.02) / cycle * 100
    frames.append(
        f".once {{ animation: once {cycle}s linear infinite; }}\n"
        f"@keyframes once {{ 0%, {p:.1f}% {{ fill: {TEXTCELL}; }} {p + 0.8:.1f}% {{ fill: {HI}; }} {p + 3:.1f}%, 86% {{ fill: {G4}; }} 92%, 100% {{ fill: {TEXTCELL}; }} }}"
    )
    body.append(cell(ix, r2 + 8, size, fill=G4, cls="once", rx=size * 0.22))

    feats = [("RAG chatbot", "LangChain · pgvector · SSE"), ("Course generator", "concurrent Gemini calls, cached"), ("Adaptive quiz", "BPS-1 to BPS-4, last 3 attempts")]
    items = [("78 s → 280 ms", "repeat course generation"), ("~$0.11", "est. cost per user a month"), ("4.3 / 5", "in-app rating, 30 users"), ("46 / 46", "functional tests passed")]
    if narrow:
        body.append(t(W - L, py + ph + 20, "played 20 times faster than it happened", 12.5, i=True, fill=MUTED, anchor="end"))
        y0 = py + ph + 38
        for k, (a, b_) in enumerate(feats):
            y = y0 + k * 58
            body.append(f'<rect x="{L}" y="{y}" width="{W - 2 * L}" height="50" rx="6" fill="{PANEL}" stroke="{LINE}" stroke-width="1.2"/>')
            body.append(t(L + 14, y + 21, a, 15.5, b=True))
            body.append(t(L + 14, y + 39, b_, 12.5, i=True, fill=MUTED))
        dots = (W - L - 36, y0 + 16)
        my = y0 + 3 * 58 + 40
        body.append(f'<path d="M{L} {my - 34} H{W - L}" stroke="{LINE}"/>')
        big, cap = items[0]
        body.append(t(L, my, big, 26, b=True, fill=OK))
        body.append(t(L, my + 19, cap, 12.5, fill=MUTED))
        for k, (big, cap) in enumerate(items[1:]):
            x = L + (k % 3) * 134
            body.append(t(x, my + 62, big, 24, b=True))
            body.append(t(x, my + 80, cap.replace("est. cost per user a month", "per user a month").replace("in-app rating, 30 users", "rating, 30 users").replace("functional tests passed", "tests passed"), 12.5, fill=MUTED))
    else:
        body.append(t(W - 40, py + ph + 18, "played 20 times faster than it happened", 12.5, i=True, fill=MUTED, anchor="end"))
        for k, (a, b_) in enumerate(feats):
            x = 40 + k * 272
            body.append(f'<rect x="{x}" y="198" width="256" height="60" rx="6" fill="{PANEL}" stroke="{LINE}" stroke-width="1.2"/>')
            body.append(t(x + 14, 224, a, 15.5, b=True))
            body.append(t(x + 14, 243, b_, 12.5, i=True, fill=MUTED))
        dots = (262, 219)
        body.append(f'<path d="M40 280 H840" stroke="{LINE}"/>')
        xs = [40, 285, 480, 670]
        for k, (big, cap) in enumerate(items):
            body.append(t(xs[k], 315, big, 28, b=True, fill=OK if k == 0 else FG))
            body.append(t(xs[k], 334, cap, 12.5, fill=MUTED))
    for k in range(3):
        body.append(f'<circle class="dot" style="animation-delay:{k * 0.2:.1f}s" cx="{dots[0] + k * 9}" cy="{dots[1]}" r="2.6"/>')
    css = f"""
{chr(10).join(frames)}
.dot {{ fill: {ACC}; animation: dot 1.4s ease-in-out infinite; }}
@keyframes dot {{ 0%, 60%, 100% {{ opacity: .25; }} 30% {{ opacity: 1; }} }}
"""
    desc = (
        "Final-year project, Silver Award at PIXEL 2026. A RAG chatbot, a course generator and an adaptive quiz. Two rows of "
        "squares race: a new course takes 78 seconds, the same topic again takes 280 milliseconds. Estimated cost about 0.11 "
        "US dollars per user per month. In-app rating 4.3 out of 5 from 30 users. 46 of 46 functional tests passed."
    )
    return doc(W, H, "BahasaBot, a Malay language learning platform", desc, css, "\n".join(body))


# ---------------------------------------------------------------- stack ----

BUILDS = ["DocIntel", "BahasaBot", "Vindeshi Express", "ChargeWatch", "Evently", "My Bibi", "Grab demo", "NotchClip", "Virtual Zara"]
DI, BB, VE, CW, EV, MB, GR, NC, VZ = range(9)
# Read off each project's dependency files. Virtual Zara comes from the internship letter.
STACK_A = [
    ("Languages", None),
    ("Python", [DI, BB, MB]),
    ("TypeScript", [DI, BB, VE, EV, MB]),
    ("JavaScript", [GR, VZ]),
    ("Kotlin", [CW, NC]),
    ("AI and automation", None),
    ("Gemini API", [DI, BB]),
    ("LangChain", [BB]),
    ("pgvector", [DI, BB]),
    ("Tesseract · OpenCV", [DI]),
    ("Ollama", [MB]),
    ("whisper.cpp · ML Kit", [NC]),
    ("n8n", [VZ]),
    ("OpenAI API", [VZ]),
    ("Frontend and mobile", None),
    ("Next.js · React", [DI, BB, VE, EV, MB]),
    ("Tailwind CSS", [DI, BB, VE, EV, MB]),
    ("Android SDK", [CW, NC]),
    ("Jetpack Compose", [NC]),
]
STACK_B = [
    ("Backend and data", None),
    ("FastAPI", [DI, BB, MB]),
    ("PostgreSQL", [DI, BB, VE, EV]),
    ("SQLAlchemy", [DI, BB, MB]),
    ("Supabase", [DI]),
    ("Prisma", [VE, EV]),
    ("Redis", [BB]),
    ("SQLite", [MB]),
    ("Node.js · Express", [GR]),
    ("WebSocket", [GR]),
    ("Testing and delivery", None),
    ("pytest", [DI]),
    ("Vitest · Playwright", [VE]),
    ("GitHub Actions", [DI, VE, CW]),
    ("Docker", [DI, BB, MB]),
    ("Vercel", [DI, BB, VE, EV]),
    ("Render", [DI, BB, GR]),
    ("Sentry", [BB]),
]


def stack(narrow=False):
    if narrow:
        W, pitch, size, top = 440, 23, 16, 176
        blocks = [(186, 198, STACK_A + STACK_B)]
        rows_max = len(STACK_A) + len(STACK_B)
    else:
        W, pitch, size, top = 880, 19, 13, 170
        blocks = [(200, 212, STACK_A), (618, 630, STACK_B)]
        rows_max = max(len(STACK_A), len(STACK_B))
    H = top + rows_max * pitch + (74 if narrow else 54)
    L = 24 if narrow else 40
    body = [t(L, 46 if narrow else 50, "Tools by build", 15, fill=MUTED)]
    if not narrow:
        body.append(t(W - 40, 50, "a lit square means the tool is in that build", 14, i=True, fill=MUTED, anchor="end"))
    for lab_x, x0, rows in blocks:
        for j, name in enumerate(BUILDS):
            cx = x0 + j * pitch + size / 2
            body.append(
                f'<g transform="translate({n(cx - 2)} {top - 12}) rotate({-66 if narrow else -52})">'
                + t(0, 0, name, 13 if not narrow else 14, i=True, fill=MUTED, cls="hd", extra=f'style="animation-delay:{j * 2}s"')
                + "</g>"
            )
        for r, (name, used) in enumerate(rows):
            y = top + r * pitch
            if used is None:
                body.append(t(lab_x, y + size - 2.5, name, 12.5, b=True, fill=MUTED, anchor="end"))
                continue
            body.append(t(lab_x, y + size - 1.5, name, 14 if not narrow else 15, fill=FG, anchor="end"))
            for j in range(len(BUILDS)):
                if j in used:
                    d = 0.3 + j * 0.16 + r * 0.02
                    body.append(cell(x0 + j * pitch, y, size, cls="on", style=f"animation-delay:{d:.2f}s,{j * 2 + 3}s"))
                else:
                    body.append(cell(x0 + j * pitch, y, size, fill=EMPTY))
            body.append(t(x0 + len(BUILDS) * pitch + 3, y + size - 1.5, str(len(used)), 12.5, fill=MUTED))
    fy = top + rows_max * pitch + 26
    if narrow:
        body.append(t(L, fy, "Read off each project's dependency files.", 13, i=True, fill=MUTED))
        body.append(t(L, fy + 18, "Virtual Zara comes from my internship letter.", 13, i=True, fill=MUTED))
    else:
        body.append(t(L, fy, "Read off each project's dependency files. The Virtual Zara column comes from my internship letter.", 13.5, i=True, fill=MUTED))
    css = f"""
.on {{ fill: {G3}; transform-box: fill-box; transform-origin: center; animation: pop .45s cubic-bezier(.2,1.5,.4,1) backwards, col 18s linear infinite; }}
@keyframes pop {{ 0% {{ opacity: 0; transform: scale(.2); }} 60% {{ opacity: 1; transform: scale(1.15); }} 100% {{ opacity: 1; transform: scale(1); }} }}
@keyframes col {{ 0%, 11%, 100% {{ fill: {G3}; }} 1.5%, 9% {{ fill: {G4}; }} }}
.hd {{ animation: hd 18s linear infinite; }}
@keyframes hd {{ 0%, 11%, 100% {{ fill: {MUTED}; }} 1.5%, 9% {{ fill: {ACC}; }} }}
"""
    used_by = {}
    for name, used in STACK_A + STACK_B:
        if used:
            for j in used:
                used_by.setdefault(BUILDS[j], []).append(name)
    desc = "A grid of tools against builds. " + " ".join(f"{b}: {', '.join(v)}." for b, v in used_by.items())
    return doc(W, H, "Tools by build", desc, css, "\n".join(body))


# --------------------------------------------------------------- footer ----


def footer(narrow=False):
    W, H = (440, 246) if narrow else (880, 150)
    L = 24 if narrow else 40
    cols, pitch, size = (29, 13, 10) if narrow else (29, 11, 8.5)
    gx = (W - (cols * pitch - (pitch - size))) / 2 if narrow else W - 40 - (cols * pitch - (pitch - size))
    gy = 136 if narrow else 37
    body = [
        t(L - 1, 62 if narrow else 66, "Say hello.", 36, b=True),
        t(L, 92 if narrow else 97, "nurmohammadsowan119@gmail.com", 17.5, fill=ACC),
        t(L, 114 if narrow else 121, "Dhaka, UTC+6. Open to relocation and remote work.", 14, i=True, fill=MUTED),
        f'<rect x="{n(gx)}" y="{n(gy)}" width="{n(cols * pitch)}" height="{n(7 * pitch)}" fill="url(#grid)"/>',
    ]
    for li, ch in enumerate("SOWAN"):
        for r, row in enumerate(GLYPH[ch]):
            for c, bit in enumerate(row):
                if bit == "#":
                    col = li * 6 + c
                    body.append(cell(gx + col * pitch, gy + r * pitch, size, cls="n", style=f"animation-delay:{(col + r) * 0.07:.2f}s"))
    css = f"""
.n {{ fill: {MUTED}; animation: wave 6s linear infinite; }}
@keyframes wave {{ 0%, 14%, 100% {{ fill: {MUTED}; }} 6% {{ fill: {FG}; }} }}
"""
    defs = f'<pattern id="grid" x="{n(gx)}" y="{n(gy)}" width="{pitch}" height="{pitch}" patternUnits="userSpaceOnUse"><rect width="{size}" height="{size}" rx="{n(size * 0.24)}" fill="{EMPTY}"/></pattern>'
    return doc(W, H, "Say hello", "Email nurmohammadsowan119@gmail.com. Dhaka, UTC+6. Open to relocation and remote work.", css, "\n".join(body), defs)


def button(label, primary=False):
    H = 32
    fill, stroke, ink = (BTN, BTN, "#ffffff") if primary else (BTN2, LINE, FG)
    _, w = T(0, 0, label, 14, b=True, raw=True)
    W = round(w + 32)
    body = f'<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="6" fill="{fill}" stroke="{stroke}"/>' + t(16, 21, label, 14, b=True, fill=ink, raw=True)
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{esc(label)}">'
        f"<style>@FONTS@</style>{body}</svg>\n"
    )
    return svg.replace("@FONTS@", font_css(svg))


# ----------------------------------------------------------------- main ----


def main():
    OUT.mkdir(exist_ok=True)
    files = {}
    for theme in THEMES:
        use_theme(theme)
        for name, fn in (("hero", hero), ("method", method), ("docintel", docintel), ("bahasabot", bahasabot), ("stack", stack), ("footer", footer)):
            files[f"{name}-{theme}.svg"] = fn(False)
            files[f"{name}-{theme}-narrow.svg"] = fn(True)
        for key, label, primary in (("email", "Email", True), ("linkedin", "LinkedIn", False), ("portfolio", "Portfolio", False), ("pexels", "Pexels", False)):
            files[f"btn-{key}-{theme}.svg"] = button(label, primary)
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
