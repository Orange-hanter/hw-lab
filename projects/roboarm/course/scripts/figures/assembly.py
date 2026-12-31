"""Нагрузки, компоновки, чертежи деталей (размеры из assets/arm-3d.mjs), проводка."""
from svg import *

FIG = {}
M = ROBOT['massesKg']; DR = ROBOT['forearmRollOffsetMm'] / 1000; G = 9.81
sub = lambda a, b: f'{a}<tspan dy="4" font-size="75%">{b}</tspan>'


def torques(pay):
    l2, l3, l4 = .105, .095, .060
    tcp = M['gripper'] + pay
    A = M['upperArm'] * l2 / 2 + (M['forearm'] + M['forearmRoll'] + M['wrist'] + tcp) * l2
    B = M['forearm'] * l3 / 2 + M['forearmRoll'] * DR + (M['wrist'] + tcp) * l3
    C = M['wrist'] * l4 / 2 + tcp * l4
    return G * (A + B + C), G * (B + C), G * C, G * C


def gravity_share():
    s = Svg(720, 330, 'Доля пикового момента серво, занятая гравитацией')
    joints = ROBOT['joints'][1:5]
    names = [(f"θ{'₂₃₄₅'[i]} {j['name']}", j['servo']) for i, j in enumerate(joints)]
    spec = [ROBOT['servos'][j['servo']] for j in joints]
    peak = [m['stallTorqueKgCm'] * 0.0980665 * min(1, ROBOT['supplyVoltage'] / m['ratedVoltage']) for m in spec]
    x0, x1 = 230, 680; X = lambda v: x0 + (x1 - x0) * v
    y0 = 66
    for v in (0, .25, .5, .75, 1):
        s.line(X(v), y0 - 16, X(v), y0 + 212, '#2a3140', 1)
        s.text(X(v), y0 + 230, f'{int(v * 100)}%', MUTED, 12, 'middle')
    s.line(X(.5), y0 - 16, X(.5), y0 + 212, RED, 1.6, '5 4')
    s.text(X(.5) + 8, y0 + 206, 'запас 2×', RED, 13, bold=True)
    a, b = torques(.2), torques(.15)
    for i, (nm, sv) in enumerate(names):
        y = y0 + i * 52
        s.text(x0 - 12, y + 12, nm, TEXT, 13, 'end'); s.text(x0 - 12, y + 28, sv, MUTED, 12, 'end')
        for k, (t, c) in enumerate(((a, BLUE), (b, '#56658a'))):
            v = t[i] / peak[i]
            s.rect(X(0), y + k * 18, X(v) - X(0), 15, c, 'none', 0, 2)
            s.text(X(v) + 8, y + 12 + k * 18, f'{v * 100:.0f}% · {t[i]:.2f} Н·м'.replace('.', ','), TEXT if k == 0 else MUTED, 12)
    s.rect(x0, 18, 12, 12, BLUE, 'none', 0, 2); s.text(x0 + 18, 29, 'груз 200 г', TEXT, 13)
    s.rect(x0 + 110, 18, 12, 12, '#56658a', 'none', 0, 2); s.text(x0 + 128, 29, 'груз 150 г', MUTED, 13)
    return s


FIG['gravity-share'] = (gravity_share(), 'Какую часть пикового момента серво при 6 В занимает удержание веса. Для $\\theta_4$ взята его худшая поза '
                        '($\\theta_4 = \\theta_5 = 90°$), для остальных — вытянутая горизонтально рука.')


