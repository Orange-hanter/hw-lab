#!/usr/bin/env python3
"""Generate pt100-4-20-mcu.kicad_pcb: round board for a form B connection head, digital version.

    ../../hw pcb pt100-4-20-mcu && ../../hw route pt100-4-20-mcu --pour /IRET --stitch 2.5

Mechanics and loop side as pt100-4-20-head (44 mm, 2 x M4 at 33 mm, 7 mm centre hole). Coordinates
are relative to the centre, y down. ADC left of the centre hole with its analog pins towards J2.
Sensor parts between the hole and J2, MCU bottom left, PWM filter bottom right below U1.
4 layers: In1 IRET plane, In2 +5V plane. Small parts have no reference on the silkscreen (no
room): use the F.Fab layer or the placement file.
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
    "J1": (2.25, -16.3, 180), "J2": (4.75, 15.5, 180), "J3": (-16.3, -10.2, 0),
    "D1": (-9.6, -12.6, 0), "D2": (-8.7, -6.4, 0), "D3": (0.0, -9.6, 0), "R10": (0.0, -6.5, 0),
    "Q1": (11.6, -10.0, 0), "C1": (8.2, -4.2, 0),
    "U1": (8.2, 0.0, 180), "U2": (-8.0, 0.1, 0), "U3": (-12.7, 9.3, 0), "U4": (11.0, 14.0, 180),
    "D4": (4.0, 8.95, 0), "D5": (0.0, 8.95, 0), "D6": (-4.0, 8.95, 0),
    "C3": (-10.0, 4.0, 0), "C5": (-11.5, 13.9, 0), "C14": (-14.7, 13.9, 0),
}
# vertical 0603/0805: ref: (x, y, net, anchor) - the pad on `net` goes to the anchor's side
Y1, Y2 = 5.6, 6.3
SMALL = {
    "C4": (-7.3, Y1, "/+5V", ("U2", "12")),
    "C13": (-5.5, Y1, "/REFP", ("U2", "9")), "R13": (-3.75, Y1, "/REFP", ("U2", "9")),
    "C10": (-2.0, Y1, "/AIN0", ("U2", "11")), "R7": (-0.25, Y1, "/AIN0", ("U2", "11")),
    "R8": (1.5, Y1, "/AIN1", ("U2", "10")), "R11": (3.25, Y1, "/RTD2", ("J2", "2")),
    "R12": (5.0, Y1, "/RTD1", ("J2", "1")), "C11": (6.75, Y1, "/AIN0", ("U2", "11")),
    "R9": (-6.95, 8.95, "/RTD3", ("J2", "3")), "C12": (6.95, 8.95, "/AIN1", ("U2", "10")),
    "R1": (8.6, Y2, "/VREG", ("U1", "8")), "C2": (10.6, Y2, "/+5V", ("U1", "8")),
    "C6": (12.6, Y2, "/VREF", ("U1", "1")), "C7": (14.35, Y2, "/VREF", ("U1", "1")),
    "R2": (16.1, Y2, "/VREF_Z", ("C7", "1")), "R6": (17.85, Y2, "/IRET", ("C7", "1")),
    "R5": (9.6, 9.8, "/IIN", ("U1", "2")), "C9": (11.15, 9.8, "/FILT2", ("U1", "2")),
    "R4": (12.9, 9.8, "/FILT2", ("U1", "2")), "C8": (14.65, 9.8, "/FILT1", ("U4", "4")),
    "R3": (16.4, 9.8, "/PWM_REF", ("U4", "4")),
    "R14": (-17.6, 6.6, "/BOOT0", ("U3", "5")),
}
REFS = {             # reference text positions
    "J1": (-8.0, -17.3), "J2": (-9.6, 18.0), "J3": (-15.7, -11.8), "D1": (-10.0, -15.6),
    "D2": (-3.7, -4.0), "D3": (-4.6, -9.6), "R10": (-3.6, -6.5), "Q1": (14.6, -14.2),
    "U1": (8.2, 0.0), "U2": (-8.0, 0.1), "U3": (-12.7, 9.3), "U4": (14.2, 14.0),
    "C1": (5.3, -4.2),
}


def main() -> int:
    netclasses(HERE / f"{HERE.name}.kicad_pro", loop=("/V_BR",), width=0.2)
    b = Board(HERE, HERE.name)
    b.setup(layers=4)
    for ly in (pcbnew.In1_Cu, pcbnew.In2_Cu):
        b.b.SetLayerType(ly, pcbnew.LT_POWER)

    def c(x, y):
        return x + R, y + R

    b.outline_circle(*c(0, 0), R)
    b.outline_circle(*c(0, 0), CENTRE_R, hole=True)
    for i, x in enumerate((-HOLE_X, HOLE_X)):
        b.hole(*c(x, 0), f"H{i + 1}", "MountingHole:MountingHole_4.3mm_M4", value="M4", clear=4.5)
    for ref, (x, y, rot) in PLACE.items():
        b.put(ref, *c(x, y), rot)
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
        for o in {r for o in bad for r in o.split("/")}:
            q = b.placed[o]
            print(o, *(round(v - R, 2) for v in (q.x0, q.y0, q.x1, q.y1)))
        raise SystemExit(f"NOT PLACED: {left} OVERLAP: {bad}")

    full = Rect(0.6, 0.6, 2 * R - 0.6, 2 * R - 0.6)
    b.rect_zone("/IRET", pcbnew.In1_Cu, full, name="IRET_In1")
    b.rect_zone("/+5V", pcbnew.In2_Cu, full, name="+5V_In2")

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
        t.SetVisible(ref in REFS)
        t.SetTextSize(pcbnew.VECTOR2I(800_000, 800_000))
        t.SetTextThickness(120_000)
        if ref in REFS:
            t.SetPosition(b.P(*c(*REFS[ref])))
            t.SetTextAngleDegrees(0)
    for s, x, y, size in (("1", 10.0, 17.2, 0.9), ("3", -9.0, 16.2, 0.9), ("Pt100", 0.0, 20.6, 0.8),
                          ("4-20mA", 9.2, -17.4, 0.8)):
        b.text(s, *c(x, y), size)
    for s, y in (("pt100-4-20-mcu rev A", -9.0), ("PROGRAM: ISOLATED ADAPTER", -7.4),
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
