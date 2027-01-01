#!/usr/bin/env python3
"""Generate robodog-foot.kicad_sch: optical sensor in a foot of the robodog.

    python3 gen_schematic.py && ../../hw erc robodog-foot

One TCPT1300X01 and three wires. The LED resistor and the load of the phototransistor are on robodog-joint, so a wire shorted in the knee burns nothing.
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
          comments=("Robodog foot: the shutter of the spring cap covers a slotted photo sensor",
                    "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))

p = PARTS["TCPT1300X01"]
u1 = s.place(p["symbol"], "U1", "TCPT1300X01", at=(80 * G, 60 * G), footprint=p["footprint"], text_at={"Reference": (0, -8.89, 0), "Value": (0, -6.35, 0)},
             fields={"MPN": p["mpn"], "Manufacturer": p["manufacturer"], "LCSC": p["lcsc"]})
for pin, net in {1: "+3V3", 2: "LED_K", 3: "+3V3", 4: "OUT"}.items():
    s.stub_label(u1, str(pin), net)
for i, net in enumerate(("LED_K", "+3V3", "OUT")):                               # order along the board, no crossing
    c = s.place("Connector:TestPoint", f"W{i + 1}", net, at=((44 + 8 * i) * G, 40 * G), in_bom=False,
                footprint="Connector_Wire:SolderWirePad_1x01_SMD_1x2mm")
    s.stub_label(c, "1", net)
s.stub_label(s.power("PWR_FLAG", (100 * G, 84 * G)), "1", "+3V3")
for x, y, t in ((40, 32, "WIRES to J3 of robodog-joint: LED resistor 200R and load 3.3k are there"),
                (66, 48, "LED 9.4 mA, switched at 1 kHz to take daylight out")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
