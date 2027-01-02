#!/usr/bin/env python3
"""Generate robodog-joint.kicad_sch: FOC driver of one robodog joint, sits on the back of the motor.

    python3 gen_schematic.py && ../../hw check robodog-joint

3S battery -> AT32M412 (op-amps inside) + DRV8300 + 6 x AON6354, MT6701 on the motor axis, CAN 1 Mbit/s.
Values: docs/calculations.md.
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

s = Sheet(NAME, project=NAME, uuid_seed=NAME, paper="A3", title="${BOARD}", company="LianTech",
          comments=("Robodog joint FOC driver: 3S, 18 A peak, CAN 1 Mbit/s, encoder on the motor axis",
                    "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))


def label(c, nets):
    for pin, net in nets.items():
        if net is None:
            s.nc_pin(c, str(pin))
        else:
            s.stub_label(c, str(pin), net)


def part(ref, mpn, value, at, nets, axis=None, **kw):
    """Place a part (`at` in 1.27 mm grid units) and label its pins: {pin: net}, None = NC."""
    p = PARTS[mpn]
    kw.update(footprint=p["footprint"], fields={"MPN": mpn, "Manufacturer": p["manufacturer"],
                                                "LCSC": p["lcsc"]})
    at = (at[0] * G, at[1] * G)
    if axis == "v":                         # values are longer than the symbol body
        kw["text_at"] = ({"Reference": (1.27, 2.54, 0), "Value": (-1.27, 2.54, 0)} if ref[0] == "D"
                         else {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)})
    c = (s.place_axis(p["symbol"], ref, value, at=at, axis=axis, **kw) if axis
         else s.place(p["symbol"], ref, value, at=at, **kw))
    label(c, nets)
    return c


def rc(ref, value, at, a, b, mpn=None, fp=None, **kw):
    """Vertical two-pin passive; without an MPN it is a generic part, value + footprint is the spec."""
    if mpn:
        return part(ref, mpn, value, at, {1: a, 2: b}, axis="v", **kw)
    c = s.place_axis(f"Device:{ref[0]}", ref, value, at=(at[0] * G, at[1] * G), axis="v",
                     footprint=fp or {"R": "Resistor_SMD:R_0603_1608Metric",
                                      "C": "Capacitor_SMD:C_0603_1608Metric"}[ref[0]],
                     text_at={"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)}, **kw)
    label(c, {1: a, 2: b})
    return c


def pad(ref, net, at, big=False):
    c = s.place("Connector:TestPoint", ref, net, at=(at[0] * G, at[1] * G), in_bom=False,
                footprint="TestPoint:TestPoint_THTPad_D3.0mm_Drill1.5mm" if big
                else "TestPoint:TestPoint_Pad_D1.5mm")
    label(c, {1: net})


R10, R1K, R10K, R100K = "0603WAF100JT5E", "0603WAF1001T5E", "0603WAF1002T5E", "0603WAF1003T5E"
C100N, C10U, C22U = "CC0603KRX7R9BB104", "CL21A106KAYNNNE", "CL31A226KAHNNNE"

# ---------------------------------------------------------------- battery input
pad("TP1", "VBAT", (18, 34), big=True)
pad("TP2", "GND", (30, 34), big=True)
part("D1", "SMBJ15A", "SMBJ15A", (44, 38), {1: "VBAT", 2: "GND"}, axis="v")        # 1 = K
for i in range(4):
    rc(f"C{i + 1}", "22uF 25V X5R", (62 + 18 * i, 38), "VBAT", "GND", C22U)
part("C5", "RVT1E101M0607", "100uF 25V", (134, 38), {1: "VBAT", 2: "GND"}, axis="v")
rc("R1", "10R", (152, 38), "VBAT", "GVDD", R10)
part("D2", "BZT52C18", "18V", (166, 38), {1: "GVDD", 2: "GND"}, axis="v")
rc("C6", "10uF 25V", (180, 38), "GVDD", "GND", C10U)

# ---------------------------------------------------------------- 3.3 V
part("U3", "TPS54202DDCR", "TPS54202", (220, 40), {
    3: "VBAT", 5: None, 1: "GND", 6: "BOOT", 2: "SW", 4: "FB"})
rc("C7", "10uF 25V", (198, 38), "VBAT", "GND", C10U)
rc("C8", "100nF", (244, 38), "BOOT", "SW", C100N)
part("L1", "SWPA4030S100MT", "10uH", (256, 38), {1: "SW", 2: "+3V3"}, axis="v")
rc("R2", "100k", (268, 38), "+3V3", "FB", R100K)
rc("R3", "22.1k", (280, 38), "FB", "GND")
rc("C9", "56pF", (292, 38), "+3V3", "FB")
rc("C10", "22uF", (304, 38), "+3V3", "GND", C22U)
rc("C11", "22uF", (316, 38), "+3V3", "GND", C22U)

# ---------------------------------------------------------------- MCU
nc = dict.fromkeys((1, 2, 3, 4, 8, 9, 12, 19, 20, 23, 24, 35, 36, 38, 39, 40, 45, 46))
part("U1", "AT32M412CBT7", "AT32M412CBT7", (60, 110), {
    **nc, 48: "+3V3", 47: "GND", 7: "NRST", 44: "BOOT0", 5: "XIN", 6: "XOUT",
    10: "VBAT_SNS", 11: "ISNS_A", 17: "ISNS_B", 18: "ISNS_C", 13: "NTC_MOT", 22: "NTC_FET",
    14: "ENC_CS", 15: "ENC_SCK", 16: "ENC_DO",
    29: "INHA", 30: "INHB", 31: "INHC", 26: "INLA", 27: "INLB", 28: "INLC",
    32: "CAN_RX", 33: "CAN_TX", 34: "SWDIO", 37: "SWCLK", 42: "UART_TX", 43: "UART_RX", 41: "LED",
    21: "FOOT_DRV", 25: "FOOT_ADC"})
rc("C12", "100nF", (18, 164), "+3V3", "GND", C100N)
rc("C13", "10uF", (30, 164), "+3V3", "GND", C10U)
rc("C14", "100nF", (42, 164), "NRST", "GND", C100N)
rc("R4", "1k", (54, 164), "BOOT0", "GND", R1K)
part("Y1", "X32258MOB4SI", "8MHz", (74, 164), {1: "XIN", 3: "XOUT", 2: "GND", 4: "GND"})
rc("C15", "12pF TODO CL", (92, 164), "XIN", "GND")
rc("C16", "12pF TODO CL", (108, 164), "XOUT", "GND")

# ---------------------------------------------------------------- gate driver and bridge
part("U2", "DRV8300DPWR", "DRV8300DPW", (138, 100), {
    1: "INHA", 2: "INHB", 3: "INHC", 4: "INLA", 5: "INLB", 6: "INLC", 7: "GVDD", 8: "GND",
    20: "BSTA", 19: "GHA", 18: "PHA", 11: "GLA", 17: "BSTB", 16: "GHB", 15: "PHB", 10: "GLB",
    14: "BSTC", 13: "GHC", 12: "PHC", 9: "GLC"})
rc("C17", "100nF", (120, 128), "GVDD", "GND", C100N)
for i, ph in enumerate("ABC"):
    x, sh = 180 + 52 * i, f"SH{ph}"
    rc(f"C{18 + i}", "1uF 25V", (134 + 16 * i, 128), f"BST{ph}", f"PH{ph}")
    rc(f"R{5 + 2 * i}", "10R", (x, 84), f"GH{ph}", f"GH{ph}_Q", R10)
    rc(f"R{6 + 2 * i}", "10R", (x, 116), f"GL{ph}", f"GL{ph}_Q", R10)
    part(f"Q{1 + 2 * i}", "AON6354", "AON6354", (x + 20, 84),
         {4: f"GH{ph}_Q", 5: "VBAT", 1: f"PH{ph}", 2: f"PH{ph}", 3: f"PH{ph}"})
    part(f"Q{2 + 2 * i}", "AON6354", "AON6354", (x + 20, 116),
         {4: f"GL{ph}_Q", 5: f"PH{ph}", 1: sh, 2: sh, 3: sh})
    part(f"R{11 + i}", "HoJLR2512-3W-5mR-1%", "5mR 1% 3W", (x + 20, 146), {1: sh, 2: "GND"}, axis="v")
    pad(f"TP{3 + i}", f"PH{ph}", (x + 34, 98), big=True)
    # shunt -> op-amp input: zero current sits at 3.3 V / 31, PGA gain 16 inside the MCU
    rc(f"R{14 + i}", "1k", (180 + 52 * i, 174), sh, f"ISNS_{ph}", R1K)
    rc(f"R{17 + i}", "30k 1%", (192 + 52 * i, 174), "+3V3", f"ISNS_{ph}")
    rc(f"C{21 + i}", "100pF", (206 + 52 * i, 174), f"ISNS_{ph}", "GND")

# ---------------------------------------------------------------- encoder, CAN, measurements
part("U4", "MT6701CT-STD-R", "MT6701CT", (30, 207), {
    1: "+3V3", 2: "+3V3", 3: None, 4: "GND", 5: None, 6: "ENC_DO", 7: "ENC_SCK", 8: "ENC_CS"})
rc("C24", "100nF", (52, 206), "+3V3", "GND", C100N)
part("U5", "SN65HVD230DR", "SN65HVD230", (78, 206), {
    1: "CAN_TX", 4: "CAN_RX", 3: "+3V3", 2: "GND", 5: None, 6: "CANL", 7: "CANH", 8: "GND"})
rc("C25", "100nF", (102, 206), "+3V3", "GND", C100N)
part("D3", "NUP2105LT1G", "NUP2105L", (118, 206), {1: "CANH", 2: "CANL", 3: "GND"})
rc("R20", "120R", (134, 206), "CANH", "CANL", dnp=True)
for ref, x in (("J1", 150), ("J2", 166)):
    part(ref, "SM03B-GHS-TB(LF)(SN)", "CAN", (x, 206), {1: "CANH", 2: "GND", 3: "CANL"}, mirror="y")
rc("R21", "100k", (182, 206), "VBAT", "VBAT_SNS", R100K)
rc("R22", "22.1k", (194, 206), "VBAT_SNS", "GND")
rc("C26", "100nF", (206, 206), "VBAT_SNS", "GND", C100N)
rc("R23", "10k", (124, 164), "+3V3", "NTC_FET", R10K)
part("TH1", "NCP18XH103F03RB", "10k", (136, 164), {1: "NTC_FET", 2: "GND"}, axis="v")
rc("R24", "10k", (150, 164), "+3V3", "NTC_MOT", R10K)
pad("TP6", "NTC_MOT", (162, 164))
pad("TP7", "GND", (170, 164))
part("D4", "KT-0603R", "red", (216, 206), {2: "LED_A", 1: "GND"}, axis="v")
rc("R25", "1k", (226, 206), "LED", "LED_A", R1K)
# foot sensor, robodog-foot: LED between 3.3 V and PB10 (15 mA at 0.4 V), phototransistor into R27, ADC12_IN12. Only the knee boards need it
part("J3", "SM04B-GHS-TB(LF)(SN)", "FOOT", (24, 60), {1: "+3V3", 2: "FOOT_LED", 3: "FOOT_OUT", 4: "GND"}, mirror="y")
rc("R26", "200R", (52, 58), "FOOT_LED", "FOOT_DRV", "0603WAF2000T5E")
rc("R27", "3.3k", (70, 58), "FOOT_OUT", "GND", "0603WAF3301T5E")
rc("R28", "1k", (88, 58), "FOOT_OUT", "FOOT_ADC", R1K)
rc("C27", "1nF", (106, 58), "FOOT_ADC", "GND")
for i, net in enumerate(("+3V3", "GND", "SWDIO", "SWCLK", "NRST", "UART_TX", "UART_RX")):
    pad(f"TP{8 + i}", net, (18 + 14 * i, 186))

for i, net in enumerate(("VBAT", "GND", "+3V3", "GVDD")):
    s.stub_label(s.power("PWR_FLAG", ((124 + 14 * i) * G, 188 * G)), "1", net)

for x, y, t in (
        (14, 22, "BATTERY 3S, 9.9-12.6 V. No reverse polarity protection here: it is on the wiring hub"),
        (14, 51, "FOOT SENSOR, 9.4 mA"), (148, 22, "GATE SUPPLY = VBAT"), (194, 22, "3.3 V (DS table 7-2)"),
        (14, 72, "MCU: TMR1 bridge, OP1-OP3 with PGA x16, CMP1/CMP2 trip the timer brake"),
        (120, 72, "DRV8300, 200 ns dead time"), (176, 72, "BRIDGE, low-side shunts"),
        (176, 162, "CURRENT INPUTS: 77.4 mV/A after x16, 1.70 V at zero"),
        (14, 178, "SWD + UART pads"), (38, 194, "ENCODER on the motor axis"), (66, 196, "CAN: R20 only on the last board"),
        (178, 196, "VBAT, LED"), (120, 152, "TEMPERATURE: TH1 at the bridge, TP6 = NTC glued to the stator")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
