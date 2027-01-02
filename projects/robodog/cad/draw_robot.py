"""Drawing set of the robot RD-00: general view, kinematic scheme, leg assembly and the parts made in the workshop."""
import sys
from math import cos, degrees, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from dims import p  # noqa: E402
from draw_actuator import AXES  # noqa: E402
import foot_parts as foot  # noqa: E402
import deck_parts  # noqa: E402
from robot import A, HIP, HX, KNEE, L1, L2, SX, TOP  # noqa: E402
from sheets import Drawing, Ink, num  # noqa: E402

FLAT = ((0, 0, -1), (1, 0, 0))        # leg parts laid along the sheet: thigh direction to the right, part z towards the eye
FLAT_EDGE = ((-1, 0, 0), (0, 0, 1))   # the same part seen along its x
CNC = "ISO 2768-mK"


def general(g):
    g.sheet("RD-00 СБ", "a2", kind="Общий вид", scale="1:2", title="Робособака, 8 степеней свободы", number="RD-00 СБ",
            tolerances="Размеры для справок")
    f = g.view("front", 122, 330)
    lv = g.view("left", 318, 330)
    t = g.view("top", 122, 178)
    iso = g.view("iso", 332, 148, scale="1:2.5")
    bom = g.parts_list(levels="top")
    frame = g.part("Хребтина")
    g.faces(f, (-SX[0] / 2, 0, 0), (SX[0] / 2, 0, 0), 24, "horizontal", part=frame)
    g.note(f"База по осям бёдер {num(2 * HX)}; колея по стопам {num(2 * p.LEG_XY[0][1] * 1000 + 0)}; высота оси бедра в стойке {num(p.STAND_H * 1000)};\n"
           f"бедро {num(L1)}, голень {num(L2)}. Габарит в стойке {num(g.model.size[0], 0)} × {num(g.model.size[1], 0)} × {num(g.model.size[2], 0)}.", 24, 92, 2.8, wrap_mm=190)
    g.balloon(f, frame, (120, 44, 1.5), (110, 52), bom)
    g.balloon(f, g.part("Бедро", inside="Бедро в сборе:2"), (12, -100, 8), (110, -18), bom)
    g.balloon(f, g.part("Голень правая"), (6, -80, 5), (110, -50), bom)
    g.balloon(f, g.part("Кривошип", inside="Кривошип в сборе:2"), (d.CRANK, 6, TOP + 5), (110, 34), bom)
    g.balloon(f, g.part("Тяга", inside="Тяга в сборе:2"), (5, -60, 5), (110, 6), bom)
    g.balloon(f, g.part("Подошва", inside=f"{foot.CAP}:2"), (0, 2, 2.5 + p.FOOT_R * 1000), (110, -78), bom)
    g.balloon(f, g.part("Прижим", inside=f"{foot.EYE}:2"), (0, d.CLAMP_V[1], 9), (110, -64), bom)
    g.balloon(lv, g.part("Голень левая"), (-6, -80, 5), (92, -30), bom)
    g.balloon(t, g.part("Крышка", inside="Привод бедра:2"), (d.OD / 2, 0, 9), (110, 4), bom)
    g.balloon(t, g.part("Крышка", 2, inside="Привод колена левый:1"), (d.OD / 2, 0, 9), (110, 46), bom)
    g.balloon(t, g.part("Крышка", 3, inside="Привод колена правый:1"), (d.OD / 2, 0, 9), (110, -46), bom)
    g.balloon(t, g.part("Шея"), (d.HEAD_X[0] + 2, -20, d.HEAD_TOP), (110, -12), bom)
    g.balloon(t, g.part("Губы (П)"), (70, -90, d.BAG[5] + d.LIP_T), (110, -28), bom)
    g.balloon(t, g.part("Каретка"), (d.TRAY[1], 20, d.TRAY_Z + d.TRAY[3]), (110, 26), bom)
    g.note("Технические характеристики\n"
           f"Приводов — 8, передаточное число {num(p.RATIO)}, момент на выходе до {num(p.TAU_PEAK, 1)} Н·м (расчёт, не измерено).\n"
           f"Питание — 3S LiPo 11,1 В, 2200 мА·ч. Связь с приводами — CAN 1 Мбит/с, управление — ESP32-S3.\n"
           f"Масса расчётная {num(p.M_TOTAL)} кг, с головой и пустыми кофрами {num(p.M_TOTAL + sum(m for m, _ in p.kit('LD19', 0, 0)))} кг.\n\n"
           "Технические требования\n"
           "1. Приводы бедра крепить к раме 4 × M3×6 (ISO 7380) в резьбу M3 листа 3 мм, фиксатор средней прочности, 0,8 Н·м.\n"
           "2. Стяжные винты M3×55 (бедро) и M3×60 (колено) затянуть крест-накрест 0,6 Н·м во втулки крышек.\n"
           "3. Ноги FL, RL — левые (RD-06), FR, RR — правые (RD-07), зеркальные; бедро, кривошип и тяга одинаковые.\n"
           "4. Перед первым включением провести каждый сустав рукой от упора до упора: бедро −36…+99°, колено −148…−24°, без других касаний.\n"
           f"5. Модуль на площадке RD-12 — не больше {num(p.PAYLOAD[0], 1)} кг, центр масс внутри риски на каретке, не выше {num(1000 * p.PAYLOAD[1][2], 0)} над осями бёдер; с ним уклон до 4°.\n"
           "6. Жгуты — по RD-00 Э4. Свободная петля у колена " + num(d.CABLE_L, 0) + " мм между стяжками; провести бедро по всему ходу и убедиться, что петля не натянута.\n"
           f"7. Голова RD-13 и кофры RD-14 съёмные. С головой модуль до {num(p.HEAD_PAYLOAD)} кг и без груза в кофрах.", 424, 250, 2.8, wrap_mm=156)


