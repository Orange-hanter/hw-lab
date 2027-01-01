#!/usr/bin/env python3
"""Generate stack-psu.kicad_pcb (placement, planes, power copper) with tools/kipcb.

    ../../hw pcb stack-psu && ../../hw route stack-psu --stitch 4 --passes 12 --pour GND

Outline, holes and the socket come from bus.py: the board sits under the modules of a stack.
x runs from the DIN rail (0) to the front, y from the top edge down. Current flows down the
right side (terminal, fuse, eFuse, V24) and left through the two converters to the socket.
In1 = GND, In2 = V24. Parts taller than 5 mm stay out of LOW: inputs of a module may hang there.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("di_pcb", HERE.parent / "di-8ch-stm32" / "gen_pcb.py")
di = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(di)

sys.path.insert(0, str(HERE))
import bus  # noqa: E402
import pcbnew  # noqa: E402  (path set up by di)
from kipcb import Board, Rect  # noqa: E402

W, H = bus.W, bus.H
OVER = 2.5                              # terminal face past the edge, as in ../di-8ch-din/mech.py
LED_X, LED_Y0, LED_PITCH = 55.6, 5.8, 4.0
F, IN1, IN2, B_ = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
ALL = Rect(0.6, 0.6, W - 0.6, H - 0.6)
LOW = (Rect(0, 0, 17, 18.8), Rect(0, 59.7, W, H))      # docs/bus.md: height limit 5 mm
TALL = ("J1", "C3")                     # everything else is at most 5 mm high, except the socket


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def power_zone(b: Board, net: str, pts, layer=F) -> None:
    b.zone(net, layer, pts, priority=10)


def union(b: Board, *polys) -> list[tuple[float, float]]:
    """Outline of overlapping polygons: two zones of one net would cut each other."""
    out = pcbnew.SHAPE_POLY_SET()
    for pts in polys:
        one = pcbnew.SHAPE_POLY_SET()
        one.NewOutline()
        for p in pts:
            one.Append(b.P(*p))
        out.BooleanAdd(one)
    ring, o = out.Outline(0), b.P(0, 0)
    return [(pcbnew.ToMM(ring.CPoint(i).x - o.x), pcbnew.ToMM(ring.CPoint(i).y - o.y))
            for i in range(ring.PointCount())]


def input_(b: Board) -> None:
    b.put("J1", 24.84, 10.05 - OVER, 180)
    b.put("F1", 27.5, 13.6, 0)
    b.put("D1", 36.5, 13.0, 0)
    b.put("C1", 28.6, 19.7, 270)                            # vin up
    b.put("U1", 34.6, 21.3, 0)                              # IN left, OUT right
    b.put("R5", 41.6, 18.7, 0)
    b.put("U4", 41.6, 23.2, 90)                             # IN+ IN- VBUS face the shunt
    b.put("C31", 44.2, 23.2, 270)
    b.put("C3", 48.6, 23.4, 270)
    b.put("C4", 48.6, 16.2, 90)
    vin, rtn = "/INPUT/vin", "/INPUT/rtn"
    f2, tvs, c1, in1, in2 = b.pad("F1", "2"), b.pad("D1", "1"), b.pad("C1", "1"), b.pad("U1", "1"), b.pad("U1", "2")
    power_zone(b, vin, [(f2[0] - 1.0, 11.4), (tvs[0] + 1.3, 11.4), (tvs[0] + 1.3, 16.8), (in1[0] + 0.7, 16.8),
                        (in1[0] + 0.7, in2[1] + 0.2), (in2[0] - 0.9, in2[1] + 0.2), (c1[0] - 0.9, c1[1] + 0.8),
                        (c1[0] - 0.9, 15.6)])
    b.track(vin, [f2, tvs], 1.0)
    b.track(vin, [tvs, (in1[0], tvs[1] + 2.0), in1], 0.6)
    b.track(vin, [in1, in2], 0.4)
    b.track(vin, [c1, (in1[0], c1[1])], 0.6)
    j, f1 = b.pad("J1", "1"), b.pad("F1", "1")
    b.track("/INPUT/vin_raw", [j, (j[0], f1[1]), f1], 1.6)
    o1, o2, s1, s2 = b.pad("U1", "16"), b.pad("U1", "15"), b.pad("R5", "1"), b.pad("R5", "2")
    power_zone(b, "VSYS", box(o1[0] - 0.7, o1[1] - 0.9, s1[0] + 0.55, o2[1] + 0.25))
    b.track("VSYS", [o1, s1], 0.6)
    b.track("VSYS", [o2, o1], 0.4)
    # V24: from the shunt into the plane, bulk on the way
    c3, c4 = b.pad("C3", "1"), b.pad("C4", "1")
    power_zone(b, "V24", box(s2[0] - 0.55, 16.9, 51.4, 20.9))
    b.track("V24", [s2, (c4[0], s2[1])], 1.0)
    b.track("V24", [c4, (c4[0], c3[1])], 1.0)
    for x in (45.2, 46.4, 50.4):
        for y in (17.5, 18.8, 20.1):
            b.via("V24", x, y)
    # RTN: island under U1 on both sides, with the programming parts on it. Not GND.
    ux, uy = b.center("U1")
    power_zone(b, rtn, union(b, box(ux - 1.9, uy - 2.6, ux + 1.9, uy + 2.6), box(31.0, 23.4, 36.5, 28.0),
                             box(31.0, 26.0, 39.5, 28.0)))
    power_zone(b, rtn, box(30.2, 17.6, 39.0, 28.0), B_)
    # no tracks through the cooling copper: a frame, Freerouting ignores an area that covers pads
    for i, r in enumerate(((31.6, 18.0, 32.8, 27.0), (36.4, 18.0, 38.4, 27.0), (32.8, 23.8, 36.4, 27.0),
                           (32.8, 18.0, 36.4, 18.9))):
        b.keepout(box(*r), f"RTN_COOLING_{i}", fills=False, layers=[B_])
    b.track(rtn, [b.pad("U1", "8"), (ux - 1.2, b.pad("U1", "8")[1])], 0.3)
    b.put("R4", 39.0, 25.65, 270)
    b.put("C2", 37.4, 25.65, 270)
    b.put("R3", 31.2, 25.9, 0)
    b.put("R2", 28.1, 23.6, 90)
    b.put("R1", 26.5, 20.6, 90)


def converter(b: Board, n: int, u: str, ind: str, mon: str, rail: str, uy: float) -> None:
    """One LMR33630 cell, V24 on the right, the rail on the left at the socket."""
    ux, k = 37.4, rail[1:].lower()
    sw, out = f"/RAILS/sw_{k}", f"L_{rail[1:]}"
    b.put(u, ux, uy, 180)
    b.put(f"C{n}2", ux + 5.5, uy + 1.25, 270)               # 220n at pins 1 and 2
    b.put(f"C{n}1", ux + 8.7, uy + 1.25, 270)
    b.put(f"C{n}4", ux - 5.3, uy + 1.35, 270)
    b.put(f"C{n}3", ux - 5.7, uy - 2.15, 180)
    b.put(f"R{n}2", ux - 2.6, uy - 4.3, 0)
    b.put(f"R{n}1", ux - 5.9, uy - 4.3, 0)
    b.put(ind, ux - 10.5, uy + 1.9, 180)
    for j in range(4):
        b.put(f"C{n}{5 + j}", 22.0 - 2.35 * j, uy + 4.2, 270)
    b.put(f"R{n}3", 16.0, uy - 0.5, 90)                     # inductor side down
    b.put(mon, 20.9, uy - 3.2, 180)                         # IN+ IN- VBUS face the shunt

    p = {i: b.pad(u, str(i)) for i in range(1, 9)}
    c1v, c1g, c2v, c2g = b.pad(f"C{n}1", "1"), b.pad(f"C{n}1", "2"), b.pad(f"C{n}2", "1"), b.pad(f"C{n}2", "2")
    xe = p[2][0] + 1.1                                      # pin 3 (EN) ends here
    power_zone(b, "V24", [(p[2][0] - 0.75, p[2][1] - 0.35), (xe, p[2][1] - 0.35), (xe, p[3][1] - 0.3),
                          (c1v[0] + 3.4, p[3][1] - 0.3), (c1v[0] + 3.4, p[2][1] + 0.3), (p[2][0] - 0.75, p[2][1] + 0.3)])
    b.track("V24", [p[2], (c1v[0], p[2][1])], 0.6)
    b.track("V24", [(c1v[0], p[3][1]), c1v], 1.0)
    b.track("V24", [c2v, (c2v[0], p[2][1])], 0.8)
    for dy in (-0.9, 0.1, 1.1):
        b.via("V24", c1v[0] + 2.2, p[3][1] + 0.6 + dy)
    power_zone(b, "GND", box(p[1][0] - 0.75, p[1][1] - 0.3, c1g[0] + 1.5, c1g[1] + 1.8))
    b.track("GND", [p[1], (c2g[0], p[1][1]), c2g, (c1g[0], c2g[1])], 0.6)
    for x in (p[1][0] + 0.2, c2g[0] - 0.7, c2g[0] + 0.9, c1g[0] - 0.4, c1g[0] + 0.8):
        b.via("GND", x, c1g[1] + 1.3)
    l1, l2 = b.pad(ind, "1"), b.pad(ind, "2")
    power_zone(b, sw, [(p[8][0] + 0.75, p[8][1] - 0.3), (p[8][0] + 0.75, p[8][1] + 0.9), (l1[0] + 1.1, p[8][1] + 0.9),
                       (l1[0] + 1.1, l1[1] + 2.4), (l1[0] - 1.1, l1[1] + 2.4), (l1[0] - 1.1, l1[1] - 2.4),
                       (l1[0] + 1.1, l1[1] - 2.4), (l1[0] + 1.1, p[8][1] - 0.3)])
    b.track(sw, [p[8], (l1[0], p[8][1])], 0.6)
    b.track(f"/RAILS/boot_{k}", [p[7], b.pad(f"C{n}4", "1")], 0.25)
    b.track(f"/RAILS/vcc_{k}", [p[6], (p[6][0] - 1.5, p[6][1]), b.pad(f"C{n}3", "1")], 0.25)
    r1, r2 = b.pad(f"R{n}1", "2"), b.pad(f"R{n}2", "1")
    b.track(f"/RAILS/fb_{k}", [r1, r2, (r2[0], p[5][1]), p[5]], 0.25)
    # inductor -> output capacitors -> shunt
    c5, c8, s1, s2 = b.pad(f"C{n}5", "1"), b.pad(f"C{n}8", "1"), b.pad(f"R{n}3", "1"), b.pad(f"R{n}3", "2")
    y0, y1 = s1[1] - 0.55, c5[1] + 0.6
    power_zone(b, out, [(s1[0] - 0.95, y0), (s1[0] + 0.95, y0), (s1[0] + 0.95, c5[1] - 0.9), (l2[0] - 1.1, c5[1] - 0.9),
                        (l2[0] - 1.1, l2[1] - 2.4), (l2[0] + 1.1, l2[1] - 2.4), (l2[0] + 1.1, l2[1] + 2.4),
                        (l2[0] - 1.1, l2[1] + 2.4), (l2[0] - 1.1, y1), (c8[0] - 0.9, y1), (c8[0] - 0.9, c5[1] - 0.9),
                        (s1[0] - 0.95, c5[1] - 0.9)])
    b.track(out, [(l2[0], c5[1]), c5, c8], 1.0)
    b.track(out, [s1, (s1[0], c5[1])], 1.0)
    for j in range(4):
        x, y = b.pad(f"C{n}{5 + j}", "2")
        b.via("GND", x - 0.45, y + 1.3)
        b.via("GND", x + 0.45, y + 1.3)
    # monitor: sense tracks from the inner edge of the shunt pads
    m = {i: b.pad(mon, str(i)) for i in (8, 9, 10)}
    b.track(out, [s1, (s1[0] + 1.3, s1[1]), (m[10][0] - 0.9, m[10][1]), m[10]], 0.2)
    b.track(rail, [s2, (s2[0] + 0.5, m[9][1]), m[9]], 0.2)
    b.track(rail, [m[9], (m[9][0] - 0.9, m[9][1]), (m[8][0] - 0.9, m[8][1]), m[8]], 0.2)


def rails_to_socket(b: Board) -> None:
    """Copper from the shunts to the socket; the V24 contacts take the plane."""
    a, c = b.pad("R13", "2"), b.pad("R23", "2")
    x1, yl, yh = bus.contact(5), bus.contact(5)[1], bus.contact(7)[1]
    left = bus.contact(6)[0] - 1.0
    power_zone(b, "+5V", [(left, yl - 1.0), (a[0] + 0.95, yl - 1.0), (a[0] + 0.95, yh + 0.9), (x1[0] - 0.95, yh + 0.9),
                          (x1[0] - 0.95, yl + 1.0), (left, yl + 1.0)])
    b.track("+5V", [bus.contact(6), bus.contact(5), (a[0], yl)], 1.2)
    b.track("+5V", [bus.contact(5), bus.contact(7)], 1.2)
    b.track("+5V", [(a[0], yl), a], 1.2)
    y3 = bus.contact(9)[1]
    power_zone(b, "+3V3", [(left, y3 - 0.95), (13.9, y3 - 0.95), (13.9, c[1] - 1.0), (c[0] + 0.95, c[1] - 1.0),
                           (c[0] + 0.95, c[1] + 0.6), (12.4, c[1] + 0.6), (12.4, y3 + 0.95), (left, y3 + 0.95)])
    b.track("+3V3", [bus.contact(10), bus.contact(9), (13.1, y3), (13.1, c[1]), c], 1.2)


def main() -> int:
    di.netclasses(HERE / f"{HERE.name}.kicad_pro", [
        ("Default", 0.2, 0.2, []),
        ("Supply", 0.3, 0.2, ["+3V3", "+5V"]),
        ("Power", 0.5, 0.2, ["V24", "VSYS", "L_*", "/INPUT/vin*", "/RAILS/sw_*"])])
    pro = HERE / f"{HERE.name}.kicad_pro"
    data = json.loads(pro.read_text())
    data["board"]["design_settings"]["rule_severities"]["silk_edge_clearance"] = "ignore"
    pro.write_text(json.dumps(data, indent=2) + "\n")
    b = Board(HERE, HERE.name)
    b.setup(layers=4)
    for ly in (IN1, IN2):
        b.b.SetLayerType(ly, pcbnew.LT_POWER)
    b.outline(W, H)
    for i, (x, y) in enumerate(bus.HOLES, 1):
        b.hole(x, y, f"H{i}", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", clear=2.9)
    b.put("J2", *bus.PIN1, 0)
    for n in bus.PINS:                  # the socket must match the table that modules use
        got, want = b.pad("J2", str(n)), bus.contact(n)
        assert max(abs(got[0] - want[0]), abs(got[1] - want[1])) < 0.01, (n, got, want)
    input_(b)
    converter(b, 1, "U2", "L1", "U5", "+5V", 35.0)
    converter(b, 2, "U3", "L2", "U6", "+3V3", 49.4)
    b.put("R14", 42.0, 42.2, 0)
    b.put("R15", 42.0, 43.8, 180)
    rails_to_socket(b)
    for i in range(4):
        b.put(f"D{2 + i}", LED_X, LED_Y0 + LED_PITCH * i, 270)
    for s, n in (("24V", 2), ("5V", 3), ("3V3", 4), ("ALM", 5)):
        b.text(s, 51.6, LED_Y0 + LED_PITCH * (n - 2), 0.8)
    for s, pin in (("+", "1"), ("-", "2")):
        b.text(s, b.pad("J1", pin)[0] - (2.0 if pin == "1" else 0), 11.0, 1.0)
    for s, n in (("24V", 1), ("5V", 5), ("3V3", 9), ("CAN", 13), ("I2C", 17)):
        b.text(s, 5.2 if n != 1 else 5.2, bus.contact(n)[1] + (1.9 if n == 1 else 0), 0.8)
    for bad in b.overlaps():
        print("OVERLAP:", bad)
    for r in ((4, 29.4, 7, 50), (49.8, 4, 53.5, 19), (8, 74, 36, 80), (40, 70, 50, 80)):
        b.reserve(Rect(*r))
    b.put("U7", 25.0, 61.0, 0)
    b.put("C34", 29.0, 61.0, 90)
    for i in range(4):
        b.put(f"R3{i + 1}", 18.5, 58.5 + 1.7 * i, 0)
    di.near(b, {"R42": ("D2", "1"), "R43": ("D3", "1"), "R44": ("D4", "1"), "R45": ("D5", "1")},
            Rect(44, 1, W - 1, 30), max_d=16)
    di.near(b, {"C32": ("U5", "6"), "C33": ("U6", "6")}, ALL, max_d=12)
    di.near(b, {"R35": ("J2", "13"), "R36": ("J2", "14"), "C35": ("J2", "15")}, Rect(1, 53, W - 1, 73), max_d=30)
    left = b.auto_all([r for r in b.fps if r not in b.placed and r[0] != "H"], lambda r: ALL)
    if left:
        print("NOT PLACED:", " ".join(sorted(left)))
    for ref in TALL:
        x, y = b.center(ref)
        if any(z.x0 <= x <= z.x1 and z.y0 <= y <= z.y1 for z in LOW):
            print("TALL PART IN THE LOW ZONE:", ref)
    di.silk(b, hide=("U1", "U2", "U3", "U7", "J1", "J2"))
    for s, x, y in (("U1", 33.0, 29.0), ("U2", 41.0, 31.0), ("U3", 41.0, 45.4)):
        b.text(s, x, y, 0.8)            # off the thermal pads
    b.zone("GND", IN1, box(0.6, 0.6, W - 0.6, H - 0.6), name="GND_In1")
    b.zone("V24", IN2, box(0.6, 0.6, W - 0.6, H - 0.6), name="V24_In2")
    b.text("STACK-PSU rev A", 21, 77.0, 1.2)
    di.mark(b, 45, 75)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
