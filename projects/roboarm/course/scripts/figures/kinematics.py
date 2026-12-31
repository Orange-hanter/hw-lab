"""Кинематические рисунки: оси руки, FK, DH, IK, рабочая зона."""
from svg import *

FIG = {}
sub = lambda a, b, rest='': f'{a}<tspan dy="4" font-size="75%">{b}</tspan>' + (f'<tspan dy="-4">{rest}</tspan>' if rest else '')
PW = lambda rest='': sub('p', 'w', rest)


def arm_axes():
    s = Svg(760, 460, 'Шесть осей вращения RoboArm')
    V = View(190, 385, 1.42)
    K = chain((0, 58, -72, 0, 34, 0))
    ax = K['axes']
    f, t = ax[3], ax[5]
    axis_line(s, V, K['base'], ax[0], 0, 150, BLUE)
    axis_line(s, V, K['sh'], ax[1], 48, 48, BLUE)
    axis_line(s, V, K['el'], ax[2], 46, 46, BLUE)
    axis_line(s, V, K['el'], f, 26, 128, ORANGE)
    axis_line(s, V, K['wr'], ax[4], 42, 42, ORANGE)
    axis_line(s, V, K['wr'], t, 0, 92, ORANGE)
    draw_arm(s, V, K)
    spin(s, V, np.array([0, 0, 56.]), ax[0], 36, BLUE, 185, 400)
    spin(s, V, K['sh'] + ax[1] * 30, ax[1], 20, BLUE, 0, 270)
    spin(s, V, K['el'] + ax[2] * 28, ax[2], 19, BLUE, 0, 270)
    spin(s, V, K['el'] + f * 72, f, 19, ORANGE, 0, 280)
    spin(s, V, K['wr'] + ax[4] * 25, ax[4], 15, ORANGE, 0, 270)
    spin(s, V, K['tcp'] + t * 18, t, 14, ORANGE, 0, 280)
    x, y = V(K['tcp'])
    s.circle(x, y, 4.5, GREEN)

    def lab(p, tx, ty, th, name, c, a='start'):
        px, py = V(p)
        s.line(px, py, tx + (-6 if a == 'start' else 6), ty - 1, DIM, 1)
        s.text(tx, ty, th, c, 16, a, True)
        s.text(tx, ty + 17, name, MUTED, 13, a)
    lab(np.array([0, 0, 56.]) + 30 * V.r * -1, 78, 300, 'θ₁', 'база', BLUE, 'end')
    lab(K['sh'] - ax[1] * 40, 92, 196, 'θ₂', 'плечо', BLUE, 'end')
    lab(K['el'] - ax[2] * 34, 196, 66, 'θ₃', 'локоть', BLUE, 'end')
    lab(K['el'] + f * 72 + np.array([0, 0, 18]), 388, 52, 'θ₄', 'поворот предплечья', ORANGE)
    lab(K['wr'] + ax[4] * 38, 430, 300, 'θ₅', 'наклон кисти', ORANGE)
    lab(K['tcp'] + t * 24, 628, 210, 'θ₆', 'поворот кисти', ORANGE)
    s.text(x + 6, y + 24, 'TCP', GREEN, 14, bold=True)
    wx, wy = V(K['wr'])
    s.text(610, 330, 'θ₁–θ₃ ведут центр кисти,', BLUE, 13, 'middle')
    s.text(610, 350, 'θ₄–θ₆ поворачивают инструмент', ORANGE, 13, 'middle')
    return s


FIG['arm-axes'] = (arm_axes(), 'Шесть осей RoboArm. Штрихпунктир — ось вращения, стрелка — положительное направление угла. '
                   'Оси $\\theta_4$, $\\theta_5$, $\\theta_6$ пересекаются в центре кисти.')


