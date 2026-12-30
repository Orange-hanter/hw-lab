"""Actuator RD-01 as a SolidCraft assembly: every part a component with its own sketches and features in local
coordinates (its lower face at z = 0), placed by parameters; joints and gear links from the motor to the output."""
from math import acos, atan2, cos, degrees, hypot, pi, radians, sin, sqrt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from dims import p  # noqa: E402
from sc import Script, circle, poly, rect, slot, turned  # noqa: E402

FACE, NP = p.FACE_MM, p.N_PLANETS
H_RING = d.Z_TOP - d.Z_RING
H_CAR = p.ACT_L * 1000 - d.Z_CARRIER

PARAMS = {
    "OD": (d.OD, "housing diameter"), "BOSS": (d.BOSS, "bolt boss diameter"), "BOLT_R": (d.BOLT_R, "housing bolts, radius"),
    "FLOOR": (d.FLOOR, "cover floor"), "WALL": (2.5, "cover wall"), "Z_CAN": (d.Z_CAN, "cover height"),
    "CAN_T": (d.Z_MOTOR - d.Z_CAN, "can floor"), "MOTOR_D": (d.MOTOR_D, "MOTOR: measure"), "MOTOR_H": (d.MOTOR_H, "MOTOR: measure"),
    "SHAFT_D": (d.SHAFT_D, "MOTOR: measure"), "ROTOR_PCD": (d.ROTOR_HOLES, "MOTOR: measure, 4 x M3 on the bell"),
    "HUB_D": (d.HUB_D, "hub"), "HUB_T": (d.HUB_T, "hub thickness"), "KEY_L": (d.KEY_L, "cross key, tip to tip"),
    "KEY_W": (d.KEY_W, "cross key width"), "KEY_H": (d.KEY_H, "cross key depth"),
    "FACE": (FACE, "tooth width"), "CD": (d.CD, "sun to planet"),
    "BRG_D": (d.BRG[0], "6809 bore"), "BRG_OD": (d.BRG[1], "6809 outside"), "BRG_B": (d.BRG[2], "6809 width"),
    "FIT": (d.FIT, "radial clearance of printed seats"), "HEAD_D": (d.HEAD_D, "sunk M3 head"), "HEAD_H": (d.HEAD_H, "sunk M3 head"),
    "INS_D": (d.INS_D, "hole for an M3 insert"), "INS_H": (d.INS_H, "hole for an M3 insert"),
    "FLOOR_R": (d.FLOOR_R, "floor screws and board posts, radius"), "OUT_R": (d.OUT_R, "3 x M4 on the output, radius"),
    "PIN_D": (d.PIN_D, "planet pin"), "PCB_Z": (d.PCB_Z, "board underside"),
    "Z_MOTOR": ("Z_CAN + CAN_T", ""), "Z_HUB": ("Z_MOTOR + MOTOR_H", ""), "Z_SUN": ("Z_HUB + HUB_T", ""),
    "Z_RING": ("Z_SUN + 0.5 mm", ""), "Z_GEAR": ("Z_RING + 0.5 mm", ""), "Z_CARRIER": ("Z_GEAR + FACE + 0.3 mm", ""),
    "Z_BRG": ("Z_CARRIER + 1 mm", ""), "ACT_L": (p.ACT_L * 1000, "actuator length"), "H_RING": ("ACT_L - 0.5 mm - Z_RING", "ring height"),
    "H_CAR": ("ACT_L - Z_CARRIER", "carrier height"), "GEAR_H": ("Z_CARRIER - Z_RING", "teeth of the ring"),
}
COLOR = {"shell": "#59636e", "ring": "#4d7f9f", "gear": "#e0b84a", "sun": "#c9503f", "output": "#e06c22", "steel": "#d3d7db",
         "alu": "#cfd4d8", "motor": "#8a9199", "copper": "#b87333", "pcb": "#1f6b46", "chip": "#33373c", "pom": "#f2f2ee"}


def pol(r, a):
    """Point on a circle as expressions of a radius parameter, so that it follows the parameter."""
    return [f"{r} * cos({a} deg)", f"{r} * sin({a} deg)"]


def xy(r, a, z=None):
    q = [r * cos(radians(a)), r * sin(radians(a))]
    return q if z is None else [*q, z]


def boss_edges(z, big=d.OD / 2):
    """Vertical edges where a bolt boss meets the round housing."""
    r = d.BOSS / 2
    a = degrees(acos((big**2 + d.BOLT_R**2 - r**2) / (2 * big * d.BOLT_R)))
    return [xy(big, 45 + 90 * i + s * a, z) for i in range(4) for s in (-1, 1)]


def bosses():
    return [circle(*pol("BOLT_R", 45 + 90 * i), "BOSS") for i in range(4)]


