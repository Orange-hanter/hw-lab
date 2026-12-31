"""LianTech identity: colours, logo geometry, type and the triple trace. Everything else is built from this file.

The logo is a list of polygons without holes, so the same numbers give SVG, KiCad silkscreen and the title block.
Logo units: cap height is 95 (y 35..130), the weave stripe is 6 wide.
"""
from __future__ import annotations

from functools import lru_cache
from itertools import combinations
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
BRAND = ROOT / "assets" / "brand"

INDIGO, VERMILION, AZURE, LINEN = "#17124B", "#C2371A", "#1C78C4", "#F3EBD9"
PAPER, FIBRE = "#FBF7EE", "#D8CBAF"
VERMILION_L, AZURE_L = "#F0714F", "#6DB4F0"          # the same accents on indigo

LIGHT = {"ink": INDIGO, "red": VERMILION, "blue": AZURE, "bg": LINEN}
DARK = {"ink": LINEN, "red": VERMILION_L, "blue": AZURE_L, "bg": INDIGO}


# ---------------------------------------------------------------- logo

def _bezier(p0, p1, p2, p3, n=24):
    return [tuple(sum(c * p[i] for c, p in zip(((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3),
                                               (p0, p1, p2, p3))) for i in (0, 1)) for t in (k / n for k in range(n + 1))]


def _stroke(points, width):
    g = LineString(points).buffer(width / 2, cap_style="flat", join_style="mitre", mitre_limit=6)
    assert g.geom_type == "Polygon" and not g.interiors, points
    return list(g.simplify(0.02).exterior.coords)[:-1]


LETTERS = [
    [(12.3, 35), (21.5, 35), (21.5, 121.7), (77, 121.7), (77, 130), (12.3, 130)],
    [(95, 35), (103.8, 35), (103.8, 130), (95, 130)],
    [(235.5, 35), (243.4, 35), (303.3, 113.6), (303.3, 35), (312, 35), (312, 130), (304.6, 130), (244.3, 52.4), (244.3, 130), (235.5, 130)],
]
# the lower stripes run on under the upper ones and are cut GAP away from them
_UNDER = [((118.5, 52), (152, 87.2)), ((126.8, 43.3), (158, 77.2)), ((135, 35.3), (164, 69.2)),
          ((168, 81.8), (201.5, 130.7)), ((176, 75.9), (210.5, 123.2)), ((184, 67.6), (219.2, 115.2))]
GAP = 4.2
_OVER = [_bezier((128.7, 122.9), (147, 104.5), (160, 89.5), (175, 76)) + _bezier((175, 76), (187, 65), (199, 55.5), (211.5, 43.2))[1:],
         _bezier((136.8, 131.2), (157, 109), (171, 93.5), (186, 80.5)) + _bezier((186, 80.5), (199, 69.5), (208, 62.5), (219.8, 51.2))[1:]]
_APEX = _bezier((121, 115.6), (131, 105), (141, 96), (147, 84)) + _bezier((147, 84), (156, 68), (163, 52), (170.3, 34.5))[1:] + [(176.4, 53)]
_LEAF = (_bezier((205.4, 37.6), (190, 51), (178, 61.5), (169, 70.5)) + _bezier((169, 70.5), (163, 76.5), (159, 80.5), (154.6, 84.2))[1:]
         + _bezier((154.6, 84.2), (158, 75.5), (163.5, 68), (171, 60.5))[1:] + _bezier((171, 60.5), (180, 51.5), (190, 43), (201.6, 33.2))[1:])


def _cut(poly, over, keep):
    """What is left of poly outside the gap around over: the piece nearest to the point keep."""
    g = Polygon(poly).difference(unary_union([Polygon(o) for o in over]).buffer(GAP, join_style="mitre"))
    return list(min(getattr(g, "geoms", [g]), key=lambda q: q.distance(Point(keep))).simplify(0.02).exterior.coords)[:-1]


def _largest(g):
    return list(max(getattr(g, "geoms", [g]), key=lambda q: q.area).simplify(0.02).exterior.coords)[:-1]


_TOP = [_stroke(p, 6) for p in _OVER] + [_LEAF]
_LEFT = _stroke(_APEX[:-1], 6)
# the short leg of the A stops GAP before the leaf; its long leg is not cut
_A = _largest(Polygon(_stroke([*_APEX[:-1], (182, 70)], 6)).difference(Polygon(_LEAF).buffer(GAP, join_style="mitre").difference(Polygon(_LEFT))))
MARK = [_cut(_stroke(p, 6), [*_TOP, _LEFT], keep=p[0] if i < 3 else p[1]) for i, p in enumerate(_UNDER)] + _TOP[:2] + [_A, _LEAF]
# drawn for 16-24 px: two stripes instead of three
MARK_SMALL = [_stroke(p, 10) for p in (((120, 47), (139.5, 67.5)), ((136, 32), (152.5, 50.5)), ((185, 97), (207, 128)), ((199, 83), (221, 114)),
                                       _bezier((133, 128), (156, 103), (180, 78), (216, 47)),
                                       _bezier((119, 114), (143, 91), (154, 66), (169, 34)) + [(177, 56)])]
HAN = [_stroke(p, 5.2) for p in (
    [(329, 17), (338.8, 27.4)], [(345, 24), (383.8, 24)], [(360, 14), (348, 39.3), (382, 39.3)], [(343.8, 52), (384.6, 52)],
    [(365.8, 30.8), (365.8, 62.6)], [(325.7, 39.3), (337, 39.3), (337, 60.5), (327.6, 72.6)],
    _bezier((335.4, 59.4), (343, 67.5), (351, 69.4), (362, 69.4)) + [(386.4, 68.8)])]

LOGO_BOX = (12.3, 12.3, 386.5, 134)
MARK_BOX = (114, 26, 223, 135)


def poly_path(polys, scale=1.0, dx=0.0, dy=0.0) -> str:
    return "".join("M" + "L".join(f"{x * scale + dx:.2f} {y * scale + dy:.2f}" for x, y in p) + "Z" for p in polys)


def logo(x=0.0, y=0.0, height=None, theme=LIGHT, han=True) -> str:
    """SVG group with the wordmark; (x, y) is the top left corner of the caps, height is the cap height."""
    s = (height or 95) / 95
    d = f'<path fill="{theme["ink"]}" d="{poly_path(LETTERS + MARK, s, x - 12.3 * s, y - 35 * s)}"/>'
    return d + (f'<path fill="{theme["red"]}" d="{poly_path(HAN, s, x - 12.3 * s, y - 35 * s)}"/>' if han else "")


def mark(x=0.0, y=0.0, size=109.0, color=INDIGO, small=False) -> str:
    polys = MARK_SMALL if small else MARK
    xs, ys = [p[0] for q in polys for p in q], [p[1] for q in polys for p in q]
    s = size / max(max(xs) - min(xs), max(ys) - min(ys))
    dx, dy = x + (size - (max(xs) + min(xs)) * s) / 2, y + (size - (max(ys) + min(ys)) * s) / 2
    return f'<path fill="{color}" d="{poly_path(polys, s, dx, dy)}"/>'


# ---------------------------------------------------------------- type

@lru_cache
def font(name: str, weight: int) -> TTFont:
    return instantiateVariableFont(TTFont(BRAND / "fonts" / f"{name}.ttf"), {"wght": weight})


def text(s: str, x: float, y: float, size: float, color=INDIGO, weight=500, family="Jost", anchor="start", tracking=0.0) -> str:
    """Text as outlines, so pictures do not depend on installed fonts. Characters missing in Jost come from Golos Text."""
    glyphs, pos = [], 0.0
    for ch in s:
        for fam in (family, "GolosText"):
            f = font(fam, max(weight, 400))
            if ord(ch) in f.getBestCmap():
                break
        k = size / f["head"].unitsPerEm
        g = f.getBestCmap()[ord(ch)]
        glyphs.append((f, g, k, pos))
        pos += f["hmtx"][g][0] * k + tracking
    pos -= tracking
    x -= {"start": 0, "middle": pos / 2, "end": pos}[anchor]
    out = []
    for f, g, k, dx in glyphs:
        pen = SVGPathPen(f.getGlyphSet(), ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        f.getGlyphSet()[g].draw(TransformPen(pen, (k, 0, 0, -k, x + dx, y)))
        out.append(pen.getCommands())
    return f'<path fill="{color}" d="{"".join(out)}"/>'


# ---------------------------------------------------------------- triple trace

def pad(x, y, color, r=5.5, w=3.4) -> str:
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{color}" stroke-width="{w}"/>'


def trace(points, color, w=2.6, start=None, end=None, r=5.5) -> str:
    """Polyline with 45 degree corners; start/end are pad colours, the line stops at the ring."""
    pts = [tuple(map(float, p)) for p in points]

    def pull(a, b):
        n = ((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2) ** .5
        return a[0] + (b[0] - a[0]) * r / n, a[1] + (b[1] - a[1]) * r / n
    line = list(pts)
    if start:
        line[0] = pull(pts[0], pts[1])
    if end:
        line[-1] = pull(pts[-1], pts[-2])
    s = (f'<polyline points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in line)}" fill="none" stroke="{color}" stroke-width="{w}" '
         'stroke-linejoin="round" stroke-linecap="butt"/>')
    return s + (pad(*pts[0], start, r) if start else "") + (pad(*pts[-1], end, r) if end else "")


def svg(w, h, body, box=None, label=None, defs="") -> str:
    vb = " ".join(f"{v:g}" for v in (box or (0, 0, w, h)))
    t = f' role="img" aria-label="{label}"><title>{label}</title>' if label else ">"
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:g}" height="{h:g}" viewBox="{vb}"{t}{defs}{body}</svg>\n'


def check_logo():
    for p in LETTERS + MARK + MARK_SMALL + HAN:
        assert Polygon(p).is_valid, p[:3]
    for polys, box, width in ((LETTERS + MARK, LOGO_BOX, 18), (HAN, LOGO_BOX, 18), (MARK, MARK_BOX, 5)):       # smallest silkscreen sizes, mm
        gaps = [d for a, b in combinations(map(Polygon, polys), 2) if (d := a.distance(b)) > 0]
        assert min(gaps) * width / (box[2] - box[0]) >= 0.15, (width, min(gaps))
