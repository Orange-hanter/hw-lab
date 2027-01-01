#!/usr/bin/env python3
"""Generate robodog-foot.kicad_pcb with tools/kipcb: outline with a slot, placement, tracks. One layer of copper, the other side lies on the shank.

    ../../hw pcb robodog-foot

Size and the place of the sensor from ../robodog/mech/dims.py. The open slot at the top lets the board move along the guide for the adjustment.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tools/kipcb"), str(HERE.parent / "robodog/mech")]
from dims import CLAMP_WIRES, FOOT_PCB, PCB_SLOT, PCB_V0, SENSOR_V  # noqa: E402
import pcbnew  # noqa: E402
from kipcb import Board, mm  # noqa: E402

W, H, THICK = FOOT_PCB
TOP = PCB_V0 + H                                 # upper edge, V of the foot frame
SLOT_W, SLOT_V = PCB_SLOT

b = Board(HERE, HERE.name)
b.setup(2)
b.b.GetDesignSettings().SetBoardThickness(mm(THICK))
l, r, deep = (W - SLOT_W) / 2, (W + SLOT_W) / 2, TOP - SLOT_V
pts = [(0, 0), (l, 0), (l, deep), (r, deep), (r, 0), (W, 0), (W, H), (0, H)]
for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
    s = pcbnew.PCB_SHAPE(b.b)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(b.P(x0, y0))
    s.SetEnd(b.P(x1, y1))
    s.SetLayer(pcbnew.Edge_Cuts)
    s.SetWidth(mm(0.1))
    b.b.Add(s)
b.put("U1", W / 2, TOP - SENSOR_V)
wires = [W / 2 + u for u in (CLAMP_WIRES[0], CLAMP_WIRES[1], CLAMP_WIRES[3])]
y = deep + 1.2
for i, x in enumerate(wires):
    b.put(f"W{i + 1}", x, y)
led, vcc, out = wires
ax, ay = W / 2 - 2.45, TOP - SENSOR_V - 1.4      # pads 1 and 3 up, 2 and 4 down; the library pads have two pieces
cx, ky = W / 2 + 2.45, TOP - SENSOR_V + 1.4
b.track("/LED_K", [(led, y), (led, y + 1.2), (0.85, y + 1.5), (0.85, ky), (ax, ky)], 0.3)
b.track("/OUT", [(out, y), (out, y + 1.2), (W - 0.85, y + 1.5), (W - 0.85, ky), (cx, ky)], 0.3)
b.track("/+3V3", [(vcc, y), (vcc, ay), (ax, ay), (cx, ay)], 0.3)
for name, x in (("LED", led + 0.35), ("3V3", vcc + 0.9), ("OUT", out - 0.35)):
    b.text(name, x, y + 1.95, 0.8)
for i in range(3):
    b.fps[f"W{i + 1}"].Reference().SetVisible(False)
    b.fps[f"W{i + 1}"].SetExcludedFromBOM(True)
b.fps["U1"].Reference().SetPosition(b.P(W / 2, TOP - SENSOR_V + 3))
b.fps["U1"].Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
b.fill_and_save()
