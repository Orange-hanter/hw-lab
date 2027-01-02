"""Drawing set RA-00: general view, kinematic scheme, wiring and every printed part.   python3 cad/draw.py arm.sc out.pdf [sheet]"""
import sys
from math import degrees, pi
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "robodog/cad")]
import arm  # noqa: E402
from arm import NAMES, p  # noqa: E402
from sheets import LOOK, Drawing, Ink, num  # noqa: E402

B = arm.B
LOOK["back"] = ((0, -1, 0), (0, 0, 1))
Drawing.project = "roboarm"
AXES = {"holes": False, "rounds": True, "axes": True, "bolt_circles": False}
STD, MIC = B.ears(B.STD), B.ears(B.MICRO)
YE = B.Y_EARS
SHOWN = "Размеры для справок"


def place(g, ink, name, x, y):
    q = g.q("drawing.symbol.define", ref="symbol", name=name, pieces=ink.p)
    g.q("drawing.symbol.place", symbol=q, anchor={"sheet": g.cur}, at=[x, y])


def table(g, name, rows, cols, x, y, row=6.5):
    t = Ink()
    for i, r in enumerate(rows):
        for c, cell in zip(cols, r):
            t.text(c + 1.5, -row * i - 4.6, cell, 2.6)
    for i in range(len(rows) + 1):
        t.line((0, -row * i), (cols[-1], -row * i), kind="visible" if i < 2 else "thin")
    for c in cols:
        t.line((c, 0), (c, -row * len(rows)), kind="thin")
    place(g, t, name, x, y)


# ------------------------------------------------------------------ whole arm
def general(g):
    g.sheet("RA-00 СБ", "a2", kind="Общий вид", scale="1:2", title="Роборука, 6 степеней свободы и схват", number="RA-00 СБ", tolerances=SHOWN)
    f = g.view("front", 150, 318)
    t = g.view("top", 150, 205)
    g.view("iso", 362, 208, scale="1:2.5")
    bom = g.parts_list(levels="flat", row=5.6)
    for look, name, q, at in ((f, "Основание", (-48, -50, 25), (-92, -40)), (f, "Турель", (-40, -33, -34), (-92, -14)), (f, "Плечо", (30, -31.5, 13), (-50, 52)),
                              (f, "Предплечье", (30, -31.5, 13), (6, 52)), (f, "Водило кисти", (80, -26.5, 13), (39, 52)), (f, "Кисть", (30, -30.5, 12), (66, 52)),
                              (f, "Ладонь", (58, -22, 16), (98, 52)), (f, "Губка левая", (100, 1.5, 9), (112, 34)),
                              (f, "Сервопривод DS3235, сустав 2", (-20, 0, 10), (-76, 34)), (f, "Сервопривод MG996R, сустав 4", (40, 0, 30), (24, 52)),
                              (f, "Сервопривод MG90S, схват", (74.5, 0, 34), (80, 52)), (f, "Ось опоры, плечо", (0, -34.5, 11), (-68, 52)), (f, "Ось опоры, кисть", (0, -33.5, 11), (54, 52)),
                              (t, "Лоток электроники", (-120, 59, 3), (-110, 44)), (t, "Губка правая", (105, -14, -4.3), (98, -34)), (t, "Накладка правая", (117, -14, 9), (118, -34)), (t, "Сервопривод MG996R, сустав 5", (100, 10, 10), (56, 44)),
                              (t, "Качалка MG90S, сустав 6", (57, 0, 16), (84, 44))):
        g.balloon(look, g.part(name), q, at, bom)
    reach = B.L2 + B.L3 + B.L4
    g.note(f"Оси: плечо над столом {num(B.L1)}, плечо — локоть {num(B.L2)}, локоть — кисть {num(B.L3)}, кисть — середина накладок {num(B.L4)}.\n"
           f"Вылет от оси базы {num(reach)}. Габарит {num(g.model.size[0], 0)} × {num(g.model.size[1], 0)} × {num(g.model.size[2], 0)}.", 24, 152, 2.8, wrap_mm=210)
    g.note("Технические характеристики\n"
           f"Груз до {num(p.PAYLOAD_MAX * 1000)} г; на полном вылете — секунды, минуты до вылета 215 мм (симуляция, не измерено).\n"
           f"Раскрытие схвата {num(p.GRIP_MAX * 1000)} мм. Питание 12 В, шина серво 6 В.\n\n"
           "Технические требования\n"
           "1. Качалки серво DS3235 и MG996R — диски 25T Ø20 с резьбой 4 × M3 на Ø14. Ставить в середине хода импульсом 1500 мкс.\n"
           "2. Корпуса серво крепить во втулки M3, 0,5 Н·м; резину и латунь из комплекта не ставить. Длины винтов — docs/bench.md.\n"
           "3. Оси опор RA-03.02, RA-06.02 вставлять снаружи в 608ZZ после установки щёк на качалку.\n"
           "4. Оси резьбовых втулок и гнёзд подшипников проверить калибром до сборки.\n"
           "5. До включения провести каждый сустав рукой по всему ходу: касаний и натянутых проводов нет.\n"
           "6. Провода — RA-00 Э4, крепёж — таблица в docs/bench.md; в спецификацию листа не входят.\n"
           "7. Размеры, которых нет на листах деталей, — по STEP из mech/build.py.\n"
           "8. Не видны на виде: поз. 1 — опоры θ2, θ3, θ5; поз. 2 — θ4 и θ6; поз. 3 — θ1; поз. 8 — в накладках; поз. 19 — под полом ладони; поз. 23, 24 — в пальцах.", 24, 104, 2.8, wrap_mm=250)


