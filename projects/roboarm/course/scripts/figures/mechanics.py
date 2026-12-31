"""Механика: приводы, кинематические пары, контуры, профили, подшипники."""
from svg import *

FIG = {}
sub = lambda a, b: f'{a}<tspan dy="4" font-size="75%">{b}</tspan>'
MET, HOUS, SHAFT = '#3a4763', '#27324a', '#56658a'
EDGE = '#c8d1e3'
pol = lambda cx, cy, r, d: (cx + r * math.cos(math.radians(d)), cy - r * math.sin(math.radians(d)))


def sector(s, cx, cy, r1, r2, a1, a2, fill, c, w=1.5):
    A = [pol(cx, cy, r2, a) for a in np.linspace(a1, a2, 24)] + [pol(cx, cy, r1, a) for a in np.linspace(a2, a1, 24)]
    s.poly(A, c, w, fill, True)


def note(s, x, y, tx, ty, t, t2=None, a='start', c=TEXT):
    s.line(x, y, tx + (-6 if a == 'start' else 6), ty - 4, DIM, 1); s.circle(x, y, 2.2, c)
    s.text(tx, ty, t, c, 13, a, True)
    for i, l in enumerate([t2] if isinstance(t2, str) else t2 or []):
        s.text(tx, ty + 16 * (i + 1), l, MUTED, 12, a)


def bsec(s, cx, cy, k, vert=False, D=22, d=8, B=7, c=BLUE):
    """Осевое сечение шарикового подшипника; vert — ось вертикальна."""
    ro, ri, w = D / 2, d / 2, B / 2; m = (ro + ri) / 2; t = (ro - ri) * .32; rb = (ro - ri) * .29
    def R(a1, r1, a2, r2, fill):
        if vert:
            s.rect(cx + k * min(r1, r2), cy + k * a1, k * abs(r2 - r1), k * (a2 - a1), fill, c, 1.3, 1)
        else:
            s.rect(cx + k * a1, cy + k * min(r1, r2), k * (a2 - a1), k * abs(r2 - r1), fill, c, 1.3, 1)
    for g in (1, -1):
        R(-w, g * (ro - t), w, g * ro, MET); R(-w, g * ri, w, g * (ri + t), MET)
        x, y = (cx + k * g * m, cy) if vert else (cx, cy + k * g * m)
        s.circle(x, y, rb * k, '#8fb6ff', c, 1.2)


# ------------------------------------------------------------ приводы
def dc_motor():
    s = Svg(720, 300, 'Принцип работы щёточного двигателя')
    cx, cy = 230, 150
    s.circle(cx, cy, 122, 'none', SHAFT, 7)
    sector(s, cx, cy, 78, 116, 130, 230, '#4a2a2f', RED); sector(s, cx, cy, 78, 116, -50, 50, '#22365a', BLUE)
    s.text(cx - 97, cy + 7, 'N', RED, 20, 'middle', True, False); s.text(cx + 97, cy + 7, 'S', BLUE, 20, 'middle', True, False)
    for y in (-34, 34):
        s.arrow(cx - 66, cy + y, cx + 66, cy + y, DIM, 1.2, 7)
    s.circle(cx, cy, 62, 'none', MUTED, 1.2, '4 4')
    s.line(cx - 50, cy, cx + 50, cy, ORANGE, 4)
    sector(s, cx, cy, 9, 19, 10, 170, '#b9793a', ORANGE, 1); sector(s, cx, cy, 9, 19, 190, 350, '#b9793a', ORANGE, 1)
    for g in (1, -1):
        s.rect(cx - 6, cy - 6 + g * 27, 12, 12, '#9aa3b2', TEXT, 1, 1)
        s.circle(cx + g * 50, cy, 10, PANEL, ORANGE, 2)
    s.line(cx - 57, cy - 7, cx - 43, cy + 7, ORANGE, 1.8); s.line(cx - 57, cy + 7, cx - 43, cy - 7, ORANGE, 1.8); s.circle(cx + 50, cy, 3, ORANGE)
    s.arrow(cx - 50, cy + 12, cx - 50, cy + 56, GREEN, 2.6, 10); s.arrow(cx + 50, cy - 12, cx + 50, cy - 56, GREEN, 2.6, 10)
    s.text(cx - 40, cy + 58, 'F', GREEN, 16, bold=True); s.text(cx + 40, cy - 46, 'F', GREEN, 16, 'end', True)
    note(s, cx + 53, cy + 3, 420, 210, 'Обмотка ротора', 'крест — ток от нас, точка — к нам', c=ORANGE)
    note(s, cx + 4, cy - 28, 420, 60, 'Щётки', 'подают напряжение +/−')
    note(s, cx + 15, cy - 11, 420, 110, 'Коллектор', 'переключает ток каждые пол-оборота', c=ORANGE)
    note(s, cx + 106, cy - 30, 420, 160, 'Магниты статора', 'поле направлено от N к S', c=BLUE)
    note(s, cx + 50, cy - 50, 420, 262, 'Сила на проводник', 'пара сил вращает ротор', c=GREEN)
    return s


FIG['act-dc'] = dc_motor()


