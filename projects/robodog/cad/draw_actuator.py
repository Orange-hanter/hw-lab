"""Drawing set of the actuator RD-01: assembly, exploded view and every part that is made in the workshop."""
import sys
from math import cos, degrees, floor, pi, radians, sin, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from dims import p  # noqa: E402
from actuator import H_CAR, H_RING, xy  # noqa: E402
from sheets import Drawing  # noqa: E402

M, AL = d.M, p.PRESSURE_DEG
FACE = p.FACE_MM
R_OD = d.OD / 2


def num(v, n=2):
    s = f"{v:.{n}f}"
    return (s.rstrip("0").rstrip(".") if "." in s else s).replace(".", ",").replace("-", "−")


def gear_table(z, internal=False, mates=""):
    """Data block of ISO 1340. The base tangent length is that of the thinned tooth, as modelled."""
    dp = M * z
    rows = [("Модуль", num(M, 3)), ("Число зубьев", f"{z}" + (" (внутр.)" if internal else "")), ("Угол профиля", f"{num(AL)}°"), ("Угол наклона", "0°"),
            ("Коэф. смещения", "0"), ("Делительный диаметр", num(dp, 3)),
            ("Диаметр вершин", num(dp - 2 * M if internal else dp + 2 * M, 3)), ("Утонение зуба", num(d.BACKLASH, 2)), ("Парное колесо", mates)]
    if not internal:
        a = radians(AL)
        k = max(2, floor(z * AL / 180 + 0.5) + (1 if z > 20 else 0))
        w = M * cos(a) * (pi * (k - 0.5) + z * (tan(a) - a)) - d.BACKLASH * cos(a)
        rows.insert(8, (f"Длина общей нормали W{k}", f"{num(w, 2)} −0,08"))
    return "\n".join(f"{a}: {b}" for a, b in rows)


