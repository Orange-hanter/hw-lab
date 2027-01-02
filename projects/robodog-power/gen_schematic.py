#!/usr/bin/env python3
"""Generate robodog-power.kicad_sch: battery input, motor switch, 5 V and module port of the robodog.

    python3 gen_schematic.py && ../../hw check robodog-power

3S pack -> mini blade fuse -> P-FET against reverse polarity -> shunt -> VB
VB -> LM5060 + 2 x AON6354 -> VMOT, 8 joint boards: soft start, trip, emergency stop
VB -> LMR33630 -> +5 V: brain and, through an eFuse, the module; VB -> eFuse -> module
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
          comments=("Robodog power: fuse, reverse polarity, motor switch with emergency stop, 5 V 3 A, module port",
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
    kw.update(footprint=p["footprint"], fields={"MPN": mpn, "Manufacturer": p["manufacturer"], "LCSC": p["lcsc"]})
    at = (at[0] * G, at[1] * G)
    if axis:
        kw["text_at"] = ({"Reference": (1.27, 2.54, 0), "Value": (-1.27, 2.54, 0)} if ref[0] == "D"
                         else {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)})
    c = (s.place_axis(p["symbol"], ref, value, at=at, axis=axis, **kw) if axis
         else s.place(p["symbol"], ref, value, at=at, **kw))
    label(c, nets)
    return c


def rc(ref, value, at, a, b, mpn=None, fp=None):
    """Vertical two-pin passive; without an MPN it is a generic part, value + footprint is the spec."""
    if mpn:
        return part(ref, mpn, value, at, {1: a, 2: b}, axis="v")
    c = s.place_axis(f"Device:{ref[0]}", ref, value, at=(at[0] * G, at[1] * G), axis="v",
                     footprint=fp or {"R": "Resistor_SMD:R_0603_1608Metric", "C": "Capacitor_SMD:C_0603_1608Metric"}[ref[0]],
                     text_at={"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)})
    label(c, {1: a, 2: b})
    return c


R10, R1K, R10K, R100K, R220 = "0603WAF100JT5E", "0603WAF1001T5E", "0603WAF1002T5E", "0603WAF1003T5E", "0603WAF2200T5E"
R2K2, R3K3, R5K1 = "0603WAF2201T5E", "0603WAF3301T5E", "0603WAF5101T5E"
C100N, C22U, C10U50 = "CC0603KRX7R9BB104", "CL31A226KAHNNNE", "GRM32ER71H106KA12L"

def wires(ref, value, at, plus, fp):
    """Two soldered wires: 1 = minus, 2 = plus."""
    c = s.place("Connector_Generic:Conn_01x02", ref, value, at=(at[0] * G, at[1] * G), in_bom=False, footprint=f"Connector_Wire:SolderWire-{fp}")
    label(c, {1: "GND", 2: plus})


# ---------------------------------------------------------------- battery input
wires("J1", "BATTERY 3S", (28, 36), "VBAT_IN", "2.5sqmm_1x02_P7.2mm_D2.4mm_OD3.6mm")
part("F1", "3568", "15A mini", (46, 38), {1: "VBAT_IN", 2: "VFUSED"}, axis="v")
part("Q1", "AON6407", "AON6407", (64, 34), {5: "VFUSED", 4: "Q1_G", 1: "VP", 2: "VP", 3: "VP"})       # body diode towards VP
rc("R1", "100k", (84, 46), "Q1_G", "GND", R100K)
part("R2", "HoJLR2512-3W-5mR-1%", "5mR 1%", (100, 38), {1: "VP", 2: "VB"}, axis="v")
part("D1", "SMBJ13A", "SMBJ13A", (118, 38), {1: "VB", 2: "GND"}, axis="v")                             # 1 = K
part("C1", "RVT1H221M1010", "220uF 50V", (132, 38), {1: "VB", 2: "GND"}, axis="v")
rc("C2", "10uF 50V", (150, 38), "VB", "GND", C10U50)
part("U4", "INA226AIDGSR", "INA226", (190, 40), {
    10: "VP", 9: "VB", 8: "VB", 6: "+3V3", 7: "GND", 4: "SDA", 5: "SCL", 3: None, 2: "GND", 1: "GND"})
rc("C3", "100nF", (216, 40), "+3V3", "GND", C100N)
rc("R3", "2.2k", (230, 40), "+3V3", "SDA", R2K2)
rc("R4", "2.2k", (244, 40), "+3V3", "SCL", R2K2)

# ---------------------------------------------------------------- motor switch
part("U1", "LM5060MMX/NOPB", "LM5060", (64, 92), {
    1: "SENSE", 2: "VB", 3: "GND", 4: "UVLO", 5: "MOT_ON", 6: "GND", 7: "TIMER", 8: None, 9: "VMOT", 10: "GATE"})
rc("R5", "3.3k", (22, 84), "VB", "SENSE", R3K3)
rc("R6", "100k", (22, 104), "VB", "UVLO", R100K)
rc("R7", "22.1k 1%", (36, 104), "UVLO", "GND")
rc("C4", "47nF", (50, 118), "TIMER", "GND")
rc("C5", "100nF", (64, 118), "VB", "GND", C100N)
rc("C6", "10nF", (92, 118), "GATE", "GND", "CL10B103KB8NNNC")
for i, x in enumerate((116, 144)):
    rc(f"R{8 + i}", "10R", (x - 14, 92), "GATE", f"G{i + 1}", R10)
    part(f"Q{2 + i}", "AON6354", "AON6354", (x, 92), {5: "VB", 4: f"G{i + 1}", 1: "VMOT", 2: "VMOT", 3: "VMOT"})
rc("C7", "100nF", (160, 92), "VMOT", "GND", C100N)
part("D2", "KT-0603R", "MOTORS LIVE", (178, 88), {2: "VMOT", 1: "LED_MOT"}, axis="v")
rc("R10", "5.1k", (178, 112), "LED_MOT", "GND", R5K1)
for i, y in enumerate((88, 106)):
    wires(f"J{2 + i}", ("MOTORS FRONT", "MOTORS REAR")[i], (200, y), "VMOT", "1.5sqmm_1x02_P6mm_D1.7mm_OD3mm")
# the brain asks for the motors, the button breaks the request: 3.3 V on its wires
rc("R11", "1k", (226, 92), "MOT_EN", "STOP_A", R1K)
part("J4", "B2B-XH-A(LF)(SN)", "E-STOP NC", (244, 92), {1: "STOP_A", 2: "MOT_ON"})
rc("R12", "100k", (262, 92), "MOT_ON", "GND", R100K)
rc("C8", "100nF", (276, 92), "MOT_ON", "GND", C100N)

# ---------------------------------------------------------------- 5 V
part("J5", "B2B-XH-A(LF)(SN)", "POWER SWITCH", (22, 150), {1: "SW_A", 2: "SW_B"})
rc("R13", "1k", (38, 150), "VB", "SW_A", R1K)
rc("R14", "100k", (52, 150), "SW_B", "EN_5V", R100K)
rc("R15", "22.1k 1%", (66, 150), "EN_5V", "GND")
part("U2", "LMR33630ADDAR", "LMR33630A", (100, 150), {
    2: "VB", 3: "EN_5V", 1: "GND", 9: "GND", 4: None, 5: "FB", 6: "VCC", 7: "BOOT", 8: "SW"})
rc("C9", "10uF 50V", (22, 178), "VB", "GND", C10U50)
rc("C10", "220nF 50V", (38, 178), "VB", "GND", fp="Capacitor_SMD:C_0805_2012Metric")
rc("C11", "1uF", (52, 178), "VCC", "GND")
rc("C12", "100nF", (124, 150), "BOOT", "SW", C100N)
part("L1", "SRN6045TA-100M", "10uH", (138, 150), {1: "SW", 2: "+5V"}, axis="v")
rc("R16", "100k", (152, 150), "+5V", "FB", R100K)
rc("R17", "24.9k 1%", (168, 150), "FB", "GND")
for i in range(4):
    rc(f"C{13 + i}", "22uF 25V", (72 + 16 * i, 178), "+5V", "GND", C22U)
part("D3", "KT-0603YG", "5V", (138, 176), {2: "+5V", 1: "LED_5V"}, axis="v")
rc("R18", "1k", (152, 178), "LED_5V", "GND", R1K)

# ---------------------------------------------------------------- module port
for i, (vin, vout, ovc, x) in enumerate((("VB", "VMOD", None, 212), ("+5V", "+5V_MOD", "OVC5", 276))):
    n = i + 1
    part(f"U{5 + i}", "TPS259621DDAR", "TPS259621", (x, 150), {
        4: vin, 3: "MOD_EN", 2: f"DVDT{n}", 1: "GND", 9: "GND", 8: ovc, 5: vout, 6: "MOD_FLT", 7: f"ILM{n}"})
    rc(f"C{17 + 3 * i}", "47nF", (x - 22, 178), f"DVDT{n}", "GND")
    rc(f"C{18 + 3 * i}", "100nF", (x - 8, 178), vin, "GND", C100N)
    rc(f"C{19 + 3 * i}", "22uF 25V", (x + 6, 178), vout, "GND", C22U)
    rc(f"R{19 + i}", "470R 1%", (x + 22, 178), f"ILM{n}", "GND")
rc("R21", "402k 1%", (184, 200), "OVC5", "GND")
rc("R22", "100k", (200, 200), "MOD_EN", "GND", R100K)
rc("R23", "10k", (216, 200), "+3V3", "MOD_FLT", R10K)
part("D4", "KT-0603Y", "MODULE", (304, 144), {2: "+5V_MOD", 1: "LED_MOD"}, axis="v")
rc("R24", "1k", (304, 168), "LED_MOD", "GND", R1K)
part("J7", "S6B-XH-A(LF)(SN)", "MODULE", (164, 212), {
    1: "VMOD", 2: "GND", 3: "+5V_MOD", 4: "GND", 5: "TX_OUT", 6: "RX_IN"})
part("U7", "USBLC6-2SC6", "USBLC6-2SC6", (134, 212), {1: "TX_OUT", 6: "TX_OUT", 3: "RX_IN", 4: "RX_IN", 5: "+3V3", 2: "GND"})
rc("R25", "220R", (32, 212), "MOD_TX", "TX_OUT", R220)
rc("R26", "220R", (46, 212), "RX_IN", "MOD_RX", R220)

# ---------------------------------------------------------------- brain
part("J6", "SM12B-GHS-TB(LF)(SN)", "BRAIN", (100, 212), {
    1: "+5V", 2: "GND", 3: "+3V3", 4: "SDA", 5: "SCL", 6: "MOT_EN", 7: "MOT_ON_R", 8: "MOD_EN", 9: "MOD_FLT", 10: "MOD_TX", 11: "MOD_RX",
    12: "GND"})
rc("R27", "10k", (74, 210), "MOT_ON", "MOT_ON_R", R10K)
for i, net in enumerate(("VBAT_IN", "VFUSED", "VB", "GND", "+3V3", "+5V", "VMOT", "VP")):
    s.stub_label(s.power("PWR_FLAG", ((268 + 10 * (i % 4)) * G, (36 + 20 * (i // 4)) * G)), "1", net)
for x, y, t in ((14, 20, "BATTERY: 15 A fuse, reverse polarity, current and voltage"), (14, 68, "MOTOR SWITCH: 10 nF = 4 A into 1.6 mF, trips at 17-49 A after 9 ms, stays off"),
                (210, 78, "EMERGENCY STOP: normally closed button"), (14, 134, "5 V 3 A: brain and module"),
                (190, 134, "MODULE PORT: battery 1.9 A, 5 V 1.9 A"), (84, 198, "TO THE BRAIN: 3.3 V comes from there")):
    s.text((x * G, y * G), t, 1.8)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