def stepper():
    s = Svg(760, 270, 'Четыре полных шага двухфазного двигателя')
    seq = [('A+', 90, 'фаза A, ток +'), ('B+', 0, 'фаза B, ток +'), ('A−', -90, 'фаза A, ток −'), ('B−', 180, 'фаза B, ток −')]
    for i, (on, ang, t) in enumerate(seq):
        cx, cy = 100 + i * 187, 118
        s.circle(cx, cy, 72, 'none', SHAFT, 6)
        # при токе + полюс фазы намагничен как S и притягивает N ротора; противоположный — наоборот
        for nm, a in (('A', 90), ('B', 0), ("A'", 270), ("B'", 180)):
            act = nm[0] == on[0]
            near = (ang - a) % 360 == 0
            c = (BLUE if near else RED) if act else DIM
            p = [pol(cx, cy, r, a + d) for r, d in ((70, 11), (44, 17), (44, -17), (70, -11))]
            s.poly(p, c, 1.8, {'#6ea8ff': '#22365a', '#ff7a7a': '#4a2a2f'}.get(c, PANEL), True)
            x, y = pol(cx, cy, 57, a); s.text(x, y + 5, ('S' if near else 'N') if act else nm[0], c if act else MUTED, 13, 'middle', True, False)
        u = math.radians(ang); dx, dy = math.cos(u), -math.sin(u)
        for g, c, f in ((1, RED, '#7c3a40'), (-1, BLUE, '#2f4f86')):
            q = [(cx - dy * 9, cy + dx * 9), (cx + g * dx * 36 - dy * 9, cy + g * dy * 36 + dx * 9), (cx + g * dx * 36 + dy * 9, cy + g * dy * 36 - dx * 9), (cx + dy * 9, cy - dx * 9)]
            s.poly(q, c, 1.4, f, True); s.text(cx + g * dx * 25, cy + g * dy * 25 + 5, 'N' if g > 0 else 'S', TEXT, 13, 'middle', True, False)
        s.circle(cx, cy, 4, TEXT)
        s.text(cx, 222, f'шаг {i + 1}', TEXT, 14, 'middle', True); s.text(cx, 242, t, MUTED, 13, 'middle')
        if i < 3:
            s.arrow(cx + 82, cy, cx + 105, cy, MUTED, 1.6, 8)
    return s


FIG['act-stepper'] = stepper()


def hobby_servo():
    s = Svg(760, 300, 'Устройство хобби-серво')
    s.rect(120, 40, 500, 210, 'rgba(110,168,255,0.05)', SHAFT, 2, 10); s.text(136, 62, 'корпус серво', MUTED, 13)
    def b(x, y, w, h, t, t2, c):
        s.rect(x, y, w, h, PANEL, c, 1.8, 6); s.text(x + w / 2, y + h / 2 - 2, t, c, 14, 'middle', True, False); s.text(x + w / 2, y + h / 2 + 16, t2, MUTED, 12, 'middle', halo=False)
    b(150, 82, 140, 62, 'Плата', 'сравнивает углы', GREEN); b(330, 82, 110, 62, 'DC-мотор', '~100 об/с', BLUE); b(480, 82, 112, 62, 'Редуктор', '~250 : 1', BLUE)
    b(480, 176, 112, 56, 'Потенциометр', 'угол вала', ORANGE)
    s.arrow(22, 113, 148, 113, PURPLE, 2.2, 10); s.text(66, 100, 'ШИМ', PURPLE, 14, 'middle', True); s.text(66, 134, '1–2 мс, 50 Гц', MUTED, 12, 'middle')
    s.arrow(290, 113, 328, 113, BLUE, 2, 9); s.arrow(440, 113, 478, 113, BLUE, 2, 9)
    s.line(592, 113, 672, 113, TEXT, 8); s.poly([(664, 78), (684, 78), (680, 148), (668, 148)], EDGE, 1.6, MET, True); s.text(676, 170, 'качалка', TEXT, 13, 'middle')
    s.line(606, 113, 606, 204, ORANGE, 1.8, '5 4'); s.arrow(606, 204, 593, 204, ORANGE, 1.8, 8)
    s.poly([(480, 204), (220, 204), (220, 156)], ORANGE, 2); s.head(220, 145, -math.pi / 2, ORANGE, 10)
    s.text(350, 196, 'измеренный угол', ORANGE, 13, 'middle')
    return s


FIG['act-servo'] = hobby_servo()


def torque_speed():
    s = Svg(720, 360, 'Кривые момент–скорость трёх приводов')
    x0, y0, W, H = 70, 300, 560, 240
    X = lambda v: x0 + W * v; Y = lambda v: y0 - H * v
    for v in (.25, .5, .75, 1):
        s.line(X(0), Y(v), X(1), Y(v), '#1f2737', 1); s.text(x0 - 10, Y(v) + 4, f'{v:g}'.replace('.', ','), MUTED, 12, 'end')
    s.arrow(x0, y0, X(1) + 30, y0, MUTED, 1.4, 8); s.arrow(x0, y0, x0, 36, MUTED, 1.4, 8)
    s.text(X(1) + 36, y0 + 5, 'ω', TEXT, 15); s.text(x0 + 10, 40, 'τ / τ удержания', TEXT, 13)
    s.text(X(.5), y0 + 30, 'скорость, доля холостого хода', MUTED, 13, 'middle')
    for v in (.25, .5, .75, 1):
        s.text(X(v), y0 + 16, f'{v:g}'.replace('.', ','), MUTED, 12, 'middle')
    s.poly([(X(0), Y(1)), (X(1), Y(0))], BLUE, 2.6)
    st = [(v, 1 / (1 + (v / .16) ** 2.2)) for v in np.linspace(0, 1, 60)]; s.poly([(X(a), Y(b)) for a, b in st], ORANGE, 2.6)
    s.path(f'M{n(X(0))} {n(Y(.62))} L{n(X(.6))} {n(Y(.62))} C{n(X(.68))} {n(Y(.6))} {n(X(.7))} {n(Y(.2))} {n(X(.74))} {n(Y(0))}', GREEN, 2.6)
    s.text(X(.27) + 8, Y(.77), 'DC-мотор: прямая (2)', BLUE, 14, bold=True)
    s.text(X(.47), Y(.15), 'шаговый: спад от индуктивности', ORANGE, 14, bold=True)
    s.text(X(.66) + 8, Y(.5), 'хобби-серво: предел драйвера', GREEN, 14, bold=True)
    x, y = X(.42), Y(.4); s.line(x, y, x, y0, RED, 1.2, '4 4'); s.line(x, y, x0, y, RED, 1.2, '4 4'); s.circle(x, y, 5.5, RED); s.text(x - 10, y - 10, 'рабочая точка', RED, 13, 'end', True)
    return s


FIG['act-curves'] = torque_speed()


