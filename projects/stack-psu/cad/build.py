"""Enclosure of the stack for a 35 mm DIN rail: python3 cad/build.py [modules, 1-4]   (SolidCraft CLI, macOS)

The supply board lies in the tray, every module brings its own frame, so the housing grows by 16.84 mm a module:
  Поддон       supply board, rail clip
  Рамка П      frame of the first module: closes the openings of the supply board
  Рамка М      frame of every next module: closes the openings of a module
  Крышка       closes the last module
  Световод     one for the supply board, one per module
  Защёлка      the clip of ../../di-8ch-din, in the tray and in the last frame
Two columns of M2.5 standoffs through the boards hold everything between the tray and the cover.

X from the rail to the front, Y up, Z across the stack, 0 on the outer face of the tray. Shared shapes come from
../../di-8ch-din/cad/build.py, board positions from ../bus.py. Writes stack.sc, print/* (releases, not git) and
img/*.png, then checks the fit against the STEP models of both boards and a 35 x 7.5 rail.
"""
import importlib.util
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECTS = HERE.parent.parent
_spec = importlib.util.spec_from_file_location("din_case", PROJECTS / "di-8ch-din" / "cad" / "build.py")
din = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(din)
sys.path.insert(0, str(HERE.parent))
import bus  # noqa: E402

D, H, SIDE, WALL, FRONT, BACK = din.D, din.H, din.SIDE, din.WALL, din.FRONT, din.BACK
BX, BY, BZ, TOP, GAP = din.BX, din.BY, din.BZ, din.TOP, din.GAP
STEP = bus.GAP + 1.6                # board to board, bottom faces
SPLIT = 18.4                        # top of the tray; above U7 of the supply, below the supports of the next board
LID = 17.4                          # outer face of the cover above the last board
COLUMN = 10.0                       # last standoff
HOLES = [(BX + x, BY - y) for x, y in bus.HOLES]
SNAPS = [(12.0, 20.0), (76.0, 84.0)]            # clear of C5 and C6 of the supply
RIBS = ((8.0, 26.0), (40.0, 84.0))
CLIP = (6.2, 16.6)                  # channel in the tray
CLIP_UP = SPLIT + 3.22 - STEP       # the same channel in a frame, from the board level
# connector: x range on the board, top above the board, edge
SUPPLY = {"J1": (16.3, 33.54, 8.7, "top")}
MODULE = {k: v for k, v in din.CONNECTORS.items() if k != "J2"}
SUPPLY_LEDS = {n: BY - y for n, y in (("24V", 12.8), ("5V", 54.0), ("3V3", 58.0), ("ALM", 62.0))}
VENTS = {"supply": {"top": (48.0, 65.0), "bottom": (13.0, 65.0)}, "module": {"top": (29.0, 46.5)}}


def level(k):
    """Shift of board k: 0 = supply, 1... = modules."""
    return k * STEP


def split(k):
    return SPLIT + level(k)


def wall(edge):
    return (H - WALL, H) if edge == "top" else (0.0, WALL)


def notch(c, gap):
    x0, x1, h, edge = c
    return (BX + x0 - gap, BX + x1 + gap), wall(edge), TOP + h


def seat(s, k):
    """Supports and stops of board k, its openings, windows, vents and the slots for the hooks of the part above."""
    z0, z1, up = (SIDE if k == 0 else split(k - 1)), split(k), level(k)
    sink = 0.0 if k == 0 else 0.2   # the standoffs set the height of a module, the frame only guides it
    for i, y in enumerate(RIBS):
        s.box(f"Упор у рейки {i + 1}", (BACK, BX - 0.2), y, (z0, z1))
    for i, y in enumerate((RIBS[0], (RIBS[1][0], HOLES[1][1] - 4), (HOLES[1][1] + 4, RIBS[1][1]))):     # past the standoff
        s.box(f"Опора у рейки {i + 1}", (BACK, BX + 0.8), y, (z0, BZ + up - sink))
    s.box("Опора спереди", (BX + bus.W - 0.9, D - FRONT), (6.0, 84.0), (z0, BZ + up - sink))
    for ref, c in (SUPPLY if k == 0 else MODULE).items():
        x, y, _ = notch(c, GAP)
        s.box(f"Проём {ref}", x, y, (TOP + up - GAP, z1), "cut")
    for edge, (x0, x1) in VENTS["supply" if k == 0 else "module"].items():
        x = x0
        while x + 1.6 <= x1:
            s.box(f"Щель {edge} {x:.1f}", (x, x + 1.6), wall(edge), (TOP + up + 1.0, z1 - 2.5), "cut")
            x += 3.4
    for i, y in enumerate(SNAPS):
        s.box(f"Паз защёлки {i + 1}", (D - FRONT, D - FRONT + 0.7), y, (z1 - 4.0, z1 - 2.4), "cut")


