#!/usr/bin/env python3
"""Generate pt100-4-20.kicad_pcb (placement, V+ copper) with tools/kipcb.

    ../../hw pcb pt100-4-20 && ../../hw route pt100-4-20 --pour /IRET --stitch 2.5

2 layers, all SMD on top. Sensor side left, loop side right, U1 between them lying on its
side so that pins 1/14 (sensor) face J2 and pins 7..10 (loop) face J1 and Q1.
Layout rules (SBOS061D 7.3.1): C1 at pins 10/7, RG traces short, Q1 heat away from the
precision resistors. IRET is the transmitter's local ground: poured on both layers.
Q1's collector (V+) copper on both layers, joined with vias, is its heatsink.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kipcb"))
import pcbnew  # noqa: E402
from kipcb import Board, Rect  # noqa: E402

W, H = 54.0, 34.0
BOARD = Rect(0, 0, W, H)


def netclasses(pro: Path, loop: tuple = (), width: float = 0.25):
    d = json.loads(pro.read_text())
    ns = d["net_settings"]
    base = ns["classes"][0]
    ns["classes"] = []
    for i, (name, tw) in enumerate((("Default", width), ("Loop", 0.5), ("Sense", 0.4))):
        c = dict(base)
        c.update(name=name, track_width=tw, clearance=0.2, via_diameter=0.6, via_drill=0.3,
                 microvia_diameter=0.3, microvia_drill=0.1, diff_pair_width=0.2,
                 diff_pair_gap=0.25, diff_pair_via_gap=0.25, wire_width=6, bus_width=12,
                 line_style=0, priority=-1 if name == "Default" else i)
        ns["classes"].append(c)
    ns["netclass_patterns"] = [{"netclass": "Loop", "pattern": p}
                               for p in ("/V+", "/IO", "/LOOP_*", "/Q1_E", *loop)]
    # copper in the sensor leads adds to RTD and RZ: 50 mOhm is 0.13 C
    ns["netclass_patterns"] += [{"netclass": "Sense", "pattern": p}
                                for p in ("/RTD1", "/RTD2", "/RTD3")]
    pro.write_text(json.dumps(d, indent=2) + "\n")


def main() -> int:
    netclasses(HERE / f"{HERE.name}.kicad_pro")
    b = Board(HERE, HERE.name)
    b.setup(layers=2)
    b.outline(W, H)
    for i, (x, y) in enumerate(((3.8, 3.8), (W - 3.8, 3.8), (3.8, H - 3.8), (W - 3.8, H - 3.8))):
        b.hole(x, y, f"H{i + 1}")

    b.put_edge("J2", 270, "l", H / 2, BOARD, overhang=-0.3)
    b.put_edge("J1", 90, "r", H / 2, BOARD, overhang=-0.3)
    b.put("U1", 25.0, 17.0, 90)
    b.put("Q1", 38.0, 6.2, 0)
    b.put("D2", 37.5, 19.5, 0)
    b.put("D1", 38.0, 28.5, 0)
    b.put("C1", 31.4, 17.0, 90 if b.pin_net[("C1", "1")] == "/IO" else 270)   # V+ up, IO down
    b.put("RV1", 18.6, 29.6, 0)
    b.put("RV2", 30.4, 29.6, 0)
    # precision and filter parts, vertical, in two rows at the pins they serve; of the two
    # possible rotations take the one with the pad on `net` nearer to its anchor pin
    for ref, x, y, net, anc in (
            ("R8", 18.6, 10.4, "/VIN_P", ("U1", "13")), ("C3", 20.8, 10.4, "/VIN_P", ("U1", "13")),
            ("R1", 23.2, 10.4, "/VLIN", ("U1", "12")), ("R2", 25.4, 10.4, "/VLIN", ("U1", "12")),
            ("R4", 15.4, 23.2, "/RTD1_IR1", ("U1", "1")), ("R3", 17.4, 23.2, "/RTD1_IR1", ("U1", "1")),
            ("R9", 19.4, 23.2, "/VIN_N", ("U1", "2")), ("C4", 21.4, 23.2, "/VIN_N", ("U1", "2")),
            ("R6", 23.4, 23.2, "/RG_B", ("U1", "3")), ("R5", 25.4, 23.2, "/RG_A", ("U1", "4")),
            ("R7", 11.4, 23.2, "/RTD3", ("J2", "3")), ("C2", 13.4, 23.2, "/RTD3", ("J2", "3"))):
        pin = next(q for q in ("1", "2") if b.pin_net[(ref, q)] == net)
        ax, ay = b.pad(*anc)

        def dist(rot):
            b.put(ref, x, y, rot)
            px, py = b.pad(ref, pin)
            return math.hypot(px - ax, py - ay)
        b.put(ref, x, y, min((90, 270), key=dist))
    b.put("Q2", 13.2, 16.4, 180)          # collector to J2.2: RTD2 passes no pads
    left = [r for r in b.comps if r not in b.placed]
    if left or b.overlaps():
        raise SystemExit(f"NOT PLACED: {left} OVERLAP: {b.overlaps()}")

    # Q1 collector heatsink: V+ on both layers
    qx, qy = b.pad("Q1", "4")
    heat = Rect(28.5, 0.8, 46.0, 11.4)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        b.rect_zone("/V+", layer, heat, priority=5, name=f"V+_heat_{layer}")
    for dx in (2.2, 3.6):
        for dy in (-2.6, 0.0, 2.6):
            b.via("/V+", qx + dx, qy + dy)

    for ref, fp in b.fps.items():
        fp.Value().SetVisible(False)
        t = fp.Reference()
        t.SetVisible(not ref.startswith("H"))
        t.SetTextSize(pcbnew.VECTOR2I(800_000, 800_000))
        t.SetTextThickness(120_000)
    for ref in b.comps:                      # small passives: reference above / below the row
        if ref[0] in "RC" and ref not in ("RV1", "RV2", "C1"):
            x, y = b.center(ref)
            t = b.fps[ref].Reference()
            t.SetPosition(b.P(x, y + (2.35 if y > 17 else -2.35)))
            t.SetTextAngleDegrees(0)
    for ref, x, y in (("J1", 49.2, 24.3), ("J2", 5.0, 26.6), ("U1", 25.0, 17.0), ("Q2", 13.2, 13.9),
                      ("RV1", 16.1, 31.4), ("RV2", 27.9, 31.4)):
        t = b.fps[ref].Reference()
        t.SetPosition(b.P(x, y))
        t.SetTextAngleDegrees(0)
    for s, x, y in (("1", 9.7, 12.0), ("2", 9.7, 17.0), ("3", 9.7, 22.0), ("Pt100", 4.9, 8.0),
                    ("4-20mA", 48.8, 9.9), ("pt100-4-20 rev A", 17.5, 2.0),
                    ("-50..+150 C  24V", 17.5, 3.8), ("ZERO", 16.1, 33.0), ("SPAN", 27.9, 33.0)):
        b.text(s, x, y, 0.9)
    b.fill_and_save()
    for ref in sorted(b.placed):
        r = b.placed[ref]
        print(f"{ref:4} {r.x0:5.1f} {r.y0:5.1f} {r.x1:5.1f} {r.y1:5.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
