"""Drawing set of the test bench RD-09."""
import sys
from math import cos, pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from bench import HOLES_X, PH, PT, PW  # noqa: E402
from dims import p  # noqa: E402
from draw_actuator import AXES, num  # noqa: E402
from draw_robot import CNC  # noqa: E402
from sheets import Drawing  # noqa: E402


def general(g):
    x0, x1, y0, y1, t = d.BASE
    g.sheet("RD-09 СБ", "a3", kind="Сборочный чертёж", scale="1:2.5", title="Стенд привода", number="RD-09 СБ", tolerances="Размеры для справок")
    f = g.view(((0, -1, 0), (0, 0, 1)), 88, 226)
    top = g.view("top", 88, 134)
    g.view("iso", 292, 150, scale="1:2.5")
    bom = g.parts_list(levels="top")
    b, q, k = g.part("Основание"), g.part("Плита стенда"), g.part("Рычаг")
    g.faces(top, (x0, 0, -t / 2), (x1, 0, -t / 2), 10, "horizontal", part=b)
    g.faces(top, (0, y0, -t / 2), (0, y1, -t / 2), 10, "vertical", part=b)
    g.balloon(f, k, (60, 4.5, 2), (-10, 42), bom)
    g.balloon(f, q, (-PW / 2, -40, 0), (66, 20), bom)
    g.balloon(f, b, (x0, y1, -t / 2), (70, -28), bom)
    g.balloon(f, g.part("Подкладка"), (20, 20, 10), (-46, 34), bom)
    g.balloon(top, g.part("Весы кухонные"), (d.SCALE[0], 60, d.SCALE[2]), (72, 40), bom)
    g.balloon(top, g.part("Косынка", 2), (15, -20, 6), (72, -44), bom)
    g.note(f"1. Ось привода на высоте {num(d.BENCH_H, 0)} над основанием, плечо {num(d.LEVER, 0)} мм: показание весов в кг × {num(9.81 * d.LEVER / 1e3, 3)} = момент, Н·м. "
           f"Пик {num(p.TAU_PEAK, 2)} Н·м — {num(p.TAU_PEAK / d.LEVER * 1000 / 9.81, 2)} кг.\n"
           "2. Привод — исполнение RD-01 (бедро), 4 × M3×6 через крышку в резьбу плиты, как на раме. Разъёмы вверх, палец упора вниз.\n"
           f"3. Подкладку подогнать по весам: при касании ось рычага горизонтальна в пределах 2°. Носок опирается, не крепится.\n"
           f"4. Косынки к основанию — шурупы 4×16, отверстия Ø3 ↧10: x ±{num(d.GUSSET_X - HOLES_X, 0)}, ±{num(d.GUSSET_X + HOLES_X, 0)}; {num(PT + 28, 0)} мм за лицевой плоскостью плиты.\n"
           "5. Момент замыкается через основание: весы и плита стоят на одном листе, к столу крепить не нужно.\n"
           "6. Термопара — под каптоном на лобовой части обмотки, через окно корпуса мотора.\n"
           "7. Для проверки упора вместо рычага поставить крышку RD-01.01-01 на те же 3 × M4.\n"
           "8. Весы — габарит условный, проверить по купленным. Порядок измерений — docs/bench.md.", 24, 50, 2.8, wrap_mm=212)


def plate(g):
    q = g.part("Плита стенда")
    g.sheet("RD-09.02 Плита стенда", "a4", q, scale="1:1", tolerances=CNC)
    t = g.view("top", 84, 132)
    g.marks(t)
    g.view("iso", 222, 130, scale="1:1.5")
    z, lo, r = PT, -d.BENCH_H, d.FLOOR_R
    g.faces(t, (-PW / 2, 0, 1), (PW / 2, 0, 1), -18, "horizontal")
    g.faces(t, (0, lo, 1), (0, lo + PH, 1), 10, "vertical")
    hole = g.dia(t, (0, 23, z), (62, 52))
    g.datum(t, "A", (84, 44), dim=hole)
    thr = [(r * cos(pi / 8 + i * pi / 4) + 1.25, r * sin(pi / 8 + i * pi / 4), z) for i in range(8)]
    g.dia(t, thr[0], (72, 22), override_text="8× M3-6H насквозь\nна Ø54, 22,5°")
    g.dia(t, (d.GUSSET_X + 2.2, lo + d.GUSSET_Z[1], z), (66, -24), 4)
    g.between(t, (-d.GUSSET_X + 2.2, lo + d.GUSSET_Z[0], z), (d.GUSSET_X + 2.2, lo + d.GUSSET_Z[0], z), -22)
    g.note(f"1. Лист Д16Т 3 мм. Центр Ø46 — {num(d.BENCH_H, 0)} ±0,1 от нижней кромки.\n2. Ряды Ø4,4 — {num(d.GUSSET_Z[0], 0)} и {num(d.GUSSET_Z[1], 0)} от нижней кромки.\n"
           "3. Резьбы и окно — как в хребтине RD-03.01.\n4. Острые кромки притупить 0,3; верхние углы R8.", 186, 84, 2.6, wrap_mm=88)