def scheme(g):
    g.sheet("RA-00 К Кинематическая схема", "a3", kind="Схема", title="Роборука", number="RA-00 К", tolerances="—")
    a, k = Ink(), 0.62
    z, xs = k * B.L1, [0, k * B.L2, k * (B.L2 + B.L3), k * (B.L2 + B.L3 + B.L4)]
    a.ground(-22, 22, 0, -1)
    a.line((0, 0), (0, 14))
    a.line((-6, 14), (6, 14))                                 # turn about the vertical
    a.line((-6, 17), (6, 17))
    a.line((0, 17), (0, z))
    a.text(9, 14, "θ1")
    a.line((0, z), (xs[1], z))
    a.line((xs[1], z), (xs[1] + 28, z))
    for x0 in (xs[1] + 28, xs[2] + 26):                       # turn about the arm
        a.line((x0, z - 5), (x0, z + 5))
        a.line((x0 + 3, z - 5), (x0 + 3, z + 5))
    a.line((xs[1] + 31, z), (xs[2], z))
    a.line((xs[2], z), (xs[2] + 26, z))
    a.line((xs[2] + 29, z), (xs[3] - 14, z))
    a.line((xs[3] - 14, z - 6), (xs[3] - 14, z + 6))
    for s in (-1, 1):
        a.line((xs[3] - 14, z + 6 * s), (xs[3] + 4, z + 6 * s))
    for x, t in ((0, "θ2"), (xs[1], "θ3"), (xs[2], "θ5")):
        a.pivot(x, z)
        a.text(x, z + 8, t, align="centre")
    a.text(xs[1] + 29, z + 8, "θ4", align="centre")
    a.text(xs[2] + 27, z + 8, "θ6", align="centre")
    a.text(xs[3], z + 9, "схват", align="centre")
    for x0, x1, v in ((xs[0], xs[1], B.L2), (xs[1], xs[2], B.L3), (xs[2], xs[3], B.L4)):
        a.line((x0, z - 4), (x0, z - 22), kind="thin")
        a.line((x1, z - 4), (x1, z - 22), kind="thin")
        a.line((x0, z - 20), (x1, z - 20), kind="thin")
        a.text((x0 + x1) / 2, z - 18.5, num(v), align="centre")
    a.line((-14, z), (-30, z), kind="thin")
    a.line((-28, 0), (-28, z), kind="thin")
    a.text(-30, z / 2, num(B.L1), align="right")
    place(g, a, "Кинематика", 90, 180)
    rows = [("Сустав", "Ось при θ = 0", "Канал", "Серво", "Ход, °", "Момент упора, Н·м", "Скорость, °/с")]
    axis = {"z": "Z, вверх", "y": "−Y, подъём", "x": "X, вдоль руки"}
    for i, j in enumerate(p.JOINTS):
        s = p.SERVOS[j.servo]
        rows.append((f"θ{i + 1} {j.name}", axis[arm.AXES[i]], str(j.channel), j.servo, f"{num(degrees(j.lo), 0)}…{num(degrees(j.hi), 0)}", num(s.stall), num(degrees(p.SPEED_MAX), 0)))
    table(g, "Суставы", rows, (0, 50, 88, 104, 132, 160, 202, 234), 60, 150)
    g.note("1. Нуль — рука вытянута горизонтально вдоль +X. Положительный угол θ2, θ3, θ5 поднимает дальнее звено.\n"
           "2. Ход задан в params.py, программный; пересечений звеньев внутри него нет, кроме запретных зон прошивки (база, стол).\n"
           "3. Момент упора — из объявлений продавцов при 6 В.", 60, 88, 2.8, wrap_mm=150)