# ------------------------------------------------------------------ kinematic scheme, drawn as symbols from the same numbers as the model
def scheme(g):
    g.sheet("RD-00 К Кинематическая схема", "a3", kind="Схема кинематическая", title="Робособака", number="RD-00 К", tolerances="—")
    a = Ink()                                                  # leg in its plane, 1:2, x forward
    k = 1 / 2
    P = lambda r, q: (k * r * sin(q), -k * r * cos(q))  # noqa: E731
    o, ha = (0, 0), HIP
    knee = tuple(v * -1 if i == 0 else v for i, v in enumerate(P(L1, ha)))
    add = lambda u, v: (u[0] + v[0], u[1] + v[1])  # noqa: E731
    foot = add(knee, (-k * L2 * sin(HIP + KNEE), -k * L2 * cos(HIP + KNEE)))
    # crank: angle A from the direction square to the thigh, as in the model
    pin = (-k * d.CRANK * cos(HIP + A), k * d.CRANK * sin(HIP + A))
    pin2 = add(knee, pin)
    a.line((9, 6), o, (9, -6))
    a.line((9, 10), (9, -10))
    for i in range(6):
        a.line((9, 8 - 3.4 * i), (12, 10 - 3.4 * i), kind="thin")
    a.line(o, knee)
    a.line(knee, foot)
    a.line(o, pin)
    a.line(pin, pin2)
    a.line(knee, pin2)
    for q in (o, knee, pin, pin2):
        a.pivot(*q)
    a.circle(*foot, k * p.FOOT_R * 1000)
    a.line((0, -4), (0, -92), kind="centre")
    a.text(o[0] + 15, o[1] - 1, "O1: M1 (бедро), M2 (кривошип), соосны")
    a.text(knee[0] + 5, knee[1] - 1, "O2")
    a.text(knee[0] / 2 + 5, knee[1] / 2 - 4, f"1 бедро, {num(L1)}")
    a.text(foot[0] + 14, (knee[1] + foot[1]) / 2, f"4 голень, {num(L2)}")
    a.text(pin[0] - 4, pin[1] + 3, f"2 кривошип, {num(d.CRANK)}", align="right")
    a.text((pin[0] + pin2[0]) / 2 - 4, (pin[1] + pin2[1]) / 2, f"3 тяга, {num(L1)}", align="right")
    a.text(-60, 24, "Нога (параллелограммный привод колена), М 1:2", 3.5)
    b = Ink()                                                  # planetary set, half symmetric scheme along the shaft
    b.text(-10, 74, "Привод RD-01 (8 шт.)", 3.5)
    b.line((-12, 0), (92, 0), kind="centre")
    b.line((0, -9), (0, 9), (18, 9), (18, -9), (0, -9))
    b.text(9, -1.5, "M", 4, "centre")
    b.line((18, 0), (42, 0))
    rs, rp, rr = (z * d.M * 0.75 for z in (p.Z_SUN, p.Z_PLANET, p.Z_RING))
    c = (rs + rp)
    b.line((42, -rs), (42, rs))
    b.line((39, rs), (45, rs))
    b.line((39, -rs), (45, -rs))
    b.line((42, rs + 0.8), (42, rs + 2 * rp - 0.8))
    b.line((39, rs + 0.8), (45, rs + 0.8))
    b.line((39, rs + 2 * rp - 0.8), (45, rs + 2 * rp - 0.8))
    b.line((38, rs + 2 * rp + 0.6), (46, rs + 2 * rp + 0.6))
    b.line((42, rs + 2 * rp + 0.6), (42, rs + 2 * rp + 7))
    b.ground(36, 48, rs + 2 * rp + 7)
    b.line((36, c), (58, c), (58, 0), (84, 0))
    for y in (-3, 3):                                          # output bearing
        b.line((68, y), (76, y))
    b.ground(68, 76, 3)
    b.ground(68, 76, -3, -1)
    b.text(30, -rs - 7, f"z1 = {p.Z_SUN}")
    b.text(47, c + 5, f"z2 = {p.Z_PLANET} (3 шт.)")
    b.text(49, rs + 2 * rp + 2, f"z3 = {p.Z_RING}, неподвижен")
    b.text(86, 2, "H — выход")
    b.text(-10, -26, f"i = 1 + z3/z1 = 1 + {p.Z_RING}/{p.Z_SUN} = {num(p.RATIO)};   m = {num(d.M)}, α = {num(p.PRESSURE_DEG)}°", 3)
    b.text(-10, -33, f"соседство сателлитов: 2·aw·sin 60° = {num(2 * d.CD * sin(pi / 3), 1)} > da2 = {num(d.M * (p.Z_PLANET + 2), 1)}", 3)
    b.text(-10, -40, f"сборка: (z1 + z3)/3 = {(p.Z_SUN + p.Z_RING) // 3}, целое; соосность: z3 = z1 + 2·z2 = {p.Z_SUN + 2 * p.Z_PLANET}", 3)
    c = Ink()                                                  # layout of the drives, top view
    c.text(-62, 48, "Расположение приводов (вид сверху)", 3.5)
    c.line((-50, 0), (50, 0))
    c.line((62, 0), (74, 0), kind="thin")
    c.line((71, 1.5), (74, 0), (71, -1.5), kind="thin")
    c.text(62, 3, "вперёд")
    for i, (leg, (x, y)) in enumerate(zip(p.LEGS, p.LEG_XY)):
        s, x0 = (1 if y > 0 else -1), x * 1000 * 0.3
        for j in range(2):
            y0, y1 = s * (2 + 13 * j), s * (13 + 13 * j)
            c.line((x0 - 6, y0), (x0 + 6, y0), (x0 + 6, y1), (x0 - 6, y1), (x0 - 6, y0))
            c.text(x0, (y0 + y1) / 2 - 1.3, f"M{2 * i + j + 1}", 2.8, "centre")
        c.text(x0, s * 31 - (3 if s < 0 else 0), leg, 3.2, "centre")
        c.line((x0, s * 26), (x0, s * 29))
    c.text(-62, -46, "Нечётные — бедро, чётные — колено. CAN: два шлейфа, ID = номер привода.", 2.8)
    n = "Число подвижностей ноги: W = 3·4 − 2·5 = 2 (бедро и колено независимы).\n" \
        f"Угол колена равен углу кривошипа относительно бедра: φ4 = φ2 {num(degrees(d.KNEE_MID), 1).replace("−", "− ")}° (параллелограмм, передаточное отношение 1).\n" \
        f"Кривошип приводится M2, закреплённым на бедре: кинематически развязан с M1.\n" \
        f"Ход: бедро {num(degrees(p.HIP_RANGE[0]), 0)}…{num(degrees(p.HIP_RANGE[1]), 0)}°, колено {num(degrees(p.KNEE_RANGE[0]), 0)}…{num(degrees(p.KNEE_RANGE[1]), 0)}°.\n" \
        f"Угол передачи параллелограмма {num(90 - degrees(p.KNEE_RANGE[1] - p.KNEE_RANGE[0]) / 2, 0)}…90°."
    for name, ink, x, y in (("Нога", a, 92, 250), ("Планетарная передача", b, 238, 196), ("Приводы", c, 98, 78)):
        q = g.q("drawing.symbol.define", ref="symbol", name=name, pieces=ink.p)
        g.q("drawing.symbol.place", symbol=q, anchor={"sheet": g.cur}, at=[x, y])
    g.note(n, 212, 122, 2.8, wrap_mm=185)


def leg(g):
    g.sheet("RD-04 СБ Нога", "a3", kind="Сборочный чертёж", scale="1:1.5", title="Нога левая", number="RD-04 СБ", tolerances="Размеры для справок")
    th = g.part("Бедро в сборе")
    group = [g.part(n).path for n in ("Бедро в сборе", "Кривошип в сборе", "Тяга в сборе", "Голень левая в сборе", foot.CAP, foot.EYE)]
    v = g.view(FLAT, 125, 212, part=th, source={"occurrences": group})
    s = g.section(v, [(-35, 0), (150, 0)], 125, 122, arrows="left")
    g.view("iso_left", 335, 190, scale="1:1.5", source={"occurrences": group})
    bom = g.parts_list(levels="flat")
    g.q("drawing.table.delete", table=bom)
    b, r, c, h = (g.part(n) for n in ("Бедро", "Тяга", "Кривошип", "Голень левая"))
    for part, q, at, text in ((b, (13, -100, 8), (76, 42), "RD-04.01 Бедро"), (r, (-5, -50, 5), (-20, 60), "RD-08.01 Тяга"), (c, (17, 0, 14), (-98, 60), "RD-05.01 Кривошип"),
                              (h, (7, -60, 5), (84, -20), "RD-06.01 Голень")):
        g.call(v, q, at, text, part=part)
    g.note("1. Подшипники 625ZZ вставить в бедро с двух сторон, между внутренними кольцами — втулка RD-04.02.\n"
           "2. Гайку M5 затянуть до выборки люфта, контргайки нет — фиксатор средней прочности; голень проворачивается под собственным весом.\n"
           "3. Подшипники 624ZZ запрессовать в тягу. Пальцы — винты M4×10 с низкой гайкой в шестигранном гнезде.\n"
           "4. Плоскость тяги параллельна плоскости ноги; осевой зазор до головок винтов бедра не менее 1 мм.\n"
           "5. Нога правая — зеркальная, с голенью RD-07. Стопа RD-10 и датчик RD-11 одинаковые, по RD-10 СБ.", 24, 68, 2.8, wrap_mm=200)