def motors_worst():
    s = Svg(760, 360, 'Силы тяжести на вытянутой горизонтально руке')
    k = 2150; ox, oy = 100, 120; X = lambda m: ox + k * m
    s.rect(ox - 42, oy + 42, 84, 60, '#34405c', '#8b9ab8', 1.3, 4); s.line(ox, oy, ox, oy + 42, '#8b9ab8', 14)
    s.line(20, oy + 102, 170, oy + 102, '#2a3140', 1.5)
    s.line(ox, oy, X(.26), oy, '#56658a', 9)
    for m, nm in ((0, 'θ₂'), (.105, 'θ₃'), (.200, 'θ₅')):
        s.circle(X(m), oy, 11, PANEL, BLUE, 3); s.text(X(m), oy - 20, nm, BLUE, 14, 'middle', True)
    s.circle(X(.26), oy, 6, GREEN); s.text(X(.26) + 4, oy - 20, 'TCP', GREEN, 14, 'middle', True)
    rows = [(.0525, 'upperArm', 'плечо', 0), (.105 + DR, 'forearmRoll', 'серво θ₄', 1), (.1525, 'forearm', 'предплечье', 0), (.230, 'wrist', 'кисть', 0)]
    for d, key, nm, low in rows:
        L = 26 + 300 * M[key]
        s.arrow(X(d), oy + 6, X(d), oy + 6 + L, RED, 2.4, 9)
        ty = oy + 6 + L + 18
        a = 'end' if key == 'forearmRoll' else 'start' if key == 'forearm' else 'middle'
        s.text(X(d) + (4 if a == 'end' else -4 if a == 'start' else 0), ty, nm, MUTED, 12, a)
        s.text(X(d) + (4 if a == 'end' else -4 if a == 'start' else 0), ty + 16, f'{M[key] * 1000:.0f} г', TEXT, 13, a, True)
    L = 26 + 300 * (M['gripper'] + M['payloadMax'])
    s.arrow(X(.26), oy + 8, X(.26), oy + 8 + L, RED, 3.4, 11)
    s.text(X(.26), oy + L + 28, 'схват + груз', MUTED, 12, 'middle')
    s.text(X(.26), oy + L + 44, f"{(M['gripper'] + M['payloadMax']) * 1000:.0f} г", TEXT, 13, 'middle', True)
    s.dim(ox, 312, X(.105), 312, 'L₂ = 105 мм'); s.dim(X(.105), 312, X(.2), 312, 'L₃ = 95 мм'); s.dim(X(.2), 312, X(.26), 312, 'L₄ = 60 мм')
    s.dim(ox, 344, X(.26), 344, 'плечо силы груза: 260 мм')
    for m in (0, .105, .2, .26):
        s.line(X(m), 306, X(m), 318, DIM, 1)
    s.arc(ox, oy, 40, 205, 130, RED, 2, 9); s.text(ox - 40, oy - 34, '1,24 Н·м', RED, 14, 'middle', True)
    return s


FIG['motors-worst'] = (motors_worst(), 'Худший случай для плеча: рука вытянута горизонтально. Длина красной стрелки растёт с массой узла; '
                       'дальние массы дают больший момент, потому что умножаются на большее расстояние.')


