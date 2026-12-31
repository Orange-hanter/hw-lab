"""Мини-схемы справочника, 240×140."""
from svg import *

G = {}
pol_ = lambda cx, cy, r, d: (cx + r * math.cos(math.radians(d)), cy - r * math.sin(math.radians(d)))


def mini(key, label):
    def deco(f):
        s = Svg(240, 140, label, 'glossary-fig'); f(s); G[key] = s; return f
    return deco


def axes(s, x0=24, y0=112, x1=226, y1=14, xl='t', yl=''):
    s.arrow(x0, y0, x1, y0, MUTED, 1.1, 6); s.arrow(x0, y0, x0, y1, MUTED, 1.1, 6)
    s.text(x1 - 2, y0 + 15, xl, MUTED, 12, 'end'); s.text(x0 + 6, y1 + 7, yl, MUTED, 12)


def fn(s, f, a, b, X, Y, c, w=2, k=90, dash=None):
    s.poly([(X(v), Y(f(v))) for v in np.linspace(a, b, k)], c, w, dash=dash)


def arm(s, pts, c=TEXT, w=4, j=4.5, dot=GREEN):
    s.poly(pts, c, w)
    for p in pts[:-1]:
        s.circle(*p, j, PANEL, BLUE, 2)
    s.circle(*pts[-1], 4, dot)


def fk(x, y, l, a):
    pts = [(x, y)]; t = 0
    for L, d in zip(l, a):
        t += math.radians(d); pts.append((pts[-1][0] + L * math.cos(t), pts[-1][1] - L * math.sin(t)))
    return pts


@mini('Базовая система координат', 'Оси x, y, z в основании руки')
def _(s):
    s.poly([(70, 112), (76, 92), (104, 92), (110, 112)], '#8b9ab8', 1.2, '#34405c', True)
    arm(s, fk(90, 86, (46, 44, 22), (62, -72, -20)), '#56658a', 4)
    s.arrow(90, 112, 90, 22, BLUE, 2, 8); s.arrow(90, 112, 206, 112, RED, 2, 8); s.arrow(90, 112, 40, 132, GREEN, 2, 8)
    s.text(78, 28, 'z', BLUE, 14, 'middle', True); s.text(212, 117, 'x', RED, 14, bold=True); s.text(28, 134, 'y', GREEN, 14, 'middle', True)


@mini('DH-параметры', 'Четыре параметра между осями')
def _(s):
    s.line(50, 130, 50, 14, BLUE, 1.2, '6 3 2 3'); s.line(168, 126, 206, 18, PURPLE, 1.2, '6 3 2 3')
    s.line(50, 52, 192, 58, ORANGE, 2.4); s.arrow(36, 112, 36, 52, GREEN, 1.4, 6, both=True)
    s.line(192, 58, 192, 14, DIM, 1, '3 3'); s.arc(192, 58, 34, 90, 71, GREEN, 1.6, 5)
    s.text(120, 48, 'a', ORANGE, 15, 'middle', True); s.text(28, 87, 'd', GREEN, 15, 'end', True); s.text(188, 20, 'α', GREEN, 15, 'end', True)
    s.line(50, 112, 96, 128, BLUE, 1.8); s.line(50, 112, 104, 114, DIM, 1, '3 3'); s.arc(50, 112, 38, -19, -3, GREEN, 1.6, 5); s.text(98, 124, 'θ', GREEN, 15, bold=True)


@mini('Deadband серво', 'Ступенчатый ответ серво на плавную команду')
def _(s):
    axes(s, yl='угол'); X = lambda v: 24 + 190 * v; Y = lambda v: 112 - 86 * v
    s.line(X(0), Y(0), X(1), Y(1), MUTED, 1.5, '4 3')
    p = [];
    for i in range(5):
        p += [(X(i / 5), Y(i / 5 if i else 0)), (X((i + 1) / 5), Y(i / 5))]
    s.poly(p, ORANGE, 2.2); s.text(60, 48, 'команда', MUTED, 12, 'middle'); s.text(178, 98, 'вал', ORANGE, 12, bold=True)
    s.dim(X(.4), Y(.4), X(.6), Y(.4), '', 12)