def paint(s, bodies, key, material):
    metal = key in ("steel", "alu", "motor", "copper")
    s("appearance.assign", bodies=bodies, color=COLOR[key], opacity=1,
      pbr={"metallic": 0.85 if metal else 0.0, "roughness": 0.35 if metal else 0.6, "dielectric_ior": 1.5})
    s("material.assign", bodies=bodies, material=material)


# ------------------------------------------------------------------ printed housing
def cover(s):
    s.part("Крышка", "RD-01.01", "Крышка с отсеком платы, PETG")
    s.sketch("Крышка: контур", circle(0, 0, "OD"), *bosses())
    s.extrude("Крышка: контур", "Крышка: корпус", "Z_CAN", "new", body_name="Крышка")
    s("solid.fillet", edges=boss_edges(d.Z_CAN / 2), radius="2 mm", body="Крышка", name="Крышка: галтели бобышек")
    s("solid.chamfer", edges=[xy(d.OD / 2, 0, 0)], distance="0.6 mm", body="Крышка", name="Крышка: фаска от «слоновьей ноги»")
    s.sketch("Крышка: язык", rect(34, -d.TAB_W / 2, d.TAB_R, d.TAB_W / 2))
    s.extrude("Крышка: язык", "Крышка: язык под жгут", "FLOOR")
    for side, tag in ((1, "левый"), (-1, "правый")):
        s.sketch(f"Крышка: упор {tag}", *[poly(*q) for q in d.hip_lugs(side)])
        s.extrude(f"Крышка: упор {tag}", f"Крышка: упоры бедра, {tag} привод", "Z_CAN")
    s.sketch("Крышка: отсек", circle(0, 0, "OD - 2*WALL"), *bosses(), offset="FLOOR")
    s.extrude("Крышка: отсек", "Крышка: отсек платы", "Z_CAN - FLOOR", "cut", profiles=[{"point": [0, 0]}])
    s.sketch("Крышка: стойки", *[circle(*pol("FLOOR_R", d.PCB_A + 90 * i), "6 mm") for i in range(4)], offset="FLOOR")
    s.extrude("Крышка: стойки", "Крышка: стойки платы", "PCB_Z - FLOOR")
    s("solid.hole", position=[*pol("BOLT_R", 45), "Z_CAN"], diameter="INS_D", depth="INS_H", name="Крышка: под втулку M3")
    s.polar(["Крышка: под втулку M3"], "Крышка: втулки M3 ×4", 4)
    s("solid.hole", position=[*pol("OUT_R", 0), "FLOOR"], diameter="4.4 mm", name="Крышка: под M4")
    s.polar(["Крышка: под M4"], "Крышка: M4 ×3 к выходу", 3)
    s("solid.hole", position=[*pol("FLOOR_R", d.FLOOR_A), "FLOOR"], diameter="3.4 mm", name="Крышка: под M3")
    s.polar(["Крышка: под M3"], "Крышка: M3 ×4 к раме", 4)
    s("solid.hole", position=[*pol("FLOOR_R", d.PCB_A), "PCB_Z"], diameter="1.7 mm", depth="4 mm", name="Крышка: под M2")
    s.polar(["Крышка: под M2"], "Крышка: M2 ×4 платы", 4)
    s("solid.hole", position=[*pol("FLOOR_R", 0), "FLOOR"], diameter="12 mm", name="Крышка: окно")
    s.polar(["Крышка: окно"], "Крышка: окна ×8", 8)
    s.sketch("Крышка: вырез", rect(-8, d.FLOOR, 8, 20), plane="YZ", offset="OD/2 - 10 mm")
    s.extrude("Крышка: вырез", "Крышка: вывод проводов", "20 mm", "cut")
    s.sketch("Крышка: стяжка", *[rect(37.9, y - 0.9, 41.1, y + 0.9) for y in (-5.2, 5.2)])
    s.extrude("Крышка: стяжка", "Крышка: щели стяжки", "FLOOR", "cut")
    s.sketch("Крышка: паз стяжки", rect(37.9, -5.5, 41.1, 5.5))
    s.extrude("Крышка: паз стяжки", "Крышка: паз под стяжку снизу", "1.2 mm", "cut")
    paint(s, ["Крышка"], "shell", "PETG")