def joints():
    s = Svg(760, 270, 'Вращательная, поступательная и сферическая пары')
    # R
    cx, cy = 130, 120
    s.poly([(20, cy), (cx - 26, cy)], SHAFT, 16); s.poly([(cx, cy), pol(cx, cy, 104, 0)], '#3b475f', 14, o=.7)
    s.poly([(cx, cy), pol(cx, cy, 104, 42)], EDGE, 14)
    s.circle(cx, cy, 27, MET, BLUE, 2.4); s.circle(cx, cy, 9, BG, BLUE, 2.4)
    s.arc(cx, cy, 76, 0, 40, ORANGE, 2.2, 10); s.text(*pol(cx, cy, 92, 18), 'θ', ORANGE, 18, bold=True)
    # P
    x = 390
    s.rect(x - 105, cy - 9, 210, 18, SHAFT, '#8b9ab8', 1.4, 3); s.rect(x + 22, cy - 26, 62, 52, 'none', MUTED, 1.2, 4, '5 4'); s.rect(x - 62, cy - 26, 62, 52, MET, EDGE, 2, 4)
    s.line(x - 31, cy - 26, x - 31, cy - 58, EDGE, 10); s.arrow(x - 31, cy + 48, x + 53, cy + 48, ORANGE, 2.2, 10); s.text(x + 11, cy + 70, 'd', ORANGE, 18, 'middle', True)
    s.line(x - 31, cy + 30, x - 31, cy + 54, DIM, 1); s.line(x + 53, cy + 30, x + 53, cy + 54, DIM, 1)
    # S
    cx = 640
    s.poly([(cx, cy + 34), (cx, cy + 74)], SHAFT, 18); sector(s, cx, cy, 31, 43, 160, 380, MET, BLUE, 2)
    for a in (62, 118):
        s.poly([(cx, cy), pol(cx, cy, 98, a)], '#3b475f', 9, o=.7)
    s.poly([(cx, cy), pol(cx, cy, 98, 90)], EDGE, 11); s.circle(cx, cy, 29, EDGE, BLUE, 2)
    e = [(cx + 46 * math.cos(t), cy - 87 - 9 * math.sin(t)) for t in np.linspace(math.radians(-200), math.radians(100), 40)]; s.curve(e, ORANGE, 2, 9)
    for x, a, b in ((130, 'R — вращательная', '1 степень свободы: угол θ'), (390, 'P — поступательная', '1 степень свободы: ход d'), (640, 'S — сферическая', '3 степени свободы: три угла')):
        s.text(x, 228, a, TEXT, 14, 'middle', True); s.text(x, 248, b, MUTED, 13, 'middle')
    return s


FIG['joints'] = joints()


def cascade():
    s = Svg(780, 260, 'Каскад трёх регуляторов')
    bl = [(70, 'ПИД положения', '~50–200 Гц', BLUE), (258, 'ПИД скорости', '~1 кГц', ORANGE), (446, 'ПИД тока', '~10–20 кГц', GREEN), (634, 'мотор', '+ датчики', PURPLE)]
    for x, a, b, c in bl:
        s.rect(x, 60, 126, 58, PANEL, c, 1.8, 6); s.text(x + 63, 85, a, c, 14, 'middle', True, False); s.text(x + 63, 104, b, MUTED, 12, 'middle', halo=False)
    for x1, x2, t, c in ((14, 68, 'θ*', TEXT), (196, 256, 'ω*', BLUE), (384, 444, 'I*', ORANGE), (572, 632, 'ШИМ', GREEN)):
        s.arrow(x1, 89, x2, 89, c, 2, 9); s.text((x1 + x2) / 2 - 3, 78, t, c, 14, 'middle', True)
    for i, (x, t, c) in enumerate(((509, 'измеренный ток I', GREEN), (321, 'измеренная скорость ω', ORANGE), (133, 'измеренный угол θ', BLUE))):
        y = 150 + i * 36; sx = 740 - i * 28
        s.poly([(sx, 118), (sx, y), (x, y), (x, 130)], c, 1.6); s.head(x, 119, -math.pi / 2, c, 9); s.text((x + 634) / 2 - (60 if i else 0), y - 7, t, c, 13, 'middle')
    return s


FIG['cascade'] = cascade()


def accel():
    s = Svg(720, 370, 'Ускорение при трапеции скорости и полиноме 5-й степени')
    x0, ym, W, k = 80, 185, 560, 24
    X = lambda t: x0 + W * t; Y = lambda a: ym - k * a
    for a in (-6, -3, 3, 6):
        s.line(x0, Y(a), X(1), Y(a), '#1f2737', 1); s.text(x0 - 10, Y(a) + 4, f'{a:+d}'.replace('-', '−'), MUTED, 12, 'end')
    s.arrow(x0, ym, X(1) + 34, ym, MUTED, 1.4, 8); s.arrow(x0, 345, x0, 22, MUTED, 1.4, 8)
    s.text(X(1) + 38, ym + 5, 't', TEXT, 15); s.text(x0 + 10, 26, 'ускорение, в единицах Δθ/T²', TEXT, 13)
    for t, l in ((1 / 3, 'T/3'), (2 / 3, '2T/3'), (1, 'T')):
        s.line(X(t), ym - 4, X(t), ym + 4, MUTED, 1.2); s.text(X(t) + 7, ym + 20, l, MUTED, 12, 'start')
    s.poly([(X(0), Y(0)), (X(0), Y(4.5)), (X(1 / 3), Y(4.5)), (X(1 / 3), Y(0)), (X(2 / 3), Y(0)), (X(2 / 3), Y(-4.5)), (X(1), Y(-4.5)), (X(1), Y(0))], BLUE, 2.6)
    s.poly([(X(t), Y(60 * t - 180 * t * t + 120 * t ** 3)) for t in np.linspace(0, 1, 70)], ORANGE, 2.6)
    s.text(X(1 / 3) + 10, Y(4.5) + 5, 'трапеция скорости: пик 4,5, скачки', BLUE, 14, bold=True)
    s.text(X(1 / 3) + 10, Y(5.77) + 3, 'полином 5-й степени: пик 5,77, без скачков', ORANGE, 14, bold=True)
    s.text(X(1 / 6), Y(2), 'разгон', MUTED, 13, 'middle'); s.text(X(5 / 6), Y(-2.2), 'торможение', MUTED, 13, 'middle')
    return s


