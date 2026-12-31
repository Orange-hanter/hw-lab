"""Vector illustrations from the original picture: assets/brand/illustrations/source.jpg -> *.svg

Ink is traced (potrace); pads and beads are redrawn as exact circles, so they match the triple trace of the identity.
Run once after the picture or the colours change: ./tools/brand/build.py illustrate
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import potrace
from brand import AZURE, BRAND, INDIGO, VERMILION, pad
from PIL import Image, ImageDraw, ImageFilter

DIR = BRAND / "illustrations"
K = 4                       # tracing scale
AREAS = {                   # outlines in source pixels
    "sheaf": [(345, 45), (670, 45), (670, 125), (606, 165), (572, 184), (556, 250), (528, 300), (540, 340), (530, 420), (560, 500),
              (575, 625), (430, 625), (430, 400), (345, 150)],
    "flowers": [(538, 300), (556, 250), (567, 215), (605, 190), (640, 178), (784, 178), (784, 250), (797, 350), (790, 415), (776, 425),
                (776, 500), (740, 712), (600, 712), (550, 480)],
    "buds": [(775, 70), (882, 70), (882, 330), (915, 345), (915, 432), (860, 432), (858, 535), (778, 535), (778, 428), (843, 405),
             (843, 370), (799, 330), (787, 240), (782, 150)],
    "flax": [(912, 40), (1120, 40), (1190, 200), (1190, 345), (1172, 360), (1170, 425), (1142, 430), (1142, 510), (1162, 522),
             (1162, 575), (1090, 712), (1000, 712), (912, 550)],
    "knot": [(1175, 340), (1325, 340), (1325, 705), (1170, 705), (1170, 560), (1165, 500), (1143, 470), (1143, 442), (1165, 442), (1174, 430)],
    "seeds": [(1230, 20), (1318, 20), (1318, 240), (1230, 240)],
}
PADS = {
    "flowers": {VERMILION: [(675, 276), (688, 424), (736, 430)],
                AZURE: [(661, 296), (687, 292), (565, 428), (583, 420), (601, 427), (643, 416), (565, 450), (566, 471), (760, 432), (767, 453), (768, 476)]},
    "flax": {VERMILION: [(1089, 178), (998, 204), (935, 276), (931, 300), (1050, 370), (1142, 366), (1159, 378), (1159, 407), (966, 503),
                         (936, 536), (1127, 526), (1148, 535), (1147, 562), (942, 511)],
             AZURE: [(1014, 190), (1062, 188), (1069, 362), (1124, 437)]},
}
CHIPS = {"flowers": [(605, 355), (731, 355)], "flax": [(1013, 117), (1112, 283)]}
BEADS = [(1296, 447), (1279, 467), (1293, 465), (1283, 484), (1262, 503), (1240, 555), (1231, 571), (1224, 589), (1190, 579), (1196, 597)]


def path(mask, turd):
    def f(p):
        return f"{p.x / K:.1f} {p.y / K:.1f}"
    out = []
    for c in potrace.Bitmap(~mask).trace(turdsize=turd, alphamax=1.0, opttolerance=0.5):
        out.append("M" + f(c.start_point))
        for g in c.segments:
            out.append(f"L{f(g.c)}L{f(g.end_point)}" if g.is_corner else f"C{f(g.c1)} {f(g.c2)} {f(g.end_point)}")
        out.append("Z")
    return "".join(out)


def grow(mask, n):
    f = ImageFilter.MaxFilter if n > 0 else ImageFilter.MinFilter
    return np.asarray(Image.fromarray(mask.astype("uint8") * 255).filter(f(abs(n) * 2 + 1))) > 0


def one(name):
    area = AREAS[name]
    xs, ys = zip(*area)
    x0, y0 = min(xs) - 2, max(min(ys) - 2, 0)
    crop = Image.open(DIR / "source.jpg").convert("RGB").crop((x0, y0, max(xs) + 2, max(ys) + 2))
    w, h = crop.size

    def region(draw_on):
        m = Image.new("L", (w * K, h * K), 0)
        draw_on(ImageDraw.Draw(m))
        return np.asarray(m) > 0

    def discs(points, r):
        return region(lambda d: [d.ellipse([(x - x0 - r) * K, (y - y0 - r) * K, (x - x0 + r) * K, (y - y0 + r) * K], fill=255) for x, y in points])

    inside = region(lambda d: d.polygon([((x - x0) * K, (y - y0) * K) for x, y in area], fill=255))
    r, g, b = np.moveaxis(np.asarray(crop.resize((w * K, h * K), Image.LANCZOS)).astype(float), 2, 0)
    lum = .3 * r + .59 * g + .11 * b
    ink = (lum < 150) & inside
    layers = []
    pads = PADS.get(name, {})
    if pads:
        ink &= ~discs([p for pts in pads.values() for p in pts], 7.6)
        blue = (b - r > 42) & (g - r > 6) & (lum > 58) & (lum < 200) & inside & ~discs([p for pts in pads.values() for p in pts], 7.6)
        blue &= ~discs(CHIPS[name], 30)
        blue = grow(grow(blue, 4), -4)                       # close the gaps, then drop slivers
        blue = grow(grow(blue, -2), 2)
        ink |= blue                                          # indigo runs on under the blue: no gaps at the joints
        layers.append((AZURE, path(grow(blue, 1), 500)))
        pins = (r - b > 22) & (r - g > 18) & (lum < 190) & discs(CHIPS[name], 34)
        pins = grow(pins, 1)
        ink &= ~pins
        layers.append((VERMILION, path(pins, 24)))
    layers.insert(0, (INDIGO, path(ink, 40)))
    body = "".join(f'<path fill="{c}" fill-rule="evenodd" d="{d}"/>' for c, d in layers)
    for color, points in pads.items():
        body += "".join(pad(x - x0, y - y0, color, 5.2, 3) for x, y in points)
    if name == "knot":
        body += "".join(f'<circle cx="{x - x0}" cy="{y - y0}" r="3.6" fill="{AZURE}"/>' for x, y in BEADS)
    (DIR / f"{name}.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">{body}</svg>\n')
    return name


def main():
    with ProcessPoolExecutor(4) as pool:
        print(*pool.map(one, AREAS))


if __name__ == "__main__":
    main()
