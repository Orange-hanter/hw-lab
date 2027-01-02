#!/usr/bin/env python3
"""Generate drill-press-ctl.kicad_pcb (placement, 24 V copper) with tools/kipcb.

    ../../hw pcb drill-press-ctl && ../../hw route drill-press-ctl --stitch 3

2 layers, 110 x 90 mm. Left 36 mm: the 24 V path J1 -> F1 -> J2, the only high current on the
board (11 A average): +24V / +24V_F on the left of x = 18, GND on the right of it, both layers,
stitched (docs/calculations.md). Logic, ADC and connectors to the right.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kipcb"))
import pcbnew  # noqa: E402
import kipcb  # noqa: E402
from kipcb import Board, Rect  # noqa: E402

kipcb.LOCAL_LIBS[HERE.name] = HERE / f"{HERE.name}.pretty"

W, H = 110.0, 90.0
BOARD = Rect(0.6, 0.6, W - 0.6, H - 0.6)
SPLIT = 18.0                      # border between the + and the GND copper

NETCLASSES = [
    # name, track, clearance, via d, via drill, patterns
    ("Default", 0.25, 0.2, 0.6, 0.3, []),
    ("Power", 1.0, 0.25, 1.0, 0.5, ["+24V", "+24V_F", "/FAN_DRV", "/LIGHT_DRV"]),
    ("Supply", 0.5, 0.2, 0.8, 0.4, ["+5V", "+3V3", "GND", "/VSYS", "/ESTOP_24V", "/K1_DRV"]),
]

# ref: (x, y, rotation)
PLACE = {
    # 24 V path
    "J1": (15.25, 12.5, 90), "F1": (14.0, 20.5, 270), "C4": (18.0, 33.0, 0), "D1": (18.0, 39.9, 0),
    "C1": (14.25, 50.5, 0), "C2": (14.25, 67.5, 0), "C3": (18.0, 77.3, 0), "J2": (15.3, 84.6, 0),
    # logic
    "U1": (46.0, 4.0, 0), "D2": (70.0, 12.0, 90), "J19": (31.0, 6.0, 0), "U4": (75.0, 40.0, 180),
    "U2": (42.0, 61.0, 0), "U3": (47.0, 73.0, 0), "BZ1": (80.0, 56.0, 0),
    # top edge, vertical connectors
    "J13": (71.0, 3.6, 0), "J14": (83.0, 3.6, 0), "J15": (95.5, 3.6, 0), "J16": (95.0, 19.0, 0),
    "J4": (80.0, 25.0, 0),
    # right edge, pin 1 on top
    "J7": (106.3, 11.5, 270), "J8": (106.3, 26.0, 270), "J9": (106.3, 43.0, 270),
    "J10": (106.3, 57.5, 270), "J11": (106.3, 67.0, 270), "J12": (106.3, 76.5, 270),
    # bottom
    "J3": (43.0, 84.2, 90), "J17": (61.0, 84.9, 0), "J18": (74.0, 84.9, 0), "J6": (87.0, 83.8, 0),
    "J5": (80.0, 71.0, 0),
    "Q2": (63.0, 76.0, 90), "Q3": (74.0, 76.0, 90), "Q1": (97.0, 82.0, 90), "Q4": (95.0, 47.0, 0),
    "Q5": (94.0, 57.0, 0),
}

# silk names: ref -> (text, x, y the name should be close to)
SILK = {
    "J1": ("J1 24V IN  + | -", 27.0, 8.0), "F1": ("F1 15A", 25.0, 27.0),
    "J2": ("J2 BRIDGE + | -", 27.0, 84.0), "J19": ("J19 G TX RX", 31.0, 16.0),
    "J13": ("J13 HALL", 73.5, 8.8), "J14": ("J14 DEPTH", 85.5, 8.8),
    "J15": ("J15 NTC M", 97.0, 8.8), "J16": ("J16 NTC BR", 95.0, 24.0),
    "J4": ("J4 ACS712", 82.5, 22.0),
    "J7": ("J7 OLED", 98.0, 15.0), "J8": ("J8 ENC", 98.0, 31.0), "J9": ("J9 START", 98.0, 46.0),
    "J10": ("J10 STOP NC", 96.0, 59.0), "J11": ("J11 PEDAL NO", 96.0, 68.0),
    "J12": ("J12 GUARD NC", 96.0, 77.0),
    "J3": ("J3 IBT-2", 47.0, 77.0), "J17": ("J17 FAN 24V", 63.0, 79.5),
    "J18": ("J18 LIGHT 24V", 76.0, 79.5), "J6": ("J6 RELAY", 89.0, 78.0),
    "J5": ("J5 E-STOP A:1-2 B:3-4", 86.0, 65.0),
    "": ("drill-press-ctl rev A", 60.0, 66.0),
}
SIZE = 0.9

# part -> (anchor ref, anchor pin): decoupling and input capacitors at their pin first
NEAR = [
    ("C5", "U2", "1"), ("C6", "U2", "3"), ("C8", "U3", "14"), ("C10", "U4", "16"), ("C11", "U4", "15"),
    ("C7", "U1", "36"),
    # capacitor at the Pico pin, series resistor next to it, pull-up at the connector
    ("C30", "U1", "16"), ("C31", "U1", "17"), ("C32", "U1", "19"), ("C33", "U1", "20"),
    ("C34", "U1", "15"), ("C35", "U1", "12"), ("C36", "U1", "14"), ("C37", "U1", "11"),
    ("R60", "C30", "1"), ("R61", "C31", "1"), ("R62", "C32", "1"), ("R63", "C33", "1"),
    ("R64", "C34", "1"), ("R65", "C35", "1"), ("R66", "C36", "1"), ("R67", "C37", "1"),
    ("R50", "J9", "1"), ("R51", "J10", "1"), ("R52", "J11", "1"), ("R53", "J12", "1"),
    ("R54", "J8", "3"), ("R55", "J8", "5"), ("R56", "J8", "4"), ("R57", "J13", "2"),
    # ADC: filter capacitor at the ADC pin
    ("C12", "U4", "1"), ("C13", "U4", "2"), ("C14", "U4", "3"), ("C15", "U4", "4"),
    ("C16", "U4", "5"), ("C17", "U4", "6"), ("C18", "U4", "7"), ("C19", "U4", "8"),
    ("D4", "J6", "1"), ("D5", "J17", "1"), ("D6", "BZ1", "1"), ("R5", "J3", "3"),
]


def set_netclasses(pro: Path):
    d = json.loads(pro.read_text())
    ns = d["net_settings"]
    base = ns["classes"][0]
    ns["classes"], pats = [], []
    for name, tw, cl, vd, vdr, p in NETCLASSES:
        c = dict(base)
        c.update(name=name, track_width=tw, clearance=cl, via_diameter=vd, via_drill=vdr,
                 priority=-1 if name == "Default" else len(ns["classes"]))
        ns["classes"].append(c)
        pats += [{"netclass": name, "pattern": x} for x in p]
    ns["netclass_patterns"] = pats
    # Freerouting necks down to 0.187 mm at a pad now and then; JLC/PCBWay make 0.127 mm
    d["board"]["design_settings"]["rules"]["min_track_width"] = 0.15
    pro.write_text(json.dumps(d, indent=2) + "\n")


def power_copper(b: Board):
    zones = (("+24V", 1.0, 0.8, SPLIT - 0.25, 27.0), ("+24V_F", 1.0, 30.0, SPLIT - 0.25, H - 0.8),
             ("GND", SPLIT + 0.25, 0.8, 35.5, H - 0.8))
    pads = [p.GetBoundingBox() for fp in b.fps.values() for p in fp.Pads()]
    for box in pads:
        box.Inflate(pcbnew.FromMM(1.0))
    for net, x0, y0, x1, y1 in zones:
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            b.rect_zone(net, layer, Rect(x0, y0, x1, y1), priority=5, name=f"{net}_wide")
        if net == "GND":
            continue                              # GND vias: hw route --stitch
        # stitch the two layers, off pads and screw heads
        y = y0 + 2.0
        while y < y1 - 1.0:
            x = x0 + 2.0
            while x < x1 - 0.8:
                q = b.P(x, y)
                if not any(box.Contains(q) for box in pads) \
                        and not any(k.inflate(1.0).hits(Rect(x, y, x, y)) for k in b.keepouts):
                    b.via(net, x, y, 1.0, 0.5)
                x += 3.0
            y += 3.0


def crossing(b: Board):
    """A track across the GND strip slits the layer it is on. The only way out of +24V_F to the
    right is below the GND pin of J2, where no bridge current flows; the rest is closed to tracks."""
    b.track("+24V_F", [(SPLIT - 1.0, 88.0), (37.0, 88.0)], 1.0)
    k = pcbnew.ZONE(b.b)
    k.SetIsRuleArea(True)
    k.SetDoNotAllowTracks(True)
    k.SetDoNotAllowVias(False)
    k.SetDoNotAllowZoneFills(False)
    k.SetDoNotAllowPads(False)
    k.SetDoNotAllowFootprints(False)
    k.SetLayerSet(pcbnew.LSET.AllCuMask())
    k.SetZoneName("gnd_strip")
    ol = k.Outline()
    ol.NewOutline()
    for x, y in ((SPLIT + 0.25, 15.0), (35.5, 15.0), (35.5, 86.5), (SPLIT + 0.25, 86.5)):
        q = b.P(x, y)
        ol.Append(q.x, q.y)
    b.b.Add(k)


def silk_names(b: Board):
    """Each name goes to the free spot nearest its wish point; parts placed later keep off it."""
    for text, x, y in SILK.values():
        w, h = len(text) * SIZE * 0.86 + 0.4, SIZE + 0.6
        spots = sorted(((dx * 0.5, dy * 0.5) for dx in range(-40, 41) for dy in range(-40, 41)),
                       key=lambda d: d[0] ** 2 + d[1] ** 2)
        for dx, dy in spots:
            r = Rect(x + dx - w / 2, y + dy - h / 2, x + dx + w / 2, y + dy + h / 2)
            if b.free("", r, BOARD, 0.1):
                b.text(text, r.cx, r.cy, SIZE)
                b.reserve(r)
                break
        else:
            print("NO ROOM for silk:", text)


def main() -> int:
    set_netclasses(HERE / f"{HERE.name}.kicad_pro")
    b = Board(HERE, HERE.name)
    b.setup(layers=2)
    b.outline(W, H)
    for i, (x, y) in enumerate(((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4))):
        b.hole(x, y, f"H{i + 1}")
    for ref, (x, y, rot) in PLACE.items():
        b.put(ref, x, y, rot)
    bad = b.overlaps()
    if bad:
        print("OVERLAP:", ", ".join(bad))
    silk_names(b)
    # passives stay out of the high current strip
    area = Rect(35.8, 0.6, W - 0.6, H - 0.6)
    for ref, anc, pin in NEAR:
        if not b.auto(ref, area, anchor=(anc, pin), max_d=16.0):
            print("NEAR FAILED:", ref)
    left = b.auto_all([r for r in b.fps if r not in b.placed and not r.startswith("H")],
                      lambda r: area, max_d=25.0)
    if left:
        print("NOT PLACED:", " ".join(sorted(left)))
    power_copper(b)
    crossing(b)
    for ref, fp in b.fps.items():                 # references go to F.Fab, names are drawn below
        fp.Value().SetVisible(False)
        fp.Reference().SetVisible(False)
        if ref.startswith("TP"):                  # as in the schematic: not in the BOM
            fp.SetExcludedFromBOM(True)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