def assembly(g):
    g.sheet("RD-01 СБ", "a2", kind="Сборочный чертёж", scale="2:1", title="Привод сустава", number="RD-01 СБ",
            tolerances="Размеры для справок, кроме отмеченных допуском")
    t = g.view("top", 122, 318)
    g.marks(t, holes=False, rounds=True, axes=False, bolt_circles=False, min_radius_mm=30)
    a = g.section(t, [(-50, 0), (44, 0)], 122, 138)
    g.marks(a, holes=False, rounds=True, axes=True, bolt_circles=False, min_radius_mm=20)
    lid = [g.part(n, i).path for n, k in (("Водило", 1), ("Подшипник 6809", 1), ("Втулка резьбовая M4", 3), ("Штифт 3×18", 3)) for i in range(1, k + 1)]
    u = g.view("top45", 320, 318, hide=lid)
    c = g.section(u, [(-46, 0), (46, 0)], 320, 138)
    g.q("drawing.view.edit", view=c, set={"hide": []})
    g.note("Поз. 3, 6, 10, 18 не показаны", 294, 402, 3)
    bom = g.parts_list()
    pt = {n: g.part(n) for n in ("Крышка", "Корпус мотора", "Венец", "Ступица", "Солнце", "Сателлит", "Втулка сателлита", "Водило", "Мотор 5010: статор",
                                 "Мотор 5010: ротор", "Магнит энкодера", "Плата привода", "Подшипник 6809", "Штифт 3×18", "Винт M3×4", "Винт M3×5", "Винт M2×5",
                                 "Втулка резьбовая M3", "Втулка резьбовая M4")}
    sat = g.part("Сателлит", 2)
    # section A-A looks along +Y at y = 0: paper x = X, paper y = Z - 30.5 from the middle of the view, both x 2
    L, R = -92, 102
    for name, nth, q, at in (
            ("Венец", 1, (-37, 0, 60.5), (-78, 88)), ("Подшипник 6809", 1, (-29, 0, 60.3), (-64, 88)), ("Штифт 3×18", 2, (-d.CD, 0, 58), (-50, 88)),
            ("Водило", 1, (-15, 0, 61), (-26, 88)), ("Солнце", 1, (2.05, 0, 51.8), (6, 88)), ("Втулка резьбовая M4", 1, (13.5 + 2.8, 0, 61), (34, 88)),
            ("Сателлит", 2, (-d.CD - 9, 0, 42), (L, 8)), ("Втулка сателлита", 3, (-d.CD - 4, 0, 46), (L, -8)),
            ("Ступица", 1, (11, 0, 39), (R, 34)), ("Винт M3×4", 1, None, (R, 20)), ("Мотор 5010: ротор", 1, (25, 0, 30), (R, 6)),
            ("Мотор 5010: статор", 1, (15.5, 0, 14), (R, -10)), ("Корпус мотора", 1, (23, 0, 12), (R, -26)), ("Магнит энкодера", 1, (3, 0, 10), (R, -42)),
            ("Крышка", 1, (-R_OD, 0, 5), (L, -52)), ("Плата привода", 1, (-32, 0, 7), (L, -36))):
        if q:
            g.balloon(a, g.part(name, nth), q, at, bom, world=True)
    # the diagonal cut shows the housing bolts, inserts and the screws of the motor and the board
    for name, q, at in (("Втулка резьбовая M3", xy(d.BOLT_R + 2, 45, 9), (97, -52)), ("Винт M3×5", xy(12.5 + 2.8, 45, 9), (97, -36)),
                        ("Винт M3×4", xy(6 + 2.8, 45, 40.8), (97, 34)), ("Винт M2×5", xy(27 + 1.9, 67.5, 7), (97, -20))):
        g.balloon(c, pt[name], q, at, bom, world=True)
    g._dim(c, {"faces": {"a": pt["Водило"].face(15, 0, H_CAR), "b": pt["Крышка"].face(-15, 0, 0), "direction": "vertical"}}, offset_mm=-10)
    g.pcd(t, [(*xy(d.BOLT_R + 1.7, 45 + 90 * i), H_RING - d.HEAD_H) for i in range(4)], (-78, 88), " · 4 отв.", part=pt["Венец"])
    g.note("Технические требования\n"
           "1. Размеры для справок. Мотор поз. 1, 2 изображён по габариту: посадочные размеры снять с полученной партии до печати.\n"
           "2. Втулки M3 и M4 вплавить при 230 °C заподлицо, перекос не более 0,3 мм.\n"
           "3. Солнце вклеить в ступицу эпоксидным клеем по крестовому пазу; радиальное биение по вершинам после сборки не более 0,1 мм.\n"
           "4. Наружное кольцо 6809 вклеить в венец (анаэробный или эпоксидный клей): осевого упора сверху у бедренного привода нет.\n"
           "5. Штифты запрессовать в водило; выступание над телом водила 10,3 мм, непараллельность осей не более 0,05 мм на длине штифта.\n"
           "6. Винты M3 ротора ставить на резьбовой фиксатор средней прочности, момент 0,6 Н·м; длина ввинчивания в мотор не более 3 мм.\n"
           "7. Смазка зубьев и втулок: литиевая NLGI 1, 1,5 г. Выход проворачивается рукой без заеданий на полном обороте водила.\n"
           "8. Магнит вклеить в вал; зазор до корпуса MT6701 проверить по чертежу платы RD-02.\n"
           f"9. Передаточное число i = 1 + {p.Z_RING}/{p.Z_SUN} = {num(p.RATIO)}; условие сборки ({p.Z_SUN} + {p.Z_RING})/3 = {(p.Z_SUN + p.Z_RING) // 3}.\n"
           "10. Исполнения (строки таблицы конфигураций модели): RD-01 — бедро, изображено, венец с пальцем упора; RD-01-01 — колено левое и "
           "RD-01-02 — колено правое, венец RD-01.03-01 без пальца, крышка RD-01.01-01 или -02 с упорами. Остальное одинаково.\n"
           "11. Жгут к колену притянуть стяжкой 2,5 мм к скосу корпуса поз. 12, жгут от предыдущего привода — к языку крышки поз. 11.",
           424, 206, 2.8, wrap_mm=156)
    return bom


