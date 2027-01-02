#!/usr/bin/env python3
"""Generate drill-press-ctl.kicad_sch: carrier board of the 24 V drill press spindle drive.

    python3 gen_schematic.py && ../../hw check drill-press-ctl

Raspberry Pi Pico, MCP3208, buffers and switches. The H-bridge (IBT-2), the power relay K1 and the
ACS712 current sensor are modules off the board. Values: docs/calculations.md.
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
          comments=("Drill press spindle drive, carrier board: 24 V only, no mains",
                    "Source: gen_schematic.py - do not edit the .kicad_sch by hand"))


RAILS = ("GND", "+3V3", "+5V", "+24V", "+24V_F")      # global: net names without the "/" prefix


def label(c, nets):
    for pin, net in nets.items():
        if net is None:
            s.nc_pin(c, str(pin))
        else:
            s.stub_label(c, str(pin), net, kind="global" if net in RAILS else "local")


def part(ref, mpn, value, at, nets, axis=None, **kw):
    """Place a part (`at` in 1.27 mm grid units) and label its pins: {pin: net}, None = NC."""
    p = PARTS[mpn]
    fields = {"MPN": mpn, "Manufacturer": p["manufacturer"], "LCSC": p["lcsc"]}
    # an empty field is dropped by the netlist, and the board parity check then warns
    kw.update(footprint=p["footprint"], fields={k: v for k, v in fields.items() if v})
    at = (at[0] * G, at[1] * G)
    if axis == "v":                         # values are longer than the symbol body
        kw["text_at"] = ({"Reference": (1.27, 2.54, 0), "Value": (-1.27, 2.54, 0)} if ref[0] == "D"
                         else {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)})
    c = (s.place_axis(p["symbol"], ref, value, at=at, axis=axis, **kw) if axis
         else s.place(p["symbol"], ref, value, at=at, **kw))
    label(c, nets)
    return c


def two(ref, mpn, value, at, a, b):
    """Vertical two-pin part: pin 1 = net a, pin 2 = net b."""
    return part(ref, mpn, value, at, {1: a, 2: b}, axis="v")


def conn(ref, mpn, value, at, *nets):
    return part(ref, mpn, value, at, dict(enumerate(nets, 1)))


def pad(ref, net, at):
    c = s.place("Connector:TestPoint", ref, net, at=(at[0] * G, at[1] * G), in_bom=False,
                footprint="TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm")
    label(c, {1: net})


R330, R1K, R4K7 = "0603WAF3300T5E", "0603WAF1001T5E", "0603WAF4701T5E"
R10K, R18K, R82K = "0603WAF1002T5E", "0603WAF1802T5E", "0603WAF8202T5E"
C10N, C100N = "CL10B103KB8NNNC", "CC0603KRX7R9BB104"
C10U, C10U50, C22U = "CL21A106KAYNNNE", "CL31A106KBHNNNE", "CL31A226KAHNNNE"
XH2, XH3 = "B2B-XH-A(LF)(SN)", "B3B-XH-A(LF)(SN)"
XH4, XH5 = "B4B-XH-A(LF)(SN)", "B5B-XH-A(LF)(SN)"

# ---------------------------------------------------------------- 24 V input and 5 V
conn("J1", "39281063", "24V IN", (24, 40), "+24V", "+24V", "+24V", "GND", "GND", "GND")
two("F1", "3557-2", "15A ATO blade", (44, 40), "+24V", "+24V_F")
two("D1", "SMBJ28A", "SMBJ28A", (58, 40), "+24V_F", "GND")                     # 1 = K
two("C1", "35YXJ2200M16X25", "2200uF 35V", (72, 40), "+24V_F", "GND")
two("C2", "35YXJ2200M16X25", "2200uF 35V", (86, 40), "+24V_F", "GND")
two("C3", C100N, "100nF 50V", (100, 40), "+24V_F", "GND")
two("C4", C100N, "100nF 50V", (112, 40), "+24V_F", "GND")
conn("J2", "1715721", "TO BRIDGE B+ B-", (128, 40), "+24V_F", "GND")
two("C5", C10U50, "10uF 50V", (146, 40), "+24V_F", "GND")
part("U2", "K7805-1000R3", "K7805-1000R3", (164, 38), {1: "+24V_F", 2: "GND", 3: "+5V"})
two("C6", C22U, "22uF 25V", (182, 40), "+5V", "GND")
part("D2", "SS14-E3/61T", "SS14", (196, 40), {1: "VSYS", 2: "+5V"}, axis="v")   # 1 = K

# ---------------------------------------------------------------- MCU
GPIO = {1: "DBG_TX", 2: "DBG_RX", 4: "RPWM_3V3", 5: "LPWM_3V3", 6: "I2C_SDA", 7: "I2C_SCL",
        9: "EN_REQ", 10: "K1_REQ", 11: "HALL", 12: "ENC_A", 14: "ENC_B", 15: "ENC_SW",
        16: "BTN_START", 17: "BTN_STOP", 19: "PEDAL", 20: "GUARD", 21: "ADC_MISO", 22: "ADC_CS_N",
        24: "ADC_SCK", 25: "ADC_MOSI", 26: "ESTOP_OK", 27: "FAN_ON", 29: "LIGHT_ON",
        31: "BUZZER", 32: "LED_START", 34: "GP28"}
part("U1", "SC0915", "Pico", (56, 110), {
    **GPIO, **{p: "GND" for p in (3, 8, 13, 18, 23, 28, 38)},
    30: None, 33: None, 35: None, 37: None, 40: None, 36: "+3V3", 39: "VSYS"})
conn("J19", "PZ254V-11-03P", "DEBUG UART", (16, 110), "GND", "DBG_TX", "DBG_RX")
pad("TP6", "GP28", (96, 100))
two("C7", C10U, "10uF", (96, 120), "+3V3", "GND")
two("R1", R1K, "1k", (108, 110), "+3V3", "LED_PWR")
part("D3", "19-213SYGC/S530-E2/5T", "green", (108, 128), {1: "GND", 2: "LED_PWR"}, axis="v")
for i, net in enumerate(("+5V", "+3V3", "GND", "BR_EN", "ESTOP_24V")):
    pad(f"TP{i + 1}", net, (16 + 13 * i, 154))

# U3 is drawn with the 74LS125 symbol: kisch drops ki_locked of derived symbols (74AHCT125), ERC then warns
# ---------------------------------------------------------------- bridge signals, E-stop
for ref, x, net in (("R2", 138, "RPWM_3V3"), ("R3", 150, "LPWM_3V3"), ("R4", 162, "EN_REQ")):
    two(ref, R10K, "10k", (x, 118), net, "GND")
for unit, at, nets in (
        (1, (150, 76), {1: "GND", 2: "RPWM_3V3", 3: "RPWM"}),
        (2, (150, 88), {4: "GND", 5: "LPWM_3V3", 6: "LPWM"}),
        (3, (150, 100), {10: "GND", 9: "EN_REQ", 8: "EN_BUF"}),
        (4, (182, 76), {13: "+5V", 12: "GND", 11: None}),
        (5, (182, 100), {14: "+5V", 7: "GND"})):
    part("U3", "SN74AHCT125DR", "74AHCT125", at, nets, unit=unit).datasheet = \
        "https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf"
two("C8", C100N, "100nF", (196, 100), "+5V", "GND")
conn("J5", "B4P-VH(LF)(SN)", "E-STOP 2xNC", (226, 40), "+24V_F", "ESTOP_24V", "EN_BUF", "BR_EN")
two("R5", R10K, "10k", (244, 40), "BR_EN", "GND")
conn("J3", "DC3-2.54-8PAS", "IBT-2", (230, 80),
     "RPWM", "LPWM", "BR_EN", "BR_EN", "R_IS", "L_IS", "+5V", "GND")
two("R6", R82K, "82k", (260, 40), "ESTOP_24V", "ESTOP_OK")
two("R7", R10K, "10k", (272, 40), "ESTOP_OK", "GND")
two("C9", C10N, "10nF", (284, 40), "ESTOP_OK", "GND")

# ---------------------------------------------------------------- low-side switches
for i, (q, req, gate, drain) in enumerate((("Q1", "K1_REQ", "K1_G", "K1_DRV"),
                                           ("Q2", "FAN_ON", "FAN_G", "FAN_DRV"),
                                           ("Q3", "LIGHT_ON", "LIGHT_G", "LIGHT_DRV"),
                                           ("Q4", "LED_START", "LEDS_G", "LED_N"),
                                           ("Q5", "BUZZER", "BUZ_G", "BUZ_N"))):
    x = 140 + 38 * i
    two(f"R{10 + 2 * i}", R1K, "1k", (x, 146), req, gate)
    two(f"R{11 + 2 * i}", R10K, "10k", (x + 12, 146), gate, "GND")
    part(q, "AO3422", "AO3422", (x + 24, 148), {1: gate, 2: "GND", 3: drain}).datasheet = \
        "https://www.aosmd.com/pdfs/datasheet/AO3422.pdf"
conn("J6", "B2P-VH(LF)(SN)", "RELAY K1 COIL", (142, 174), "ESTOP_24V", "K1_DRV")
part("D4", "SS16", "SS16", (160, 174), {1: "ESTOP_24V", 2: "K1_DRV"}, axis="v")
conn("J17", "KF301-5.0-2P", "FAN 24V", (180, 174), "+24V_F", "FAN_DRV")
part("D5", "SS16", "SS16", (198, 174), {1: "+24V_F", 2: "FAN_DRV"}, axis="v")
conn("J18", "KF301-5.0-2P", "LIGHT 24V", (218, 174), "+24V_F", "LIGHT_DRV")
two("R20", R330, "330R", (252, 174), "+5V", "LED_P")
part("BZ1", "TMB12A05", "TMB12A05", (294, 172), {1: "+5V", 2: "BUZ_N"})
part("D6", "SS14-E3/61T", "SS14", (310, 174), {1: "+5V", 2: "BUZ_N"}, axis="v")

# ---------------------------------------------------------------- ADC
part("U4", "MCP3208-CI/SL", "MCP3208", (42, 206), {
    1: "AIN_CUR", 2: "AIN_DEPTH", 3: "AIN_VBUS", 4: "NTC_MOT", 5: "NTC_BR", 6: "AIN_RIS",
    7: "AIN_LIS", 8: "AIN_5V", 9: "GND", 10: "ADC_CS_N", 11: "ADC_MOSI", 12: "ADC_MISO",
    13: "ADC_SCK", 14: "GND", 15: "+3V3", 16: "+3V3"})
two("C10", C100N, "100nF", (72, 206), "+3V3", "GND")
two("C11", C10U, "10uF", (84, 206), "+3V3", "GND")
conn("J4", XH3, "ACS712", (16, 184), "+5V", "CUR_RAW", "GND")
two("R30", R10K, "10k", (34, 180), "CUR_RAW", "AIN_CUR")
two("R31", R18K, "18k", (46, 180), "AIN_CUR", "GND")
two("C12", C10N, "10nF", (58, 180), "AIN_CUR", "GND")
conn("J14", XH3, "DEPTH POT 5k", (72, 184), "+3V3", "DEPTH_RAW", "GND")
two("R32", R1K, "1k", (90, 180), "DEPTH_RAW", "AIN_DEPTH")
two("C13", C100N, "100nF", (102, 180), "AIN_DEPTH", "GND")
two("R33", R82K, "82k", (100, 206), "+24V_F", "AIN_VBUS")
two("R34", R10K, "10k", (112, 206), "AIN_VBUS", "GND")
two("C14", C100N, "100nF", (124, 206), "AIN_VBUS", "GND")
for i, (j, r, c, net, val) in enumerate((("J15", "R35", "C15", "NTC_MOT", "NTC MOTOR"),
                                         ("J16", "R36", "C16", "NTC_BR", "NTC BRIDGE"))):
    x = 140 + 42 * i
    conn(j, XH2, val, (x, 206), net, "GND")
    two(r, R10K, "10k", (x + 14, 206), "+3V3", net)
    two(c, C100N, "100nF", (x + 26, 206), net, "GND")
for i, (r, c, d, src, net) in enumerate((("R37", "C17", "D7", "R_IS", "AIN_RIS"),
                                         ("R38", "C18", "D8", "L_IS", "AIN_LIS"))):
    x = 226 + 40 * i
    two(r, R1K, "1k", (x, 206), src, net)
    two(c, C10N, "10nF", (x + 12, 206), net, "GND")
    part(d, "SS14-E3/61T", "SS14", (x + 24, 206), {1: "+3V3", 2: net}, axis="v")
two("R39", R10K, "10k", (306, 206), "+5V", "AIN_5V")
two("R40", R10K, "10k", (318, 206), "AIN_5V", "GND")
two("C19", C100N, "100nF", (306, 224), "AIN_5V", "GND")

# ---------------------------------------------------------------- user interface, switches
conn("J7", XH4, "OLED", (206, 118), "GND", "+3V3", "I2C_SCL", "I2C_SDA")
two("R41", R4K7, "4.7k", (224, 118), "+3V3", "I2C_SCL")
two("R42", R4K7, "4.7k", (236, 118), "+3V3", "I2C_SDA")
conn("J8", XH5, "ENCODER", (262, 78), "GND", "+3V3", "ENC_SW_X", "ENC_B_X", "ENC_A_X")
conn("J9", XH4, "START + LED", (262, 100), "BTN_START_X", "GND", "LED_P", "LED_N")
conn("J10", XH2, "STOP NC", (262, 118), "BTN_STOP_X", "GND")
conn("J11", XH2, "PEDAL NO", (262, 132), "PEDAL_X", "GND")
conn("J12", XH2, "GUARD NC", (262, 146), "GUARD_X", "GND")
conn("J13", XH3, "HALL", (262, 62), "+5V", "HALL_X", "GND")
# pull-up at the connector, 1k in series, capacitor at the Pico pin
for i, (net, cv) in enumerate((("BTN_START", C100N), ("BTN_STOP", C100N), ("PEDAL", C100N),
                               ("GUARD", C100N), ("ENC_SW", C100N), ("ENC_A", C10N),
                               ("ENC_B", C10N), ("HALL", C10N))):
    x, y = 286 + 26 * (i % 4), 70 + 40 * (i // 4)
    two(f"R{50 + i}", R10K, "10k", (x, y), "+3V3", f"{net}_X")
    two(f"R{60 + i}", R1K, "1k", (x + 13, y), f"{net}_X", net)
    two(f"C{30 + i}", cv, "100nF" if cv == C100N else "10nF", (x + 13, y + 18), net, "GND")

for i, net in enumerate(("+24V", "+24V_F", "VSYS")):
    label(s.power("PWR_FLAG", ((20 + 16 * i) * G, 64 * G)), {1: net})

for x, y, t in (
        (12, 24, "24 V INPUT, fuse, TVS, bulk. -Vo of GST280A24 is connected to protective earth"),
        (140, 24, "5 V"), (216, 24, "E-STOP: contact A feeds the relay coil, contact B the bridge enable"),
        (12, 72, "MCU"), (132, 64, "5 V BUFFER to IBT-2"), (140, 134, "LOW-SIDE SWITCHES"),
        (12, 170, "ADC: VREF = +3V3"), (198, 108, "OLED"), (280, 56, "SWITCH INPUTS"),
        (140, 198, "NTC 10k to GND"), (222, 198, "BTS7960 IS, clamp to +3V3")):
    s.text((x * G, y * G), t, 1.5)

errs = s.validate()
if errs:
    sys.exit("\n".join(errs))
s.write(HERE / f"{NAME}.kicad_sch", root_page="1")
print(f"wrote {NAME}.kicad_sch ({len(s.comps)} symbols)")
