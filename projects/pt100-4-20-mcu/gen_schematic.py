#!/usr/bin/env python3
"""Generate pt100-4-20-mcu.kicad_sch: loop-powered Pt100 (3-wire) -> 4-20 mA, digital.

    python3 gen_schematic.py && ../../hw check pt100-4-20-mcu

ADS1220 (ratiometric, SBAS501D fig. 9-6) -> PY32F002A -> PWM -> buffer on VREF -> RC -> XTR115
(SBOS124C fig. 8-1, 8-3, 8-4). Loop side as pt100-4-20-head. Values: docs/calculations.md.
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
          comments=("Pt100 3-wire -> 4-20 mA loop-powered, ADS1220 + PY32F002A + XTR115",
                    "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))


def part(ref, mpn, value, at, nets, axis=None, **kw):
    """Place a part (`at` in 1.27 mm grid units) and label its pins: {pin: net}, None = NC."""
    p = PARTS[mpn]
    kw.update(footprint=p["footprint"], fields={"MPN": mpn, "Manufacturer": p["manufacturer"],
                                                "LCSC": p["lcsc"]})
    at = (at[0] * G, at[1] * G)
    if ref[0] in "RC":                      # values are longer than the symbol body
        kw["text_at"] = {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)}
    c = (s.place_axis(p["symbol"], ref, value, at=at, axis=axis, **kw) if axis
         else s.place(p["symbol"], ref, value, at=at, **kw))
    label(c, nets)
    return c


def label(c, nets):
    for pin, net in nets.items():
        if net is None:
            s.nc_pin(c, str(pin))
        else:
            s.stub_label(c, str(pin), net)


R1K, R3K32 = "0603WAF1001T5E", "RT0603BRB073K32L"
C10N, C100N, C2U2 = "CL10B103KB8NNNC", "CC0603KRX7R9BB104", "0603B225K250NT"


def rc(ref, mpn, value, at, a, b):
    return part(ref, mpn, value, at, {1: a, 2: b}, axis="v")


# ---------------------------------------------------------------- sensor input
# J2: 1 and 3 on the same end of the Pt100, 2 on the other
part("J2", "KF301-5.0-3P", "RTD", (22, 36), {1: "RTD1", 2: "RTD2", 3: "RTD3"}, mirror="y")
for i, (ref, net) in enumerate((("D4", "RTD1"), ("D5", "RTD2"), ("D6", "RTD3"))):
    part(ref, "BAV199LT1G", "BAV199", (46 + 25 * i, 36), {1: "IRET", 2: "+5V", 3: net})
rc("R7", R1K, "1k", (18, 66), "RTD2", "AIN0")
rc("R8", R1K, "1k", (32, 66), "RTD1", "AIN1")
rc("R11", R1K, "1k", (46, 66), "RTD2", "IDAC_A")
rc("R12", R1K, "1k", (60, 66), "RTD1", "IDAC_B")
rc("R13", R1K, "1k", (74, 66), "RTD3", "REFP")
rc("R9", "RT0603BRB073K3L", "3.3k 0.1% 10ppm", (88, 66), "RTD3", "IRET")
rc("C10", C100N, "100nF", (18, 94), "AIN0", "AIN1")
rc("C11", C10N, "10nF", (32, 94), "AIN0", "IRET")
rc("C12", C10N, "10nF", (46, 94), "AIN1", "IRET")
rc("C13", C100N, "100nF", (60, 94), "REFP", "IRET")

# ---------------------------------------------------------------- ADC
part("U2", "ADS1220IPWR", "ADS1220IPWR", (136, 50), {
    11: "AIN0", 10: "AIN1", 7: "IDAC_A", 6: "IDAC_B", 9: "REFP", 8: "IRET", 12: "+5V", 13: "+5V",
    4: "IRET", 5: "IRET", 3: "IRET", 1: "SCLK", 2: "CS", 16: "DIN", 15: "DOUT", 14: "DRDY"})
rc("C3", C100N, "100nF", (120, 94), "+5V", "IRET")
rc("C4", C100N, "100nF", (134, 94), "+5V", "IRET")

# ---------------------------------------------------------------- MCU
part("U3", "PY32F002AF15P6TU", "PY32F002AF15P6", (212, 56), {
    20: "+5V", 1: "IRET", 2: "SWDIO", 3: "SWCLK", 10: "NRST", 5: "BOOT0", 8: "UART_RX",
    9: "UART_TX", 19: "SCLK", 18: "CS", 17: "DIN", 16: "DOUT", 15: "DRDY", 11: "PWM",
    4: None, 6: None, 7: None, 12: None, 13: None, 14: None})
rc("C5", C100N, "100nF", (148, 94), "+5V", "IRET")
rc("C14", C100N, "100nF", (162, 94), "NRST", "IRET")
rc("R14", "0603WAF1002T5E", "10k", (176, 94), "BOOT0", "IRET")
j3 = s.place("Connector_Generic:Conn_02x04_Odd_Even", "J3", "SWD/UART", at=(274 * G, 48 * G), dnp=True,
             footprint="Connector_PinHeader_1.27mm:PinHeader_2x04_P1.27mm_Vertical")
label(j3, {1: "+5V", 2: "IRET", 3: "SWDIO", 4: "SWCLK", 5: "NRST", 6: "IRET", 7: "UART_TX",
           8: "UART_RX"})

# ---------------------------------------------------------------- PWM -> current
part("U4", "SN74LVC1G34DBVR", "SN74LVC1G34", (30, 142), {
    1: None, 2: "PWM", 3: "IRET", 4: "PWM_REF", 5: "VREF"})
rc("R6", "0603WAF1003T5E", "100k", (56, 142), "PWM", "IRET")
rc("R3", R3K32, "3.32k 0.1% 10ppm", (72, 142), "PWM_REF", "FILT1")
rc("C8", C2U2, "2.2uF 25V X7R", (96, 142), "FILT1", "IRET")
rc("R4", R3K32, "3.32k 0.1% 10ppm", (72, 170), "FILT1", "FILT2")
rc("C9", C2U2, "2.2uF 25V X7R", (96, 170), "FILT2", "IRET")
rc("R5", R3K32, "3.32k 0.1% 10ppm", (72, 198), "FILT2", "IIN")

# ---------------------------------------------------------------- XTR115 and its supplies
part("U1", "XTR115UA/2K5", "XTR115UA", (144, 146), {
    8: "VREG", 1: "VREF", 2: "IIN", 3: "IRET", 7: "V+", 6: "Q1_B", 5: "Q1_E", 4: "IO"})
rc("R1", "0603WAF100JT5E", "10R", (120, 178), "VREG", "+5V")
rc("C2", "CL21B475KAFNNNE", "4.7uF 25V X7R", (134, 178), "+5V", "IRET")
rc("C6", C100N, "100nF", (152, 178), "VREF", "IRET")
rc("C7", C2U2, "2.2uF 25V X7R", (166, 178), "VREF", "VREF_Z")
rc("R2", "0603WAF499JT5E", "49.9R", (184, 178), "VREF_Z", "IRET")

# ---------------------------------------------------------------- output stage, protection
part("Q1", "BCP56-16TX", "BCP56-16", (186, 146), {1: "Q1_B", 2: "V+", 4: "V+", 3: "Q1_E"})
rc("C1", C10N, "10nF 50V X7R", (208, 146), "V+", "IO")
part("D2", "MB6S-46MIL", "MB6S", (234, 118), {1: "LOOP_B", 2: "LOOP_A", 3: "V_BR", 4: "IO"})
rc("R10", "RC1206FR-0747RL", "47R 1206", (226, 146), "V_BR", "V+")
part("D3", "SMAJ28A", "SMAJ28A", (246, 146), {1: "V+", 2: "IO"}, axis="v")   # 1 = K
part("D1", "SMBJ28CA", "SMBJ28CA", (262, 132), {1: "LOOP_A", 2: "LOOP_B"}, axis="h")
part("J1", "KF301-5.0-2P", "LOOP 24V", (282, 118), {1: "LOOP_A", 2: "LOOP_B"})

# V+ comes through the bridge, +5V and IRET through resistors: tell ERC they are supplies
for i, net in enumerate(("V+", "+5V", "IRET")):
    s.stub_label(s.power("PWR_FLAG", ((214 + 16 * i) * G, 178 * G)), "1", net)

for x, y, t in (
        (14, 22, "SENSOR INPUT (3-wire): 1 and 3 = one end of the Pt100, 2 = the other. Clamps to +5V / IRET"),
        (14, 54, "SENSE AND CURRENT PATHS; R9 = reference resistor (sets accuracy)"),
        (14, 82, "INPUT AND REFERENCE FILTERS"),
        (114, 22, "ADC (SBAS501D fig. 9-6)"), (194, 22, "MCU, 8 MHz HSI"),
        (236, 34, "SWD + UART 9600: use an ISOLATED adapter when the loop is powered"),
        (114, 82, "DECOUPLING"),
        (14, 126, "PWM: amplitude = VREF (2.5 V); I_loop = 100 * D * VREF / (R3+R4+R5) = 25.1 mA * D"),
        (124, 126, "CURRENT TRANSMITTER"), (114, 166, "SUPPLIES (VREF snubber: SBOS124C fig. 8-4)"),
        (176, 126, "PASS TRANSISTOR"), (222, 104, "LOOP: polarity-free, two-stage clamp")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