def wiring(g):
    g.sheet("RA-00 Э4 Схема соединений", "a3", kind="Схема соединений", title="Роборука", number="RA-00 Э4", tolerances="—")
    k = Ink()

    def box(x, y, w, h, *lines):
        k.line((x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y))
        for i, q in enumerate(lines):
            k.text(x + w / 2, y + h / 2 + 2.6 * (len(lines) - 1) - 5.2 * i - 1.4, q, 2.8, "centre")

    box(0, 78, 46, 18, "Блок питания", "12 В, 5 А")
    box(0, 46, 46, 18, "Модуль 12 → 6 В", "10 А и больше")
    box(0, 14, 46, 18, "Кнопка останова", "контакт НЗ")
    box(110, 4, 54, 100, "Плата", "roboarm-ctrl")
    for y, wire, pin in ((87, "W1", "J1"), (59, "W2 вход", "J2"), (51, "W3 выход", "J3"), (23, "W4", "J4")):
        k.line((46, y), (110, y))
        k.text(78, y + 1.5, wire, 2.8, "centre")
        k.text(112, y - 1, pin, 2.6)
    k.line((130, 4), (130, -14), (222, -14))
    k.text(132, 6, "J6", 2.6)
    k.text(193, -12.5, "W12", 2.8, "centre")
    box(222, -21, 76, 14, "Датчики пальцев, 2 × roboarm-touch", "на одной шине, по 4 провода")
    for i, j in enumerate((*p.JOINTS, p.GRIPPER)):
        y = 97 - 14.5 * i
        k.line((164, y), (222, y))
        k.text(162, y - 1, f"J{11 + i}", 2.6, "right")
        k.text(193, y + 1.5, f"W{5 + i}", 2.8, "centre")
        box(222, y - 5, 76, 10, f"{j.servo}, {'θ' + str(i + 1) + ' ' if i < 6 else ''}{j.name}")
    place(g, k, "Соединения", 60, 170)
    table(g, "Провода", (("Поз.", "Провод", "Концы", "Примечание"),
                         ("W1–W3", "2 × 18 AWG", "под винт", "W2, W3 не длиннее 200 мм"),
                         ("W4", "2 × 26 AWG", "под винт", "обрыв провода снимает питание серво"),
                         ("W5", "шлейф серво", "разъём 2,54 мм, 3 контакта", "внутри основания, через окно в задней стенке"),
                         ("W6–W11", "шлейф серво и удлинитель 22 AWG", "разъём 2,54 мм, 3 контакта", "резать " + ", ".join(num(B.lead(i)[1]) for i in range(1, 7)) + " мм"),
                         ("W12", f"4 × 30 AWG, силикон, {num(B.TOUCH_LEAD)} мм", "XH 2,5 мм, 4 контакта", f"на ладони делится: до датчиков ещё {num(B.JAW_LEADS[0], 0)} и {num(B.JAW_LEADS[1], 0)} мм")),
          (0, 20, 90, 142, 240), 60, 140)
    table(g, "Петли между стяжками", [("Ось", "Проводов", "Петля, мм")] + [(f"θ{i + 1}", f"{3 * (6 - i)} + 4", f"{num(v)} ±{num(B.LOOP_TOL)}") for i, v in enumerate(B.LOOPS)] + [("губка", "4", f"{num(B.JAW_LOOP)} ±{num(B.LOOP_TOL)}")],
          (0, 20, 50, 90), 310, 140)
    g.note("1. Контакты разъёмов серво: 1 — сигнал, 2 — +6 В, 3 — земля. J6: 1 — +3,3 В, 2 — земля, 3 — SDA, 4 — SCL; на плате датчика W4, W2, W3, W1.\n"
           "2. Жгут идёт снаружи со стороны осей опор. Стяжки 2,5 мм — через скобы деталей; длину петли мерить по проводу от скобы до скобы.\n"
           "3. Петли θ2–θ6 отвести наружу от руки, петлю θ1 — назад и вверх. Радиус изгиба в движении не меньше 8 мм, у губок 5 мм.\n"
           "4. Левый палец — плата с TMAG5273A1, правый — с TMAG5273B1: у них разные адреса.", 60, 66, 2.8, wrap_mm=170)


