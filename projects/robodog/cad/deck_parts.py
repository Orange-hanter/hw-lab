"""Module deck (RD-12) and the power board of the robodog. The deck is in world axes: X forward, Y left, Z up, hip axes at Z = 0;
the board is in the frame of RD-03: x forward, y up, z to the right. Dimensions: mech/dims.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from actuator import insert, paint  # noqa: E402
from dims import p  # noqa: E402
from sc import circle, poly, rect  # noqa: E402

DECK = "Площадка модулей"
Y0 = p.SPINE[1] * 500
RAIL_Y = (d.RAIL[2] + d.RAIL[3]) / 2


def box(s, name, x0, x1, y0, y1, z0, z1, op="cut"):
    y0, y1 = sorted((y0, y1))
    s("solid.box", length=round(x1 - x0, 6), width=round(y1 - y0, 6), height=round(z1 - z0, 6), corner=[round(v, 6) for v in (x0, y0, z0)], operation=op, name=name,
      **({"body_name": s.body} if op == "new" else {"targets": [s.body]}))


def cylinders(s, name, pts, dia, z0, z1, op="cut"):
    """Equal round features on one sketch."""
    s.sketch(f"{name}: эскиз", *[circle(x, y, dia) for x, y in pts], offset=f"{z0} mm")
    s.extrude(f"{name}: эскиз", name, f"{round(z1 - z0, 6)} mm", op)


def inserts():
    return d.GRID + [(x, i * RAIL_Y) for x in d.RAIL_SCREWS for i in (-1, 1)]


def locks():
    return [(d.BAG_LOCK[0], i * d.BAG_LOCK[1]) for i in (-1, 1)]


def deck(s):
    l, w, t = d.DECK
    top, low = d.DECK_TOP, d.DECK_Z
    s.part("Дека", "RD-12.01", "Площадка модулей, PETG", parent=DECK)
    s.body = "Дека"
    x0, x1, y1 = d.EAR
    a0, a1, a, rim = d.SIDE
    s.sketch("Дека: контур", poly((-l / 2, -w / 2), (a0, -w / 2), (a0, -a), (a1, -a), (a1, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (a1, w / 2), (a1, a), (a0, a), (a0, w / 2), (x1, w / 2), (x1, y1), (x0, y1), (x0, w / 2), (-l / 2, w / 2)), offset=f"{low} mm")
    s.extrude("Дека: контур", "Дека: плита", f"{t} mm", "new", body_name="Дека")
    zm = low + t / 2
    s("solid.fillet", edges=[[x, y, zm] for x, y in ((-l / 2, -w / 2), (l / 2, -w / 2), (l / 2, w / 2), (-l / 2, w / 2), (x0, y1), (x1, y1))], radius="5 mm", body="Дека", name="Дека: углы R5")
    box(s, "Дека: фланец", -l / 2, l / 2, Y0, Y0 + d.FLANGE[0], d.FLANGE[1], low, "join")
    for i, x in enumerate(d.RIBS):
        ye = y1 - 2 if x0 < x < x1 else w / 2 - 4
        s.sketch(f"Дека: ребро {i + 1}", poly((Y0, low + 1), (Y0, d.FLANGE[1]), (Y0 + d.FLANGE[0] + 2, d.FLANGE[1]), (ye, low - 3), (ye, low + 1)),
                 plane="YZ", offset=f"{x - d.RIB_T / 2} mm")
        s.extrude(f"Дека: ребро {i + 1}", f"Дека: косынка {i + 1}", f"{d.RIB_T} mm")
    slot = d.HOOK[0] + d.HOOK[1] + d.HOOK_SLOT
    for i, side in ((1, "левый"), (-1, "правый")):
        box(s, f"Дека: бортик {side}", a0, a1, i * slot, i * a, rim, low, "join")
    r = d.BAY_REST
    box(s, "Дека: опора на отсек", -r[2], r[2], r[0], r[1], d.BAY[1] / 2, low, "join")
    k = d.RIDGE
    box(s, "Дека: гребень за хребтиной", -k[3], k[3], -Y0 - k[0] - k[1], -Y0 - k[0], k[2], low, "join")
    cylinders(s, "Дека: бобышки", inserts(), d.GRID_BOSS[0], top - d.GRID_BOSS[1], low + 0.5, "join")
    cylinders(s, "Дека: бобышки кофров", locks(), 7, top - d.GRID_BOSS[1], low + 0.5, "join")
    cylinders(s, "Дека: под втулки M3", inserts() + locks(), 4, top - 8, top)
    for k, (u, v) in enumerate(d.HOOKS):
        for i in (-1, 1):
            box(s, f"Дека: паз кофра {k + 1}{'л' if i > 0 else 'п'}", u - d.HOOK_SLOT, v + d.HOOK_SLOT, i * (d.HOOK[0] - 0.1), i * slot, low, top)
    cylinders(s, "Дека: облегчение", d.RELIEF, 13, low, top)
    o = d.OPENING
    box(s, "Дека: окно под кабель модуля", *o, 0, top)
    cylinders(s, "Дека: под кнопку", [d.ESTOP[:2]], d.ESTOP[2], low, top)
    x, y, a, b = d.ROCKER
    box(s, "Дека: под выключатель", x - a / 2, x + a / 2, y - b / 2, y + b / 2, low, top)
    for x in (-86, 0, 86):
        s("solid.cylinder", diameter=3.4, height=d.FLANGE[0], base=[x, Y0, 37], axis=[0, 1, 0], operation="cut", name=f"Дека: Ø3,4 x {x}", targets=["Дека"])
    paint(s, ["Дека"], "link", "PETG")


def rail(s, side):
    name = "Рейка левая" if side > 0 else "Рейка правая"
    x0, x1, y0, y1 = d.RAIL
    top = d.LIP_Z + d.LIP[2]
    s.part(name, "RD-12.02" if side > 0 else "RD-12.03", f"{name}, PETG", parent=DECK)
    s.body = name
    box(s, f"{name}: брус", x0, x1, side * y0, side * y1, d.DECK_TOP, top, "new")
    for i, x in enumerate(d.LIPS):
        box(s, f"{name}: губка {i + 1}", x - d.LIP[0] / 2, x + d.LIP[0] / 2, side * (y0 - d.LIP[1]), side * y0, d.LIP_Z, top, "join")
    box(s, f"{name}: упор", x0, d.TRAY[0] - 0.3, side * (y0 - d.LIP[1]), side * y0, d.DECK_TOP, top, "join")
    cylinders(s, f"{name}: Ø3,4 ×3", [(x, side * RAIL_Y) for x in d.RAIL_SCREWS], 3.4, d.DECK_TOP, top)
    paint(s, [name], "bay", "PETG")


def tray(s):
    x0, x1, w, t, r = d.TRAY
    z = d.TRAY_Z
    s.part("Каретка", "RD-12.04", "Каретка модуля, PETG", parent=DECK)
    s.body = "Каретка"
    box(s, "Каретка: лист", x0, x1, -w, w, z, z + t, "new")
    for i in (-1, 1):
        box(s, f"Каретка: полоз {'левый' if i > 0 else 'правый'}", x0, x1, i * w, i * (w - d.RUNNER), d.DECK_TOP, z, "join")
    cylinders(s, "Каретка: бобышка замка", [d.TRAY_LOCK], 9, d.DECK_TOP, z + 0.5, "join")
    for x in d.LIPS:
        for i in (-1, 1):
            h = d.LIP[0] / 2 + 0.75
            box(s, f"Каретка: вырез {'л' if i > 0 else 'п'} {x:+.0f}", x - d.TRAY_SHIFT - h, x - d.TRAY_SHIFT + h, i * w, i * (w - d.LIP[1] - 0.6), d.DECK_TOP, z + t)
    cylinders(s, "Каретка: сетка Ø3,4", d.GRID, 3.4, d.DECK_TOP, z + t)
    cylinders(s, "Каретка: облегчение", d.RELIEF, 13, z, z + t)
    box(s, "Каретка: окно под кабель", *d.TRAY_WINDOW, d.DECK_TOP, z + t)
    for i, q in enumerate(d.mark()):
        box(s, f"Каретка: риска {i + 1}", *q, z + t - d.MARK[1], z + t)
    paint(s, ["Каретка"], "shell", "PETG")


def controls(s):
    """Outlines of the two switches in the deck."""
    x, y, dia = d.ESTOP
    s.part("Кнопка STOP", "кнопка 16 мм, NC", "Кнопка аварийная 16 мм с фиксацией, размыкающий контакт (габарит, проверить)", purchased=True, parent=DECK)
    s.body = "Кнопка STOP"
    for i, (r, z0, z1) in enumerate(((7.9, d.DECK_Z - 24, d.DECK_TOP), (9.0, d.DECK_TOP, d.DECK_TOP + 3), (7.0, d.DECK_TOP + 3, d.DECK_TOP + 11), (14.0, d.DECK_TOP + 11, d.DECK_TOP + 20))):
        s("solid.cylinder", diameter=2 * r, height=round(z1 - z0, 6), base=[x, y, z0], axis=[0, 0, 1], operation="join" if i else "new", name=f"Кнопка STOP: ступень {i + 1}",
          **({"targets": [s.body]} if i else {"body_name": s.body}))
    s("appearance.assign", bodies=[s.body], color="#c8281e", opacity=1, pbr={"metallic": 0, "roughness": 0.4, "dielectric_ior": 1.5})
    s("material.assign", bodies=[s.body], material="PETG")
    x, y, a, b = d.ROCKER
    s.part("Выключатель", "KCD11, 10×15", "Выключатель клавишный, вырез 8,8×13,5 (габарит, проверить)", purchased=True, parent=DECK)
    s.body = "Выключатель"
    box(s, "Выключатель: корпус", x - a / 2 + 0.1, x + a / 2 - 0.1, y - b / 2 + 0.1, y + b / 2 - 0.1, d.DECK_Z - 12, d.DECK_TOP, "new")
    box(s, "Выключатель: рамка", x - 7.5, x + 7.5, y - 5.25, y + 5.25, d.DECK_TOP, d.DECK_TOP + 2, "join")
    box(s, "Выключатель: клавиша", x - 6, x + 6, y - 3.5, y + 3.5, d.DECK_TOP + 2, d.DECK_TOP + 4, "join")
    paint(s, ["Выключатель"], "foot", "PETG")


def build(s, group, std, spread):
    group(s, DECK, "RD-12", "Площадка модулей в сборе")
    deck(s)
    rail(s, 1)
    rail(s, -1)
    tray(s)
    controls(s)
    insert(s, "Втулка M3×4", "INS-M3x4", "Втулка резьбовая M3×4 латунь", 3, 4.0, 4, parent=DECK)
    used = [(x, y) for x, y in d.GRID if abs(x) == 80 and abs(y) == 30] + [d.TRAY_LOCK] + locks() + [(x, i * RAIL_Y) for x in d.RAIL_SCREWS for i in (-1, 1)]
    spread(s, "Втулка M3×4", DECK, [(x, y, d.DECK_TOP - 4) for x, y in used])
    head = d.LIP_Z + d.LIP[2]
    std(s, DECK, "BHCS M3x12", "Винт M3×12", "ISO 7380-1 M3×12", [(x, i * RAIL_Y, head) for x in d.RAIL_SCREWS for i in (-1, 1)], [0, 0, 1],
        family="button_head_cap_screw", size="M3", length=12)
    s.part("Винт-барашек M3×10", "M3×10 с накаткой", "Винт M3×10 с накатанной головкой Ø10", "Сталь", purchased=True, parent=DECK)
    s.body = "Винт-барашек M3×10"
    (x, y), z = d.TRAY_LOCK, d.TRAY_Z + d.TRAY[3]
    for i, (dia, z0, z1) in enumerate(((3, z - 10, z), (10, z, z + 6))):
        s("solid.cylinder", diameter=dia, height=z1 - z0, base=[x, y, z0], axis=[0, 0, 1], operation="join" if i else "new", name=f"Барашек: {'головка' if i else 'стержень'}",
          **({"targets": [s.body]} if i else {"body_name": s.body}))
    paint(s, [s.body], "steel", "Сталь")


def power(s, std):
    """Board of ../robodog-power with the tall parts, on the bare side of the spine: local z runs to the right, the board is at z < 0."""
    w, h, t = d.POWER_PCB
    (x1, y1), z = d.POWER_AT, -Y0 - d.POWER_Y
    at = d.on_power
    s.part("Плата питания", "robodog-power rev A", "Узел питания: предохранитель, ключ моторов, 5 В, порт модуля", purchased=True, parent="Рама")
    s.sketch("Плата питания: контур", rect(x1 - w, y1 - h, x1, y1), *[circle(*at(x, y), 3.2) for x, y in d.POWER_HOLES], offset=f"{z} mm")
    s.extrude("Плата питания: контур", "Плата питания: плата", f"{t} mm", "new", direction="negative", body_name="Плата питания", profiles=[{"point": [x1 - w / 2, y1 - h / 2]}])
    paint(s, ["Плата питания"], "pcb", "FR4")
    for name, x, y, a, b, high, col in (("Предохранитель 15 А", 29.0, 58.3, 16, 6.8, 17, "cell"), ("Конденсатор 220 мкФ", 44.6, 44.9, 10.3, 10.3, 10.2, "steel"),
                                        ("Разъём модуля", d.PLUG[0], 7.0, 17.4, 11.5, 6.1, "foot"), ("Разъём STOP", 11.6, 3.4, 7.4, 5.75, 9.8, "foot"),
                                        ("Разъём ON", 20.1, 3.4, 7.4, 5.75, 9.8, "foot"), ("Разъём мозга", 3.0, 22.0, 5.5, 18, 4.1, "foot"), ("Дроссель", 13.5, 46.5, 6, 6, 4.5, "motor")):
        cx, cy = at(x, y)
        s.body = name
        s("solid.box", length=a, width=b, height=high, corner=[round(cx - a / 2, 6), round(cy - b / 2, 6), round(z - t - high, 6)], operation="new", body_name=name, name=name)
        paint(s, [name], col, "FR4")
    s.part("Стойка M3×8", "M3×8 F-M, круглая Ø5", "Стойка латунная M3×8 с резьбовым хвостовиком 3 мм", "Латунь", purchased=True, parent="Рама")
    s.sketch("Стойка: контур", circle(0, 0, 5))
    s.extrude("Стойка: контур", "Стойка: тело", "8 mm", "new", direction="negative", body_name="Стойка M3×8")
    paint(s, ["Стойка M3×8"], "copper", "Латунь")
    return [(*at(x, y), -Y0) for x, y in d.POWER_HOLES], [(*at(x, y), z - t) for x, y in d.POWER_HOLES]
