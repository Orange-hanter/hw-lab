#!/usr/bin/env -S uv run -q
# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow", "potracer", "shapely", "fonttools", "brotli"]
# ///
"""Builds the LianTech identity from tools/brand/brand.py.

  build.py all                         logos, patterns, pictures, KiCad footprints and title block
  build.py card BOARD [--image X.png]  projects/BOARD/docs/card.jpg: the board (or a transparent picture) on linen
  build.py book                        build/brand-book/: the guidelines as a web page
  build.py illustrate                  retrace the illustrations from source.jpg

Needs uv and rsvg-convert (librsvg); `card` without --image needs kicad-cli.
"""
import argparse
import io
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import numpy as np
from brand import (
    AZURE,
    AZURE_L,
    BRAND,
    DARK,
    FIBRE,
    HAN,
    INDIGO,
    LETTERS,
    LIGHT,
    LINEN,
    LOGO_BOX,
    MARK,
    MARK_BOX,
    PAPER,
    ROOT,
    VERMILION,
    VERMILION_L,
    check_logo,
    logo,
    mark,
    poly_path,
    svg,
    text,
    trace,
)
from fontTools import subset
from PIL import Image, ImageDraw

ILL = BRAND / "illustrations"
# where every drawing sits in the original picture (left, top)
AT = {"sheaf": (343, 43), "flowers": (536, 176), "buds": (773, 68), "flax": (910, 38), "knot": (1141, 338), "seeds": (1228, 18)}


# ---------------------------------------------------------------- pieces

def tint(s, theme):
    for a, b in ((INDIGO, theme["ink"]), (VERMILION, theme["red"]), (AZURE, theme["blue"])):
        s = s.replace(a, f"@{b[1:]}")
    return s.replace("@", "#")


def drawing(name, x, y, scale, theme=LIGHT):
    body = re.search(r"<svg[^>]*>(.*)</svg>", (ILL / f"{name}.svg").read_text(), re.S)[1]
    return f'<g transform="translate({x:.1f} {y:.1f}) scale({scale})">{tint(body, theme)}</g>'


def size(name):
    return tuple(map(float, re.search(r'viewBox="0 0 (\S+) (\S+)"', (ILL / f"{name}.svg").read_text()).groups()))


def bouquet(names, right, bottom, scale, theme=LIGHT):
    """The original composition, standing on the lower edge of the picture."""
    x1 = max(AT[n][0] + size(n)[0] for n in names)
    out = []
    for n in names:
        drop, left = (82, 60) if n == "sheaf" else (0, 0)    # the sheaf stands on the same ground as the flowers
        out.append(drawing(n, right - (x1 - AT[n][0] + left) * scale, bottom - (709 - AT[n][1] - drop) * scale, scale, theme))
    return "".join(out)