def can(s):
    diag = {"origin": [0, 0, 0], "x_dir": [cos(pi / 4), sin(pi / 4), 0], "y_dir": [-sin(pi / 4), cos(pi / 4), 0]}
    h = d.Z_RING - d.Z_CAN
    s.part("Корпус мотора", "RD-01.02", "Корпус мотора, PETG")
    s.sketch("Корпус: дно", circle(0, 0, "MOTOR_D - 4 mm"))
    s.extrude("Корпус: дно", "Корпус: дно мотора", "CAN_T", "new", body_name="Корпус мотора")
    s.sketch("Корпус: луч", poly(("10 mm", "-7 mm"), ("BOLT_R", "-7 mm"), ("BOLT_R", "7 mm"), ("10 mm", "7 mm")), plane=diag)
    s.extrude("Корпус: луч", "Корпус: луч к стойке", "CAN_T")
    s.polar(["Корпус: луч к стойке"], "Корпус: лучи ×4", 4)
    s.sketch("Корпус: стойки", *bosses())
    s.extrude("Корпус: стойки", "Корпус: стойки ×4", "Z_RING - Z_CAN")
    s.sketch("Корпус: пояс", circle(0, 0, "OD"), circle(0, 0, "MOTOR_D + 8 mm"), offset="Z_RING - Z_CAN - 2.5 mm")
    s.extrude("Корпус: пояс", "Корпус: верхний пояс", "2.5 mm")
    up = [(x, d.Z_CAN - z) for x, z in d.SADDLE]                # the sketch axis of the XZ plane points down
    s.sketch("Корпус: седло", poly(*up), plane="XZ", offset=f"{-d.SADDLE_W / 2} mm")
    s.extrude("Корпус: седло", "Корпус: седло жгута", f"{d.SADDLE_W} mm")
    a = d.SADDLE_TILT
    x, z = d.on_saddle(-2.6)
    s.sketch("Корпус: стяжка", poly(*[(x + u * sin(a) + v * cos(a), d.Z_CAN - z - u * cos(a) + v * sin(a)) for u, v in ((-1.6, -0.9), (1.6, -0.9), (1.6, 0.9), (-1.6, 0.9))]),
             plane="XZ", offset=f"{-d.SADDLE_W / 2 - 1} mm")
    s.extrude("Корпус: стяжка", "Корпус: канал стяжки", f"{d.SADDLE_W + 2} mm", "cut")
    s.hole("Корпус: окно магнита", [0, 0, "CAN_T"], "12 mm")
    r0, r1 = (v / 2 for v in d.MOTOR_HOLES)
    s.sketch("Корпус: паз", slot((r0 - 1.7, 0), (r1 + 1.7, 0), "3.4 mm"), plane=diag, offset="CAN_T")
    s.extrude("Корпус: паз", "Корпус: паз M3", "CAN_T", "cut", direction="negative")
    s.polar(["Корпус: паз M3"], "Корпус: пазы M3 под Ø19 и Ø25", 4)
    s.sketch("Корпус: фазы", rect(13, -6, 30, 6), offset="CAN_T")
    s.extrude("Корпус: фазы", "Корпус: вывод фаз", "CAN_T", "cut", direction="negative")
    s.hole("Корпус: под M3", [*pol("BOLT_R", 45), "Z_RING - Z_CAN"], "3.4 mm")
    s.polar(["Корпус: под M3"], "Корпус: M3 ×4 насквозь", 4)
    s("solid.fillet", edges=boss_edges(h - 1.2), radius="1.5 mm", body="Корпус мотора", name="Корпус: галтели пояса")
    paint(s, ["Корпус мотора"], "shell", "PETG")


def ring(s):
    s("component.activate", component="root")
    s("gear.insert", name="Венец", module=d.M, teeth=p.Z_RING, pressure_angle=p.PRESSURE_DEG, face_width=d.Z_CARRIER - d.Z_RING,
      internal=True, rim_thickness=d.OD / 2 - (d.M * p.Z_RING / 2 + 1.25 * d.M), backlash=d.BACKLASH)
    s("body.rename", body="Body1", name="Венец")
    s.meta("Венец", "RD-01.03", "Венец z78 с посадкой 6809, PETG")
    s("component.activate", component="Венец")
    s.body = "Венец"
    s.sketch("Венец: верх", circle(0, 0, "OD"), circle(0, 0, "BRG_OD - 5 mm"), offset="GEAR_H")
    s.extrude("Венец: верх", "Венец: гнездо подшипника", "H_RING - GEAR_H")
    s.sketch("Венец: бобышка", circle(0, 0, "OD - 1.2 mm"), circle(*pol("BOLT_R", 45), "BOSS"))
    s.extrude("Венец: бобышка", "Венец: бобышка", "H_RING", profiles=[{"point": xy(38.5, 45)}])
    s.polar(["Венец: бобышка"], "Венец: бобышки ×4", 4, join=True)
    s.sketch("Венец: посадка", circle(0, 0, "BRG_OD + 2*FIT"), offset="Z_BRG - Z_RING")
    s.extrude("Венец: посадка", "Венец: посадка 6809", "H_RING", "cut")
    s.hole("Венец: под M3", [*pol("BOLT_R", 45), "H_RING"], "3.4 mm", type="counterbore", cb_diameter="HEAD_D", cb_depth="HEAD_H")
    s.polar(["Венец: под M3"], "Венец: M3 ×4 с потайкой головки", 4)
    s("solid.fillet", edges=boss_edges(H_RING / 2), radius="1.5 mm", body="Венец", name="Венец: галтели бобышек")
    s("solid.chamfer", edges=[xy(d.BRG[1] / 2 + d.FIT, 0, H_RING)], distance="0.6 mm", body="Венец", name="Венец: заход подшипника")
    r0, r1 = d.FIN_R
    s.sketch("Венец: упор", rect(-r1, -d.FIN_W / 2, -34, d.FIN_W / 2))
    s.extrude("Венец: упор", "Венец: стойка упора бедра", "H_RING")
    s.sketch("Венец: палец", rect(-r1, -d.FIN_W / 2, -r0, d.FIN_W / 2), offset="H_RING")
    s.extrude("Венец: палец", "Венец: палец упора бедра", f"{d.FIN_H} mm")
    s("solid.fillet", edges=[[-r0, 0, H_RING]], radius="1.4 mm", body="Венец", name="Венец: галтель пальца")
    paint(s, ["Венец"], "ring", "PETG")


