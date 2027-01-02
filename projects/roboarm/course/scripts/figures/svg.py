"""Генератор статических SVG для уроков: подписи с ореолом, стрелки без общих marker id, 3D-проекция руки."""
import json
import math
from pathlib import Path

import numpy as np

ROBOT = json.loads((Path(__file__).resolve().parents[2] / 'assets/robot.json').read_text())

BLUE, ORANGE, GREEN, RED, PURPLE = '#6ea8ff', '#ffb86b', '#7ce0a5', '#ff7a7a', '#c47ce0'
MUTED, TEXT, PANEL, BG, DIM = '#9aa3b2', '#e6e8eb', '#1c2230', '#11151e', '#6c7689'
FONT = "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif"


def n(v):
    s = f'{v:.1f}'
    return s[:-2] if s.endswith('.0') else s


class Svg:
    def __init__(s, w, h, label, cls='diagram', style=''):
        s.w, s.h, s.label, s.cls, s.style, s.e, s.t = w, h, label, cls, style, [], []

    def add(s, x):
        s.e.append(x)

    def line(s, x1, y1, x2, y2, c=MUTED, w=1.5, dash=None, cap='round', o=None):
        s.add(f'<line x1="{n(x1)}" y1="{n(y1)}" x2="{n(x2)}" y2="{n(y2)}" stroke="{c}" stroke-width="{w}"'
              + (f' stroke-dasharray="{dash}"' if dash else '') + (f' opacity="{o}"' if o else '')
              + (f' stroke-linecap="{cap}"' if not dash else '') + '/>')

    def poly(s, pts, c=MUTED, w=1.5, fill='none', close=False, dash=None, o=None):
        d = 'M' + ' L'.join(f'{n(x)} {n(y)}' for x, y in pts) + (' Z' if close else '')
        s.path(d, c, w, fill, dash, o)

    def path(s, d, c=MUTED, w=1.5, fill='none', dash=None, o=None):
        s.add(f'<path d="{d}" fill="{fill}" stroke="{c}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"'
              + (f' stroke-dasharray="{dash}"' if dash else '') + (f' opacity="{o}"' if o else '') + '/>')

    def circle(s, x, y, r, fill='none', c='none', w=1.5, dash=None, o=None):
        s.add(f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{fill}" stroke="{c}" stroke-width="{w}"'
              + (f' stroke-dasharray="{dash}"' if dash else '') + (f' opacity="{o}"' if o else '') + '/>')

    def rect(s, x, y, w, h, fill=PANEL, c=MUTED, sw=1.5, rx=4, dash=None, o=None):
        s.add(f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(rx)}" fill="{fill}" stroke="{c}" stroke-width="{sw}"'
              + (f' stroke-dasharray="{dash}"' if dash else '') + (f' opacity="{o}"' if o else '') + '/>')

    def text(s, x, y, txt, c=MUTED, size=13, a='start', bold=False, halo=True, rot=None):
        s.t.append(f'<text x="{n(x)}" y="{n(y)}" fill="{c}" font-size="{size}" text-anchor="{a}"'
                   + (' font-weight="600"' if bold else '')
                   + (f' stroke="{BG}" stroke-width="4" stroke-linejoin="round" paint-order="stroke"' if halo else '')
                   + (f' transform="rotate({n(rot)} {n(x)} {n(y)})"' if rot is not None else '') + f'>{txt}</text>')

    def head(s, x, y, ang, c, size=8):
        p = [(x, y)] + [(x - size * math.cos(ang + k), y - size * math.sin(ang + k)) for k in (0.42, -0.42)]
        s.add('<path d="M' + ' L'.join(f'{n(a)} {n(b)}' for a, b in p) + f' Z" fill="{c}"/>')

    def arrow(s, x1, y1, x2, y2, c=BLUE, w=1.8, size=8, both=False, dash=None):
        a = math.atan2(y2 - y1, x2 - x1)
        k = size * 0.8
        sx, sy = (x1 + k * math.cos(a), y1 + k * math.sin(a)) if both else (x1, y1)
        s.line(sx, sy, x2 - k * math.cos(a), y2 - k * math.sin(a), c, w, dash)
        s.head(x2, y2, a, c, size)
        if both:
            s.head(x1, y1, a + math.pi, c, size)

    def curve(s, pts, c=ORANGE, w=1.8, size=8):
        """Ломаная со стрелкой на конце."""
        s.poly(pts[:-1], c, w)
        (x1, y1), (x2, y2) = pts[-3], pts[-1]
        s.head(x2, y2, math.atan2(y2 - y1, x2 - x1), c, size)

    def arc(s, cx, cy, r, a1, a2, c=ORANGE, w=1.8, size=8, arrow=True):
        """Дуга; углы в градусах против часовой стрелки (как в математике)."""
        k = max(8, int(abs(a2 - a1) / 4))
        pts = [(cx + r * math.cos(math.radians(a1 + (a2 - a1) * i / k)), cy - r * math.sin(math.radians(a1 + (a2 - a1) * i / k))) for i in range(k + 1)]
        s.curve(pts, c, w, size) if arrow else s.poly(pts, c, w)

    def dim(s, x1, y1, x2, y2, txt, off=0, c=MUTED, size=12, tx=0, ty=0, rot=True):
        """Размерная линия, вынесенная на off перпендикулярно отрезку (вправо по ходу)."""
        a = math.atan2(y2 - y1, x2 - x1)
        nx, ny = -math.sin(a) * off, math.cos(a) * off
        g = 3 if off > 0 else -3
        if off:
            for x, y in ((x1, y1), (x2, y2)):
                s.line(x - math.sin(a) * g, y + math.cos(a) * g, x + nx - math.sin(a) * g, y + ny + math.cos(a) * g, DIM, 0.8)
        s.arrow(x1 + nx, y1 + ny, x2 + nx, y2 + ny, c, 1, 6, both=True)
        deg = math.degrees(a)
        if deg > 90 or deg <= -90:
            deg += 180
        if deg > 180:
            deg -= 360
        r = math.radians(deg)
        mx, my = (x1 + x2) / 2 + nx + math.sin(r) * 5 + tx, (y1 + y2) / 2 + ny - math.cos(r) * 5 + ty
        s.text(mx, my, txt, TEXT, size, 'middle', rot=deg if rot and abs(deg) > 1 else None)

    def out(s, indent=6):
        pad = ' ' * indent
        st = f' style="{s.style}"' if s.style else ''
        body = '\n'.join(pad + '  ' + x for x in s.e + s.t)
        return (f'<svg class="{s.cls}" viewBox="0 0 {s.w} {s.h}" role="img" aria-label="{s.label}" '
                f'font-family="{FONT}"{st} xmlns="http://www.w3.org/2000/svg">\n{body}\n{pad}</svg>')