def spine(g):
    q = g.part("Хребтина")
    g.sheet("RD-03.01 Хребтина", "a3", q, scale="1:1", tolerances=CNC)
    t = g.view("top", 198, 208)
    g.marks(t)
    x, y, z = SX[0] / 2, SX[1 + 1] / 2, SX[1] / 2
    e = g.view("front", 198, 132)
    g.faces(t, (-x, 0, 0), (x, 0, 0), 40, "horizontal")
    g.faces(t, (0, -y, 0), (0, y, 0), 14, "vertical")
    g.between(t, (-HX, 23, z), (HX, 23, z), 14, tol=0.1, part=q)
    g.faces(e, (0, 40, -z), (0, 40, z), 12, "vertical")
    r = d.FLOOR_R
    thr = [(HX + r * cos(pi / 8 + i * pi / 4) + 1.25, r * sin(pi / 8 + i * pi / 4), z) for i in range(8)]
    g.dia(t, thr[0], (184, -30), override_text="16× M3-6H насквозь\nпо 8 отв. на Ø54")
    hole = g.dia(t, (HX, 23, z), (118, -62), 2)
    g.datum(t, "A", (134, -70), dim=hole)
    g.dia(t, (d.BAY_HOLES[2][0] + 1.7, d.BAY_HOLES[2][1], z), (-20, -62), 6)
    g.dia(t, (d.BRAIN_X + 36 + 1.25, 0, z), (44, -62), override_text="2× M3-6H насквозь\nпод плиту, через 72")
    bx, by = d.on_power(*d.POWER_HOLES[0])
    cx, cy = d.on_power(*d.POWER_HOLES[3])
    g.dia(t, (cx + 1.25, by, z), (-126, 62), override_text="4× M3-6H насквозь\nпод плату питания")
    g.between(t, (cx + 1.25, cy, z), (bx + 1.25, cy, z), -24, part=q)
    g.between(t, (cx + 1.25, by, z), (cx + 1.25, cy, z), -24, "vertical", part=q)
    g.rad(t, (x - 12 + 12 * 0.7071, y - 12 + 12 * 0.7071, z), (188, 42), 4)
    g.between(t, (-86, 37 + 1.7, z), (0, 37 + 1.7, z), 22, part=q)
    g.between(t, (86 + 1.7, -37, z), (86 + 1.7, 37, z), 16, "vertical", part=q)
    g.dia(t, (d.HEAD_HOLES[0][0] + 1.7, d.HEAD_HOLES[0][1], z), (100, 60), 2, "\nпод голову")
    g.frame(t, "position", 0.1, (172, 64), edge=(thr[1][0], thr[1][1], z), datums="A", diameter=True)
    g.note("1. Лист Д16Т 3 мм, фрезеровать за один установ; неплоскостность не более 0,2 мм на всей длине.\n"
           "2. Резьбы M3: 16 отверстий на Ø54 вокруг осей бёдер через 45°, первое под 22,5°.\n"
           "3. Окна облегчения: 4 × 34×20 (центры ±60; ±19) и 2 × 60×18 (0; ±18), углы R4.\n4. Острые кромки притупить 0,3. Покрытие — без покрытия или Ан.Окс.\n"
           f"5. Ø46 — окно под проводку привода и охлаждение платы.\n6. От середины листа: отверстия плиты ({num(d.BRAIN_X - 36)}; 0) и ({num(d.BRAIN_X + 36)}; 0), левое верхнее платы питания ({num(cx)}; {num(by)}), под голову ({num(d.HEAD_HOLES[0][0])}; {num(d.HEAD_HOLES[0][1])}) и ({num(d.HEAD_HOLES[1][0])}; {num(d.HEAD_HOLES[1][1])}).", 24, 108, 2.8, wrap_mm=200)


def rod(g):
    q = g.part("Тяга")
    g.sheet("RD-08.01 Тяга", "a4", q, scale="1:1", tolerances=CNC)
    t = g.view(FLAT, 110, 152)
    g.marks(t)
    s = g.section(t, [(-12, 0), (132, 0)], 110, 110)
    g.view("iso", 236, 156, scale="1:1.5")
    seat = g.dia(t, (d.ROD_BRG[1] / 2, 0, 5), (-52, 26), 2, fit="H7")
    g.datum(t, "G", (-34, 34), dim=seat)
    g.between(t, (d.ROD_BRG[1] / 2, 0, 5), (d.ROD_BRG[1] / 2, -L1, 5), 16, tol=0.03)
    g.rad(t, (0, 9.5, 5), (-72, -20), 2)
    g.rad(t, (5 + 1.2, -9.5, 5), (-30, 22), 4)
    g.faces(s, (0, -8, 0), (0, -8, 5), -10, "vertical", tol=0.05)
    g.note("1. Лист Д16Т 5 мм. Оба гнезда 624ZZ расточить за один установ, непараллельность осей не более 0,03 мм на 5 мм.\n"
           "2. Стержень 10 × 5, паз облегчения 4 мм насквозь длиной 80 + 4.\n3. Острые кромки притупить 0,3.\n4. Кол. 4 шт.; межосевое всех четырёх — в пределах 0,03 от одного настроя.",
           24, 86, 2.6, wrap_mm=88)


def thigh(g):
    q = g.part("Бедро")
    g.sheet("RD-04.01 Бедро", "a3", q, scale="1.5:1")
    t = g.view(FLAT, 165, 205)
    g.marks(t)
    s = g.section(t, [(-42, 0), (135, 0)], 165, 118)
    g.marks(s, **AXES)
    g.view("iso_low", 350, 122, scale="1:1.5")
    z = d.THIGH_T
    g.dia(t, (0, d.BRG[1] / 2 - 2.5, z), (-104, -66))
    g.pcd(t, [(d.BOLT_R * cos(a) + 1.7, d.BOLT_R * sin(a), z - 4) for a in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4)], (-116, 50))
    g.dia(t, (d.BOLT_R * 0.7071 + 3.1, d.BOLT_R * 0.7071, z), (-60, 72), 4, " ↧4; Ø3,4 насквозь")
    g.dia(t, (0, d.OD / 2, z), (-118, 30))
    seat = g.dia(t, (d.KNEE_BRG[1] / 2 + d.FIT / 2, -L1, z), (112, 44), 2, " ↧5 с двух сторон")
    g.datum(t, "H", (146, 60), dim=seat)
    g.dia(t, (0, -L1 - 5.5, z - 5), (118, -44))
    g.rad(t, (0, -L1 - 13, z), (138, 24))
    g.between(t, (0, d.BRG[1] / 2 - 2.5, z), (0, -L1 - 8, z), -26, tol=0.1)
    g.faces(s, (0, -90, 0), (0, -44, z), 10, "vertical")
    g.faces(s, (0, -L1 - 10, z - d.KNEE_T), (0, -L1 - 10, z), -10, "vertical", tol=0.1)
    g.note("1. Печать наружной плоскостью на стол, 5 периметров, заполнение 50 %; корпус подшипников — сплошной.\n"
           "2. Ø16,15 — размер модели с припуском на печать; готовое гнездо Ø16 +0,02…+0,08.\n"
           "3. Фланец выступает на 0,5 мм за плоскость балки; поясок Ø57,6/Ø53 × 0,2 прижимает наружное кольцо 6809 привода колена.\n"
           "4. Перекос осей: ось H параллельна оси фланца в пределах 0,2 мм на 14 мм. Кол. 4 шт.\n"
           f"5. Два выступа внутри Ø53 — упоры колена: вершина на r {num(d.EAR_R[0], 1)}, z 1…8, грани под угол касания {num(degrees((p.KNEE_RANGE[1] - p.KNEE_RANGE[0]) / 2 + d.STOP_GAP), 1)}° в обе стороны "
           "от середины хода.", 24, 82, 2.8, wrap_mm=205)



