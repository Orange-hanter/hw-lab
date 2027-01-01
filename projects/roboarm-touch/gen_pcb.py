#!/usr/bin/env python3
"""Generate roboarm-touch.kicad_pcb with tools/kipcb: placement, tracks, ground on both sides.

    ../../hw pcb roboarm-touch

Size from ../roboarm/mech/dims.py (TOUCH["board"]): the board lies in the pocket of a finger, chip to the pad, wires at the upper edge.
The Hall element, not the package, stands in the middle of the board: TMAG5273 datasheet, figure 6-2.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tools/kipcb"), str(HERE.parent / "roboarm/mech")]
from dims import TOUCH  # noqa: E402
import pcbnew  # noqa: E402
from kipcb import Board, Rect, mm  # noqa: E402

W, H, THICK = TOUCH["board"]
HALL = (0.68 - 1.6 / 2, 1.85 - 2.9 / 2)          # from the middle of the package, pin 1 up left
F, B_ = pcbnew.F_Cu, pcbnew.B_Cu

b = Board(HERE, HERE.name)
b.setup(2)
b.b.GetDesignSettings().SetBoardThickness(mm(THICK))
b.outline(W, H, edge=0.5)
b.put("U1", W / 2 - HALL[0], H / 2 - HALL[1])
b.put("C1", 10.8, 6.4, 270)
for i, x in enumerate((3.2, 5.7, 8.3, 10.8)):
    b.put(f"W{i + 1}", x, 1.6)
up = lambda ref, n="1": b.pad(ref, n)  # noqa: E731
scl, sda, vcc = b.pad("U1", "1"), b.pad("U1", "6"), b.pad("U1", "4")
cap = {b.pin_net[("C1", n)]: b.pad("C1", n) for n in ("1", "2")}
b.track("/SCL", [up("W1"), (up("W1")[0], scl[1]), scl], 0.25)
b.track("/SDA", [up("W3"), (up("W3")[0], sda[1]), sda], 0.25)
c = cap["/+3V3"]
b.track("/+3V3", [up("W4"), c, vcc], 0.35)
for ref, n, dx, dy in (("W2", "1", -1.2, 0.0), ("U1", "2", -1.3, 0.0), ("U1", "3", -1.3, 0.0)):
    x, y = b.pad(ref, n)
    b.track("/GND", [(x, y), (x + dx, y + dy)], 0.25)
    b.via("/GND", x + dx, y + dy)
g = cap["/GND"]
b.track("/GND", [g, (g[0], g[1] + 1.3)], 0.35)
b.via("/GND", g[0], g[1] + 1.3)
for layer in (F, B_):
    b.rect_zone("/GND", layer, Rect(0.5, 0.5, W - 0.5, H - 0.5), solid=False, clearance=0.3)
for i, name in enumerate(("SCL", "GND", "SDA", "3V3")):
    b.text(name, up(f"W{i + 1}")[0], 3.4, 0.8, pcbnew.B_SilkS)
    b.fps[f"W{i + 1}"].Reference().SetVisible(False)
    b.fps[f"W{i + 1}"].SetExcludedFromBOM(True)
for d in b.b.GetDrawings():
    if d.GetLayer() == pcbnew.B_SilkS:
        d.SetMirrored(True)
b.fps["U1"].Reference().SetPosition(b.P(4.2, 7.6))
b.fps["C1"].Reference().SetPosition(b.P(8.6, 8.6))
b.fps["C1"].Reference().SetTextAngleDegrees(0)
b.fill_and_save()