@mini('Демпфирование наименьших квадратов', 'Скорость сустава около сингулярности')
def _(s):
    axes(s, xl='', yl='скорость сустава'); X = lambda v: 24 + 190 * v; Y = lambda v: 112 - 80 * v
    f = lambda v: min(1.05, .028 / (abs(v - .5) + 1e-4)); g = lambda v: .028 * abs(v - .5) / ((v - .5) ** 2 + .0022)
    fn(s, f, 0, 1, X, Y, RED, 1.8, 160); fn(s, g, 0, 1, X, Y, GREEN, 2.2, 160)
    s.text(X(.5) + 16, 50, 'без λ', RED, 12, bold=True); s.text(X(.72), 92, 'DLS', GREEN, 12, bold=True); s.text(X(.5), 128, 'сингулярность', MUTED, 12, 'middle')


@mini('DOF', 'Рука с шестью осями')
def _(s):
    p = fk(46, 96, (46, 58, 40, 26), (70, -62, 0, -34))
    s.line(20, 122, 220, 122, '#2a3140', 1.5); s.line(46, 122, 46, 96, '#8b9ab8', 8); s.poly(p, TEXT, 5)
    for (x, y), t, dx, dy in ((p[0], '1, 2', -10, 4), (p[1], '3', -4, -12), (((p[1][0] + p[2][0]) / 2, (p[1][1] + p[2][1]) / 2), '4', 2, -12), (p[3], '5', 4, -12), (((p[3][0] + p[4][0]) / 2, (p[3][1] + p[4][1]) / 2), '6', 14, -6)):
        s.circle(x, y, 6, PANEL, BLUE if t in ('1, 2', '3') else ORANGE, 2.2); s.text(x + dx, y + dy, t, TEXT, 13, 'end' if t == '1, 2' else 'middle', True)
    s.circle(*p[-1], 4, GREEN)


@mini('EMA-фильтр', 'Шумный сигнал и сглаженный')
def _(s):
    axes(s); rng = np.random.default_rng(4); x = np.linspace(0, 1, 70); y = .3 + .42 / (1 + np.exp(-(x - .4) * 14)) + rng.normal(0, .075, 70)
    e = [y[0]]
    for v in y[1:]:
        e.append(.18 * v + .82 * e[-1])
    P_ = lambda v: [(26 + 188 * a, 112 - 92 * b) for a, b in zip(x, v)]
    s.poly(P_(y), '#6c7689', 1.1); s.poly(P_(e), GREEN, 2.4); s.text(210, 82, 'датчик', MUTED, 12, 'end'); s.text(210, 98, 'фильтр', GREEN, 12, 'end', True)


@mini('Энкодер', 'Два сигнала со сдвигом 90 градусов')
def _(s):
    def sq(y, o, c, t):
        p = [(34, y)]; lvl = 0
        for i in range(8):
            x = 34 + o + i * 24
            if x > 220: break
            p += [(x, y - 26 * lvl), (x, y - 26 * (1 - lvl))]; lvl = 1 - lvl
        p.append((224, y - 26 * lvl)); s.poly(p, c, 2); s.text(24, y - 8, t, c, 14, 'end', True)
    for i in range(3):
        s.line(46 + i * 48, 22, 46 + i * 48, 116, '#2a3140', 1); s.line(58 + i * 48, 22, 58 + i * 48, 116, '#2a3140', 1)
    sq(56, 12, BLUE, 'A'); sq(104, 24, ORANGE, 'B'); s.arrow(46, 122, 58, 122, MUTED, 1, 4, both=True); s.text(66, 128, 'сдвиг 90°', MUTED, 12)