def paw(g):
    g.sheet("RD-10 СБ Стопа", "a3", kind="Сборочный чертёж", scale="4:1", title="Стопа с датчиком", number="RD-10 СБ, RD-11 СБ", tolerances="Размеры для справок")
    q = g.part("Колпачок")
    v = g.view("top", 86, 205, part=q, source={"occurrences": [g.part(n).path for n in ("Голень левая в сборе", foot.CAP, foot.EYE)]}, scale="1:1")
    s = g.section(v, [(0, -14), (0, 24)], 262, 187, arrows="left")
    g.q("drawing.view.edit", view=s, set={"scale": "4:1"})
    f = d.FOOT_PCB
    for name, at, hint, text in (
            ("Прижим", (-92, 34), (0, 16.6, 8), "RD-11.01 Прижим"),
            ("Винт M2×6 прижима", (-92, 22), (0, 1.9, 2), "Винт M2×6"),
            ("Плата датчика", (-92, 8), (0, 9, d.BLADE_T + f[2]), "Плата robodog-foot"),
            ("Оптодатчик", (-92, -6), (1.5, d.SENSOR_V, 9.5), "Датчик TCPT1300X01"),
            ("Колпачок", (-92, -19), (0, 5.5, d.LIGHT_Z + 0.4), "шторка"),
            ("Винт M2×6 ограничителя", (52, 2), (0, 1.9, 2), "Винт M2×6, ограничитель"),
            ("Колпачок", (52, 30), (0, d.CAP_TOP, -7), "RD-10.01 Колпачок"),
            ("Подошва", (52, -22), (0, 1, 2.5 - p.FOOT_R * 1000), "RD-10.02 Подошва"),
            ("Пружина стопы", (52, -38), (0, -6, 0), "RD-10.03 Пружина")):
        g.call(s, hint, at, text, part=g.part(name))
    g.note("RD-06.01 Голень, лопатка", 276, 250, 3)
    g.note("M 1:1", 48, 122, 3)
    wire, out, free, turns = d.SPRING
    g.note(f"1. Ход колпачка {num(d.TRAVEL)} мм до жёсткого упора лопатки в дно паза. Показано без нагрузки: шторка открывает щель датчика на {num(100 * p.light(0), 0)} %.\n"
           f"2. Пружина RD-10.03: проволока {num(wire)}, наружный Ø{num(out)}, длина {num(free)}, {num(turns, 0)} рабочих витка + 2 поджатых, торцы шлифовать; {num(p.FOOT_K / 1000)} Н/мм; "
           f"в стопе {num(p.FOOT_PRELOAD, 1)} Н без нагрузки и {num(p.FOOT_PRELOAD + p.FOOT_K * p.FOOT_TRAVEL, 1)} Н на упоре.\n"
           "3. Порядок: втулку M2 вплавить в лопатку; припаять провода, положить плату и прижим, винт не затягивать; вложить пружину, надеть колпачок, ввернуть ограничитель; "
           "сдвигом платы ±1 мм выставить сигнал без нагрузки на 96 % полного, затянуть прижим; натянуть подошву до щелчка валика.\n"
           "4. Колпачок ходит по лопатке под собственным весом, без заеданий. Смазка — сухой фторопласт, не масло: пыль и плёнка на датчике.\n"
           "5. Провода 3 × 30 AWG скрутить, вести по ребру голени к колену, петля по RD-00 Э4. Кол. 4 шт.", 24, 92, 2.8, wrap_mm=205)


def cap(g):
    q = g.part("Колпачок")
    g.sheet("RD-10.01 Колпачок", "a3", q, scale="3:1")
    t = g.view(((0, -1, 0), (0, 0, 1)), 85, 225)
    g.marks(t)
    s = g.section(t, [(0, -12), (0, 12)], 205, 205, arrows="left")
    w = g.section(t, [(-14, 2.5), (14, 2.5)], 85, 114)
    g.view("iso", 340, 215, scale="3:1")
    b, room, top = d.BLADE_W / 2 + d.GUIDE, d.ROOM, d.CAP_TOP
    z0, z1 = -d.GUIDE, d.BLADE_T + d.GUIDE
    g.faces(s, (3, 8, z0), (5.8, 8, z1), 12, "vertical", tol=0.05)
    g.faces(s, (0, top, -5), (4, -d.TRAVEL, 1), 10, "horizontal")
    g.faces(s, (0, top, -5), (0, d.SPRING_V, 2.5), 18, "horizontal", tol=0.1)
    g.faces(w, (-b, 8, 3), (b, 8, 3), 12, "horizontal", tol=0.05)
    g.faces(t, (-room[0] / 2, 10, 6), (room[0] / 2, 10, 6), 20, "horizontal")
    g.faces(t, (-room[2] / 2, 10, 9), (room[2] / 2, 10, 9), 27, "horizontal")
    g.cyl(w, (0, 12, d.BALL_Z + d.COLLAR_R), -70)
    g.cyl(w, (0, 9, d.BALL_Z + d.CAP_R), -56)
    g.cyl(w, (0, 6.5, d.BALL_Z + d.BEAD_R), -64)
    g.faces(w, (0, top, -5), (0, d.SOLE_TOP + 0.2, -8), 14, "vertical")
    g.cyl(s, (d.SPRING_HOLE / 2, -5, d.BALL_Z), -14)
    g.cyl(s, (0.85, d.KEEPER_V, -2), -12)
    g.cyl(s, (2.1, d.KEEPER_V, -6), -20)
    g.note(f"1. Чёрный PETG, проверить непрозрачность на 950 нм: датчик за пластиной 1,2 мм не должен видеть свой светодиод.\n2. Печать открытой стороной вверх, 100 %, слой 0,12; поддержка только под шторкой.\n"
           f"3. Шторка толщиной {num(d.SHUTTER_T)}: на высоте {num(d.SHUTTER_V)} от центра шара её кромка в {num(d.LIGHT_Z - z0)} от дальней стенки паза, наклон {num(d.SHUTTER_SLOPE)} мм/мм.\n"
           f"4. Паз {num(2 * b)} × {num(z1 - z0)} — направляющая, подогнать по лопатке: зазор {num(d.GUIDE)} на сторону.\n5. Ø1,7 — под самонарезание винта M2. Кол. 4 шт.", 190, 130, 2.8, wrap_mm=200)


def crank(g):
    q = g.part("Кривошип")
    g.sheet("RD-05.01 Кривошип", "a4", q, scale="2:1")
    t = g.view("top", 78, 142)
    g.marks(t)
    s = g.section(t, [(-26, 0), (32, 0)], 212, 160)
    g.marks(s, **AXES)
    g.view("iso", 200, 100, scale="1:1")
    z = d.THIGH_T + 6
    g.dia(t, (0, 8.5, z), (-46, 42))
    g.dia(t, (d.OUT_R * cos(2 * pi / 3) + 4.25, d.OUT_R * sin(2 * pi / 3), z), (6, 52), 3, " ↧8; Ø4,4 насквозь")
    g.dia(t, (d.CRANK + 2.05, 0, z + 0.5), (52, 34))
    g.pcd(t, [(d.OUT_R * cos(2 * pi * i / 3) + 4.25, d.OUT_R * sin(2 * pi * i / 3), z) for i in range(3)], (-46, -48))
    g.between(t, (0, 8.5, z), (d.CRANK + 2.05, 0, z + 0.5), -48, tol=0.05)
    g.faces(s, (-10, 0, 0), (-12, 0, z), 10, "vertical")
    g.faces(s, (25, 4, z - 5), (22, 3, z), -10, "vertical")
    g.note("1. Печать ступицей на стол, сплошное заполнение.\n2. Гнездо гайки M4 — шестигранник 7,2 × 2,4 с нижней стороны рычага.\n"
           "3. Ø4,1 развернуть после печати: палец без люфта.\n"
           f"4. Выступ {num(d.LUG_W, 0)} мм до r {num(d.LUG_R, 1)}, z 0…{num(d.LUG_H, 1)} — упор колена, на нём отбойник RD-05.02.\n5. Кол. 4 шт.", 24, 60, 2.6, wrap_mm=88)


