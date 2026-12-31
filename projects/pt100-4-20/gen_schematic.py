#!/usr/bin/env python3
"""Generate pt100-4-20.kicad_sch: loop-powered Pt100 (3-wire) -> 4-20 mA on XTR105.

    python3 gen_schematic.py && ../../hw check pt100-4-20

Topology: TI SBOS061D fig. 6-3 (3-wire RTD, Q2 open-sensor detection), fig. 7-4 (input RC
filter), fig. 6-4 (bridge + TVS). Values: docs/calculations.md.

Zero and span resistors are a precision resistor with a large one in parallel. The parallel
position takes either a fixed 0603 (R4/R6, default) or a 10k multiturn trimmer (RV1/RV2):
fit one of the two, never both.

build() also draws ../pt100-4-20-head (round, head-mount): no trimmers, and a second clamp
stage R10 + D3 behind the bridge.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "kisch"))
from kisch import Sheet  # noqa: E402

PARTS = {r["mpn"]: r for r in csv.DictReader((ROOT / "lib" / "parts.csv").open(newline=""))}


def build(name: str, out: Path, head: bool = False):
    s = Sheet(name, project=name, uuid_seed=name, paper="A4", title="${BOARD}", company="LianTech",
              comments=("Pt100 3-wire, -50..+150 C, 4-20 mA loop-powered 24 V",
                        "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))


    def part(ref, mpn, value, at, axis=None, flip=False, dnp=False, **kw):
        p = PARTS[mpn]
        kw.update(footprint=p["footprint"], dnp=dnp,
                  fields={"MPN": mpn, "Manufacturer": p["manufacturer"], "LCSC": p["lcsc"]})
        if ref[0] in "RC" and ref[1] != "V":      # values are longer than the symbol body
            kw["text_at"] = {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)}
        if axis:
            return s.place_axis(p["symbol"], ref, value, at=at, axis=axis, flip=flip, **kw)
        return s.place(p["symbol"], ref, value, at=at, **kw)


    def nets(comp, **pins):
        for pin, net in pins.items():
            s.stub_label(comp, pin.lstrip("p"), net)


    # ---------------------------------------------------------------- transmitter
    u1 = part("U1", "XTR105UA/2K5", "XTR105UA", (149.86, 88.9))
    nets(u1, p1="RTD1_IR1", p14="RTD2", p13="VIN_P", p4="RG_A", p3="RG_B", p2="VIN_N", p12="VLIN",
         p10="V+", p9="Q1_B", p8="Q1_E", p7="IO", p6="IRET")
    s.nc_pin(u1, "11")
    s.nc_pin(u1, "5")

    # ---------------------------------------------------------------- sensor input
    j2 = part("J2", "KF301-5.0-3P", "RTD", (25.4, 45.72), mirror="y")
    nets(j2, p1="RTD1", p2="RTD2", p3="RTD3")
    q2 = part("Q2", "MMBT2222ALT1G", "MMBT2222A", (60.96, 45.72))
    nets(q2, p1="RTD1", p3="RTD2", p2="RTD3")
    r7 = part("R7", "0603WAF1001T5E", "1k", (81.28, 45.72), "v")
    nets(r7, p1="RTD3", p2="IRET")
    c2 = part("C2", "CL10B103KB8NNNC", "10nF 50V X7R", (99.06, 45.72), "v")
    nets(c2, p1="RTD3", p2="IRET")

    # ---------------------------------------------------------------- zero: RZ = R3 || (R4 or RV1)
    r3 = part("R3", "RT0603BRD0782RL", "82R 0.1%", (25.4, 83.82), "v")
    nets(r3, p1="RTD1_IR1", p2="RTD1")
    r4 = part("R4", "0603WAF3901T5E", "3.9k 1%", (50.8, 83.82), "v")
    nets(r4, p1="RTD1_IR1", p2="RTD1")
    if not head:
        rv1 = part("RV1", "3296W-1-103", "10k ZERO", (76.2, 83.82), dnp=True)
        nets(rv1, p1="RTD1_IR1", p2="RTD1", p3="RTD1")

    # ---------------------------------------------------------------- span: RG = R5 || (R6 or RV2)
    r5 = part("R5", "ARG03BTC1650", "165R 0.1%", (25.4, 119.38), "v")
    nets(r5, p1="RG_A", p2="RG_B")
    r6 = part("R6", "0603WAF4221T5E", "4.22k 1%", (50.8, 119.38), "v")
    nets(r6, p1="RG_A", p2="RG_B")
    if not head:
        rv2 = part("RV2", "3296W-1-103", "10k SPAN", (76.2, 119.38), dnp=True)
        nets(rv2, p1="RG_A", p2="RG_B", p3="RG_B")

    # ---------------------------------------------------------------- linearisation, input RC
    r1 = part("R1", "0603WAF1622T5E", "16.2k 1%", (25.4, 154.94), "v")
    nets(r1, p1="VLIN", p2="RTD2")
    r2 = part("R2", "0603WAF1872T5E", "18.7k 1%", (43.18, 154.94), "v")
    nets(r2, p1="VLIN", p2="RTD1_IR1")
    r8 = part("R8", "0603WAF1001T5E", "1k", (66.04, 154.94), "v")
    nets(r8, p1="RTD2", p2="VIN_P")
    c3 = part("C3", "CL10B103KB8NNNC", "10nF 50V X7R", (83.82, 154.94), "v")
    nets(c3, p1="VIN_P", p2="IRET")
    r9 = part("R9", "0603WAF1001T5E", "1k", (109.22, 154.94), "v")
    nets(r9, p1="RTD1_IR1", p2="VIN_N")
    c4 = part("C4", "CL10B103KB8NNNC", "10nF 50V X7R", (127.0, 154.94), "v")
    nets(c4, p1="VIN_N", p2="IRET")

    # ---------------------------------------------------------------- output stage, protection
    q1 = part("Q1", "BCP56-16TX", "BCP56-16", (200.66, 88.9))
    nets(q1, p1="Q1_B", p2="V+", p4="V+", p3="Q1_E")
    c1 = part("C1", "CL10B103KB8NNNC", "10nF 50V X7R", (223.52, 88.9), "v")
    nets(c1, p1="V+", p2="IO")
    d2 = part("D2", "MB6S-46MIL", "MB6S", (218.44, 45.72))
    nets(d2, p1="LOOP_B", p2="LOOP_A", p3="V_BR" if head else "V+", p4="IO")
    if head:
        # D1 passes up to 45 V at full pulse, XTR105 stands 40 V: R10 leaves D3 a fraction of
        # an ampere, where it clamps near its breakdown voltage (31..35 V)
        r10 = part("R10", "RC1206FR-0747RL", "47R 1206", (248.92, 88.9), "v")
        nets(r10, p1="V_BR", p2="V+")
        d3 = part("D3", "SMAJ28A", "SMAJ28A", (274.32, 88.9), "v")
        nets(d3, p1="V+", p2="IO")            # Device:D_Zener: pin 1 = K, pin 2 = A
    d1 = part("D1", "SMBJ28CA", "SMBJ28CA", (246.38, 63.5), "h")
    nets(d1, p1="LOOP_A", p2="LOOP_B")
    j1 = part("J1", "KF301-5.0-2P", "LOOP 24V", (269.24, 45.72))
    nets(j1, p1="LOOP_A", p2="LOOP_B")

    # V+ is fed through the bridge (passive pins): tell ERC it is a supply
    flg = s.power("PWR_FLAG", (177.8, 45.72))
    s.stub_label(flg, "1", "V+")

    for x, y, t in (
            (20.32, 27.94, "SENSOR INPUT (3-wire): 1 and 2 = opposite ends, 3 = same end as 1"),
            (20.32, 68.58, "ZERO  RZ = R3 || R4 = 80.31 (need 80.306).  " + ("Calibration: change R4" if head else "Trimmer version: RV1 instead of R4")),
            (20.32, 104.14, "SPAN  RG = R5 || R6 = 158.79 (need 158.76).  " + ("Calibration: change R6" if head else "Trimmer version: RV2 instead of R6")),
            (20.32, 139.7, "LINEARISATION"),
            (60.96, 139.7, "INPUT RC (SBOS061D fig. 7-4)"),
            (185.42, 27.94, "LOOP: polarity-free input, TVS, 24 V +-10 %"),
            (185.42, 73.66, "PASS TRANSISTOR (up to 0.5 W)"),
            (134.62, 66.04, "TRANSMITTER")):
        s.text((round(x / 1.27) * 1.27, round(y / 1.27) * 1.27), t, 1.5)

    errs = s.validate()
    if errs:
        sys.exit("\n".join(errs))
    s.write(out / f"{name}.kicad_sch", root_page="1")
    print(f"wrote {name}.kicad_sch ({len(s.comps)} symbols)")


if __name__ == "__main__":
    build(HERE.name, HERE)
