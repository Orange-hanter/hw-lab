#!/usr/bin/env python3
"""Generate robodog-power.kicad_pcb (placement, planes, power copper) with tools/kipcb.

    ../../hw pcb robodog-power && ../../hw route robodog-power --pour /GND --stitch 4 --passes 12

Outline and holes come from ../robodog/mech/dims.py: the board stands on the bare side of the spine, x forward, y down.
Current goes along the lower edge to the right and up: J1 -> F1 -> Q1 -> R2 -> Q2, Q3 -> J2, J3. In1 = GND, In2 = VB right, +5V left.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("di_pcb", HERE.parent / "di-8ch-stm32" / "gen_pcb.py")
di = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(di)
sys.path.insert(0, str(HERE.parent / "robodog/mech"))
from dims import POWER_HOLES, POWER_PCB  # noqa: E402
import pcbnew  # noqa: E402  (path set up by di)
from kipcb import Board, Rect  # noqa: E402

W, H = POWER_PCB[:2]
M = 0.6
F, IN1, IN2, B_ = pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu
ALL, BOARD = Rect(M, M, W - M, H - M), Rect(0, 0, W, H)


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def copper(b: Board, net: str, *boxes, layers=(F, B_), vias=(), priority=10) -> None:
    """The same outline, a union of overlapping polygons, on several layers and the vias that join them."""
    out = pcbnew.SHAPE_POLY_SET()
    for pts in boxes:
        one = pcbnew.SHAPE_POLY_SET()
        one.NewOutline()
        for p in pts:
            one.Append(b.P(*p))
        out.BooleanAdd(one)
    assert out.OutlineCount() == 1, f"{net}: {out.OutlineCount()} separate pieces"
    ring, o = out.Outline(0), b.P(0, 0)
    pts = [(pcbnew.ToMM(ring.CPoint(i).x - o.x), pcbnew.ToMM(ring.CPoint(i).y - o.y)) for i in range(ring.PointCount())]
    for ly in layers:
        b.zone(net, ly, pts, priority=priority)
    for x, y in vias:
        b.via(net, x, y, 0.8, 0.4)


def grid(x0, y0, x1, y1, step=1.5):
    nx, ny = round((x1 - x0) / step), round((y1 - y0) / step)
    return [(x0 + (x1 - x0) * i / max(nx, 1), y0 + (y1 - y0) * j / max(ny, 1)) for i in range(nx + 1) for j in range(ny + 1)]


def main_path(b: Board) -> None:
    for ref, x, y, rot in (("J1", 10.5, 60.3, 0), ("F1", 24.6, 56.6, 0), ("Q1", 44.6, 58.2, 180), ("R2", 54.6, 51.6, 90),
                           ("D1", 55.0, 42.6, 270), ("C1", 44.6, 44.9, 0), ("U1", 34.2, 33.2, 0), ("Q2", 42.2, 35.2, 270), ("Q3", 49.4, 35.2, 270),
                           ("J2", 55.4, 10.0, 270), ("J3", 55.4, 28.0, 90), ("U4", 47.0, 52.6, 0)):
        b.put(ref, x, y, rot)
    copper(b, "/VBAT_IN", box(16.0, 54.6, 27.2, 64.0), vias=grid(20.4, 62.6, 24.9, 62.6))
    copper(b, "/VFUSED", box(32.0, 54.6, 46.0, 62.6), vias=grid(37.5, 61.8, 42.0, 61.8) + grid(38.0, 55.5, 39.5, 55.5))
    copper(b, "/VP", box(46.9, 56.9, 53.0, 60.7), box(53.0, 53.3, 56.2, 58.5), box(52.0, 56.9, 54.0, 58.5),
           vias=grid(50.0, 57.8, 52.0, 59.8, 1.0))
    copper(b, "/VB", box(38.2, 33.4, 57.9, 40.0), box(38.2, 40.0, 42.4, 50.0), box(48.0, 40.0, 57.9, 49.9),
           vias=grid(38.9, 39.2, 46.4, 39.2) + grid(50.6, 47.0, 50.6, 48.5) + grid(51.9, 40.6, 51.9, 42.0))
    copper(b, "/VMOT", box(48.6, 13.2, 59.0, 24.3), box(48.6, 24.0, 53.0, 33.1), box(39.9, 29.6, 53.0, 33.1),
           vias=grid(49.4, 14.4, 52.4, 17.4) + grid(49.4, 27.0, 52.4, 31.0) + grid(41.6, 30.4, 46.0, 30.4))
    copper(b, "/GND", box(53.3, 43.6, 59.4, 46.3), layers=(F,), vias=grid(58.4, 44.2, 58.4, 45.7, 0.9), priority=11)        # the surge of D1
    # gates, source and supply of U1
    b.put("R8", 40.3, 27.9, 270)
    b.put("R9", 47.5, 27.9, 270)
    for q, r in (("Q2", "R8"), ("Q3", "R9")):
        b.track(b.pin_net[(q, "4")], [b.pad(r, "2"), b.pad(q, "4")], 0.3)
    p9, p2 = b.pad("U1", "9"), b.pad("U1", "2")
    b.track("/VMOT", [p9, (p9[0] + 1.5, p9[1])], 0.25)
    b.via("/VMOT", p9[0] + 1.5, p9[1])
    b.track("/VMOT", [(p9[0] + 1.5, p9[1]), (41.0, 31.4)], 0.3, B_)
    b.track("/VB", [p2, (p2[0] - 1.5, p2[1])], 0.25)
    b.via("/VB", p2[0] - 1.5, p2[1])
    # Kelvin tracks of the shunt: VB straight, VP under it
    vp, vb = b.pad("R2", "1"), b.pad("R2", "2")
    p10, p9, p8 = (b.pad("U4", n) for n in ("10", "9", "8"))
    b.track("/VB", [(vb[0] - 0.6, vb[1] + 0.4), (vb[0] - 0.6, p9[1]), p9, p8], 0.2)
    b.via("/VP", p10[0] + 1.0, p10[1] - 0.5)
    b.track("/VP", [p10, (p10[0] + 1.0, p10[1] - 0.5)], 0.2)
    b.track("/VP", [(p10[0] + 1.0, p10[1] - 0.5), (vp[0] - 1.9, p10[1] - 0.5), (vp[0] - 1.9, vp[1] - 0.2)], 0.2, B_)
    b.via("/VP", vp[0] - 1.9, vp[1] - 0.2)
    b.track("/VP", [(vp[0] - 1.9, vp[1] - 0.2), (vp[0] - 0.6, vp[1] - 0.2)], 0.2)


def efuse(b: Board, ref: str) -> None:
    """Copper and vias for 2 A at the input and the output of a module switch."""
    (x4, y4), (x5, y5) = b.pad(ref, "4"), b.pad(ref, "5")
    for net, x, y, d in ((b.pin_net[(ref, "4")], x4, y4, -1), (b.pin_net[(ref, "5")], x5, y5, 1)):
        x0, x1 = sorted((x - 0.9 * d, x + 1.9 * d))
        copper(b, net, box(x0, y - 0.3, x1, y + 2.1), layers=(F,))
        for dx in (-0.4, 0.5, 1.4):
            b.via(net, x + dx * d, y + 1.6)
        b.track(net, [(x, y), (x, y + 1.6)], 0.8)
        b.reserve(Rect(x0, y - 0.3, x1, y + 2.1))


def converter(b: Board, ux: float, uy: float) -> None:
    """LMR33630 cell after ../stack-psu: VB on the right, +5V on the left."""
    for ref, x, y, rot in (("U2", ux, uy, 180), ("C10", ux + 5.5, uy + 1.25, 270), ("C9", ux + 8.7, uy + 1.25, 270),
                           ("C12", ux - 5.3, uy + 1.35, 270), ("C11", ux - 5.7, uy - 2.15, 180), ("R17", ux - 2.6, uy - 4.3, 0),
                           ("R16", ux - 5.9, uy - 4.3, 0), ("L1", ux - 10.9, uy + 1.9, 180)):
        b.put(ref, x, y, rot)
    for j in range(4):
        b.put(f"C{13 + j}", ux - 15.9 - 2.4 * (j % 2), uy + (4.2 if j < 2 else -0.6), 270 if j < 2 else 90)
    p = {i: b.pad("U2", str(i)) for i in range(1, 9)}
    c1v, c1g, c2v, c2g = b.pad("C9", "1"), b.pad("C9", "2"), b.pad("C10", "1"), b.pad("C10", "2")
    xe = p[2][0] + 0.75
    copper(b, "/VB", [(p[2][0] - 0.75, p[2][1] - 0.3), (xe, p[2][1] - 0.3), (c2v[0] - 1.0, p[3][1] + 0.3), (c2v[0] - 1.0, p[3][1] - 0.3),
                      (c1v[0] + 1.4, p[3][1] - 0.3), (c1v[0] + 1.4, p[2][1] + 0.3), (p[2][0] - 0.75, p[2][1] + 0.3)], layers=(F,))
    b.track("/VB", [p[2], (c1v[0], p[2][1])], 0.6)
    for x in (c2v[0] - 0.4, c2v[0] + 0.9, c1v[0] - 0.4, c1v[0] + 0.8):
        b.via("/VB", x, c1v[1] - 1.35)
        b.track("/VB", [(x, c1v[1] - 1.35), (x, c1v[1])], 0.5)
    copper(b, "/GND", box(p[1][0] - 0.75, p[1][1] - 0.3, c1g[0] + 1.5, c1g[1] + 1.8), layers=(F,))
    b.track("/GND", [p[1], (c2g[0], p[1][1]), c2g, (c1g[0], c2g[1])], 0.6)
    for x in (p[1][0] + 0.2, c2g[0] - 0.7, c2g[0] + 0.9, c1g[0] - 0.4, c1g[0] + 0.8):
        b.via("/GND", x, c1g[1] + 1.3)
    l1, l2, sw = b.pad("L1", "1"), b.pad("L1", "2"), "/SW"
    copper(b, sw, [(p[8][0] + 0.75, p[8][1] - 0.3), (p[8][0] + 0.75, p[8][1] + 0.9), (l1[0] + 1.1, p[8][1] + 0.9), (l1[0] + 1.1, l1[1] + 2.4),
                   (l1[0] - 1.1, l1[1] + 2.4), (l1[0] - 1.1, l1[1] - 2.4), (l1[0] + 1.1, l1[1] - 2.4), (l1[0] + 1.1, p[8][1] - 0.3)], layers=(F,))
    b.track(sw, [p[8], (l1[0], p[8][1])], 0.6)
    b.track("/BOOT", [p[7], b.pad("C12", "1")], 0.25)
    b.track("/VCC", [p[6], (p[6][0] - 1.5, p[6][1]), b.pad("C11", "1")], 0.25)
    r1, r2 = b.pad("R16", "2"), b.pad("R17", "1")
    b.track("/FB", [r1, r2, (r2[0], p[5][1]), p[5]], 0.25)
    # inductor, output capacitors above and below, plane
    lo, hi = b.pad("C13", "1"), b.pad("C15", "1")
    x0, x1 = b.pad("C14", "1")[0] - 0.9, l2[0] + 1.1
    copper(b, "/+5V", box(x0, hi[1] - 0.6, x1, lo[1] + 0.6), layers=(F,))
    for x in (x0 + 0.6, x0 + 1.8, x0 + 3.0, x0 + 4.2):
        b.via("/+5V", x, (lo[1] + hi[1]) / 2)
    for ref, dy in (("C13", 1.3), ("C14", 1.3), ("C15", -1.3), ("C16", -1.3)):
        x, y = b.pad(ref, "2")
        for dx in (-0.45, 0.45):
            b.via("/GND", x + dx, y + dy)
            b.track("/GND", [(x + dx, y), (x + dx, y + dy)], 0.5)


def main() -> int:
    di.netclasses(HERE / f"{HERE.name}.kicad_pro", [
        ("Default", 0.2, 0.2, []),
        ("Supply", 0.4, 0.2, ["/+3V3", "/+5V", "/VB", "/VMOT", "/VP", "/SW"]),
        ("Module", 1.0, 0.2, ["/VMOD", "/+5V_MOD"])])
    b = Board(HERE, HERE.name)
    b.setup(layers=4)
    for ly in (IN1, IN2):
        b.b.SetLayerType(ly, pcbnew.LT_POWER)
    b.outline(W, H)
    for i, (x, y) in enumerate(POWER_HOLES, 1):
        b.hole(x, y, f"H{i}")
    main_path(b)
    converter(b, 24.4, 44.6)
    for ref, rot, edge, along in (("J4", 0, "t", 11.6), ("J5", 0, "t", 20.1), ("J7", 180, "t", 33.6), ("J6", 270, "l", 22.0)):
        b.put_edge(ref, rot, edge, along, BOARD)
    for ref, x, y, rot in (("U5", 40.0, 17.6, 0), ("U6", 20.0, 18.4, 0), ("U7", 27.6, 16.0, 90),
                           ("D2", 45.3, 2.2, 0), ("D3", 45.3, 4.4, 0), ("D4", 45.3, 6.6, 0),
                           ("R10", 48.5, 2.2, 180), ("R18", 48.5, 4.4, 180), ("R24", 48.5, 6.6, 180)):
        b.put(ref, x, y, rot)
    efuse(b, "U5")
    efuse(b, "U6")
    b.put("C7", 44.0, 28.7, 90)
    # module port, 2 A each, on the lower side
    (xo, yo), (x1, y1) = b.pad("U5", "5"), b.pad("J7", "1")
    b.track("/VMOD", [(xo + 0.4, yo + 1.6), (xo + 1.4, yo + 1.6), (xo + 3.6, yo - 0.6), (xo + 3.6, y1 + 2.8), (xo + 0.8, y1), (x1, y1)], 1.5, B_)
    (xo, yo), (x3, y3) = b.pad("U6", "5"), b.pad("J7", "3")
    b.track("/+5V_MOD", [(xo - 0.4, yo + 1.6), (xo + 1.4, yo + 1.6), (x3, yo + 3.0 + xo - x3), (x3, y3)], 1.5, B_)
    for bad in b.overlaps():
        print("OVERLAP:", bad)
    for r in ((16, 54.6, 46, 64), (47.6, 13.2, 59, 33), (39.6, 29.3, 53.2, 33.2), (38.2, 39, 58, 50), (47, 56.9, 56.2, 60.7), (9, 40, 32, 50)):
        b.reserve(Rect(*r))
    top, mid = Rect(7, 11, 47.4, 32.5), Rect(25, 20, 47, 41)
    di.near(b, {"C18": ("U5", "4"), "C19": ("U5", "5"), "R19": ("U5", "7"), "C17": ("U5", "2"),
                "C21": ("U6", "4"), "C22": ("U6", "5"), "R20": ("U6", "7"), "C20": ("U6", "2"), "R21": ("U6", "8"),
                "R25": ("U7", "1"), "R26": ("U7", "3")}, top, max_d=14)
    di.near(b, {"C5": ("U1", "2"), "R5": ("U1", "1"), "C4": ("U1", "7"), "R7": ("U1", "4"), "R6": ("U1", "4"), "C6": ("U1", "10")}, mid, max_d=14)
    di.near(b, {"C3": ("U4", "6")}, Rect(38, 50, 53, 55), max_d=9)
    b.put("R1", 49.9, 55.2, 0)
    di.near(b, {"R15": ("U2", "3"), "R14": ("U2", "3")}, Rect(20, 36, 38, 54), max_d=12)
    b.put("C2", 36.4, 46.0, 270)
    for pad in b.fps["U1"].Pads():                       # 0.5 mm pitch, 0.35 mm pads of the library
        pad.SetLocalClearance(120_000)
    left = b.auto_all([r for r in b.fps if r not in b.placed and r[0] != "H"], lambda r: Rect(M, 11, 47.4, 54), max_d=20, skip_nets=("/GND", "/+5V", "/+3V3", "/VB"))
    if left:
        print("NOT PLACED:", " ".join(sorted(left)))
    di.silk(b, hide=("U1", "U2", "U4", "U5", "U6", "U7", "J6"))
    for net, x, y in (("-", 10.5, 56.6), ("+", 19.6, 56.0), ("BATTERY 3S", 9.0, 64.9), ("15A", 29.6, 64.2), ("-", 52.6, 9.0), ("+", 52.6, 15.5),
                      ("+", 52.6, 21.8), ("-", 52.6, 29.2), ("STOP", 11.6, 9.0), ("ON", 20.1, 9.0), ("BRAIN", 9.6, 33.0),
                      ("MOT", 51.6, 2.2), ("5V", 51.1, 4.4), ("MOD", 51.6, 6.6)):
        b.text(net, x, y, 0.9)
    for ref in ("J1", "J2", "J3"):
        b.fps[ref].SetExcludedFromBOM(True)
    b.zone("/GND", IN1, box(M, M, W - M, H - M), name="GND_In1")
    b.zone("/+5V", IN2, [(M, M), (33.6, M), (33.6, 26.0), (28.0, 26.0), (28.0, 36.0), (19.0, 36.0), (19.0, 53.0), (M, 53.0)], name="5V_In2")
    b.zone("/VB", IN2, [(34.2, M), (W - M, M), (W - M, 53.2), (19.6, 53.2), (19.6, 36.6), (28.6, 36.6), (28.6, 26.6), (34.2, 26.6)], name="VB_In2")
    b.text("robodog-power A", 50, 64.9, 0.9)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