@mini('FABRIK', 'Проход цепи к цели и обратно к базе')
def _(s):
    a = fk(40, 112, (54, 50, 44), (78, -30, -30)); s.poly(a, '#56658a', 3, dash='5 4')
    T = np.array([172., 84.]); P0 = np.array(a[0]); q = [np.array(p) for p in a]; L = (54, 50, 44)
    for _i in range(12):
        q[3] = T.copy()
        for i in (2, 1, 0): q[i] = q[i + 1] + (q[i] - q[i + 1]) / np.linalg.norm(q[i] - q[i + 1]) * L[i]
        q[0] = P0.copy()
        for i in (0, 1, 2): q[i + 1] = q[i] + (q[i + 1] - q[i]) / np.linalg.norm(q[i + 1] - q[i]) * L[i]
    arm(s, [tuple(p) for p in q]); s.circle(*T, 9, 'none', RED, 1.6); s.text(T[0] + 14, T[1] + 5, 'цель', RED, 12, bold=True); s.text(120, 26, 'старт', MUTED, 12)


@mini('FK / Прямая кинематика', 'Из углов в положение')
def _(s):
    p = fk(40, 112, (62, 60), (60, -42)); s.line(20, 112, 120, 112, '#2a3140', 1.2)
    s.line(*p[1], p[1][0] + 26, p[1][1] - 45, DIM, 1, '3 3'); arm(s, p); s.arc(40, 112, 26, 0, 58, ORANGE, 1.6, 6); s.arc(*p[1], 26, 60, 20, ORANGE, 1.6, 6)
    s.text(70, 100, 'θ₁', ORANGE, 13, bold=True); s.text(p[1][0] + 30, p[1][1] - 18, 'θ₂', ORANGE, 13, bold=True); s.text(p[2][0] + 10, p[2][1] + 5, 'x, z = ?', GREEN, 13, bold=True)


@mini('Feed-forward', 'Предсказанный момент складывается с выходом ПИД')
def _(s):
    s.rect(24, 74, 62, 32, PANEL, BLUE, 1.6, 4); s.text(55, 95, 'ПИД', BLUE, 13, 'middle', True, False)
    s.rect(24, 20, 62, 32, PANEL, ORANGE, 1.6, 4); s.text(55, 41, 'G(q)', ORANGE, 13, 'middle', True, False)
    s.circle(128, 90, 11, PANEL, TEXT, 1.6); s.text(128, 95, '+', TEXT, 15, 'middle', True, False)
    s.arrow(86, 90, 116, 90, BLUE, 1.8, 7); s.poly([(86, 36), (128, 36), (128, 72)], ORANGE, 1.8); s.head(128, 78, math.pi / 2, ORANGE, 7)
    s.arrow(139, 90, 170, 90, TEXT, 1.8, 7); s.rect(172, 74, 54, 32, PANEL, PURPLE, 1.6, 4); s.text(199, 95, 'мотор', PURPLE, 13, 'middle', True, False)


@mini('Гравитационный вектор G(q)', 'Момент в горизонтали и в вертикали')
def _(s):
    s.line(16, 112, 120, 112, '#2a3140', 1.2); arm(s, [(30, 78), (104, 78)]); s.arrow(104, 84, 104, 118, RED, 2.2, 8); s.dim(30, 78, 104, 78, 'плечо', -18, size=12)
    s.text(56, 104, 'момент max', RED, 12, 'middle', True)
    s.line(140, 112, 226, 112, '#2a3140', 1.2); arm(s, [(176, 104), (176, 34)]); s.arrow(176, 40, 176, 76, RED, 2.2, 8); s.text(182, 132, 'момент 0', GREEN, 12, 'middle', True)


@mini('Gimbal lock', 'Две оси карданова подвеса совпали')
def _(s):
    s.circle(62, 66, 44, 'none', BLUE, 3); s.path('M62 22 A16 44 0 0 1 62 110 A16 44 0 0 1 62 22', GREEN, 3); s.line(18, 66, 106, 66, ORANGE, 3)
    s.text(62, 132, 'три оси', MUTED, 12, 'middle')
    s.circle(178, 66, 44, 'none', BLUE, 3); s.circle(178, 66, 33, 'none', GREEN, 3); s.line(178, 10, 178, 122, ORANGE, 2.4, '6 3'); s.text(178, 136, 'две совпали', RED, 12, 'middle', True)