FIG['accel'] = accel()


# ------------------------------------------------------------ подшипники
def b608():
    s = Svg(760, 380, 'Подшипник 608ZZ: вид вдоль оси и осевое сечение')
    k = 11; cx, cy = 180, 180
    s.text(cx, 28, 'вид вдоль оси, шайба снята', TEXT, 14, 'middle', True)
    s.circle(cx, cy, 11 * k, MET, EDGE, 1.8); s.circle(cx, cy, 9.1 * k, BG, EDGE, 1.2); s.circle(cx, cy, 5.9 * k, MET, EDGE, 1.2); s.circle(cx, cy, 4 * k, BG, EDGE, 1.8)
    s.circle(cx, cy, 7.5 * k, 'none', ORANGE, 1.2, '6 4')
    for i in range(7):
        s.circle(*pol(cx, cy, 7.5 * k, 90 + i * 360 / 7), 1.985 * k, '#8fb6ff', BLUE, 1.4)
    s.dim(cx - 11 * k, cy, cx + 11 * k, cy, 'D = 22', 145); s.dim(cx - 4 * k, cy, cx + 4 * k, cy, 'd = 8', 0, ty=-2)
    note(s, *pol(cx, cy, 7.5 * k, 13), 326, 92, '7 шариков Ø3,97', 'на окружности Ø15', c=ORANGE)
    s.text(560, 28, 'осевое сечение', TEXT, 14, 'middle', True)
    ax, w = 530, 3.5 * k
    for g in (1, -1):
        def R(r1, r2, x1=-w, x2=w, f=MET, c=EDGE):
            a, b = cy - g * r1 * k, cy - g * r2 * k; s.rect(ax + x1, min(a, b), x2 - x1, abs(a - b), f, c, 1.5, 1)
        R(8.6, 11); R(4, 6.4); s.circle(ax, cy - g * 7.5 * k, 1.985 * k, '#8fb6ff', BLUE, 1.5)
        for q in (1, -1):
            s.line(ax + q * (w - 4), cy - g * 6.5 * k, ax + q * (w - 4), cy - g * 8.5 * k, GREEN, 3)
    s.line(ax - 90, cy, ax + 90, cy, DIM, 1.2, '9 3 2 3')
    s.dim(ax - w, cy + 11 * k, ax + w, cy + 11 * k, 'B = 7', 24)
    note(s, ax + 26, cy - 10 * k, 610, 66, 'наружное кольцо', 'стоит в корпусе'); note(s, ax + 10, cy - 7.5 * k, 610, 112, 'шарик', c=BLUE)
    note(s, ax + w - 4, cy - 7 * k, 610, 146, 'шайба Z', 'закрывает от пыли', c=GREEN); note(s, ax + 26, cy + 5 * k, 610, 246, 'внутреннее кольцо', 'сидит на валу')
    s.text(ax - 96, cy + 4, 'ось', MUTED, 13, 'end')
    return s


FIG['b608'] = b608()