# ------------------------------------------------------------------ gear train
def cross(w, tip):
    """Outline of the cross key with round tips, as two slots."""
    return [slot((-tip, 0), (tip, 0), w), slot((0, -tip), (0, tip), w)]


def hub(s):
    s.part("Ступица", "RD-01.04", "Ступица солнца, Д16Т 3 мм")
    s.sketch("Ступица: контур", circle(0, 0, "HUB_D"))
    s.extrude("Ступица: контур", "Ступица: диск", "HUB_T", "new", body_name="Ступица")
    s.sketch("Ступица: крест", *cross("KEY_W + 0.1 mm", d.KEY_L / 2 + 0.05), circle(0, 0, "SHAFT_D + 0.1 mm"), offset="HUB_T")
    s.extrude("Ступица: крест", "Ступица: крестовый паз", "HUB_T", "cut", direction="negative")
    s.hole("Ступица: под M3", [*pol("ROTOR_PCD/2", 45), "HUB_T"], "3.2 mm", type="counterbore", cb_diameter="6 mm", cb_depth="1.7 mm")
    s.polar(["Ступица: под M3"], "Ступица: M3 ×4 к ротору", 4)
    s("solid.chamfer", edges=[[d.HUB_D / 2, 0, d.HUB_T]], distance="0.4 mm", body="Ступица", name="Ступица: фаска")
    paint(s, ["Ступица"], "alu", "Д16Т")


def sun(s):
    s("component.activate", component="root")
    s("gear.insert", name="Солнце", module=d.M, teeth=p.Z_SUN, pressure_angle=p.PRESSURE_DEG,
      face_width=d.Z_GEAR + FACE - d.Z_SUN, backlash=d.BACKLASH)
    s("body.rename", body="Body2", name="Солнце")
    s.meta("Солнце", "RD-01.05", "Солнце z12 с крестовым шипом, PETG (запасной вариант — латунь)")
    s("component.activate", component="Солнце")
    s.body = "Солнце"
    s.sketch("Солнце: крест", *cross("KEY_W", d.KEY_L / 2))
    s.extrude("Солнце: крест", "Солнце: крестовый шип", "KEY_H", direction="negative")
    s.hole("Солнце: под вал", [0, 0, d.Z_GEAR + FACE - d.Z_SUN], "SHAFT_D + 0.1 mm")
    paint(s, ["Солнце"], "sun", "PETG")


def planet(s):
    s("component.activate", component="root")
    s("gear.insert", name="Сателлит", module=d.M, teeth=p.Z_PLANET, pressure_angle=p.PRESSURE_DEG, face_width=FACE, backlash=d.BACKLASH)
    s("body.rename", body="Body3", name="Сателлит")
    s.meta("Сателлит", "RD-01.06", "Сателлит z33, PETG")
    s("component.activate", component="Сателлит")
    s.body = "Сателлит"
    s.hole("Сателлит: расточка", [0, 0, "FACE"], "6.5 mm")
    b, h = f"{d.PLANET_BRG[1]} mm + FIT", f"{d.PLANET_BRG[2]} mm"
    for z, name in ((0, "низ"), (f"FACE - {h}", "верх")):
        s("solid.cylinder", diameter=b, height=h, base=[0, 0, z], operation="cut", name=f"Сателлит: втулка, {name}")
    s.sketch("Сателлит: окно", circle(8.6, 0, "4.6 mm"), offset="FACE")
    s.extrude("Сателлит: окно", "Сателлит: окно", "FACE", "cut", direction="negative")
    s.polar(["Сателлит: окно"], "Сателлит: окна ×5", 5)
    paint(s, ["Сателлит"], "gear", "PETG")


