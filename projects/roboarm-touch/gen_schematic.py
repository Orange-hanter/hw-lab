#!/usr/bin/env python3
"""Generate roboarm-touch.kicad_sch: Hall sensor board in a finger of the RoboArm.

    python3 gen_schematic.py && ../../hw erc roboarm-touch

One TMAG5273 over the magnet of the pad, four wires. Two boards on one bus: A1 (0x35) in the left finger, B1 (0x22) in the right one.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NAME = HERE.name
sys.path.insert(0, str(ROOT / "tools" / "kisch"))
from kisch import Sheet  # noqa: E402

PARTS = {r["mpn"]: r for r in csv.DictReader((ROOT / "lib" / "parts.csv").open(newline=""))}
G = 1.27

s = Sheet(NAME, project=NAME, uuid_seed=NAME, paper="A4", title="${BOARD}", company="LianTech",
          comments=("RoboArm tactile finger: 3-axis Hall sensor under the magnet of the pad",
                    "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))


def part(ref, mpn, value, at, nets, axis=None):
    p = PARTS[mpn]
    kw = dict(footprint=p["footprint"], fields={"MPN": mpn, "Manufacturer": p["manufacturer"], "LCSC": p["lcsc"]})
    at = (at[0] * G, at[1] * G)
    if axis:
        kw["text_at"] = {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)}
    c = s.place_axis(p["symbol"], ref, value, at=at, axis=axis, **kw) if axis else s.place(p["symbol"], ref, value, at=at, **kw)
    for pin, net in nets.items():
        s.stub_label(c, str(pin), net) if net else s.nc_pin(c, str(pin))


part("U1", "TMAG5273A1QDBVR", "TMAG5273A1 left, B1 right", (80, 60), {4: "+3V3", 2: "GND", 3: "GND", 5: None, 1: "SCL", 6: "SDA"})
part("C1", "CC0603KRX7R9BB104", "100nF", (110, 60), {1: "+3V3", 2: "GND"}, axis="v")
for i, net in enumerate(("SCL", "GND", "SDA", "+3V3")):                          # order of the pads along the board, no crossing
    c = s.place("Connector:TestPoint", f"W{i + 1}", net, at=((44 + 8 * i) * G, 40 * G), in_bom=False,
                footprint="Connector_Wire:SolderWirePad_1x01_SMD_1x2mm")
    s.stub_label(c, "1", net)
for i, net in enumerate(("+3V3", "GND")):
    s.stub_label(s.power("PWR_FLAG", ((100 + 12 * i) * G, 84 * G)), "1", net)
for x, y, t in ((40, 32, "WIRES to J6 of roboarm-ctrl; pull-ups are there"),
                (66, 46, "INT is not used: firmware sets MASK_INTB")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
