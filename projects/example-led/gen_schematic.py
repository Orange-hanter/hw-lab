#!/usr/bin/env python3
"""Generate example-led.kicad_sch from code (kisch route).

24 V field input -> polyfuse -> reverse-polarity Schottky -> LED + resistor.
Shows the AI-friendly flow: an agent edits this file, never the .kicad_sch;
coordinates come from library pin positions, so wires cannot miss pins.

    python3 gen_schematic.py && ../../hw check example-led
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kisch"))
from kisch import Sheet  # noqa: E402

NAME = HERE.name

s = Sheet(NAME, project=NAME, uuid_seed=NAME, paper="A4",
          title="${BOARD}", company="LianTech",
          comments=("24 V presence indicator, kisch example",))

f = lambda mpn, mfr, lcsc="": {"MPN": mpn, "Manufacturer": mfr, "LCSC": lcsc}

j1 = s.place("Connector_Generic:Conn_01x02", "J1", "24V_IN", at=(40.64, 60.96), mirror="y",
             footprint="TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
             fields=f("1715721", "Phoenix Contact"))
f1 = s.place_axis("Device:Polyfuse", "F1", "100mA", at=(55.88, 50.8), axis="h",
                  footprint="Fuse:Fuse_1206_3216Metric",
                  fields=f("0ZCJ0010FF2E", "Bel Fuse"))
d1 = s.place_axis("Device:D_Schottky", "D1", "SS16", at=(71.12, 50.8), axis="h", flip=True,
                  footprint="Diode_SMD:D_SMA",
                  fields=f("SS16", "MDD"))
r1 = s.place_axis("Device:R", "R1", "10k", at=(86.36, 60.96), axis="v",
                  footprint="Resistor_SMD:R_0603_1608Metric",
                  fields=f("0603WAF1002T5E", "UNI-ROYAL", "C25804"))
d2 = s.place_axis("Device:LED", "D2", "GREEN", at=(86.36, 78.74), axis="v", flip=True,
                  footprint="LED_SMD:LED_0603_1608Metric",
                  fields=f("KT-0603G", "Hubei KENTO"))

s.stub_label(j1, "1", "VIN_RAW")
s.pin_power(j1, "2", "GND")
s.stub_label(f1, "1", "VIN_RAW")
s.stub_label(f1, "2", "VIN_FUSED")
# Device:D_Schottky pin 1 = K, pin 2 = A (check the library, not intuition:
# the first version of this file had them swapped and only the ai-pack
# netlist view exposed it).
s.stub_label(d1, "2", "VIN_FUSED")   # anode
s.stub_label(d1, "1", "+24V")        # cathode, protected rail
s.stub_label(r1, "1", "+24V")
s.stub_label(r1, "2", "LED_A")
s.stub_label(d2, "2", "LED_A")
s.pin_power(d2, "1", "GND")

# Field-input rail and ground are driven from a connector: flag them for ERC.
flg = s.power("PWR_FLAG", (40.64, 40.64))
s.stub_label(flg, "1", "VIN_RAW")
flg2 = s.power("PWR_FLAG", (55.88, 91.44))
s.pin_power(flg2, "1", "GND")

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