def fk_axes():
    s = Svg(760, 440, 'Плоскость руки и выход инструмента из неё')
    V = View(240, 345, 1.36, az=-40, el=20)
    K = chain((0, 58, -72, -65, 55, 0))
    ax = K['axes']
    f, t = ax[3], ax[5]
    pl = [(-20, 0, 0), (250, 0, 0), (250, 0, 235), (-20, 0, 235)]
    s.poly([V(p) for p in ((-60, -80, 0), (270, -80, 0), (270, 80, 0), (-60, 80, 0))], '#2a3140', 1, 'none', True)
    s.poly([V(p) for p in pl], BLUE, 1, 'rgba(110,168,255,0.07)', True, '5 4')
    axis_line(s, V, K['el'], f, 20, 175, ORANGE)
    draw_arm(s, V, K, floor=False)
    a, b = V(K['wr'] + f * 60), V(K['wr'])
    s.line(*b, *a, MUTED, 1.4, '4 3')
    end = K['wr'] + t * 104
    s.arrow(*V(K['tcp'] + t * 6), *V(end), GREEN, 2.2, 9)
    spin(s, V, K['el'] + f * 72, f, 19, ORANGE, 0, 280)
    # угол θ5: от продолжения предплечья к оси инструмента
    ang = np.linspace(0, math.radians(55), 16)
    e1 = f; e2 = t - (t @ f) * f; e2 = e2 / np.linalg.norm(e2)
    s.curve([V(K['wr'] + 50 * (math.cos(q) * e1 + math.sin(q) * e2)) for q in ang], ORANGE, 2, 8)
    x, y = V(K['wr']); s.circle(x, y, 4.5, RED)
    x2, y2 = V(K['wr'] + 50 * (math.cos(.45) * e1 + math.sin(.45) * e2))
    s.line(x, y + 4, x + 14, y + 92, DIM, 1)
    s.text(x + 14, y + 110, PW('&#160;— центр кисти'), RED, 14, 'middle', True)
    xx, yy = V(end); s.text(xx + 8, yy + 6, 'â — ось инструмента', GREEN, 14, bold=True)
    s.text(x2 + 8, y2 + 2, 'θ₅', ORANGE, 15, bold=True)
    fx, fy = V(K['el'] + f * 72 + np.array([0, 0, 22])); s.text(fx, fy - 8, 'θ₄', ORANGE, 15, 'middle', True)
    px, py = V((-14, 0, 235)); s.text(px + 4, py - 10, 'вертикальная плоскость руки', BLUE, 13)
    ex, ey = V(K['el'] + f * 172); s.text(ex + 8, ey + 8, 'ось предплечья', ORANGE, 13)
    return s


FIG['fk-axes'] = (fk_axes(), 'Суставы 1–3 держат центр кисти $\\mathbf{p}_w$ в вертикальной плоскости руки. При $\\theta_4 \\ne 0$ наклон $\\theta_5$ '
                  'выводит инструмент $\\hat{\\mathbf{a}}$ из этой плоскости.')