@mini('IK / Обратная кинематика', 'Две конфигурации для одной цели')
def _(s):
    r, z = 118., 26.; D = math.hypot(r, z); L = 72.; b = math.degrees(math.acos(D / 2 / L)); g = math.degrees(math.atan2(z, r))
    for q, c, w in ((g - b, '#6c7689', 3), (g + b, TEXT, 4)):
        p = fk(48, 84, (L, L), (q, -2 * (q - g))); arm(s, p, c, w)
    s.circle(48 + r, 84 - z, 9, 'none', RED, 1.6); s.text(182, 62, 'цель', RED, 13, bold=True)
    s.text(48, 22, 'локоть вверх', TEXT, 12); s.text(136, 128, 'локоть вниз', MUTED, 12)


@mini('Инерционная матрица M(q)', 'Вытянутая рука раскручивается тяжелее согнутой')
def _(s):
    for x, a, t, c in ((22, (0, 0), 'инерция больше', RED), (150, (70, -140), 'меньше', GREEN)):
        p = fk(x, 78, (46, 46), a); arm(s, p); s.circle(*p[-1], 7, ORANGE)
        s.arc(x, 78, 24 if a[0] else 60, -8, -46, c, 1.8, 7); s.text(x + (44 if not a[0] else 30), 134, t, c, 12, 'middle', True)


@mini('Якобиан', 'Скорости суставов дают скорость TCP')
def _(s):
    p = fk(36, 110, (62, 62), (62, -48)); arm(s, p); s.arc(36, 110, 24, 0, 60, ORANGE, 1.8, 7); s.arc(*p[1], 24, 60, 14, ORANGE, 1.8, 7)
    x, y = p[2]; s.add(f'<ellipse cx="{n(x)}" cy="{n(y)}" rx="42" ry="15" fill="rgba(124,224,165,0.12)" stroke="{GREEN}" stroke-width="1.3" transform="rotate(62 {n(x)} {n(y)})"/>')
    s.arrow(x, y, x + 34, y + 26, GREEN, 2.2, 8); s.text(x + 40, y + 34, 'v', GREEN, 14, bold=True); s.text(66, 104, 'ω₁', ORANGE, 13, bold=True); s.text(p[1][0] + 4, p[1][1] - 24, 'ω₂', ORANGE, 13, bold=True)


@mini('Кватернион', 'Поворот вокруг одной оси на угол')
def _(s):
    s.add(f'<ellipse cx="110" cy="78" rx="62" ry="22" fill="rgba(110,168,255,0.06)" stroke="{DIM}" stroke-width="1.2" stroke-dasharray="4 3"/>')
    s.arrow(110, 118, 110, 16, BLUE, 2.2, 8); s.arrow(110, 78, 168, 86, MUTED, 2, 7); s.arrow(110, 78, 138, 58, ORANGE, 2.2, 7)
    s.curve([(110 + 50 * math.cos(t), 78 - 17 * math.sin(t)) for t in np.linspace(-.38, .86, 18)], GREEN, 1.8, 7)
    s.text(120, 26, 'ось (x, y, z)', BLUE, 12, bold=True); s.text(168, 72, 'угол → w', GREEN, 12, bold=True)


@mini('MDH (модифицированная DH)', 'Где стоит система координат звена')
def _(s):
    for y, t, f in ((46, 'DH', 1), (106, 'MDH', 0)):
        s.line(78, y, 190, y, '#56658a', 8)
        for i in (0, 1):
            s.circle(78 + 112 * i, y, 9, PANEL, BLUE, 2)
        x = 78 + 112 * f; s.arrow(x, y, x, y - 32, GREEN, 2, 7); s.arrow(x, y, x + 30, y, ORANGE, 2, 7); s.text(58, y + 5, t, TEXT, 13, 'end', True)
    s.text(148, 68, 'кадр i на дальнем конце', MUTED, 11.5, 'middle'); s.text(134, 132, 'кадр i на ближнем конце', MUTED, 11.5, 'middle')


