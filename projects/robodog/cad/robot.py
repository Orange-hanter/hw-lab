"""Robot RD-00 as a SolidCraft assembly: frame, eight linked actuators, four legs, joints and gaits as motion studies.

Leg parts are modelled in the thigh frame of mech/build.py: hip axis = Z, thigh downwards = -Y, z = 0 at the output
face of the knee actuator. World: X forward, Y left, Z up, origin in the middle of the spine.
"""
import sys
from math import acos, asin, atan2, cos, degrees, hypot, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from dims import p  # noqa: E402
from actuator import COLOR, boss_edges, bosses, insert, nth, paint, pol, xy  # noqa: E402
import deck_parts  # noqa: E402
import foot_parts as foot  # noqa: E402
import kit_parts  # noqa: E402
from sc import Script, circle, poly, rect, slot, turned  # noqa: E402

COLOR.update(link="#e06c22", bay="#2f5d8c", foot="#26282b", cell="#3f6fb0")
L1, L2, SX = p.L1 * 1000, p.L2 * 1000, [v * 1000 for v in p.SPINE]
HX = p.HIP_X * 1000
ACT = p.ACT_L * 1000
KNEE = -2 * acos((p.STAND_H - p.FOOT_R) / (p.L1 + p.L2))     # standing pose
HIP = -KNEE / 2
A = KNEE - d.KNEE_MID                                         # crank angle, 0 = square to the thigh
TOP = d.THIGH_T + 1                                           # crank arm and shank lie above the thigh
PARAMS = {
    "OD": (d.OD, "actuator housing"), "BOSS": (d.BOSS, "bolt boss"), "BOLT_R": (d.BOLT_R, "housing bolts, radius"),
    "L1": (L1, "thigh"), "L2": (L2, "shank"), "THIGH_T": (d.THIGH_T, "thigh plate"), "CRANK": (d.CRANK, "crank and shank lever"),
    "KNEE_T": (d.KNEE_T, "knee boss"), "BRG625_D": (d.KNEE_BRG[1], "625 outside"), "BRG625_B": (d.KNEE_BRG[2], "625 width"),
    "ROD_T": (d.ROD_T, "rod, aluminium"), "BRG624_D": (d.ROD_BRG[1], "624 outside"), "FIT": (d.FIT, "radial clearance of printed seats"),
    "OUT_R": (d.OUT_R, "3 x M4 on the output"), "SPINE_L": (SX[0], "spine"), "SPINE_T": (SX[1], "spine"), "SPINE_H": (SX[2], "spine"),
    "HIP_X": (HX, "hip axis to the middle"), "FLOOR_R": (d.FLOOR_R, "actuator to spine screws, radius"),
    "BAY_L": (d.BAY[0], "battery bay"), "BAY_H": (d.BAY[1], "battery bay"), "BAY_W": (d.BAY[2], "battery bay"), "BAY_T": (d.BAY[3], "battery bay wall"),
    "FOOT_R": (p.FOOT_R * 1000, "foot"),
}