def joint(s, k):
    """Underside of a part that stands on level k: tongues, hooks, tabs in the openings below."""
    z, up = split(k), level(k)
    below = SUPPLY if k == 0 else MODULE
    s.box("Шип спереди: связь", (D - FRONT - 0.9, D - FRONT + 0.2), (22.0, 74.0), (z, z + 0.8))
    s.box("Шип спереди", (D - FRONT - 0.9, D - FRONT - 0.1), (22.0, 74.0), (z - 1.5, z + 0.8))
    for edge, y, link in (("top", (H - WALL - 0.9, H - WALL - 0.1), (H - WALL - 0.9, H - WALL + 0.2)),
                          ("bottom", (WALL + 0.1, WALL + 0.9), (WALL - 0.2, WALL + 0.9))):
        taken = sorted((BX + c[0] - 1, BX + c[1] + 1) for c in below.values() if c[3] == edge)
        x = 12.0
        for a, b in [*taken, (65.5, 99.0)]:
            if a - x > 4:
                s.box(f"Шип {edge} {x:.0f}: связь", (x, a), link, (z, z + 0.8))
                s.box(f"Шип {edge} {x:.0f}", (x, a), y, (z - 1.5, z + 0.8))
            x = b
    for i, (a, b) in enumerate(SNAPS):
        s.box(f"Крюк {i + 1}: связь", (D - FRONT - 1.3, D - FRONT + 0.2), (a + 0.3, b - 0.3), (z, z + 1.2))
        s.box(f"Крюк {i + 1}", (D - FRONT - 1.3, D - FRONT - 0.1), (a + 0.3, b - 0.3), (z - 4.4, z + 1.2))
        s.box(f"Зуб {i + 1}", (D - FRONT - 0.2, D - FRONT + 0.45), (a + 0.3, b - 0.3), (z - 3.8, z - 2.8))
    for ref, c in below.items():
        x, y, top = notch(c, 0.1)
        top += up + 0.4
        if top < z:
            s.box(f"Язычок {ref}", x, y, (top, z + 0.2))
        else:                       # RJ45 is taller than the level
            s.box(f"Вырез {ref}", notch(c, GAP)[0], y, (z, top), "cut")


def shell(s, name, number, desc, z0, z1, floor=None, roof=None):
    """Outer block with its cavity and the rail slot."""
    s.part(name, number, desc)
    s.box(f"{name}: блок", (0, D), (0, H), (z0, z1), "new", name)
    s("solid.fillet", edges=[[D, y, (z0 + z1) / 2] for y in (0, H)], radius=1.5, body=name, name=f"{name}: углы R1,5")
    s.box(f"{name}: полость", (BACK, D - FRONT), (WALL, H - WALL), (floor or z0, roof or z1), "cut")
    din.rail_slot(s, (z0, z1))


def tray(s):
    shell(s, "Поддон", "STK-01", "Поддон платы питания, PETG или PA12", 0, split(0), floor=SIDE)
    din.clip_channel(s, CLIP)
    for i, xy in enumerate(HOLES):
        s.rod(f"Стойка {i + 1}", xy, (SIDE, 3.8), 8.0)
        s.rod(f"Стойка {i + 1}: верх", xy, (3.8, BZ), 6.0)
    seat(s, 0)
    for i, xy in enumerate(HOLES):
        s.rod(f"Винт {i + 1}: проход", xy, (0, BZ), 2.8, "cut")
        s.rod(f"Винт {i + 1}: головка", xy, (0, 2.2), 5.2, "cut")
    z = TOP + 0.5
    din.windows(s, SUPPLY_LEDS, z)
    din.lettering(s, [(n, y - 1.0, z + 2.8, 2.0, "right") for n, y in SUPPLY_LEDS.items()] +
                  [("PSU", 17.0, split(0) - 1.5, 3.0, "left"), ("10-30V DC", 12.0, split(0) - 1.5, 1.8, "left")])


def frame(s, k):
    kind, number = ("П", "STK-02") if k == 1 else ("М", "STK-03")
    shell(s, f"Рамка {k}", number, f"Рамка {kind}, PETG или PA12", split(k - 1), split(k))
    din.clip_channel(s, [z + level(k) for z in (CLIP_UP, CLIP_UP + CLIP[1] - CLIP[0])])
    joint(s, k - 1)
    seat(s, k)
    z = TOP + level(k) + 0.5
    din.windows(s, din.LEDS, z)
    din.button(s, TOP + level(k))
    din.lettering(s, [(n, y - 1.0, z + 2.8, 2.0, "right") for n, y in din.LEDS.items()] +
                  [("DI-8CH", 19.5, split(k) - 1.5, 2.6, "left")])