def dh_geometry():
    s = Svg(720, 400, 'Четыре DH-параметра между двумя скрещивающимися осями')
    V = View(190, 330, 1.22, az=-66, el=20)
    z0 = np.array([0, 0, 1.]); d, a, th, al = 95., 260., math.radians(50), math.radians(40)
    x0 = np.array([1., 0, 0]); x1 = np.array([math.cos(th), math.sin(th), 0])
    # для читаемости общий перпендикуляр направлен вдоль экрана
    x0, x1 = x1 * 0 + np.array([math.cos(-th), math.sin(-th), 0]), np.array([1., 0, 0])
    O = np.zeros(3); H = O + d * z0; Q = H + a * x1
    z1 = math.cos(al) * z0 + math.sin(al) * np.cross(x1, z0)
    s.line(*V(O - z0 * 40), *V(O + z0 * 215), BLUE, 1.2, '7 3 2 3')
    s.line(*V(Q - z1 * 90), *V(Q + z1 * 150), PURPLE, 1.2, '7 3 2 3')
    s.arrow(*V(O), *V(O + z0 * 70), BLUE, 2.6, 10)
    s.arrow(*V(O), *V(O + x0 * 110), BLUE, 2.6, 10)
    s.line(*V(H), *V(Q), ORANGE, 2.6)
    s.arrow(*V(Q), *V(Q + z1 * 95), PURPLE, 2.6, 10)
    s.arrow(*V(Q), *V(Q + x1 * 90), PURPLE, 2.6, 10)
    s.line(*V(H), *V(H + x0 * 95), BLUE, 1.2, '4 3')
    s.line(*V(Q), *V(Q + z0 * 105), BLUE, 1.2, '4 3')
    s.curve([V(H + 72 * (math.cos(t) * x1 + math.sin(t) * np.cross(z0, x1))) for t in np.linspace(-th, 0, 14)], GREEN, 2, 8)
    s.curve([V(Q + 78 * (math.cos(t) * z0 + math.sin(t) * np.cross(x1, z0))) for t in np.linspace(0, al, 14)], GREEN, 2, 8)
    ox, oy = V(O); hx, hy = V(H); qx, qy = V(Q)
    s.arrow(ox - 40, oy, ox - 40, hy, GREEN, 1.4, 8, both=True)
    s.line(ox - 48, oy, ox - 6, oy, DIM, .8); s.line(ox - 48, hy, ox - 6, hy, DIM, .8)
    s.text(ox - 50, (oy + hy) / 2 + 5, 'dᵢ', GREEN, 17, 'end', True)
    for x, y, c in ((ox, oy, BLUE), (hx, hy, ORANGE), (qx, qy, PURPLE)):
        s.circle(x, y, 5, c)
    x, y = V(O + z0 * 70); s.text(x + 9, y + 8, 'zᵢ₋₁', BLUE, 15, bold=True)
    x, y = V(O + x0 * 110); s.text(x + 8, y + 5, 'xᵢ₋₁', BLUE, 15, bold=True)
    x, y = V(Q + z1 * 95); s.text(x + 10, y + 6, 'zᵢ', PURPLE, 15, bold=True)
    x, y = V(Q + x1 * 90); s.text(x + 8, y + 5, 'xᵢ', PURPLE, 15, bold=True)
    mx, my = V((H + Q) / 2); s.text(mx, my - 12, 'aᵢ', ORANGE, 17, 'middle', True)
    x, y = V(H + 82 * (math.cos(th * .5) * x1 - math.sin(th * .5) * np.cross(z0, x1))); s.text(x + 4, y + 9, 'θᵢ', GREEN, 17, bold=True)
    x, y = V(Q + 92 * (math.cos(al * .5) * z0 + math.sin(al * .5) * np.cross(x1, z0))); s.text(x, y - 5, 'αᵢ', GREEN, 17, 'middle', True)
    x, y = V(O + z0 * 208); s.text(x + 9, y + 8, 'ось сустава i', BLUE, 13)
    x, y = V(Q - z1 * 88); s.text(x + 10, y + 4, 'ось сустава i+1', PURPLE, 13)
    s.text(ox - 10, oy + 20, '{i−1}', BLUE, 13, 'end'); s.text(qx - 12, qy + 22, '{i}', PURPLE, 13, 'end')
    return s


FIG['dh-geometry'] = (dh_geometry(), 'Геометрия DH-параметров для скрещивающихся осей: $d_i$ — сдвиг вдоль $z_{i-1}$, $\\theta_i$ — поворот '
                      '$x_{i-1}$ до $x_i$ вокруг $z_{i-1}$, $a_i$ — длина общего перпендикуляра, $\\alpha_i$ — поворот $z_{i-1}$ до $z_i$ вокруг $x_i$. '
                      'Пунктиром показаны перенесённые оси.')