# ------------------------------------------------------------------ parts, each in the frame of its link
def sheet(g, link, key, size="a3", scale="1:1", **kw):
    name, number, *_ = NAMES[link, key]
    g.sheet(f"{number} {name}", size, g.part(name), scale=scale, **kw)


def base(g):
    sheet(g, "base", "base", scale="1:1.5")
    s, h, w = B.BASE
    t = g.view("top", 92, 222)
    g.marks(t)
    b = g.view("bottom", 215, 222)
    g.marks(b)
    c = g.section(t, [(-66, 0), (66, 0)], 92, 130)
    g.marks(c, **AXES)
    g.view("iso", 352, 222, scale="1:2")
    r, z = B.B6809[1] / 2 + B.FIT, B.LUG[2]
    seat = g.dia(t, (r, 0, h), (-52, 44), note=" ↧7")
    g.datum(t, "A", (-62, 30), dim=seat)
    g.dia(t, (B.LUG[0] + B.LUG[3] / 2, B.LUG[0], z), (56, 46), 4)
    g.between(t, (-B.LUG[0] + 2.75, -B.LUG[0], z), (B.LUG[0] + 2.75, -B.LUG[0], z), -14)
    top = B.Z_HORN1 + B.STD["ears"][1]
    g.dia(b, (STD[0][0] + 2, STD[0][1], top), (70, 14), 4, " ↧6,5 под втулку M3")
    g.faces(c, (-s / 2 + 1.5, 0, 0), (0, B.B6809[1] / 2 + 2, h), 12, "vertical")
    g.faces(c, (-40, 0, top), (0, B.B6809[1] / 2 + 2, h), -14, "vertical", tol=0.2)
    g.note(f"1. Печать верхом на стол, 4 периметра, 30 %; поддержка под стойками серво.\n2. Гнездо 6809ZZ Ø{num(2 * r, 1)} — размер модели с припуском на печать; подшипник сажать от руки.\n"
           f"3. Плоскость стоек серво на {num(h - top, 1)} ниже верха: от неё зависит, ляжет ли турель на качалку.\n4. Крепить к столу 4 × M5.", 24, 86, 2.8, wrap_mm=200)


