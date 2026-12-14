#!/usr/bin/env python3
"""Generate power-dist-lv.kicad_pcb (placement, power copper, planes) with tools/kipcb.

Run with KiCad's python after gen_schematic.py (`../../hw pcb power-dist-lv`).

Stackup: 4 layers. F.Cu parts + power straps, In1 GND plane, In2 VSYS plane, B.Cu
signals; F.Cu/B.Cu GND pour after routing. Power paths are drawn here as locked straps
(zones/tracks), signals are routed by Freerouting (`hw route`).

Layout rules followed (datasheets):
  LMR33620/LMR36510 DS 11.1: CIN next to VIN/PGND, short SW copper, FB away from SW,
    CBOOT/CVCC at their pins.
  TPS2596 DS 11.1: CIN at IN, Schottky close to OUT.
  TPS2663 DS 11.1: wide IN/OUT copper, blocking FET next to the eFuse.
  STM32: 100 nF at each supply pin, crystal and its caps next to PF0/PF1.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kipcb"))
import pcbnew  # noqa: E402
from kipcb import Board, Rect  # noqa: E402

W, H = 100.0, 96.0
BOARD = Rect(0, 0, W, H)
M = 0.6                       # parts keep this far from the edge (copper-edge 0.5 mm)

CH_X0, CH_H = 54.0, 24.0      # four output channels stacked on the right
R_INPUT = Rect(M, M, 32, 42)
R_BATT = Rect(M, 42, 32, H - M)
R_MCU = Rect(32, M, CH_X0, H - M)

NETCLASSES = [
    # name, track, clearance, via d, via drill, patterns
    ("Default", 0.25, 0.2, 0.6, 0.3, []),
    ("Supply", 0.4, 0.2, 0.6, 0.3, ["+3V3", "/MCU/sw"]),
    ("Power", 0.6, 0.2, 0.6, 0.3, ["/OUT*/sw", "/OUT*/vbuck", "/OUT*/vout"]),
]


def set_netclasses(pro: Path):
    d = json.loads(pro.read_text())
    ns = d["net_settings"]
    base = ns["classes"][0]
    ns["classes"] = []
    pats = []
    for name, tw, cl, vd, vdr, p in NETCLASSES:
        c = dict(base)
        c.update(name=name, track_width=tw, clearance=cl, via_diameter=vd, via_drill=vdr,
                 microvia_diameter=0.3, microvia_drill=0.1, diff_pair_width=0.2,
                 diff_pair_gap=0.25, diff_pair_via_gap=0.25, wire_width=6, bus_width=12,
                 line_style=0, priority=-1 if name == "Default" else len(ns["classes"]))
        ns["classes"].append(c)
        pats += [{"netclass": name, "pattern": x} for x in p]
    ns["netclass_patterns"] = pats
    # TI RGE/RGW land patterns carry 0.2 mm thermal vias; JLC/PCBWay 4-layer allow 0.2 mm
    d["board"]["design_settings"]["rules"]["min_through_hole_diameter"] = 0.2
    # Freerouting necks down to 0.125 mm at fine-pitch pins (QFN 0.5 mm); JLC/PCBWay 0.1 mm
    d["board"]["design_settings"]["rules"]["min_track_width"] = 0.12
    pro.write_text(json.dumps(d, indent=2) + "\n")


def ch_rect(n: int) -> Rect:
    return Rect(CH_X0, (n - 1) * CH_H + M, W - M, n * CH_H - M)


def region_of(ref: str, sheet: str) -> Rect:
    if sheet.startswith("/OUT"):
        return ch_rect(int(sheet[4]))
    return {"/INPUT/": R_INPUT, "/BATTERY/": R_BATT, "/MCU/": R_MCU}[sheet]


def near_all(b: Board, near: dict, max_d=10.0):
    for ref, anc in near.items():
        if ref in b.placed:
            continue
        if not b.auto(ref, region_of(ref, b.comps[ref].sheet), anchor=anc, max_d=max_d):
            print("NEAR FAILED:", ref)


# ---------------------------------------------------------------- output channel
def channel(b: Board, n: int):
    x0, y0 = CH_X0, (n - 1) * CH_H

    def c(x, y):
        return x0 + x, y0 + y

    def R(ref):                       # template ref C105 -> C<n>05
        pre = "".join(ch for ch in ref if ch.isalpha())
        return f"{pre}{n}{ref[len(pre) + 1:]}"

    o = f"/OUT{n}/"
    F = pcbnew.F_Cu
    # buck input: C101 bulk + C102 HF across VIN (pins 2/3) and PGND (pin 1)
    b.put(R("C101"), *c(1.65, 9.0), 90)       # pad1 VSYS bottom, pad2 GND top
    b.put(R("C102"), *c(4.45, 7.0), 90)
    b.put(R("U101"), *c(9.4, 8.0), 0)
    b.put(R("L101"), *c(17.9, 6.1), 0)
    for i, (dx, dy, rot) in enumerate(((23.2, 4.0, 90), (25.9, 4.0, 90),
                                       (23.2, 9.0, 270), (25.9, 9.0, 270))):
        b.put(R(f"C10{5 + i}"), *c(dx, dy), rot)
    b.put(R("U102"), *c(25.2, 16.0), 0)
    b.put_edge(R("J101"), 90, "r", y0 + 12.5, BOARD)
    p5 = b.pad(R("U102"), "5")
    b.put(R("C112"), p5[0] + 4.8, p5[1] + 1.48, 270)
    b.put(R("C113"), p5[0] + 2.4, p5[1] - 0.78, 90)
    b.put(R("D102"), p5[0] + 8.2, p5[1] + 2.0, 270)

    P = {k: b.pad(R(r), pin) for k, r, pin in (
        ("u1", "U101", "1"), ("u2", "U101", "2"), ("u8", "U101", "8"),
        ("c101v", "C101", "1"), ("c101g", "C101", "2"),
        ("l1", "L101", "1"), ("l2", "L101", "2"),
        ("c105v", "C105", "1"), ("c105g", "C105", "2"), ("c106v", "C106", "1"),
        ("c107v", "C107", "1"), ("c107g", "C107", "2"), ("c108v", "C108", "1"),
        ("u4", "U102", "4"), ("j1", "J101", "1"))}
    xl = x0 + 0.6
    # VSYS: C101/C102 to VIN pins, 4 vias to the In2 plane
    vb = P["c101v"][1] + 1.6
    b.zone("VSYS", F, [(xl, P["u2"][1] - 0.35), (P["u2"][0] + 0.8, P["u2"][1] - 0.35),
                       (P["u2"][0] + 0.8, P["u2"][1] + 1.62), (P["u2"][0] - 0.9, P["u2"][1] + 1.62),
                       (P["u2"][0] - 0.9, vb), (xl, vb)], priority=10)
    for vx in (xl + 0.5, xl + 2.0, xl + 3.5):
        b.via("VSYS", vx, vb - 0.45)
    # PGND: C101/C102 grounds to pin 1, vias to In1
    gt = P["c101g"][1] - 1.5
    b.zone("GND", F, [(xl, gt), (P["u1"][0] + 0.8, gt), (P["u1"][0] + 0.8, P["u1"][1] + 0.32),
                      (xl, P["u1"][1] + 0.32)], priority=10)
    for vx in (xl + 0.6, xl + 2.6, xl + 4.6):
        b.via("GND", vx, gt + 0.45)
    # SW: pin 8 to L101 pad 1
    sx, sy, lx, ly = *P["u8"], *P["l1"]
    b.zone(o + "sw", F, [(sx - 0.8, sy - 0.35), (lx - 1.2, sy - 0.35), (lx - 1.2, ly - 2.6),
                         (lx + 1.2, ly - 2.6), (lx + 1.2, ly + 2.6), (lx - 1.2, ly + 2.6),
                         (lx - 1.2, sy + 0.35), (sx - 0.8, sy + 0.35)], priority=10)
    # vbuck: L101 pad 2 + four 22 uF; GND strips with vias above/below the caps
    lx, ly = P["l2"]
    cx0, cx1 = P["c105v"][0] - 1.0, P["c106v"][0] + 1.0
    cy0, cy1 = P["c105v"][1] - 0.55, P["c107v"][1] + 0.55
    b.zone(o + "vbuck", F, [(lx - 1.2, ly - 2.6), (lx + 1.2, ly - 2.6), (lx + 1.2, cy0),
                            (cx1, cy0), (cx1, cy1), (lx + 1.2, cy1), (lx + 1.2, ly + 2.6),
                            (lx - 1.2, ly + 2.6)], priority=10)
    for gy in (P["c105g"][1], P["c107g"][1]):
        b.zone("GND", F, [(cx0, gy - 0.6), (cx1, gy - 0.6), (cx1, gy + 0.6), (cx0, gy + 0.6)],
               priority=10)
        b.via("GND", (cx0 + cx1) / 2, gy)
    # vbuck down to U102 pin 4; vout along the row to the connector
    u4 = P["u4"]
    b.track(o + "vbuck", [(lx, ly + 2.2), (lx, u4[1]), u4], 0.8)
    j1 = P["j1"]
    # bend before the corner: channel 4 passes the H4 screw keepout
    b.track(o + "vout", [p5, (j1[0] - 4.0, p5[1]), (j1[0], p5[1] - 4.0), j1], 0.8)
    for ref in ("C112", "C113", "D102"):
        g = b.pad(R(ref), "2")
        dx, dy = {"C112": (0, 1.0), "C113": (0, -1.0), "D102": (1.7, 0)}[ref]
        b.via("GND", g[0] + dx, g[1] + dy)
    b.reserve(Rect(lx - 0.6, ly + 2.2, lx + 0.6, u4[1] + 0.6))
    b.reserve(Rect(p5[0], p5[1] - 0.6, j1[0] - 3.4, p5[1] + 0.6))
    b.reserve(Rect(j1[0] - 4.6, j1[1], j1[0] + 0.6, p5[1] + 0.6))
    b.reserve(Rect(xl, gt, P["u2"][0] + 0.8, vb))
    b.reserve(Rect(sx - 0.8, ly - 2.6, cx1, cy1 + 2.5))

    near = {R("C103"): (R("U101"), "6"), R("C104"): (R("U101"), "7"),
            R("R101"): (R("U101"), "5"), R("R102"): (R("U101"), "5"),
            R("R103"): (R("U101"), "5"), R("C109"): (R("U102"), "4"),
            R("C110"): (R("U102"), "2"), R("R107"): (R("U102"), "3"),
            R("R108"): (R("U102"), "7"), R("R110"): (R("U102"), "6"),
            R("R105"): (R("U102"), "8"), R("Q102"): (R("U102"), "8")}
    near_all(b, near)
    near_all(b, {R("Q101"): (R("R103"), "2"), R("R109"): (R("R108"), "1"),
                 R("Q103"): (R("Q102"), "1"), R("R106"): (R("Q102"), "1")})
    near_all(b, {R("R104"): (R("Q101"), "1"), R("C111"): (R("R109"), "2")})


# ---------------------------------------------------------------- input / battery
def power_path(b: Board):
    # VIN: J501 -> F501 -> Q501 (S..D) -> U501 IN -> OUT -> VSYS
    b.put_edge("J501", 90, "l", 14.0, BOARD)
    j = b.pad("J501", "1")
    b.put("F501", j[0] + 9.6, j[1], 0)
    b.put("Q501", j[0] + 15.6, j[1] - 0.15, 0)
    q5 = b.pad("Q501", "5")
    # 2.4 mm between Q501 drain pad and U501 pins: room for pins 3-6 to escape on F.Cu
    b.put("U501", q5[0] + 6.2, q5[1] + 0.25, 0)
    b.put("D501", j[0] + 11.0, j[1] - 9.0, 0)
    # battery: J601 -> F601 -> R610 (shunt) -> Q601 -> U601 -> VSYS
    b.put_edge("J601", 90, "l", 52.0, BOARD)
    jb = b.pad("J601", "1")
    b.put("F601", jb[0] + 9.6, jb[1], 0)
    b.put("R610", jb[0] + 17.5, jb[1], 0)
    b.put("Q601", jb[0] + 24.6, jb[1] + 6.0, 0)
    q5b = b.pad("Q601", "5")
    b.put("U601", q5b[0] + 4.0, q5b[1] + 6.0, 90)
    b.put("U602", jb[0] + 17.5, jb[1] - 5.0, 0)
    b.put("D601", jb[0] + 9.0, jb[1] + 7.0, 0)
    b.put_edge("J602", 90, "l", 77.5, BOARD)
    b.put("F602", 16.0, 90.5, 180)           # chg_in pad left, VIN_PROT right
    b.put("C604", 35.2, 60.6, 0)             # U601 OUT cap next to pins 17/18
    near_all(b, {"R504": ("U501", "10"), "R505": ("U501", "11"), "C501": ("U501", "9"),
                 "R604": ("U601", "10"), "R605": ("U601", "11"), "C601": ("U601", "9"),
                 "C510": ("Q501", "1"), "C503": ("U501", "1"), "C504": ("U501", "17"),
                 "C522": ("U501", "18"), "C603": ("U601", "1"), "C604": ("U601", "17"),
                 "C610": ("U602", "6")})
    power_copper(b)


def power_copper(b: Board):
    """4 A input/battery paths as F.Cu pours; fill clears other-net pads.

    Coordinates follow the placement above (pads printed by kipcb pad()); if the
    placement moves, re-check these against a render.
    """
    F, B = pcbnew.F_Cu, pcbnew.B_Cu
    u1 = b.pad("U501", "1")             # IN pins 1/2, left column
    c3 = b.pad("C503", "1")
    ux = u1[0] + 0.2                    # just past the pad centre: pour reaches the pins
    poly = {
        "/INPUT/vin_raw": [(5.0, 15.3), (13.9, 15.3), (13.9, 17.8), (5.0, 17.8)],
        "VIN_SYS": [(16.8, 17.05), (16.8, 15.0), (20.0, 15.0), (20.0, 12.1), (21.4, 12.1),
                    (21.4, 13.9), (20.4, 13.9), (20.4, 17.05)],
        "VIN_PROT": [(21.0, 15.0), (21.9, 15.0), (21.9, 11.5), (c3[0] + 0.6, 11.5),
                     (c3[0] + 0.6, 15.0), (ux, 15.0), (ux, 16.15), (21.0, 16.15)],
        "VSYS": [(29.6, 16.0), (29.6, 11.9), (37.3, 11.9), (37.3, 14.8), (30.6, 14.8),
                 (30.6, 16.0)],
        "/BATTERY/bat_raw": [(5.0, 53.4), (13.9, 53.4), (13.9, 55.7), (5.0, 55.7)],
        "/BATTERY/bat_f": [(16.8, 53.4), (21.3, 53.4), (21.3, 55.7), (16.8, 55.7)],
        "VBAT": [(25.2, 53.4), (27.3, 53.4), (27.3, 59.2), (29.35, 59.2), (29.35, 61.2),
                 (25.2, 61.2)],
        "/BATTERY/bat_int": [(29.7, 59.2), (32.3, 59.2), (32.3, 68.3), (34.2, 68.3),
                             (34.2, 70.0), (29.7, 70.0)],
    }
    for net, pts in poly.items():
        b.zone(net, F, pts, priority=10)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        b.reserve(Rect(min(xs), min(ys), max(xs), max(ys)))
    b.zone("VSYS", F, [(32.7, 59.8), (34.4, 59.8), (34.4, 61.6), (36.0, 61.6), (36.0, 63.7),
                       (34.2, 63.7), (34.2, 64.95), (33.2, 64.95), (33.2, 63.7),
                       (32.7, 63.7)], priority=10)
    # VSYS into the In2 plane: 0.3 mm vias, about 1 A each
    for x, y in ((32.2, 12.5), (33.2, 12.5), (34.2, 12.5), (35.2, 12.5), (32.2, 14.0),
                 (33.2, 14.0), (32.8, 62.3), (33.8, 62.3), (34.8, 62.3), (35.6, 63.0)):
        b.via("VSYS", x, y)
    b.via("VIN_PROT", 22.6, 12.3)
    # U501 B_GATE (pin 3) is boxed in by the VIN_PROT pour and Q501's drain pad: drop to
    # B.Cu right at the pin and come up next to Q501 gate (pin 4)
    p3, g4 = b.pad("U501", "3"), b.pad("Q501", "4")
    b.track("/INPUT/U501_bgate", [p3, (p3[0] - 1.15, p3[1])], 0.2)
    b.via("/INPUT/U501_bgate", p3[0] - 1.15, p3[1])
    vy = g4[1] + 0.95
    b.track("/INPUT/U501_bgate", [(p3[0] - 1.15, p3[1]), (p3[0] - 1.15, vy), (g4[0], vy)], 0.2,
            pcbnew.B_Cu)
    b.via("/INPUT/U501_bgate", g4[0], vy)
    b.reserve(Rect(g4[0] - 0.7, vy - 0.7, p3[0] - 0.5, vy + 0.7))
    b.track("/INPUT/U501_bgate", [(g4[0], vy), g4], 0.2)
    # charger: J602.1 -> F602 (F.Cu), F602 -> VIN_PROT at U501 on B.Cu (3 A fuse)
    j1 = b.pad("J602", "1")
    fc = b.pad("F602", "2")
    b.track("/BATTERY/chg_in", [j1, (j1[0] + 5.2, j1[1]), (fc[0], j1[1] + 2.6), fc], 1.2)
    fv = b.pad("F602", "1")
    b.via("VIN_PROT", fv[0] + 2.2, fv[1])
    b.via("VIN_PROT", fv[0] + 2.2, fv[1] + 1.0)
    b.track("VIN_PROT", [fv, (fv[0] + 2.2, fv[1]), (fv[0] + 2.2, fv[1] + 1.0)], 1.2)
    b.track("VIN_PROT", [(fv[0] + 2.2, fv[1]), (fv[0] + 2.2, 93.6), (30.8, 93.6), (30.8, 10.6),
                         (22.6, 10.6), (22.6, 12.3)], 1.2, B)
    # charger VBAT: J602.3 -> R610.2 side of the shunt on B.Cu
    j3 = b.pad("J602", "3")
    b.track("VBAT", [j3, (26.2, j3[1]), (26.2, 58.0)], 1.2, B)
    b.via("VBAT", 26.2, 58.0)


# ---------------------------------------------------------------- logic
def logic(b: Board):
    b.put("C521", 36.3, 7.3, 90)
    b.put("C701", 43.5, 6.4, 90)          # LMR36510 CIN: VIN pin 2 / PGND pin 1
    b.put("C523", 36.3, 21.6, 90)
    b.put("U701", 49.0, 6.0, 0)
    b.put("L701", 49.0, 15.0, 0)
    b.put("U702", 43.0, 40.0, 0)
    b.put("Y701", 35.0, 41.0, 0)
    b.put("J702", 51.5, 56.0, 0)
    b.put("U703", 42.0, 72.0, 0)
    b.put_edge("J701", 0, "b", 43.0, BOARD)
    near_all(b, {"C710": ("U702", "6"), "C712": ("U702", "6"), "C711": ("U702", "5"),
                 "C713": ("U702", "5"), "C714": ("U702", "10"), "C716": ("Y701", "1"),
                 "C717": ("Y701", "3"), "C720": ("U703", "3"),
                 "C702": ("U701", "3"), "C703": ("U701", "6"), "C704": ("U701", "7"),
                 "R701": ("U701", "5"), "R702": ("U701", "5"),
                 "C705": ("L701", "2"), "C706": ("L701", "2"), "C707": ("L701", "2"),
                 "JP701": ("U703", "7"), "JP702": ("U703", "6"), "D703": ("U703", "7")},
             max_d=12)


def silk(b: Board):
    """Refs on silk only for parts big enough to carry one; values stay on F.Fab."""
    for ref, fp in b.fps.items():
        fp.Value().SetVisible(False)
        r = b.placed.get(ref)
        big = r is not None and (r.x1 - r.x0) * (r.y1 - r.y0) > 18.0
        t = fp.Reference()
        t.SetVisible(big or ref.startswith(("U", "J", "H")))
        t.SetTextSize(pcbnew.VECTOR2I(800_000, 800_000))
        t.SetTextThickness(120_000)


def main() -> int:
    set_netclasses(HERE / f"{HERE.name}.kicad_pro")
    b = Board(HERE, HERE.name)
    b.setup(layers=4)
    # inner layers are planes: Specctra export marks them "power", Freerouting stays off
    b.b.SetLayerType(pcbnew.In1_Cu, pcbnew.LT_POWER)
    b.b.SetLayerType(pcbnew.In2_Cu, pcbnew.LT_POWER)
    b.outline(W, H)
    for i, (x, y) in enumerate(((3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5))):
        b.hole(x, y, f"H{i + 1}")
    for n in range(1, 5):
        channel(b, n)
    logic(b)
    power_path(b)
    bad = b.overlaps()
    if bad:
        print("OVERLAP:", ", ".join(bad))
    left = b.auto_all([r for r in b.fps if r not in b.placed and not r.startswith("H")],
                      lambda r: region_of(r, b.comps[r].sheet))
    if left:
        print("NOT PLACED:", " ".join(sorted(left)))
    silk(b)
    # Q501/Q601 VSON-8 0.65 mm pitch: the land pattern leaves 0.14 mm between gate pad 4
    # and source pad 3; allow it on these pads only (JLC/PCBWay min spacing 0.1 mm)
    for ref in ("Q501", "Q601"):
        for p in b.fps[ref].Pads():
            if p.GetNumber() in ("3", "4"):
                p.SetLocalClearance(120_000)
    full = Rect(0.6, 0.6, W - 0.6, H - 0.6)
    b.rect_zone("GND", pcbnew.In1_Cu, full, name="GND_In1")
    b.rect_zone("VSYS", pcbnew.In2_Cu, full, name="VSYS_In2")
    b.text("power-dist-lv rev A", 60, 94.2, 1.0)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