def dh_frames():
    s = Svg(780, 400, 'Системы координат DH в нулевой позе')
    V = View(120, 330, 2.05, az=-60, el=22)
    H = math.pi / 2
    tab = [(0, H, L1, 0), (L2, 0, 0, 0), (0, H, 0, H), (0, -H, L3, 0), (0, H, 0, 0), (0, 0, L4, 0)]
    T, fr = np.eye(4), [np.eye(4)]
    for a, al, d, off in tab:
        c, si, ca, sa = math.cos(off), math.sin(off), math.cos(al), math.sin(al)
        T = T @ np.array([[c, -si * ca, si * sa, a * c], [si, c * ca, -c * sa, a * si], [0, sa, ca, d], [0, 0, 0, 1]])
        fr.append(T)
    pts = [np.zeros(3), np.array([0, 0, L1]), fr[2][:3, 3], fr[4][:3, 3], fr[6][:3, 3]]
    s.poly([V(p) for p in pts], '#34405c', 13); s.poly([V(p) for p in pts], '#56658a', 1.2)
    lift = {3: 62, 5: 62}
    for i, M in enumerate(fr):
        p = M[:3, 3].copy()
        if i in lift:
            q = p + np.array([0, 0, lift[i]])
            s.line(*V(p + np.array([0, 0, 8 if i == 3 else 44])), *V(q), DIM, 1, '2 4'); p = q
        size = 30
        for col, c, nm in ((0, ORANGE, 'x'), (2, BLUE, 'z')):
            e = p + M[:3, col] * size
            s.arrow(*V(p), *V(e), c, 2.4, 9)
            ex, ey = V(p + M[:3, col] * (size + 7))
            s.text(ex - (16 if (i, nm) == (0, 'z') else 0), ey + 5, nm + '₀₁₂₃₄₅₆'[i], c, 14, 'middle', True)
        x, y = V(p); s.circle(x, y, 4.5, TEXT)
        dx, dy = (4, 26) if i else (-14, 5)
        s.text(x + dx, y + dy, '{%d}' % i, TEXT, 13, 'middle' if i else 'end')
    s.text(560, 372, '{3} и {5} подняты над цепью: их начала совпадают с {2} и {4}', MUTED, 13, 'middle')
    return s


FIG['dh-frames'] = (dh_frames(), 'Системы координат DH в нулевой позе, построены по таблице ниже. Оси $z$ — синие, $x$ — оранжевые; '
                    'сустав $i$ вращается вокруг $z_{i-1}$.')


def fk_2r():
    s = Svg(640, 360, 'Плоская двухзвенная рука')
    k = 1.75; ox, oy = 80, 300
    a, b = math.radians(62), math.radians(-48)
    ex, ey = ox + k * L2 * math.cos(a), oy - k * L2 * math.sin(a)
    px, py = ex + k * L3 * math.cos(a + b), ey - k * L3 * math.sin(a + b)
    s.arrow(ox - 30, oy, 560, oy, MUTED, 1.2, 8); s.arrow(ox, oy + 25, ox, 40, MUTED, 1.2, 8)
    s.text(566, oy + 5, 'x', MUTED, 14); s.text(ox - 5, 32, 'z', MUTED, 14, 'middle')
    for q in ((px, py, px, oy), (px, py, ox, py)):
        s.line(*q, DIM, 1.2, '4 4')
    s.line(ex, ey, ex + 105 * math.cos(a), ey - 105 * math.sin(a), DIM, 1.3, '4 4')
    s.line(ox, oy, ex, ey, TEXT, 6); s.line(ex, ey, px, py, TEXT, 6)
    s.arc(ox, oy, 52, 0, 62); s.arc(ex, ey, 60, 62, 14)
    for x, y in ((ox, oy), (ex, ey)):
        s.circle(x, y, 8, PANEL, BLUE, 3)
    s.circle(px, py, 7, GREEN)
    s.text(ox + 60, oy - 30, 'θ₂', ORANGE, 16, bold=True)
    s.text(ex + 62, ey - 40, 'θ₃ &lt; 0', ORANGE, 16, bold=True)
    s.text((ox + ex) / 2 - 18, (oy + ey) / 2 - 6, 'L₂', TEXT, 15, 'end', True)
    s.text((ex + px) / 2 + 8, (ey + py) / 2 + 26, 'L₃', TEXT, 15, 'middle', True)
    s.text(ox - 12, oy + 22, 'плечо', MUTED, 13, 'end'); s.text(ex - 14, ey - 8, 'локоть', MUTED, 13, 'end')
    s.text(px + 14, py + 5, '(x, z)', GREEN, 15, bold=True)
    s.text(px, oy + 20, 'x', GREEN, 14, 'middle', True); s.text(ox - 12, py + 5, 'z', GREEN, 14, 'end', True)
    return s