def gusset(g):
    q = g.part("Косынка")
    g.sheet("RD-09.03 Косынка", "a4", q, scale="1.5:1")
    t = g.view("top", 70, 90)
    g.marks(t)
    f = g.view(((0, -1, 0), (0, 0, 1)), 70, 160)
    g.marks(f)
    e = g.view(((1, 0, 0), (0, 0, 1)), 184, 160)
    g.view("iso", 258, 152, scale="1:1")
    g.faces(t, (-15, -20, 3), (15, -20, 3), -10, "horizontal")
    g.faces(t, (0, -44, 3), (0, 0, 3), -10, "vertical")
    g.dia(t, (HOLES_X + 2.25, -28, 6), (44, 14), 2)
    g.between(t, (-HOLES_X + 2.25, -28, 6), (HOLES_X + 2.25, -28, 6), 12)
    g.dia(f, (2.8, 0, d.GUSSET_Z[1]), (42, 14), 2, " ↧7 под втулку M4")
    g.faces(f, (0, -20, 0), (0, -4, 42), 10, "vertical")
    g.faces(e, (0, -20, 0), (10, -20, 6), 10, "vertical")
    g.note(f"1. Печать лицевой плоскостью на стол, 5 периметров, заполнение 50 %.\n2. Втулки M4×6 — на высоте {num(d.GUSSET_Z[0], 0)} и {num(d.GUSSET_Z[1], 0)}, вплавить заподлицо.\n"
           "3. Кол. 2 шт.", 118, 84, 2.6, wrap_mm=88)


def lever(g):
    q = g.part("Рычаг")
    x, z, r = d.LEVER, d.LEVER_T, d.NOSE
    g.sheet("RD-09.04 Рычаг", "a4", q, scale="1:1", tolerances=CNC)
    t = g.view("top", 98, 140)
    g.marks(t)
    g.view("iso", 228, 140, scale="1:1")
    hub = g.dia(t, (-6.5, 0, z), (-68, 34), note=" по винтам")
    g.datum(t, "B", (-40, 44), dim=hub)
    g.pcd(t, [(d.OUT_R * cos(a) + 2.2, d.OUT_R * sin(a), z) for a in (pi / 6, 5 * pi / 6, 3 * pi / 2)], (-68, -34))
    g.dia(t, (d.OUT_R * cos(pi / 6) + 2.2, d.OUT_R * sin(pi / 6), z), (-14, 40), 3)
    g.dia(t, (x + 2.6, 0, z), (44, 34))
    g.rad(t, (x + r, 0, z), (76, -22), tol=0.05)
    g.between(t, (-6.5, 0, z), (x + 2.6, 0, z), -34, tol=0.05)
    g.note("1. Лист Д16Т 5 мм. Рабочая поверхность — дуга носка R8: центр дуги совпадает с осью Ø5,2 в пределах 0,05.\n"
           "2. Прямая кромка на 3,5 мм выше носка: на подкладку опирается только носок.\n3. Ø5,2 — подвес груза винтом M5.\n4. Острые кромки притупить 0,3.", 24, 62, 2.6, wrap_mm=88)


SHEETS = (general, plate, gusset, lever)


def main(path, pdf, skip=False, only=None):
    g = Drawing(path, "RD-09 Стенд", skip)
    for f in SHEETS:
        if only in (None, f.__name__):
            f(g)
    return g.finish(pdf)


if __name__ == "__main__":
    r = main(sys.argv[1], sys.argv[2], len(sys.argv) > 3, sys.argv[3] if len(sys.argv) > 3 and sys.argv[3] != "all" else None)
    for f in r["findings"]:
        if f["kind"] not in ("empty_field", "overridden"):
            print(f["kind"], f["sheet"], f["object"]["kind"], f.get("item", ""), f["why"][:200])
