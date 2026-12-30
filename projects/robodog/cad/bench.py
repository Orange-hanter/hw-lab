"""Test bench RD-09 for one hip actuator: torque on a kitchen scale, efficiency, backlash, heat, stops (docs/bench.md).

World: X along the lever, Y along the axis of the actuator, away from the plate, Z up from the top of the base.
"""
import sys
from math import cos, pi, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "mech"))
import dims as d  # noqa: E402
from actuator import COLOR, copies, fastener, insert, paint, xy  # noqa: E402
from robot import ACT, flat, mul, pos, rot  # noqa: E402
from sc import Script, circle, poly, rect, turned  # noqa: E402

COLOR.update(wood="#c9a26b", scale="#e8eaec")
PW, PH, PT = d.PLATE
HOLES_X = 9.0                                                 # wood screws of a gusset, to both sides of its web
PARAMS = {"BENCH_H": (d.BENCH_H, "axis above the base"), "LEVER": (d.LEVER, "axis to the centre of the nose"), "LEVER_T": (d.LEVER_T, "lever, aluminium"),
          "NOSE": (d.NOSE, "radius of the nose"), "PLATE_T": (PT, "plate, aluminium"), "FLOOR_R": (d.FLOOR_R, "screws of the actuator, radius"),
          "OUT_R": (d.OUT_R, "3 x M4 on the output")}
AXIS = pos(0, 0, d.BENCH_H)


def base(s):
    x0, x1, y0, y1, t = d.BASE
    s.part("Основание", "RD-09.01", f"Основание, фанера {t:.0f} мм")
    s.sketch("Основание: контур", rect(x0, y0, x1, y1))
    s.extrude("Основание: контур", "Основание: лист", f"{t} mm", "new", body_name="Основание", direction="negative")
    paint(s, ["Основание"], "wood", "Фанера")


def plate(s):
    """Same screws and window as on the spine, so the actuator sits here as in the robot. Origin on the axis, z = 0 at the actuator."""
    lo = -d.BENCH_H
    s.part("Плита стенда", "RD-09.02", "Плита стенда, лист Д16Т 3 мм, ЧПУ")
    s.sketch("Плита стенда: контур", rect(-PW / 2, lo, PW / 2, lo + PH))
    s.extrude("Плита стенда: контур", "Плита стенда: лист", "PLATE_T", "new", body_name="Плита стенда")
    s("solid.fillet", edges=[[x * PW / 2, lo + PH, PT / 2] for x in (-1, 1)], radius="8 mm", body="Плита стенда", name="Плита стенда: углы R8")
    s.sketch("Плита стенда: окно", circle(0, 0, "46 mm"), offset="PLATE_T")
    s.extrude("Плита стенда: окно", "Плита стенда: окно Ø46", "PLATE_T", "cut", direction="negative")
    s.sketch("Плита стенда: резьбы", *[("sketch.point", {"point": [f"FLOOR_R*cos({a} deg)", f"FLOOR_R*sin({a} deg)"]}) for a in (22.5 + 45 * i for i in range(8))], offset="PLATE_T")
    s("solid.hole", sketch="Плита стенда: резьбы", thread="M3", name="Плита стенда: M3 ×8 под привод")
    s.sketch("Плита стенда: косынки", *[("sketch.point", {"point": [i * d.GUSSET_X, lo + z]}) for i in (-1, 1) for z in d.GUSSET_Z], offset="PLATE_T")
    s("solid.hole", sketch="Плита стенда: косынки", diameter="4.4 mm", name="Плита стенда: Ø4,4 ×4 под косынки")
    paint(s, ["Плита стенда"], "alu", "Д16Т")


def gusset(s):
    """Origin at the middle of the lower edge of its front face; it stands behind the plate."""
    s.part("Косынка", "RD-09.03", "Косынка, PETG")
    s.sketch("Косынка: полка", rect(-15, -44, 15, 0))
    s.extrude("Косынка: полка", "Косынка: полка", "6 mm", "new", body_name="Косынка")
    s.sketch("Косынка: стенка", rect(-15, -8, 15, 0))
    s.extrude("Косынка: стенка", "Косынка: стенка", "42 mm")
    s.sketch("Косынка: ребро", poly((-8, 6), (-42, 6), (-8, 40)), plane="YZ", offset="-3.5 mm")
    s.extrude("Косынка: ребро", "Косынка: ребро", "7 mm")
    for i, z in enumerate(d.GUSSET_Z):
        s.hole(f"Косынка: втулка {i + 1}", [0, 0, z], "5.6 mm", depth="7 mm", direction=[0, -1, 0])
    for i, x in enumerate((-HOLES_X, HOLES_X)):
        s.hole(f"Косынка: шуруп {i + 1}", [x, -28, 6], "4.5 mm")
    paint(s, ["Косынка"], "link", "PETG")