@mini('Ньютон–Эйлер', 'Скорости идут к схвату, силы обратно')
def _(s):
    p = [(34, 76), (92, 76), (150, 76), (206, 76)]; arm(s, p, TEXT, 5)
    s.arrow(38, 48, 200, 48, BLUE, 1.8, 8); s.text(119, 38, 'скорости и ускорения', BLUE, 12, 'middle', True)
    s.arrow(200, 104, 38, 104, RED, 1.8, 8); s.text(119, 124, 'силы и моменты', RED, 12, 'middle', True)


@mini('Люфт', 'Петля гистерезиса')
def _(s):
    axes(s, xl='команда', yl='угол вала'); s.poly([(44, 104), (150, 34), (190, 34), (84, 104)], ORANGE, 2.2, 'rgba(255,184,107,0.08)', True)
    s.head(104, 64.5, math.atan2(-70, 106), ORANGE, 9); s.head(130, 73.6, math.atan2(70, -106), ORANGE, 9); s.dim(150, 34, 190, 34, 'люфт', -8, size=12)


@mini('PID-регулятор', 'Переходный процесс при разной настройке')
def _(s):
    axes(s); X = lambda v: 24 + 190 * v; Y = lambda v: 112 - 62 * v
    s.line(24, Y(1), 220, Y(1), MUTED, 1.2, '4 3'); fn(s, lambda v: 1 - math.exp(-5 * v) * (math.cos(17 * v) + .3 * math.sin(17 * v)), 0, 1, X, Y, RED, 1.6); fn(s, lambda v: 1 - math.exp(-9 * v) * (1 + 7 * v), 0, 1, X, Y, GREEN, 2.3)
    s.text(214, 44, 'цель', MUTED, 12, 'end'); s.text(74, 22, 'мало D', RED, 12, bold=True); s.text(112, 84, 'настроен', GREEN, 12, bold=True)


def target(s, cx, pts):
    for r in (40, 26, 12):
        s.circle(cx, 58, r, 'none', '#3a465c', 1.3)
    s.line(cx - 5, 58, cx + 5, 58, MUTED, 1.2); s.line(cx, 53, cx, 63, MUTED, 1.2)
    for x, y in pts:
        s.circle(cx + x, 58 + y, 3.2, ORANGE)


@mini('Повторяемость', 'Кучно, но мимо цели')
def _(s):
    target(s, 120, [(22, -18), (26, -14), (19, -13), (24, -21), (28, -19), (21, -16)]); s.text(120, 122, 'кучно, но мимо: повторяемость есть', MUTED, 12, 'middle')


@mini('Точность абсолютная', 'Точно и неточно')
def _(s):
    target(s, 64, [(-20, 14), (16, -22), (24, 10), (-8, -26), (-24, -10), (4, 26)]); target(s, 176, [(2, -3), (-4, 2), (3, 4), (-2, -5), (5, 0), (0, 3)])
    s.text(64, 122, 'разброс', MUTED, 12, 'middle'); s.text(176, 122, 'точно', GREEN, 12, 'middle', True)


def prof(key, label, f, a, c, tv, ta):
    @mini(key, label)
    def _(s):
        axes(s); X = lambda v: 24 + 190 * v; Y = lambda v: 112 - 80 * v
        s.line(24, 112, 24, 112); fn(s, f, 0, 1, X, Y, c, 2.4, 120); s.text(*tv[:2], tv[2], c, 12, 'middle', True)
        if ta:
            s.text(120, 132, ta, MUTED, 12, 'middle')


prof('Полиномиальный профиль (5-й степени)', 'Скорость полинома пятой степени', lambda v: 30 * v ** 2 * (1 - v) ** 2 / 1.875 * .85, None, ORANGE, (119, 84, 'скорость'), 'плавный старт и финиш')
prof('Трапецеидальный профиль', 'Трапеция скорости', lambda v: min(v / .28, 1, (1 - v) / .28) * .8, None, BLUE, (119, 66, 'скорость'), 'разгон, ход, торможение')


def scurve(v):
    r = .34
    u = min(v, 1 - v) / r
    return .8 * (1 if u >= 1 else (2 * u * u if u < .5 else 1 - 2 * (1 - u) ** 2))


