"""Drill press head DP-01 on the stand as a SolidCraft assembly: every made part is a component with its own sketches and features
in local coordinates, placed in the coordinates of the head (z = 0 at the lower face of the body, head raised)."""
import sys
from math import cos, pi, radians, sin, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / "robodog/cad")]
import params as p  # noqa: E402
from sc import Script, circle, poly, rect, turned  # noqa: E402

COLOR = {"alu": "#cfd4d8", "steel": "#b9bfc5", "dark": "#33373c", "printed": "#e06c22", "printed2": "#59636e", "bought": "#8a9199", "pcb": "#1f6b46",
         "red": "#c2371a", "green": "#3c8d4f", "clear": "#bfe3f2", "stand": "#4d7f9f", "spider": "#a33b2a", "brass": "#c9a24a"}
# printed parts are 75 % of solid (4 walls, 40 % infill); bought assemblies have the density that gives their catalogue mass
RHO = {"Д16Т": 2.78, "Сталь 40Х": 7.85, "Сталь": 7.85, "PETG": 0.95, "ASA": 0.80, "ПЭТ лист": 1.38, "Чугун": 7.2, "TPU": 1.21,
       "Сталь, медь": 3.05, "Сталь (сборка)": 3.9, "Покупное": 2.2, "FR4": 1.9}
ROD_R = p.ROD_PCD / 2
INS = (4.0, 6.0)             # hole for an M3 x 5 heat-set insert
INS4 = (5.6, 7.0)            # M4
H_HOUSING = p.Z_CLAMP - p.Z_BODY
H_COVER = p.Z_TOP - p.Z_COVER
R_H = p.HOUSING_D / 2
PAD_X = -R_H - 4.5           # the face the depth sensor lies on
ARM_Z = p.Z_KTR + p.KTR[1] + 7.0                             # lower face of the arm: 7 mm of travel in reserve
ARM_H = 16.0
SP0 = p.Z_FLANGE - p.NOSE_L  # lower end of the spindle
HINGE = (40.0, 21.0)         # axis of the chuck guard, along Y
LID_X = 42.0                 # seats of the screws of the window cover
FAN_R = p.FAN[2] / sqrt(2)   # the fan stands at 45 degrees, its corners between the nuts
TIGHT = 8.0                  # recess for the nuts of the tie rods


def xy(r, a, *z):
    return [r * cos(radians(a)), r * sin(radians(a)), *z]


def paint(s, bodies, key, material):
    metal = key in ("alu", "steel", "brass")
    s("appearance.assign", bodies=bodies, color=COLOR[key], opacity=0.35 if key == "clear" else 1,
      **({} if key == "clear" else {"pbr": {"metallic": 0.85 if metal else 0.0, "roughness": 0.35 if metal else 0.6, "dielectric_ior": 1.5}}))
    s("material.assign", bodies=bodies, material=material)


def box(s, name, x0, y0, z0, x1, y1, z1, op="join", body=None):
    kw = {"body_name": body} if op == "new" else {"targets": [s.body]}
    if op == "new":
        s.body = body
    s("solid.box", length=x1 - x0, width=y1 - y0, height=z1 - z0, corner=[x0, y0, z0], operation=op, name=name, **kw)


def cyl(s, name, base, d, h, axis="Z", op="cut", body=None):
    kw = {"body_name": body} if op == "new" else {}
    s("solid.cylinder", diameter=d, height=h, base=list(base), axis=axis, operation=op, name=name, **kw)


def lathe(s, name, *pts):
    s.sketch(f"{name}: профиль", turned(*pts), plane="XZ")
    s.revolve(f"{name}: профиль", f"{name}: точение", body_name=name)


# ------------------------------------------------------------------ turned parts
def body(s):
    n = "Корпус шпинделя"
    lo, up = p.BRG_LO, p.BRG_UP
    z1 = p.Z_BRG_LO + lo[2]
    r, f = p.NECK_D / 2, p.FLANGE[0] / 2
    s.part(n, "DP-01.01", "Корпус шпинделя, Д16Т, точение")
    lathe(s, n, (lo[1] / 2, 0.5), (lo[1] / 2 + 0.5, 0), (r - 1, 0), (r, 1), (r, p.NECK_TOP), (f - 1, p.NECK_TOP), (f, p.NECK_TOP + 1), (f, p.Z_BODY - 1), (f - 1, p.Z_BODY),
          (up[1] / 2 + 0.5, p.Z_BODY), (up[1] / 2, p.Z_BODY - 0.5), (up[1] / 2, p.Z_SEAT_UP), (p.BORE / 2, p.Z_SEAT_UP), (p.BORE / 2, z1), (lo[1] / 2, z1))
    s.hole("Корпус: M5", xy(ROD_R, 45, p.Z_BODY), None, thread="M5", depth=14)
    s.polar(["Корпус: M5"], "Корпус: M5 ×4 под шпильки", p.ROD_N)
    paint(s, [n], "alu", "Д16Т")


def spindle(s):
    n = "Шпиндель"
    z = lambda w: w - SP0  # noqa: E731
    a = p.SHAFT_D / 2
    s.part(n, "DP-01.02", "Шпиндель, сталь 40Х, точение")
    relief = (p.Z_BRG_LO + p.BRG_LO[2] + 3, p.Z_BRG_UP - 3)
    lathe(s, n, (0, 0), (p.UNF[0] / 2 - 1.2, 0), (p.UNF[0] / 2, 1.2), (p.UNF[0] / 2, z(p.Z_FLANGE)), (p.SP_FLANGE_D / 2 - 0.5, z(p.Z_FLANGE)), (p.SP_FLANGE_D / 2, z(p.Z_FLANGE) + 0.5),
          (p.SP_FLANGE_D / 2, z(0) - 1), (p.SP_LAND_D / 2, z(0) - 1), (p.SP_LAND_D / 2, z(p.Z_BRG_LO)), (a, z(p.Z_BRG_LO)), (a, z(relief[0])), (a - 0.1, z(relief[0]) + 0.1),
          (a - 0.1, z(relief[1]) - 0.1), (a, z(relief[1])), (a, z(p.Z_SHAFT) - 1), (a - 1, z(p.Z_SHAFT)), (0, z(p.Z_SHAFT)))
    s.hole("Шпиндель: M6-LH", [0, 0, 0], p.NOSE_BORE, depth=22, direction=[0, 0, 1])
    for i in (-1, 1):
        box(s, f"Шпиндель: лыска {i}", 13.5 if i > 0 else -20, -20, z(p.Z_FLANGE) - 0.5, 20 if i > 0 else -13.5, 20, z(0) - 1, "cut")
    paint(s, [n], "steel", "Сталь 40Х")