def shank(g):
    q = g.part("Голень левая")
    x, y = d.CRANK * cos(-d.KNEE_MID), d.CRANK * sin(-d.KNEE_MID)
    g.sheet("RD-06.01 Голень левая", "a3", q, scale="1.5:1")
    t = g.view(FLAT, 160, 215)
    g.marks(t)
    s = g.section(t, [(-20, 0), (135, 0)], 160, 140)
    g.marks(s, **AXES)
    g.view("iso", 345, 190, scale="1:1")
    g.dia(t, (2.55, 0, 5), (-104, -28), note=" ось колена")
    g.dia(t, (x + 2.05, y, 5.5), (-80, 52), note=" палец тяги")
    g.between(t, (2.55, 0, 5), (x + 2.05, y, 5.5), 24, "aligned", tol=0.05)
    g.rad(t, (11, 0, 5), (-58, 36))
    w = d.BLADE_W / 2
    on = lambda u, v, z=5.0: (*d.from_foot(u, v), z)  # noqa: E731
    g.faces(t, on(-w, 8, 2), on(w, 8, 2), 14, "aligned", tol=0.05)
    hole = on(1.6, d.CLAMP_SCREW_V)
    g.dia(t, hole, (112, 40), note=" ↧4 под втулку M2")
    g.between(t, (2.55, 0, 5), hole, -34, tol=0.1)
    g.between(t, (2.55, 0, 5), hole, -14, "vertical", tol=0.1)
    line = [(-y_, x_) for x_, y_ in (d.from_foot(0, -4), d.from_foot(0, 24))]
    g.section(t, line, 330, 120, arrows="left")
    g.faces(s, (0, 8, 0), (0, 8, 5), 10, "vertical")
    g.note(f"1. Печать плоскостью z = 0 на стол, 5 периметров, заполнение 50 %.\n2. Угол между осью голени и рычагом {num(180 - degrees(-d.KNEE_MID) + 0, 1)}° задан серединой хода колена.\n"
           f"3. Гнездо гайки M4 — шестигранник 7,2 × 2,4 со стороны бедра.\n4. Лопатка стопы {num(d.BLADE_W)} × {num(d.BLADE_T)} наклонена к оси на {num(degrees(d.TILT), 1)}°: в стойке она вертикальна. Её грани — направляющая колпачка: без слоновьей ноги и наплывов.\n"
           f"5. Отверстие Ø3,2 ↧4 под вплавляемую втулку M2; паз {num(d.KEEPER_SLOT[0])} × {num(d.KEEPER_SLOT[1])} со стороны стола — под винт ограничителя.\n6. Ребро 5 × 7 по оси, скосы 45°. Кол. 2 шт.; голень правая RD-07.01 — зеркально, 2 шт.", 24, 92, 2.8, wrap_mm=205)


def pads(g):
    """Both bumpers on one sheet: they are printed together."""
    a, b = g.part("Отбойник бедра"), g.part("Отбойник колена")
    g.sheet("RD-03.04 Отбойники", "a4", a, scale="4:1", title="Отбойники бедра и колена", number="RD-03.04, RD-05.02")
    r0, r1 = d.FIN_R
    m, z = (r0 + r1) / 2, d.Z_TOP + 1.6
    down = ((0, 0, 1), (0, 1, 0))                              # seen from the open side
    t = g.view(down, 62, 146)
    s = g.section(t, [(m, 12), (m, -12)], 112, 146)
    h = d.HIP_PAD
    g.faces(t, (-m, -h, z + 3), (-m, h, z + 3), 24, "vertical")
    g.faces(t, (-m, -d.FIN_W / 2, z + 3), (-m, d.FIN_W / 2, z + 3), 17, "vertical")
    g.faces(s, (-m, d.FIN_W / 2 + 0.5, z), (-m, 0, d.Z_TOP + d.FIN_H + 1), -10, "horizontal")
    u = g.view(down, 182, 146, part=b)
    g.view("iso_low", 248, 156, scale="2:1")
    g.view("iso_low", 248, 116, part=b, scale="2:1")
    g.faces(u, (-23, -d.KNEE_PAD, 4), (-23, d.KNEE_PAD, 4), 24, "vertical", part=b)
    g.note("RD-03.04, бедро, 4 шт.", 76, 192, 3)
    g.note("RD-05.02, колено, 4 шт.", 156, 186, 3)
    g.note(f"1. TPU 95A, печать закрытой стороной на стол, 100 %.\n2. Стенка у пальца {num(d.PAD_BASE)}, полость {num(d.PAD_GAP)} (бедро) и {num(d.KNEE_GAP)} (колено), наружная стенка {num(d.PAD_SKIN)} и {num(d.KNEE_SKIN)}: "
           "стенка прогибается до дна полости, дальше упор жёсткий.\n3. Надеть с натягом, каплю клея на торец. Менять при трещине стенки.", 24, 56, 2.6, wrap_mm=88)
    return s