prof('S-кривая (jerk-limited)', 'Скорость S-кривой со скруглёнными углами', scurve, None, GREEN, (119, 66, 'скорость'), 'углы трапеции скруглены')


@mini('PWM / ШИМ', 'Ширина импульса задаёт угол')
def _(s):
    for y, w, t, c in ((40, 11, '1000 мкс', BLUE), (78, 17, '1500 мкс', GREEN), (116, 23, '2000 мкс', ORANGE)):
        s.poly([(20, y), (28, y), (28, y - 22), (28 + w, y - 22), (28 + w, y), (118, y), (118, y - 22), (118 + w, y - 22), (118 + w, y), (150, y)], c, 2); s.text(162, y - 6, t, c, 12.5, bold=True)
    s.dim(28, 124, 118, 124, '', 0); s.text(124, 133, 'период 20 мс', MUTED, 12)


@mini('RPY-углы', 'Крен, тангаж и рысканье схвата')
def _(s):
    V = View(100, 80, 1, az=-50, el=24); O = np.zeros(3)
    for d, c, t, L in (((1, 0, 0), RED, 'крен', 82), ((0, -1, 0), GREEN, 'тангаж', 58), ((0, 0, 1), BLUE, 'рысканье', 58)):
        d = np.array(d, float); e = V(d * L); s.arrow(*V(O), *e, c, 2, 8); s.curve([V(q) for q in ring(d * L * .68, d, 13, 0, 280, 30)], c, 1.6, 6)
        s.text(e[0] + (8 if t != 'тангаж' else -6), e[1] + (8 if t != 'рысканье' else 6), t, c, 12.5, 'start' if t != 'тангаж' else 'end', True)


@mini('Рабочее пространство', 'Кольцевая зона, доступная TCP')
def _(s):
    A = [pol_(60, 112, 100, a) for a in np.linspace(0, 128, 40)] + [pol_(60, 112, 44, a) for a in np.linspace(128, 0, 30)]
    s.poly([(max(4, x), y) for x, y in A], BLUE, 1.6, 'rgba(110,168,255,0.14)', True); arm(s, [(60, 112), pol_(60, 112, 48, 80), pol_(68, 65, 52, 8), pol_(120, 58, 22, 0)]); s.line(4, 112, 226, 112, MUTED, 1.2)
    s.text(228, 26, 'TCP достаёт', BLUE, 12, 'end', True)


@mini('Сингулярность', 'Вытянутая рука не может двигаться вдоль себя')
def _(s):
    p = fk(30, 96, (62, 62), (24, 0)); arm(s, p); x, y = p[-1]; u = math.radians(24)
    s.arrow(x, y, x - 34 * math.sin(u), y - 34 * math.cos(u), GREEN, 2.2, 8); s.arrow(x + 8, y - 4, x + 44 * math.cos(u), y - 44 * math.sin(u), RED, 2.2, 8, dash='4 3')
    s.text(x - 20, y - 36, 'можно', GREEN, 12, 'end', True); s.text(x + 14, y + 20, 'нельзя', RED, 12, bold=True); s.text(120, 130, 'оба звена на одной прямой', MUTED, 12, 'middle')


@mini('Сферическая кисть', 'Три оси пересекаются в одной точке')
def _(s):
    s.line(24, 70, 100, 70, '#56658a', 9); s.line(20, 70, 212, 70, ORANGE, 1.2, '7 3 2 3'); s.line(112, 14, 112, 126, GREEN, 1.2, '7 3 2 3'); s.line(66, 101, 200, 10, PURPLE, 1.2, '7 3 2 3')
    s.line(112, 70, 168, 32, TEXT, 5); s.circle(112, 70, 7, RED); s.text(30, 58, 'θ₄', ORANGE, 13, bold=True); s.text(120, 126, 'θ₅', GREEN, 13, bold=True); s.text(202, 26, 'θ₆', PURPLE, 13, bold=True); s.text(124, 88, 'центр кисти', RED, 12, bold=True)