def tray(g):
    sheet(g, "base", "tray", scale="1:1.5")
    x1, (w, d) = -B.BASE[0] / 2, B.BOARD
    xc = x1 - 18 - B.BOARD_HOLES[1] / 2
    t = g.view("top", 110, 200)
    g.marks(t)
    c = g.section(t, [(-165, 30), (-45, 30)], 110, 120)
    g.view("iso", 290, 200)
    q = [(xc + i * 36 + 2, j * 51, 10) for i, j in ((-1, -1), (-1, 1), (1, 1))]
    g.dia(t, q[2], (56, 52), 4, " ↧6,5 под втулку M3")
    g.between(t, q[1], q[2], 26, tol=0.2)
    g.between(t, q[0], q[1], -26, "vertical", tol=0.2)
    g.faces(c, (-100, 0, 0), (-100, 0, 3), -8, "vertical")
    g.faces(c, (-100, 0, 0), (x1 - 2, 30, 36), 10, "vertical")
    g.note(f"1. Печать дном на стол.\n2. Плата roboarm-ctrl {num(w)} × {num(d)}, отверстия {num(B.BOARD_HOLES[0])} × {num(B.BOARD_HOLES[1])}.\n"
           "3. Стенка крепится к основанию 4 × M3×8 изнутри основания во втулки M3.", 24, 74, 2.8, wrap_mm=200)


def turret(g):
    sheet(g, "turret", "turret")
    f = g.view("back", 100, 225)
    g.marks(f)
    c = g.section(f, [(0, -52), (0, 24)], 205, 225)
    g.marks(c, **AXES)
    t = g.view("bottom", 100, 130)
    g.marks(t)
    g.view("iso", 325, 225, scale="1:1.5")
    dz = -B.L1
    node(g, f, 0, (-44, 36))
    seat = g.cyl(c, (0, -22, 11.1), 16)
    g.datum(c, "B", (-48, 20), dim=seat)
    g.cyl(c, (0, B.B6809[0] / 2, B.Z_BRG1[0] + dz + 3), -16)
    g.dia(t, (4.95 + 1.7, 4.95, B.Z_HORN1 + dz), (52, 40), 4)
    g.dia(t, (B.HORN["d"] / 2 + 0.5, 0, B.Z_BRG1[0] + dz), (-52, 40), note=" ↧2,5")
    g.note("1. Печать полом на стол, 5 периметров, 40 %; ступица — отдельным упором поддержки.\n2. Ø44,9 — посадка в 6809ZZ от руки; подгонять шкуркой.\n"
           "3. Ось B перпендикулярна оси ступицы в пределах 0,2 мм на 50 мм.\n4. К качалке — 4 × M3×8, головки утоплены в пол.", 185, 130, 2.8, wrap_mm=150)


def node(g, view, x, at):
    """What the three servo nodes have in common, seen from the side the servo goes in."""
    q = [(x + a + 2, YE, b) for a, b in STD]
    g.dia(view, q[-1], at, 4, " ↧6,5 под втулку M3")


def upper(g):
    sheet(g, "upper", "upper_arm")
    f = g.view("back", 130, 242)
    g.marks(f)
    t = g.view("top", 130, 176)
    c = g.section(f, [(-130, 0), (22, 0)], 130, 98)
    g.marks(c, **AXES)
    g.view("iso", 325, 225, scale="1:1.5")
    y = B.Y_HORN + B.CHEEK
    g.dia(f, (4.95 + 1.7, y, 4.95), (92, 30), 4)
    g.dia(f, (3, y, 0), (92, -26))
    node(g, f, B.L2, (-76, 28))
    g.between(f, (3, y, 0), (B.L2 + 11.1, -18.5, 0), -22, tol=0.2)
    g.faces(t, (20, B.Y_HORN, 0), (20, -B.Y_HORN, 0), 14, "vertical", tol=0.1)
    g.cyl(c, (B.L2, -22, 11.1), 14, "")
    g.note("1. Печать щеками вверх, перемычкой на стол, 5 периметров, 40 %.\n"
           f"2. Между осями плеча и локтя {num(B.L2)} ±0,2; непараллельность не более 0,2 мм на 50 мм.\n"
           "3. Серво локтя входит с открытой стороны, заднее ухо — через вырез щеки.\n4. Окно щеки — для провода серво θ3, скобы — под стяжки 2,5 мм.", 235, 150, 2.8, wrap_mm=150)