def bushing(s):
    bore, out, b = d.PLANET_BRG
    s.part("Втулка сателлита", "RD-01.07", "Втулка 3×8×4, POM")
    s.sketch("Втулка: профиль", turned((bore / 2, 0), (out / 2 - 0.3, 0), (out / 2, 0.3), (out / 2, b), (bore / 2, b)), plane="XZ")
    s.revolve("Втулка: профиль", "Втулка: точёная", body_name="Втулка сателлита")
    paint(s, ["Втулка сателлита"], "pom", "POM")


def carrier(s):
    s.part("Водило", "RD-01.08", "Водило — выход, PETG")
    r = "BRG_D/2 - FIT/2"
    s.sketch("Водило: профиль", turned(("6.25 mm", 0), ("BRG_D/2 + 2 mm", 0), ("BRG_D/2 + 2 mm", "1 mm"), (r, "1 mm"),
                                       (r, "H_CAR - 0.6 mm"), (f"{r} - 0.6 mm", "H_CAR"), ("6.25 mm", "H_CAR")), plane="XZ")
    s.revolve("Водило: профиль", "Водило: диск", body_name="Водило")
    s.sketch("Водило: опоры", *[circle(*pol("CD", 60 + 120 * i), "5 mm") for i in range(3)])
    s.extrude("Водило: опоры", "Водило: опорные шайбы сателлитов", "0.2 mm", direction="negative")
    s.hole("Водило: под ось", [*pol("CD", 60), "-0.2 mm"], "PIN_D", depth=f"{d.PIN_L - FACE - 0.3 + 0.2:.2f} mm")
    s.polar(["Водило: под ось"], "Водило: оси 3×18, 3 шт.", 3)
    s.hole("Водило: под втулку M4", [*pol("OUT_R", 0), "H_CAR"], "5.6 mm", depth="7 mm")
    s.polar(["Водило: под втулку M4"], "Водило: втулки M4 ×3", 3)
    paint(s, ["Водило"], "output", "PETG")


# ------------------------------------------------------------------ bought parts
def motor(s):
    """Generic 5010: envelope and interfaces are right, the inside is only for the picture."""
    H, R = d.MOTOR_H, d.MOTOR_D / 2
    s.part("Мотор 5010: статор", "5010-360KV", "Мотор 5010 360KV, статор с основанием", purchased=True)
    s.sketch("Статор: профиль", turned((3.2, 0), (15.5, 0), (15.5, 3), (6.5, 4.5), (6.5, H - 6), (3.2, H - 6)), plane="XZ")
    s.revolve("Статор: профиль", "Статор: основание", body_name="Основание мотора")
    s.hole("Статор: M3", [*xy(d.MOTOR_HOLES[1] / 2, 45), 0], "2.5 mm", depth="3 mm")
    s.polar(["Статор: M3"], "Статор: M3 ×4", 4)
    s.sketch("Статор: ярмо", circle(0, 0, 13), circle(0, 0, 21), offset="7 mm")
    s.extrude("Статор: ярмо", "Статор: ярмо", "10 mm", "new", body_name="Пакет статора")
    s.sketch("Статор: зубец", poly((10, -1.6), (20, -1.6), (20, -4.2), (21.5, -4.2), (21.5, 4.2), (20, 4.2), (20, 1.6), (10, 1.6)), offset="7 mm")
    s.extrude("Статор: зубец", "Статор: зубец", "10 mm")
    s.polar(["Статор: зубец"], "Статор: зубцы ×12", 12, join=True)
    s.sketch("Статор: катушка", rect(11.8, -2.6, 19.2, 2.6), rect(11.6, -1.6, 19.4, 1.6), offset="5.6 mm")
    s.extrude("Статор: катушка", "Статор: катушка", "12.8 mm", "new", body_name="Катушка", profiles=[{"point": [15, 2.1]}, {"point": [15, -2.1]}])
    s("solid.pattern.circular", bodies=["Катушка", "Катушка (2)"], axis="Z", count=12, name="Статор: обмотка", body_name_template="Обмотка {i}")
    paint(s, ["Основание мотора"], "motor", "Статор 5010 (экв.)")
    paint(s, ["Пакет статора"], "steel", "Статор 5010 (экв.)")
    paint(s, ["Катушка", "Катушка (2)", *[f"Обмотка {i}" for i in range(1, 23)]], "copper", "Статор 5010 (экв.)")
    s.part("Мотор 5010: ротор", "5010-360KV (ротор)", "Ротор мотора 5010, покупается вместе со статором", purchased=True)
    s.sketch("Ротор: профиль", turned((0, 0.3), (2, 0.3), (2, H - 3), (R - 1.6, H - 3), (R - 1.6, 4), (R, 4), (R, H - 1.5), (R - 1.5, H),
                                      (2, H), (2, H + 13.5), (1.6, H + 13.9), (0, H + 13.9)), plane="XZ")
    s.revolve("Ротор: профиль", "Ротор: колокол с валом", body_name="Ротор")
    s.sketch("Ротор: окно", poly((11, -3.5), (21, -5), (21, 5), (11, 3.5)), offset=f"{H} mm")
    s.extrude("Ротор: окно", "Ротор: окно", "3 mm", "cut", direction="negative")
    s.polar(["Ротор: окно"], "Ротор: окна ×8", 8)
    s.hole("Ротор: M3", [*xy(d.ROTOR_HOLES / 2, 45), H], "2.5 mm", depth="3 mm")
    s.polar(["Ротор: M3"], "Ротор: M3 ×4", 4)
    s.sketch("Ротор: магниты", circle(0, 0, 2 * R - 3.2), circle(0, 0, 2 * R - 6), offset="6 mm")
    s.extrude("Ротор: магниты", "Ротор: кольцо магнитов", "13 mm", "new", body_name="Магниты")
    paint(s, ["Ротор"], "motor", "Ротор 5010 (экв.)")
    paint(s, ["Магниты"], "steel", "Ротор 5010 (экв.)")
    s.part("Магнит энкодера", "6x2.5-D", "Магнит диаметральный Ø6×2,5", purchased=True)
    s.sketch("Магнит: контур", circle(0, 0, 6))
    s.extrude("Магнит: контур", "Магнит: диск", "2.5 mm", "new", body_name="Магнит энкодера")
    paint(s, ["Магнит энкодера"], "steel", "NdFeB")