def variant(kind):
    s = Svg(300, 230, {'a': 'Серво в каждом суставе', 'b': 'Параллелограмм', 'c': 'Ремень к локтю'}[kind])
    ox, oy = 78, 142; k = .92
    a, b = math.radians(62), math.radians(-12)
    e = (ox + k * 105 * math.cos(a), oy - k * 105 * math.sin(a)); w = (e[0] + k * 95 * math.cos(b), e[1] - k * 95 * math.sin(b))
    g = (w[0] + 4, w[1] + 48)
    s.line(14, 205, 286, 205, '#2a3140', 1.5)
    s.rect(ox - 34, 172, 68, 33, '#34405c', '#8b9ab8', 1.2, 4); s.line(ox, 172, ox, oy, '#8b9ab8', 10)
    def servo(x, y, txt, lx, ly, an='start', c=ORANGE, r=9):
        s.rect(x - r, y - r * .8, 2 * r, r * 1.6, '#3b2c1a', c, 1.6, 3); s.text(lx, ly, txt, c, 13, an, True)
    if kind == 'b':
        p = 26
        A2 = (ox - p * .94, oy + 9); B2 = (e[0] - p * .94, e[1] + 9)
        s.poly([(ox, oy), A2, B2, e], GREEN, 2.2)
    if kind == 'c':
        nx, ny = 8 * math.sin(a), 8 * math.cos(a)
        for q in (1, -1):
            s.line(ox + q * nx, oy + q * ny, e[0] + q * nx, e[1] + q * ny, GREEN, 2.2)
    s.poly([(ox, oy), e, w, g], TEXT, 5)
    for x, y in ((ox, oy), e, w):
        s.circle(x, y, 7, PANEL, BLUE, 2.5)
    s.poly([(g[0] - 8, g[1] + 12), (g[0] - 8, g[1]), (g[0] + 8, g[1]), (g[0] + 8, g[1] + 12)], '#c8d1e3', 2.5)
    servo(ox, 188, 'θ₁', ox + 40, 193)
    servo(ox, oy, 'θ₂', ox + 16, oy + 12)
    if kind == 'a':
        servo(*e, 'θ₃', e[0] - 14, e[1] - 8, 'end')
    elif kind == 'b':
        servo(A2[0], A2[1], 'θ₃', A2[0] - 14, A2[1] + 5, 'end'); s.circle(*B2, 4, GREEN)
        s.text(e[0] + 2, e[1] - 16, 'пассивный шарнир', MUTED, 12, 'middle')
        s.text(e[0] - 48, (oy + e[1]) / 2 - 8, 'штанга', GREEN, 13, 'end')
    else:
        s.circle(ox, oy, 11, 'none', GREEN, 2); s.circle(*e, 11, PANEL, GREEN, 2)
        servo(ox - 30, oy + 4, 'θ₃', ox - 46, oy + 9, 'end')
        s.line(ox - 20, oy + 2, ox - 11, oy, ORANGE, 2)
        s.text((ox + e[0]) / 2 - 20, (oy + e[1]) / 2 - 8, 'ремень GT2', GREEN, 13, 'end')
    if kind != 'b':
        m = (e[0] * .55 + w[0] * .45, e[1] * .55 + w[1] * .45)
        servo(*m, 'θ₄', m[0], m[1] - 14, 'middle')
    servo(*w, 'θ₅' if kind != 'b' else 'наклон', w[0] + 14, w[1] - 4)
    if kind != 'b':
        servo(w[0] + 2, w[1] + 26, 'θ₆', w[0] + 18, w[1] + 32, r=7)
    s.text(150, 224, {'a': 'все серво едут вместе с рукой', 'b': 'θ₂ и θ₃ стоят у основания', 'c': 'серво локтя стоит на турели'}[kind], MUTED, 12, 'middle')
    return s


for v in 'abc':
    FIG['variant-' + v] = (variant(v), None)

# ------------------------------------------------------------------ чертежи
OL, FA, FB = TEXT, 'rgba(110,168,255,0.10)', 'rgba(255,184,107,0.12)'


class Draw(Svg):
    def __init__(s, w, h, label):
        super().__init__(w, h, label, 'diagram')

    def at(s, x, y, k):
        s.ox, s.oy, s.k = x, y, k; return s

    def p(s, x, y):
        return s.ox + s.k * x, s.oy - s.k * y

    def P(s, pts, fill=FA, c=OL, w=1.6, close=True, dash=None):
        s.poly([s.p(*q) for q in pts], c, w, fill, close, dash)

    def R(s, x1, y1, x2, y2, fill=FA, c=OL, w=1.6, dash=None, rx=0):
        (a, b), (d, e) = s.p(min(x1, x2), max(y1, y2)), s.p(max(x1, x2), min(y1, y2))
        s.rect(a, b, d - a, e - b, fill, c, w, rx * s.k, dash)

    def H(s, x1, y1, x2, y2, c=MUTED):
        s.R(x1, y1, x2, y2, 'none', c, 1, '5 3')

    def C(s, x, y, r, fill='none', c=OL, w=1.6, dash=None):
        s.circle(*s.p(x, y), r * s.k, fill, c, w, dash)

    def cl(s, x1, y1, x2, y2):
        s.line(*s.p(x1, y1), *s.p(x2, y2), DIM, 1, '9 3 2 3')

    def D(s, x1, y1, x2, y2, txt, off, **k):
        s.dim(*s.p(x1, y1), *s.p(x2, y2), txt, off, **k)

    def T(s, x, y, t):
        s.text(x, y, t, BLUE, 14, 'middle', True)

    def N(s, x, y, tx, ty, t, a='start', c=ORANGE):
        px, py = s.p(x, y)
        s.line(px, py, tx + (-5 if a == 'start' else 5), ty - 4, DIM, 1); s.circle(px, py, 2, c); s.text(tx, ty, t, c, 12.5, a)