def forearm(g):
    sheet(g, "forearm", "forearm")
    f = g.view("back", 110, 225)
    g.marks(f)
    t = g.view("top", 110, 145)
    r = g.view("left", 210, 225)
    g.marks(r)
    c = g.section(t, [(-16, 0), (80, 0)], 210, 145)
    g.marks(c, **AXES)
    g.view("iso", 330, 225, scale="1:1.5")
    y = B.Y_HORN + B.CHEEK
    g.dia(f, (4.95 + 1.7, y, 4.95), (70, 34), 4)
    g.faces(t, (10, B.Y_HORN, 0), (10, -B.Y_HORN, 0), 14, "vertical", tol=0.1)
    seat = g.dia(r, (B.X_BRG4[1], B.B6804[1] / 2 + B.FIT, 0), (46, 30), note=" ↧7")
    g.datum(r, "C", (64, 42), dim=seat)
    g.faces(c, (B.X_BRG4[0] - 0.5, 0, 12.5), (B.X_BRG4[1], 0, 17.5), 14, "horizontal")
    g.note("1. Печать корпусом 6804 на стол, 5 периметров, 40 %.\n2. Серво θ4 входит сзади, между щёк, уши на плиту, 4 × M3×6 во втулки: длиннее упрутся в дно отверстия.\n"
           "3. Ось C пересекает ось локтя, отклонение не более 0,2.\n4. Гнездо 6804ZZ Ø32,2 — размер модели с припуском.", 24, 88, 2.8, wrap_mm=200)


def carrier(g):
    sheet(g, "carrier", "carrier")
    f = g.view("back", 90, 225)
    g.marks(f)
    r = g.view("right", 185, 225)
    t = g.view("top", 90, 145)
    c = g.section(t, [(64, 0), (136, 0)], 185, 145)
    g.marks(c, **AXES)
    g.view("iso", 320, 225, scale="1:1")
    node(g, f, B.L3, (-34, 36))
    g.cyl(c, (B.X_HORN4 + 3, 0, B.B6804[0] / 2 - 0.05), 14)
    g.faces(c, (B.X_HORN4, 0, 8.5), (B.X_BACK[1], 0, 11), -14, "horizontal", tol=0.1)
    g.note(f"1. Печать задней плитой на стол, 5 периметров, 50 %.\n2. Шип Ø{num(B.B6804[0] - 0.1, 1)} — в 6804ZZ, крепление к качалке θ4 4 × M3×12, головки утоплены со стороны серво θ5.\n"
           "3. Винты поставить до установки серво θ5.", 24, 88, 2.8, wrap_mm=200)
    return r


def tool(g):
    sheet(g, "tool", "tool")
    t = g.view("top", 90, 225)
    r = g.view("left", 185, 225)
    g.marks(r)
    f = g.view("back", 90, 145)
    g.marks(f)
    c = g.section(t, [(-16, 0), (60, 0)], 185, 145)
    g.marks(c, **AXES)
    g.view("iso", 320, 225, scale="1:1")
    y = B.Y_HORN + B.T_CHEEK
    g.dia(f, (4.95 + 1.7, y, 4.95), (54, 32), 4)
    g.faces(t, (8, B.Y_HORN, 0), (8, -B.Y_HORN, 0), 14, "vertical", tol=0.1)
    g.dia(r, (B.X_BRG6[1], B.B6804[1] / 2 + B.FIT, 0), (40, 34), note=" ↧7")
    g.note("1. Печать корпусом 6804 на стол, 5 периметров, 40 %.\n2. Серво θ6 MG90S входит сзади; саморезы из комплекта в Ø1,6 через уши.\n"
           "3. Щёки 3 мм: к качалке θ5 4 × M3×6.", 24, 88, 2.8, wrap_mm=200)