def harness(g):
    """Wiring as a scheme: what connects to what, wires, lengths."""
    g.sheet("RD-00 Э4 Схема жгутов", "a3", kind="Схема соединений", title="Робособака", number="RD-00 Э4", tolerances="—")
    k = Ink()

    def box(x, y, w, h, *lines):
        k.line((x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y))
        for i, q in enumerate(lines):
            k.text(x + w / 2, y + h / 2 + 2.6 * (len(lines) - 1) - 5.2 * i - 1.4, q, 2.8, "centre")

    box(147, 78, 66, 26, "Узел питания", "robodog-power")
    box(118, 112, 30, 16, "STOP, ON", "RD-12")
    box(212, 112, 30, 16, "модуль", "RD-12.04")
    k.line((133, 112), (133, 108), (155, 108), (155, 104), kind="thin")
    k.line((227, 112), (227, 108), (205, 108), (205, 104))
    k.line((180, 78), (180, 66), kind="thin")
    for x, y, t in ((137, 109, "W9"), (213, 109, "J7"), (182, 71, "W8"), (182, 109, "W7")):
        k.text(x, y, t, 2.8)
    box(147, 44, 66, 22, "ESP32-S3, трансивер CAN", "плита RD-03.03")
    box(162, 116, 36, 14, "АКБ 3S, XT60")
    k.line((180, 116), (180, 104))
    box(165, 20, 30, 13, "лидар", "RD-13")
    k.line((180, 33), (180, 44), kind="thin")
    k.text(182, 37, "W10", 2.8)
    for sx, ends, tag in ((-1, (("FL", 1), ("FR", 3)), "S1"), (1, (("RL", 5), ("RR", 7)), "S2")):
        x = 180 + sx * 62
        k.circle(x, 91, 3)
        k.text(x, 96, tag, 2.8, "centre")
        k.circle(x, 55, 3)
        k.text(x, 46.5, tag + "c", 2.8, "centre")
        k.line((180 + sx * 33, 91), (x - sx * 3, 91))
        k.line((180 + sx * 33, 55), (x - sx * 3, 55), kind="thin")
        k.text(180 + sx * 45, 93, "W1", 2.8, "centre")
        k.text(180 + sx * 45, 57, "W2", 2.8, "centre")
        for j, (leg_, n) in enumerate(ends):
            y = 104 if j == 0 else 26
            hx, kx = 180 + sx * 110, 180 + sx * 158
            box(hx - 14, y, 28, 20, f"M{n} {leg_}", "бедро")
            term = "R20 = 120" if j == 0 else "без R20"
            box(kx - 14, y, 28, 20, f"M{n + 1} {leg_}", "колено", term)
            fy = y + 26 if j == 0 else y - 19
            box(kx - 14, fy, 28, 13, "датчик стопы", "robodog-foot")
            k.line((kx, y + 20), (kx, fy), kind="thin") if j == 0 else k.line((kx, y), (kx, fy + 13), kind="thin")
            k.text(kx + 2, y + 21.6 if j == 0 else y - 4.4, "W6", 2.8)
            a, b = y + 14, y + 6
            for y0, y1, xx, kind in ((91, a, x + sx * 10, "visible"), (55, b, x + sx * 16, "thin")):
                k.line((x + sx * 3, y0), (xx, y0), (xx, y1), (hx - sx * 14, y1), kind=kind)
            k.line((hx + sx * 14, a), (kx - sx * 14, a))
            k.line((hx + sx * 14, b), (kx - sx * 14, b), kind="thin")
            k.text((hx + kx) / 2, a + 2, "W4", 2.8, "centre")
            k.text((hx + kx) / 2, b + 2, "W5", 2.8, "centre")
            k.text(x + sx * 26, a + 2, "W3", 2.8, "centre")
    words = [q for q in k.p if "text" in q]                     # a symbol takes at most 64 texts
    for i, pieces in enumerate(([q for q in k.p if "text" not in q] + words[:60], words[60:])):
        q = g.q("drawing.symbol.define", ref="symbol", name=f"Жгуты {i + 1}", pieces=pieces)
        g.q("drawing.symbol.place", symbol=q, anchor={"sheet": g.cur}, at=[26, 142])

    tb = Ink()
    rows = (("Поз.", "Откуда — куда", "Провод", "Рез, мм", "Кол.", "Концы"),
            ("W1", "узел питания — S1, S2", "2 × 16 AWG силикон", "270, 130", "1 + 1", "пайка: J2 — S1, J3 — S2"),
            ("W2", "трансивер — S1c, S2c", "3 × 26 AWG, CANH/CANL свить", "170", "2", "пайка"),
            ("W3", "S1, S2 — привод бедра", "2 × 18 AWG + 3 × 26 AWG", "80", "4", "VBAT, GND — пайка на TP1, TP2; CAN — GH 3 pin в J1"),
            ("W4", "бедро — колено, питание", "2 × 18 AWG силикон", "175", "4", "пайка на TP1, TP2 обеих плат"),
            ("W5", "бедро — колено, CAN", "3 × 26 AWG, CANH/CANL свить", "175", "4", "GH 3 pin: J2 бедра — J1 колена"),
            ("W6", "датчик стопы — колено", "3 × 30 AWG силикон, скрутить", "300", "4", "пайка на W1–W3 платы robodog-foot; GH 4 pin в J3: 1 +3V3, 2 LED, 3 OUT"),
            ("W7", "АКБ — узел питания", "2 × 14 AWG силикон", "180", "1", "XT60 (штыри) — пайка на J1, через окно (−60; −19) хребтины"),
            ("W8", "узел питания — мозг", "12 × 28 AWG", "150", "1", "GH 12 pin в J6; дальше к контактам ESP32-S3 devkit"),
            ("W9", "STOP, ON — узел питания", "2 × 26 AWG", "130", "2", "XH 2 pin: J4 — STOP (NC), J5 — ON"),
            ("W10", "лидар — мозг", "4 × 28 AWG", "220", "1", "LD19, ZH 4 pin: 1 TX — в UART ESP32-S3, 2 PWM и 3 — GND, 4 +5 В"))
    cols = (0, 14, 66, 126, 144, 157, 292)
    for i, row in enumerate(rows):
        for x, cell in zip(cols, row):
            tb.text(x + 1.5, -6 * i - 4.3, cell, 2.6)
    for i in range(len(rows) + 1):
        tb.line((0, -6 * i), (cols[-1], -6 * i), kind="visible" if i < 2 else "thin")
    for x in cols:
        tb.line((x, 0), (x, -6 * len(rows)), kind="thin")
    words = [q for q in tb.p if "text" in q]
    for i, pieces in enumerate(([q for q in tb.p if "text" not in q] + words[:60], words[60:])):
        q = g.q("drawing.symbol.define", ref="symbol", name=f"Таблица жгутов {i + 1}", pieces=pieces)
        g.q("drawing.symbol.place", symbol=q, anchor={"sheet": g.cur}, at=[24, 139])
    g.note("1. Толстая линия — питание, тонкая — CAN. S1, S2 — скрутка с пайкой у окна Ø46 хребтины; правый привод бедра питается через окно.\n"
           "2. CAN — одна линия от M2 через M1, S1c, трансивер, S2c и M5 до M6; терминаторы 120 Ом (R20) только на M2 и M6. "
           "Ветви FR и RR — ответвления не длиннее 0,3 м.\n"
           f"3. W4 и W5 связать в жгут Ø{num(d.CABLE_D, 0)}; свободная петля между стяжками {num(d.CABLE_L, 0)} мм, радиус изгиба не менее 10 мм.\n"
           f"4. W6 вести по ребру голени; свободная петля у колена {num(d.FOOT_WIRE_L, 0)} мм между стяжками на ребре и на полке бедра, радиус изгиба не менее 4 мм.\n"
           "5. Длины — по модели, уточнить по месту. W1, W2 вести по хребтине под платами, стяжки — через окна облегчения.\n"
           "6. W7 подключать последним. Перед этим J5 выключить.", 24, 46, 2.8, wrap_mm=205)


def bay(g):
    q = g.part("Батарейный отсек")
    l, h, w, _ = d.BAY
    z = SX[1] / 2
    g.sheet("RD-03.02 Отсек", "a3", q, scale="1:1.5")
    t = g.view("bottom", 100, 215)
    g.marks(t)
    s = g.section(t, [(-100, 0), (100, 0)], 100, 142)
    g.view("top", 262, 215)
    g.view("iso_low", 290, 140)
    g.faces(t, (-l / 2, 0, z + 20), (l / 2, 0, z + 20), 12, "horizontal")
    g.faces(t, (0, -h / 2, z + 20), (0, h / 2, z + 20), 12, "vertical")
    g.dia(t, (d.BAY_HOLES[0][0] + 2, d.BAY_HOLES[0][1], z), (-20, -42), 6, " ↧7 под втулку M3")
    g.faces(s, (l / 2 - 0.6, 0, z), (40, 5, z + w), 10, "vertical")
    g.note("1. Печать дном на стол, стенка 1,2 (3 периметра), без поддержек.\n2. Втулки M3×5,7 — 6 шт., вплавить заподлицо с фланцем.\n"
           "3. Рёбра-ложементы 1,6 × 14 через 112 мм держат батарею; они ближе к стенке с вырезом, это перёд. Крепить двумя стяжками через щели.\n4. Батарею ставить проводами назад. Габарит 106 × 34 × 26 проверить по купленной.", 24, 92, 2.8, wrap_mm=200)


def spacer(g):
    q = g.part("Втулка дистанционная")
    g.sheet("RD-04.02 Втулка дистанционная", "a4", q, scale="5:1", tolerances=CNC)
    t = g.view("top", 72, 142)
    g.marks(t)
    s = g.section(t, [(-5, 0), (5, 0)], 168, 142)
    g.marks(s, **AXES)
    g.view("iso", 250, 142, scale="4:1")
    g.dia(t, (0, 2.6, 4), (34, 34))
    g.cyl(s, (-4, 0, 2), 14)
    ln = g.faces(s, (-3.3, 0, 0), (-3.3, 0, 4), -10, tol=(0.05, 0.0))
    g.datum(s, "J", (-34, -22), edge=(-4, 0, 0))
    g.frame(s, "parallelism", 0.01, (22, -24), edge=(4, 0, 4), datums="J")
    g.note("1. Точить из Д16Т, торцы за один установ.\n2. Длина 4 +0,05: наружные кольца 625 упираются в бедро, внутренние — во втулку.\n3. Кол. 4 шт.", 24, 66, 2.8, wrap_mm=85)
    return ln