def tangent(L, r0, r1, k=18):
    """Контур щеки: две дуги и общие касательные."""
    b = math.acos((r0 - r1) / L)
    a = [(r0 * math.cos(t), r0 * math.sin(t)) for t in np.linspace(b, 2 * math.pi - b, k)]
    c = [(L + r1 * math.cos(t), r1 * math.sin(t)) for t in np.linspace(-b, b, k)]
    return a + c


def draw_base():
    s = Draw(760, 330, 'Базовая платформа: вид спереди и сверху')
    s.T(190, 26, 'вид спереди'); s.at(190, 250, 2.1)
    s.R(-50, 1, 50, 50, rx=2); s.R(-24, 50, 24, 57, FB)
    for x in (-38, 38):
        s.R(x - 6, 0, x + 6, 1.2, '#34405c')
    s.H(-46, 5, 46, 46); s.H(-11, 46, 11, 57); s.cl(0, -5, 0, 68)
    s.D(-50, 0, 50, 0, '100', 26); s.D(-50, 57, -50, 0, '57', 26); s.D(-24, 57, 24, 57, 'Ø48', -16)
    s.N(11, 53, 272, 100, 'гнездо 608ZZ, Ø22 × 7')
    s.T(570, 26, 'вид сверху'); s.at(570, 165, 2.1)
    s.R(-50, -50, 50, 50, rx=12); s.R(-46, -46, 46, 46, 'none', MUTED, 1, '5 3', 9)
    s.C(0, 0, 24, FB); s.C(0, 0, 11, BG)
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2; s.C(36 * math.cos(a), 36 * math.sin(a), 1.8, BG, w=1.2)
    s.C(0, 0, 36, 'none', DIM, 1, '9 3 2 3'); s.cl(-56, 0, 56, 0); s.cl(0, -56, 0, 56)
    s.D(-50, -50, 50, -50, '100', 26); s.D(-50, 50, -50, -50, '100', 22)
    s.N(36 * .707, 36 * .707, 690, 78, '4 × M3'); s.text(690, 94, 'на Ø72', ORANGE, 12.5)
    s.N(45, -45, 690, 290, 'R12'); s.text(690, 306, 'стенка 4', ORANGE, 12.5)
    return s


FIG['draw-base'] = (draw_base(), 'Базовая платформа 100×57×100. Внутри — серво $\\theta_1$ и электроника, сверху — гнездо подшипника базы.')


def draw_turret():
    s = Draw(760, 330, 'Турель плеча: вид сбоку и вдоль руки')
    s.T(190, 26, 'вид сбоку'); s.at(190, 262, 3.2)
    s.R(-32, 0, 32, 5)
    b = L1 - 57.5
    arc = [(14 * math.cos(t), b + 14 * math.sin(t)) for t in np.linspace(0, math.pi, 20)]
    s.P([(-20, 5), (20, 5)] + arc); s.C(0, b, 11, BG); s.C(0, b, 4, 'none', MUTED, 1.2)
    s.cl(0, -4, 0, 52); s.cl(-22, b, 22, b)
    s.D(-32, 0, 32, 0, 'Ø64', 24); s.D(32, 0, 32, b, '32,5', 30); s.D(-20, 5, -20, b + 14, '41,5', -34)
    s.N(11 * .75, b + 11 * .66, 262, 66, 'Ø22 под 608ZZ'); s.N(-14 * .7, b + 14 * .7, 92, 78, 'R14', 'end')
    s.T(560, 26, 'вид вдоль руки'); s.at(560, 262, 3.2)
    s.R(-32, 0, 32, 5)
    for z in (-25, 25):
        s.R(z - 2, 5, z + 2, b + 14); s.line(*s.p(z - 2, b + 11), *s.p(z + 2, b + 11), MUTED, 1, '4 2'); s.line(*s.p(z - 2, b - 11), *s.p(z + 2, b - 11), MUTED, 1, '4 2')
    s.H(-18, b - 30.5 + 1, 20, b + 9, ORANGE); s.cl(-40, b, 40, b); s.cl(0, -4, 0, 52)
    s.D(-23, 0, 23, 0, '46 в свету', 24); s.D(23, b + 14, 27, b + 14, '4', -14)
    s.text(560, 172, 'серво θ₂', ORANGE, 13, 'middle')
    s.text(*[v + d for v, d in zip(s.p(41, b), (2, 4))], 'ось θ₂', BLUE, 13)
    return s