def lever(s):
    """The nose is round about a centre exactly LEVER from the axis: the arm does not change while the lever settles on the scale."""
    x, r = d.LEVER, d.NOSE
    s.part("Рычаг", "RD-09.04", "Рычаг, лист Д16Т 5 мм, ЧПУ")
    s.sketch("Рычаг: ступица", circle(0, 0, "40 mm"))
    s.extrude("Рычаг: ступица", "Рычаг: ступица", "LEVER_T", "new", body_name="Рычаг")
    low = r - 3.5                                             # the lower edge (+y here) stays off the block, only the nose touches it
    a = pi / 2 - (20 - r) / x                                 # near enough to the tangent of both circles, from inside
    s.sketch("Рычаг: плечо", poly((19.9 * cos(a), -19.9 * sin(a)), (x, -r), (x, low), (19, low)), circle("LEVER", 0, "2*NOSE"))
    s.extrude("Рычаг: плечо", "Рычаг: плечо", "LEVER_T")
    s.hole("Рычаг: центр", [0, 0, d.LEVER_T], "13 mm")
    s.hole("Рычаг: под M4", [*xy(d.OUT_R, 30), d.LEVER_T], "4.4 mm")
    s.polar(["Рычаг: под M4"], "Рычаг: ×3", 3)
    s.hole("Рычаг: груз", [x, 0, d.LEVER_T], "5.2 mm")
    paint(s, ["Рычаг"], "alu", "Д16Т")


def scale(s):
    lx, ly, h = d.SCALE
    s.part("Весы кухонные", "—", f"Весы до 5 кг, не выше {h:.0f} мм", material="—", purchased=True)
    s.sketch("Весы: габарит", rect(0, 0, lx, ly))
    s.extrude("Весы: габарит", "Весы: габарит", f"{h} mm", "new", body_name="Весы")
    s("solid.fillet", edges=[[x, y, h / 2] for x in (0, lx) for y in (0, ly)], radius="12 mm", body="Весы", name="Весы: углы")
    paint(s, ["Весы"], "scale", "ABS Plastic")
    gap = d.BENCH_H - d.NOSE - h
    s.part("Подкладка", "RD-09.05", "Подкладка, брусок, высота по весам")
    s.sketch("Подкладка: контур", rect(-20, -20, 20, 20))
    s.extrude("Подкладка: контур", "Подкладка: брусок", f"{gap} mm", "new", body_name="Подкладка")
    paint(s, ["Подкладка"], "wood", "Фанера")


def wood_screw(s):
    s.part("Шуруп 4×16", "DIN 7997 4×16", "Шуруп 4×16", material="Сталь", purchased=True)
    s.sketch("Шуруп: профиль", turned((0, -16), (1.5, -13), (1.5, 0), (3.5, 0), (3.5, 1), (2.5, 2.2), (0, 2.2)), plane="XZ")
    s.revolve("Шуруп: профиль", "Шуруп: точёный", body_name="Шуруп 4×16")
    paint(s, ["Шуруп 4×16"], "steel", "Steel")


ON_PLATE = mul(AXIS, rot("x", pi / 2))
ON_AXIS = mul(AXIS, rot("x", -pi / 2))
DRIVE = mul(ON_AXIS, rot("z", -pi / 2))                       # wires up, finger of the hip stop down