def deck(g):
    q = g.part("Дека")
    l, w, t_ = d.DECK
    top, low = d.DECK_TOP, d.DECK_Z
    g.sheet("RD-12.01 Дека", "a3", q, scale="1:1.25")
    t = g.view("top", 130, 200)
    g.marks(t)
    b = g.view("bottom", 300, 200, scale="1:2")
    f = g.view("front", 130, 118)
    lv = g.view("left", 258, 118)
    g.view("iso_low", 366, 108, scale="1:3")
    g.faces(t, (-l / 2, -20, low + 1), (l / 2, 20, low + 1), 24, "horizontal")
    g.faces(t, (40, -w / 2, low + 1), (-20, d.EAR[2], low + 1), 16, "vertical")
    g.dia(t, (80 + 2, 30, top), (110, 62), len(deck_parts.inserts() + deck_parts.locks()), " насквозь\nпод втулку M3×4")
    g.dia(t, (d.ESTOP[0] + d.ESTOP[2] / 2, d.ESTOP[1], top), (50, 82), note=" кнопка")
    g.between(t, (-80 + 2, -30, top), (80 + 2, -30, top), -38, part=q)
    g.between(t, (80 + 2, -30, top), (80 + 2, 30, top), -18, "vertical", part=q)
    g.between(t, (-72 + 2, -deck_parts.RAIL_Y, top), (72 + 2, -deck_parts.RAIL_Y, top), -14, part=q)
    g.between(t, (72 + 2, -deck_parts.RAIL_Y, top), (72 + 2, deck_parts.RAIL_Y, top), -34, "vertical", part=q)
    g.faces(lv, (-85, d.DECK[1] / 2 - 20, top), (0, deck_parts.Y0 + 1, d.FLANGE[1]), 12, "vertical")
    g.note(f"1. Печать верхней плоскостью на стол, 4 периметра, заполнение 40 %, без поддержек.\n2. Сетка втулок M3×4: шаг 20, ряды y = ±10 и ±30 от плоскости хребтины, без (−60; 10) и (−80; 10). "
           f"Вплавить 13: 6 под рейки, 2 под кофры, 1 под замок (80; 10), 4 по углам сетки; остальные — по месту.\n3. Винт модуля входит в деку не глубже 5,5 мм: под ней крышка отсека.\n"
           f"4. Три Ø3,4 во фланце на {num(top - 37)} ниже верха — под верхние винты отсека, теперь M3×12.\n"
           f"5. Вырезы под кнопку Ø{num(d.ESTOP[2])} и выключатель {num(d.ROCKER[2])} × {num(d.ROCKER[3])} сверить с купленными.\n6. Кромка хребтины входит между фланцем и гребнем, зазор {num(d.RIDGE[0])}: момент от кнопки и модуля держит паз, а не винты.\n7. Окно {num(d.OPENING[1] - d.OPENING[0], 0)} × {num(d.OPENING[3] - d.OPENING[2], 0)} — над разъёмом J7 платы питания.", 24, 72, 2.8, wrap_mm=200)
    return b, f


def rails(g):
    q = g.part("Рейка левая")
    x0, x1, y0, y1 = d.RAIL
    top = d.LIP_Z + d.LIP[2]
    g.sheet("RD-12.02 Рейка", "a4", q, scale="1:1", title="Рейка левая и правая", number="RD-12.02, RD-12.03")
    t = g.view("top", 118, 160)
    g.marks(t)
    f = g.view("front", 118, 130)
    g.view("iso", 242, 166, scale="1:2")
    g.faces(t, (x0, 48, d.DECK_TOP + 2), (x1, 48, d.DECK_TOP + 2), 10, "horizontal")
    g.dia(t, (-72 + 1.7, deck_parts.RAIL_Y, top), (-70, 30), 3)
    g.between(t, (-72 + 1.7, deck_parts.RAIL_Y, top), (72 + 1.7, deck_parts.RAIL_Y, top), 18, part=q)
    g.faces(f, (0, y0, d.DECK_TOP), (0, y0, top), 10, "vertical")
    g.faces(t, (20, y0, d.DECK_TOP + 2), (20, y1, d.DECK_TOP + 2), -12, "vertical")
    g.note(f"1. Печать внешней боковой стороной на стол, 100 %. По одной левой и правой.\n2. Губки 14 × {num(d.LIP[1])} × {num(d.LIP[2])} на x ±50, зазор над кареткой 0,3.\n"
           "3. Винты M3×12 во втулки деки, 0,5 Н·м.", 24, 66, 2.6, wrap_mm=88)


def tray(g):
    q = g.part("Каретка")
    x0, x1, w, t_, r = d.TRAY
    z = d.TRAY_Z + t_
    g.sheet("RD-12.04 Каретка", "a3", q, scale="1:1")
    t = g.view("top", 130, 205)
    g.marks(t)
    s = g.section(t, [(0, -60), (0, 60)], 290, 215)
    g.view("iso_low", 335, 118, scale="1:1.8")
    g.faces(t, (x0, 0, z - 1), (x1, 0, z - 1), 14, "horizontal")
    g.faces(t, (0, -w, z - 1), (0, w, z - 1), 12, "vertical")
    g.dia(t, (-80 + 20 + 1.7, -30, z), (-98, -62), sum(x > x0 for x, _ in d.GRID))
    g.between(t, (-60 + 1.7, -30, z), (80 + 1.7, -30, z), -28, part=q)
    g.between(t, (40 + 1.7, -30, z), (40 + 1.7, 30, z), 62, "vertical", part=q)
    g.note(f"1. Печать листом на стол, 4 периметра, 40 %, без поддержек.\n2. Сетка Ø3,4 повторяет втулки деки, шаг 20. Модуль крепить снизу винтами M3 с головкой не выше {num(r - 0.5)}.\n"
           f"3. Опустить на деку на {num(d.TRAY_SHIFT, 0)} мм вперёд от места, задвинуть назад под губки до упора, затянуть винт-барашек в ({num(d.TRAY_LOCK[0], 0)}; {num(d.TRAY_LOCK[1], 0)}).\n"
           f"4. Полозья и вырезы без наплывов: ход по рейкам свободный.\n5. Риска {num(d.MARK[0])} × {num(d.MARK[1])}: x {num(1000 * p.PAYLOAD_X[0], 0)}…{num(1000 * p.PAYLOAD_X[1], 0)}, y ±{num(1000 * p.PAYLOAD_Y)} от середины робота. Центр масс модуля — внутри неё: сзади неё робот кренится на развороте.", 24, 92, 2.8, wrap_mm=200)
    return s