def cover(s, n):
    board = TOP + level(n)
    shell(s, "Крышка", "STK-04", "Крышка, PETG или PA12", split(n), board + LID, roof=board + LID - SIDE)
    joint(s, n)
    for i, xy in enumerate(HOLES):
        s.rod(f"Бобышка {i + 1}", xy, (board + COLUMN + 0.2, board + LID - 1), 6.0)
        s.rod(f"Бобышка {i + 1}: верх", xy, (board + LID - 4.0, board + LID - 1), 8.0)
        s.rod(f"Винт {i + 1}: проход", xy, (board, board + LID), 2.8, "cut")
        s.rod(f"Винт {i + 1}: головка", xy, (board + LID - 2.2, board + LID), 5.2, "cut")


def parts(n):
    """Everything printed for n modules: body -> (file, colour)."""
    out = {"Поддон": ("tray", "#e9ebec"), "Световод 0": ("lightguide-supply", "#bfe6d0"), "Защёлка": ("clip", "#2b2f33")}
    for k in range(1, n + 1):
        out[f"Рамка {k}"] = ({1: "frame-first", 2: "frame-next"}.get(k), "#dfe2e4" if k % 2 else "#e9ebec")
        out[f"Световод {k}"] = ("lightguide-module" if k == 1 else None, "#bfe6d0")
    out["Крышка"] = ("cover", "#e9ebec" if n % 2 == 0 else "#dfe2e4")
    out["Защёлка 2"] = (None, "#2b2f33")
    return out


def design(n):
    s = din.Part()
    tray(s)
    din.guide(s, SUPPLY_LEDS, TOP + 0.5, "Световод 0", "STK-05")
    din.clip(s, CLIP, "Защёлка", "DI8-04")
    for k in range(1, n + 1):
        frame(s, k)
        din.guide(s, None, TOP + level(k) + 0.5, f"Световод {k}", "DI8-03")
    cover(s, n)
    din.clip(s, [z + level(n) for z in (CLIP_UP, CLIP_UP + CLIP[1] - CLIP[0])], "Защёлка 2", "DI8-04")
    for body, (_, color) in parts(n).items():
        s("appearance.assign", bodies=[body], color=color, opacity=0.8 if "Световод" in body else 1)
    return s


def board_step(project, out):
    """Board with its parts. kicad-cli returns 2 when a part has no model, with_boards() adds those."""
    out.unlink(missing_ok=True)
    r = subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "pcb", "export", "step", "--subst-models", "-f", "-o",
                    str(out), str(PROJECTS / project / f"{project}.kicad_pcb")], capture_output=True, text=True,
                       timeout=180)
    if r.returncode not in (0, 2) or not out.exists():
        raise SystemExit(f"{project}: no STEP model: {r.stderr[-500:]}")


def with_boards(src, steps, out, n):
    """Copy of the design with the boards, the parts KiCad has no model of, the standoffs and a rail."""
    s = din.Part()
    for k in range(n + 1):
        s("file.insert_step", path=str(steps[min(k, 1)]), translate=[BX - 50, BY + 50, BZ + level(k)])
        top = TOP + level(k)
        if k:
            x0, x1, h, _ = MODULE["J5"]
            s.box(f"RJ45 {k}", (BX + x0, BX + x1), (H - 21.4, H), (top, top + h), "new", f"RJ45 {k}")
            s("appearance.assign", bodies=[f"RJ45 {k}"], color="#b9bdc1", opacity=1)
        else:
            s.box("U7", (BX + 32 - 12.7, BX + 32 + 12.7), (BY - 32 - 12.7, BY - 32 + 12.7), (top, top + 11.5), "new", "U7")
        x, y = bus.contact(2)
        s.box(f"Гнездо {k}", (BX + x - 1.27, BX + x + 3.81), (BY - y - 24.13, BY - y + 1.27), (top + 9, top + 11.05), "new",
              f"Гнездо {k}")
        for i, (hx, hy) in enumerate(HOLES):
            name = f"Стойка {k}.{i + 1}"
            s("solid.cylinder", base=[hx, hy, top], height=bus.GAP if k < n else COLUMN, diameter=5.8, operation="new",
              name=name, body_name=name)
            s("appearance.assign", bodies=[name], color="#c9a94f", opacity=1)
    din.rail(s, TOP + level(n) + LID)
    return din.run(s, src=src, save=out)


