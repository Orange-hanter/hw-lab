"""Enclosure of di-8ch-din for a 35 mm DIN rail: python3 cad/build.py   (SolidCraft command line tool, macOS)

Outline of a slim PLC expansion module: 23.6 wide, 90 high, 70 deep. Four printed parts:
  Корпус       tray with all four walls; the board drops in sideways, connectors into open notches
  Крышка       flat side with tabs that close the notches, two snaps in front, three screws
  Световод     clear insert, one light pipe per LED
  Защёлка      sliding DIN clip with its own springs

X from the rail to the front, Y up, Z across the module, 0 on the outer face of the tray.
Writes di-8ch-din.sc and print/*.stl, *.step (both for releases, not git), img/*.png; then checks the fit against
the STEP model of the routed board and a 35 x 7.5 rail.
"""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent.parent / "robodog" / "cad")]
os.environ.setdefault("SOLIDCRAFT_CLI", shutil.which("solidcraft-cli") or
                      "/Applications/SolidCraft.app/Contents/MacOS/solidcraft-cli")
import mech as m  # noqa: E402
from sc import CLI, Script, poly, run  # noqa: E402

D, H, T = 70.0, 90.0, 23.6          # depth, height, width of the module
SIDE, WALL, FRONT = 1.8, 2.0, 2.2   # side, top and bottom, front wall
BACK = 6.6                          # inner face of the back wall
UNDER = 2.8                         # under the board: cut leads are 2.4 long
BX, BY, BZ = 11.0, 87.5, SIDE + UNDER    # board: rail edge, top edge, bottom face
TOP = BZ + 1.6
SPLIT = T - SIDE                    # tray up to here, then the cover
YC = 45.0                           # rail axis
RAIL_X = (2.6, 3.9)                 # slot for the 1 mm flange
CLIP_Z = (6.6, 17.0)                # channel of the clip
GAP = 0.3
LED_Z = TOP + 0.5
# connector: x range on the board, top above the board, edge
CONNECTORS = {"J4": (0.85, 16.25, 7.6, "top"), "J2": (21.18, 33.34, 8.7, "top"),
              "J5": (36.9, 52.8, 13.5, "top"), "J1": (10.1, 46.5, 7.6, "bottom")}
SCREWS = [(3.4, 80.0), (8.6, 3.6)]  # M2.5 x 10 into the tray; the third goes through the board
HOLE = (BX + m.HOLE[0], BY - m.HOLE[1])
SNAPS = [(12.0, 22.0), (62.0, 72.0)]
LEDS = {n: BY - m.LED_Y0 - m.LED_PITCH * i for i, n in enumerate(m.LEDS)}     # name -> height


class Part(Script):
    """Boxes and cylinders by their limits; every step names its body."""

    def box(self, name, x, y, z, op="join", body=None):
        extra = {"body_name": body} if op == "new" else {"targets": [body or self.body]}
        if op == "new":
            self.body = body
        self("solid.box", length=x[1] - x[0], width=y[1] - y[0], height=z[1] - z[0], corner=[x[0], y[0], z[0]],
             operation=op, name=name, **extra)

    def rod(self, name, xy, z, d, op="join"):
        self("solid.cylinder", base=[*xy, z[0]], height=z[1] - z[0], diameter=d, operation=op, name=name,
             targets=[self.body])

    def prism(self, name, x, *pts, op="join"):
        """Polygon in (y, z), swept along x."""
        self.sketch(f"{name}: контур", poly(*pts), plane="YZ", offset=x[0])
        self.extrude(f"{name}: контур", name, x[1] - x[0], op)


def notch(ref, gap):
    x0, x1, h, edge = CONNECTORS[ref]
    return (BX + x0 - gap, BX + x1 + gap), ((H - WALL, H) if edge == "top" else (0.0, WALL)), TOP + h


def rail_slot(s, z):
    lo, hi = YC - 18.0, YC + 17.9
    s.box("Рейка: паз", (0, RAIL_X[0]), (lo, YC + 16.3), z, "cut")
    s.box("Рейка: полка", RAIL_X, (lo, hi), z, "cut")


def clip_channel(s, span):
    """T section, a V pocket on each side for the springs of the clip."""
    z0, z1 = span
    s.box("Канал: ход", (2.2, 4.6), (0, YC - 18.0), (z0, z1), "cut")
    s.box("Канал: щель", (0, 2.2), (0, YC - 18.0), (z0 + 1.7, z1 - 1.7), "cut")
    for i, (z, k) in enumerate(((z0, -1), (z1, 1))):
        s.prism(f"Канал: карман {i + 1}", (2.2, 4.6), (8.0, z), (11.0, z + 1.3 * k), (14.0, z), op="cut")