def paper(w, h, theme=LIGHT):
    """Linen: soft grain and a few fibres. On indigo only the grain is left."""
    rng, dark = np.random.default_rng(7), theme is DARK
    a = np.zeros((h, w))
    for s, k in ((1, 1.6), (3, 2.2), (24, 1.6), (120, 2.0)):
        n = Image.fromarray(rng.normal(0, 1, (h // s + 2, w // s + 2)).astype("float32")).resize((w, h), Image.BICUBIC)
        a += np.asarray(n) * k * (0.5 if dark else 1)
    base = np.array([int(theme["bg"][i:i + 2], 16) for i in (1, 3, 5)], float)
    im = Image.fromarray(np.clip(base + a[..., None] * np.array([1, 1.02, 1.15]), 0, 255).astype("uint8"))
    if not dark:
        d = ImageDraw.Draw(im, "RGBA")
        for _ in range(w * h // 45000):
            x, y, an, ln = rng.integers(0, w), rng.integers(0, h), rng.uniform(0, 6.3), rng.uniform(4, 12)
            d.line([x, y, x + ln * np.cos(an), y + ln * np.sin(an)], fill=(150, 120, 70, int(rng.uniform(25, 70))), width=1)
    return im.convert("RGBA")


def raster(body, w, h, scale=1):
    p = subprocess.run(["rsvg-convert", "--unlimited", "-z", str(scale)], input=svg(w, h, body).encode(), capture_output=True, check=True)
    return Image.open(io.BytesIO(p.stdout)).convert("RGBA")


def picture(name, w, h, body, theme=LIGHT, quality=88):
    im = paper(w, h, theme)
    im.alpha_composite(raster(body, w, h))
    im.convert("RGB").save(BRAND / name, quality=quality, optimize=True, progressive=True)


def corner(theme=LIGHT):
    ink, red, blue = theme["ink"], theme["red"], theme["blue"]
    return (trace([(0, 28), (84, 28), (114, 58)], ink, end=red) + trace([(0, 42), (78, 42), (102, 66)], ink, end=blue)
            + trace([(0, 56), (66, 56)], ink, end=red))


# ---------------------------------------------------------------- outputs

def logos():
    d = BRAND / "logo"
    d.mkdir(exist_ok=True)
    x0, y0, x1, y1 = LOGO_BOX
    w, h = x1 - x0, y1 - y0
    at = dict(x=0, y=35 - y0)
    mono = {"ink": "#000000", "red": "#000000"}
    for name, theme in (("lian", LIGHT), ("lian-on-indigo", DARK), ("lian-mono", mono), ("lian-mono-white", {"ink": "#FFFFFF", "red": "#FFFFFF"})):
        (d / f"{name}.svg").write_text(svg(w, h, logo(**at, theme=theme), label="LIAN 连"))
    for name, color in (("mark", INDIGO), ("mark-on-indigo", LINEN), ("mark-mono", "#000000")):
        (d / f"{name}.svg").write_text(svg(109, 109, mark(color=color), label="LIAN"))
    (d / "mark-small.svg").write_text(svg(109, 109, mark(small=True), label="LIAN"))
    # wordmark + project name, split by the pad-to-pad trace
    for name, theme in (("lockup-hw-lab", LIGHT), ("lockup-hw-lab-on-indigo", DARK)):
        b = logo(**at, theme=theme) + trace([(402, 28), (402, 112)], theme["ink"], 2.6, start=theme["red"], end=theme["blue"])
        (d / f"{name}.svg").write_text(svg(622 + 48, h, b + text("hw-lab", 430, 35 - y0 + 95, 84, theme["ink"], 400), label="LIAN 连 hw-lab"))
    (d / "favicon.svg").write_text(svg(64, 64, f'<rect width="64" height="64" rx="12" fill="{INDIGO}"/>' + mark(10, 10, 44, LINEN, small=True)))
    for name, bg, theme in (("avatar", LINEN, LIGHT), ("avatar-indigo", INDIGO, DARK)):
        b = f'<rect width="512" height="512" fill="{bg}"/>' + mark(116, 116, 280, theme["ink"])
        raster(b, 512, 512).convert("RGB").save(d / f"{name}.png", optimize=True)


def trace_tile(theme=LIGHT, bg=True):
    """Seamless 480 x 240 tile: bundles of three leave through the right edge where they came in."""
    ink, red, blue = theme["ink"], theme["red"], theme["blue"]
    o = [f'<rect width="480" height="240" fill="{theme["bg"]}"/>'] if bg else []
    for i in range(3):
        y = 36 + 12 * i
        o.append(trace([(0, y), (120 - 5 * i, y), (180 - 5 * i, y + 60), (300 + 5 * i, y + 60), (360 + 5 * i, y), (480, y)], ink))
    o += [trace([(0, 156 + 12 * i), (60 + 18 * i, 156 + 12 * i)], ink, end=c) for i, c in enumerate((red, blue, red))]
    o += [trace([(480, 156 + 12 * i), (300 + 18 * i, 156 + 12 * i), (264 + 18 * i, 192 + 12 * i), (216 - 18 * i, 192 + 12 * i)], ink, end=c)
          for i, c in enumerate((blue, red, blue))]
    o += [trace([(204 + 24 * i, 24), (204 + 24 * i, 56)], ink, start=c, end=c) for i, c in enumerate((red, blue, red))]
    return "".join(o)


def weave_tile(theme=LIGHT, bg=True):
    """Seamless 120 x 120 basket weave made of the logo's three stripes."""
    o = [f'<rect width="120" height="120" fill="{theme["bg"]}"/>'] if bg else []
    for cx, cy, flat in ((0, 0, 1), (60, 60, 1), (60, 0, 0), (0, 60, 0)):
        for i in range(3):
            a = 9 + 17 * i
            o.append(f'<rect x="{cx if flat else cx + a}" y="{cy + a if flat else cy}" width="{60 if flat else 8}" height="{8 if flat else 60}" fill="{theme["ink"]}"/>')
    return "".join(o)


def patterns():
    d = BRAND / "patterns"
    d.mkdir(exist_ok=True)
    for suffix, theme in (("", LIGHT), ("-on-indigo", DARK)):
        (d / f"trace{suffix}.svg").write_text(svg(480, 240, trace_tile(theme)))
        (d / f"weave{suffix}.svg").write_text(svg(120, 120, weave_tile(theme)))


def pictures():
    every = ["sheaf", "flowers", "buds", "flax", "knot", "seeds"]
    for suffix, th in (("", LIGHT), ("-dark", DARK)):
        ink = th["ink"]
        picture(f"banner{suffix}.jpg", 1600, 520, bouquet(every, 1545, 526, .74, th) + logo(80, 118, 106, th)
                + text("hw-lab", 78, 340, 66, ink, 500) + text("Открытая электроника", 82, 394, 28, ink, 400) + text("и робототехника", 82, 431, 28, ink, 400), th)
    picture("social-preview.jpg", 1280, 640, bouquet(every[1:], 1240, 648, .86) + logo(64, 152, 95) + text("hw-lab", 62, 372, 62)
            + text("Открытая электроника", 66, 426, 27, weight=400) + text("и робототехника", 66, 462, 27, weight=400))
    run = "".join(trace([(324, 50 + 16 * i), (560 - 8 * i, 50 + 16 * i), (580 - 8 * i, 70 + 16 * i), (1186 - 50 * i, 70 + 16 * i)], INDIGO, start=a, end=b)
                  for i, (a, b) in enumerate(((VERMILION, AZURE), (AZURE, VERMILION), (VERMILION, AZURE))))
    picture("strip.jpg", 1600, 132, logo(48, 42, 57) + run + text("hw-lab", 700, 50, 26) + drawing("flax", 1240, 8, .4) + drawing("buds", 1372, 10, .24)
            + drawing("knot", 1436, 6, .33) + drawing("seeds", 1522, 28, .33))
    row, x = [], 60
    for n, k in (("sheaf", .35), ("flowers", .37), ("buds", .42)):
        row.append(drawing(n, x, 14 if n == "buds" else 224 - size(n)[1] * k, k))
        x += size(n)[0] * k + 28
    x = 1540
    for n, k, y in (("seeds", .7, 34), ("knot", .55, 10), ("flax", .31, None)):
        x -= size(n)[0] * k
        row.append(drawing(n, x, 224 - size(n)[1] * k if y is None else y, k))
        x -= 36
    picture("footer.jpg", 1600, 220, "".join(row) + logo(640, 66, 74) + text("LianTech", 800, 194, 21, weight=400, anchor="middle"))


def footprints():
    """Silkscreen logos. The smallest ones keep stripes and gaps at 0.15 mm, see check_logo."""
    lib = ROOT / "lib" / "hw-lab.pretty"
    for kind, polys, box, widths in (("Logo_LIAN", LETTERS + MARK + HAN, LOGO_BOX, (18, 25, 35)), ("Mark_LIAN", MARK, MARK_BOX, (5, 8, 12))):
        for w in widths:
            k = w / (box[2] - box[0])
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            hx, hy = (box[2] - box[0]) / 2 * k + .25, (box[3] - box[1]) / 2 * k + .25
            name = f"{kind}_{w}mm_SilkScreen"

            def uid(s):
                return uuid.uuid5(uuid.NAMESPACE_URL, f"hw-lab/{name}/{s}")

            def prop(key, val, layer, y):
                return (f'\t(property "{key}" "{val}"\n\t\t(at 0 {y:.2f} 0)\n\t\t(layer "{layer}")\n\t\t(hide yes)\n\t\t(uuid "{uid(key)}")\n'
                        "\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n")
            s = (f'(footprint "{name}"\n\t(version 20260206)\n\t(generator "hw-lab-brand")\n\t(layer "F.Cu")\n'
                 f'\t(descr "LianTech logo, silkscreen, {w} mm wide; generated by tools/brand/build.py")\n\t(tags "logo LIAN LianTech")\n'
                 + prop("Reference", "REF**", "F.SilkS", -hy - 1) + prop("Value", name, "F.Fab", hy + 1)
                 + "\t(attr board_only exclude_from_pos_files exclude_from_bom)\n")
            for i, p in enumerate(polys):
                pts = " ".join(f"(xy {(x - cx) * k:.4f} {(y - cy) * k:.4f})" for x, y in p)
                s += f'\t(fp_poly\n\t\t(pts {pts})\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type solid)\n\t\t)\n\t\t(fill yes)\n\t\t(layer "F.SilkS")\n\t\t(uuid "{uid(i)}")\n\t)\n'
            s += (f'\t(fp_rect\n\t\t(start {-hx:.2f} {-hy:.2f})\n\t\t(end {hx:.2f} {hy:.2f})\n\t\t(stroke\n\t\t\t(width 0.05)\n\t\t\t(type solid)\n\t\t)\n'
                  f'\t\t(fill no)\n\t\t(layer "F.CrtYd")\n\t\t(uuid "{uid("crtyd")}")\n\t)\n)\n')
            (lib / f"{name}.kicad_mod").write_text(s)


def sheet():
    """KiCad drawing sheet. Offsets are counted from the lower right corner of the frame; 108 x 30 mm, no bigger than the stock block."""
    o = ["(kicad_wks\n\t(version 20231118)\n\t(generator \"hw-lab-brand\")\n\t(setup (textsize 1.5 1.5) (linewidth 0.15) (textlinewidth 0.15)"
         " (left_margin 10) (right_margin 10) (top_margin 10) (bottom_margin 10))"]

    def line(x0, y0, x1, y1, w=.15):
        o.append(f'\t(line (name "") (start {x0} {y0}) (end {x1} {y1}) (linewidth {w}))')

    def put(s, x, y, size=1.5, extra=""):
        o.append(f'\t(tbtext "{s}" (name "") (pos {x} {y}) (font (size {size} {size}){extra}) (justify left))')
    o.append('\t(rect (name "") (start 0 0 ltcorner) (end 0 0) (linewidth 0.3))')
    for axis, a, b in (("x", "50 0", "50 2"), ("y", "0 50", "2 50")):          # ticks every 50 mm along the top and the left
        o.append(f'\t(line (name "") (start {a} ltcorner) (end {b} ltcorner) (linewidth 0.15) (repeat 30) (incr{axis} 50))')
    line(0, 30, 108, 30, .3)
    line(108, 0, 108, 30, .3)
    line(66, 0, 66, 30)
    line(0, 16, 66, 16)
    line(0, 8, 66, 8)
    for x in (18, 42):
        line(x, 8, x, 16)
    put("${TITLE}", 64.5, 24.8, 2.4, " bold")
    put("${FILENAME}", 64.5, 18.8, 1.3)
    for label, val, x in (("Date", "${ISSUE_DATE}", 64.5), ("Rev", "${REV}", 40.5), ("Sheet", "${#} / ${##}", 16.5)):
        put(label, x, 14.2, 1)
        put(val, x, 10.6, 1.8)
    put("Open hardware, CERN-OHL-P-2.0", 64.5, 5.4, 1.2)
    put("github.com/Orange-hanter/hw-lab", 64.5, 2.6, 1.2)
    k = 34 / (LOGO_BOX[2] - LOGO_BOX[0])
    for p in LETTERS + MARK + HAN:
        pts = " ".join(f"(xy {(x - LOGO_BOX[0]) * k:.3f} {(y - LOGO_BOX[1]) * k:.3f})" for x, y in [*p, p[0]])
        o.append(f'\t(polygon (name "") (pos 104 23.5) (linewidth 0.01) (pts {pts}))')
    put("${COMPANY}", 104, 5.4, 1.5)
    put("${KICAD_VERSION}", 104, 2.6, 1)
    (ROOT / "templates" / "board" / "lian.kicad_wks").write_text("\n".join(o) + "\n)\n")


def card(board, image=None):
    out = ROOT / "projects" / board / "docs" / "card.jpg"
    with tempfile.TemporaryDirectory() as tmp:
        if image is None:
            sys.path.insert(0, str(ROOT / "tools"))
            from hw import kicad_cli
            image = Path(tmp) / "board.png"
            subprocess.run([kicad_cli(), "pcb", "render", "--background", "transparent", "--quality", "high", "--perspective", "--rotate", "325,0,25",
                            "-w", "2000", "-h", "1500", "--zoom", "0.6", "-o", str(image), str(ROOT / "projects" / board / f"{board}.kicad_pcb")],
                           check=True, capture_output=True)
        s = Image.open(image).convert("RGBA")
    s = s.crop(s.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox())
    w, h = 900, 600
    k = min(w * .92 / s.width, h * .92 / s.height)
    s = s.resize((int(s.width * k), int(s.height * k)), Image.LANCZOS)
    im = paper(w, h)
    im.alpha_composite(raster(corner() + f'<g transform="rotate(180 450 300)">{corner()}</g>', w, h))
    im.alpha_composite(s, ((w - s.width) // 2, (h - s.height) // 2))
    im.convert("RGB").save(out, quality=86, optimize=True, progressive=True)
    print(out.relative_to(ROOT))


def contrast(a, b):
    def lum(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
        return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def construction():
    """The logo with its clear space and proportions."""
    x0, y0, x1, y1 = LOGO_BOX
    f = 47.5                                                 # half of the cap height
    w, h = x1 - x0, y1 - y0
    thin = f'stroke="{AZURE}" stroke-width=".7" fill="none"'
    b = logo(0, 35 - y0) + f'<rect x="{-f}" y="{-f}" width="{w + 2 * f}" height="{h + 2 * f}" {thin} stroke-dasharray="4 3"/><rect width="{w}" height="{h}" {thin}/>'
    top, base = 35 - y0, 130 - y0
    b += f'<path d="M{-f} {top}H{w}M{-f} {base}H{w + f}" {thin} stroke-opacity=".5"/>'
    b += f'<path d="M-24 {top}V{base}" {thin}/>' + text("H", -36, (top + base) / 2 + 4, 13, AZURE)
    b += f'<path d="M{w} {base + 20}H{w + f}" {thin}/>' + text("½ H", w + f / 2, base + 35, 12, AZURE, anchor="middle")
    return svg(w + 2 * f + 4, h + 2 * f + 4, b, box=(-f - 2, -f - 2, w + 2 * f + 4, h + 2 * f + 4))


def donts():
    x0, y0, x1, y1 = LOGO_BOX
    w, h, y = x1 - x0, y1 - y0, 35 - y0

    def cell(body, note, cls="on-linen", style=""):
        return f'<div><div class="tile {cls}"{style}>{svg(w, h, body, box=(-10, -22, w + 20, h + 44))}</div><p class="small cap">{note}</p></div>'
    plain = logo(0, y)
    return "".join((
        cell(f'<g transform="translate(0 32) scale(1 .5)">{plain}</g>', "Сжимать и растягивать"),
        cell(logo(0, y, theme={"ink": AZURE, "red": INDIGO}), "Менять цвета"),
        cell(logo(0, y, han=False) + f'<path fill="{VERMILION}" d="{poly_path(HAN, 1, -12.3, 45.5)}"/>', "Переставлять иероглиф"),
        cell(f'<g transform="rotate(-9 {w / 2} {h / 2})">{plain}</g>', "Наклонять"),
        cell(plain, "Ставить поверх узора", "", ' style="background:url(patterns/weave.svg) 0 0/60px"'),
        cell(plain, "Терять контраст с фоном", "", ' style="background:#6b6396"'),
    ))


def book():
    out = ROOT / "build" / "brand-book"
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(BRAND, out, ignore=shutil.ignore_patterns("*.ttf", "source.jpg", "README.md", "*.txt"))
    for name in ("Jost", "GolosText"):
        o = subset.Options(flavor="woff2", layout_features=["*"])
        f = subset.load_font(BRAND / "fonts" / f"{name}.ttf", o)
        sub = subset.Subsetter(o)
        sub.populate(unicodes=[*range(0x20, 0x250), *range(0x400, 0x460), *range(0x2010, 0x2040), 0x2116, 0x2212, 0x2192, 0xb0])
        sub.subset(f)
        subset.save_font(f, out / "fonts" / f"{name}.woff2", o)
    every = ["sheaf", "flowers", "buds", "flax", "knot", "seeds"]
    (out / "cover.svg").write_text(svg(1090, 715, bouquet(every, 1080, 722, 1, DARK)))
    shutil.copy(ROOT / "projects" / "pt100-4-20-mcu" / "docs" / "card.jpg", out)
    sch = ROOT / "projects" / "pt100-4-20-mcu" / "pt100-4-20-mcu.kicad_sch"
    sys.path.insert(0, str(ROOT / "tools"))
    from hw import kicad_cli
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([kicad_cli(), "sch", "export", "svg", "--no-background-color", "--drawing-sheet", str(ROOT / "templates" / "board" / "lian.kicad_wks"),
                        "-o", tmp, str(sch)], check=True, capture_output=True)
        page = next(Path(tmp).glob("*.svg"))
        subprocess.run(["rsvg-convert", "--unlimited", "-w", "5000", str(page), "-o", str(Path(tmp) / "p.png")], check=True)
        im = Image.open(Path(tmp) / "p.png").convert("RGBA")
    mm = im.width / 420                                      # A3
    im = im.crop((int((410 - 109) * mm), int((287 - 31) * mm), int(411 * mm), int(288 * mm)))
    ink = Image.new("RGBA", im.size, INDIGO)
    ink.putalpha(im.getchannel("A"))
    ink.save(out / "titleblock.png", optimize=True)

    colours = (("Лён", LINEN, INDIGO, "фон"), ("Индиго", INDIGO, LINEN, "текст, линии, тёмный фон"), ("Киноварь", VERMILION, "#FFFFFF", "иероглиф, площадки"),
               ("Лазурь", AZURE, "#FFFFFF", "дорожки, ссылки"), ("Бумага", PAPER, INDIGO, "вторая поверхность"), ("Волокно", FIBRE, INDIGO, "линейки таблиц"),
               ("Киноварь на индиго", VERMILION_L, INDIGO, "замена киновари на тёмном"), ("Лазурь на индиго", AZURE_L, INDIGO, "замена лазури на тёмном"))
    sw = "".join(f'<div class="sw" style="background:{c};color:{t}"><b>{n}</b><span>{c}<br>{", ".join(str(int(c[i:i + 2], 16)) for i in (1, 3, 5))}<br>{use}</span></div>'
                 for n, c, t, use in colours)
    pairs = (("Индиго на льне", INDIGO, LINEN), ("Лён на индиго", LINEN, INDIGO), ("Киноварь на льне", VERMILION, LINEN), ("Лазурь на льне", AZURE, LINEN),
             ("Светлая киноварь на индиго", VERMILION_L, INDIGO), ("Светлая лазурь на индиго", AZURE_L, INDIGO), ("Киноварь на индиго", VERMILION, INDIGO))

    def verdict(r):
        return "любой текст" if r >= 4.5 else "крупный текст и графика" if r >= 3 else "не использовать"
    rows = "".join(f"<tr><td>{n}</td><td>{contrast(a, b):.1f}</td><td>{verdict(contrast(a, b))}</td></tr>".replace(".", ",") for n, a, b in pairs)
    names = dict(sheaf="Сноп", flowers="Цветы", buds="Коробочки", flax="Стебель", knot="Жгут", seeds="Семена")
    ills = "".join(f'<div><img src="illustrations/{n}.svg" alt="" style="height:{int(size(n)[1] * .42)}px"><p class="small cap">{t}</p></div>' for n, t in names.items())
    sizes = "".join(f"<div>{svg(s, s, mark(0, 0, 109, small=s < 24), box=(0, 0, 109, 109))}</div>" for s in (64, 32, 24, 16))
    run = "".join(trace([(8, 10 + 16 * i), (330 - 7 * i, 10 + 16 * i), (390 - 7 * i, 70 + 16 * i), (760 + 7 * i, 70 + 16 * i), (820 + 7 * i, 10 + 16 * i),
                         (1192 - 40 * i, 10 + 16 * i)], LINEN, start=a, end=b) for i, (a, b) in enumerate(((VERMILION_L, AZURE_L), (AZURE_L, VERMILION_L), (VERMILION_L, AZURE_L))))
    html = (Path(__file__).parent / "book.html").read_text()
    for key, val in dict(CONSTRUCTION=construction(), SIZES=sizes, DONTS=donts(), SWATCHES=sw, CONTRAST=rows, THREAD=svg(1200, 112, run), HAN=svg(62, 63, f'<path fill="{VERMILION}" d="{poly_path(HAN, 1, -325, -11.5)}"/>', label="连"), ILLUSTRATIONS=ills).items():
        html = html.replace("{{" + key + "}}", val)
    (out / "index.html").write_text(html)
    print(out.relative_to(ROOT))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["all", "card", "book", "illustrate"])
    ap.add_argument("board", nargs="?")
    ap.add_argument("--image", type=Path)
    a = ap.parse_args()
    if a.what == "card":
        if not a.board:
            ap.error("card needs a board name")
        return card(a.board, a.image)
    if a.what == "book":
        return book()
    if a.what == "illustrate":
        import illustrate
        return illustrate.main()
    check_logo()
    for step in (logos, patterns, pictures, footprints, sheet):
        step()


if __name__ == "__main__":
    main()