def build(actuator):
    s = Script()
    s.params(PARAMS)
    for name, rho in (("PETG", 1.27), ("Д16Т", 2.78), ("Латунь", 8.5), ("Фанера", 0.65)):
        s("material.create", name=name, density_g_cm3=rho)
    for part in (base, plate, gusset, lever, scale, wood_screw):
        part(s)
    insert(s, "Втулка резьбовая M4", "INS-M4x6", "Втулка резьбовая M4×6 латунь", 4, 5.6, 6.0)
    s("component.activate", component="root")
    s("occurrence.move", occurrence="Плита стенда:1", to_matrix=flat(ON_PLATE))
    s("occurrence.move", occurrence="Рычаг:1", to_matrix=flat(mul(ON_AXIS, pos(0, 0, ACT))))
    at_nose = ACT + d.LEVER_T / 2
    s("occurrence.move", occurrence="Весы кухонные:1", translate=[d.LEVER - 52, at_nose - d.SCALE[1] / 2, 0], space="world")
    s("occurrence.move", occurrence="Подкладка:1", translate=[d.LEVER, at_nose, d.SCALE[2]], space="world")
    copies(s, "Косынка", [[x, -PT, 0] for x in (-d.GUSSET_X, d.GUSSET_X)])
    copies(s, "Шуруп 4×16", [[x + i * HOLES_X, -PT - 28, 6] for x in (-d.GUSSET_X, d.GUSSET_X) for i in (-1, 1)])
    spots = [(x, z) for x in (-d.GUSSET_X, d.GUSSET_X) for z in d.GUSSET_Z]
    for i in range(1, len(spots)):
        s("occurrence.copy", component="Втулка резьбовая M4", parent="root")
    for i, (x, z) in enumerate(spots):                        # the inserts lie along Y, their mouth at the plate
        s("occurrence.move", occurrence=f"Втулка резьбовая M4:{i + 1}", to_matrix=flat(mul(pos(x, -PT, z), rot("x", pi / 2))))
    screw = "button_head_cap_screw"
    fastener(s, "BHCS M4x10", "Винт M4×10", "ISO 7380-1 M4×10",
             [[x, 0, z] for x, z in spots] + [[d.OUT_R * cos(radians(q)), ACT + d.LEVER_T, d.BENCH_H - d.OUT_R * sin(radians(q))] for q in (30, 150, 270)],
             [0, 1, 0], family=screw, size="M4", length=10)
    s("component.insert_design", path=str(actuator), parent="root", structure=True, configuration="Бедро", matrix=flat(DRIVE), name="Привод бедра")
    s.meta("Привод бедра", "RD-01", "Привод бедра, испытуемый")
    s("occurrence.ground", occurrence="Основание:1")
    return s


def joints(components):
    """The bench stands still, the lever turns with the output."""
    s = Script()
    occ = {o["name"]: o["id"] for c in components for o in c["occurrences"]}
    up = {c["name"]: c["id"] for c in components}
    inner = {o["name"].split(":")[0]: o["id"] for c in components for o in c["occurrences"] if o["parent"] == up["Привод бедра"]}
    drive = occ["Привод бедра:1"]
    s("component.link_mode", component="Привод бедра", flexible=True)
    still = [n for n in occ if n.split(":")[0] in ("Основание", "Плита стенда", "Косынка", "Шуруп 4×16", "Весы кухонные", "Подкладка")]
    still += [f"Втулка резьбовая M4:{i + 1}" for i in range(4)] + [f"Винт M4×10:{i + 1}" for i in range(4)]
    s("joint.rigid_group", occurrences=still)
    s("joint.rigid_group", occurrences=["Рычаг:1", *[f"Винт M4×10:{i}" for i in (5, 6, 7)]])

    def side(path, y):
        return {"occurrence": path[-1], "path": path, "point": [0, y, d.BENCH_H], "z": [0, 1, 0], "x": [0, 0, 1]}

    for name, a, b, y in (("Привод на плите", [occ["Плита стенда:1"]], [drive, inner["Крышка"]], 0), ("Рычаг на выходе", [drive, inner["Водило"]], [occ["Рычаг:1"]], ACT)):
        s("joint.create", type="rigid", name=name, a=side(a, y), b=side(b, y), flip=True, quiet=True)
    return s


if __name__ == "__main__":
    from sc import run
    src, out = sys.argv[1:3]
    for q in run(build(src), save=out):
        if isinstance(q, dict) and (q.get("warning") or q.get("warnings")):
            print(q.get("name"), "->", q.get("warning") or q.get("warnings"))
    comps = run([{"command": "component.list", "params": {"compact": True}}], src=out)[0]["components"]
    run(joints(comps), src=out, save=out)