FIG['fk-2r'] = (fk_2r(), 'Плоская 2R-рука. $\\theta_2$ отсчитывается от горизонтали, $\\theta_3$ — от продолжения плеча; на рисунке локоть согнут вниз, $\\theta_3 &lt; 0$.')


def ik_decoupling():
    s = Svg(720, 380, 'Развязка положения и ориентации в центре кисти')
    k = 1.5; ox, oy = 90, 230
    t2, t3 = math.radians(63), math.radians(-85)
    ex, ey = ox + k * L2 * math.cos(t2), oy - k * L2 * math.sin(t2)
    wx, wy = ex + k * L3 * math.cos(t2 + t3), ey - k * L3 * math.sin(t2 + t3)
    s.line(30, 340, 690, 340, '#2a3140', 1.5)
    s.poly([(ox - 38, 340), (ox - 24, 262), (ox + 24, 262), (ox + 38, 340)], '#8b9ab8', 1.3, '#34405c', True)
    s.line(ox, 262, ox, oy, '#8b9ab8', 12)
    s.circle(wx, wy, k * L4, 'rgba(255,184,107,0.05)', ORANGE, 1.4, '5 4')
    for d in (75, 20, -90):
        tx, ty = wx + k * L4 * math.cos(math.radians(d)), wy - k * L4 * math.sin(math.radians(d))
        s.arrow(wx, wy, tx, ty, ORANGE if d == 20 else '#a87b4c', 3 if d == 20 else 2, 11)
        s.circle(tx, ty, 4, GREEN)
    s.line(ox, oy, ex, ey, TEXT, 7); s.line(ex, ey, wx, wy, TEXT, 7)
    for x, y in ((ox, oy), (ex, ey)):
        s.circle(x, y, 9, PANEL, BLUE, 3)
    s.circle(wx, wy, 8, RED)
    s.text(ox - 18, oy + 2, 'θ₁, θ₂', BLUE, 15, 'end', True); s.text(ex, ey - 18, 'θ₃', BLUE, 15, 'middle', True)
    s.text(wx - 16, wy + 28, PW(), RED, 15, 'end', True)
    tx, ty = wx + k * L4 * math.cos(math.radians(20)), wy - k * L4 * math.sin(math.radians(20))
    s.text(tx + 12, ty + 5, 'TCP', GREEN, 14, bold=True)
    s.text((wx + tx) / 2 + 6, (wy + ty) / 2 + 20, 'L₄', ORANGE, 14, bold=True)
    s.text(560, 60, '1. Суставы θ₁–θ₃', BLUE, 14, 'middle', True); s.text(560, 79, PW().replace('p<', 'ставят центр кисти в p<'), MUTED, 13, 'middle')
    s.text(560, 290, '2. Суставы θ₄–θ₆', ORANGE, 14, 'middle', True); s.text(560, 309, PW('&#160;на месте').replace('p<', 'поворачивают инструмент, p<'), MUTED, 13, 'middle')
    return s


FIG['ik-decoupling'] = (ik_decoupling(), 'Развязка: при любых $\\theta_4, \\theta_5, \\theta_6$ центр кисти $\\mathbf{p}_w$ остаётся на месте, '
                        'а TCP движется по сфере радиуса $L_4$ вокруг него.')