def neck(g):
    q = g.part("Шея")
    x0, x1 = d.HEAD_X
    half, z, t_ = d.HEAD_PLATE
    top, xf = d.HEAD_TOP, d.FACE[0] + d.FACE[1]
    g.sheet("RD-13.01 Шея", "a3", q, scale="1:1")
    t = g.view("top", 90, 212)
    g.marks(t)
    f = g.view("front", 90, 140)
    lv = g.view("left", 190, 140)
    g.view("iso", 300, 215, scale="1:1")
    g.view("iso_low", 300, 140, scale="1:1")
    g.faces(t, (x0, 0, z + 1), (xf, 0, z + 1), 24, "horizontal")
    g.faces(t, (130, -half, z + 1), (130, half, z + 1), 22, "vertical")
    r = d.LIDAR_HOLE / 2
    g.dia(t, (d.LIDAR_X + 21.5 + r, 21.5, top), (62, 44), 7, " насквозь\n4 под C1, 3 под LD19")
    g.between(t, (d.LIDAR_X - 21.5 + r, -21.5, top), (d.LIDAR_X + 21.5 + r, -21.5, top), -18, part=q)
    g.between(t, (d.LIDAR_X - 21.5 + r, -21.5, top), (d.LIDAR_X - 21.5 + r, 21.5, top), -14, "vertical", part=q)
    g.between(f, (d.HEAD_HOLES[0][0] + 1.7, -d.CHEEK[1] - 1.65, d.HEAD_HOLES[0][1]), (d.HEAD_HOLES[1][0] + 1.7, -d.CHEEK[1] - 1.65, d.HEAD_HOLES[1][1]), -16, part=q)
    g.faces(lv, (150, 3, d.CHEEK[2]), (130, 0, top), 20, "vertical")
    g.note(f"1. Печать площадкой на стол, 4 периметра, 40 %, без поддержек.\n2. Щёки надеть на верхнюю кромку хребтины до упора, два винта M3×14 с гайками через отверстия ({num(d.HEAD_HOLES[0][0])}; {num(d.HEAD_HOLES[0][1])}) и "
           f"({num(d.HEAD_HOLES[1][0])}; {num(d.HEAD_HOLES[1][1])}), 0,5 Н·м.\n3. Отверстия Ø{num(2 * r)} под лидар, ось в {num(d.LIDAR_X)} мм от середины робота: 43 × 43 — RPLIDAR C1, винты M2,5 снизу, входят не глубже 4 мм; "
           f"треугольник 46,8 × 31,92 — LD19 (STL-19P, D500), винты M2,5 с гайками, разъём назад.\n4. Луч лидара на {num(d.HEAD_TOP + d.LD19_BODY[4])} (LD19) или {num(d.HEAD_TOP + d.C1_BODY[4])} (C1) мм над осями бёдер, петли жгутов ниже 92.\n"
           "5. Провода — в отверстие Ø12 сзади, между щёками, вдоль хребтины к плите управления.", 24, 88, 2.8, wrap_mm=200)


def mask(g):
    q = g.part("Маска")
    w, z0, z1, t_ = d.MASK
    x = d.FACE[0] + d.FACE[1] + t_
    g.sheet("RD-13.02 Маска", "a4", q, scale="1.5:1")
    v = g.view("right", 78, 150)
    g.marks(v)
    g.view("iso", 200, 158, scale="1.5:1")
    g.faces(v, (x - 1, -w, 55), (x - 1, w, 55), 12, "horizontal")
    g.faces(v, (x - 1, 15, z0), (x - 1, 15, z1), 12, "vertical")
    g.dia(v, (x, d.MASK_SCREWS[2][0], d.MASK_SCREWS[2][1] + 1.2), (46, -32), 4)
    g.note(f"1. Печать плашмя, 100 %. Четыре винта M2×6 в лоб шеи.\n2. Пазы {num(d.MASK_SLOTS[2])} под винты M2: ряды через 12,5 мм, между винтами по горизонтали {num(2 * d.MASK_SLOTS[0])}…{num(2 * d.MASK_SLOTS[1])} мм.\n"
           f"3. Окно {num(2 * d.MASK_EYE[0])} × {num(d.MASK_EYE[2] - d.MASK_EYE[1])} под объектив или дальномер. Под другой датчик печатается другая маска, шея остаётся.", 24, 72, 2.6, wrap_mm=150)


def pouch(g):
    q = g.part("Кофр левый")
    x0, x1, y0, y1, z0, z1, w = d.BAG
    g.sheet("RD-14.01 Кофр", "a3", q, scale="1:1.25", title="Кофр левый и правый", number="RD-14.01, RD-14.02")
    t = g.view("top", 90, 234)
    g.marks(t)
    f = g.view("front", 90, 148)
    lv = g.view("left", 176, 148)
    g.view("iso", 300, 218, scale="1:1.5")
    g.view("iso_low", 300, 118, scale="1:1.5")
    g.faces(t, (x0, 75, 0), (x1, 75, 0), 20, "horizontal")
    g.faces(t, (48, d.HOOK[0], z1 - 1), (45, y1, 0), 18, "vertical")
    g.faces(f, (45, 60, z0), (48, d.HOOK[0] + 1, z1), 14, "vertical")
    g.dia(t, (d.BAG_LOCK[0] + 1.7, d.BAG_LOCK[1], z1), (54, -36))
    g.faces(lv, (45, d.HOOK[0] + 1, d.HOOK[2]), (45, d.HOOK[0] + 1, z1), -10, "vertical")
    g.dia(t, (d.LIP_POSTS[1][0] + 0.85, d.LIP_POSTS[1][1], z1), (54, 4), 4, " ↧8 под M2")
    g.between(t, (d.LIP_POSTS[0][0] + 0.85, d.LIP_POSTS[0][1], z1), (d.LIP_POSTS[1][0] + 0.85, d.LIP_POSTS[1][1], z1), -22, part=q)
    g.note(f"1. Показан левый, правый RD-14.02 — зеркальный. Печать горловиной на стол, стенка {num(w)} (3 периметра), без поддержек: дно сходится скосом 45°.\n"
           f"2. Языки {num(d.HOOK[1])} мм входят сверху в пазы деки, мост ложится на край деки; винт M3×8 во втулку, 0,4 Н·м.\n3. Объём {num(d.POUCH_L)} л, груз до {num(1000 * p.CARGO_MAX, 0)} г. Правый не тяжелее левого больше чем на {num(1000 * p.CARGO_DIFF, 0)} г; "
           f"груз в одном кофре — только в левом, до {num(1000 * p.CARGO_LEFT, 0)} г.\n4. В пазы {num(d.STRAP[3])} × {num(d.STRAP[2])} задней стенки продеть две петли резинки 10 мм: они прижимают груз к роботу.\n"
           "5. Скруглить кромки горловины 0,3, чтобы не резала губы.", 24, 74, 2.8, wrap_mm=200)


def lips(g):
    q = g.part("Губы")
    x0, x1, y0, y1, _, z1, _ = d.BAG
    top = z1 + d.LIP_T
    g.sheet("RD-14.03 Губы", "a4", q, scale="1:1")
    t = g.view("top", 76, 145)
    g.marks(t)
    g.view("iso", 200, 158, scale="1:1")
    g.faces(t, (x0, 70, top - 0.5), (x1, 70, top - 0.5), 14, "horizontal")
    g.faces(t, (60, y0, top - 0.5), (60, y1, top - 0.5), 14, "vertical")
    g.dia(t, (d.LIP_POSTS[0][0] + 1.15, d.LIP_POSTS[0][1], top), (-46, -38), 4)
    g.note(f"1. TPU 95A, толщина {num(d.LIP_T)}, печать плашмя, 100 %, линии поперёк рта. Две штуки, правая — та же деталь другой стороной вверх.\n"
           f"2. Прорези {num(d.LIP_CUT[4])} мм, концы прорезей не доходят до края {num(d.LIP_CUT[0])} мм. Лепестки открываются рукой и закрываются сами.\n3. Четыре винта M2×6 в стойки кофра.", 24, 72, 2.6, wrap_mm=150)


SHEETS = (general, scheme, harness, leg, paw, spine, bay, thigh, spacer, crank, shank, cap, rod, pads, deck, rails, tray, neck, mask, pouch, lips)


def main(path, pdf, skip=False, only=None):
    g = Drawing(path, "RD-00 Робособака", skip)
    for f in SHEETS:
        if only in (None, f.__name__):
            f(g)
    return g.finish(pdf)


if __name__ == "__main__":
    r = main(sys.argv[1], sys.argv[2], len(sys.argv) > 3, sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "all" else None)
    for f in r["findings"]:
        if f["kind"] not in ("empty_field", "overridden"):
            print(f["kind"], f["sheet"], f["object"]["kind"], f.get("item", ""), f["why"][:200])