CHIPS = (  # name, angle, radius, length along the radius, width, height: placing is provisional, there is no layout yet
    ("U4 MT6701", 0, 0, 5.0, 4.0, 1.75), ("U1 AT32M412", 285, 19, 9, 9, 1.6), ("U2 DRV8300", 75, 18, 6.4, 6.6, 1.2),
    *[(f"Q{i + 1} AON6354", 105 + 30 * i, 21.5, 5.6, 5.2, 1.0) for i in range(6)],
    ("J1 GH CAN", 8, 27.5, 4.3, 7.0, 4.1), ("J2 GH CAN", -8, 27.5, 4.3, 7.0, 4.1))


def board(s):
    s.part("Плата привода", "RD-02", "Плата robodog-joint в сборе (разводки ещё нет, размещение условное)")
    s.sketch("Плата: контур", circle(0, 0, 64), *[circle(*xy(d.BOLT_R, 45 + 90 * i), d.BOSS + 1.6) for i in range(4)])
    s.extrude("Плата: контур", "Плата: текстолит", "1.6 mm", "new", body_name="Плата", profiles=[{"point": [0, 0]}])
    s.hole("Плата: под M2", [*pol("FLOOR_R", d.PCB_A), "1.6 mm"], "2.2 mm")
    s.polar(["Плата: под M2"], "Плата: M2 ×4", 4)
    paint(s, ["Плата"], "pcb", "FR4")
    for name, a, r, l, w, h in CHIPS:
        c, q = cos(radians(a)), sin(radians(a))
        pl = {"origin": [0, 0, 1.6], "x_dir": [c, q, 0], "y_dir": [-q, c, 0]}
        s.sketch(f"Плата: {name}", rect(r - l / 2, -w / 2, r + l / 2, w / 2), plane=pl)
        s.extrude(f"Плата: {name}", f"Плата: {name}, корпус", h, "new", body_name=name)
    s.sketch("Плата: C5", circle(-28.6, 0, 6.3), offset="1.6 mm")
    s.extrude("Плата: C5", "Плата: C5, корпус", "7.7 mm", "new", body_name="C5 100 мкФ")
    names = [c[0] for c in CHIPS]
    paint(s, names, "chip", "FR4")
    paint(s, ["C5 100 мкФ"], "steel", "FR4")


def insert(s, name, number, desc, size, d_out, h, parent="root"):
    s.part(name, number, desc, purchased=True, parent=parent)
    s.sketch(f"{name}: профиль", turned((size / 2, 0), (d_out / 2 - 0.3, 0), (d_out / 2, 0.5), (d_out / 2, h), (size / 2, h)), plane="XZ")
    s.revolve(f"{name}: профиль", f"{name}: точёная", body_name=name)
    paint(s, [name], "copper", "Латунь")


# ------------------------------------------------------------------ assembly
def place(s, occ, z, xyz=None, turn=None):
    if turn is not None:
        s("occurrence.move", occurrence=occ, axis=[0, 0, 1], angle=f"{turn:.9f} deg")
    x, y = xyz or (0, 0)
    s("occurrence.move", occurrence=occ, translate=[x, y, z], space="world")