@mini('Stick-slip', 'Движение рывками')
def _(s):
    axes(s, yl='угол'); X = lambda v: 24 + 190 * v; Y = lambda v: 112 - 84 * v
    s.line(X(0), Y(0), X(1), Y(1), MUTED, 1.4, '4 3'); p = [(X(0), Y(0))]
    for i in range(4):
        p += [(X((i + .8) / 4), Y(i / 4)), (X((i + 1) / 4), Y((i + 1) / 4))]
    s.poly(p, RED, 2.2); s.text(168, 106, 'прилип, сорвался', RED, 12, 'middle', True); s.text(100, 52, 'команда', MUTED, 12, 'end')


@mini('TCP', 'Точка между губками схвата')
def _(s):
    s.line(24, 70, 84, 70, '#56658a', 9); s.rect(84, 38, 12, 64, '#3a4763', '#c8d1e3', 1.5, 2)
    for g in (1, -1):
        s.rect(96, 70 + g * 25 - 6, 66, 12, '#3a4763', '#c8d1e3', 1.5, 2)
    s.circle(150, 70, 5, GREEN); s.line(138, 70, 162, 70, GREEN, 1.2); s.line(150, 58, 150, 82, GREEN, 1.2); s.text(172, 75, 'TCP', GREEN, 15, bold=True)


@mini('Теорема Штейнера', 'Момент инерции относительно вынесенной оси')
def _(s):
    s.circle(46, 74, 5, RED); s.text(46, 100, 'ось', RED, 12, 'middle', True); s.rect(118, 48, 74, 52, '#34405c', '#8b9ab8', 1.5, 6); s.circle(155, 74, 4.5, GREEN); s.text(155, 92, 'ЦМ, m', GREEN, 12, 'middle', True)
    s.dim(46, 74, 155, 74, 'd', -38, size=14); s.text(120, 128, 'I = I цм + m·d²', TEXT, 13, 'middle', True)


@mini('Траектория', 'Путь с отметками времени')
def _(s):
    pts = [(28 + 180 * t, 104 - 150 * t * (1 - t) * 1.5 - 26 * t) for t in np.linspace(0, 1, 40)]; s.poly(pts, BLUE, 2)
    for i, t in enumerate((0, .08, .26, .5, .74, .92, 1)):
        k = min(39, round(t * 39)); s.circle(*pts[k], 3.6, ORANGE)
    s.text(28, 122, 't = 0', ORANGE, 12, 'middle', True); s.text(208, 98, 't = T', ORANGE, 12, 'middle', True); s.text(118, 98, 'точки через Δt', MUTED, 12, 'middle')


@mini('Watchdog timer', 'Таймер сбрасывается, пока цикл жив')
def _(s):
    axes(s, yl='счётчик'); s.line(24, 34, 214, 34, RED, 1.4, '5 3'); p = []
    for x in (24, 62, 100):
        p += [(x, 112), (x + 38, 82)]
    p += [(138, 112), (212, 34)]; s.poly(p, BLUE, 2.2); s.text(214, 28, 'сброс МК', RED, 12, 'end', True); s.text(84, 74, 'цикл жив', GREEN, 12, 'middle', True); s.text(196, 96, 'завис', RED, 12, 'middle', True)


@mini('Нулевая поза', 'Рука вытянута вперёд по горизонтали')
def _(s):
    s.line(14, 118, 226, 118, MUTED, 1.2); s.line(40, 118, 40, 62, '#8b9ab8', 9); arm(s, [(40, 62), (104, 62), (162, 62), (200, 62)], TEXT, 5)
    s.dim(40, 62, 40, 118, 'L₁', -20, size=12, rot=False, tx=12, ty=8); s.text(72, 50, 'L₂', TEXT, 12, 'middle'); s.text(133, 50, 'L₃', TEXT, 12, 'middle'); s.text(181, 50, 'L₄', TEXT, 12, 'middle'); s.text(200, 84, 'TCP', GREEN, 12, 'middle', True); s.text(128, 104, 'все углы 0', MUTED, 12, 'middle')