# ------------------------------------------------------------------ 4 x 4 placements, row by row
def mul(*ms):
    out = ms[0]
    for m in ms[1:]:
        out = [[sum(out[i][k] * m[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
    return out


def pos(x=0.0, y=0.0, z=0.0):
    return [[1, 0, 0, x], [0, 1, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def rot(axis, a):
    c, s = cos(a), sin(a)
    return {"x": [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]],
            "z": [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]}[axis]


def flat(m):
    return [v for row in m for v in row]


def at(m, x=0.0, y=0.0, z=0.0, w=1):
    return [m[i][0] * x + m[i][1] * y + m[i][2] * z + m[i][3] * w for i in range(3)]


CRADLE = [1000 * p.BATTERY_AT[0] + i * (d.BATTERY[0] / 2 + 3) for i in (-1, 1)]       # ribs at both ends of the battery
PLATE = rot("x", pi / 2)                                      # spine and bay: local z = -Y of the world


def leg_frames(leg):
    """World placements of everything in one leg, standing. Right legs mirror the left ones."""
    x, y = p.LEG_XY[p.LEGS.index(leg)]
    side = 1 if y > 0 else -1
    base = mul(pos(x * 1000, side * SX[1] / 2, 0), rot("x", -pi / 2 * side), rot("z", pi if side > 0 else 0))
    turn = mul(base, rot("z", HIP * side))
    thigh = mul(turn, pos(0, 0, 2 * ACT))
    pin = (side * d.CRANK * cos(A), d.CRANK * sin(A))
    wires_up = rot("z", d.ACT_TURN)
    return {"side": side, "hip": mul(base, wires_up), "knee": mul(turn, pos(0, 0, ACT), wires_up), "thigh": thigh,
            "crank": mul(thigh, rot("z", A if side > 0 else pi - A)),
            "shank": mul(thigh, pos(0, -L1, TOP), rot("z", side * KNEE)),
            "foot": mul(thigh, pos(0, -L1, TOP), rot("z", side * KNEE), pos(0, -L2, 0), rot("z", side * d.TILT)),
            "rod": mul(thigh, pos(*pin, d.ROD_Z)), "pin": pin}


# ------------------------------------------------------------------ helpers
def group(s, name, number, desc):
    s("component.create", name=name, parent="root", activate=False)
    s.meta(name, number, desc)


def std(s, parent, default, name, number, points, direction, material="Сталь", **kw):
    s("component.activate", component="root")
    s("parts.insert", parent=parent, placements=[{"point": list(q), "direction": direction} for q in points], **kw)
    s("component.rename", component=default, name=name)
    s.meta(name, number, name.removesuffix(" (П)"), material, purchased=True)


def bearing(s, parent, name, number, bore, out, b, points):
    """624 is not in the library; both small bearings are drawn the same way."""
    s.part(name, number, f"Подшипник {number}, {bore:g}×{out:g}×{b:g}", purchased=True, parent=parent)
    ri, ro = bore / 2, out / 2
    wall = (ro - ri) * 0.28
    s.sketch(f"{name}: профиль", turned((ri, 0), (ri + wall, 0), (ri + wall, 0.4), (ro - wall, 0.4), (ro - wall, 0), (ro, 0),
                                        (ro, b), (ro - wall, b), (ro - wall, b - 0.4), (ri + wall, b - 0.4), (ri + wall, b), (ri, b)), plane="XZ")
    s.revolve(f"{name}: профиль", f"{name}: кольца", body_name=name)
    paint(s, [name], "steel", "Подшипник (экв.)")
    spread(s, name, parent, points)


def spread(s, name, parent, points):
    s("component.activate", component="root")
    for _ in points[1:]:
        s("occurrence.copy", component=name, parent=parent)
    for i, q in enumerate(points):
        if any(q):
            s("occurrence.move", occurrence=f"{name}:{i + 1}", translate=list(q), space="world")


# ------------------------------------------------------------------ frame
def spine(s):
    s.part("Хребтина", "RD-03.01", "Хребтина, лист Д16Т 3 мм, ЧПУ", parent="Рама")
    s.sketch("Хребтина: контур", poly(("-SPINE_L/2", "-SPINE_H/2"), ("SPINE_L/2", "-SPINE_H/2"), ("SPINE_L/2", "SPINE_H/2"), ("-SPINE_L/2", "SPINE_H/2")),
             offset="-SPINE_T/2")
    s.extrude("Хребтина: контур", "Хребтина: лист", "SPINE_T", "new", body_name="Хребтина")
    s("solid.fillet", edges=[[x * SX[0] / 2, y * SX[2] / 2, 0] for x in (-1, 1) for y in (-1, 1)], radius="12 mm", body="Хребтина", name="Хребтина: углы R12")
    s.sketch("Хребтина: окна под приводы", circle("HIP_X", 0, "46 mm"), circle("-HIP_X", 0, "46 mm"), offset="SPINE_T/2")
    s.extrude("Хребтина: окна под приводы", "Хребтина: окна Ø46", "SPINE_T", "cut", direction="negative")
    windows = [(sx * 60, y, 34, 20) for sx in (-1, 1) for y in (-19, 19)] + [(0, y, 60, 18) for y in (-18, 18)]
    s.sketch("Хребтина: облегчение", *[rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2) for x, y, w, h in windows], offset="SPINE_T/2")
    s.extrude("Хребтина: облегчение", "Хребтина: окна облегчения", "SPINE_T", "cut", direction="negative")
    s("solid.fillet", edges=[[x + i * w / 2, y + j * h / 2, 0] for x, y, w, h in windows for i in (-1, 1) for j in (-1, 1)], radius="4 mm",
      body="Хребтина", name="Хребтина: углы окон R4")
    s.sketch("Хребтина: резьбы", *[("sketch.point", {"point": [f"{sx}*HIP_X + FLOOR_R*cos({a} deg)", f"FLOOR_R*sin({a} deg)"]})
                                   for sx in (-1, 1) for a in (22.5 + 45 * i for i in range(8))], offset="SPINE_T/2")
    s("solid.hole", sketch="Хребтина: резьбы", thread="M3", name="Хребтина: M3 ×16 под приводы")
    s.sketch("Хребтина: отсек", *[("sketch.point", {"point": list(q)}) for q in d.BAY_HOLES], offset="SPINE_T/2")
    s("solid.hole", sketch="Хребтина: отсек", diameter="3.4 mm", name="Хребтина: Ø3,4 ×6 под отсек")
    s.sketch("Хребтина: мозг", *[("sketch.point", {"point": [d.BRAIN_X + x, 0]}) for x in (36, -36)], offset="SPINE_T/2")
    s("solid.hole", sketch="Хребтина: мозг", thread="M3", name="Хребтина: M3 ×2 под плату управления")
    s.sketch("Хребтина: питание", *[("sketch.point", {"point": list(d.on_power(x, y))}) for x, y in d.POWER_HOLES], offset="SPINE_T/2")
    s("solid.hole", sketch="Хребтина: питание", thread="M3", name="Хребтина: M3 ×4 под плату питания")
    s.sketch("Хребтина: голова", *[("sketch.point", {"point": list(q)}) for q in d.HEAD_HOLES], offset="SPINE_T/2")
    s("solid.hole", sketch="Хребтина: голова", diameter="3.4 mm", name="Хребтина: Ø3,4 ×2 под голову")
    paint(s, ["Хребтина"], "alu", "Д16Т")


def bay(s):
    l, h, w, t = d.BAY
    z = SX[1] / 2
    s.part("Батарейный отсек", "RD-03.02", "Батарейный отсек, PETG", parent="Рама")
    s.sketch("Отсек: контур", poly(("-BAY_L/2", "-BAY_H/2"), ("BAY_L/2", "-BAY_H/2"), ("BAY_L/2", "BAY_H/2"), ("-BAY_L/2", "BAY_H/2")), offset="SPINE_T/2")
    s.extrude("Отсек: контур", "Отсек: объём", "BAY_W", "new", body_name="Батарейный отсек")
    s("solid.fillet", edges=[[i * l / 2, j * h / 2, z + w / 2] for i in (-1, 1) for j in (-1, 1)], radius="6 mm", body="Батарейный отсек", name="Отсек: углы R6")
    s("solid.fillet", edges=[[0, h / 2, z + w]], radius="3 mm", body="Батарейный отсек", name="Отсек: ребро дна R3")
    s("solid.shell", faces=[[0, 0, z]], thickness="BAY_T", body="Батарейный отсек", name="Отсек: оболочка 1,2")
    s.sketch("Отсек: бобышки", *[circle(x, y, "9 mm") for x, y in d.BAY_HOLES], poly(("-BAY_L/2 + 0.6 mm", "-BAY_H/2 + 0.6 mm"), ("BAY_L/2 - 0.6 mm", "-BAY_H/2 + 0.6 mm"),
             ("BAY_L/2 - 0.6 mm", "BAY_H/2 - 0.6 mm"), ("-BAY_L/2 + 0.6 mm", "BAY_H/2 - 0.6 mm")), offset="SPINE_T/2")
    s.extrude("Отсек: бобышки", "Отсек: бобышки ×6", "9 mm", profiles=[{"point": [x - (1 if x > 0 else -1 if x < 0 else 0), y - (1 if y > 0 else -1)]} for x, y in d.BAY_HOLES])
    s.sketch("Отсек: втулки", *[("sketch.point", {"point": list(q)}) for q in d.BAY_HOLES], offset="SPINE_T/2")
    s("solid.hole", sketch="Отсек: втулки", diameter="4 mm", depth="7 mm", name="Отсек: под втулки M3 ×6")
    s.sketch("Отсек: ложемент", *[rect(x - 0.8, -41.2, x + 0.8, 41.2) for x in CRADLE], offset=f"SPINE_T/2 + BAY_W - BAY_T")
    s.extrude("Отсек: ложемент", "Отсек: рёбра под батарею", "14 mm", direction="negative")
    s.sketch("Отсек: вентиляция", *[slot((x - 9, y), (x + 9, y), 5) for x in (-42, -14, 14, 42) for y in (-26, 0, 26)], offset="SPINE_T/2 + BAY_W")
    s.extrude("Отсек: вентиляция", "Отсек: щели ×12", "3 mm", "cut", direction="negative")
    s.sketch("Отсек: провод", slot((-10, 20), (10, 20), 12), plane="YZ", offset="BAY_L/2 - 4 mm")
    s.extrude("Отсек: провод", "Отсек: вывод силового провода", "8 mm", "cut")
    paint(s, ["Батарейный отсек"], "bay", "PETG")


def bumper(s, name, number, desc, parent, outline, slots, z0, z1, floor_, inner):
    """Hollow TPU bumper pushed over a finger: two thin skins that bend into a gap before the stop turns solid."""
    s.part(name, number, desc, parent=parent)
    s.sketch(f"{name}: контур", *outline, offset=f"{z0} mm")
    s.extrude(f"{name}: контур", f"{name}: корпус", f"{z1 - z0} mm", "new", body_name=name, **inner)
    s.sketch(f"{name}: полости", *slots, offset=f"{z0} mm")
    s.extrude(f"{name}: полости", f"{name}: гнездо и полости", f"{floor_ - z0} mm", "cut")
    paint(s, [name], "foot", "TPU")


def hip_bumper(s):
    r0, r1 = d.FIN_R
    w, b, g, k = d.FIN_W / 2, d.PAD_BASE, d.PAD_GAP, d.PAD_SKIN
    a = w + b
    slots = [rect(-r1 - 0.05, -w - 0.05, -r0 + 0.05, w + 0.05), *[rect(-r1, y0, -r0, y1) for y0, y1 in ((a, a + g), (-a - g, -a))]]
    bumper(s, "Отбойник бедра", "RD-03.04", "Отбойник упора бедра, TPU 95A", "Рама", [rect(-r1 - 1.2, -a - g - k, -r0 + 1.2, a + g + k)], slots,
           d.Z_TOP + 1.6, d.Z_TOP + d.FIN_H + 1, d.Z_TOP + d.FIN_H, {})
    s("component.activate", component="root")
    back = mul(rot("x", -pi / 2))
    for _ in p.LEGS[1:]:
        s("occurrence.copy", component="Отбойник бедра", parent="Рама")
    for i, leg in enumerate(p.LEGS):
        s("occurrence.move", occurrence=f"Отбойник бедра:{i + 1}", to_matrix=flat(mul(back, leg_frames(leg)["hip"])))


def frame(s):
    z = SX[1] / 2
    group(s, "Рама", "RD-03", "Рама в сборе")
    spine(s)
    bay(s)
    s.part("Батарея 3S", "3S-2200", "Аккумулятор 3S 2200 мА·ч 40C (габарит ~106×34×26, проверить)", purchased=True, parent="Рама")
    bl, bh, bw = d.BATTERY
    bx, by = 1000 * p.BATTERY_AT[0], -1000 * p.BATTERY_AT[1]
    s.sketch("Батарея: контур", rect(bx - bl / 2, -bh / 2, bx + bl / 2, bh / 2), offset=f"{by - bw / 2} mm")
    s.extrude("Батарея: контур", "Батарея: корпус", f"{bw} mm", "new", body_name="Батарея 3S")
    s("solid.fillet", edges=[[bx + i * bl / 2, j * bh / 2, by] for i in (-1, 1) for j in (-1, 1)], radius="4 mm", body="Батарея 3S", name="Батарея: углы")
    s("material.create", name="Жгут (экв.)", density_g_cm3=1.06)            # 2 x 18 AWG silicone + 3 x 26 AWG, about 30 g/m
    s("material.create", name="Батарея (экв.)", density_g_cm3=2.05)
    paint(s, ["Батарея 3S"], "cell", "Батарея (экв.)")
    s.part("Плита управления", "RD-03.03", "Плита под ESP32-S3, IMU и CAN, PETG", parent="Рама")
    bx = d.BRAIN_X
    s.sketch("Плита: контур", rect(bx - 44, -26, bx + 44, 26), offset=f"{-z - 6} mm")
    s.extrude("Плита: контур", "Плита: лист", "2.4 mm", "new", direction="negative", body_name="Плита управления")
    s("solid.fillet", edges=[[bx + i * 44, j * 26, -z - 7.2] for i in (-1, 1) for j in (-1, 1)], radius="5 mm", body="Плита управления", name="Плита: углы R5")
    s.sketch("Плита: стойки", circle(bx + 36, 0, 8), circle(bx - 36, 0, 8), offset=f"{-z} mm")
    s.extrude("Плита: стойки", "Плита: стойки ×2", "7 mm", direction="negative")
    s.sketch("Плита: винты", *[("sketch.point", {"point": [bx + x, 0]}) for x in (36, -36)], offset=f"{-z - 8.4} mm")
    s("solid.hole", sketch="Плита: винты", diameter="3.4 mm", name="Плита: Ø3,4 ×2")
    paint(s, ["Плита управления"], "shell", "PETG")
    s.part("Электроника", "ESP32-S3 + IMU + CAN", "ESP32-S3 devkit, модуль IMU, трансивер CAN (габариты, проверить)", purchased=True, parent="Рама")
    for name, x0, y0, x1, y1, h, col in (("ESP32-S3 devkit", -31, -24, 31, 1.5, 1.6, "pcb"), ("Модуль ESP32", 5, -20.5, 30.5, -2.5, 3.2, "steel"),
                                         ("Модуль IMU", -30, 6, -8, 22, 1.6, "pcb"), ("Трансивер CAN", 4, 6, 26, 22, 1.6, "pcb")):
        z0 = -z - 10.4 - (1.6 if name == "Модуль ESP32" else 0)
        s.sketch(f"{name}: контур", rect(bx + x0, y0, bx + x1, y1), offset=f"{z0} mm")
        s.extrude(f"{name}: контур", f"{name}: габарит", h, "new", direction="negative", body_name=name)
        paint(s, [name], col, "FR4")
    insert(s, "Втулка M3 отсека", "INS-M3x5.7", "Втулка резьбовая M3×5,7 латунь", 3, 4.0, 5.7, parent="Рама")
    spread(s, "Втулка M3 отсека", "Рама", [(x, y, z) for x, y in d.BAY_HOLES])
    posts, nuts = deck_parts.power(s, std)
    spread(s, "Стойка M3×8", "Рама", posts)
    button = "button_head_cap_screw"
    std(s, "Рама", "BHCS M3x8", "Винт M3×8", "ISO 7380-1 M3×8", [(x, y, -z) for x, y in d.BAY_HOLES if y < 0] + nuts, [0, 0, -1], family=button, size="M3", length=8)
    std(s, "Рама", "BHCS M3x12", "Винт M3×12 (П)", "ISO 7380-1 M3×12",
        [(x, y, -z - d.FLANGE[0]) for x, y in d.BAY_HOLES if y > 0] + [(bx + x, 0, -z - 8.4) for x in (-36, 36)], [0, 0, -1], family=button, size="M3", length=12)
    floor, long = [], []
    back = mul(rot("x", -pi / 2))                             # world to the local frame of the frame parts
    for leg in p.LEGS:
        m = mul(back, leg_frames(leg)["hip"])
        n = at(m, 0, 0, 1, 0)
        floor.append(([at(m, *xy(d.FLOOR_R, d.FLOOR_A + 90 * i, d.FLOOR)) for i in range(4)], n))
        long.append(([at(m, *xy(d.BOLT_R, 45 + 90 * i, d.Z_TOP - d.HEAD_H)) for i in range(4)], n))
    for sets, kw, default, name, number in ((floor, dict(family=button, size="M3", length=6), "BHCS M3x6", "Винт M3×6", "ISO 7380-1 M3×6"),
                                            (long, dict(family="socket_head_cap_screw", size="M3", length=55), "SHCS M3x55", "Винт M3×55", "ISO 4762 M3×55")):
        s("component.activate", component="root")
        s("parts.insert", parent="Рама", placements=[{"point": q, "direction": n} for qs, n in sets for q in qs], **kw)
        s("component.rename", component=default, name=name)
        s.meta(name, number, name, "Сталь", purchased=True)
    hip_bumper(s)


# ------------------------------------------------------------------ leg
def thigh(s):
    group(s, "Бедро в сборе", "RD-04", "Бедро в сборе с подшипниками колена")
    s.part("Бедро", "RD-04.01", "Бедро, PETG", parent="Бедро в сборе")
    s.sketch("Бедро: фланец", circle(0, 0, "OD"), *bosses(), offset="-0.5 mm")
    s.extrude("Бедро: фланец", "Бедро: фланец на корпус привода", "THIGH_T + 0.5 mm", "new", body_name="Бедро")
    s("solid.fillet", edges=boss_edges(4), radius="2 mm", body="Бедро", name="Бедро: галтели бобышек")
    s.sketch("Бедро: балка", poly((-19, -24), (19, -24), ("13 mm", "-L1"), ("-13 mm", "-L1")))
    s.extrude("Бедро: балка", "Бедро: балка", "THIGH_T")
    s.sketch("Бедро: колено", circle(0, "-L1", "26 mm"), offset="THIGH_T")
    s.extrude("Бедро: колено", "Бедро: корпус подшипников колена", "KNEE_T", direction="negative")
    s.sketch("Бедро: окно", poly((-10.5, -47), (10.5, -47), (8.6, -L1 + 20), (-8.6, -L1 + 20)), offset="THIGH_T")
    s.extrude("Бедро: окно", "Бедро: окно облегчения", "THIGH_T", "cut", direction="negative")
    s("solid.fillet", edges=[[10.5, -47, 4], [-10.5, -47, 4], [8.6, -L1 + 20, 4], [-8.6, -L1 + 20, 4]], radius="4 mm", body="Бедро", name="Бедро: углы окна R4")
    s.sketch("Бедро: проход", circle(0, 0, d.BRG[1] - 5), offset="THIGH_T")
    s.extrude("Бедро: проход", "Бедро: проход кривошипа Ø53", "THIGH_T + 0.5 mm", "cut", direction="negative")
    s.sketch("Бедро: упоры", *[poly(*q) for q in d.knee_ears()], offset="THIGH_T")
    s.extrude("Бедро: упоры", "Бедро: упоры колена ×2", "THIGH_T - 1 mm", direction="negative")
    s.sketch("Бедро: прижим", circle(0, 0, d.BRG[1] - 5), circle(0, 0, d.BRG[1] - 0.4), offset="-0.5 mm")
    s.extrude("Бедро: прижим", "Бедро: поясок прижима 6809", "0.2 mm", direction="negative")
    s.hole("Бедро: под M3", [*pol("BOLT_R", 45), "THIGH_T"], "3.4 mm", type="counterbore", cb_diameter=d.HEAD_D, cb_depth="4 mm")
    s.polar(["Бедро: под M3"], "Бедро: M3 ×4 с потайкой головки", 4)
    for z, side, dr in (("THIGH_T", "снаружи", "negative"), ("THIGH_T - KNEE_T", "изнутри", "positive")):
        s.sketch(f"Бедро: 625 {side}", circle(0, "-L1", "BRG625_D + FIT"), offset=z)
        s.extrude(f"Бедро: 625 {side}", f"Бедро: посадка 625 {side}", "BRG625_B", "cut", direction=dr)
    s.sketch("Бедро: ось", circle(0, "-L1", "11 mm"), offset="THIGH_T")
    s.extrude("Бедро: ось", "Бедро: проход оси колена", "KNEE_T", "cut", direction="negative")
    paint(s, ["Бедро"], "link", "PETG")
    zb = d.THIGH_T - d.KNEE_T
    bearing(s, "Бедро в сборе", "Подшипник 625ZZ", "625ZZ", *d.KNEE_BRG, [(0, -L1, zb), (0, -L1, d.THIGH_T - d.KNEE_BRG[2])])
    s.part("Втулка дистанционная", "RD-04.02", "Втулка дистанционная 5,2×8×4, Д16Т, токарная", parent="Бедро в сборе")
    s.sketch("Втулка: профиль", turned((2.6, 0), (4, 0), (4, 4), (2.6, 4)), plane="XZ")
    s.revolve("Втулка: профиль", "Втулка: точёная", body_name="Втулка дистанционная")
    paint(s, ["Втулка дистанционная"], "alu", "Д16Т")
    spread(s, "Втулка дистанционная", "Бедро в сборе", [(0, -L1, zb + 5)])
    std(s, "Бедро в сборе", "SHCS M3x60", "Винт M3×60", "ISO 4762 M3×60", [xy(d.BOLT_R, 45 + 90 * i, d.THIGH_T - 4) for i in range(4)], [0, 0, 1],
        family="socket_head_cap_screw", size="M3", length=60)
    std(s, "Бедро в сборе", "BHCS M4x8", "Винт M4×8", "ISO 7380-1 M4×8", [xy(d.OUT_R, 120 * i + degrees(d.ACT_TURN), d.FLOOR - ACT) for i in range(3)], [0, 0, 1],
        family="button_head_cap_screw", size="M4", length=8)


def hexagon(x, y, af):
    r = af / 3 ** 0.5
    return poly(*[(x + r * cos(radians(60 * i)), y + r * sin(radians(60 * i))) for i in range(6)])


def crank(s):
    c = d.CRANK
    group(s, "Кривошип в сборе", "RD-05", "Кривошип в сборе")
    s.part("Кривошип", "RD-05.01", "Кривошип, PETG", parent="Кривошип в сборе")
    s.sketch("Кривошип: ступица", circle(0, 0, "38 mm"))
    s.extrude("Кривошип: ступица", "Кривошип: ступица", "THIGH_T + 6 mm", "new", body_name="Кривошип")
    s.sketch("Кривошип: рычаг", circle("CRANK", 0, "12 mm"), poly((8, -11), ("CRANK", "-6 mm"), ("CRANK", "6 mm"), (8, 11)), offset="THIGH_T + 1 mm")
    s.extrude("Кривошип: рычаг", "Кривошип: рычаг", "5 mm")
    s.sketch("Кривошип: платик", circle("CRANK", 0, "6 mm"), offset="THIGH_T + 6 mm")
    s.extrude("Кривошип: платик", "Кривошип: платик под 624", "0.5 mm")
    s.sketch("Кривошип: окно", circle(0, 0, "17 mm"), offset="THIGH_T + 6 mm")
    s.extrude("Кривошип: окно", "Кривошип: окно Ø17", "THIGH_T + 6 mm", "cut", direction="negative")
    s.sketch("Кривошип: упор", rect(-d.LUG_R, -d.LUG_W / 2, -d.HUB_R + 1.5, d.LUG_W / 2))
    s.extrude("Кривошип: упор", "Кривошип: выступ упора колена", f"{d.LUG_H} mm")
    s.hole("Кривошип: под M4", [*pol("OUT_R", 0), "THIGH_T + 6 mm"], "4.4 mm", type="counterbore", cb_diameter="8.5 mm", cb_depth="8 mm")
    s.polar(["Кривошип: под M4"], "Кривошип: M4 ×3 к выходу", 3)
    s.hole("Кривошип: палец", ["CRANK", 0, "THIGH_T + 6.5 mm"], "4.1 mm")
    s.sketch("Кривошип: гайка", hexagon(c, 0, 7.2), offset="THIGH_T + 1 mm")
    s.extrude("Кривошип: гайка", "Кривошип: гнездо гайки M4", "2.4 mm", "cut")
    s("solid.chamfer", edges=[[0, 19, d.THIGH_T + 6]], distance="0.8 mm", body="Кривошип", name="Кривошип: фаска")
    paint(s, ["Кривошип"], "link", "PETG")
    w, b, g, k = d.LUG_W / 2, d.PAD_BASE, d.KNEE_GAP, d.KNEE_SKIN
    a = w + b
    f = a + g + k
    ri, ro = d.HUB_R + 0.15, d.LUG_R + 1.1
    side = [[(-cos(q) * r, sin(q) * r) for q in (i / 8 * s_ for i in range(-8, 9))] for r, s_ in ((ro, asin(f / ro)), (ri, asin(f / ri)))]
    bumper(s, "Отбойник колена", "RD-05.02", "Отбойник упора колена, TPU 95A", "Кривошип в сборе", [poly(*side[0], *reversed(side[1]))],
           [rect(-d.LUG_R - 0.05, -w - 0.05, -d.HUB_R + 2, w + 0.05), *[rect(-23.6, y0, -19.8, y1) for y0, y1 in ((a, a + g), (-a - g, -a))]], 0.3, d.LUG_H, d.LUG_H, {})
    std(s, "Кривошип в сборе", "SHCS M4x12", "Винт M4×12", "ISO 4762 M4×12", [xy(d.OUT_R, 120 * i, 6) for i in range(3)], [0, 0, 1],
        family="socket_head_cap_screw", size="M4", length=12)
    std(s, "Кривошип в сборе", "BHCS M4x10", "Винт M4×10", "ISO 7380-1 M4×10", [(c, 0, d.ROD_Z + d.ROD_T)], [0, 0, 1],
        family="button_head_cap_screw", size="M4", length=10)
    std(s, "Кривошип в сборе", "Thin Hex Nut M4", "Гайка M4 низкая", "ISO 4035 M4", [(c, 0, TOP + 0.1)], [0, 0, 1], family="hex_nut_thin", size="M4")


def shank(s, side):
    """Foot at -Y when the leg is straight; the lever trails and stands square to the thigh at mid stroke."""
    n, tag, num = (("левая", "Л", "RD-06"), ("правая", "П", "RD-07"))[side < 0]
    asm, name = f"Голень {n} в сборе", f"Голень {n}"
    a = -d.KNEE_MID
    x, y = side * d.CRANK * cos(a), d.CRANK * sin(a)
    group(s, asm, num, f"Голень {n} в сборе")
    s.part(name, f"{num}.01", f"Голень {n}, PETG", parent=asm)
    s.sketch(f"{name}: колено", circle(0, 0, "22 mm"))
    s.extrude(f"{name}: колено", f"{name}: проушина колена", "5 mm", "new", body_name=name)
    ux, uy = x / d.CRANK, y / d.CRANK
    q = [(-8 * -uy, -8 * ux), (x + 6.5 * uy, y - 6.5 * ux), (x - 6.5 * uy, y + 6.5 * ux), (8 * -uy, 8 * ux)]
    s.sketch(f"{name}: рычаг", circle(x, y, "16 mm"), poly(*q))
    s.extrude(f"{name}: рычаг", f"{name}: рычаг", "5 mm")
    lean, L = atan2(d.ANKLE[0], -d.ANKLE[1]), hypot(*d.ANKLE)   # the beam runs to the ankle, not to the middle of the ball
    c_, s_ = cos(lean), sin(lean)

    def along(u, v):
        return [round(side * (c_ * u - s_ * v), 6), round(s_ * u + c_ * v, 6)]

    s.sketch(f"{name}: балка", circle(*along(0, -L), "16 mm"), poly(*[along(*q) for q in ((-9.5, 0), (9.5, 0), (7, -L), (-7, -L))]))
    s.extrude(f"{name}: балка", f"{name}: балка", "5 mm")
    s.sketch(f"{name}: ребро", poly((0, -14), (12, -28), (12, 26 - L), (6, 2 - L), (0, 2 - L)),
             plane={"origin": [0, 0, 0], "x_dir": [0, 0, 1], "y_dir": [*along(0, 1), 0]})
    s.extrude(f"{name}: ребро", f"{name}: ребро жёсткости", "5 mm", direction="symmetric")

    def xy(u, v):
        q = d.from_foot(u, v)
        return [round(side * q[0], 6), round(q[1], 6)]

    foot.blade(s, name, side, xy)
    s.sketch(f"{name}: опора", circle(0, 0, "8 mm"))
    s.extrude(f"{name}: опора", f"{name}: опора на 625", "1 mm", direction="negative")
    s.sketch(f"{name}: платик", circle(x, y, "6 mm"), offset="5 mm")
    s.extrude(f"{name}: платик", f"{name}: платик под 624", "0.5 mm")
    s.hole(f"{name}: ось", [0, 0, 5], "5.1 mm")
    s.hole(f"{name}: палец", [x, y, 5.5], "4.1 mm")
    s.sketch(f"{name}: гайка", hexagon(x, y, 7.2))
    s.extrude(f"{name}: гайка", f"{name}: гнездо гайки M4", "2.4 mm", "cut")
    paint(s, [name], "link", "PETG")
    zn = -TOP + d.THIGH_T - d.KNEE_T                          # inner side of the knee, shank frame
    k = "" if side > 0 else " (П)"                           # component names are unique; the parts list goes by number
    std(s, asm, "BHCS M5x25", f"Винт M5×25{k}", "ISO 7380-1 M5×25", [(0, 0, 5)], [0, 0, 1], family="button_head_cap_screw", size="M5", length=25)
    std(s, asm, "Narrow Washer M5", f"Шайба M5{k}", "ISO 7092 M5", [(0, 0, zn - 1)], [0, 0, 1], family="washer_narrow", size="M5")
    std(s, asm, "Thin Hex Nut M5", f"Гайка M5 низкая{k}", "ISO 4035 M5", [(0, 0, zn - 3.7)], [0, 0, 1], family="hex_nut_thin", size="M5")
    zp = d.ROD_Z + d.ROD_T - TOP
    std(s, asm, "BHCS M4x10", f"Винт M4×10 тяги{k}", "ISO 7380-1 M4×10", [(x, y, zp)], [0, 0, 1], family="button_head_cap_screw", size="M4", length=10)
    std(s, asm, "Thin Hex Nut M4", f"Гайка M4 низкая тяги{k}", "ISO 4035 M4", [(x, y, 0.1)], [0, 0, 1], family="hex_nut_thin", size="M4")


def rod(s):
    group(s, "Тяга в сборе", "RD-08", "Тяга в сборе с 624ZZ")
    s.part("Тяга", "RD-08.01", "Тяга, лист Д16Т 5 мм, ЧПУ", parent="Тяга в сборе")
    s.sketch("Тяга: проушины", circle(0, 0, "19 mm"))
    s.extrude("Тяга: проушины", "Тяга: проушина", "ROD_T", "new", body_name="Тяга")
    s.sketch("Тяга: стержень", circle(0, "-L1", "19 mm"), poly(("-5 mm", 0), ("5 mm", 0), ("5 mm", "-L1"), ("-5 mm", "-L1")))
    s.extrude("Тяга: стержень", "Тяга: стержень", "ROD_T")
    ye = (9.5**2 - 25) ** 0.5
    s("solid.fillet", edges=[[i * 5, -yy, 2.5] for i in (-1, 1) for yy in (ye, L1 - ye)], radius="6 mm", body="Тяга", name="Тяга: галтели R6")
    s.sketch("Тяга: паз", slot((0, -20), (0, -L1 + 20), "4 mm"), offset="ROD_T")
    s.extrude("Тяга: паз", "Тяга: паз облегчения", "ROD_T", "cut", direction="negative")
    s.sketch("Тяга: 624", circle(0, 0, "BRG624_D"), circle(0, "-L1", "BRG624_D"), offset="ROD_T")
    s.extrude("Тяга: 624", "Тяга: Ø13 H7 ×2 под 624", "ROD_T", "cut", direction="negative")
    paint(s, ["Тяга"], "alu", "Д16Т")
    bearing(s, "Тяга в сборе", "Подшипник 624ZZ", "624ZZ", *d.ROD_BRG, [(0, 0, 0), (0, -L1, 0)])


# ------------------------------------------------------------------ assembly
VARIANT = {("hip", 1): ("Привод бедра", "Бедро", "RD-01"), ("hip", -1): ("Привод бедра", "Бедро", "RD-01"),
           ("knee", 1): ("Привод колена левый", "Колено левое", "RD-01-01"), ("knee", -1): ("Привод колена правый", "Колено правое", "RD-01-02")}


def drives():
    """Occurrence names of the hip and the knee actuator of every leg, in the order they are inserted."""
    n, out = {}, {}
    for leg in p.LEGS:
        for key in ("hip", "knee"):
            name = VARIANT[key, leg_frames(leg)["side"]][0]
            n[name] = n.get(name, 0) + 1
            out[leg, key] = f"{name}:{n[name]}"
    return out


def start():
    s = Script()
    s.params(PARAMS)
    for name, rho in (("PETG", 1.27), ("TPU", 1.21), ("Сталь", 7.85), ("Д16Т", 2.78), ("FR4", 1.85), ("Латунь", 8.5), ("Подшипник (экв.)", 5.60)):
        s("material.create", name=name, density_g_cm3=rho)
    return s


def foot_pair():
    """Two feet for a picture, V upwards: in the air and pressed to the stop. Cut by x = 0."""
    s = start()
    shank(s, 1)
    foot.build(s, group, std, with_spring=False)
    for i in (0, 1):
        foot.spring(s, f"Пружина {i}", "root", d.TRAVEL * i)
    s("component.activate", component="root")
    s("occurrence.ground", occurrence="Голень левая в сборе:1", grounded=False)
    for i in (0, 1):
        m = mul(pos(0, -40 * i, 0), rot("x", pi / 2))
        up = mul(m, pos(0, d.TRAVEL * i, 0))
        for name, to in (("Голень левая в сборе", mul(m, rot("z", -d.TILT), pos(0, L2, 0))), (foot.CAP, up), (foot.EYE, m), (f"Пружина {i}", up)):
            if i and name[-1] != "1":
                s("occurrence.copy", component=name, parent="root")
            s("occurrence.move", occurrence=f"{name}:{1 if name[-1] in '01' else i + 1}", to_matrix=flat(to))
    return s


def build(actuator):
    s = start()
    frame(s)
    thigh(s)
    crank(s)
    for side in (1, -1):
        shank(s, side)
    rod(s)
    foot.build(s, group, std)
    deck_parts.build(s, group, std, spread)
    kit_parts.build(s, group, std)
    s("component.activate", component="root")
    s("occurrence.move", occurrence="Рама:1", to_matrix=flat(PLATE), move_grounded=True)
    seen = {}
    f = {leg: leg_frames(leg) for leg in p.LEGS}
    for part, key in (("Бедро в сборе", "thigh"), ("Кривошип в сборе", "crank"), ("Тяга в сборе", "rod"), (foot.CAP, "foot"), (foot.EYE, "foot")):
        for i, leg in enumerate(p.LEGS):
            if i:
                s("occurrence.copy", component=part, parent="root")
            s("occurrence.move", occurrence=f"{part}:{i + 1}", to_matrix=flat(f[leg][key]))
    for side, name in ((1, "Голень левая в сборе"), (-1, "Голень правая в сборе")):
        for i, leg in enumerate(q for q in p.LEGS if f[q]["side"] == side):
            if i:
                s("occurrence.copy", component=name, parent="root")
            s("occurrence.move", occurrence=f"{name}:{i + 1}", to_matrix=flat(f[leg]["shank"]))
    seen = set()
    for leg in p.LEGS:
        for key in ("hip", "knee"):
            name, row, number = VARIANT[key, f[leg]["side"]]
            s("component.insert_design", path=str(actuator), parent="root", structure=True, configuration=row, matrix=flat(f[leg][key]),
              **({"reuse": True} if name in seen else {"name": name}))
            if name not in seen:
                s.meta(name, number, name)
            seen.add(name)
    return s


# ------------------------------------------------------------------ joints, second pass: needs the ids of the first
def deg(a):
    return round(degrees(a), 9)


def drive_angles(leg, hip, knee):
    """Rotor angles (deg) of the hip and the knee actuator. The crank stands 90 deg off the actuator's own axis, on the
    right it is mirrored; with three screws that is a carrier turned by 30 deg one way or the other."""
    side = 1 if p.LEG_XY[p.LEGS.index(leg)][1] > 0 else -1
    a = side * (knee - d.KNEE_MID)
    return p.RATIO * deg(side * hip), p.RATIO * (deg(a) + 30 * side)


def joints(components):
    s = Script()
    occ = {o["name"]: o["id"] for c in components for o in c["occurrences"]}
    inner = {(o["parent"], o["name"].split(":")[0]): o["id"] for c in components for o in c["occurrences"]}
    up = {c["name"]: c["id"] for c in components}

    def inside(drive, name):
        """Path of a part that an actuator has once: the variants share part names, and the numbers after them run on."""
        return [occ[drive], inner[up[drive.split(":")[0]], name]]

    for name in sorted({v[0] for v in VARIANT.values()}):
        s("component.link_mode", component=name, flexible=True)

    def side_of(path, m, z=0.0):
        """The same world frame for both sides of a joint, so nothing moves when it is made."""
        return {"occurrence": path[-1], "path": path, "point": at(m, 0, 0, z), "z": at(m, 0, 0, 1, 0), "x": at(m, 1, 0, 0, 0)}

    def join(kind, name, a, b, m, z=0.0, **kw):
        s("joint.create", type=kind, name=name, a=side_of(a, m, z), b=side_of(b, m, z), flip=True, quiet=True, **kw)

    count = {"L": 0, "R": 0}
    for i, leg in enumerate(p.LEGS):
        f = leg_frames(leg)
        hip, knee = (drives()[leg, key] for key in ("hip", "knee"))
        lr = "L" if f["side"] > 0 else "R"
        count[lr] += 1
        th, cr, ro = (occ[f"{q}:{i + 1}"] for q in ("Бедро в сборе", "Кривошип в сборе", "Тяга в сборе"))
        sh = occ[f"Голень {'левая' if lr == 'L' else 'правая'} в сборе:{count[lr]}"]
        rotor = rotors(leg)
        q_hip, q_knee = drive_angles(leg, HIP, KNEE)
        join("rigid", f"{leg} привод бедра на раме", [occ["Рама:1"]], inside(hip, "Крышка"), f["hip"])
        s("joint.drive", joint=rotor[0], value=q_hip, quiet=True)
        join("rigid", f"{leg} привод колена на выходе бедра", inside(hip, "Водило"), inside(knee, "Крышка"), f["knee"])
        s("joint.drive", joint=rotor[1], value=q_knee, quiet=True)
        join("rigid", f"{leg} бедро", inside(knee, "Крышка"), [th], f["thigh"])
        join("rigid", f"{leg} кривошип", inside(knee, "Водило"), [cr], f["thigh"])
        join("revolute", f"{leg} колено", [th], [sh], f["shank"])
        join("revolute", f"{leg} палец кривошипа", [cr], [ro], f["rod"])
        join("revolute", f"{leg} палец голени", [ro], [sh], mul(f["rod"], pos(0, -L1, 0)))
        cap, eye = (occ[f"{q}:{i + 1}"] for q in (foot.CAP, foot.EYE))
        up_v = mul(f["foot"], rot("x", -pi / 2))              # z along the guide, upwards
        join("rigid", f"{leg} датчик стопы", [sh], [eye], up_v)
        join("slider", f"{leg} стопа", [sh], [cap], up_v, limits=[[0, d.TRAVEL]])
        cable(s, leg, f, inside(hip, "Корпус мотора"), inside(knee, "Крышка"))
    join("rigid", "Площадка на раме", [occ["Рама:1"]], [occ[f"{deck_parts.DECK}:1"]], pos(0, 0, d.DECK_Z))
    join("rigid", "Голова на раме", [occ["Рама:1"]], [occ[f"{kit_parts.HEAD}:1"]], pos(d.LIDAR_X, 0, d.SPINE_TOP))
    join("rigid", "Кофры на площадке", [occ[f"{deck_parts.DECK}:1"]], [occ[f"{kit_parts.POUCHES}:1"]], pos(0, 0, d.DECK_TOP))
    studies(s)
    s("explode.create", name="Разнесённая нога", moves=[
        {"occurrence": occ[f"{n}:1"], "translate": at(leg_frames("FL")["thigh"], 0, 0, dz, 0)}
        for n, dz in (("Бедро в сборе", 60), ("Кривошип в сборе", 110), ("Голень левая в сборе", 150), (foot.EYE, 150), (foot.CAP, 150), ("Тяга в сборе", 190))])
    return s


def ik(x, z):
    """leg_ik of firmware/brain/core/gait.c for equal links, mm."""
    k = -acos(max(-1.0, min(1.0, (x * x + z * z - L1 * L1 - L2 * L2) / (2 * L1 * L2))))
    return atan2(-x, -z) - atan2(L2 * sin(k), L1 + L2 * cos(k)), k


def rotors(leg):
    """The joints of the first linked actuator keep their own names, the others carry the name of the occurrence."""
    names = [f"{drives()[leg, key]}: Ротор" for key in ("hip", "knee")]
    return ["Ротор" if n == "Привод бедра:1: Ротор" else n for n in names]


STRIDE, LIFT, STEPS = 0.5 * 0.11 * 1000, 40.0, 44             # 0.5 m/s, T_CYCLE and SWING_H of gait.c
STUDIES = ("Рысь 0,5 м/с", "Ход колена", "Ход бедра", "Ход стопы")


def cable(s, leg, f, saddle, tab):
    """Cable from the board of the hip actuator to the board of the knee one: tied to the saddle and to the tab, free in between."""
    r, h = d.CABLE_START
    a = d.SADDLE_TILT
    z = d.FLOOR + d.CABLE_D / 2 + 0.1
    q = [(saddle, f["hip"], (36.0, 0, 13.0), (0, 0, 1)), (saddle, f["hip"], (r, 0, h), (sin(a), 0, cos(a))),
         (tab, f["knee"], (39.5, 0, z), (-1, 0, 0))]
    s("route.create", name=f"Кабель {leg}", od=d.CABLE_D, lengths=[20.1, d.CABLE_L],
      anchors=[{"occurrence": path, "point": at(m, *xyz), "direction": at(m, *v, 0)} for path, m, xyz, v in q])
    s("route.accept", route=f"Кабель {leg}")
    s("route.body", route=f"Кабель {leg}", name=f"Кабель {leg}: жгут", body_name=f"Жгут {leg}")
    paint(s, [f"Жгут {leg}"], "foot", "Жгут (экв.)")


def studies(s):
    """The robot hangs in the air: the frame is fixed, the legs run the real joint angles through the gearboxes."""
    keys = []
    for leg in p.LEGS:
        pts = []
        for k in range(STEPS + 1):
            ph = (k / STEPS + (0 if leg in ("FL", "RR") else 0.5)) % 1.0
            u = 2 * ph if ph < 0.5 else 2 * ph - 1
            x, z = (STRIDE * ((1 - cos(pi * u)) / 2 - 0.5), LIFT * sin(pi * u)) if ph < 0.5 else (STRIDE * (0.5 - u), 0.0)
            pts.append(drive_angles(leg, *ik(x, z - (p.STAND_H - p.FOOT_R) * 1000)))
        keys += [{"joint": j, "points": [[k, round(q[n], 4)] for k, q in enumerate(pts)]} for n, j in enumerate(rotors(leg))]
    s("motion.study", name=STUDIES[0], steps=STEPS, keys=keys)
    for name, a, b in ((STUDIES[1], (HIP, p.KNEE_RANGE[1]), (HIP, p.KNEE_RANGE[0])), (STUDIES[2], (p.HIP_RANGE[0], KNEE), (p.HIP_RANGE[1], KNEE))):
        ends = [drive_angles("FL", *a), drive_angles("FL", *b)]
        s("motion.study", name=name, steps=24, keys=[{"joint": j, "points": [[0, ends[0][n]], [24, ends[1][n]]]} for n, j in enumerate(rotors("FL"))])
    s("motion.study", name=STUDIES[3], steps=24, keys=[{"joint": "FL стопа", "points": [[0, 0], [12, d.TRAVEL], [24, 0]]}])


if __name__ == "__main__":
    from sc import run
    src, out = sys.argv[1:3]
    for q in run(build(src), save=out):
        if isinstance(q, dict) and (q.get("warning") or q.get("warnings")):
            print(q.get("name"), "->", q.get("warning") or q.get("warnings"))
    comps = run([{"command": "component.list", "params": {"compact": True}}], src=out)[0]["components"]
    for q in run(joints(comps), src=out, save=out):
        if isinstance(q, dict) and (q.get("warnings") or q.get("conflicts") or q.get("held") or q.get("reason")):
            print({k: q[k] for k in ("name", "joint", "warnings", "conflicts", "held", "reason") if q.get(k)})