FIG['draw-turret'] = (draw_turret(), 'Турель 64×47×64. Ось плеча проходит на 32,5 мм выше низа диска; диск стоит на высоте 57,5 мм, вместе это $L_1 = 90$ мм.')


def draw_upper():
    s = Draw(760, 400, 'Плечевой сегмент: вид сбоку и сверху')
    s.T(380, 24, 'вид сбоку'); s.at(170, 112, 3.4)
    s.P(tangent(L2, 16, 14)); s.C(0, 0, 4, BG); s.C(L2, 0, 4, BG)
    sl = [(30 + 6 * math.cos(t), 6 * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 12)] + [(79 + 6 * math.cos(t), 6 * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 12)]
    s.P(sl, BG); s.H(65, -11, 69, 11); s.cl(-22, 0, 126, 0); s.cl(0, -20, 0, 20); s.cl(L2, -18, L2, 18)
    s.D(0, -16, L2, -16, 'L₂ = 105', 20)
    s.N(-16 * .7, 16 * .7, 98, 60, 'R16', 'end'); s.N(L2 + 14 * .7, 14 * .7, 592, 60, 'R14')
    s.N(2.8, -2.8, 100, 176, 'Ø8 — вал', 'end'); s.N(54, 6, 300, 52, 'окно 61 × 12', 'middle')
    s.T(380, 216, 'вид сверху'); s.at(170, 306, 1.85 if False else 3.4 * .62)
    k = s.k
    for z in (-32, 32):
        s.R(-16, z - 2, L2 + 14, z + 2)
    s.R(65, -30, 69, 30); s.R(44, -30, 66, 30, 'none', MUTED, 1, '5 3')
    s.H(75, -18, 115, 20, ORANGE); s.cl(0, -40, 0, 40); s.cl(L2, -40, L2, 40)
    s.D(L2 + 14, 34, L2 + 14, -34, '68', -30); s.D(-16, 30, -16, -30, '60 в свету', 26)
    s.N(100, 10, 470, 290, 'серво θ₃'); s.N(67, 24, 470, 262, 'перемычка 4 мм', c=MUTED)
    s.N(-8, 32, 92, 246, 'щека 4 мм', 'end', MUTED)
    return s


FIG['draw-upper'] = (draw_upper(), 'Плечевой сегмент: две щеки по 4 мм с перемычкой. Щёки проходят снаружи турели, между ними на дальнем конце стоит серво локтя.')


def draw_forearm():
    s = Draw(820, 390, 'Предплечье: корпус и поворотная часть')
    s.T(330, 26, 'вид сбоку, без передней стенки лотка'); s.at(90, 190, 4.6)
    # корпус
    lug = [(13 * math.cos(t), 13 * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 20)] + [(17, -12), (17, 12)]
    s.P(lug); s.C(0, 0, 11, BG); s.C(0, 0, 4, 'none', MUTED, 1.2)
    s.R(17, -12, 20, 12); s.R(20, -14.5, 61, -11.5); s.R(56.5, 16, 65.5, 21); s.R(56.5, -21, 65.5, -16)
    s.P([(48, -14.5), (56.5, -14.5), (56.5, -21)], FA)
    # поворотная часть
    s.R(57.5, -9.6, 65.5, 9.6, FB, ORANGE); s.R(65.5, -20, 68.5, 20, FB, ORANGE)
    s.R(68.5, 10, 97, 13, FB, ORANGE); s.R(68.5, -13, 97, -10, FB, ORANGE)
    # подшипник, серво
    for q in (1, -1):
        s.R(58, q * 10, 65, q * 16, '#3a4763', '#c8d1e3', 1.2)
    s.H(20.5, -10, 57, 10, BLUE); s.H(75, -10, 105, 10, ORANGE)
    s.C(L3, 0, 4, BG, ORANGE); s.cl(-18, 0, 116, 0); s.cl(0, -28, 0, 28); s.cl(L3, -28, L3, 28)
    s.D(0, -21, L3, -21, 'L₃ = 95', 66); s.D(0, 21, 61.5, 21, '61,5', -22)
    s.text(*s.p(38, -2), 'серво θ₄', BLUE, 13, 'middle'); s.text(*s.p(83, 3), 'θ₅', ORANGE, 13, 'middle')
    s.N(61.5, 13, 420, 62, '6804ZZ, 20×32×7', c='#c8d1e3'); s.N(67, -17, 420, 330, 'фланец Ø40 × 3')
    s.N(61, -20, 280, 330, 'гнездо Ø32, снаружи Ø42', 'end', BLUE); s.N(-8, 8, 60, 100, 'R13', 'middle', BLUE)
    s.T(715, 26, 'вилка сверху'); s.at(690, 190, 2.6)
    for z in (-26, 26):
        s.R(-13, z - 2, 17, z + 2)
    s.R(17, -28, 20, 28); s.R(20, -14, 34, -11, 'none', MUTED, 1, '5 3'); s.R(20, 11, 34, 14, 'none', MUTED, 1, '5 3')
    s.cl(0, -34, 0, 34); s.D(20, 28, 20, -28, '56', -46); s.D(-13, 24, -13, -24, '48 в свету', 14)
    return s


