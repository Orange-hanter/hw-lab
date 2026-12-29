#!/usr/bin/env python3
"""Minimal measured-schematic SVG kit (see skill svg-diagram-authoring §2)."""

HEX = dict(fg="#1a1d21", muted="#5b6470", accent="#0b5cad", border="#1a1d21",
           card="#ffffff", wire="#1a1d21", aux="#8a94a0", subtle="#f2f5f8")
VAR = dict(fg="var(--foreground)", muted="var(--muted-foreground)", accent="var(--accent)",
           border="var(--border)", card="var(--card)", wire="var(--foreground)",
           aux="var(--muted-foreground)", subtle="var(--card)")

FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif"


def css(pal):
    return f"""
text{{font-family:{FONT};}}
.w{{stroke:{pal['wire']};stroke-width:2.2;fill:none;stroke-linecap:round;stroke-linejoin:round}}
.w2{{stroke:{pal['aux']};stroke-width:1.5;fill:none}}
.dash{{stroke:{pal['aux']};stroke-width:1.8;fill:none;stroke-dasharray:7 5}}
.sig{{stroke:{pal['accent']};stroke-width:2.2;fill:none;stroke-linecap:round}}
.b{{stroke:{pal['wire']};stroke-width:2.2;fill:{pal['card']}}}
.bd{{stroke:{pal['accent']};stroke-width:2.4;fill:{pal['card']}}}
.bg{{stroke:{pal['wire']};stroke-width:2.2;fill:{pal['subtle']}}}
.j{{fill:{pal['wire']}}}
.ja{{fill:{pal['accent']}}}
.t{{fill:{pal['fg']};font-size:15px}}
.tm{{fill:{pal['muted']};font-size:12.5px}}
.ts{{fill:{pal['fg']};font-size:13px}}
.t9{{fill:{pal['muted']};font-size:11px}}
.tb{{fill:{pal['fg']};font-size:15px;font-weight:700}}
.ttl{{fill:{pal['fg']};font-size:25px;font-weight:700}}
.h{{fill:{pal['accent']};font-size:17px;font-weight:700}}
.net{{fill:{pal['accent']};font-size:14px;font-weight:700}}
.wt{{fill:{pal['card']};font-size:13px;font-weight:700}}
"""