def palm(g):
    sheet(g, "grip", "palm", scale="1.5:1")
    t = g.view("top", 90, 222)
    g.marks(t)
    f = g.view("front", 90, 130)
    c = g.section(t, [(44, 0), (96, 0)], 205, 130)
    g.marks(c, **AXES)
    g.view("iso", 320, 225, scale="1.5:1")
    g.view("iso_low", 205, 222, scale="1.2:1")
    g.cyl(c, (B.X_BRG6[0] + 3, 0, B.B6804[0] / 2 - 0.05), 14)
    g.faces(c, (B.X_BRG6[0] + 0.3, 0, 8.5), (B.RAIL[1], 0, 2.5), -22, "horizontal")
    g.dia(t, (B.G_X + 0.8, MIC[0][0], B.AT_G.position.Z - B.MICRO["ears"][1]), (46, 52), 2, " под саморез")
    g.note("1. Печать полом на стол, 4 периметра, 50 %.\n2. Пазы реек 3,4 мм на губки с выступом 3 мм: губки ходят от руки, без заеданий; смазка — силиконовая.\n"
           "3. Качалка θ6 вставляется в паз спереди, винт — через Ø8,4, до установки серво схвата.", 24, 70, 2.8, wrap_mm=200)
    return f


def pinion(g):
    sheet(g, "grip", "pinion", "a4", "3:1")
    t = g.view("top", 76, 145)
    s = g.section(t, [(B.G_X - 13, 0), (B.G_X + 13, 0)], 170, 145)
    g.marks(s, **AXES)
    g.view("iso", 248, 150, scale="2:1")
    g.faces(s, (B.G_X, 8, B.G_Y0), (B.G_X, 8.2, B.G_Y0 + B.G_FACE), 14, "vertical")
    dp = B.G_M * B.G_Z
    g.note(f"Модуль 1; число зубьев {B.G_Z}; угол профиля 20°; делительный Ø{num(dp)}; вершины Ø{num(dp + 2 * B.G_M)}; утонение зуба 0,1.\n"
           "1. Печать торцом без паза на стол, сплошная.\n2. Паз 14,4 × 6,1 × 2 — под качалку MG90S, обрезанную до 14 мм; крепить её винтом через Ø3.\n"
           f"3. Ход губок {num(p.GRIP_MAX * 1000)} мм — поворот {num(degrees(p.GRIP_MAX * 1000 / dp), 0)}°.", 24, 62, 2.6, wrap_mm=88)


def jaws(g):
    a, b = g.part("Губка левая"), g.part("Губка правая")
    g.sheet("RA-07.03 Губки", "a3", a, scale="1.5:1", title="Губки левая и правая", number="RA-07.03, RA-07.04")
    t = g.view("bottom", 90, 222)
    u = g.view("bottom", 205, 222, part=b)
    f = g.view("left", 90, 142)
    g.view("iso", 320, 230, scale="1.5:1")
    g.view("iso_left", 320, 160, part=b, scale="1.5:1")
    y = 0
    top = B.G_Y0 + B.G_FACE
    g.faces(f, (90, y, B.G_Y0 - 0.3 - B.JAW_T), (B.FINGER[1] - 2, 5, 9), 14, "vertical")
    g.note("RA-07.03, левая", 60, 266, 3)
    g.note("RA-07.04, правая", 175, 266, 3)
    g.note(f"1. Рейка модуль 1, шаг {num(pi)}, угол профиля 20°, ширина {num(B.G_FACE)}, верх на z = {num(top)}.\n2. Печать рейкой на бок, сплошная.\n"
           "3. Губки разные: рейка левой перед шестернёй, правой — за ней.\n4. Выступ 3 × 1,5 скользит в пазу ладони.\n5. Плату датчика вклеить в карман микросхемой к накладке, провода вывести пазом вверх. Накладку RA-07.05 клеить после проверки датчика.", 24, 92, 2.8, wrap_mm=200)
    return t, u


