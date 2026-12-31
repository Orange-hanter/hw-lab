"""Подшипники и обратная связь: нагрузки, каталог, крестовой ролик, контур, квадратура."""
import math
from svg import *
FIG = {}
F = lambda i: f'F<tspan dy="4" font-size="75%">{i}</tspan>'
FA = lambda i: f'F<tspan dy="4" font-size="75%">{i}</tspan><tspan dy="-4">&#8203;</tspan>'
RING, EDGE, BALL = '#28324a', '#8b9ab8', '#8db4ff'
rot = lambda pts, cx, cy, d: [(cx + (x - cx) * math.cos(math.radians(d)) - (y - cy) * math.sin(math.radians(d)), cy + (x - cx) * math.sin(math.radians(d)) + (y - cy) * math.cos(math.radians(d))) for x, y in pts]
box = lambda x1, y1, x2, y2: [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
axis = lambda s, x1, x2, y: s.line(x1, y, x2, y, DIM, 1, '9 3 2 3')


def loads():
    s = Svg(780, 330, 'Радиальная, осевая и опрокидывающая нагрузки')
    cy = 140
    for i, (cx, t, a, b) in enumerate(((130, 'Радиальная', 'поперёк оси:', 'работают шарики с одной стороны'), (390, 'Осевая', 'вдоль оси:', 'шарики упираются в борт дорожки'), (650, 'Опрокидывающая', 'пара сил:', 'внутреннее кольцо перекашивается'))):
        dx, tilt = (7 if i == 1 else 0), (9 if i == 2 else 0)
        for k in (-1, 1):
            s.poly(box(cx - 24, cy + k * 68, cx + 24, cy + k * 50), EDGE, 1.3, RING, True)
            s.poly(rot(box(cx - 24 + dx, cy + k * 32, cx + 24 + dx, cy + k * 17), cx, cy, tilt), EDGE, 1.3, '#3d4a68', True)
        s.poly(rot(box(cx - 62 + dx, cy - 17, cx + 62 + dx, cy + 17), cx, cy, tilt), EDGE, 1.3, '#56658a', True)
        axis(s, cx - 82, cx + 82, cy)
        for k in (-1, 1):
            hot = i or k == -1
            s.circle(cx + (3 if i == 1 else 0), cy + k * 41, 13, RED if hot else BALL, '#dbe7ff', 1)
        if i == 1:
            for k in (-1, 1): s.line(cx - 7, cy + k * 28, cx + 13, cy + k * 54, TEXT, 1.4, '4 3')
        if i == 2:
            for k in (-1, 1): s.line(cx + k * 9, cy + k * 27, cx - k * 9, cy + k * 55, TEXT, 1.4, '4 3')
        s.text(cx, 254, t, TEXT, 15, 'middle', True); s.text(cx, 276, a, MUTED, 13, 'middle'); s.text(cx, 294, b, MUTED, 13, 'middle')
    s.arrow(130, 28, 130, 70, RED, 3, 12); s.text(142, 46, F('r'), RED, 16, bold=True)
    s.arrow(268, cy, 334, cy, RED, 3, 12); s.text(290, cy - 12, F('a'), RED, 16, 'middle', True)
    s.arc(650, cy, 92, 118, 62, RED, 3, 12); s.text(650, 38, 'M', RED, 16, 'middle', True)
    return s


def catalog():
    W, H = 260, 226
    s = Svg(780, 4 * H + 10, 'Двенадцать типов подшипников в полусечении')
    ON, HALF, OFF = GREEN, ORANGE, DIM
    cells = [('Радиальный шариковый', '608, 6804', '+±−', 'самый распространённый'), ('Радиально-упорный', '7000, α = 15–40°', '++−', 'осевая в одну сторону'), ('Самоустанавливающийся', '1200, 2200', '+±−', 'прощает перекос до 2°'),
             ('Конический ролик', '30000', '++−', 'осевая в одну сторону'), ('Упорный шариковый', '51100, F8-19M', '−+−', 'осевая в одну сторону'), ('Игольчатый', 'HK, NA', '+−−', 'малая высота'),
             ('Крестовой ролик', 'RB, CRB', '+++', 'все нагрузки в одном узле'), ('Сферический ролик', '22000', '+±−', 'прощает перекос до 1,5°'), ('Поворотный круг', 'slewing ring, lazy susan', '+++', 'большой диаметр, крепёж в кольцах'),
             ('Втулка скольжения', 'бронза, PTFE, полимер', '+−−', 'трение без тел качения'), ('Фланцевый радиальный', 'F608, F623', '+±−', 'фланец фиксирует вдоль оси'), ('Печатная втулка', 'PETG, PA, POM', '±−−', 'малые нагрузки, прототип')]
    P = lambda pts, f=RING, c=EDGE: s.poly(pts, c, 1.3, f, True)
    ball = lambda x, y, r: s.circle(x, y, r, BALL, '#dbe7ff', 1)
    for i, (t, sub, cap, note) in enumerate(cells):
        cx, y0 = W * (i % 3) + W / 2, H * (i // 3) + 8
        T, ay = y0 + 52, y0 + 146            # верх наружного кольца, ось
        s.text(cx, y0 + 18, t, TEXT, 14, 'middle', True); s.text(cx, y0 + 36, sub, MUTED, 12, 'middle')
        axis(s, cx - 78, cx + 78, ay)
        if i in (0, 10):
            if i == 10: P([(cx - 32, T - 4), (cx - 22, T - 4), (cx - 22, T + 6), (cx + 32, T + 6), (cx + 32, T + 24), (cx - 32, T + 24)], '#4a3d2c', ORANGE)
            else: P(box(cx - 32, T, cx + 32, T + 24))
            P(box(cx - 32, T + 46, cx + 32, T + 70)); ball(cx, T + 35, 18)
        elif i == 1:
            P([(cx - 32, T), (cx + 32, T), (cx + 32, T + 14), (cx + 6, T + 18), (cx - 32, T + 26)]); P([(cx - 32, T + 56), (cx - 6, T + 52), (cx + 32, T + 44), (cx + 32, T + 70), (cx - 32, T + 70)])
            ball(cx, T + 35, 18); s.line(cx - 21, T + 2, cx + 33, T + 87, ORANGE, 1.6, '5 3'); s.line(cx, T + 35, cx, T + 86, MUTED, 1, '3 3'); s.text(cx + 11, T + 84, 'α', ORANGE, 13, 'middle', True)
        elif i in (2, 7):
            R = ay - (T + 14); arc = [(cx + x, ay - math.sqrt(R * R - x * x)) for x in range(36, -37, -4)]
            P([(cx - 36, T), (cx + 36, T)] + arc); P(box(cx - 36, T + (37 if i == 2 else 36), cx + 36, T + 70))
            for k in (-1, 1):
                if i == 2:
                    a = k * 0.235; r = 12.5; ball(cx + (R - r) * math.sin(a), ay - (R - r) * math.cos(a), r)
                else:
                    a = k * 0.235; r = 12; X, Y = cx + (R - r) * math.sin(a), ay - (R - r) * math.cos(a)
                    pts = [(X + u, Y - r + u * u / 40) for u in range(-13, 14)] + [(X + u, Y + r - u * u / 40) for u in range(13, -14, -1)]
                    P(rot(pts, X, Y, math.degrees(a)), BALL, '#dbe7ff')
        elif i == 3:
            A = cx - 330; f1 = lambda x: ay - (x - A) * .245; f2 = lambda x: ay - (x - A) * .19
            P([(cx - 36, T - 4), (cx + 36, T - 4), (cx + 36, f1(cx + 36)), (cx - 36, f1(cx - 36))])
            P([(cx - 40, f2(cx - 40) - 5), (cx - 31, f2(cx - 31) - 5), (cx - 31, f2(cx - 31)), (cx + 31, f2(cx + 31)), (cx + 31, f2(cx + 31) - 9), (cx + 40, f2(cx + 40) - 9), (cx + 40, T + 70), (cx - 40, T + 70)])
            P([(cx - 29, f1(cx - 29) + 1), (cx + 29, f1(cx + 29) + 1), (cx + 29, f2(cx + 29) - 1), (cx - 29, f2(cx - 29) - 1)], BALL, '#dbe7ff')
        elif i == 4:
            P(box(cx - 32, T + 2, cx - 9, T + 68)); P(box(cx + 9, T + 2, cx + 32, T + 68)); ball(cx, T + 35, 18)
            s.arrow(cx - 76, T + 35, cx - 38, T + 35, RED, 2, 9); s.arrow(cx + 76, T + 35, cx + 38, T + 35, RED, 2, 9)
        elif i == 5:
            P([(cx - 42, T + 20), (cx + 42, T + 20), (cx + 42, T + 42), (cx + 37, T + 42), (cx + 37, T + 27), (cx - 37, T + 27), (cx - 37, T + 42), (cx - 42, T + 42)])
            P(box(cx - 34, T + 28, cx + 34, T + 40), BALL, '#dbe7ff'); P(box(cx - 60, T + 41, cx + 60, ay), '#3d4a68'); s.text(cx, T + 72, 'вал', MUTED, 12, 'middle', halo=False)
        elif i == 6:
            P([(cx - 40, T), (cx + 40, T), (cx + 40, T + 32), (cx + 23, T + 32), (cx, T + 9), (cx - 23, T + 32), (cx - 40, T + 32)])
            P([(cx - 40, T + 38), (cx - 23, T + 38), (cx, T + 61), (cx + 23, T + 38), (cx + 40, T + 38), (cx + 40, T + 70), (cx - 40, T + 70)])
            P([(cx, T + 11), (cx + 24, T + 35), (cx, T + 59), (cx - 24, T + 35)], BALL, '#dbe7ff'); s.line(cx - 19, T + 16, cx + 19, T + 54, '#24407a', 1.2, '6 3 2 3')
        elif i == 8:
            for a, b in ((T, T + 32), (T + 38, T + 70)):
                P(box(cx - 40, a, cx + 40, b))
            for y in (T + 5, T + 57):
                P(box(cx - 40, y, cx + 40, y + 8), BG, DIM)
            ball(cx, T + 35, 16)
            for a in (45, 135, 225, 315): s.circle(cx + 16 * math.cos(math.radians(a)), T + 35 + 16 * math.sin(math.radians(a)), 2.6, ORANGE)
        else:
            P(box(cx - 46, T + 4, cx + 46, T + 26)); P(box(cx - 60, T + 45, cx + 60, ay), '#3d4a68')
            P(box(cx - 40, T + 26, cx + 40, T + 42), '#4a3d2c' if i == 9 else '#24423a', ORANGE if i == 9 else GREEN)
            if i == 11:
                for x in range(-34, 40, 6): s.line(cx + x, T + 27, cx + x, T + 41, GREEN, .8, o=.6)
            s.text(cx, T + 19, 'корпус', MUTED, 11, 'middle', halo=False); s.text(cx, T + 74, 'вал', MUTED, 12, 'middle', halo=False)
            s.text(cx + 50, T + 40, 'зазор' if i == 9 else '0,15–0,25', MUTED, 11)
        for k, (nm, v) in enumerate(zip((FA('r'), FA('a'), 'M'), cap)):
            c = {'+': ON, '±': HALF, '−': OFF}[v]; x = cx - 78 + k * 54
            s.rect(x, y0 + 156, 48, 22, 'none', c, 1.3, 6); s.text(x + 24, y0 + 171, f'{nm} {v}', c, 12, 'middle', v != '−', False)
        s.text(cx, y0 + 197, note, MUTED, 12, 'middle')
    return s


def crossed():
    s = Svg(780, 370, 'Крестовой роликовый подшипник: вид вдоль оси и сечения по соседним роликам')
    cx, cy = 175, 200
    s.text(cx, 32, 'вид вдоль оси, верхняя часть снята', TEXT, 14, 'middle', True)
    s.circle(cx, cy, 128, RING, EDGE, 1.5); s.circle(cx, cy, 104, '#161c29', DIM, 1); s.circle(cx, cy, 78, '#3d4a68', EDGE, 1.3); s.circle(cx, cy, 52, BG, EDGE, 1.5)
    for i in range(16):
        a = i * 22.5; c = ORANGE if i % 2 else GREEN
        x, y = cx + 91 * math.cos(math.radians(a)), cy + 91 * math.sin(math.radians(a))
        s.poly(rot(box(x - 11, y - 11, x + 11, y + 11), x, y, a), c, 1.4, '#4a3d2c' if i % 2 else '#24423a', True)
    s.text(cx, 358, 'соседние ролики повёрнуты на 90°', MUTED, 13, 'middle')
    for x0, c, f, k, t in ((465, ORANGE, '#4a3d2c', 1, 'ролик А'), (665, GREEN, '#24423a', -1, 'ролик Б')):
        y = 175; w = 84; h = 42
        s.poly([(x0 - w, y - 90), (x0 + w, y - 90), (x0 + w, y - 6), (x0 + h - 6, y - 6), (x0, y - h), (x0 - h + 6, y - 6), (x0 - w, y - 6)], EDGE, 1.4, RING, True)
        s.poly([(x0 - w, y + 6), (x0 - h + 6, y + 6), (x0, y + h), (x0 + h - 6, y + 6), (x0 + w, y + 6), (x0 + w, y + 90), (x0 - w, y + 90)], EDGE, 1.4, '#3d4a68', True)
        s.poly([(x0, y - h + 3), (x0 + h - 3, y), (x0, y + h - 3), (x0 - h + 3, y)], c, 1.6, f, True)
        s.line(x0 - k * 34, y - 34, x0 + k * 34, y + 34, c, 1.3, '7 3 2 3')
        for q in (-1, 1):   # сила перпендикулярна оси ролика, сквозь боковую поверхность
            s.arrow(x0 - q * k * 62, y + q * 62, x0 - q * k * 23, y + q * 23, RED, 2.4, 10)
        s.text(x0, 60, t, c, 14, 'middle', True)
        axis(s, x0 - w, x0 + w, 312)
    s.text(465, 104, 'наружное кольцо', MUTED, 12, 'middle', halo=False); s.text(465, 255, 'внутреннее', MUTED, 12, 'middle', halo=False)
    s.text(565, 32, 'сечения по двум соседним роликам', TEXT, 14, 'middle', True)
    s.text(565, 340, 'красным — направление, в котором ролик передаёт силу', MUTED, 13, 'middle')
    return s


def loop():
    s = Svg(780, 230, 'Замкнутый контур положения')
    y = 80
    s.circle(130, y, 20, PANEL, TEXT, 1.8); s.line(118, y, 142, y, DIM, 1); s.line(130, y - 12, 130, y + 12, DIM, 1)
    s.text(98, y - 12, '+', GREEN, 17, 'middle', True); s.text(148, y + 38, '−', RED, 18, 'middle', True)
    for x, w, a, b, c in ((230, 130, 'ПИД', 'считает команду', GREEN), (430, 150, 'мотор', '+ нагрузка', ORANGE)):
        s.rect(x, y - 32, w, 64, PANEL, c, 1.8, 6); s.text(x + w / 2, y - 3, a, c, 15, 'middle', True, False); s.text(x + w / 2, y + 17, b, MUTED, 12, 'middle', halo=False)
    for x1, x2, t, sub in ((24, 108, 'θ*', 'задание'), (150, 228, 'e', 'ошибка'), (360, 428, 'u', 'команда'), (580, 756, 'θ', 'угол вала')):
        s.arrow(x1, y, x2, y, BLUE, 2, 10); m = (x1 + x2) / 2 - 4 + (40 if t == 'θ' else -10 if t == 'θ*' else 0)
        s.text(m, y - 12, t, TEXT, 15, 'middle', True); s.text(m, y + 20, sub, MUTED, 12, 'middle')
    s.circle(640, y, 4, PURPLE); s.poly([(640, y), (640, 180), (512, 180)], PURPLE, 2); s.head(502, 180, math.pi, PURPLE, 10)
    s.rect(380, 154, 122, 52, PANEL, PURPLE, 1.8, 6); s.text(441, 177, 'энкодер', PURPLE, 14, 'middle', True, False); s.text(441, 195, 'измеряет угол', MUTED, 12, 'middle', halo=False)
    s.poly([(380, 180), (130, 180), (130, 112)], PURPLE, 2); s.head(130, 101, -math.pi / 2, PURPLE, 10); s.text(250, 171, 'измеренный угол', PURPLE, 13, 'middle')
    return s


def quad():
    s = Svg(780, 320, 'Квадратурный сигнал энкодера')
    x0, q = 110, 48
    A, B = [1, 1, 0, 0] * 3, [0, 1, 1, 0] * 3
    s.rect(x0, 40, 4 * q, 232, 'rgba(110,168,255,0.06)', 'none', 0, 0)
    for k in range(13): s.line(x0 + k * q, 48, x0 + k * q, 268, '#2a3347', 1)
    for y, seq, c, nm in ((60, A, BLUE, 'A'), (134, B, ORANGE, 'B')):
        pts = [(x0 - 20, y + 44)]
        lev = 0
        for k, v in enumerate(seq):
            if v != lev: pts += [(x0 + k * q, y + 44 * (1 - lev)), (x0 + k * q, y + 44 * (1 - v))]; lev = v
        pts.append((x0 + 12 * q + 12, y + 44 * (1 - lev))); s.poly(pts, c, 2.4); s.text(66, y + 28, nm, c, 17, 'middle', True)
    s.text(66, 214, 'AB', MUTED, 13, 'middle'); s.text(66, 252, 'счёт', MUTED, 13, 'middle')
    for k in range(12):
        s.text(x0 + (k + .5) * q, 214, f'{A[k]}{B[k]}', TEXT, 14, 'middle'); s.text(x0 + (k + .5) * q, 252, str(k + 1), GREEN, 14, 'middle', True)
    s.dim(x0, 34, x0 + 4 * q, 34, 'период = 1 штрих'); s.dim(x0 + 4 * q, 34, x0 + 5 * q, 34, 'сдвиг 90°')
    s.text(x0 + 6 * q, 300, 'вращение вперёд: 10 → 11 → 01 → 00; назад — обратный порядок', MUTED, 13, 'middle')
    return s


FIG.update({
 'loads': (loads(), 'Три типа нагрузки в осевом сечении подшипника. Красным отмечены нагруженные шарики, пунктир показывает линию контакта. Радиальная сила прижимает шарики одной стороны, осевая сдвигает их к борту дорожки, опрокидывающий момент перекашивает внутреннее кольцо.'),
 'catalog': (catalog(), 'Каталог подшипников в осевом полусечении: показана половина над осью, сама ось — штрихпунктир. Значки относятся к одиночному подшипнику: «+» — основная нагрузка, «±» — держит ограниченно, «−» — не рассчитан.'),
 'crossed': (crossed(), 'Крестовой роликовый подшипник. Оба кольца имеют V-образные дорожки со стенками под 45°. Каждый ролик передаёт силу только перпендикулярно своей оси, поэтому соседние ролики развёрнуты на 90°: вместе они держат радиальную силу, осевую в обе стороны и момент.'),
 'loop': (loop(), 'Замкнутый контур положения: измеренный угол $\\theta$ вычитается из задания $\\theta^\\star$, ошибка $e$ идёт в ПИД, ПИД выдаёт команду $u$ на мотор.'),
 'quad': (quad(), 'Квадратурный сигнал инкрементального энкодера: B отстаёт от A на четверть периода. Если считать все фронты обоих каналов, на один штрих приходится 4 отсчёта, а порядок состояний даёт направление.'),
})