def fastener(s, default, name, number, points, direction, material="Сталь", **kw):
    """Standard part from the library at given points, renamed so that the parts list reads as a specification."""
    s("component.activate", component="root")
    s("parts.insert", parent="root", placements=[{"point": q, "direction": direction} for q in points], **kw)
    s("component.rename", component=default, name=name)
    s.meta(name, number, name, material, purchased=True)


def copies(s, name, points, first=1):
    """The first occurrence and its copies go to points (x, y, z)."""
    for i in range(1, len(points)):
        s("occurrence.copy", component=name, parent="root")
    for i, q in enumerate(points):
        s("occurrence.move", occurrence=f"{name}:{i + 1}", translate=q, space="world")


def planet_angle(i):
    return 60 + 360 / NP * i


def assemble(s):
    s("component.activate", component="root")
    place(s, "Корпус мотора:1", "Z_CAN")
    place(s, "Плата привода:1", "PCB_Z")
    place(s, "Мотор 5010: статор:1", "Z_MOTOR")
    place(s, "Мотор 5010: ротор:1", "Z_MOTOR")
    place(s, "Магнит энкодера:1", "Z_MOTOR - 2.2 mm")
    place(s, "Ступица:1", "Z_HUB")
    place(s, "Солнце:1", "Z_SUN")
    place(s, "Венец:1", "Z_RING")
    place(s, "Водило:1", "Z_CARRIER")
    for i in range(1, NP):
        s("occurrence.copy", component="Сателлит", parent="root")
    for i in range(NP):
        a = radians(planet_angle(i))
        phase = degrees(a + pi + pi / p.Z_PLANET + p.Z_SUN / p.Z_PLANET * a)
        place(s, f"Сателлит:{i + 1}", "Z_GEAR", pol("CD", planet_angle(i)), phase)
    copies(s, "Втулка сателлита", [[*pol("CD", planet_angle(i)), z] for i in range(NP) for z in ("Z_GEAR", f"Z_GEAR + FACE - {d.PLANET_BRG[2]} mm")])
    copies(s, "Втулка резьбовая M3", [[*pol("BOLT_R", 45 + 90 * i), "Z_CAN - 5.7 mm"] for i in range(4)])
    copies(s, "Втулка резьбовая M4", [[*pol("OUT_R", 120 * i), "ACT_L - 6 mm"] for i in range(3)])
    up, down = [0, 0, 1], [0, 0, -1]
    screw = "button_head_cap_screw"
    fastener(s, "Bearing 6809", "Подшипник 6809", "6809", [[0, 0, d.Z_BRG]], up, material="Сталь ШХ15", family="bearing", size="6809")
    s("body.rename", body="Body4", name="Подшипник 6809")
    s("material.assign", bodies=["Подшипник 6809"], material="Подшипник (экв.)")
    fastener(s, "Dowel Pin 3x18", "Штифт 3×18", "ISO 8734 3×18", [xy(d.CD, planet_angle(i), d.Z_GEAR + d.PIN_L) for i in range(3)], up,
             family="dowel_pin", size="3", length=18)
    fastener(s, "BHCS M3x4", "Винт M3×4", "ISO 7380-1 M3×4", [xy(d.ROTOR_HOLES / 2, 45 + 90 * i, d.Z_HUB + d.HUB_T - 1.7) for i in range(4)], up,
             family=screw, size="M3", length=4)
    fastener(s, "BHCS M3x5", "Винт M3×5", "ISO 7380-1 M3×5", [xy(d.MOTOR_HOLES[1] / 2, 45 + 90 * i, d.Z_CAN) for i in range(4)], down,
             family=screw, size="M3", length=5)
    fastener(s, "Pan Head M2x5", "Винт M2×5", "ISO 7045 M2×5", [xy(d.FLOOR_R, d.PCB_A + 90 * i, d.PCB_Z + 1.6) for i in range(4)], up,
             family="pan_head_screw", size="M2", length=5)


def nth(name, n):
    return [f"{name}:{i + 1}" for i in range(n)]