def exploded(g, bom):
    g.sheet("RD-01 Разнесённый вид", "a3", portrait=True, kind="Схема сборки", scale="1:1", title="Привод сустава", number="RD-01 Э", tolerances="—")
    v = g.q("drawing.view.base", ref="view", sheet=g.cur, view="iso", position_mm=[112, 228], exploded="Разнесённый")
    from actuator import EXPLODE
    right = {"Водило": (*xy(22.4, -45), 61), "Подшипник 6809": (*xy(29, -45), 60.3), "Венец": (*xy(36, -20), 60.5), "Сателлит": (*xy(d.CD + 14, 60), 51.7),
             "Ступица": (*xy(11, -45), 40.6), "Мотор 5010: ротор": (*xy(25, -20), 36.5), "Мотор 5010: статор": (*xy(21, -20), 28),
             "Корпус мотора": (*xy(36, -20), 41.5), "Плата привода": (*xy(32, -20), 7.0), "Крышка": (*xy(35, -20), 0)}
    left = {"Втулка резьбовая M4": (*xy(16, 235), 61), "Штифт 3×18": (*xy(d.CD, 180), 58), "Винт M3×4": (*xy(8, 225), 42),
            "Винт M2×5": (*xy(d.FLOOR_R, 247.5), 8), "Втулка резьбовая M3": (*xy(38, 225), 9), "Магнит энкодера": (*xy(3, 225), 11)}
    many = {"Втулка резьбовая M4": 3, "Штифт 3×18": 2, "Винт M3×4": 3, "Винт M2×5": 3, "Втулка резьбовая M3": 3}
    for x, side in ((78, right), (-78, left)):
        want = sorted(((0.8165 * (q[2] + EXPLODE.get(n, 0)) - 116, n, q) for n, q in side.items()), reverse=True, key=lambda w: w[0])
        last = 1e9
        for y, n, q in want:
            last = min(y, last - 14)
            g.balloon(v, g.part(n, many.get(n, 1)), q, (x, last), bom, world=True)


DIAG = [(-46, 0), (46, 0)]             # through two opposite bolts in the views turned by 45 deg
AXES = dict(axes=True, holes=False, rounds=False, bolt_circles=False)


def cover(g):
    q = g.part("Крышка")
    g.sheet("RD-01.01 Крышка", "a3", q, scale="2:1")
    t = g.view("top45", 118, 178)
    g.marks(t)
    s = g.section(t, DIAG, 306, 252)
    g.marks(s, **AXES)
    g.view("iso", 318, 172, scale="1:1")
    g.view("iso", 74, 58, scale="1:1", configuration="Колено левое")
    g.view("iso", 178, 60, scale="1:1", configuration="Колено правое")
    g.note("RD-01.01-01, колено левое", 48, 22, 2.8)
    g.note("RD-01.01-02, колено правое", 152, 22, 2.8)
    g.dia(t, (*xy(R_OD, 100), 9), 94)
    g.rad(t, (*xy(d.BOLT_R + 4.5, 140), 9), (26, 86), 4)
    g.dia(t, (*xy(d.BOLT_R + 2, 312), 9), (-46, -88), 4, " ↧7,5\nпод втулку M3")
    g.dia(t, (d.OUT_R + 2.2, 0, 3), (84, -76), 3, " на Ø27")
    g.dia(t, (*xy(d.FLOOR_R + 1.7, d.FLOOR_A), 3), (100, -46), 4, "\nна Ø54, 22,5°")
    g.dia(t, (*xy(d.FLOOR_R + 6, 180), 3), (-82, 66), 8, "\nна Ø54")
    g.dia(t, (*xy(d.FLOOR_R + 0.85, d.PCB_A), d.PCB_Z), (100, 46), 4, " ↧4 под M2\nна Ø54, 67,5°")
    g.pcd(t, [(*xy(d.BOLT_R + 2, 45 + 90 * i), 9) for i in range(4)], (-84, -62))
    g.faces(s, (*xy(35, 45), 0), (*xy(39.5, 45), 9), -10, tol=0.1)
    g.faces(s, (*xy(20, 45), 0), (*xy(12, 45), 3), 10)
    g.note("1. Печать дном на стол, слой 0,2, 4 периметра, заполнение 40 %.\n2. Фаска 0,6 × 45° по нижней кромке — против «слоновьей ноги».\n"
           "3. Вырез под провода 16 × 6 со стороны 0°.\n4. Высота отсека платы проверяется после разводки RD-02.\n"
           f"5. Язык {num(d.TAB_W, 0)} мм до r {num(d.TAB_R, 0)} с двумя щелями 3,2 × 1,8 — под стяжку 2,5 мм для жгута.\n"
           f"6. Исполнения −01, −02: два упора бедра высотой 9 до r {num(d.FIN_R[1], 1)}. Рабочие грани исп. −01 — плоскости на расстоянии "
           f"{num(d.HIP_PAD, 1)} от лучей {num(180 - degrees(p.HIP_RANGE[1] + d.STOP_GAP), 1)}° и {num(180 - degrees(p.HIP_RANGE[0] - d.STOP_GAP), 1)}°; −02 — зеркально. "
           "Углы от середины выреза под провода, против часовой стрелки со стороны платы.\n7. Кол.: 4, −01 — 2, −02 — 2.", 246, 110, 2.8, wrap_mm=152)


