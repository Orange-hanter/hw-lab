"""What the robot can wear: the head (RD-13) with a lidar and a mask for a camera, and the cheek pouches (RD-14).
World axes: X forward, Y left, Z up, hip axes at Z = 0. Dimensions: mech/dims.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from actuator import paint  # noqa: E402
from deck_parts import Y0, box, cylinders  # noqa: E402
from sc import poly  # noqa: E402

HEAD, POUCHES = "Голова", "Защёчные кофры"


def along_x(s, name, pts, dia, x0, x1, op="cut"):
    for i, (y, z) in enumerate(pts):
        s("solid.cylinder", diameter=dia, height=round(x1 - x0, 6), base=[x0, y, z], axis=[1, 0, 0], operation=op, name=f"{name} {i + 1}", targets=[s.body])


def neck(s):
    x0, x1 = d.HEAD_X
    half, z, t = d.HEAD_PLATE
    y0, top = Y0 + d.CHEEK[0], d.SPINE_TOP
    y1 = y0 + d.CHEEK[1]
    xf = d.FACE[0] + d.FACE[1]
    s.part("Шея", "RD-13.01", "Шея головы: зажим на хребтине, площадка лидара, лоб, PETG", parent=HEAD)
    s.body = "Шея"
    box(s, "Шея: площадка", x0, xf, -half, half, z, d.HEAD_TOP, "new")
    for i, name in ((1, "левая"), (-1, "правая")):
        box(s, f"Шея: щека {name}", x0, x1 - 4, i * y0, i * y1, d.CHEEK[2], z, "join")
        box(s, f"Шея: щека {name}, перед", x1 - 4, xf, i * y0, i * y1, top + 0.1, z, "join")
    box(s, "Шея: опора на кромку", x0, x1, -y0, y0, top, top + 3, "join")
    box(s, "Шея: лоб", x1, xf, -d.FACE[2], d.FACE[2], d.FACE[3], z, "join")
    for k, x in enumerate(d.HEAD_BRACES):
        for i in (-1, 1):
            n = f"Шея: косынка {k + 1}{'л' if i > 0 else 'п'}"
            s.sketch(f"{n}, контур", poly(*[(i * y, h) for y, h in ((y1 - 0.5, z + 1), (y1 - 0.5, top + 3 + d.CHEEK[1] - 0.5), (half - 3, z - 2), (half - 3, z + 1))]), plane="YZ", offset=f"{x - d.BRACE_T / 2} mm")
            s.extrude(f"{n}, контур", n, f"{d.BRACE_T} mm")
    box(s, "Шея: вырез под язычки крышек", *d.CHEEK_GAP, -half, half, d.CHEEK[2] - 1, top)
    for i, (x, h) in enumerate(d.HEAD_HOLES):
        s("solid.cylinder", diameter=3.4, height=20, base=[x, -10, h], axis=[0, 1, 0], operation="cut", name=f"Шея: Ø3,4 {i + 1}", targets=["Шея"])
    cylinders(s, "Шея: под LD19", [(d.LIDAR_X + x, y) for x, y in d.LD19], d.LIDAR_HOLE, z, d.HEAD_TOP)
    cylinders(s, "Шея: под C1", [(d.LIDAR_X + x, y) for x, y in d.C1], d.LIDAR_HOLE, z, d.HEAD_TOP)
    cylinders(s, "Шея: под провода", [(d.WIRE_HOLE[0], i * 12) for i in (-1, 1)], d.WIRE_HOLE[1], z, d.HEAD_TOP)
    cylinders(s, "Шея: облегчение", [(143, i * 14) for i in (-1, 1)], 16, z, d.HEAD_TOP)
    w, a, b = d.FACE_WINDOW
    box(s, "Шея: окно камеры", x1 - 3, xf + 6, -w, w, a, b)
    along_x(s, "Шея: под M2", d.MASK_SCREWS, 1.7, x1 - 1, xf + 1)
    box(s, "Шея: окно проводов", 118, 146, -half, half, top + 5, z - 5)
    paint(s, ["Шея"], "link", "PETG")


def mask(s):
    w, z0, z1, t = d.MASK
    x = d.FACE[0] + d.FACE[1]
    s.part("Маска", "RD-13.02", "Маска под камеру или дальномер, PETG", parent=HEAD)
    s.body = "Маска"
    box(s, "Маска: лист", x, x + t, -w, w, z0, z1, "new")
    e, a, b = d.MASK_EYE
    box(s, "Маска: окно", x, x + t, -e, e, a, b)
    along_x(s, "Маска: Ø2,4", d.MASK_SCREWS, 2.4, x - 1, x + t + 1)
    y0, y1, h, rows = d.MASK_SLOTS
    for k, r in enumerate(rows):
        for i in (-1, 1):
            box(s, f"Маска: паз {2 * k + (i + 3) // 2}", x, x + t, i * y0, i * y1, r - h / 2, r + h / 2)
    paint(s, ["Маска"], "shell", "PETG")


def lidar(s):
    """Envelope of the STL-19P from its datasheet."""
    a, dia, h, top, beam = d.LD19_BODY
    x, z = d.LIDAR_X, d.HEAD_TOP
    s.part("Лидар LD19", "LDROBOT STL-19P (LD19, D500)", "Лидар 360°, 12 м, UART, 5 В (габарит по datasheet)", purchased=True, parent=HEAD)
    s.body = "Лидар LD19"
    box(s, "Лидар: корпус", x - a / 2, x + a / 2, -a / 2, a / 2, z, z + h, "new")
    box(s, "Лидар: перемычка", x + d.LD19[0][0] - 3.6, x + d.LD19[0][0] + 3.6, -23.4, 23.4, z, z + 2, "join")
    box(s, "Лидар: язык", x, x + d.LD19[2][0], -3.6, 3.6, z, z + 2, "join")
    for i, (u, v) in enumerate(d.LD19):
        s("solid.cylinder", diameter=7.2, height=2, base=[x + u, v, z], axis=[0, 0, 1], operation="join", name=f"Лидар: ухо {i + 1}", targets=[s.body])
    cylinders(s, "Лидар: уши Ø2,5", [(x + u, v) for u, v in d.LD19], 2.5, z, z + 2)
    cylinders(s, "Лидар: башня", [(x, 0)], dia, z + h, z + top, "join")
    paint(s, [s.body], "foot", "PETG")


def pouch(s, side):
    name = "Кофр левый" if side > 0 else "Кофр правый"
    x0, x1, y0, y1, z0, z1, w = d.BAG
    k, xm = d.BAG_SLOPE, (x0 + x1) / 2
    Y = lambda y: round(side * y, 6)  # noqa: E731
    s.part(name, "RD-14.01" if side > 0 else "RD-14.02", f"{name}, PETG", parent=POUCHES)
    s.body = name
    box(s, f"{name}: объём", x0, x1, Y(y0), Y(y1), z0, z1, "new")
    s("solid.fillet", edges=[[x, Y(y1), (z0 + z1) / 2] for x in (x0, x1)], radius=f"{d.BAG_ROUND} mm", body=name, name=f"{name}: щека R{d.BAG_ROUND:g}")
    s.sketch(f"{name}: скос, контур", poly((Y(y1 - k), z0), (Y(y1 + 1), z0 + k + 1), (Y(y1 + 1), z0 - 1), (Y(y1 - k), z0 - 1)), plane="YZ", offset=f"{x0 - 1} mm")
    s.extrude(f"{name}: скос, контур", f"{name}: скос дна", f"{x1 - x0 + 2} mm", "cut")
    s("solid.shell", faces=[[xm, Y(80), z1]], thickness=f"{w} mm", name=f"{name}: стенка {w:g}".replace(".", ","))
    hx0, hx1 = d.HOOKS[0][0], d.HOOKS[1][1]
    box(s, f"{name}: усиление", hx0 - 2, hx1 + 2, Y(y0), Y(y0 + d.BAG_BACK[0]), d.BAG_BACK[1], z1, "join")
    for i, (x, y) in enumerate(d.LIP_POSTS):
        box(s, f"{name}: ребро стойки {i + 1}", x0 + 1 if x < xm else x, x if x < xm else x1 - 1, Y(y - 1.5), Y(y + 1.5), z1 - 9, z1, "join")
    cylinders(s, f"{name}: стойки губ", [(x, Y(y)) for x, y in d.LIP_POSTS], 6, z1 - 9, z1, "join")
    cylinders(s, f"{name}: под M2", [(x, Y(y)) for x, y in d.LIP_POSTS], 1.7, z1 - 8, z1)
    box(s, f"{name}: мост", hx0, hx1, Y(d.HOOK[0]), Y(y0 + 1), z1 - d.BRIDGE, z1, "join")
    for i, (a, b) in enumerate(d.HOOKS):
        box(s, f"{name}: язык {i + 1}", a, b, Y(d.HOOK[0]), Y(d.HOOK[0] + d.HOOK[1]), d.HOOK[2], z1 - d.BRIDGE + 0.1, "join")
    cylinders(s, f"{name}: Ø3,4", [(d.BAG_LOCK[0], Y(d.BAG_LOCK[1]))], 3.4, z1 - d.BRIDGE, z1)
    for i, (x, z) in enumerate((x, z) for x in d.STRAP[:2] for z in d.STRAP[4]):
        box(s, f"{name}: паз резинки {i + 1}", x - d.STRAP[3] / 2, x + d.STRAP[3] / 2, Y(y0 - 1), Y(y0 + 4), z - d.STRAP[2] / 2, z + d.STRAP[2] / 2)
    paint(s, [name], "link", "PETG")


def lips(s, side):
    """The same flat part on both sides, the right one turned over; modelled where it lies."""
    name = "Губы" if side > 0 else "Губы (П)"
    x0, x1, y0, y1, _, z1, _ = d.BAG
    Y = lambda y: round(side * y, 6)  # noqa: E731
    t, (m, mid, a, b, w) = d.LIP_T, d.LIP_CUT
    s.part(name, "RD-14.03", "Губы кофра, TPU 95A", parent=POUCHES)
    s.body = name
    box(s, f"{name}: лист", x0, x1, Y(y0), Y(y1), z1, z1 + t, "new")
    s("solid.fillet", edges=[[x, Y(y1), z1 + t / 2] for x in (x0, x1)], radius=f"{d.BAG_ROUND} mm", body=name, name=f"{name}: углы")
    box(s, f"{name}: рот", x0 + m, x1 - m, Y(mid - w / 2), Y(mid + w / 2), z1, z1 + t)
    for i, x in enumerate(d.cuts()):
        box(s, f"{name}: прорезь {i + 1}", x - w / 2, x + w / 2, Y(a), Y(b), z1, z1 + t)
    cylinders(s, f"{name}: Ø2,3", [(x, Y(y)) for x, y in d.LIP_POSTS], 2.3, z1, z1 + t)
    paint(s, [name], "foot", "TPU")


def build(s, group, std):
    group(s, HEAD, "RD-13", "Голова: лидар и камера")
    neck(s)
    mask(s)
    lidar(s)
    y = Y0 + d.CHEEK[0] + d.CHEEK[1]
    std(s, HEAD, "SHCS M3x14", "Винт M3×14", "ISO 4762 M3×14", [(x, y, z) for x, z in d.HEAD_HOLES], [0, 1, 0], family="socket_head_cap_screw", size="M3", length=14)
    std(s, HEAD, "Hex Nut M3", "Гайка M3", "ISO 4032 M3", [(x, -y - 2.4, z) for x, z in d.HEAD_HOLES], [0, 1, 0], family="hex_nut", size="M3")
    group(s, POUCHES, "RD-14", "Защёчные кофры в сборе")
    for side in (1, -1):
        pouch(s, side)
        lips(s, side)
    top = d.BAG[5]
    std(s, POUCHES, "BHCS M3x8", "Винт M3×8 (К)", "ISO 7380-1 M3×8", [(d.BAG_LOCK[0], i * d.BAG_LOCK[1], top) for i in (1, -1)], [0, 0, 1], family="button_head_cap_screw", size="M3", length=8)