def joints(s):
    """Rotor, output and three planets; the planetary set as motion links, so one drive turns everything."""
    s("joint.rigid_group", occurrences=["Крышка:1", "Корпус мотора:1", "Венец:1", "Плата привода:1", "Мотор 5010: статор:1", "Подшипник 6809:1",
                                        *nth("Втулка резьбовая M3", 4), *nth("Винт M3×5", 4), *nth("Винт M2×5", 4)])
    s("joint.rigid_group", occurrences=["Мотор 5010: ротор:1", "Ступица:1", "Солнце:1", "Магнит энкодера:1", *nth("Винт M3×4", 4)])
    s("joint.rigid_group", occurrences=["Водило:1", *nth("Втулка резьбовая M4", 3), *nth("Штифт 3×18", 3)])
    axis = lambda occ, x, y, z: {"occurrence": occ, "point": [x, y, z], "z": [0, 0, 1]}  # noqa: E731
    s("joint.as_built", type="revolute", name="Ротор", a="Крышка:1", b="Мотор 5010: ротор:1", at=axis("Крышка:1", 0, 0, d.Z_HUB))
    s("joint.as_built", type="revolute", name="Выход", a="Крышка:1", b="Водило:1", at=axis("Крышка:1", 0, 0, d.Z_BRG))
    s("joint.motion_link", a="Ротор", b="Выход", ratio=1 / p.RATIO)
    for i in range(NP):
        x, y = xy(d.CD, planet_angle(i))
        s("joint.rigid_group", occurrences=[f"Сателлит:{i + 1}", f"Втулка сателлита:{2 * i + 1}", f"Втулка сателлита:{2 * i + 2}"])
        s("joint.as_built", type="revolute", name=f"Сателлит {i + 1}", a="Водило:1", b=f"Сателлит:{i + 1}", at=axis("Водило:1", x, y, d.Z_GEAR))
        s("joint.motion_link", a="Ротор", b=f"Сателлит {i + 1}", ratio=-(1 - 1 / p.RATIO) * p.Z_SUN / p.Z_PLANET)
    s("motion.study", name="Редуктор", steps=60, keys=[{"joint": "Ротор", "points": [[0, 0], [60, 360 * p.RATIO / NP]]}])


EXPLODE = {"Корпус мотора": 28, "Плата привода": 12, "Мотор 5010: статор": 52, "Магнит энкодера": 44, "Мотор 5010: ротор": 84, "Ступица": 108,
           "Солнце": 122, "Сателлит": 140, "Втулка сателлита": 140, "Венец": 168, "Подшипник 6809": 200, "Штифт 3×18": 196, "Водило": 226,
           "Втулка резьбовая M3": 7, "Втулка резьбовая M4": 246, "Винт M3×4": 118, "Винт M3×5": 20, "Винт M2×5": 20}


def explode(s):
    n = {"Сателлит": 3, "Втулка сателлита": 6, "Втулка резьбовая M3": 4, "Втулка резьбовая M4": 3, "Штифт 3×18": 3, "Винт M3×4": 4, "Винт M3×5": 4, "Винт M2×5": 4}
    s("explode.create", name="Разнесённый", moves=[{"occurrence": o, "translate": [0, 0, dz]} for k, dz in EXPLODE.items() for o in nth(k, n.get(k, 1))])


# The hip and the knee actuator differ only by the stops: a finger on the ring of the hip one, two lugs on the cover of the knee
# ones, mirrored for the right side. One design, three rows.
ROWS = {"Бедро": ("Венец: стойка упора бедра", "Венец: палец упора бедра", "Венец: галтель пальца"),
        "Колено левое": ("Крышка: упоры бедра, левый привод",), "Колено правое": ("Крышка: упоры бедра, правый привод",)}


def variants(s):
    every = [f for fs in ROWS.values() for f in fs]
    for f in every:
        s("config.column", feature=f)
    for row, own in reversed(ROWS.items()):
        s("timeline.suppress", features=every, suppressed=True)
        s("timeline.suppress", features=list(own), suppressed=False)
        s("config.row", name=row, reply="short")
    s("config.activate", row="Бедро", reply="short")


def build():
    s = Script()
    s.params(PARAMS)
    for name, rho in (("PETG", 1.27), ("POM", 1.41), ("Д16Т", 2.78), ("FR4", 1.85), ("Латунь", 8.5), ("NdFeB", 7.5),
                      # densities chosen so that simplified bought parts weigh what the real ones do
                      ("Статор 5010 (экв.)", 3.40), ("Ротор 5010 (экв.)", 3.98), ("Подшипник (экв.)", 5.60)):
        s("material.create", name=name, density_g_cm3=rho)
    for part in (cover, can, ring, hub, sun, planet, bushing, carrier, motor, board):
        part(s)
    insert(s, "Втулка резьбовая M3", "INS-M3x5.7", "Втулка резьбовая M3×5,7 латунь", 3, 4.0, 5.7)
    insert(s, "Втулка резьбовая M4", "INS-M4x6", "Втулка резьбовая M4×6 латунь", 4, 5.6, 6.0)
    assemble(s)
    joints(s)
    explode(s)
    variants(s)
    return s


if __name__ == "__main__":
    import json
    from sc import run
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/act.sc"
    r = run(build(), save=out)
    for q in r:
        if isinstance(q, dict) and q.get("warning"):
            print(q.get("name"), "->", q["warning"])