# ---------------------------------------------------------------- кинематика
L1, L2, L3, L4 = (float(ROBOT['linksMm'][k]) for k in ('L1', 'L2', 'L3', 'L4'))
Rz = lambda a: np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
Rx = lambda a: np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
P = lambda a: np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])


def chain(deg):
    q = [math.radians(d) for d in deg]
    R1 = Rz(q[0]); R2 = R1 @ P(q[1]); R3 = R2 @ P(q[2]); R4 = R3 @ Rx(q[3]); R5 = R4 @ P(q[4]); R6 = R5 @ Rx(q[5])
    base = np.zeros(3); sh = np.array([0, 0, L1]); el = sh + L2 * R2[:, 0]; wr = el + L3 * R3[:, 0]; tcp = wr + L4 * R6[:, 0]
    y = np.array([0, -1, 0])
    return dict(base=base, sh=sh, el=el, wr=wr, tcp=tcp, R=R6, R1=R1, R2=R2, R3=R3, R4=R4, R5=R5,
                axes=[np.array([0, 0, 1]), R1 @ y, R2 @ y, R3[:, 0], R4 @ y, R6[:, 0]])


class View:
    """Ортогональная проекция: камера смотрит с азимутом az и возвышением el (градусы)."""

    def __init__(s, cx, cy, scale, az=-62, el=22):
        a, e = math.radians(az), math.radians(el)
        s.f = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])  # к зрителю
        s.r = np.array([-math.sin(a), math.cos(a), 0])
        s.u = np.cross(s.f, s.r)
        s.cx, s.cy, s.k = cx, cy, scale

    def __call__(s, p):
        p = np.asarray(p, float)
        return s.cx + s.k * float(p @ s.r), s.cy - s.k * float(p @ s.u)

    def depth(s, p):
        return float(np.asarray(p) @ s.f)


