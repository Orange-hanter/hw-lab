#!/usr/bin/env python3
"""Generate roboarm-ctrl.kicad_sch: controller of the RoboArm, 7 servos.

    python3 gen_schematic.py && ../../hw erc roboarm-ctrl

12 V in -> fuse -> external 12/6 V module -> electronic switch with emergency stop -> 7 servos with current measurement.
ESP32-WROOM-32E, PCA9685 for the pulses, 3 x INA3221, USB-C. Values: docs/calculations.md.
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
          comments=("RoboArm controller: 7 servos at 6 V, current sense, emergency stop",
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


R1K, R10K, R100K = "0603WAF1001T5E", "0603WAF1002T5E", "0603WAF1003T5E"
C100N, C10U, C22U = "CC0603KRX7R9BB104", "CL21A106KAYNNNE", "CL31A226KAHNNNE"

# ---------------------------------------------------------------- 12 V input and the external 6 V module
part("J1", "1715721", "12V IN", (22, 34), {1: "VIN", 2: "GND"}, mirror="y")
part("F1", "0451005.MRL", "5A", (38, 38), {1: "VIN", 2: "V12F"}, axis="v")
part("D1", "SMBJ15A", "SMBJ15A", (54, 38), {1: "V12F", 2: "GND"}, axis="v")        # 1 = K; blows F1 if the input is reversed
part("R1", "PA2512FKM7W0R005E", "5mR 2W", (72, 38), {1: "V12F", 2: "V12"}, axis="v")
rc("C1", "22uF 25V", (90, 38), "V12", "GND", C22U)
part("J2", "1715721", "12V TO MODULE", (110, 34), {1: "V12", 2: "GND"}, mirror="y")
part("J3", "1715721", "6V FROM MODULE", (132, 34), {1: "V6", 2: "GND"}, mirror="y")

# ---------------------------------------------------------------- servo supply switch
part("Q1", "AON6354", "AON6354", (168, 38), {5: "V6", 4: "GATE", 1: "V6S", 2: "V6S", 3: "V6S"})
rc("R2", "100k", (186, 38), "V12", "GATE", R100K)
rc("C2", "100nF", (198, 38), "GATE", "GND", C100N)
part("Q2", "BSS138LT1G", "BSS138", (216, 38), {1: "OFF", 2: "GND", 3: "GATE"})
rc("R3", "100k", (232, 38), "V12", "OFF", R100K)
part("Q3", "BSS138LT1G", "BSS138", (250, 34), {1: "RAIL_HOLD", 2: "AND", 3: "OFF"})
part("Q4", "BSS138LT1G", "BSS138", (250, 58), {1: "STOP_OK", 2: "GND", 3: "AND"})
rc("R4", "1k", (268, 38), "RAIL_EN", "RAIL_HOLD", R1K)
rc("C3", "22uF 25V", (280, 38), "RAIL_HOLD", "GND", C22U)                          # carries the arm over a restart of the ESP32
rc("R5", "100k", (294, 38), "RAIL_HOLD", "GND", R100K)
part("J4", "1715721", "STOP NC", (312, 34), {1: "STOP_V", 2: "STOP_OK"})
rc("R6", "1k", (268, 66), "+3V3", "STOP_V", R1K)
rc("R7", "10k", (280, 66), "STOP_OK", "GND", R10K)
rc("C4", "100nF", (294, 66), "STOP_OK", "GND", C100N)
for i in range(2):
    part(f"C{5 + i}", "EEEFK1C102SP", "1000uF 16V", (150 + 18 * i, 66), {1: "V6S", 2: "GND"}, axis="v")
rc("R8", "1k", (186, 66), "V6S", "LED_6V", R1K)
part("D2", "KT-0603R", "red", (200, 66), {2: "LED_6V", 1: "GND"}, axis="v")

# ---------------------------------------------------------------- 3.3 V from the 12 V input or USB
part("D3", "SS14-E3/61T", "SS14", (22, 72), {2: "V12", 1: "VLOGIC"}, axis="v")
part("D4", "SS14-E3/61T", "SS14", (36, 72), {2: "VBUS", 1: "VLOGIC"}, axis="v")
rc("C7", "10uF 25V", (50, 72), "VLOGIC", "GND", C10U)
part("U1", "TPS54202DDCR", "TPS54202", (70, 74), {3: "VLOGIC", 5: None, 1: "GND", 6: "BOOT", 2: "SW", 4: "FB"})
rc("C8", "100nF", (92, 72), "BOOT", "SW", C100N)
part("L1", "SWPA4030S100MT", "10uH", (104, 72), {1: "SW", 2: "+3V3"}, axis="v")
rc("R9", "100k", (116, 72), "+3V3", "FB", R100K)
rc("R10", "22.1k", (116, 92), "FB", "GND")
rc("C9", "56pF", (128, 72), "+3V3", "FB")
rc("C10", "22uF", (104, 92), "+3V3", "GND", C22U)
rc("C11", "22uF", (128, 92), "+3V3", "GND", C22U)

# ---------------------------------------------------------------- ESP32
part("U2", "ESP32-WROOM-32E-N4", "ESP32-WROOM-32E", (70, 140), {
    **dict.fromkeys((4, 5, 6, 11, 12, 13, 14, 16, 17, 18, 19, 20, 21, 22, 23, 24, 26, 27, 28, 29, 30, 31, 32, 37)),
    2: "+3V3", "[1,15,38,39]": "GND", 3: "EN", 25: "IO0", 7: "STOP_OK", 10: "RAIL_EN", 33: "SDA", 36: "SCL", 8: "T_SDA", 9: "T_SCL", 34: "RXD", 35: "TXD"})
rc("C12", "10uF", (22, 112), "+3V3", "GND", C10U)
rc("C13", "100nF", (34, 112), "+3V3", "GND", C100N)
rc("R11", "10k", (22, 132), "+3V3", "EN", R10K)
rc("C14", "1uF", (34, 132), "EN", "GND")
rc("R12", "10k", (22, 152), "+3V3", "IO0", R10K)
rc("R13", "4.7k", (106, 112), "+3V3", "SDA")
rc("R14", "4.7k", (118, 112), "+3V3", "SCL")

# ---------------------------------------------------------------- tactile fingers: a bus of their own, a broken cable must not stop the pulses
part("R40", "1206W4F470JT5E", "47R", (108, 148), {1: "+3V3", 2: "T_3V3"}, axis="v")        # a short in the cable: 70 mA, 0.23 W, the ESP32 lives
rc("R41", "2.2k", (120, 148), "T_3V3", "T_SDA", "0603WAF2201T5E")
rc("R42", "2.2k", (132, 148), "T_3V3", "T_SCL", "0603WAF2201T5E")
rc("C21", "100nF", (144, 164), "T_3V3", "GND", C100N)
part("U9", "USBLC6-2SC6", "USBLC6-2SC6", (122, 166), {1: "T_SDA", 6: "T_SDA", 3: "T_SCL", 4: "T_SCL", 2: "GND", 5: "T_3V3"})
part("J6", "B4B-XH-A(LF)(SN)", "FINGERS", (166, 160), {1: "T_3V3", 2: "GND", 3: "T_SDA", 4: "T_SCL"})

# ---------------------------------------------------------------- USB
gnd = {k: "GND" for k in ("A1", "SH")}
part("J5", "TYPE-C-31-M-12", "USB-C", (30, 198), {
    **gnd, "A4": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "USB_P", "B6": "USB_P", "A7": "USB_N", "B7": "USB_N", "A8": None, "B8": None})
rc("R15", "5.1k", (52, 184), "CC1", "GND", "0603WAF5101T5E")
rc("R16", "5.1k", (52, 204), "CC2", "GND", "0603WAF5101T5E")
part("U3", "USBLC6-2SC6", "USBLC6-2SC6", (72, 192), {1: "USB_P", 6: "USB_P", 3: "USB_N", 4: "USB_N", 2: "GND", 5: "VBUS"})
part("U4", "CH340C", "CH340C", (104, 190), {
    16: "+3V3", 4: "+3V3", 1: "GND", 5: "USB_P", 6: "USB_N", 2: "RXD", 3: "TXD", 13: "DTR", 14: "RTS",
    **dict.fromkeys((7, 8, 9, 10, 11, 12, 15))})
rc("C15", "100nF", (72, 214), "+3V3", "GND", C100N)
rc("R17", "10k", (128, 178), "DTR", "B_EN", R10K)
rc("R18", "10k", (128, 200), "RTS", "B_IO0", R10K)
part("Q5", "MMBT2222ALT1G", "MMBT2222A", (152, 178), {1: "B_EN", 2: "RTS", 3: "EN"})
part("Q6", "MMBT2222ALT1G", "MMBT2222A", (152, 200), {1: "B_IO0", 2: "DTR", 3: "IO0"})

# ---------------------------------------------------------------- pulses
part("U5", "PCA9685PW,118", "PCA9685PW", (156, 128), {
    **dict.fromkeys((13, 15, 16, 17, 18, 19, 20, 21, 22)), 28: "+3V3", 27: "SDA", 26: "SCL", 23: "GND", 25: "GND",
    **dict.fromkeys((1, 2, 3, 4, 5, 24), "GND"), **{6 + i: f"PWM{i + 1}" for i in range(7)}, 14: "GND"})
rc("C16", "100nF", (130, 112), "+3V3", "GND", C100N)
rc("C17", "10uF", (130, 132), "+3V3", "GND", C10U)

# ---------------------------------------------------------------- 7 servo channels: shunt, monitor, connector
SERVOS = ("J1 BASE", "J2 SHOULDER", "J3 ELBOW", "J4 ROLL", "J5 PITCH", "J6 ROLL 2", "GRIPPER")
for i, name in enumerate(SERVOS):
    n, x = i + 1, 194 + 19 * i
    part(f"R{20 + n}", "RLM12FTCMR020", "20mR 1W", (x, 92), {1: "V6S", 2: f"VS{n}"}, axis="v")
    rc(f"R{30 + n}", "220R", (x, 110), f"PWM{n}", f"SIG{n}", "0603WAF2200T5E")
    part(f"J{10 + n}", "61300311121", name, (x + 2, 128), {1: f"SIG{n}", 2: f"VS{n}", 3: "GND"})
MON = ("+3V3", "SDA", "SCL")                                                       # A0 to VS, SDA, SCL: 0x41, 0x42, 0x43
for k in range(3):
    lines = [("V6S", f"VS{3 * k + c + 1}") for c in range(3)]
    if k == 2:
        lines = [("V6S", "VS7"), ("V12F", "V12"), ("GND", "GND")]
    (p1, n1), (p2, n2), (p3, n3) = lines
    part(f"U{6 + k}", "INA3221AIRGVR", "INA3221", (206 + 44 * k, 168), {
        12: p1, 11: n1, 15: p2, 14: n2, 2: p3, 1: n3, 4: "+3V3", 3: "GND", 17: "GND", 16: "+3V3",
        5: MON[k], 6: "SCL", 7: "SDA", 8: None, 9: None, 10: None, 13: None})
    rc(f"C{18 + k}", "100nF", (226 + 44 * k, 188), "+3V3", "GND", C100N)

part("D5", "KT-0603YG", "green", (180, 178), {2: "LED_3V3", 1: "GND"}, axis="v")
rc("R19", "1k", (180, 198), "+3V3", "LED_3V3", R1K)
for i, net in enumerate(("+3V3", "GND", "EN", "IO0", "SDA", "SCL", "V6S")):
    pad(f"TP{1 + i}", net, (136 + 9 * i, 88))
for i, net in enumerate(("VIN", "V12F", "V12", "V6", "V6S", "VLOGIC", "GND", "VBUS")):
    s.stub_label(s.power("PWR_FLAG", ((88 + 12 * i) * G, 216 * G)), "1", net)

for x, y, t in (
        (14, 22, "INPUT 12 V 5 A. Reversed input: D1 conducts, F1 blows"), (102, 22, "EXTERNAL 12 -> 6 V MODULE, 10 A OR MORE"),
        (150, 22, "SERVO SWITCH: on = RAIL_EN and closed STOP contact; no power, open contact or broken wire = off"),
        (14, 60, "3.3 V, from 12 V or USB"), (14, 102, "ESP32"), (14, 172, "USB, download without buttons"),
        (136, 102, "PULSES 50 Hz, I2C 0x40"), (88, 135, "FINGERS, own I2C, 100 kHz: 0x35, 0x22"), (188, 80, "SERVOS: 1 = signal, 2 = +6 V, 3 = GND"),
        (188, 148, "CURRENT, I2C 0x41-0x43; the last chip also measures the 12 V input")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