def ik_triangle():
    s = Svg(720, 450, 'Треугольник плечо, локоть, центр кисти')
    k = 1.75; ox, oy = 230, 250
    r, z = 140., 30.; D = math.hypot(r, z)
    c3 = (D * D - L2 * L2 - L3 * L3) / (2 * L2 * L3)
    W = (ox + k * r, oy - k * z)
    els = []
    for sg in (-1, 1):
        t3 = sg * math.acos(c3); t2 = math.atan2(z, r) - math.atan2(L3 * math.sin(t3), L2 + L3 * c3)
        els.append((ox + k * L2 * math.cos(t2), oy - k * L2 * math.sin(t2), t2, t3))
    s.line(40, oy, 690, oy, '#2a3140', 1.3)
    s.circle(ox, oy, k * L2, 'none', BLUE, 1.2, '5 5', .55); s.circle(*W, k * L3, 'none', PURPLE, 1.2, '5 5', .55)
    ux, uy, t2, t3 = els[0]; dx, dy = els[1][:2]
    s.poly([(ox, oy), (dx, dy), W], '#6c7689', 4)
    s.poly([(ox, oy), (ux, uy), W], TEXT, 6)
    s.line(ox, oy, *W, GREEN, 1.8, '6 4')
    s.line(ux, uy, ux + 80 * math.cos(t2), uy - 80 * math.sin(t2), DIM, 1.2, '4 4')
    s.line(W[0], W[1], W[0], oy, DIM, 1.2, '4 4')
    s.arc(ox, oy, 66, 0, math.degrees(t2)); s.arc(ux, uy, 50, math.degrees(t2), math.degrees(t2 + t3))
    for x, y in ((ox, oy), (ux, uy)):
        s.circle(x, y, 8, PANEL, BLUE, 3)
    s.circle(dx, dy, 6, PANEL, '#6c7689', 2.5); s.circle(*W, 7, RED)
    s.text(ox - 14, oy + 22, 'плечо', MUTED, 13, 'end')
    s.text(ux - 4, uy - 16, 'локоть вверх', TEXT, 14, 'end', True); s.text(dx, dy + 24, 'локоть вниз', MUTED, 13, 'middle')
    s.text(W[0] + 14, W[1] - 6, PW(), RED, 15, bold=True)
    s.text((ox + ux) / 2 - 12, (oy + uy) / 2, 'L₂', TEXT, 15, 'end', True); s.text((ux + W[0]) / 2 + 12, (uy + W[1]) / 2 - 6, 'L₃', TEXT, 15, bold=True)
    s.text((ox + W[0]) / 2 + 26, (oy + W[1]) / 2 - 12, 'D', GREEN, 15, 'middle', True)
    s.text(ox + 66, oy - 38, 'θ₂', ORANGE, 16, bold=True); s.text(ux + 58, uy - 8, 'θ₃', ORANGE, 16, bold=True)
    s.dim(ox, oy, W[0], oy, sub('r', 'w'), 38); s.dim(W[0], W[1], W[0], oy, sub("z′", "w"), -34, tx=20, ty=2, rot=False)
    s.text(ox - k * L2 * .78, oy + k * L2 * .78 + 4, 'радиус L₂', BLUE, 13, 'end')
    s.text(W[0] + k * L3 * .72, W[1] + k * L3 * .8, 'радиус L₃', PURPLE, 13)
    return s


FIG['ik-triangle'] = (ik_triangle(), 'Локоть лежит на пересечении двух окружностей. Рисунок построен для $r_w = 140$, $z_w\' = 30$ мм: '
                      '$D \\approx 143$ мм, $\\theta_3 \\approx \\mp 88.7°$.')