def checks(fit, n):
    """The numbers the design has to meet; returns what fails."""
    bad = []

    def need(what, ok, got):
        if not ok:
            bad.append(f"{what}: {got}")

    found = din.run([{"command": "inspect.measure", "params": {}}], src=fit)[0]["bodies"]
    bodies = {b["name"]: b for b in found}
    need("body names differ", len(bodies) == len(found), len(found) - len(bodies))
    for name in parts(n):
        need(f"{name} is one closed body", name in bodies and bodies[name]["closed"], bodies.get(name))
    boards = sorted((b["bbox"] for name, b in bodies.items() if "_PCB" in name), key=lambda b: b["min"][2])
    need("number of boards", len(boards) == n + 1, len(boards))
    for k, b in enumerate(boards):
        want, got = [BX, BY - bus.H, BZ + level(k), BX + bus.W, BY], [*b["min"], *b["max"][:2]]
        need(f"board {k} in its seat", all(abs(p - q) < 0.05 for p, q in zip(want, got)), got)
    for prefix, c, levels in (("MSTBA_01x03", SUPPLY["J1"], [0]), ("MC_01x04", MODULE["J4"], range(1, n + 1)),
                              ("MC_01x10", MODULE["J1"], range(1, n + 1))):
        got = sorted((b["bbox"] for name, b in bodies.items() if name.startswith(prefix)), key=lambda b: b["min"][2])
        need(f"number of {prefix}", len(got) == len(levels), len(got))
        x, _, top = notch(c, 0)
        for k, b in zip(levels, got):
            face = H - b["max"][1] if c[3] == "top" else b["min"][1]
            need(f"{prefix} {k} flush with the housing", abs(face) < 0.15, face)
            need(f"{prefix} {k} in its opening", abs(b["min"][0] - x[0]) < 0.05 and abs(b["max"][0] - x[1]) < 0.05
                 and b["max"][2] < top + level(k) + 0.3, b)
    printed = list(parts(n))
    clips = ["Защёлка", "Защёлка 2"]
    tall = ["U7", *(f"RJ45 {k}" for k in range(1, n + 1))]
    jobs = {"nothing overlaps": (printed, "*", None),
            "tall parts clear the next board": (tall, "*", None),
            "clips pulled 2.5 mm free the rail": (clips, din.RAIL, [0, -2.5, 0]),
            **{f"clip {i + 1} holds the rail": (din.RAIL, [c], [-1.2, 0, 0]) for i, c in enumerate(clips)},
            "hook holds the rail": (din.RAIL, ["Поддон"], [-1.2, 0, 0])}
    with ThreadPoolExecutor(3) as pool:
        for what, got in zip(jobs, pool.map(lambda a: din.clashes(fit, *a), jobs.values())):
            need(what, bool(got) == ("holds" in what), got or "no contact")
    return bad


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    if not 1 <= n <= 4:
        raise SystemExit("modules: 1 to 4")
    out, img, prt = HERE / "stack.sc", HERE / "img", HERE / "print"
    img.mkdir(exist_ok=True)
    prt.mkdir(exist_ok=True)
    fit, steps = prt / "fit.sc", [prt / "supply-board.step", prt / "module-board.step"]
    out.unlink(missing_ok=True)
    fit.unlink(missing_ok=True)
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(board_step, b, f) for b, f in zip(("stack-psu", "di-8ch-stack"), steps)]
        jobs.append(pool.submit(din.run, design(n), save=out))
        for j in jobs:
            j.result()
    with_boards(out, steps, fit, n)
    bad = checks(fit, n)
    for line in bad:
        print("FAIL", line)
    mid = (TOP + level(n) + LID) / 2

    def eye(x, y, z):
        return "--camera", json.dumps({"eye": [x, y, mid + z], "target": [30, 45, mid], "up": [0, 1, 0]})

    hidden = [a for b in ("Крышка", *(f"Рамка {k}" for k in range(1, n + 1))) for a in ("--body", f"{b}:opacity=0")]
    pics = {"stack.png": (fit, *eye(215, 150, -95)), "below.png": (fit, *eye(215, -85, -95)),
            "open.png": (fit, *eye(150, 125, 190), *hidden)}
    files = {prt / f"{f}.stl": b for b, (f, _) in parts(n).items() if f}
    export = [{"command": "file.export", "params": {"path": str(f), "bodies": [b]}} for f, b in files.items()]
    export.append({"command": "file.export_step", "params": {"path": str(prt / "enclosure.step"), "bodies": list(parts(n))}})
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda q: din.shot(q[1][0], img / q[0], *q[1][1:]), pics.items()))
        din.run(export, src=out)
    print(f"{n} module(s): {TOP + level(n) + LID:.1f} mm wide, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
