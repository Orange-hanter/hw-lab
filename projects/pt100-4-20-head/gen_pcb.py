#!/usr/bin/env python3
"""Generate pt100-4-20-head.kicad_pcb: round board for a form B connection head.

    ../../hw pcb pt100-4-20-head && ../../hw route pt100-4-20-head --pour /IRET --stitch 2.5

Outline 44 mm, two M4 holes 33 mm apart, 7 mm centre hole for the sensor wires (as ABB TTH200,
DS/TTH200-EN rev. E fig. 5). Coordinates below are relative to the centre, y down.
Loop side on top, sensor side at the bottom, U1 between them: pins 7..10 up, 1..4 and 12..14
down. All SMD on top; the terminal pins stick out below, so the board needs 3 mm+ spacers.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kipcb"))
sys.path.insert(0, str(HERE.parent / "pt100-4-20"))
import pcbnew  # noqa: E402
from gen_pcb import netclasses  # noqa: E402
from kipcb import Board, Rect  # noqa: E402

R = 22.0
HOLE_X = 16.5
CENTRE_R = 3.5

PLACE = {            # ref: (x, y, rotation)
    "J1": (2.25, -16.3, 180), "J2": (4.75, 15.2, 180),
    "D1": (-10.6, -12.0, 0), "D2": (-9.4, -6.2, 0), "D3": (0.0, -9.6, 0), "R10": (0.0, -6.5, 0),
    "Q1": (11.6, -10.0, 0), "U1": (8.2, 2.6, 180), "C1": (8.2, -3.6, 0),
}
# vertical 0603: ref: (x, y, net, anchor) - the pad on `net` goes to the anchor's side
SMALL = {
    "R7": (-9.6, 7.6, "/RTD3", ("J2", "3")), "C2": (-7.8, 7.6, "/RTD3", ("J2", "3")),
    "C3": (-1.9, 7.6, "/VIN_P", ("U1", "13")), "R8": (-0.2, 7.6, "/VIN_P", ("U1", "13")),
    "R2": (1.5, 7.6, "/VLIN", ("U1", "12")), "R1": (3.25, 7.6, "/VLIN", ("U1", "12")),
    "R3": (9.2, 9.8, "/RTD1_IR1", ("U1", "1")), "R4": (10.9, 9.8, "/RTD1_IR1", ("U1", "1")),
    "R9": (12.6, 9.8, "/VIN_N", ("U1", "2")), "C4": (14.3, 9.8, "/VIN_N", ("U1", "2")),
    "R5": (13.2, 6.4, "/RG_A", ("U1", "4")), "R6": (14.9, 6.4, "/RG_A", ("U1", "4")),
}
REFS = {             # reference text positions that differ from the footprint's own
    "J1": (-8.0, -17.3), "J2": (-10.2, 14.6), "D1": (-14.4, -8.6), "D2": (-4.6, -3.0),
    "D3": (-4.6, -9.6), "R10": (-3.6, -6.5), "Q1": (14.6, -14.2), "U1": (8.2, 2.6),
    "C1": (5.3, -3.6), "Q2": (-4.7, 5.0),
}


def main() -> int:
    netclasses(HERE / f"{HERE.name}.kicad_pro", loop=("/V_BR",))
    b = Board(HERE, HERE.name)
    b.setup(layers=2)

    def c(x, y):
        return x + R, y + R

    b.outline_circle(*c(0, 0), R)
    b.outline_circle(*c(0, 0), CENTRE_R, hole=True)
    for i, x in enumerate((-HOLE_X, HOLE_X)):
        b.hole(*c(x, 0), f"H{i + 1}", "MountingHole:MountingHole_4.3mm_M4", value="M4", clear=4.5)
    for ref, (x, y, rot) in PLACE.items():
        b.put(ref, *c(x, y), rot)
    b.put("Q2", *c(-4.7, 7.6), 180)
    for ref, (x, y, net, anc) in SMALL.items():
        pin = next(q for q in ("1", "2") if b.pin_net[(ref, q)] == net)
        ax, ay = b.pad(*anc)

        def dist(rot):
            b.put(ref, *c(x, y), rot)
            px, py = b.pad(ref, pin)
            return (px - ax) ** 2 + (py - ay) ** 2
        b.put(ref, *c(x, y), min((90, 270), key=dist))
    left = [r for r in b.comps if r not in b.placed]
    bad = [o for o in b.overlaps() if not o.endswith("/hole")]     # holes: DRC checks the circle
    if left or bad:
        raise SystemExit(f"NOT PLACED: {left} OVERLAP: {bad}")

    # Q1 collector heatsink: V+ on both layers, the fill is clipped by the round edge
    heat = Rect(*c(5.0, -21.5), *c(21.5, -5.2))
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        b.rect_zone("/V+", layer, heat, priority=5, name=f"V+_heat_{layer}")
    qx, qy = b.pad("Q1", "4")
    for dx, dy in ((0.0, -3.2), (1.2, -2.6), (0.0, 3.2), (1.2, 2.6), (-3.0, -5.0), (-5.0, -5.0)):
        b.via("/V+", qx + dx, qy + dy)

    for ref, fp in b.fps.items():
        fp.Value().SetVisible(False)
        t = fp.Reference()
        t.SetVisible(not ref.startswith("H") and ref not in ("R5", "R6"))
        t.SetTextSize(pcbnew.VECTOR2I(800_000, 800_000))
        t.SetTextThickness(120_000)
        if ref in SMALL:
            x, y = SMALL[ref][:2]
            t.SetPosition(b.P(*c(x, y + 2.25)))
            t.SetTextAngleDegrees(0)
        elif ref in REFS:
            t.SetPosition(b.P(*c(*REFS[ref])))
            t.SetTextAngleDegrees(0)
    for s, x, y, size in (("R5 R6", 18.0, 6.4, 0.8), ("1", 10.0, 15.2, 0.9), ("3", -9.4, 12.6, 0.9),
                          ("Pt100", 0.0, 20.6, 0.8), ("4-20mA", 9.2, -17.4, 0.8)):
        b.text(s, *c(x, y), size)
    for s, y in (("pt100-4-20-head rev A", -9.0), ("-50..+150 C  24V", -7.4),
                 ("SPACERS 3mm MIN", 7.4)):
        b.text(s, *c(0, y), 0.9, layer=pcbnew.B_SilkS)
    for t in b.b.GetDrawings():
        if t.GetLayer() == pcbnew.B_SilkS and hasattr(t, "SetMirrored"):
            t.SetMirrored(True)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