def windows(s, leds, z):
    """Niche of the light guide and a window per LED; leds: name -> height."""
    ys = list(leds.values())
    s.box("Световод: ниша", (D - 0.8, D), (min(ys) - 2.2, max(ys) + 2.2), (z - 2.0, z + 2.0), "cut")
    for n, y in leds.items():
        s.box(f"Окно {n}", (D - FRONT, D), (y - 1.2, y + 1.2), (z - 1.2, z + 1.2), "cut")


def button(s, top):
    s("solid.cylinder", base=[D - FRONT - 0.1, BY - m.SW_Y, top + 0.7], axis=[1, 0, 0], height=FRONT + 0.2,
      diameter=1.8, operation="cut", targets=[s.body], name="Отверстие кнопки")


def lettering(s, words):
    """Engraved on the front; words: (text, y, z, height, align), module upright: right is -Z."""
    s("sketch.create", plane="YZ", name="Надписи", offset=D)
    for word, y, z, h, align in words:
        s("sketch.text", text=word, at=[y, z], height=h, angle=-90, bold=True, align=align)
    s("sketch.finish")
    s.extrude("Надписи", "Надписи: гравировка", 0.4, "cut", direction="negative")


def tray(s):
    s.part("Корпус", "DI8-01", "Корпус, PETG или PA12")
    s.box("Корпус: блок", (0, D), (0, H), (0, SPLIT), "new", "Корпус")
    s("solid.fillet", edges=[[D, y, SPLIT / 2] for y in (0, H)], radius=1.5, body="Корпус", name="Корпус: углы R1,5")
    s.box("Корпус: полость", (BACK, D - FRONT), (WALL, H - WALL), (SIDE, SPLIT), "cut")
    rail_slot(s, (0, SPLIT))
    clip_channel(s, CLIP_Z)
    # seats of the board
    s.rod("Стойка", HOLE, (SIDE, BZ), 6.0)
    for i, (y0, y1) in enumerate(((8.0, 26.0), (40.0, 84.0))):
        s.box(f"Опора у рейки {i + 1}", (BACK, BX + 0.8), (y0, y1), (SIDE, BZ))
        s.box(f"Упор у рейки {i + 1}", (BACK, BX - 0.2), (y0, y1), (BZ, TOP))
    s.box("Опора спереди", (BX + m.W - 0.9, D - FRONT), (6.0, 84.0), (SIDE, BZ))
    s.rod("Бобышка", SCREWS[1], (SIDE, SPLIT), 4.4)
    for i, xy in enumerate(SCREWS):
        s.rod(f"Отверстие самореза {i + 1}", xy, (SPLIT - 11, SPLIT), 2.1, "cut")
    s.rod("Отверстие самореза 3", HOLE, (0.8, BZ), 2.1, "cut")
    for ref in CONNECTORS:
        x, y, _ = notch(ref, GAP)
        s.box(f"Проём {ref}", x, y, (TOP - GAP, SPLIT), "cut")
    # front: insert with the light pipes, button, snaps, lettering
    windows(s, LEDS, LED_Z)
    button(s, TOP)
    for i, y in enumerate(SNAPS):
        s.box(f"Паз защёлки {i + 1}", (D - FRONT, D - FRONT + 0.7), y, (17.8, 19.4), "cut")
    lettering(s, [(n, y - 1.0, LED_Z + 2.8, 2.0, "right") for n, y in LEDS.items()] +
              [("DI-8CH", 19.5, SPLIT - 1.8, 3.0, "left"), ("24V DC", 14.5, SPLIT - 1.8, 2.0, "left")])


def cover(s):
    s.part("Крышка", "DI8-02", "Крышка, PETG или PA12")
    s.box("Крышка: лист", (0, D), (0, H), (SPLIT, T), "new", "Крышка")
    s("solid.fillet", edges=[[D, y, T - SIDE / 2] for y in (0, H)], radius=1.5, body="Крышка", name="Крышка: углы R1,5")
    rail_slot(s, (SPLIT, T))
    for ref in CONNECTORS:
        x, y, top = notch(ref, 0.1)
        s.box(f"Язычок {ref}", x, y, (top + 0.4, SPLIT))
    s.rod("Крышка: стойка", HOLE, (TOP + 0.1, SPLIT), 5.6)
    for i, y in enumerate(SNAPS):
        s.box(f"Крюк {i + 1}", (D - FRONT - 1.3, D - FRONT - 0.1), (y[0] + 0.3, y[1] - 0.3), (17.4, SPLIT))
        s.box(f"Зуб {i + 1}", (D - FRONT - 0.2, D - FRONT + 0.45), (y[0] + 0.3, y[1] - 0.3), (18.0, 19.0))
    for i, xy in enumerate([*SCREWS, HOLE]):
        s.rod(f"Винт {i + 1}: проход", xy, (TOP, T), 2.8, "cut")
        s.rod(f"Винт {i + 1}: головка", xy, (T - (0.9 if xy != HOLE else 1.6), T), 4.9, "cut")