FIG['draw-forearm'] = (draw_forearm(), 'Предплечье в сборе. Синяя часть — корпус с вилкой локтя и серво $\\theta_4$, оранжевая вращается вместе с кистью. '
                       'Наружное кольцо 6804ZZ сидит в корпусе, внутреннее — на втулке фланца.')


def draw_tool():
    s = Draw(760, 350, 'Кисть и схват: вид сверху и сбоку')
    s.T(210, 26, 'вид сверху'); s.at(80, 180, 4)
    for z in (-26, 26):
        s.R(-12, z - 1.5, 15, z + 1.5)
    s.R(15, -27.5, 18, 27.5)
    for z in (-8, 8):
        s.R(18, z - 1.25, 36, z + 1.25)
    s.H(18, -6, 41, 6, BLUE); s.R(45, -22, 48, 22, FB, ORANGE)
    for q in (1, -1):
        s.R(47, q * 14, 54, q * 19, '#3a4763', '#c8d1e3', 1.2); s.R(50, q * 14, 66, q * 17.5, '#3a4763', '#c8d1e3', 1.2)
        s.R(55, q * 12.5, 66, q * 14, '#5b2f33', RED, 1)
    s.C(L4, 0, 1.1, GREEN, GREEN); s.cl(-18, 0, 76, 0); s.cl(0, -36, 0, 36)
    s.D(0, -28, L4, -28, 'L₄ = 60', 28); s.D(66, 12.5, 66, -12.5, '25', -18); s.D(-12, 24.5, -12, -24.5, '49 в свету', 14)
    s.text(*s.p(29.5, -1.2), 'θ₆', BLUE, 13, 'middle'); s.N(L4, 0, 352, 226, 'TCP', c=GREEN)
    s.N(46.5, 20, 300, 74, 'пластина схвата', 'start'); s.N(6, 26, 104, 62, 'вилка на оси θ₅', 'start', BLUE)
    s.T(580, 26, 'вид сбоку'); s.at(480, 180, 3.4)
    lug = [(12 * math.cos(t), 12 * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 20)] + [(15, -11), (15, 11)]
    s.P(lug); s.C(0, 0, 4, BG); s.R(15, -11, 18, 11); s.R(18, -7, 36, 7); s.H(18, -6, 41, 6, BLUE)
    s.R(45, -10, 48, 10, FB, ORANGE); s.R(47, 8.5, 61, 11.5, FB, ORANGE); s.H(42.5, 13, 65.5, 25, ORANGE)
    s.R(50, -5, 66, 5, '#3a4763', '#c8d1e3', 1.2); s.C(L4, 0, 1.1, GREEN, GREEN)
    s.cl(-18, 0, 76, 0); s.cl(0, -20, 0, 20)
    s.D(0, -12, L4, -12, 'L₄ = 60', 30); s.N(56, 20, 640, 70, 'MG90S схвата'); s.N(58, -4, 700, 262, 'губки', 'middle', '#c8d1e3')
    s.N(-8, 8, 450, 110, 'R12', 'middle', BLUE)
    return s


FIG['draw-tool'] = (draw_tool(), 'Кисть и схват. Синяя часть наклоняется вокруг $\\theta_5$, оранжевая пластина с губками вращается вокруг $\\theta_6$. '
                    'Раскрытие губок — 25 мм.')