class Drw:
    def __init__(self, w, h, pal):
        self.w, self.h, self.pal = w, h, pal
        self.a = []

    # ---------- primitives ----------
    def raw(self, s): self.a.append(s)

    def line(self, x1, y1, x2, y2, cls="w", sw=None):
        extra = f' stroke-width="{sw}"' if sw else ""
        self.a.append(f'<line class="{cls}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"{extra}/>')

    def poly(self, pts, cls="w"):
        p = " ".join(f"{x},{y}" for x, y in pts)
        self.a.append(f'<polyline class="{cls}" points="{p}"/>')

    def rect(self, x, y, w, h, cls="b", rx=0):
        self.a.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')

    def circ(self, cx, cy, r, cls="b"):
        self.a.append(f'<circle class="{cls}" cx="{cx}" cy="{cy}" r="{r}"/>')

    def dot(self, x, y, r=4.2, cls="j"):
        self.a.append(f'<circle class="{cls}" cx="{x}" cy="{y}" r="{r}"/>')

    def text(self, x, y, s, cls="t", anchor="start"):
        s = (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        self.a.append(f'<text class="{cls}" x="{x}" y="{y}" text-anchor="{anchor}">{s}</text>')

    # ---------- symbols ----------
    def res_h(self, x0, x1, cy, h=20):
        self.rect(x0, cy - h / 2, x1 - x0, h, "b")

    def res_v(self, cx, y0, y1, w=20):
        self.rect(cx - w / 2, y0, w, y1 - y0, "b")

    def cap_v(self, cx, cy, plate=30, gap=9):
        """vertical capacitor centred at (cx,cy); connect wires to cy-gap/2 and cy+gap/2"""
        self.line(cx - plate / 2, cy - gap / 2, cx + plate / 2, cy - gap / 2, "w", 3)
        self.line(cx - plate / 2, cy + gap / 2, cx + plate / 2, cy + gap / 2, "w", 3)
        return cy - gap / 2, cy + gap / 2

    def cap_h(self, cx, cy, plate=30, gap=9):
        self.line(cx - gap / 2, cy - plate / 2, cx - gap / 2, cy + plate / 2, "w", 3)
        self.line(cx + gap / 2, cy - plate / 2, cx + gap / 2, cy + plate / 2, "w", 3)
        return cx - gap / 2, cx + gap / 2

    def npn(self, x, y, dx=1, dy=1):
        """NPN, base bar at x centred at y, base lead enters at (x,y) from the left.
        Returns (collector_end, emitter_end). Used unrotated (collector up-right)."""
        self.line(x, y - 20, x, y + 20, "w", 4)
        c = (x + 26, y - 32)
        e = (x + 26, y + 32)
        self.line(x, y - 8, c[0], c[1])
        self.line(x, y + 8, e[0], e[1])
        # arrow on emitter, pointing away from the base
        import math
        vx, vy = e[0] - (x), e[1] - (y + 8)
        L = math.hypot(vx, vy); ux, uy = vx / L, vy / L
        px, py = -uy, ux
        tip = (x + (e[0] - x) * 0.78, y + 8 + (e[1] - (y + 8)) * 0.78)
        b1 = (tip[0] - ux * 11 + px * 5.5, tip[1] - uy * 11 + py * 5.5)
        b2 = (tip[0] - ux * 11 - px * 5.5, tip[1] - uy * 11 - py * 5.5)
        self.a.append(f'<path class="j" d="M {tip[0]:.1f} {tip[1]:.1f} L {b1[0]:.1f} {b1[1]:.1f} L {b2[0]:.1f} {b2[1]:.1f} Z"/>')
        return c, e

    def gnd(self, x, y):
        self.line(x, y, x, y + 10)
        self.line(x - 14, y + 10, x + 14, y + 10)
        self.line(x - 9, y + 16, x + 9, y + 16)
        self.line(x - 4, y + 22, x + 4, y + 22)

    def term(self, x, y, r=5.5):
        self.circ(x, y, r, "b")

    def flag(self, x, y, name, sub=None, anchor="start", cls="net"):
        """net flag: filled dot + net name"""
        self.dot(x, y, 4.6, "ja")
        dx = 8 if anchor == "start" else -8
        self.text(x + dx, y - 2 if sub else y + 5, name, cls, anchor)
        if sub:
            self.text(x + dx, y + 13, sub, "t9", anchor)

    def block(self, x, y, w, h, ref=None, sub=None, cls="bd", tref=True):
        self.rect(x, y, w, h, cls, 6)
        if ref:
            self.text(x + w / 2, y + (26 if tref else 40), ref, "h", "middle")
        if sub:
            self.text(x + w / 2, y + 46, sub, "tm", "middle")

    def pin(self, x, y, s, side, off=12):
        """pin name inside the block next to edge point (x,y)."""
        if side == "L":
            self.text(x + off, y + 5, s, "ts", "start")
        elif side == "R":
            self.text(x - off, y + 5, s, "ts", "end")
        elif side == "T":
            self.text(x, y + off + 11, s, "ts", "middle")
        elif side == "B":
            self.text(x, y - off - 4, s, "ts", "middle")

    def svg(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
                f'width="100%" height="auto"><style>{css(self.pal)}</style>'
                + "".join(self.a) + "</svg>")


def notes_box(d, x, y, w, lines, title=None, lh=19, pad=14):
    """lines: list of (text, cls) or (text, cls, indent_px). Returns bottom y."""
    yy = y + pad + 13
    if title:
        d.text(x + pad, yy + 1, title, "h")
        yy += lh + 6
    last = yy
    for ln in lines:
        t, cls = ln[0], ln[1]
        ind = ln[2] if len(ln) > 2 else 0
        d.text(x + pad + ind, yy, t, cls)
        last = yy
        yy += lh
    h = last + 13 - y
    d.rect(x, y, w, h, "w2", 0)
    return y + h