def fixing():
    s = Svg(780, 590, 'Шесть способов фиксации подшипника')
    items = [('A. Запрессовка и буртик', 'металл или жёсткий пластик', 'натяг 0,01–0,03 мм'), ('B. Скользящая посадка и винт', 'типично для FDM-печати', 'разбирается без поломки'),
             ('C. Стопорное кольцо', 'DIN 471 / 472', 'фиксация без натяга'), ('D. Фланцевый подшипник', 'F608, F623', 'упор в торец корпуса'),
             ('E. Латунная втулка', 'вплавляется в пластик', 'твёрдая посадка в корпусе'), ('F. Рёбра-пружины', 'только для 3D-печати', 'сминаются при запрессовке')]
    k = 5
    for i, (t, a, b) in enumerate(items):
        cx, cy = 132 + (i % 3) * 258, 130 + (i // 3) * 300
        s.text(cx, cy - 100, t, TEXT, 14, 'middle', True); s.text(cx, cy - 82, a, MUTED, 12.5, 'middle')
        gap = {4: 3, 5: 1.6}.get(i, .0)
        for g in (1, -1):
            xs = lambda r1, r2: (cx + min(g * r1, g * r2) * k, abs(r2 - r1) * k)
            x, w = xs(11 + gap, 20); s.rect(x, cy - 48, w, 100, HOUS, '#8b9ab8', 1.4, 1)
            if i != 1 and i != 3:
                x, w = xs(9.4, 11.2 + gap); s.rect(x, cy + 24, w, 28, HOUS, '#8b9ab8', 1.4, 1)
        s.rect(cx - 4 * k, cy - 64, 8 * k, 130, SHAFT, '#8b9ab8', 1.4, 2)
        by = cy + 24 - 3.5 * k if i not in (1, 3) else cy - 12
        if i == 3:
            by = cy - 48 + 3.5 * k - 6
            for g in (1, -1):
                s.rect(cx + min(g * 9, g * 13.2) * k, cy - 54, 4.2 * k, 6, MET, BLUE, 1.3, 1)
        bsec(s, cx, by, k, True)
        s.line(cx, cy - 72, cx, cy + 74, DIM, 1.1, '9 3 2 3')
        s.text(cx, cy + 124, b, MUTED, 12.5, 'middle')
        L = lambda x, y, t, c, tx=0: (s.line(x, y, cx + 60 + tx, cy + 90, DIM, 1), s.circle(x, y, 2.2, c), s.text(cx + 60 + tx, cy + 103, t, c, 13, 'middle', True))
        if i == 0:
            L(cx + 10.3 * k, cy + 40, 'буртик 1–1,5 мм', GREEN)
        elif i == 1:
            for g in (1, -1):
                x = cx + g * 11 * k; s.rect(min(x, x + g * 48), cy - 15, 48, 6, '#b9793a', ORANGE, 1.2, 1); s.rect(min(x + g * 45, x + g * 54), cy - 19, 9, 14, '#b9793a', ORANGE, 1.2, 1)
            L(cx + 17 * k, cy - 10, 'винт M3 сбоку', ORANGE)
        elif i == 2:
            for g in (1, -1):
                s.rect(cx + min(g * 9.6, g * 12.4) * k, by - 3.5 * k - 7, 2.8 * k, 6, '#b9793a', ORANGE, 1.3, 1)
            L(cx + 11 * k, by - 3.5 * k - 4, 'пружинное кольцо', ORANGE)
        elif i == 3:
            L(cx + 12.4 * k, cy - 51, 'фланец', BLUE)
        elif i == 4:
            for g in (1, -1):
                s.rect(cx + min(g * 11, g * 14) * k, cy - 48, 3 * k, 72, '#8a6a2c', ORANGE, 1.3, 1)
            L(cx + 12.5 * k, cy - 20, 'латунная втулка', ORANGE)
        else:
            for g in (1, -1):
                for y in (cy - 6, cy + 4, cy + 14):
                    s.poly([(cx + g * 12.6 * k, y - 4), (cx + g * 11 * k, y), (cx + g * 12.6 * k, y + 4)], GREEN, 1, '#3c8f63', True)
            L(cx + 12 * k, cy - 6, '6 рёбер', GREEN)
    return s


FIG['fixing'] = fixing()

MARM = .49; RC = (.14 * .0525 + .11 * .1525 + .08 * .14 + .07 * .23 + .09 * .26) / MARM


def fbd():
    s = Svg(760, 370, 'Силы на базе при вытянутой руке')
    k = 1960; ox, oy = 130, 130; X = lambda m: ox + k * m
    s.line(30, 300, 730, 300, '#8b9ab8', 2); s.rect(ox - 52, 220, 104, 80, HOUS, '#8b9ab8', 1.4, 4)
    s.line(ox, 220, ox, oy, SHAFT, 16); s.line(ox, oy, X(.26), oy, SHAFT, 10)
    s.line(ox, 40, ox, 312, DIM, 1.2, '9 3 2 3'); s.text(ox + 8, 52, 'ось θ₁', MUTED, 13)
    for m in (0, .105, .2):
        s.circle(X(m), oy, 10, PANEL, BLUE, 2.6)
    x = X(RC); s.circle(x, oy, 9, TEXT, TEXT); s.path(f'M{n(x)} {oy} v-9 a9 9 0 0 1 9 9 Z M{n(x)} {oy} v9 a9 9 0 0 1 -9 -9 Z', BG, .5, BG)
    s.arrow(x, oy + 12, x, oy + 92, RED, 3, 11); s.text(x + 10, oy + 70, '4,8 Н', RED, 14, bold=True); s.text(x + 10, oy + 87, 'рука, 0,49 кг', MUTED, 13)
    s.circle(X(.26), oy, 8, ORANGE); s.arrow(X(.26), oy + 12, X(.26), oy + 58, RED, 3, 11); s.text(X(.26) - 10, oy + 40, '2,0 Н', RED, 14, 'end', True); s.text(X(.26) - 10, oy + 57, 'груз, 0,2 кг', MUTED, 13, 'end')
    s.dim(ox, oy, x, oy, f'r = {RC * 1000:.0f} мм', -34); s.dim(ox, oy, X(.26), oy, 'L = 260 мм', -68)
    s.arrow(ox - 30, 298, ox - 30, 236, GREEN, 3, 11); s.text(ox - 60, 262, sub('F', 'a'), GREEN, 15, 'end', True); s.text(ox - 60, 282, '6,8 Н', GREEN, 13, 'end')
    s.arc(ox, 200, 42, 60, 170, ORANGE, 2.6, 11); s.text(ox - 50, 176, sub('M', 't'), ORANGE, 15, 'end', True); s.text(ox - 50, 196, '1,24 Н·м', ORANGE, 13, 'end')
    s.text(480, 334, 'осевая: 4,8 + 2,0 = 6,8 Н', GREEN, 14, 'middle', True); s.text(480, 355, 'момент: 4,8 · 0,153 + 2,0 · 0,26 ≈ 1,24 Н·м', ORANGE, 14, 'middle', True)
    return s


FIG['fbd'] = fbd()


def pair():
    s = Svg(720, 380, 'Два разнесённых подшипника принимают момент парой сил')
    cx, k = 330, 6; y1, y2 = 110, 280
    for g in (1, -1):
        s.rect(cx + min(g * 11, g * 21) * k, 66, 10 * k, 260, HOUS, '#8b9ab8', 1.4, 2)
    s.rect(cx - 4 * k, 40, 8 * k, 312, SHAFT, '#8b9ab8', 1.4, 2); bsec(s, cx, y1, k, True); bsec(s, cx, y2, k, True)
    s.line(cx, 26, cx, 366, DIM, 1.2, '9 3 2 3')
    s.curve([pol(cx, 78, 66, a) for a in np.linspace(140, 40, 26)], ORANGE, 3, 12); s.text(cx + 62, 26, sub('M', 't'), ORANGE, 16, bold=True)
    s.arrow(cx + 21 * k + 74, y1, cx + 21 * k + 4, y1, RED, 3, 12); s.arrow(cx - 21 * k - 74, y2, cx - 21 * k - 4, y2, RED, 3, 12)
    s.text(cx + 21 * k + 40, y1 - 12, sub('F', 'r'), RED, 16, 'middle', True); s.text(cx - 21 * k - 40, y2 - 12, sub('F', 'r'), RED, 16, 'middle', True)
    s.dim(96, y1, 96, y2, sub('d', 'b'), 0, rot=False, tx=-16, ty=4); s.line(90, y1, cx - 21 * k, y1, DIM, 1, '3 4'); s.line(90, y2, 128, y2, DIM, 1, '3 4')
    s.text(588, 206, sub('F', 'r') + '<tspan dy="-4">&#160;= M</tspan><tspan dy="4" font-size="75%">t</tspan><tspan dy="-4">&#160;/ d</tspan><tspan dy="4" font-size="75%">b</tspan>', TEXT, 17, 'middle', True)
    s.text(588, 232, '1,24 Н·м на базе 35 мм — 35 Н', MUTED, 13, 'middle')
    return s


FIG['pair'] = pair()


def angular():
    s = Svg(780, 380, 'Схемы парной установки радиально-упорных подшипников')
    data = [('DB — спинами', (1, -1), 'линии контакта расходятся к оси', 'широкая база держит момент', GREEN),
            ('DF — лицами', (-1, 1), 'линии контакта сходятся к оси', 'узкая база прощает перекос', ORANGE), ('DT — тандем', (1, 1), 'линии контакта параллельны', 'двойная осевая в одну сторону', BLUE)]
    axis = 268
    for i, (t, dirs, a, b, c) in enumerate(data):
        cx = 132 + i * 258; s.text(cx, 30, t, TEXT, 15, 'middle', True)
        foot = []
        for j, d in enumerate(dirs):
            x = cx + (-32 if j == 0 else 32); y = 110; w, h = 29, 46
            # наружное и внутреннее кольца со скошенной дорожкой: контакт идёт по диагонали
            s.poly([(x - w, y - h), (x + w, y - h), (x + w, y - (26 if d < 0 else 8)), (x - w, y - (8 if d < 0 else 26))], EDGE, 1.4, MET, True)
            s.poly([(x - w, y + h), (x + w, y + h), (x + w, y + (8 if d < 0 else 26)), (x - w, y + (26 if d < 0 else 8))], EDGE, 1.4, MET, True)
            s.circle(x, y, 17, '#8fb6ff', BLUE, 1.5)
            m = math.tan(math.radians(25)); q = -d  # DB: линия уходит от пары к оси
            top = (x - q * m * 52, y - 52); bot = (x + q * m * (axis - y), axis)
            s.line(*top, *bot, ORANGE, 1.6, '6 4'); foot.append(bot[0]); s.circle(*bot, 3.5, ORANGE)
        s.rect(cx - 104, 156, 208, 24, SHAFT, '#8b9ab8', 1.2, 2); s.line(cx - 118, axis, cx + 118, axis, DIM, 1.2, '9 3 2 3')
        if i < 2:
            s.dim(min(foot), axis, max(foot), axis, 'эфф. база', 24, c=c)
        s.text(cx, 330, a, MUTED, 12.5, 'middle'); s.text(cx, 350, b, c, 12.5, 'middle', True)
    s.text(20, axis - 8, 'ось', MUTED, 12)
    return s


FIG['angular'] = angular()


def lazy():
    s = Svg(780, 350, 'Поворотный круг: вид сверху и сечение')
    cx, cy = 170, 186; s.text(cx, 28, 'вид сверху', TEXT, 14, 'middle', True)
    s.rect(cx - 115, cy - 115, 230, 230, MET, EDGE, 1.6, 8); s.circle(cx, cy, 90, 'none', BLUE, 1.3, '5 4'); s.circle(cx, cy, 30, BG, EDGE, 1.6)
    for i in range(12):
        s.circle(*pol(cx, cy, 90, i * 30 + 15), 7, '#8fb6ff', BLUE, 1.2)
    for a in (45, 135, 225, 315):
        s.circle(*pol(cx, cy, 141, a), 5, BG, EDGE, 1.4)
    note(s, *pol(cx, cy, 141, 45), 312, 70, 'крепёж', '4 × M4'); note(s, *pol(cx, cy, 90, 15), 312, 140, 'шарики', 'в кольцевой дорожке', c=BLUE); note(s, cx + 24, cy + 18, 312, 230, 'отверстие', 'для кабелей и вала')
    x0, x1, y = 480, 740, 150; m = (x0 + x1) / 2; s.text(m, 28, 'осевое сечение', TEXT, 14, 'middle', True)
    s.rect(x0, y, 260, 17, MET, EDGE, 1.6, 2); s.rect(x0, y + 34, 260, 17, HOUS, '#8b9ab8', 1.6, 2)
    s.rect(m - 30, y - 2, 60, 55, BG, 'none', 0, 0)
    for g in (1, -1):
        s.line(m + g * 30, y, m + g * 30, y + 17, EDGE, 1.6); s.line(m + g * 30, y + 34, m + g * 30, y + 51, '#8b9ab8', 1.6); s.circle(m + g * 90, y + 25.5, 13, '#8fb6ff', BLUE, 1.5)
    s.line(m, y - 34, m, y + 84, DIM, 1.2, '9 3 2 3')
    s.dim(m - 90, y + 51, m + 90, y + 51, '2R — диаметр дорожки', 40); s.dim(x1, y, x1, y + 51, '8–14 мм', -16, rot=False, tx=-24, ty=46)
    note(s, x0 + 18, y + 8, 500, 86, 'верхняя плита', 'вращается с рукой'); note(s, x0 + 18, y + 44, 500, 290, 'нижняя плита', 'стоит на базе')
    return s


FIG['lazy'] = lazy()


def printed():
    s = Svg(780, 370, 'Печатный шариковый круг и сечение дорожки')
    k = 2.9; cx, cy = 170, 200; s.text(cx, 28, 'вид сверху, верхняя часть снята', TEXT, 14, 'middle', True)
    s.circle(cx, cy, 45 * k, HOUS, '#8b9ab8', 1.5); s.circle(cx, cy, 40 * k, '#1f3a30', GREEN, 1.4); s.circle(cx, cy, 30 * k, HOUS, GREEN, 1.4); s.circle(cx, cy, 8 * k, BG, EDGE, 1.5)
    for i in range(12):
        s.circle(*pol(cx, cy, 35 * k, i * 30), 3 * k, '#8fb6ff', BLUE, 1.3)
    s.arrow(cx, cy, *pol(cx, cy, 35 * k, 240), ORANGE, 1.6, 8); s.text(*[a + b for a, b in zip(pol(cx, cy, 20 * k, 240), (12, 8))], 'R = 35', ORANGE, 14, 'start', True)
    note(s, *pol(cx, cy, 38.5 * k, 45), 326, 86, 'сепаратор', '12 окон', c=GREEN); note(s, *pol(cx, cy, 35 * k, 0), 326, 200, 'шарики', 'сталь, 12 × Ø6', c=BLUE)
    m, y = 590, 190; s.text(m, 28, 'сечение дорожки', TEXT, 14, 'middle', True); r = 44; h = r * math.sqrt(2); g = 14
    d = h - g
    s.poly([(m - 130, y - 118), (m + 130, y - 118), (m + 130, y - g), (m + d, y - g), (m, y - h), (m - d, y - g), (m - 130, y - g)], EDGE, 1.6, MET, True)
    s.poly([(m - 130, y + 118), (m + 130, y + 118), (m + 130, y + g), (m + d, y + g), (m, y + h), (m - d, y + g), (m - 130, y + g)], '#8b9ab8', 1.6, HOUS, True)
    s.circle(m, y, r, '#5d83c4', BLUE, 1.8)
    for a in (45, 135, 225, 315):
        s.circle(*pol(m, y, r, a), 5, ORANGE)
    s.arc(m, y - h, 26, -45, -135, GREEN, 1.8, arrow=False); s.text(m, y - h - 8, '90°', GREEN, 14, 'middle', True)
    note(s, *pol(m, y, r, 315), 660, 344, '4 точки контакта', c=ORANGE); s.text(m - 120, y - 98, 'верх', MUTED, 13); s.text(m - 120, y + 108, 'низ', MUTED, 13)
    return s


FIG['printed'] = printed()


def base_asm():
    s = Svg(780, 580, 'Поворотный узел базы в осевом сечении')
    k = 4.3; cx = 380; Y = lambda y: 352 - k * y       # y — мм над полкой упорного подшипника
    def r(r1, y1, r2, y2, f, c):
        for g in (1, -1):
            s.rect(cx + k * min(g * r1, g * r2), Y(max(y1, y2)), k * abs(r2 - r1), k * abs(y2 - y1), f, c, 1.5, 1)
    s.line(90, Y(-46), 690, Y(-46), '#8b9ab8', 2); s.text(686, Y(-46) + 18, 'стол', MUTED, 13, 'end')
    H = (HOUS, '#8b9ab8')
    r(11, 57, 24, 46, *H); r(11, 5, 24, 22, *H); r(24, 50, 34, 46, *H); r(30, 46, 34, -46, *H); r(7, 5, 30, 0, *H); r(9.6, 13.5, 11, 5, *H)
    s.rect(cx - 32 * k, Y(65), 64 * k, 5 * k, '#2f4f86', BLUE, 1.5, 2); s.rect(cx - 4 * k, Y(65), 8 * k, 58 * k, SHAFT, '#8b9ab8', 1.5, 1)
    r(4, 48.5, 6.2, 20.5, '#30405f', MUTED)
    bsec(s, cx, Y(52), k, True); bsec(s, cx, Y(17), k, True)
    for g in (1, -1):
        for y in (13.1, 7.6):
            s.rect(cx + k * min(g * 4.2, g * 9.2), Y(y), 5 * k, 1.5 * k, MET, GREEN, 1.3, 1)
        s.circle(cx + g * 6.7 * k, Y(9.6), 1.7 * k, '#9fe8bd', GREEN, 1.2)
    s.rect(cx - 5.5 * k, Y(9), 11 * k, 13 * k, '#5b4a33', ORANGE, 1.5, 2)
    s.rect(cx - 20 * k, Y(-4), 40 * k, 38 * k, PANEL, ORANGE, 1.8, 4); s.text(cx, Y(-24) + 5, 'MG996R', ORANGE, 15, 'middle', True, False)
    s.line(cx, 28, cx, Y(-4), DIM, 1.2, '9 3 2 3')
    s.curve([(cx + 46 * math.cos(q), 50 - 12 * math.sin(q)) for q in np.linspace(math.radians(-215), math.radians(60), 40)], BLUE, 2.2, 10); s.text(cx + 56, 44, 'θ₁', BLUE, 16, bold=True)
    s.dim(cx - 16 * k, Y(52), cx - 16 * k, Y(17), 'd = 35', 0, rot=False, tx=-26, ty=8)
    s.arrow(cx + 24 * k + 62, Y(52), cx + 24 * k + 4, Y(52), RED, 2.6, 10); s.text(cx + 24 * k + 36, Y(52) - 10, sub('F', 'r'), RED, 15, 'middle', True)
    s.arrow(cx - 34 * k - 60, Y(17), cx - 34 * k - 4, Y(17), RED, 2.6, 10); s.text(cx - 34 * k - 34, Y(17) - 10, sub('F', 'r'), RED, 15, 'middle', True)
    s.arrow(cx - 90, 20, cx - 90, Y(65) - 4, GREEN, 2.6, 10); s.text(cx - 100, 36, sub('F', 'a'), GREEN, 15, 'end', True); s.text(cx - 100, 56, 'вес руки', MUTED, 12, 'end')
    R = 612
    note(s, cx + 28 * k, Y(62.5), R, 60, '1 · Диск турели', 'несёт плечо и руку', c=BLUE); note(s, cx + 9.8 * k, Y(50.5), R, 154, '2 · Верхний 608ZZ', 'буртик и винт сбоку', c=BLUE)
    note(s, cx + 5 * k, Y(34), R, 212, '3 · Распорная втулка', 'держит расстояние'); note(s, cx + 9.8 * k, Y(17), R, 270, '4 · Нижний 608ZZ', 'эксцентриковая крышка', c=BLUE)
    note(s, cx + 6.7 * k, Y(9.6), R, 328, '5 · Упорный F8-19M', 'принимает вес руки', c=GREEN); note(s, cx + 4.5 * k, Y(-1.5), R, 386, '6 · Муфта', 'передаёт вращение', c=ORANGE)
    note(s, cx - 32 * k, Y(38), 176, 170, '7 · Корпус', 'PETG, стенка 4 мм', 'end'); note(s, cx - 2 * k, Y(28), 176, 226, '8 · Вал', 'сталь Ø8 h7, 60 мм', 'end'); note(s, cx - 18 * k, Y(-20), 176, 440, '9 · Серво θ₁', 'в нижнем отсеке', 'end', ORANGE)
    return s


FIG['base-asm'] = base_asm()


def seat():
    s = Svg(780, 400, 'Посадочное место под подшипник в печатном корпусе')
    k = 9; cx, cy = 390, 196
    top = cy - 3.5 * k
    for g in (1, -1):
        X = lambda v: cx + g * v * k
        # корпус с фаской сверху и буртиком снизу
        s.poly([(X(12.2), top - 22), (X(26), top - 22), (X(26), cy + 3.5 * k + 24), (X(9.2), cy + 3.5 * k + 24), (X(9.2), cy + 3.5 * k), (X(11.05), cy + 3.5 * k), (X(11.05), top - 12)], '#8b9ab8', 1.6, HOUS, True)
        for y in (cy - 14, cy, cy + 14):
            s.poly([(X(11.9), y - 5), (X(11.05), y), (X(11.9), y + 5)], GREEN, 1, '#3c8f63', True)
    s.rect(cx - 4 * k, 92, 8 * k, 188, SHAFT, '#8b9ab8', 1.5, 2); bsec(s, cx, cy, k, True)
    s.line(cx, 70, cx, 330, DIM, 1.2, '9 3 2 3')
    s.dim(cx - 11.05 * k, cy + 3.5 * k + 24, cx + 11.05 * k, cy + 3.5 * k + 24, 'Ø посадки 22,05 мм', 60)
    note(s, cx - 10 * k, cy + 3.5 * k + 10, 148, 262, '1 · Упорный буртик', '1,5 мм по торцу', 'end', GREEN)
    note(s, cx - 11.6 * k, top - 17, 148, 92, '2 · Заходная фаска', '0,5 × 45°', 'end', GREEN)
    note(s, cx - 11.6 * k, cy, 148, 176, '3 · Рёбра', ['6 шт. по 0,4 мм,', 'мнутся при посадке'], 'end', GREEN)
    s.rect(cx + 9.2 * k, cy + 3.5 * k + 8, 16.7 * k, 7, BG, MUTED, 1.2, 1); note(s, cx + 22 * k, cy + 3.5 * k + 11, 650, 270, '4 · Сквозной паз', 'отводит пыль')
    s.dim(cx + 11.9 * k, top - 22, cx + 26 * k, top - 22, '5 · стенка', -14); s.text(650, 96, 'не тоньше', MUTED, 12.5); s.text(650, 112, '2 мм для PETG,', MUTED, 12.5); s.text(650, 128, '3 мм для PLA', MUTED, 12.5)
    s.rect(cx + 17 * k, top - 22, 6, 7 * k + 22, BG, ORANGE, 1.3, 1); note(s, cx + 17 * k + 3, cy, 650, 190, '6 · Прорезь', 'и хомут M3', c=ORANGE)
    return s


FIG['seat'] = seat()


def shoulder():
    s = Svg(780, 400, 'Плечо в сечении по оси вращения')
    k = 5.4; cx, cy = 390, 190; X = lambda z: cx + z * k
    # щёки турели, диск
    s.rect(X(-32), cy + 27.5 * k, 64 * k, 5 * k, HOUS, '#8b9ab8', 1.5, 2)
    s.rect(X(-27), cy - 14 * k, 4 * k, 41.5 * k, HOUS, '#8b9ab8', 1.5, 1); s.rect(X(23), cy - 14 * k, 4 * k, 41.5 * k, HOUS, '#8b9ab8', 1.5, 1)
    # щёки плеча
    for z in (-34, 30):
        s.rect(X(z), cy - 16 * k, 4 * k, 32 * k, '#2f4f86', BLUE, 1.5, 1)
    s.rect(X(-18), cy - 10 * k, 38 * k, 34 * k, PANEL, ORANGE, 1.8, 4); s.text(X(1), cy + 32, 'DS3235', ORANGE, 15, 'middle', True, False); s.text(X(1), cy + 50, 'корпус уходит вниз', MUTED, 12, 'middle', halo=False)
    s.rect(X(20), cy - 3 * k, 4 * k, 6 * k, SHAFT, EDGE, 1.3, 1); s.rect(X(24), cy - 10 * k, 5 * k, 20 * k, '#b9793a', ORANGE, 1.5, 1)
    s.rect(X(-36), cy - 4 * k, 14 * k, 8 * k, SHAFT, '#8b9ab8', 1.5, 1)
    bsec(s, X(-25), cy, k, False)
    s.line(X(-46), cy, X(46), cy, DIM, 1.2, '9 3 2 3'); s.text(X(47), cy + 5, 'ось θ₂', BLUE, 14, bold=True)
    for z, a in ((-32, 'end'), (32, 'start')):
        s.arrow(X(z), 40, X(z), cy - 16 * k - 3, RED, 2.8, 11); s.text(X(z) + (-10 if a == 'end' else 10), 58, sub('F', 'r') + '<tspan dy="-4">/2</tspan>', RED, 15, a, True)
    s.dim(X(-25), cy + 32.5 * k, X(28), cy + 32.5 * k, 'расстояние между опорами ≈ 55 мм', 22)
    note(s, X(-33), cy + 12 * k, 178, 290, 'щека плеча', 'снаружи турели', 'end', BLUE); note(s, X(-25), cy - 9.5 * k, 178, 120, '608ZZ', 'левая опора', 'end', BLUE); note(s, X(-25), cy + 23 * k, 178, 340, 'щека турели', None, 'end')
    note(s, X(27), cy - 8 * k, 606, 130, 'горн серво', ['передаёт момент,', 'правая опора'], c=ORANGE); note(s, X(25), cy + 22 * k, 606, 310, 'щека турели')
    return s


FIG['shoulder'] = shoulder()