def workspace():
    """Зона в плоскости руки (θ4 = 0) из реальных лимитов; контур — по сетке 4 мм."""
    g = 4; N = 150; x0, z0 = -280, -100
    occ = np.zeros((N, N), bool); flat = np.zeros((N, N), bool)
    R = np.radians
    t2 = R(np.arange(-20, 90.01, .5)); t3 = R(np.arange(-90, 90.01, .5))
    A, B = np.meshgrid(t2, t3, indexing='ij')
    wx = L2 * np.cos(A) + L3 * np.cos(A + B); wz = L1 + L2 * np.sin(A) + L3 * np.sin(A + B)
    def mark(m, x, z, ok):
        ok = ok & (z >= 0) & (wz >= 0)
        i, j = ((x[ok] - x0) / g).astype(int), ((z[ok] - z0) / g).astype(int); m[i, j] = True
    for d in np.arange(-90, 90.01, 1):
        p = A + B + R(d); mark(occ, wx + L4 * np.cos(p), wz + L4 * np.sin(p), np.ones_like(A, bool))
    mark(flat, wx + L4, wz, np.abs(A + B) <= R(90) + 1e-9)
    s = Svg(720, 440, 'Рабочая зона в вертикальной плоскости')
    k = 1.02; ox, oy = 330, 390
    X = lambda x: ox + k * x; Z = lambda z: oy - k * z
    def region(m, fill, c):
        loops = []
        q = np.pad(m, 1); segs = {}
        for i in range(1, N + 1):
            for j in range(1, N + 1):
                if q[i, j]:
                    for nb, a, b in (((i, j - 1), (i, j), (i + 1, j)), ((i + 1, j), (i + 1, j), (i + 1, j + 1)),
                                     ((i, j + 1), (i + 1, j + 1), (i, j + 1)), ((i - 1, j), (i, j + 1), (i, j))):
                        if not q[nb]:
                            segs.setdefault(a, []).append(b)
        while segs:
            a = next(iter(segs)); loop = [a]
            while segs.get(loop[-1]):
                nx = segs[loop[-1]].pop()
                if not segs[loop[-1]]:
                    del segs[loop[-1]]
                loop.append(nx)
                if nx == a:
                    break
            if len(loop) < 24:
                continue
            P_ = np.array(loop[:-1], float); w = 5
            P_ = sum(np.roll(P_, t, 0) for t in range(-w, w + 1)) / (2 * w + 1)
            loops.append('M' + ' L'.join(f'{n(X(x0 + (u - 1) * g))} {n(min(oy, Z(z0 + (v - 1) * g)))}' for u, v in P_[::3]) + ' Z')
        s.add(f'<path d="{" ".join(loops)}" fill="{fill}" fill-rule="evenodd" stroke="{c}" stroke-width="1.6"/>')
    region(occ, 'rgba(110,168,255,0.16)', BLUE); region(flat, 'rgba(124,224,165,0.22)', GREEN)
    s.line(40, oy, 690, oy, MUTED, 1.5); s.text(684, oy + 20, 'стол', MUTED, 13, 'end')
    q2, q3 = R(53.65), R(-88.71)
    e = (L2 * math.cos(q2), L1 + L2 * math.sin(q2)); w = (e[0] + L3 * math.cos(q2 + q3), e[1] + L3 * math.sin(q2 + q3))
    s.line(X(0), oy, X(0), Z(L1), '#8b9ab8', 9)
    s.poly([(X(0), Z(L1)), (X(e[0]), Z(e[1])), (X(w[0]), Z(w[1])), (X(w[0] + L4), Z(w[1]))], TEXT, 5)
    for p in ((0, L1), e, w):
        s.circle(X(p[0]), Z(p[1]), 6, PANEL, BLUE, 2.5)
    s.circle(X(w[0] + L4), Z(w[1]), 5, ORANGE)
    s.text(X(w[0] + L4) + 8, Z(w[1]) + 5, 'TCP', ORANGE, 13, bold=True)
    s.arrow(X(0), Z(L1), X(260 * math.cos(R(100))), Z(L1 + 260 * math.sin(R(100))), DIM, 1.2, 8)
    s.text(X(-45), Z(L1 + 190), '260 мм', TEXT, 13, 'end')
    s.text(X(-165), Z(105), 'TCP достижим хотя бы', BLUE, 14, 'middle', True); s.text(X(-165), Z(105) + 18, 'при одном наклоне', BLUE, 14, 'middle', True)
    s.text(X(262), Z(215), 'инструмент', GREEN, 14, 'start', True); s.text(X(262), Z(215) + 18, 'горизонтален', GREEN, 14, 'start', True)
    return s, occ, flat


ws, occ, flat = workspace()
FIG['workspace'] = (ws, 'Рабочая зона в вертикальной плоскости руки, посчитанная по лимитам суставов ($\\theta_2$ от −20° до 90°, остальные ±90°). '
                    'Требование к ориентации уменьшает зону: зелёная область — точки, где схват можно держать горизонтально.')