def wiring():
    s = Svg(830, 480, 'Электрическая схема RoboArm')
    def block(x, y, w, h, c, title, lines):
        s.rect(x, y, w, h, PANEL, c, 1.8, 6); s.text(x + w / 2, y + 22, title, c, 14, 'middle', True, False)
        for i, l in enumerate(lines):
            s.text(x + w / 2, y + 41 + i * 17, l, MUTED, 12, 'middle', halo=False)
    block(20, 28, 140, 62, TEXT, 'БП 12 В / 8 А', ['сетевой'])
    block(215, 28, 150, 62, ORANGE, 'Модуль 12 → 6 В', ['от 12 А длительно'])
    block(420, 28, 150, 62, TEXT, 'Выключатель', ['предохранитель 15 А'])
    block(636, 28, 150, 62, RED, 'Колодка 6 В', ['4700 мкФ'])
    block(20, 190, 140, 62, ORANGE, 'LM2596', ['12 → 5 В'])
    block(215, 190, 150, 100, BLUE, 'ESP32', ['SDA — GPIO21', 'SCL — GPIO22', '3,3 В → VCC драйвера'])
    block(440, 176, 130, 114, GREEN, 'PCA9685', ['адрес 0x40', '50 Гц', 'VCC — 3,3 В', 'V+ не подключён'])
    ys = [130 + i * 44 for i in range(7)]
    rows = [(f"CH{j['channel']} · θ{'₁₂₃₄₅₆'[i]} · {j['servo']}") for i, j in enumerate(ROBOT['joints'])]
    rows.append(f"CH{ROBOT['gripper']['channel']} · схват · {ROBOT['gripper']['servo']}")
    # питание
    s.arrow(160, 59, 213, 59, RED, 2.6, 9); s.text(187, 50, '12 В', RED, 13, 'middle')
    s.arrow(365, 59, 418, 59, RED, 3.2, 10); s.text(391, 50, '6 В', RED, 13, 'middle')
    s.arrow(570, 59, 634, 59, RED, 3.2, 10); s.text(602, 50, 'AWG14', RED, 13, 'middle')
    s.arrow(90, 90, 90, 188, RED, 1.8, 8); s.text(99, 144, '12 В', RED, 13)
    s.arrow(160, 221, 213, 221, RED, 1.8, 8); s.text(187, 212, '5 В', RED, 13, 'middle')
    s.poly([(786, 59), (812, 59), (812, ys[-1])], RED, 2.6)
    # сигналы
    for y, t in ((222, 'SDA'), (250, 'SCL')):
        s.arrow(365, y, 438, y, BLUE, 1.8, 8, both=t == 'SDA'); s.text(402, y - 7, t, BLUE, 12.5, 'middle')
    s.line(570, 233, 612, 233, PURPLE, 1.8); s.line(612, ys[0], 612, ys[-1], PURPLE, 1.8)
    s.text(602, ys[0] + 5, 'PWM, 7 каналов', PURPLE, 13, 'end')
    for y, r in zip(ys, rows):
        s.rect(636, y - 16, 150, 32, PANEL, PURPLE, 1.4, 5); s.text(711, y + 5, r, TEXT, 12.5, 'middle', halo=False)
        s.arrow(612, y, 634, y, PURPLE, 1.8, 7); s.arrow(812, y, 788, y, RED, 1.8, 7)
    # земля
    s.line(20, 442, 711, 442, GREEN, 3)
    for x, y in ((90, 252), (290, 290), (505, 290), (711, ys[-1] + 16)):
        s.line(x, y, x, 442, GREEN, 1.8); s.circle(x, 442, 4, GREEN)
    s.poly([(20, 59), (8, 59), (8, 442), (20, 442)], GREEN, 1.8)
    s.text(380, 466, 'GND — общая шина, AWG14', GREEN, 13, 'middle')
    return s


FIG['wiring'] = (wiring(), 'Блок-схема электроники. Серво получают $+6$ В с колодки, от PCA9685 к ним идёт только сигнал. '
                 'I²C — двупроводный (SDA и SCL), 400 кГц. Земля блока, обоих преобразователей, логики и серво общая.')