def can(g):
    q = g.part("Корпус мотора")
    g.sheet("RD-01.02 Корпус мотора", "a3", q, scale="1.5:1")
    h = d.Z_RING - d.Z_CAN
    t = g.view("top45", 98, 205)
    g.marks(t)
    s = g.section(t, DIAG, 98, 88)
    g.marks(s, **AXES)
    b = g.view("bottom45", 250, 205)
    g.marks(b)
    g.view("iso_low", 362, 218, scale="1:1")
    g.dia(t, (*xy(R_OD, 100), h), 72)
    g.dia(t, (*xy((d.MOTOR_D + 8) / 2, 280), h), (-62, -48))
    g.pcd(t, [(*xy(d.BOLT_R + 1.7, 45 + 90 * i), h) for i in range(4)], (-62, 52))
    g.dia(t, (*xy(d.BOLT_R + 1.7, 317), h), (34, -68), 4, " насквозь")
    g.rad(t, (*xy(d.BOLT_R + 4.5, 140), h), (22, 68), 4)
    g.dia(b, (0, 6, 0), (60, 62), note=" окно магнита")
    g.faces(s, (*xy(20, 45), 0), (*xy(39, 45), h), -10, tol=0.15)
    g.faces(s, (*xy(20, 45), 0), (*xy(20, 45), 3), 10)
    g.note("1. Печать верхним поясом на стол, 4 периметра, заполнение 40 %; стойки без поддержек.\n"
           "2. Четыре паза 3,4 × 6,4 — под M3 на Ø19 и Ø25 (мотор 5010, замерить на партии).\n"
           "3. Непараллельность торцов стоек относительно дна не более 0,15 мм.\n4. Паз 17 × 12 — вывод фазных проводов к плате.\n"
           f"5. Скос {num(degrees(d.SADDLE_TILT), 0)}° шириной {num(d.SADDLE_W, 0)} отводит жгут колена от венца; канал 3,2 × 1,8 под ним — для стяжки 2,5 мм.", 180, 104, 2.8, wrap_mm=190)


def ring(g):
    q = g.part("Венец")
    g.sheet("RD-01.03 Венец", "a3", q, scale="2:1")
    t = g.view("top45", 118, 178)
    g.marks(t)
    s = g.section(t, DIAG, 316, 234)
    g.marks(s, **AXES)
    g.view("iso_low", 262, 154, scale="1:1")
    rs, zb = d.BRG[1] / 2 + d.FIT, d.Z_BRG - d.Z_RING
    g.dia(t, (*xy(R_OD, 100), H_RING), 94)
    g.rad(t, (*xy(d.BOLT_R + 4.5, 140), H_RING), (22, 92), 4)
    g.dia(t, (*xy(d.BOLT_R + d.HEAD_D / 2, 312), H_RING), (-46, -88), 4, " ↧3,5\nØ3,4 насквозь")
    g.dia(t, (*xy(d.BRG[1] / 2 - 2.5, 350), zb), (76, -72))
    g.pcd(t, [(*xy(d.BOLT_R + 1.7, 45 + 90 * i), H_RING - d.HEAD_H) for i in range(4)], (-84, -62))
    seat = g.cyl(s, (*xy(rs, 45), zb + 3), 14)
    g.faces(s, (*xy(39, 45), 0), (*xy(39.8, 45), H_RING), -10, tol=0.1)
    g.faces(s, (*xy(27.5, 45), zb), (*xy(39.8, 45), H_RING), 10, tol=(0.1, 0.0))
    g.datum(s, "A", (40, 40), dim=seat)
    g.frame(s, "perpendicularity", 0.1, (-62, -44), edge=(*xy(26.5, 45), zb), datums="A")
    g.note("Зубчатый венец\n" + gear_table(p.Z_RING, True, "RD-01.06, z33"), 338, 170, 2.8)
    g.note("1. Печать посадкой подшипника вверх, слой 0,12 на зубьях, шов вне зубьев.\n2. Ø58,3 — размер модели с припуском на печать; готовое гнездо Ø58 +0,05…+0,12, подогнать по пробному кольцу.\n"
           "3. Биение делительной окружности относительно A не более 0,15 мм; нецилиндричность A не более 0,1 мм.\n"
           f"4. Палец упора бедра: ширина {num(d.FIN_W, 0)}, r {num(d.FIN_R[0], 1)}…{num(d.FIN_R[1], 1)}, выступает на {num(d.FIN_H, 1)}; на него надет отбойник RD-03.04.\n"
           "5. Исполнение RD-01.03-01 (приводы колена) — без пальца и его стойки. Кол.: 4, −01 — 4.", 246, 94, 2.8, wrap_mm=160)