def adapter(s):
    n = "Переходник"
    a, L, w = p.SHAFT_D / 2, p.ADAPTER_L, p.ADAPTER_WEB
    s.part(n, "DP-01.03", "Переходник 1/2-20 UNF — Ø20, сталь 40Х")
    lathe(s, n, (3.25, 0), (a - 1, 0), (a, 1), (a, L - 0.5), (a - 0.5, L), (p.UNF[1] / 2 + 1, L), (p.UNF[1] / 2, L - 1), (p.UNF[1] / 2, w), (3.25, w))
    for i in (-1, 1):
        box(s, f"Переходник: лыска {i}", 8.5 if i > 0 else -12, -12, L - 4.5, 12 if i > 0 else -8.5, 12, L, "cut")
    paint(s, [n], "steel", "Сталь 40Х")


def spacer(s):
    n = "Кольцо дистанционное"
    s.part(n, "DP-01.04", "Кольцо дистанционное, сталь 40Х")
    lathe(s, n, (10.05, 0), (p.SPACER[0] / 2, 0), (p.SPACER[0] / 2, p.SPACER[1]), (10.05, p.SPACER[1]))
    paint(s, [n], "steel", "Сталь 40Х")


# ------------------------------------------------------------------ printed parts
def magnet_ring(s):
    n = "Кольцо магнитов"
    d, h = p.MAGNETS
    s.part(n, "DP-01.05", "Кольцо магнитов, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, d), circle(0, 0, 20.1))
    s.extrude(f"{n}: контур", f"{n}: диск", h, "new", body_name=n)
    cyl(s, f"{n}: гнездо", [d / 2 - p.MAGNET[1] - 0.2, 0, h / 2], p.MAGNET[0] + 0.1, 6, "X")
    s.polar([f"{n}: гнездо"], f"{n}: гнёзда ×8", p.HALL_PPR)
    cyl(s, f"{n}: M3", xy(9, 22.5, h / 2), 2.7, 20, xy(1, 22.5, 0))
    paint(s, [n], "printed2", "PETG")


def housing(s):
    n = "Корпус муфты"
    h = H_HOUSING
    s.part(n, "DP-01.06", "Корпус муфты, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, p.HOUSING_D))
    s.extrude(f"{n}: контур", f"{n}: труба", h, "new", body_name=n)
    box(s, f"{n}: площадка датчика", PAD_X, -17, 0, -30, 17, h)
    s.sketch(f"{n}: расточка", circle(0, 0, p.HOUSING_ID))
    s.extrude(f"{n}: расточка", f"{n}: полость", h, "cut")
    s.hole(f"{n}: шпилька", xy(ROD_R, 45, h), 5.5)
    s.polar([f"{n}: шпилька"], f"{n}: шпильки ×4", p.ROD_N)
    box(s, f"{n}: окно", 15, -15, 6, 50, 15, h - 26, "cut")
    for i, (y, z) in enumerate((y, z) for y in (-19, 19) for z in (14, h - 34)):
        x = sqrt(R_H**2 - 19**2)
        cyl(s, f"{n}: втулка крышки {i + 1}", [x - INS[1], y, z], INS[0], 12, "X")
    z = p.Z_RING + p.MAGNETS[1] / 2 - p.Z_BODY
    box(s, f"{n}: лыска Холла", -8, R_H - 2, z - 8, 8, R_H + 2, z + 18, "cut")
    cyl(s, f"{n}: датчик Холла", [0, 20, z], 8.2, 30, "Y")
    cyl(s, f"{n}: втулка Холла", [0, R_H - 2 - INS[1], z + 11], INS[0], 10, "Y")
    for i, (y, z) in enumerate((y, z) for y in (-13, 13) for z in (20, h - 22)):
        cyl(s, f"{n}: втулка скобы {i + 1}", [PAD_X - 1, y, z], INS[0], INS[1] + 1, "X")
    paint(s, [n], "printed", "PETG")


def window_cover(s):
    n = "Крышка окна"
    r0, r1, h = R_H + 0.2, R_H + 2.6, H_HOUSING - 20
    s.part(n, "DP-01.07", "Крышка окна, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, 2 * r1), circle(0, 0, 2 * r0))
    s.extrude(f"{n}: контур", f"{n}: оболочка", h, "new", body_name=n)
    box(s, f"{n}: срез", -60, -60, -1, 30, 60, h + 1, "cut")
    spots = [(y, z) for y in (-19, 19) for z in (12, h - 16)]
    for i, (y, z) in enumerate(spots):
        cyl(s, f"{n}: бобышка {i + 1}", [34, y, z], 9, LID_X - 34, "X", "join")
    s.sketch(f"{n}: посадка", circle(0, 0, 2 * r0))
    s.extrude(f"{n}: посадка", f"{n}: посадка на корпус", h, "cut")
    for i, (y, z) in enumerate(spots):
        cyl(s, f"{n}: винт {i + 1}", [30, y, z], 3.4, 20, "X")
    paint(s, [n], "printed2", "PETG")


def hall_holder(s):
    """Axis along local z, flange at z = 0 (lies on the flat of the housing), the tip towards the magnets."""
    n = "Держатель датчика Холла"
    L = R_H - 2 - 26.0
    s.part(n, "DP-01.08", "Держатель датчика Холла, PETG")
    box(s, f"{n}: фланец", -7.5, -7.5, 0, 7.5, 17, 3, "new", n)
    cyl(s, f"{n}: шток", [0, 0, -L], 7.9, L, op="join")
    box(s, f"{n}: гнездо TO-92", -2.2, -0.9, -L, 2.2, 0.9, 3, "cut")
    s.hole(f"{n}: винт", [0, 11, 3], 3.4)
    paint(s, [n], "printed2", "PETG")


def strap(s):
    """Lies on the pad of the housing; local x = 0 is the pad, the sensor is towards -x."""
    n = "Скоба датчика"
    w = p.KTR[0]
    s.part(n, "DP-01.09", "Скоба датчика глубины, PETG")
    box(s, f"{n}: тело", -w - 4, -17, 0, -0.3, 17, 14, "new", n)
    box(s, f"{n}: паз", -w - 0.1, -w / 2 - 0.1, -1, 1, w / 2 + 0.1, 15, "cut")
    for y in (-13, 13):
        cyl(s, f"{n}: винт {y}", [-w - 5, y, 7], 3.4, w + 8, "X")
    paint(s, [n], "printed2", "PETG")


def clamp(s):
    """One half; the other is the same part turned by half a turn."""
    n = "Полухомут редуктора"
    h, r0 = p.CLAMP_H, p.DONOR_BOX[0] / 2 + p.LINER
    s.part(n, "DP-01.10", "Полухомут редуктора, ASA")
    s.sketch(f"{n}: контур", circle(0, 0, p.HOUSING_D), circle(0, 0, 2 * r0))
    s.extrude(f"{n}: контур", f"{n}: кольцо", h, "new", body_name=n)
    for i in (-1, 1):
        box(s, f"{n}: ухо {i}", 0, min(i * 37, i * 55), 0, 14, max(i * 37, i * 55), h)
    box(s, f"{n}: разъём", -60, -60, -1, p.CLAMP_GAP / 2, 60, h + 1, "cut")
    w, t = p.DONOR_LUG
    for i in (-1, 1):
        y = sorted((i * (r0 - 2), i * (r0 - p.LINER + t + 0.5)))
        box(s, f"{n}: паз ребра {i}", 0, y[0], -1, w / 2 + 0.3, y[1], h + 1, "cut")
        q = xy(ROD_R, 45 * i)
        cyl(s, f"{n}: шпилька {i}", [*q, -1], 6.2, h + 2)
        cyl(s, f"{n}: гайка {i}", [*q, h - TIGHT], 12, TIGHT + 1)
        for z in (11, h - 11):
            cyl(s, f"{n}: стяжка {i} {z:.0f}", [-1, i * 48, z], 5.5, 20, "X")
    box(s, f"{n}: окно передачи", 15, -12, 8, 50, 12, h - 8, "cut")
    paint(s, [n], "printed", "ASA")


def cover(s):
    n = "Кожух мотора"
    h, t = H_COVER, p.COVER_T
    s.part(n, "DP-01.11", "Кожух мотора, ASA")
    s.sketch(f"{n}: контур", circle(0, 0, p.HOUSING_D))
    s.extrude(f"{n}: контур", f"{n}: стакан", h, "new", body_name=n)
    s.sketch(f"{n}: полость", circle(0, 0, p.HOUSING_D - 2 * t))
    s.extrude(f"{n}: полость", f"{n}: полость", h - 3, "cut")
    for a in (45, 225):
        cyl(s, f"{n}: стойка {a}", xy(ROD_R, a, 0), 11, h - 3, op="join")
        cyl(s, f"{n}: шпилька {a}", xy(ROD_R, a, -1), 5.5, h + 2)
    cyl(s, f"{n}: окно вентилятора", [0, 0, h - 4], 37, 6)
    for a in range(0, 360, 90):
        cyl(s, f"{n}: винт {a}", xy(FAN_R, a, h - 4), 3.4, 6)
    box(s, f"{n}: щель", 30, -2.5, 8, 50, 2.5, 34, "cut")
    s.polar([f"{n}: щель"], f"{n}: щели ×12", 12, skip=[])
    cyl(s, f"{n}: провод", [-50, 0, 58], 12, 20, "X")
    paint(s, [n], "printed", "ASA")


def guard_ring(s):
    n = "Кольцо щитка"
    h = p.GUARD_H
    s.part(n, "DP-02.01", "Кольцо щитка на шейку, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, 64))
    s.extrude(f"{n}: контур", f"{n}: кольцо", h, "new", body_name=n)
    box(s, f"{n}: уши хомута", -46, -10, 0, -25, 10, h)
    for i in (-1, 1):
        y = sorted((i * 17, i * 24))
        zh = HINGE[1] - p.GUARD_Z
        box(s, f"{n}: петля {i}", 15, y[0], zh - 4.5, HINGE[0], y[1], zh + 4.5)
        cyl(s, f"{n}: скругление петли {i}", [HINGE[0], y[0], zh], 9, 7, "Y", "join")
    box(s, f"{n}: полка выключателя", 25, -14, h - 5, 42.5, 14, h)
    s.sketch(f"{n}: шейка", circle(0, 0, p.NECK_D + 0.2))
    s.extrude(f"{n}: шейка", f"{n}: отверстие", h, "cut")
    box(s, f"{n}: разрез", -50, -1.5, -1, -15, 1.5, h + 1, "cut")
    cyl(s, f"{n}: M4", [-39, -15, h / 2], 4.5, 30, "Y")
    z = HINGE[1] - p.GUARD_Z
    for i in (-1, 1):
        cyl(s, f"{n}: втулка петли {i}", [HINGE[0], i * 24.01 - (INS4[1] if i > 0 else 0), z], INS4[0], INS4[1], "Y")
    for y in (-4.75, 4.75):
        cyl(s, f"{n}: M2 {y}", [37, y, h - 6], 2.4, 7)
    paint(s, [n], "printed2", "PETG")


def guard_frame(s):
    """In the coordinates of the head, closed."""
    n = "Рамка щитка"
    z0, z1, r1 = 11.0, 27.0, p.GUARD_R
    s.part(n, "DP-02.02", "Рамка щитка, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, 2 * r1), circle(0, 0, 2 * r1 - 8), offset=z0)
    s.extrude(f"{n}: контур", f"{n}: обод", z1 - z0, "new", body_name=n)
    box(s, f"{n}: срез", -70, -70, z0 - 1, -8, 70, z1 + 1, "cut")
    for i in (-1, 1):
        y = sorted((i * 24.6, i * 31))
        box(s, f"{n}: ушко {i}", HINGE[0] - 5.5, y[0], HINGE[1] - 6, HINGE[0] + 6, y[1], z1)
        cyl(s, f"{n}: ось {i}", [HINGE[0], i * 20 if i > 0 else -45, HINGE[1]], 4.3, 25, "Y")
        cyl(s, f"{n}: доступ к винту {i}", [HINGE[0], 31 if i > 0 else -45, HINGE[1]], 8.5, 14, "Y")
    box(s, f"{n}: толкатель", 43, -4, z0, p.GUARD_R - 2, 4, z0 + 5)
    for a in (-90, -55, 55, 90, 12, -12):
        cyl(s, f"{n}: винт щитка {a}", xy(45, a, z0 + 5 + (3 if abs(a) == 12 else 0)), 3.4, 20, xy(1, a, 0))
    paint(s, [n], "printed", "PETG")


def guard_sheet(s):
    n = "Щиток"
    r, z1 = p.GUARD_R, 24.0
    s.part(n, "DP-02.03", "Щиток, ПЭТ лист 1 мм, гнуть по рамке")
    s.sketch(f"{n}: контур", circle(0, 0, 2 * r + 2), circle(0, 0, 2 * r), offset=p.GUARD_LOW)
    s.extrude(f"{n}: контур", f"{n}: лист", z1 - p.GUARD_LOW, "new", body_name=n)
    box(s, f"{n}: срез", -70, -70, p.GUARD_LOW - 1, -8, 70, z1 + 1, "cut")
    for a in (-90, -55, 55, 90, 12, -12):
        cyl(s, f"{n}: отверстие {a}", xy(50, a, 16 + (3 if abs(a) == 12 else 0)), 3.4, 20, xy(1, a, 0))
    for i in (-1, 1):
        cyl(s, f"{n}: доступ к винту {i}", [HINGE[0], 31 if i > 0 else -45, HINGE[1]], 8.5, 14, "Y")
    paint(s, [n], "clear", "ПЭТ лист")


def column_arm(s):
    """Origin on the axis of the column."""
    n = "Упор на колонну"
    h, c = ARM_H, p.COLUMN_D
    tip = p.THROAT + p.KTR_X
    s.part(n, "DP-02.04", "Упор датчика на колонну, PETG")
    s.sketch(f"{n}: контур", circle(0, 0, c + 22))
    s.extrude(f"{n}: контур", f"{n}: кольцо", h, "new", body_name=n)
    box(s, f"{n}: рычаг", 10, -9, 0, tip + 7, 9, h)
    box(s, f"{n}: уши", -36, -10, 0, -15, 10, h)
    s.sketch(f"{n}: колонна", circle(0, 0, c + 0.2))
    s.extrude(f"{n}: колонна", f"{n}: отверстие", h, "cut")
    box(s, f"{n}: разрез", -40, -1.5, -1, -8, 1.5, h + 1, "cut")
    cyl(s, f"{n}: M5", [-29, -15, h / 2], 5.5, 30, "Y")
    paint(s, [n], "printed2", "PETG")


# ------------------------------------------------------------------ bought parts and what is already there
def bought(s, name, number, desc):
    s.part(name, number, desc, purchased=True)


def ring(s, name, number, desc, d, D, B):
    bought(s, name, number, desc)
    w = (D - d) / 2
    lathe(s, name, (d / 2, 0), (d / 2 + 0.3 * w, 0), (d / 2 + 0.3 * w, 0.5), (D / 2 - 0.3 * w, 0.5), (D / 2 - 0.3 * w, 0), (D / 2, 0), (D / 2, B), (D / 2 - 0.3 * w, B),
          (D / 2 - 0.3 * w, B - 0.5), (d / 2 + 0.3 * w, B - 0.5), (d / 2 + 0.3 * w, B), (d / 2, B))
    paint(s, [name], "steel", "Сталь")


def standard(s):
    ring(s, "Подшипник 6904-2RS", "6904-2RS", "Подшипник 20×37×9", *p.BRG_LO[:3])
    ring(s, "Подшипник 6004-2RS", "6004-2RS", "Подшипник 20×42×12", *p.BRG_UP[:3])
    n = "Шайба волновая 42"
    bought(s, n, "под 6004", "Шайба волновая под наружное кольцо Ø42")
    lathe(s, n, (p.WAVE[1] / 2, 0), (p.WAVE[0] / 2, 0), (p.WAVE[0] / 2, p.WAVE[3]), (p.WAVE[1] / 2, p.WAVE[3]))
    paint(s, [n], "steel", "Сталь")
    n = "Кольцо зажимное 20"
    bought(s, n, "20×40×13", "Кольцо зажимное разрезное, вал 20 мм")
    lathe(s, n, (10, 0), (19.5, 0), (20, 0.5), (20, 12.5), (19.5, 13), (10, 13))
    box(s, f"{n}: разрез", 5, -0.8, -1, 25, 0.8, 14, "cut")
    paint(s, [n], "dark", "Сталь")
    sector = lambda r0, r1, a, m: poly(*[xy(r, m + k) for r, k in ((r0, -a), (r1, -a), (r1 / cos(radians(a)), 0), (r1, a), (r0, a))])  # noqa: E731
    n = "Полумуфта Ø20"
    bought(s, n, "D40 L66 20×20", "Полумуфта кулачковая D40, зажим Ø20")
    s.sketch(f"{n}: контур", circle(0, 0, 40), circle(0, 0, 20))
    s.extrude(f"{n}: контур", f"{n}: ступица", p.COUPLING[2], "new", body_name=n)
    s.sketch(f"{n}: кулачок", sector(11.2, 19, 21, 0), offset=p.COUPLING[2])
    s.extrude(f"{n}: кулачок", f"{n}: кулачок", 14)
    s.polar([f"{n}: кулачок"], f"{n}: кулачки ×3", 3)
    paint(s, [n], "alu", "Д16Т")
    n = "Звёздочка муфты"
    bought(s, n, "98 Sh A", "Звёздочка муфты D40, 98 Sh A")
    s.sketch(f"{n}: кольцо", circle(0, 0, 20.6), circle(0, 0, 18))
    s.extrude(f"{n}: кольцо", f"{n}: кольцо", 12, "new", body_name=n)
    s.sketch(f"{n}: луч", sector(9.5, 19, 8, 30))
    s.extrude(f"{n}: луч", f"{n}: луч", 12)
    s.polar([f"{n}: луч"], f"{n}: лучи ×6", 6)
    paint(s, [n], "spider", "TPU")
    for n, L in (("Шпилька M5×175", 175.0), ("Шпилька M5×262", 262.0)):
        bought(s, n, n.split()[1], "Шпилька резьбовая DIN 975, 8.8")
        cyl(s, f"{n}: стержень", [0, 0, 0], 5, L, op="new", body=n)
        paint(s, [n], "steel", "Сталь")


def donor(s):
    d, L = p.CHUCK
    n = "Патрон 13 мм"
    bought(s, n, "от донора 2", "Патрон 1/2-20 UNF, от донора")
    lathe(s, n, (p.UNF[0] / 2 + 0.05, L), (p.UNF[0] / 2 + 0.05, L - 19), (3, L - 19), (3, 0), (8, 0), (d / 2 - 4, 16), (d / 2, 18), (d / 2, L - 1), (d / 2 - 1, L))
    paint(s, [n], "dark", "Сталь (сборка)")
    n = "Мотор-редуктор"
    (cd, cl), (gd, gl), (md, ml) = p.DONOR_CLUTCH, p.DONOR_BOX, p.DONOR_MOTOR
    bought(s, n, "от донора 1", "Мотор и двухскоростной редуктор шуруповёрта 18 В, от донора")
    lathe(s, n, (0, -p.DONOR_STUB), (p.UNF[1] / 2 - 0.02, -p.DONOR_STUB), (p.UNF[1] / 2 - 0.02, 0), (cd / 2 - 6, 0), (cd / 2 - 6, 1), (cd / 2, 3), (cd / 2, cl), (gd / 2, cl), (gd / 2, cl + gl),
          (md / 2, cl + gl), (md / 2, cl + gl + ml), (6, cl + gl + ml), (6, cl + gl + ml + p.DONOR_TAIL), (0, cl + gl + ml + p.DONOR_TAIL))
    w, t = p.DONOR_LUG
    box(s, f"{n}: рёбра", -w / 2, -gd / 2 - t, cl, w / 2, gd / 2 + t, cl + gl)
    paint(s, [n], "dark", "Сталь, медь")


def sensor(s):
    a, L, st = p.KTR
    n = "Датчик KTR-75"
    bought(s, n, "KTR-75", "Датчик положения потенциометрический с пружиной, 75 мм, 5 кОм")
    box(s, f"{n}: корпус", -a / 2, -a / 2, 0, a / 2, a / 2, L, "new", n)
    cyl(s, f"{n}: канал", [0, 0, 20], 6.4, L)
    paint(s, [n], "bought", "Покупное")
    n = "Шток KTR-75"
    bought(s, n, "KTR-75 шток", "Шток датчика (в комплекте)")
    cyl(s, f"{n}: стержень", [0, 0, -90], 6, 85, op="new", body=n)
    cyl(s, f"{n}: наконечник", [0, 0, -5], 8, 5, op="join")
    paint(s, [n], "steel", "Сталь")
    n = "Вентилятор 40 мм"
    bought(s, n, "4010, 24 В", "Вентилятор 40×40×10, 24 В")
    f = p.FAN[0] / 2
    box(s, f"{n}: рамка", -f, -f, 0, f, f, p.FAN[1], "new", n)
    cyl(s, f"{n}: проём", [0, 0, -1], 37, 12)
    for i, (x, y) in enumerate((x, y) for x in (-16, 16) for y in (-16, 16)):
        cyl(s, f"{n}: винт {i + 1}", [x, y, -1], 3.4, 12)
    cyl(s, f"{n}: ступица", [0, 0, 0], 20, 9, op="new", body="Крыльчатка")
    paint(s, [n, "Крыльчатка"], "dark", "Покупное")
    n = "Микровыключатель KW12"
    bought(s, n, "KW12-3", "Микровыключатель KW12-3, 20×10×6,4")
    box(s, f"{n}: корпус", -5, -10, -6.4, 5, 10, 0, "new", n)
    paint(s, [n], "dark", "Покупное")


def stand(s):
    bx, by, bz = p.BASE
    n = "Стойка: основание с колонной"
    bought(s, n, "имеется 1", "Основание и колонна стойки, имеются (размеры условные)")
    z0 = -p.TABLE_GAP
    box(s, f"{n}: плита", -p.THROAT - 35, -by / 2, z0 - bz, -p.THROAT - 35 + bx, by / 2, z0, "new", n)
    cyl(s, f"{n}: колонна", [-p.THROAT, 0, z0 - 1], p.COLUMN_D, p.COLUMN_TOP - z0 + 1, op="join")
    box(s, f"{n}: паз", -8, -60, z0 - bz - 1, 8, 60, z0 + 1, "cut")
    paint(s, [n], "stand", "Чугун")
    n = "Стойка: каретка"
    bought(s, n, "имеется 2", "Каретка с хомутом Ø43, имеется (размеры условные)")
    h = p.COLLAR_H
    zc = p.NECK_TOP - h
    s.sketch(f"{n}: контур", circle(0, 0, 63), offset=zc)
    s.extrude(f"{n}: контур", f"{n}: хомут", h, "new", body_name=n)
    box(s, f"{n}: рычаг", -p.THROAT, -14, zc, -20, 14, p.NECK_TOP)
    cyl(s, f"{n}: втулка", [-p.THROAT, 0, zc], 44, h + 25, op="join")
    cyl(s, f"{n}: под шейку", [0, 0, zc - 1], p.NECK_D, h + 2)
    cyl(s, f"{n}: под колонну", [-p.THROAT, 0, zc - 1], p.COLUMN_D + 0.1, h + 30)
    box(s, f"{n}: разрез", 15, -1.5, zc - 1, 40, 1.5, p.NECK_TOP + 1, "cut")
    paint(s, [n], "stand", "Д16Т")


# ------------------------------------------------------------------ control box: local origin at the lower left front corner, z up
PCB_AT = (13.0, 4.0)
POSTS = [(PCB_AT[0] + x, PCB_AT[1] + y) for x in (p.PCB[2], p.PCB[0] - p.PCB[2]) for y in (p.PCB[2], p.PCB[1] - p.PCB[2])]
CORNERS = [(x, y) for x in (7, p.BOX[0] - 7) for y in (7, p.BOX[1] - 7)]
PANEL = {"oled": (40, 88), "enc": (88, 88), "start": (40, 36), "stop": (80, 36), "estop": (168, 104)}


def control_box(s):
    n = "Корпус блока"
    X, Y, Z = p.BOX
    s.part(n, "DP-03.01", "Корпус блока управления, PETG")
    box(s, f"{n}: блок", 0, 0, 0, X, Y, Z, "new", n)
    s("solid.fillet", edges=[[x, y, Z / 2] for x in (0, X) for y in (0, Y)], radius=6, body=n, name=f"{n}: углы")
    box(s, f"{n}: полость", 3, 3, 3, X - 3, Y - 3, Z + 1, "cut")
    for i, (x, y) in enumerate(CORNERS):
        cyl(s, f"{n}: стойка крышки {i + 1}", [x, y, 2], 10, Z - 2, op="join")
        s.hole(f"{n}: втулка крышки {i + 1}", [x, y, Z], INS[0], depth=8)
    for i, (x, y) in enumerate(POSTS):
        cyl(s, f"{n}: стойка платы {i + 1}", [x, y, 2], 8, 7, op="join")
        s.hole(f"{n}: втулка платы {i + 1}", [x, y, 9], INS[0], depth=6.5)
    box(s, f"{n}: щель", X - 5, 20, 12, X + 5, 23, 52, "cut")
    s("solid.pattern.rectangular", features=[f"{n}: щель"], dir1=[0, 1, 0], count1=6, spacing1=7, name=f"{n}: вентиляция моста")
    box(s, f"{n}: приток", 125, -2, 8, 128, 5, 40, "cut")
    s("solid.pattern.rectangular", features=[f"{n}: приток"], dir1=[1, 0, 0], count1=7, spacing1=7, name=f"{n}: приток воздуха")
    for i in range(6):
        cyl(s, f"{n}: ввод {i + 1}", [22 + 18 * i, Y - 5, 30], 12.5, 10, "Y")
    paint(s, [n], "printed2", "PETG")


def control_panel(s):
    n = "Панель"
    X, Y, _ = p.BOX
    s.part(n, "DP-03.02", "Панель блока управления, PETG")
    box(s, f"{n}: лист", 0, 0, 0, X, Y, 3, "new", n)
    s("solid.fillet", edges=[[x, y, 1.5] for x in (0, X) for y in (0, Y)], radius=6, body=n, name=f"{n}: углы")
    for i, (x, y) in enumerate(CORNERS):
        cyl(s, f"{n}: винт {i + 1}", [x, y, -1], 3.4, 5)
    x, y = PANEL["oled"]
    box(s, f"{n}: окно OLED", x - 15.5, y - 8, -1, x + 15.5, y + 8, 4, "cut")
    for key, d in (("enc", 7.2), ("start", 16.2), ("stop", 16.2), ("estop", 22.3)):
        cyl(s, f"{n}: {key}", [*PANEL[key], -1], d, 5)
    for i, (t, at) in enumerate((("ПУСК", (40, 18)), ("СТОП", (80, 18)), ("НАСТРОЙКА", (88, 108)), ("АВАРИЙНЫЙ СТОП", (150, 74)))):
        s("sketch.create", plane="XY", name=f"{n}: надпись {i + 1}", offset=3)
        s("sketch.text", text=t, at=list(at), height=5, align="center", bold=True)
        s("sketch.finish")
        s.extrude(f"{n}: надпись {i + 1}", f"{n}: гравировка {i + 1}", 0.6, "cut", direction="negative")
    paint(s, [n], "printed", "PETG")


def modules(s):
    z = 9.0
    x0, y0 = PCB_AT
    n = "Плата drill-press-ctl"
    s.part(n, "DP-04", "Плата управления в сборе", purchased=False)
    box(s, f"{n}: текстолит", x0, y0, z, x0 + p.PCB[0], y0 + p.PCB[1], z + 1.6, "new", n)
    for i, (x, y) in enumerate(POSTS):
        cyl(s, f"{n}: M3 {i + 1}", [x, y, z - 1], 3.2, 4)
    box(s, f"{n}: высота деталей", x0 + 10, y0 + 12, z + 1.6, x0 + p.PCB[0] - 10, y0 + p.PCB[1] - 12, z + 1.6 + 27, "new", "Детали платы (габарит)")
    paint(s, [n], "pcb", "FR4")
    paint(s, ["Детали платы (габарит)"], "clear", "TPU")
    for name, number, desc, (ax, ay, az, bx, by, bz), key in (
            ("Мост IBT-2", "IBT-2", "Модуль 2×BTS7960 с радиатором", (128, 10, 6, 178, 60, 49), "red"),
            ("Реле K1", "JD1914 24 В", "Реле SPDT 40 А 24 В с колодкой", (126, 61, 3, 154, 89, 45), "dark"),
            ("Датчик тока", "ACS712-30A", "Модуль датчика тока ACS712ELC-30A", (159, 63, 6, 172, 94, 20), "pcb"),
            ("Резистор тормозной", "RX24-50 Вт 1 Ом", "Резистор 1 Ом 50 Вт в радиаторе", (20, 102, 3, 70, 118, 19), "brass")):
        bought(s, name, number, desc)
        box(s, f"{name}: габарит", ax, ay, az, bx, by, bz, "new", name)
        paint(s, [name], key, "Покупное")
    Z = p.BOX[2]
    bought(s, "Экран OLED", "SH1106 1,3″", "Экран OLED 128×64, 1,3″, I²C")
    x, y = PANEL["oled"]
    box(s, "Экран OLED: плата", x - 17.7, y - 16.7, Z - 5, x + 17.7, y + 16.7, Z - 1.5, "new", "Экран OLED")
    paint(s, ["Экран OLED"], "dark", "Покупное")
    for name, number, desc, key, d, top, deep, col in (("Энкодер", "EC11", "Энкодер EC11 с кнопкой", "enc", 15, 14, 12, "dark"), ("Кнопка «Пуск»", "16 мм, НО", "Кнопка 16 мм с подсветкой, зелёная", "start", 19, 4, 30, "green"),
                                                       ("Кнопка «Стоп»", "16 мм, НЗ", "Кнопка 16 мм, НЗ контакт, красная", "stop", 19, 4, 30, "red"), ("Аварийный стоп", "22 мм, 2НЗ", "Грибок 22 мм с фиксацией, 2 НЗ контакта", "estop", 40, 28, 48, "red")):
        bought(s, name, number, desc)
        q = PANEL[key]
        hole = {"enc": 7, "start": 16, "stop": 16, "estop": 22}[key]
        s.body = name
        cyl(s, f"{name}: шейка", [*q, Z - deep], hole, deep + 3, op="new", body=name)
        cyl(s, f"{name}: головка", [*q, Z + 3], d, top, op="join")
        paint(s, [name], col, "Покупное")


# ------------------------------------------------------------------ assembly
SCREWS = {}            # name -> how many were placed


def fastener(s, family, size, length, points, direction, name, number):
    """Standard part from the library at given points; a family, size and length is used once."""
    s("component.activate", component="root")
    kw = {"length": length} if length else {}
    default = {"washer": "Washer {}", "hex_nut": "Hex Nut {}", "socket_head_cap_screw": "SHCS {}x{}", "button_head_cap_screw": "BHCS {}x{}"}[family].format(size, length)
    s("parts.insert", parent="root", placements=[{"point": q, "direction": d} for q, d in zip(points, direction if isinstance(direction[0], (list, tuple)) else [direction] * len(points))],
          family=family, size=size, **kw)
    s("component.rename", component=default, name=name)
    s.meta(name, number, name, "Сталь", purchased=True)
    SCREWS[name] = len(points)


PLACE = {"Корпус шпинделя": 0, "Шпиндель": SP0, "Переходник": p.Z_HUB2, "Кольцо дистанционное": p.Z_BRG_UP + p.BRG_UP[2], "Кольцо магнитов": p.Z_RING, "Корпус муфты": p.Z_BODY,
         "Крышка окна": p.Z_BODY + 2, "Полухомут редуктора": p.Z_CLAMP, "Кожух мотора": p.Z_COVER, "Кольцо щитка": p.GUARD_Z, "Подшипник 6904-2RS": p.Z_BRG_LO, "Подшипник 6004-2RS": p.Z_BRG_UP,
         "Шайба волновая 42": p.Z_SEAT_UP, "Кольцо зажимное 20": p.Z_COLLAR, "Полумуфта Ø20": p.Z_COUPLING, "Звёздочка муфты": p.Z_COUPLING + p.COUPLING[2] + 2, "Патрон 13 мм": p.Z_FLANGE - p.CHUCK[1],
         "Мотор-редуктор": p.Z_DONOR, "Вентилятор 40 мм": p.Z_TOP}
MADE = (body, spindle, adapter, spacer, magnet_ring, housing, window_cover, hall_holder, strap, clamp, cover, guard_ring, guard_frame, guard_sheet, column_arm, control_box, control_panel)
ONE_BODY = ("Корпус шпинделя", "Шпиндель", "Переходник", "Кольцо дистанционное", "Кольцо магнитов", "Корпус муфты", "Крышка окна", "Держатель датчика Холла", "Скоба датчика",
            "Полухомут редуктора", "Кожух мотора", "Кольцо щитка", "Рамка щитка", "Щиток", "Упор на колонну", "Корпус блока", "Панель")
BOX_PARTS = ["Корпус блока", "Панель", "Плата drill-press-ctl", "Мост IBT-2", "Реле K1", "Датчик тока", "Резистор тормозной", "Экран OLED", "Энкодер", "Кнопка «Пуск»", "Кнопка «Стоп»", "Аварийный стоп"]
BOX_AT = [-60.0, 150.0, -p.TABLE_GAP - p.BASE[2]]


def up(z):
    return [0, 0, z]


def assemble(s):
    def move(occ, **kw):
        s("occurrence.move", occurrence=occ, space="world", **kw)

    def copy(name, n=1):
        for _ in range(n):
            s("occurrence.copy", component=name, parent="root")
    s("component.activate", component="root")
    s("occurrence.ground", occurrence="Корпус шпинделя:1", grounded=False)
    for name, z in PLACE.items():
        if z:
            move(f"{name}:1", translate=up(z))
    copy("Полухомут редуктора")
    s("occurrence.move", occurrence="Полухомут редуктора:2", axis=[0, 0, 1], angle="180 deg")
    s("occurrence.move", occurrence="Вентилятор 40 мм:1", axis=[0, 0, 1], angle="45 deg")
    copy("Полумуфта Ø20")
    flip = [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, p.Z_COUPLING + p.COUPLING[1]], [0, 0, 0, 1]]
    c, q = cos(pi / 3), sin(pi / 3)
    s("occurrence.move", occurrence="Полумуфта Ø20:2", to_matrix=[[c, q, 0, 0], [q, -c, 0, 0], [0, 0, -1, p.Z_COUPLING + p.COUPLING[1]], flip[3]])
    # holder: local z -> +y, local y -> +z
    z = p.Z_RING + p.MAGNETS[1] / 2
    s("occurrence.move", occurrence="Держатель датчика Холла:1", to_matrix=[[-1, 0, 0, 0], [0, 0, 1, R_H - 2], [0, 1, 0, z], [0, 0, 0, 1]])
    copy("Скоба датчика")
    for i, h in enumerate((20, H_HOUSING - 22)):
        move(f"Скоба датчика:{i + 1}", translate=[PAD_X, 0, p.Z_BODY + h - 7])
    move("Датчик KTR-75:1", translate=[p.KTR_X, 0, p.Z_KTR])
    move("Шток KTR-75:1", translate=[p.KTR_X, 0, ARM_Z])
    move("Упор на колонну:1", translate=[-p.THROAT, 0, ARM_Z])
    move("Микровыключатель KW12:1", translate=[37, 0, p.GUARD_Z + p.GUARD_H - 5])
    zr = p.Z_BODY - 12
    copy("Шпилька M5×175")
    copy("Шпилька M5×262")
    for name, angles in (("Шпилька M5×175", (135, 315)), ("Шпилька M5×262", (45, 225))):
        for i, a in enumerate(angles):
            move(f"{name}:{i + 1}", translate=xy(ROD_R, a, zr))
    for name in BOX_PARTS:
        move(f"{name}:1", translate=[BOX_AT[0], BOX_AT[1], BOX_AT[2] + (p.BOX[2] if name == "Панель" else 0)])
    # fasteners
    nut = p.Z_CLAMP + p.CLAMP_H - TIGHT
    hexes = [xy(ROD_R, 45 + 90 * i, nut + 1) for i in range(4)] + [xy(ROD_R, a, p.Z_TOP + 1) for a in (45, 225)]
    fastener(s, "washer", "M5", None, [[q[0], q[1], q[2] - 1] for q in hexes], [0, 0, 1], "Шайба 5", "ISO 7089 5")
    fastener(s, "hex_nut", "M5", None, hexes + [[-14, i * 48, p.Z_CLAMP + z] for i in (-1, 1) for z in (11, p.CLAMP_H - 11)] + [[-p.THROAT - 29, 10, ARM_Z + ARM_H / 2]],
             [[0, 0, 1]] * 6 + [[-1, 0, 0]] * 4 + [[0, 1, 0]], "Гайка M5", "ISO 4032 M5")
    fastener(s, "socket_head_cap_screw", "M5", 35, [[14, i * 48, p.Z_CLAMP + z] for i in (-1, 1) for z in (11, p.CLAMP_H - 11)], [1, 0, 0], "Винт M5×35", "ISO 4762 M5×35")
    fastener(s, "socket_head_cap_screw", "M5", 30, [[-p.THROAT - 29, -10, ARM_Z + ARM_H / 2]], [0, -1, 0], "Винт M5×30", "ISO 4762 M5×30")
    fastener(s, "socket_head_cap_screw", "M4", 30, [[-39, -10, p.GUARD_Z + p.GUARD_H / 2]], [0, -1, 0], "Винт M4×30", "ISO 4762 M4×30")
    fastener(s, "hex_nut", "M4", None, [[-39, 10, p.GUARD_Z + p.GUARD_H / 2]], [0, 1, 0], "Гайка M4", "ISO 4032 M4")
    fastener(s, "button_head_cap_screw", "M4", 12, [[HINGE[0], i * 31, HINGE[1]] for i in (-1, 1)], [[0, -1, 0], [0, 1, 0]], "Винт M4×12", "ISO 7380-1 M4×12")
    fastener(s, "socket_head_cap_screw", "M3", 25, [[PAD_X - p.KTR[0] - 4, y, p.Z_BODY + h] for y in (-13, 13) for h in (20, H_HOUSING - 22)], [-1, 0, 0], "Винт M3×25", "ISO 4762 M3×25")
    fastener(s, "button_head_cap_screw", "M3", 10, [[LID_X, y, p.Z_BODY + z] for y in (-19, 19) for z in (14, H_HOUSING - 34)], [1, 0, 0], "Винт M3×10", "ISO 7380-1 M3×10")
    fastener(s, "button_head_cap_screw", "M3", 8, [[0, R_H + 1, p.Z_RING + p.MAGNETS[1] / 2 + 11]]
             + [[BOX_AT[0] + x, BOX_AT[1] + y, BOX_AT[2] + p.BOX[2] + 3] for x, y in CORNERS] + [[BOX_AT[0] + x, BOX_AT[1] + y, BOX_AT[2] + 10.6] for x, y in POSTS],
             [[0, 1, 0]] + [[0, 0, 1]] * 8, "Винт M3×8", "ISO 7380-1 M3×8")
    fastener(s, "button_head_cap_screw", "M3", 16, [xy(FAN_R, a, p.Z_TOP + p.FAN[1]) for a in range(0, 360, 90)], [0, 0, 1], "Винт M3×16", "ISO 7380-1 M3×16")
    fastener(s, "hex_nut", "M3", None, [xy(FAN_R, a, p.Z_TOP - 3) for a in range(0, 360, 90)], [0, 0, -1], "Гайка M3", "ISO 4032 M3")


def build():
    SCREWS.clear()
    s = Script()
    for name, rho in RHO.items():
        s("material.create", name=name, density_g_cm3=rho)
    for part in MADE:
        part(s)
    standard(s)
    donor(s)
    sensor(s)
    stand(s)
    modules(s)
    assemble(s)
    return s


HEAD = ["Корпус шпинделя:1", "Корпус муфты:1", "Крышка окна:1", "Держатель датчика Холла:1", "Скоба датчика:1", "Скоба датчика:2", "Полухомут редуктора:1", "Полухомут редуктора:2", "Кожух мотора:1",
        "Кольцо щитка:1", "Подшипник 6904-2RS:1", "Подшипник 6004-2RS:1", "Шайба волновая 42:1", "Шпилька M5×175:1", "Шпилька M5×175:2", "Шпилька M5×262:1", "Шпилька M5×262:2",
        "Датчик KTR-75:1", "Вентилятор 40 мм:1", "Микровыключатель KW12:1", "Стойка: каретка:1", "Мотор-редуктор:1"]
TURNING = ["Шпиндель:1", "Патрон 13 мм:1", "Кольцо дистанционное:1", "Кольцо зажимное 20:1", "Кольцо магнитов:1", "Полумуфта Ø20:1", "Полумуфта Ø20:2", "Звёздочка муфты:1", "Переходник:1"]
GUARD = ["Рамка щитка:1", "Щиток:1"]
STILL = ["Стойка: основание с колонной:1", "Упор на колонну:1", "Шток KTR-75:1", *[f"{n}:1" for n in BOX_PARTS]]


def joints(screws):
    """screws: {name: count} as placed. Order of the points above decides which screw belongs to which group."""
    s = Script()
    head, still, guard = list(HEAD), list(STILL), list(GUARD)
    where = {"Гайка M5": lambda i: still if i == 10 else head, "Винт M5×30": lambda i: still, "Винт M4×12": lambda i: guard, "Винт M3×8": lambda i: head if i < 1 else still}
    for name, n in screws.items():
        for i in range(n):
            where.get(name, lambda i: head)(i).append(f"{name}:{i + 1}")
    s("occurrence.ground", occurrence=STILL[0])
    for group in (still, head, TURNING, guard):
        s("joint.rigid_group", occurrences=group)
    at = lambda x, y, z, d: {"occurrence": "Корпус шпинделя:1", "point": [x, y, z], "z": d}  # noqa: E731
    s("joint.as_built", type="slider", name="Подача", a=STILL[0], b="Корпус шпинделя:1", at=at(0, 0, 0, [0, 0, -1]), limits=[[0, p.STROKE]])
    s("joint.as_built", type="revolute", name="Шпиндель", a="Корпус шпинделя:1", b="Шпиндель:1", at=at(0, 0, 0, [0, 0, 1]))
    s("joint.as_built", type="revolute", name="Щиток", a="Корпус шпинделя:1", b="Рамка щитка:1", at=at(HINGE[0], 0, HINGE[1], [0, -1, 0]), limits=[[0, 95]])
    s("motion.study", name="Сверление", steps=72, keys=[{"joint": "Подача", "points": [[0, 0], [36, p.STROKE], [72, 0]]}, {"joint": "Шпиндель", "points": [[0, 0], [72, 1080]]}])
    s("motion.study", name="Щиток", steps=19, keys=[{"joint": "Щиток", "points": [[0, 0], [19, 95]]}])
    return s
