#!/usr/bin/env python3
"""Generate the di-8ch-stm32 schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && python3 verify.py && ../../hw check di-8ch-stm32

8 optically isolated 24 V discrete inputs -> STM32F103C8T6, reported over Modbus TCP
(W5500) and Modbus RTU (RS-485).

Sheets:
  root            field terminal, hierarchy
  power           24 V -> PTC, Schottky, TVS -> LMR36510 -> +3V3
  mcu             STM32F103C8T6, 8 MHz HSE, SWD
  ethernet        W5500 + RJ45 with magnetics, network as in the WIZnet reference schematic
  rs485           THVD1450, SM712, jumpered termination
  indication      8 channel LEDs, STATUS, FAULT, PWR
  di_channel x8   IEC 61131-2 type 1 front end, optocoupler

build_channel() is shared: ../di-8ch-nano/gen_schematic.py imports it.
Edit this file, never the .kicad_sch. Values: docs/calculations.md. Pins: docs/pinmap.md.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools" / "kisch"))
from kisch import Sheet, SheetPin  # noqa: E402

PROJECT = "di-8ch-stm32"
COMPANY = "LianTech"
PARTS = {r["mpn"]: r for r in csv.DictReader((ROOT / "lib" / "parts.csv").open(newline=""))}

# --------------------------------------------------------------------------
# Pin map -- STM32F103C8T6 LQFP48. Single source of truth for the firmware too.
#
# The eight inputs are the high byte of GPIOB, so one register read samples them all. The
# order follows the board (channel 1 is the right column): DI1..DI6 = PB10..PB15,
# DI7, DI8 = PB8, PB9, a rotation by two bits:
#     v = ~(GPIOB->IDR >> 8) & 0xFF;  di = (v >> 2 | v << 6) & 0xFF;
# LED_CH6 and LED_CH7 sit on JTAG pins: the firmware sets SWJ_CFG = 010 (SWD only).
# --------------------------------------------------------------------------
MCU = "MCU_ST_STM32F1:STM32F103C8Tx"

DI_PINS = {  # channel -> (port name, package pin)
    1: ("PB10", "21"), 2: ("PB11", "22"), 3: ("PB12", "25"), 4: ("PB13", "26"),
    5: ("PB14", "27"), 6: ("PB15", "28"), 7: ("PB8", "45"), 8: ("PB9", "46"),
}
LED_PINS = {
    1: ("PB0", "18"), 2: ("PB1", "19"), 3: ("PA3", "13"), 4: ("PA11", "32"),
    5: ("PA12", "33"), 6: ("PB3", "39"), 7: ("PB4", "40"), 8: ("PB5", "41"),
}
SIGNALS = {  # package pin -> global net
    "14": "ETH_CS", "15": "ETH_SCK", "16": "ETH_MISO", "17": "ETH_MOSI",
    "42": "ETH_RST", "43": "ETH_INT",
    "29": "RS485_DE", "30": "RS485_TX", "31": "RS485_RX",
    "10": "LED_STATUS", "2": "LED_FAULT",
}
SWD_PINS = {"34": "SWDIO", "37": "SWCLK"}
UNUSED = ["3", "4", "11", "12", "38"]  # PC14, PC15, PA1, PA2, PA15

R0603 = "Resistor_SMD:R_0603_1608Metric"
R1206 = "Resistor_SMD:R_1206_3216Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"

POWER_NETS = ("GND", "+3V3", "+5V")
TEXT_V = {"Reference": (2.54, 1.27, 0), "Value": (2.54, -1.27, 0)}      # beside a vertical body
TEXT_H = {"Reference": (2.54, 2.54, 0), "Value": (-2.54, 2.54, 0)}        # above and below a horizontal body
TEXT_V_D = {"Reference": (1.27, 2.54, 0), "Value": (-1.27, 2.54, 0)}    # same, library draws it horizontally


def g(n: float) -> float:
    """1.27 mm grid units: no coordinate can land between grid points."""
    return round(n * 1.27, 4)


class Block:
    """Places parts of one sheet and labels their pins.

    Net names: +3V3 / GND / +5V become power symbols, "*NAME" a global label, None a
    no-connect, anything else a sheet-local label.
    """

    def __init__(self, sheet: Sheet):
        self.s = sheet

    def net(self, c, pin: str, net: str | None, length: float = 2.54) -> None:
        if net is None:
            self.s.nc_pin(c, pin)
        elif net in POWER_NETS:
            self.s.pin_power(c, pin, net, length=length)
        elif net.startswith("*"):
            self.s.stub_label(c, pin, net[1:], length=length, kind="global")
        else:
            self.s.stub_label(c, pin, net, length=length)

    def ic(self, ref: str, mpn: str, at, nets: dict, value: str = "", length: float = 5.08, **kw):
        c = self.s.place(PARTS[mpn]["symbol"], ref, value or mpn, at=(g(at[0]), g(at[1])),
                         **part(mpn), **kw)
        for pins, net in nets.items():
            for pin in pins.split():
                self.net(c, pin, net, length)
        return c

    def two(self, ref: str, value: str, at, n1, n2, *, mpn: str = "", fp: str = "",
            axis: str = "v", flip: bool = False, dnp: bool = False):
        """Two-pin part, pin 1 on n1. Without an MPN it is generic: value + footprint is the spec."""
        lib = PARTS[mpn]["symbol"] if mpn else {"R": "Device:R", "C": "Device:C"}[ref[0]]
        kw = part(mpn) if mpn else {"footprint": fp or {"R": R0603, "C": C0603}[ref[0]]}
        if axis == "v":
            kw["text_at"] = TEXT_V_D if ref[0] == "D" else TEXT_V
        elif ref[0] != "D":
            kw["text_at"] = TEXT_H
        c = self.s.place_axis(lib, ref, value, at=(g(at[0]), g(at[1])), axis=axis, flip=flip,
                              dnp=dnp, **kw)
        self.net(c, "1", n1)
        self.net(c, "2", n2)
        return c

    def led(self, ref: str, mpn: str, colour: str, at, cathode, anode):
        return self.two(ref, colour, at, cathode, anode, mpn=mpn)

    def flag(self, net: str, at) -> None:
        self.net(self.s.power("PWR_FLAG", (g(at[0]), g(at[1]))), "1", net)


def part(mpn: str) -> dict:
    p = PARTS[mpn]
    return {"footprint": p["footprint"],
            "fields": {"MPN": mpn, "Manufacturer": p["manufacturer"],
                       **({"LCSC": p["lcsc"]} if p["lcsc"] else {})}}


def ds(sheet: Sheet, parent_uuid: str, sheet_uuid: str) -> dict:
    """Instance map placing every symbol of a child sheet under its parent."""
    return {c.ref: [(f"/{parent_uuid}/{sheet_uuid}", c.ref)] for c in sheet.comps}


# --------------------------------------------------------------------------
# POWER
# --------------------------------------------------------------------------

def build_power() -> Sheet:
    s = Sheet("power", PROJECT, f"{PROJECT}/power", pwr_base=100, paper="A4",
              title="Power: 24 V in, 3.3 V buck", company=COMPANY,
              comments=("LMR36510 values: DS table 8-1, 3.3 V / 400 kHz",
                        "Logic supply only. Field 24 V stays in the isolated domain."))
    b = Block(s)
    b.ic("J2", "1757242", (28, 40), {"1": "vin_raw", "2": "GND"}, value="24V DC", mirror="y")
    b.two("F1", "100mA 60V", (46, 32), "vin_raw", "vin_f", mpn="0ZCJ0010FF2E", axis="h")
    # pin 1 = K: anode to the fuse, blocks a reversed supply
    b.two("D1", "SS16", (64, 32), "vin", "vin_f", mpn="SS16", axis="h", flip=True)
    b.two("D2", "SMAJ33A", (50, 54), "vin", "GND", mpn="SMAJ33A", flip=True)
    b.two("C1", "2.2u 100V", (64, 54), "vin", "GND", fp=C1210)
    b.two("C2", "220n 100V", (78, 54), "vin", "GND", fp=C0805)
    b.ic("U1", "LMR36510ADDAR", (100, 40),
         {"2 3": "vin", "1 9": "GND", "4": None, "5": "fb", "6": "vcc", "7": "boot", "8": "sw"},
         value="LMR36510")
    b.two("C3", "1u", (92, 60), "vcc", "GND")
    b.two("C4", "100n", (124, 26), "boot", "sw", axis="h")
    b.two("L1", "22u", (142, 34), "sw", "+3V3", mpn="SRN6045TA-220M", axis="h")
    b.two("R1", "100k 1%", (124, 48), "+3V3", "fb")
    b.two("R2", "43.2k 1%", (124, 64), "fb", "GND")
    for i, x in enumerate((140, 154, 168)):
        b.two(f"C{5 + i}", "22u 25V", (x, 56), "+3V3", "GND", mpn="CL31A226KAHNNNE")
    b.two("R3", "1k", (184, 44), "+3V3", "pwr_a")
    b.led("D3", "KT-0603YG", "PWR green", (184, 60), "GND", "pwr_a")
    # VIN arrives through passives and SW is an "output": state the sources for ERC
    for net, x in (("vin", 30), ("+3V3", 44), ("GND", 58)):
        b.flag(net, (x, 84))
    s.text((g(24), g(100)), "0V_F (COM_F) is never bonded to GND. PTC 60 V, D2 clamps at 53 V, U1 survives 65 V.")
    return s


# --------------------------------------------------------------------------
# MCU
# --------------------------------------------------------------------------

def build_mcu() -> Sheet:
    s = Sheet("mcu", PROJECT, f"{PROJECT}/mcu", pwr_base=200, paper="A3",
              title="MCU: STM32F103C8T6", company=COMPANY,
              comments=("DI1..DI6 = PB10..PB15, DI7..DI8 = PB8..PB9: one read of GPIOB, rotated by two bits",))
    b = Block(s)
    nets = {pin: f"*DI{ch}" for ch, (_, pin) in DI_PINS.items()}
    nets |= {pin: f"*LED_CH{ch}" for ch, (_, pin) in LED_PINS.items()}
    nets |= {pin: f"*{net}" for pin, net in SIGNALS.items()}
    nets |= SWD_PINS
    nets |= {pin: None for pin in UNUSED}
    # Pin 1 is VBAT: tied to the rail, there is no coin cell.
    nets |= {"24 36 48 1 9": "+3V3", "23 35 47 8": "GND", "5": "osc_in", "6": "osc_out",
             "7": "NRST", "44": "BOOT0", "20": "BOOT1"}
    b.ic("U2", "STM32F103C8T6", (118, 86), nets)

    for i, (x, v, fp) in enumerate(((32, "100n", C0603), (42, "100n", C0603), (52, "100n", C0603),
                                    (62, "100n", C0603), (72, "100n", C0603), (82, "1u", C0603),
                                    (92, "4.7u", C0805))):
        b.two(f"C{10 + i}", v, (x, 136), "+3V3", "GND", fp=fp)
    s.text((g(30), g(148)), "C10 VBAT, C11..C13 VDD1..3, C14 + C15 VDDA, C16 bulk")

    # 8 MHz, CL 12 pF: C = 2 x (12 - 3 stray) = 18 pF. gm margin: docs/calculations.md
    b.ic("Y1", "X32258MOB4SI", (46, 76), {"1": "osc_in", "3": "osc_out", "2 4": "GND"},
         value="8MHz", length=2.54)
    b.two("C17", "18p", (34, 92), "osc_in", "GND")
    b.two("C18", "18p", (58, 92), "osc_out", "GND")
    # NRST has an internal pull-up; BOOT0/BOOT1 low = run from flash
    b.two("C19", "100n", (34, 50), "NRST", "GND")
    b.two("R4", "10k", (48, 50), "BOOT0", "GND")
    b.two("R5", "10k", (62, 50), "BOOT1", "GND")
    b.ic("J3", "PZ254V-11-05P", (192, 56),
         {"1": "+3V3", "2": "SWDIO", "3": "SWCLK", "4": "NRST", "5": "GND"}, value="SWD", mirror="y")
    s.text((g(30), g(34)), "USB pins PA11/PA12 drive LEDs: the board is flashed over SWD.")
    return s


# --------------------------------------------------------------------------
# ETHERNET
# --------------------------------------------------------------------------

def build_eth() -> Sheet:
    s = Sheet("ethernet", PROJECT, f"{PROJECT}/ethernet", pwr_base=300, paper="A3",
              title="Ethernet: W5500, RJ45 with magnetics", company=COMPANY,
              comments=("Line network and values: WIZnet W5500-Ref-RJ45WithMag",
                        "Hardware TCP/IP: the MCU only speaks Modbus TCP over SPI"))
    b = Block(s)
    b.ic("U3", "W5500", (96, 84), {
        "32": "*ETH_CS", "33": "*ETH_SCK", "34": "*ETH_MISO", "35": "*ETH_MOSI",
        "36": "*ETH_INT", "37": "*ETH_RST",
        "4 8 11 15 17 21": "3V3A", "28": "+3V3",
        "3 9 14 16 19 48 29": "GND", "23 38 39 40 41 42": "GND",
        "1": "txn", "2": "txp", "5": "rxn", "6": "rxp",
        "43 44 45": "pmode", "10": "exres", "20": "tocap", "22": "1v2o",
        "30": "xi", "31": "xo", "25": "link_k", "27": "act_k",
        "7 12 13 46 47 18 24 26": None})
    b.two("R10", "10k", (28, 60), "+3V3", "pmode")          # PMODE = 111: all, auto-negotiation
    b.two("R11", "10k", (42, 60), "+3V3", "*ETH_CS")        # deselected while the MCU is in reset
    b.two("R12", "12.4k 1%", (28, 80), "exres", "GND")
    b.two("C30", "4.7u", (42, 80), "tocap", "GND", fp=C0805)
    b.two("C31", "10n", (56, 80), "1v2o", "GND")

    # 25 MHz, CL 12 pF; R13 and 18 pF as in the reference
    b.ic("Y2", "X322525MOB4SI", (42, 102), {"1": "xi", "3": "xo", "2 4": "GND"}, value="25MHz",
         length=2.54)
    b.two("C32", "18p", (28, 118), "xi", "GND")
    b.two("C33", "18p", (56, 118), "xo", "GND")
    b.two("R13", "1M", (42, 118), "xi", "xo")

    b.two("FB1", "600R", (32, 140), "+3V3", "3V3A", mpn="GZ1608D601TF", axis="h")
    b.flag("3V3A", (46, 146))
    for i in range(6):
        b.two(f"C{34 + i}", "100n", (60 + 12 * i, 144), "3V3A", "GND")
    b.two("C40", "10u 25V", (132, 144), "3V3A", "GND", mpn="CL21A106KAYNNNE")
    b.two("C41", "100n", (148, 144), "+3V3", "GND")
    b.two("C42", "10u 25V", (160, 144), "+3V3", "GND", mpn="CL21A106KAYNNNE")

    # TX: 49.9R to 3V3A, centre tap 10R to 3V3A + 22n. RX: 6.8n in series, 49.9R to the
    # receive centre tap, 10n to GND.
    b.two("R14", "49.9 1%", (150, 48), "3V3A", "txp")
    b.two("R15", "49.9 1%", (162, 48), "3V3A", "txn")
    b.two("R16", "10 1%", (174, 48), "3V3A", "tct")
    b.two("C43", "22n", (186, 48), "tct", "GND")
    b.two("C44", "6.8n", (152, 74), "rxp", "rd_p", axis="h")
    b.two("C45", "6.8n", (152, 84), "rxn", "rd_n", axis="h")
    b.two("R17", "49.9 1%", (174, 80), "rxp", "rct")
    b.two("R18", "49.9 1%", (186, 80), "rxn", "rct")
    b.two("C46", "10n", (198, 80), "rct", "GND")

    # HR911105A: 4/5 = TX/RX centre taps, green 9 (A) 10 (K), yellow 12 (A) 11 (K)
    b.ic("J5", "HR911105A", (240, 70), {
        "1": "txp", "2": "txn", "4": "tct", "3": "rd_p", "6": "rd_n", "5": "rct", "7": None,
        "8 SH": "CHASSIS", "9": "link_a", "10": "link_k", "12": "act_a", "11": "act_k"})
    b.two("R19", "330", (216, 110), "+3V3", "link_a")
    b.two("R20", "330", (228, 110), "+3V3", "act_a")
    b.two("C47", "1n 2kV", (244, 110), "CHASSIS", "GND", mpn="1206B102K202NT")
    b.two("R21", "1M", (258, 110), "CHASSIS", "GND", fp=R1206)
    b.flag("CHASSIS", (272, 110))
    return s


# --------------------------------------------------------------------------
# RS485
# --------------------------------------------------------------------------

def build_rs485() -> Sheet:
    s = Sheet("rs485", PROJECT, f"{PROJECT}/rs485", pwr_base=400, paper="A4",
              title="RS-485: Modbus RTU", company=COMPANY,
              comments=("Receiver is fail-safe for an open, shorted or idle bus: no bias on the module",))
    b = Block(s)
    # DE and /RE move together on one pin: half duplex. R22 keeps the driver off in reset.
    b.ic("U4", "THVD1450DR", (80, 60),
         {"1": "*RS485_RX", "4": "*RS485_TX", "2 3": "*RS485_DE", "8": "+3V3", "5": "GND",
          "6": "RS485_A", "7": "RS485_B"}, length=7.62)
    b.two("C50", "100n", (56, 88), "+3V3", "GND")
    b.two("R22", "10k", (44, 88), "*RS485_DE", "GND")
    b.ic("D5", "SM712", (118, 88), {"1": "RS485_A", "2": "RS485_B", "3": "GND"})
    b.two("R23", "120", (118, 50), "RS485_A", "term", axis="h", fp=R1206)
    b.ic("J6", "PZ254V-11-02P", (146, 50), {"1": "term", "2": "RS485_B"}, value="TERM")
    b.ic("J4", "1757255", (180, 66), {"1": "RS485_A", "2": "RS485_B", "3": "GND"},
         value="A / B / GND")
    s.text((g(30), g(116)), "J6 closed: 120 R termination, only at the two ends of the segment.")
    return s


# --------------------------------------------------------------------------
# INDICATION
# --------------------------------------------------------------------------

def build_indication() -> Sheet:
    s = Sheet("indication", PROJECT, f"{PROJECT}/indication", pwr_base=500, paper="A4",
              title="Indication: channels, status, fault", company=COMPANY,
              comments=("All LEDs are active low: the MCU sinks, which PC13 needs (3 mA max)",))
    b = Block(s)
    leds = [(f"R{30 + ch}", f"D{10 + ch}", "680", "KT-0603Y", f"CH{ch} yellow", f"LED_CH{ch}")
            for ch in range(1, 9)]
    leds += [("R39", "D19", "680", "KT-0603YG", "STATUS green", "LED_STATUS"),
             ("R40", "D20", "1k", "KT-0603R", "FAULT red", "LED_FAULT")]
    for i, (r, d, val, mpn, name, net) in enumerate(leds):
        x, y = 34 + 34 * (i % 5), 34 + 52 * (i // 5)
        b.two(r, val, (x, y), "+3V3", f"{net.lower()}_a")
        b.led(d, mpn, name, (x, y + 18), f"*{net}", f"{net.lower()}_a")
    s.text((g(30), g(134)), "LED on = pin driven low. High-Z at reset leaves every LED dark.")
    return s


# --------------------------------------------------------------------------
# DI CHANNEL (instantiated eight times)
# --------------------------------------------------------------------------

def build_channel(rail: str = "+3V3", project: str = PROJECT) -> Sheet:
    """One IEC 61131-2 type 1 channel. `rail` is the logic-side pull-up supply: 3.3 V on
    the STM32 board, 5 V on the Arduino one. The field side is identical."""
    s = Sheet("di_channel", project, f"{project}/di_channel", pwr_base=600, paper="A4",
              title="DI channel (x8): 24 V, IEC 61131-2 type 1", company=COMPANY,
              comments=("Zener sets the threshold, R105 shunts leakage below 0.5 mA",
                        f"Logic side pulled up to {rail}, active low"))
    Y_MAIN, Y_COM = g(40), g(96)
    X_IN, X_TVS = g(20), g(32)
    X_C1, X_SH = g(90), g(104)
    X_ANODE, X_CATH = g(120), g(134)

    s.hlabel((X_IN, Y_MAIN), "DI_IN", "input", 180)
    s.hlabel((X_IN, Y_COM), "COM_F", "passive", 180)

    def rh(ref, val, x):
        return s.place_axis("Device:R", ref, val, at=(g(x), Y_MAIN), axis="h", footprint=R1206,
                            text_at=TEXT_H)

    r1, r2 = rh("R101", "1.5k 1% 0.25W", 46), rh("R102", "1.5k 1% 0.25W", 60)
    # pin 1 = K, towards the input: the zener drops 6.2 V and sets the threshold. With the
    # field pair reversed it conducts forward and the current returns through D103.
    dz = s.place_axis("Device:D_Zener", "D102", "BZT52C6V2", at=(g(76), Y_MAIN), axis="h",
                      **part("BZT52C6V2"))
    s.wire((X_IN, Y_MAIN), r1.pin("1"))
    s.wire(r1.pin("2"), r2.pin("1"))
    s.wire(r2.pin("2"), dz.pin("1"))
    s.wire(dz.pin("2"), (X_CATH, Y_MAIN))
    s.label(r1.pin("2"), "f_mid", 0)
    s.label(r2.pin("2"), "f_z", 0)
    s.label((X_C1, Y_MAIN), "f_led", 0)

    def shunt(lib, ref, val, x, **kw):
        c = s.place_axis(lib, ref, val, at=(x, g(68)), axis="v",
                         text_at=TEXT_V_D if ref[0] == "D" else TEXT_V, **kw)
        a, k = c.pin("1"), c.pin("2")
        if a[1] > k[1]:
            c.rot = (c.rot + 180) % 360         # pin 1 up
            a, k = c.pin("1"), c.pin("2")
        s.wire((x, Y_MAIN), a)
        s.junction((x, Y_MAIN))
        s.wire(k, (x, Y_COM))
        s.junction((x, Y_COM))
        return c

    shunt("Device:D_TVS", "D101", "SMAJ33CA", X_TVS, **part("SMAJ33CA"))
    shunt("Device:C", "C101", "100n 50V", X_C1, footprint=C0603)
    shunt("Device:R", "R105", "1.5k", X_SH, footprint=R0603)

    u = s.place(PARTS["LTV-817S-TA1-C"]["symbol"], "U101", "LTV-817S-C", at=(g(150), g(46)),
                **part("LTV-817S-TA1-C"))
    a, k = u.pin("1"), u.pin("2")
    Y_D3K, Y_D3A = g(55), g(61)
    s.wire((X_CATH, Y_MAIN), (X_CATH, a[1]))
    s.wire((X_CATH, a[1]), (X_CATH, Y_D3K))
    s.wire((X_CATH, a[1]), a)
    s.junction((X_CATH, a[1]))
    s.route(k, (X_ANODE, k[1]), (X_ANODE, Y_D3A))
    s.wire((X_ANODE, Y_D3A), (X_ANODE, Y_COM))
    # Antiparallel to the opto LED (reverse voltage limit 6 V): cathode on the signal side.
    d3 = s.place_axis("Device:D", "D103", "1N4148W", at=(g(127), g(58)), axis="v", flip=True,
                      text_at=TEXT_V_D, **part("1N4148W"))
    s.wire(d3.pin("1"), (X_CATH, Y_D3K))
    s.wire(d3.pin("2"), (X_ANODE, Y_D3A))
    s.junction((X_ANODE, Y_D3A))
    s.wire((X_IN, Y_COM), (X_ANODE, Y_COM))

    # --- logic side -------------------------------------------------------
    coll = u.pin("4")
    x_node = g(172)
    r3 = s.place("Device:R", "R103", "10k", at=(x_node, g(28)), footprint=R0603, text_at=TEXT_V)
    r4 = s.place_axis("Device:R", "R104", "1k", at=(g(188), coll[1]), axis="h", footprint=R0603,
                      text_at=TEXT_H)
    c2 = s.place("Device:C", "C102", "1n", at=(g(204), g(62)), footprint=C0603, text_at=TEXT_V)
    s.wire(coll, (x_node, coll[1]))
    s.wire((x_node, coll[1]), r3.pin("2"))
    s.junction((x_node, coll[1]))
    s.pin_power(r3, "1", rail)
    s.wire((x_node, coll[1]), r4.pin("1"))
    s.label((x_node, coll[1]), "opto_c", 0)
    out = r4.pin("2")
    s.wire(out, (g(216), out[1]))
    s.hlabel((g(216), out[1]), "DI_OUT", "output", 0)
    s.wire((c2.pin("1")[0], out[1]), c2.pin("1"))
    s.junction((c2.pin("1")[0], out[1]))
    s.pin_power(c2, "2", "GND")
    s.pin_power(u, "3", "GND", length=7.62)

    s.text((X_IN, g(110)), "Threshold 8.9..11.3 V at 0.8..1.2 mA; 2.4 mA min at 15 V, 7.8 mA max at 30 V.")
    s.text((X_IN, g(114)), "COM_F is the field common: it must never meet logic GND.")
    return s


def channel_instances(ch: Sheet, root_uuid: str, sheet_uuid: dict) -> dict:
    """One channel file, eight instances: R101 -> R101 on DI1, R201 on DI2, ..."""
    return {c.ref: [(f"/{root_uuid}/{sheet_uuid[f'DI{n}']}",
                     f"{c.ref}_{n}" if c.ref.startswith("#") else f"{c.ref[0]}{n}{c.ref[2:]}")
                    for n in range(1, 9)] for c in ch.comps}


# --------------------------------------------------------------------------
# ROOT
# --------------------------------------------------------------------------

def place_channels(s: Sheet, at, pitch, page0: int) -> None:
    for ch in range(1, 9):
        col, row = (ch - 1) % 4, (ch - 1) // 4
        sh = s.subsheet(f"DI{ch}", "di_channel.kicad_sch",
                        at=(at[0] + col * pitch[0], at[1] + row * pitch[1]), size=(30.48, 17.78),
                        page=str(page0 + ch),
                        pins=[SheetPin("DI_IN", "input", side="l", slot=1),
                              SheetPin("COM_F", "passive", side="l", slot=3),
                              SheetPin("DI_OUT", "output", side="r", slot=1)])
        for name, net in (("DI_IN", f"DI{ch}_IN"), ("COM_F", "COM_F")):
            px, py = sh.pin_pos(name)
            s.wire((px, py), (px - 5.08, py))
            s.label((px - 5.08, py), net, 180)
        px, py = sh.pin_pos("DI_OUT")
        s.wire((px, py), (px + 5.08, py))
        s.glabel((px + 5.08, py), f"DI{ch}", "output", 0)


def field_terminal(s: Sheet, at) -> None:
    nets = {str(ch): f"DI{ch}_IN" for ch in range(1, 9)} | {"9 10": "COM_F"}
    Block(s).ic("J1", "1757323", at, nets, value="DI1..DI8, COM, COM", length=7.62)


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=700, paper="A3",
              title="DI-8CH: 8 x isolated 24 V DI, Modbus TCP + RTU", company=COMPANY,
              comments=("STM32F103C8T6 + W5500 + RS-485",
                        "Field side isolated by one optocoupler per channel"))
    for i, (nm, fn) in enumerate((("POWER", "power"), ("MCU", "mcu"), ("ETHERNET", "ethernet"),
                                  ("RS485", "rs485"), ("INDICATION", "indication"))):
        s.subsheet(nm, f"{fn}.kicad_sch", at=(40 + i * 60, 30), size=(35.56, 20.32),
                   page=str(i + 2), pins=[])
    field_terminal(s, (32, 100))
    place_channels(s, (100, 90), (70, 45), 6)
    s.text((g(30), g(150)), "COM_F is a floating field common, 7 mm of clearance to logic copper.")
    return s


def write_project(out: Path, sheets: list) -> None:
    pro = out / f"{out.name}.kicad_pro"
    d = json.loads(pro.read_text())
    d["sheets"] = sheets
    pro.write_text(json.dumps(d, indent=2) + "\n")


def report(sheets: list[Sheet]) -> bool:
    problems = [p for sh in sheets for p in sh.validate()]
    if problems:
        print("GEOMETRY PROBLEMS:", *problems[:40], sep="\n  - ")
    return not problems


KIDS = {"power": build_power, "mcu": build_mcu, "ethernet": build_eth, "rs485": build_rs485,
        "indication": build_indication}


def main() -> int:
    root, ch = build_root(), build_channel()
    kids = {name: fn() for name, fn in KIDS.items()}
    if not report([root, ch, *kids.values()]):
        return 1
    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    for name, sh in kids.items():
        sh.write(HERE / f"{name}.kicad_sch", instances=ds(sh, root.uuid, su[name.upper()]))
    ch.write(HERE / "di_channel.kicad_sch", instances=channel_instances(ch, root.uuid, su))
    write_project(HERE, [[root.uuid, "Root"]] + [[u, n] for n, u in su.items()])
    print(f"wrote {PROJECT}: root + {len(kids)} sheets + di_channel x8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