def guide(s, leds=None, z=LED_Z, name="Световод", number="DI8-03"):
    leds = leds or LEDS
    ys = list(leds.values())
    s.part(name, number, "Световод, прозрачный PETG или смола")
    s.box("Световод: планка", (D - 0.8, D - 0.1), (min(ys) - 2.1, max(ys) + 2.1), (z - 1.9, z + 1.9), "new", name)
    for n, y in leds.items():
        s.box(f"Штырь {n}", (D - FRONT, D - 0.8), (y - 1.1, y + 1.1), (z - 1.1, z + 1.1))


def clip(s, span=CLIP_Z, name="Защёлка", number="DI8-04"):
    """Rests with its bumps in the V pockets; pulled down 2.5 mm it bends the arms, which bring it back."""
    z0, z1 = span[0] + 0.2, span[1] - 0.2
    s.part(name, number, "Защёлка DIN-рейки, PETG или PA12")
    s.box("Защёлка: ползун", (2.4, 4.4), (-5.0, 25.0), (z0, z1), "new", name)
    s.box("Защёлка: язык", (0.2, 2.4), (-5.0, YC - 17.5 + 1.8), (z0 + 1.7, z1 - 1.7))
    s.box("Защёлка: под отвёртку", (0.2, 4.4), (-3.4, -1.4), (z0 + 2.4, z1 - 2.4), "cut")
    for i, (z, k) in enumerate(((z0, 1), (z1, -1))):
        a, b = sorted((z + 1.4 * k, z + 2.6 * k))
        s.box(f"Защёлка: прорезь {i + 1}", (2.4, 4.4), (0.5, 17.0), (a, b), "cut")
        c, d = sorted((z, z + 1.4 * k))
        s.box(f"Защёлка: разрез {i + 1}", (2.4, 4.4), (0.5, 2.0), (c, d), "cut")
        s.prism(f"Защёлка: выступ {i + 1}", (2.4, 4.4), (8.6, z), (11.0, z - 1.1 * k), (13.4, z))
    s("solid.chamfer", edges=[[0.2, YC - 15.7, (z0 + z1) / 2]], distance=1.4, body=name, name="Защёлка: заход")


def paint(s):
    for body, color, opacity in (("Корпус", "#e9ebec", 1), ("Крышка", "#dfe2e4", 1), ("Световод", "#bfe6d0", 0.8),
                                 ("Защёлка", "#2b2f33", 1)):
        s("appearance.assign", bodies=[body], color=color, opacity=opacity)


def board_step(out):
    """The board with its parts; two models KiCad does not ship are added in fit()."""
    subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "pcb", "export", "step", "--subst-models", "-f", "-o",
                    str(out), str(HERE.parent / "di-8ch-din.kicad_pcb")], check=True, capture_output=True, timeout=180)


def rail(s, t):
    """35 x 7.5 rail, 20 mm past a housing of width t on both sides."""
    lo, hi = YC - 17.5, YC + 17.5
    s.box("Рейка", (2.7, 3.7), (lo, hi), (-20, t + 20), "new", "Рейка 35x7,5")
    s.box("Рейка: вырез", (2.7, 3.7), (YC - 12.5, YC + 12.5), (-20, t + 20), "cut")
    for k in (-1, 1):
        a, b = sorted((YC + 12.5 * k, YC + 13.5 * k))
        s.box("Рейка: стенка", (-3.8, 3.7), (a, b), (-20, t + 20))
    s.box("Рейка: дно", (-4.8, -3.8), (YC - 13.5, YC + 13.5), (-20, t + 20))


def with_board(src, step, out):
    """Copy of the design with the board, the jack and a rail in place."""
    s = Part()
    s("file.insert_step", path=str(step), translate=[BX - 50, BY + 50, BZ])
    x0, x1, h, _ = CONNECTORS["J5"]
    s.box("RJ45", (BX + x0, BX + x1), (H - 21.4, H), (TOP, TOP + h), "new", "RJ45")
    rail(s, T)
    s("appearance.assign", bodies=["RJ45"], color="#b9bdc1", opacity=1)
    return run(s, src=src, save=out)


PARTS = ["Корпус", "Крышка", "Световод", "Защёлка"]
RAIL = ["Рейка 35x7,5", "Рейка 35x7,5 (1)", "Рейка 35x7,5 (2)"]