def basis(axis):
    a = np.asarray(axis, float) / np.linalg.norm(axis)
    t = np.array([0, 0, 1.]) if abs(a[2]) < 0.9 else np.array([1., 0, 0])
    u = np.cross(t, a); u /= np.linalg.norm(u)
    return a, u, np.cross(a, u)


def ring(c, axis, r, a1=0, a2=360, k=40, ref=None):
    a, u, v = basis(axis)
    if ref is not None:
        u = ref - (ref @ a) * a; u /= np.linalg.norm(u); v = np.cross(a, u)
    return [np.asarray(c) + r * (math.cos(t) * u + math.sin(t) * v) for t in np.radians(np.linspace(a1, a2, k + 1))]


def hull(pts):
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in pts))
    def half(ps):
        o = []
        for p in ps:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (p[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (p[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(p)
        return o[:-1]
    return half(pts) + half(pts[::-1])


def cyl(s, V, a, b, r, fill, c, w=1.3, r2=None):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ax = b - a
    A, B = [V(p) for p in ring(a, ax, r, k=28)], [V(p) for p in ring(b, ax, r2 or r, k=28)]
    s.poly(hull(A + B), c, w, fill, True)
    near = B if V.depth(b) > V.depth(a) else A
    s.poly(near[:-1], c, w * 0.7, fill, True)


def draw_arm(s, V, K, joint=11, tube=6.5, base=True, floor=True, ghost=None, gripper=True):
    """Рука как цилиндры: светлые суставы, тёмные звенья. Возвращает порядок рисования по глубине."""
    items = []
    link, edge = '#34405c', '#8b9ab8'
    def tube_(a, b, r=tube):
        items.append((V.depth((a + b) / 2), lambda: cyl(s, V, a, b, r, link, edge, 1.2)))
    def joint_(p, axis, col, half=13, r=joint):
        ax = axis / np.linalg.norm(axis)
        items.append((V.depth(p) + 4, lambda: cyl(s, V, p - ax * half, p + ax * half, r, PANEL, col, 1.8)))
    if floor:
        s.poly([V(p) for p in ((-70, -70, 0), (300, -70, 0), (300, 70, 0), (-70, 70, 0))], '#2a3140', 1, 'rgba(110,168,255,0.03)', True)
    if base:
        items.append((V.depth((0, 0, 20)) - 60, lambda: cyl(s, V, (0, 0, 0), (0, 0, 44), 34, link, edge, 1.2, 28)))
        joint_(np.array([0, 0, 56.]), np.array([0, 0, 1.]), BLUE, 11, 20)
        tube_(np.array([0, 0, 66.]), K['sh'], 9)
    joint_(K['sh'], K['axes'][1], BLUE, 17, 13)
    tube_(K['sh'], K['el'], 8)
    joint_(K['el'], K['axes'][2], BLUE, 15, 12)
    f = K['axes'][3]
    tube_(K['el'], K['el'] + f * 34, 8)
    joint_(K['el'] + f * 46, f, ORANGE, 11, 12)
    tube_(K['el'] + f * 57, K['wr'], 6.5)
    joint_(K['wr'], K['axes'][4], ORANGE, 12, 9)
    t = K['axes'][5]
    joint_(K['wr'] + t * 21, t, ORANGE, 6, 8)
    if gripper:
        y = K['R'][:, 1]
        def grip():
            p = K['wr'] + t * 28
            s.poly([V(p - y * 15), V(p + y * 15)], '#c8d1e3', 4)
            for k in (-1, 1):
                s.poly([V(p + k * y * 15), V(K['tcp'] + k * y * 11 + t * 3)], '#c8d1e3', 3.4)
        items.append((V.depth(K['tcp']) + 2, grip))
    for _, f_ in sorted(items, key=lambda i: i[0]):
        f_()


def axis_line(s, V, p, axis, back, fwd, c):
    a = V(p - axis * back); b = V(p + axis * fwd)
    s.line(*a, *b, c, 1.2, '7 3 2 3', o=0.9)


def spin(s, V, p, axis, r, c, a1=20, a2=290, w=2, size=9, ref=None):
    """Дуга положительного вращения вокруг оси (правило правой руки)."""
    s.curve([V(q) for q in ring(p, axis, r, a1, a2, 44, ref)], c, w, size)


def figure(svg, caption, indent=4):
    p = ' ' * indent
    return f'{p}<figure>\n{p}  {svg.out(indent + 2)}\n{p}  <figcaption>{caption}</figcaption>\n{p}</figure>\n'