def small(g):
    a, b = g.part("Ось опоры, плечо"), g.part("Ось опоры, кисть")
    g.sheet("RA-03.02 Мелкие детали", "a4", a, scale="1.5:1", title="Оси опор", number="RA-03.02, RA-06.02")
    v = g.view("front", 52, 150)
    g.marks(v)
    s = g.section(v, [(0, -14), (0, 14)], 104, 150)
    g.view("left", 178, 150, part=b)
    y = -B.Y_HORN - B.CHEEK
    g.dia(v, (B.PIN["pcd"] / 2 + 1.7, y - B.PIN["t"], 0), (24, -30), 3)
    g.cyl(s, (0, y + 5, 4), 14)
    g.faces(s, (0, y - B.PIN["t"], 10), (0, B.Y_BRG[1] - 0.3, 2), -18, "horizontal")
    g.note("RA-03.02, 2 шт.", 40, 186, 3)
    g.note("RA-06.02, 1 шт.", 160, 186, 3)
    g.note("1. Ось: печать фланцем на стол, сплошная; Ø8 подогнать под 608ZZ шкуркой. Лучшая замена — винт с гладкой частью Ø8.\n"
           "2. Ось кисти короче на 1 мм: щека 3 мм.", 24, 62, 2.6, wrap_mm=88)


def pad(g):
    sheet(g, "grip", "pad_l", "a4", "3:1", title="Накладка, 2 шт.")
    f = g.view("front", 76, 145)
    g.marks(f)
    s = g.section(f, [(B.FINGER[0] - 1, 0), (B.FINGER[1] + 1, 0)], 176, 150)
    g.marks(s, **AXES)
    g.view("iso", 250, 165, scale="2:1")
    q, x, y = B.TOUCH, B.PAD_C, arm.OPEN / 2                                                # the gripper of the model is open
    g.faces(s, (x, y + 0.02, 1), (B.FINGER[0] + 1, y + q["proud"], 1), 12, "vertical")
    g.dia(f, (x + q["island"] / 2, y + 0.02, 0), (42, 34))
    g.dia(f, (x + q["cavity"] / 2, y + q["proud"], 0), (42, -34))
    g.note(f"Накладка с чувствительным островком, 2 шт. Мембрана {num(q['skin'])} мм в середине толщины; островок выступает на {num(q['proud'])} мм — это весь его ход.\n"
           "1. TPU 95A, сопло 0,4, сплошная. Печать спинкой на стол; поддержки под мембраной вынуть сзади пинцетом.\n"
           "2. Мембрана — ровно 2 слоя по 0,2 мм: от её толщины зависит жёсткость.\n"
           "3. Магнит Ø2 × 1 вклеить заподлицо северным полюсом к датчику (от островка), цианоакрилат. Полюс проверить командой TOUCH ZERO.\n"
           "4. После сборки откалибровать: docs/bench.md.", 24, 70, 2.6, wrap_mm=100)


SHEETS = (general, scheme, wiring, base, tray, turret, upper, forearm, carrier, tool, palm, pinion, jaws, pad, small)


def main(path, pdf, skip=False, only=None):
    g = Drawing(path, "RA-00 Роборука", skip)
    for f in SHEETS:
        if only in (None, f.__name__):
            f(g)
    return g.finish(pdf)


if __name__ == "__main__":
    r = main(sys.argv[1], sys.argv[2], len(sys.argv) > 3, sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "all" else None)
    for f in r["findings"]:
        if f["kind"] not in ("empty_field", "overridden"):
            print(f["kind"], f["sheet"], f["object"]["kind"], f.get("item", ""), f["why"][:200])