def clashes(src, bodies, against="*", move=None):
    """Pairs that overlap, one body from each group; `move` shifts the first group beforehand."""
    steps = [{"command": "solid.move", "params": {"bodies": bodies, "translate": move}}] if move else []
    r = run([*steps, {"command": "inspect.interference", "params": {"bodies": bodies, "against": against}}], src=src)[-1]
    if r["truncated"] or r["unchecked"]:
        raise SystemExit(f"interference check incomplete: {r['unchecked'][:3]}")
    return [(q["a"], q["b"], round(q.get("volume_mm3", q.get("volume", 0)), 2)) for q in r["interferences"]]


def checks(fit):
    """The numbers the design has to meet; returns what fails."""
    bad = []

    def need(what, ok, got):
        if not ok:
            bad.append(f"{what}: {got}")

    bodies = {b["name"]: b for b in run([{"command": "inspect.measure", "params": {}}], src=fit)[0]["bodies"]}
    for name in PARTS:
        need(f"{name} is one closed body", name in bodies and bodies[name]["closed"], bodies.get(name))
    lo, hi = (bodies["Корпус"]["bbox"][k] for k in ("min", "max"))
    size = [hi[0] - lo[0], hi[1] - lo[1], bodies["Крышка"]["bbox"]["max"][2] - lo[2]]
    need("outline 70 x 90 x 23.6", all(abs(a - b) < 0.01 for a, b in zip(size, (D, H, T))), size)
    pcb = next(b["bbox"] for n, b in bodies.items() if n.endswith("_PCB"))
    want = [BX, BY - m.H, BX + m.W, BY]
    got = [*pcb["min"][:2], *pcb["max"][:2]]
    need("board in its seat", all(abs(a - b) < 0.05 for a, b in zip(want, got)), got)
    for ref, name in (("J4", "MC_01x04"), ("J2", "MSTBA_01x02"), ("J1", "MC_01x10")):
        box = next(b["bbox"] for n, b in bodies.items() if n.startswith(name))
        face = H - box["max"][1] if CONNECTORS[ref][3] == "top" else box["min"][1]
        need(f"{ref} flush with the housing", abs(face) < 0.15, face)
        x, _, top = notch(ref, 0)
        need(f"{ref} in its opening", abs(box["min"][0] - x[0]) < 0.05 and abs(box["max"][0] - x[1]) < 0.05
             and box["max"][2] < top + 0.3, box)
    jobs = {"nothing overlaps": (PARTS, "*", None),
            "clip pulled 2.5 mm frees the rail": (["Защёлка"], RAIL, [0, -2.5, 0])}
    with ThreadPoolExecutor(3) as pool:
        for what, got in zip(jobs, pool.map(lambda a: clashes(fit, *a), jobs.values())):
            need(what, not got, got)
        # held: the module cannot leave the rail while the clip is up
        need("clip holds the rail", pool.submit(clashes, fit, RAIL, ["Защёлка"], [-1.2, 0, 0]).result(), "no contact")
        need("hook holds the rail", pool.submit(clashes, fit, RAIL, ["Корпус"], [-1.2, 0, 0]).result(), "no contact")
    return bad


def shot(src, out, *args):
    subprocess.run([CLI, "snapshot", str(src), "--out", str(out), "--no-grid", "--no-axes", "--width", "1100",
                    "--height", "1100", *args], check=True, capture_output=True, timeout=240)


def main():
    s = Part()
    for part in (tray, cover, guide, clip):
        part(s)
    paint(s)
    out, img, prt = HERE / "di-8ch-din.sc", HERE / "img", HERE / "print"
    img.mkdir(exist_ok=True)
    prt.mkdir(exist_ok=True)
    out.unlink(missing_ok=True)
    run(s, save=out)
    step, fit = prt / "board.step", prt / "fit.sc"
    board_step(step)
    fit.unlink(missing_ok=True)
    with_board(out, step, fit)
    bad = checks(fit)
    for line in bad:
        print("FAIL", line)
    def eye(*at, target=(30, 45, 12)):
        return "--camera", json.dumps({"eye": at, "target": target, "up": [0, 1, 0]})

    lid = ("--body", "Крышка:opacity=0")
    pics = {"module.png": (fit, *eye(190, 145, -85)), "below.png": (fit, *eye(190, -75, -85)),
            "open.png": (fit, *eye(130, 130, 165), *lid)}
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda q: shot(q[1][0], img / q[0], *q[1][1:]), pics.items()))
        files = [str(prt / f"{n}.stl") for n in ("tray", "cover", "lightguide", "clip")]
        steps = [{"command": "file.export", "params": {"path": f, "bodies": [b]}} for f, b in zip(files, PARTS)]
        run([*steps, {"command": "file.export_step", "params": {"path": str(prt / "enclosure.step"), "bodies": PARTS}}],
            src=out)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