def hub(g):
    q = g.part("Ступица")
    g.sheet("RD-01.04 Ступица", "a4", q, scale="4:1", tolerances="ISO 2768-mK")
    t = g.view("top45", 78, 134)
    g.marks(t)
    s = g.section(t, [(-13, 0), (13, 0)], 218, 158)
    g.marks(s, **AXES)
    g.view("iso", 218, 96, scale="2:1")
    g.dia(t, (*xy(11, 110), 0), 60, tol=(0.0, -0.1))
    bore = g.dia(t, (*xy(2.05, 70), 3), (56, 40), tol=(0.03, 0.0))
    holes = [(*xy(6 + 3, 45 + 90 * i), 3) for i in range(4)]
    g.dia(t, holes[1], (-34, 58), 4, " ↧1,7\nØ3,2 насквозь")
    g.pcd(t, holes, (-50, -42))
    g.datum(t, "B", (72, 46), dim=bore)
    g.frame(t, "position", 0.1, (6, -60), edge=holes[3], datums="B", diameter=True)
    g.faces(s, (*xy(9.7, 45), 0), (*xy(10.3, 45), 3), -10, tol=0.05)
    g.datum(s, "C", (-24, -22), edge=(*xy(11, 60), 0))
    g.frame(s, "parallelism", 0.03, (20, 18), edge=(*xy(10.6, 60), 3), datums="C")
    g.note("1. Фрезеровать за один установ: отверстие B, пазы, потайки.\n2. Крестовый паз: ширина 1,8 +0,05, длина 18,1, насквозь; концы R0,9 (фреза Ø1,5).\n"
           "3. Острые кромки притупить 0,2; фаска 0,4 × 45° по верхней кромке.\n4. Кол. 8 шт. на робота, плюс 2 запасные.", 24, 58, 2.6, wrap_mm=88)


def sun(g):
    q = g.part("Солнце")
    h = d.Z_GEAR + FACE - d.Z_SUN
    g.sheet("RD-01.05 Солнце", "a4", q, scale="4:1")
    t = g.view("top", 62, 152)
    s = g.section(t, [(-10, 0), (10, 0)], 160, 152)
    g.marks(s, **AXES)
    g.view("bottom", 248, 172, scale="2:1")
    g.view("iso_low", 248, 118, scale="2:1")
    g.dia(t, (*xy(2.05, 45), h), (38, 42), tol=(0.05, 0.0))
    g.faces(s, (4, 0, 0), (4, 0, h), 10, tol=0.1)
    g.faces(s, (4, 0, 0), (8, 0, -d.KEY_H), -10, tol=(0.0, -0.1))
    g.note("Зубчатое колесо\n" + gear_table(p.Z_SUN, mates="RD-01.06, z33"), 24, 96, 2.6)
    g.note("1. Печать зубьями вверх, слой 0,12, сплошное заполнение.\n2. Шип 1,7 × 18 (крест) входит в паз RD-01.04 с зазором 0,05 на сторону, клей.\n"
           "3. При выкрашивании зубьев заменить латунным z12 m0,8 с посадкой на вал Ø4.", 112, 84, 2.6, wrap_mm=160)


def planet(g):
    q = g.part("Сателлит")
    g.sheet("RD-01.06 Сателлит", "a4", q, scale="2:1")
    t = g.view("top", 62, 150)
    s = g.section(t, [(-15, 0), (15, 0)], 160, 150)
    g.marks(s, **AXES)
    g.view("iso", 248, 150, scale="2:1")
    seat = g.cyl(s, (-4.07, 0, FACE - 2), 14, note=" с двух сторон")
    g.datum(s, "D", (48, 32), dim=seat)
    g.dia(t, (*xy(8.6 + 2.3, 0), FACE), (34, 40), 5, " на Ø17,2")
    g.faces(s, (-6, 0, 0), (-6, 0, FACE), 10, tol=(0.0, -0.1))
    g.cyl(s, (-3.25, 0, 4.6), -12)
    g.note("Зубчатое колесо\n" + gear_table(p.Z_PLANET, mates="z12 и z78"), 24, 96, 2.6)
    g.note("1. Печать плашмя, слой 0,12, 4 периметра; шов внутри окон.\n2. Ø8,15 — размер модели с припуском на печать; готовое отверстие под запрессовку RD-01.07 — Ø8 −0,03…−0,08.\n"
           "3. Биение делительной окружности относительно D не более 0,1 мм.\n4. Кол. 24 шт. на робота.", 112, 84, 2.6, wrap_mm=160)


