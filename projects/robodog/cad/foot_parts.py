"""Foot of the robodog: spring cap with a slotted photo sensor. Every part is in the foot frame of mech/dims.py: origin in the middle
of the ball, V = Y up along the guide, U = X across, the sensor at +Z. Shown with no load: the cap is down by its whole travel."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from actuator import insert, paint  # noqa: E402
from dims import p  # noqa: E402
from sc import poly, slot  # noqa: E402

CAP, EYE = "Стопа в сборе", "Датчик стопы в сборе"            # moves with the ground; stays on the shank
SEAT = d.ROOM[3] - 2.4                                        # head of the clamp screw


def box(s, name, w, v0, v1, z0, z1, op="cut", u=0.0):
    s("solid.box", length=round(w, 6), width=round(v1 - v0, 6), height=round(z1 - z0, 6), corner=[round(u - w / 2, 6), v0, z0], operation=op, name=name,
      **({"body_name": s.body} if op == "new" else {"targets": [s.body]}))


def rod_v(s, name, r, v0, v1, op="cut"):
    s("solid.cylinder", diameter=round(2 * r, 6), height=round(v1 - v0, 6), base=[0, v0, d.BALL_Z], axis=[0, 1, 0], operation=op, name=name)


def rod_z(s, name, dia, v, z0, z1, op="cut", u=0.0):
    s("solid.cylinder", diameter=dia, height=round(z1 - z0, 6), base=[u, v, z0], axis=[0, 0, 1], operation=op, name=name)


def ball(s, name, dia, op):
    s("solid.sphere", diameter=dia, center=[0, 0, d.BALL_Z], operation=op, name=name, **({"body_name": s.body} if op == "new" else {"targets": [s.body]}))


def sole(s):
    s.part("Подошва", "RD-10.02", "Подошва стопы, TPU 95A", parent=CAP)
    s.body = "Подошва"
    ball(s, "Подошва: шар", "2*FOOT_R", "new")
    rod_v(s, "Подошва: борт", p.FOOT_R * 1000, 0, d.SOLE_TOP, "join")
    box(s, "Подошва: срез", 40, d.SOLE_TOP, 20, -20, 25)
    rod_v(s, "Подошва: гнездо под колпачок", d.CAP_R, 0, 20)
    ball(s, "Подошва: гнездо", 2 * d.CAP_R, "cut")
    rod_v(s, "Подошва: канавка", d.BEAD_R, *d.BEAD_V)
    paint(s, ["Подошва"], "foot", "TPU")


def cap(s):
    n = "Колпачок"
    s.part(n, "RD-10.01", "Колпачок стопы со шторкой, PETG чёрный", parent=CAP)
    s.body = n
    ball(s, f"{n}: шар", 2 * d.CAP_R, "new")
    rod_v(s, f"{n}: стакан", d.CAP_R, 0, d.CAP_TOP, "join")
    rod_v(s, f"{n}: валик", d.BEAD_R, *d.BEAD_V, "join")
    rod_v(s, f"{n}: воротник", d.COLLAR_R, d.SOLE_TOP + 0.2, d.CAP_TOP, "join")
    box(s, f"{n}: направляющая", d.BLADE_W + 2 * d.GUIDE, -d.TRAVEL, 30, -d.GUIDE, d.BLADE_T + d.GUIDE)
    rod_v(s, f"{n}: гнездо пружины", d.SPRING_HOLE / 2, d.SPRING_V, 0)
    w, h, w1, h1 = d.ROOM
    box(s, f"{n}: окно платы", w, d.PCB_V0 - d.ADJUST - d.TRAVEL - 0.3, 30, 0, h)
    box(s, f"{n}: окно датчика", w1, d.SENSOR_V - d.SENSOR[1] / 2 - d.ADJUST - d.TRAVEL - 0.3, 30, 0, h1)
    v0, v1 = d.SHUTTER_V - d.SHUTTER_L / 2, d.SHUTTER_V + d.SHUTTER_L / 2
    edge = [(v, d.LIGHT_Z + d.SHUTTER_SLOPE * (v - d.SHUTTER_V)) for v in (v0, v1)]
    s.sketch(f"{n}: шторка", poly(*edge, (v1, h1 + 0.5), (v0, h1 + 0.5)), plane={"origin": [-d.SHUTTER_T / 2, 0, 0], "x_dir": [0, 1, 0], "y_dir": [0, 0, 1]})
    s.extrude(f"{n}: шторка", f"{n}: шторка", f"{d.SHUTTER_T} mm")
    rod_z(s, f"{n}: под винт M2", 1.7, d.KEEPER_V, -9, 0)
    rod_z(s, f"{n}: цековка", 4.2, d.KEEPER_V, d.KEEPER_Z - 10, d.KEEPER_Z)
    paint(s, [n], "shell", "PETG")


def clamp(s):
    n = "Прижим"
    s.part(n, "RD-11.01", "Прижим платы и проводов, PETG чёрный", parent=EYE)
    s.body, top = n, d.BLADE_T + d.FOOT_PCB[2]
    box(s, f"{n}: основание", d.ROOM[0] - 0.8, *d.CLAMP_V, top, d.ROOM[1] - 0.3, "new")
    box(s, f"{n}: верх", d.ROOM[2] - 0.6, *d.CLAMP_V, top, d.ROOM[3] - 0.4, "join")
    for i, u in enumerate(d.CLAMP_WIRES):
        box(s, f"{n}: канавка {i + 1}", 0.9, 10, 18, top, top + 0.7, u=u)
    rod_z(s, f"{n}: отверстие", 2.3, d.CLAMP_SCREW_V, top, 15)
    rod_z(s, f"{n}: цековка", 4.2, d.CLAMP_SCREW_V, SEAT, 15)
    paint(s, [n], "link", "PETG")


def spring(s, name="Пружина стопы", parent=CAP, pressed=0.0):
    t, out, free, turns = d.SPRING
    s.part(name, "RD-10.03", f"Пружина сжатия {t:g}×{out:g}×{free:g}, {turns:g} рабочих витка", parent=parent)
    s("solid.coil", diameter=out - t, height=round(-d.SPRING_V - pressed - t - 0.02, 6), revolutions=turns + 2, section_size=t, section_position="center",
      base=[0, d.SPRING_V + t / 2 + 0.01, d.BALL_Z], axis="Y", operation="new", body_name=name, name=f"{name}: витки")
    paint(s, [name], "steel", "Сталь")


def bought(s, std):
    w, l, h = d.FOOT_PCB
    n = "Плата датчика"
    s.part(n, "robodog-foot", "Плата robodog-foot", purchased=True, parent=EYE)
    s.body = n
    box(s, f"{n}: плата", w, d.PCB_V0, d.PCB_V0 + l, d.BLADE_T, d.BLADE_T + h, "new")
    box(s, f"{n}: паз", d.PCB_SLOT[0], d.PCB_SLOT[1], 30, 0, 9)
    paint(s, [n], "pcb", "FR4")
    n = "Оптодатчик"
    a, b, hs, gap, deep = d.SENSOR
    z = d.BLADE_T + h
    s.part(n, "TCPT1300X01", "Щелевой оптодатчик TCPT1300X01, Vishay", purchased=True, parent=EYE)
    s.body = n
    box(s, f"{n}: корпус", a, d.SENSOR_V - b / 2, d.SENSOR_V + b / 2, z, z + hs, "new")
    box(s, f"{n}: щель", gap, 0, 9, z + hs - deep, z + 9)
    paint(s, [n], "foot", "FR4")
    insert(s, "Втулка M2", "M2×4×3,2", "Втулка вплавляемая M2×4", 2.0, 3.2, 4.0, EYE)
    s("component.activate", component="root")
    s("occurrence.move", occurrence="Втулка M2:1", translate=[0, d.CLAMP_SCREW_V, d.BLADE_T - 4], space="world")
    m2 = {"family": "socket_head_cap_screw", "size": "M2", "length": 6}
    std(s, CAP, "SHCS M2x6", "Винт M2×6 ограничителя", "ISO 4762 M2×6", [(0, d.KEEPER_V, d.KEEPER_Z)], [0, 0, -1], **m2)
    std(s, EYE, "SHCS M2x6", "Винт M2×6 прижима", "ISO 4762 M2×6", [(0, d.CLAMP_SCREW_V, SEAT)], [0, 0, 1], **m2)


def build(s, group, std, with_spring=True):
    group(s, CAP, "RD-10", "Стопа подпружиненная в сборе")
    group(s, EYE, "RD-11", "Датчик стопы в сборе")
    sole(s)
    cap(s)
    clamp(s)
    bought(s, std)
    if with_spring:
        spring(s)


def blade(s, name, side, xy):
    """Lower end of a shank: cuts the beam off, adds the blade with the seat of the insert and the slot of the keeper. xy: foot frame -> shank."""
    def area(w, v0, v1):
        return poly(*[xy(u, v) for u, v in ((-w / 2, v0), (w / 2, v0), (w / 2, v1), (-w / 2, v1))[::side]])
    s.sketch(f"{name}: срез", area(60, d.ROOT - 30, d.ROOT), offset="-1 mm")
    s.extrude(f"{name}: срез", f"{name}: срез под лопатку", "30 mm", "cut")
    s.sketch(f"{name}: лопатка", area(d.BLADE_W, 0, d.ROOT + 2))
    s.extrude(f"{name}: лопатка", f"{name}: лопатка стопы", f"{d.BLADE_T} mm")
    w, h = d.KEEPER_SLOT
    s.sketch(f"{name}: паз ограничителя", slot(xy(0, d.KEEPER_V - 0.05 - w / 2), xy(0, d.KEEPER_V + d.TRAVEL + 0.3 + w / 2), w))
    s.extrude(f"{name}: паз ограничителя", f"{name}: паз ограничителя", f"{h} mm", "cut")
    s("solid.cylinder", diameter=3.2, height=4, base=[*xy(0, d.CLAMP_SCREW_V), d.BLADE_T - 4], axis=[0, 0, 1], operation="cut", name=f"{name}: под втулку M2")