def bushing(g):
    q = g.part("Втулка сателлита")
    g.sheet("RD-01.07 Втулка", "a4", q, scale="5:1", tolerances="ISO 2768-m")
    t = g.view("top", 72, 142)
    s = g.section(t, [(-5, 0), (5, 0)], 168, 142)
    g.marks(t)
    g.marks(s, **AXES)
    g.view("iso", 250, 142, scale="4:1")
    bore = g.dia(t, (*xy(1.5, 45), 4), (36, 36), fit="E9")
    g.datum(t, "E", (50, 42), dim=bore)
    od = g.cyl(s, (-4, 0, 2), 14, tol=(0.0, -0.05))
    g.frame(s, "circular_runout", 0.03, (24, 36), dim=od, datums="E")
    g.faces(s, (-3, 0, 0), (-3, 0, 4), -10, tol=0.05)
    g.note("1. Точить из прутка POM Ø10 за один установ.\n2. Фаска 0,3 × 45° на наружной кромке захода.\n3. Кол. 48 шт. на робота.", 24, 66, 2.8, wrap_mm=85)


def carrier(g):
    q = g.part("Водило")
    g.sheet("RD-01.08 Водило", "a3", q, scale="3:1")
    t = g.view("top", 102, 200)
    g.marks(t)
    s = g.section(t, [(-26, 0), (26, 0)], 302, 226)
    g.marks(s, **AXES)
    b = g.view("bottom", 256, 116, scale="2:1")
    g.marks(b)
    g.view("iso_low", 362, 130, scale="1.5:1")
    g.dia(t, (d.OUT_R + 2.8, 0, H_CAR), (48, -82), 3, " ↧7 под втулку M4")
    g.pcd(t, [(*xy(d.OUT_R + 2.8, 120 * i), H_CAR) for i in range(3)], (-72, 66))
    g.dia(t, (*xy(6.25, 80), H_CAR), (64, 72))
    pins = [(*xy(d.CD + d.PIN_D / 2, 60 + 120 * i), -0.2) for i in range(3)]
    g.dia(b, pins[0], (-22, 58), 3, f" ↧{num(d.PIN_L - FACE - 0.3 + 0.2)} под штифт", tol=(-0.02, -0.06))
    g.pcd(b, pins, (-58, -44), tol=0.05)
    r = d.BRG[0] / 2 - d.FIT / 2
    seat = g.cyl(s, (-r, 0, 4), 14, tol=(0.0, -0.08))
    g.datum(s, "F", (40, 40), dim=seat)
    g.cyl(s, (-d.BRG[0] / 2 - 2, 0, 0.5), -10)
    g.faces(s, (-18, 0, 0), (-18, 0, H_CAR), -10, tol=0.1)
    g.faces(s, (-23.5, 0, 0), (-23.5, 0, 1), 10)
    g.note("1. Печать выходной плоскостью на стол, сплошное заполнение; отверстия осей развернуть Ø2,95.\n"
           "2. Оси штифтов: взаимное расположение 0,05 — определяет распределение нагрузки между сателлитами.\n"
           "3. Втулки M4 вплавить на 0,1 ниже плоскости.\n4. Опорные площадки Ø5 × 0,2 вокруг осей держат сателлиты от тела водила.", 24, 72, 2.8, wrap_mm=130)


SHEETS = (cover, can, ring, hub, sun, planet, bushing, carrier)


def main(path, pdf, skip=False, only=None):
    g = Drawing(path, "RD-01 Привод", skip)
    if only in (None, "assembly"):
        exploded(g, assembly(g))
    for f in SHEETS:
        if only in (None, f.__name__):
            f(g)
    return g.finish(pdf)


if __name__ == "__main__":
    r = main(sys.argv[1], sys.argv[2], len(sys.argv) > 3, sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "all" else None)      # a third argument drafts one sheet
    for f in r["findings"]:
        if f["kind"] != "empty_field":
            print(f["kind"], f["sheet"], f["object"]["kind"], f.get("item", ""), f["why"][:200])
