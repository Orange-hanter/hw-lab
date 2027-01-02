#!/usr/bin/env python3
"""Generate the di-8ch-din schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && python3 verify.py && ../../hw check di-8ch-din

8 isolated 24 V digital inputs in a 23.6 mm DIN rail module: ISO1212 receivers, STM32G0B1,
Modbus TCP (W5500) and Modbus RTU over isolated RS-485.

Sheets:
  root            field terminal, hierarchy
  power           24 V -> PTC, Schottky, TVS -> LMR36510 -> +3V3
  mcu             STM32G0B1CBT6, 8 MHz HSE, SWD, EUI-48 EEPROM, reset-to-defaults button
  ethernet        W5500 + RJ45 with magnetics, shared with ../di-8ch-stm32
  rs485           CA-IS2092A (transceiver + isolated DC-DC), SM712, termination on the terminal
  indication      side view LEDs on the front edge
  di_pair x4      one ISO1212, two channels

Block and the Ethernet sheet come from ../di-8ch-stm32/gen_schematic.py.
../di-8ch-stack loads this file and replaces the power sheet.
Edit this file, never the .kicad_sch. Values: docs/calculations.md. Pins: docs/pinmap.md.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = "di-8ch-din"

_spec = importlib.util.spec_from_file_location(
    "di_base", HERE.parent / "di-8ch-stm32" / "gen_schematic.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
base.PROJECT = PROJECT                      # names the shared Ethernet sheet
from kisch import Sheet, SheetPin  # noqa: E402  (path set up by the shared module)

Block, g, part, COMPANY = base.Block, base.g, base.part, base.COMPANY
R1206, C0805, C1210 = base.R1206, base.C0805, base.C1210

# --------------------------------------------------------------------------
# Pin map -- STM32G0B1CBT6 LQFP48. Single source of truth for the firmware too.
#
# The order follows the board: inputs arrive from below (bottom side of the package), the
# LEDs sit on the front edge (right side), the W5500 above (top side).
# PA9/PA10 carry LEDs: until the firmware sets SYSCFG_CFGR1.UCPD1_STROBE their high level
# keeps 5.1k pull-downs on PA8 and PB15, and those two LEDs glow faintly.
# --------------------------------------------------------------------------
MCU = base.PARTS["STM32G0B1CBT6"]["symbol"]
CHANNELS = range(1, 9)
BUTTON = "EVQP7A01P"

DI_PINS = {  # channel -> (port name, package pin)
    1: ("PA2", "13"), 2: ("PA3", "14"), 3: ("PA4", "15"), 4: ("PA5", "16"),
    5: ("PA6", "17"), 6: ("PA7", "18"), 7: ("PB0", "19"), 8: ("PB1", "20"),
}
LED_PINS = {  # LED net suffix -> (port name, package pin)
    "RUN": ("PA12", "34"), "ERR": ("PA11", "33"), "COM": ("PA10", "32"),
    "CH1": ("PC7", "31"), "CH2": ("PC6", "30"), "CH3": ("PA9", "29"), "CH4": ("PA8", "28"),
    "CH5": ("PB15", "27"), "CH6": ("PB14", "26"), "CH7": ("PB13", "25"), "CH8": ("PB12", "24"),
}
SIGNALS = {  # package pin -> (port name, net, alternate function or "" for GPIO)
    "42": ("PB3", "ETH_SCK", "SPI1_SCK"), "43": ("PB4", "ETH_MISO", "SPI1_MISO"),
    "44": ("PB5", "ETH_MOSI", "SPI1_MOSI"), "41": ("PD3", "ETH_CS", ""),
    "40": ("PD2", "ETH_INT", ""), "39": ("PD1", "ETH_RST", ""),
    "47": ("PB8", "RS485_TX", "USART3_TX"), "48": ("PB9", "RS485_RX", "USART3_RX"),
    "37": ("PA15", "RS485_DE", "USART3_DE"),
    "45": ("PB6", "SCL", "I2C1_SCL"), "46": ("PB7", "SDA", "I2C1_SDA"),
    "35": ("PA13", "SWDIO", ""), "36": ("PA14", "SWCLK", ""),
    "11": ("PA0", "VIN_SENSE", "ADC1_IN0"), "1": ("PC13", "BTN", ""),
}
GLOBAL = ("ETH_", "RS485_", "VIN_SENSE")
UNUSED = ["2", "3", "12", "21", "22", "23", "38"]   # PC14 PC15 PA1 PB2 PB10 PB11 PD0


def pair(n: int) -> tuple[int, int]:
    """Channels of di_pair sheet n = 1..4."""
    return 2 * n - 1, 2 * n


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
    b.two("F1", "200mA 60V", (46, 32), "vin_raw", "vin_f", mpn="1812L020/60DR", axis="h")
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
    # supply monitor: 1/11, 2.73 V at 30 V. 100 V parts are not needed behind D2 (53 V, 100k)
    b.two("R3", "100k 1%", (50, 84), "vin", "*VIN_SENSE")
    b.two("R4", "10k 1%", (64, 84), "*VIN_SENSE", "GND")
    b.two("C8", "100n", (78, 84), "*VIN_SENSE", "GND")
    for net, x in (("vin", 100), ("+3V3", 114), ("GND", 128)):
        b.flag(net, (x, 84))
    s.text((g(24), g(104)), "PTC 60 V, D2 clamps at 53 V, U1 survives 65 V.")
    return s


# --------------------------------------------------------------------------
# MCU
# --------------------------------------------------------------------------

def build_mcu() -> Sheet:
    s = Sheet("mcu", PROJECT, f"{PROJECT}/mcu", pwr_base=200, paper="A3",
              title="MCU: STM32G0B1CBT6", company=COMPANY,
              comments=("U6 holds the factory MAC address for the W5500",))
    b = Block(s)
    nets = {pin: f"*DI{ch}" for ch, (_, pin) in DI_PINS.items()}
    nets |= {pin: f"*LED_{k}" for k, (_, pin) in LED_PINS.items()}
    nets |= {pin: f"*{net}" if net.startswith(GLOBAL) else net
             for pin, (_, net, _) in SIGNALS.items()}
    nets |= {pin: None for pin in UNUSED}
    nets |= {"4 5 6": "+3V3", "7": "GND", "8": "osc_in", "9": "osc_out", "10": "NRST"}
    b.ic("U2", "STM32G0B1CBT6", (118, 86), nets)

    for i, (x, v) in enumerate(((32, "100n"), (42, "4.7u"), (52, "100n"), (62, "1u"), (72, "100n"))):
        b.two(f"C{10 + i}", v, (x, 136), "+3V3", "GND", fp=C0805 if v == "4.7u" else "")
    s.text((g(30), g(148)), "C10 + C11 VDD, C12 + C13 VREF+, C14 VBAT")

    # 8 MHz, CL 12 pF: C = 2 x (12 - 3 stray) = 18 pF. gm margin: docs/calculations.md
    b.ic("Y1", "X32258MOB4SI", (46, 76), {"1": "osc_in", "3": "osc_out", "2 4": "GND"},
         value="8MHz", length=2.54)
    b.two("C17", "18p", (34, 92), "osc_in", "GND")
    b.two("C18", "18p", (58, 92), "osc_out", "GND")
    b.two("C19", "100n", (34, 50), "NRST", "GND")          # internal pull-up
    # Settings back to defaults: hold while powering up. Reached by a pin through the front.
    b.two("R5", "10k", (48, 50), "+3V3", "BTN")
    sw = s.place(base.PARTS[BUTTON]["symbol"], "SW1", "DEFAULTS", at=(g(64), g(50)),
                 **part(BUTTON))
    b.net(sw, "1", "BTN")
    b.net(sw, "2", "GND")
    b.ic("J3", "PZ254V-11-05P", (192, 56),
         {"1": "+3V3", "2": "SWDIO", "3": "SWCLK", "4": "NRST", "5": "GND"}, value="SWD", mirror="y")

    b.ic("U6", "24AA02E48T-I/OT", (192, 100),
         {"1": "SCL", "3": "SDA", "4": "+3V3", "2": "GND"}, value="24AA02E48")
    b.two("R6", "4.7k", (170, 84), "+3V3", "SCL")
    b.two("R7", "4.7k", (180, 84), "+3V3", "SDA")
    b.two("C16", "100n", (214, 100), "+3V3", "GND")
    s.text((g(30), g(34)), "SWCLK is also BOOT0: the factory option bytes ignore the pin.")
    return s


# --------------------------------------------------------------------------
# RS485
# --------------------------------------------------------------------------

def build_rs485() -> Sheet:
    s = Sheet("rs485", PROJECT, f"{PROJECT}/rs485", pwr_base=400, paper="A4",
              title="RS-485: isolated Modbus RTU", company=COMPANY,
              comments=("U4: transceiver and isolated 3.3 V supply in one package, 2.5 kVrms",
                        "Receiver is fail-safe for an open, shorted or idle bus"))
    b = Block(s)
    # DE and /RE move together: half duplex. R22 keeps the driver off while the MCU is in reset.
    b.ic("U4", "CA-IS2092A", (84, 60),
         {"6 7": "+3V3", "5 8": "GND", "1": "*RS485_RX", "2 3": "*RS485_DE", "4": "*RS485_TX",
          "11 10": "VISO", "9 12 13": "GND_ISO", "14": "RS485_A", "15": "RS485_B", "16": None},
         length=7.62)
    for ref, v, x, hi, lo in (("C50", "10u 25V", 32, "+3V3", "GND"), ("C51", "100n", 44, "+3V3", "GND"),
                              ("C52", "1u", 56, "+3V3", "GND"), ("C53", "10u 25V", 106, "VISO", "GND_ISO"),
                              ("C54", "100n", 118, "VISO", "GND_ISO"), ("C55", "1u", 130, "VISO", "GND_ISO")):
        b.two(ref, v, (x, 92), hi, lo, mpn="CL21A106KAYNNNE" if v == "10u 25V" else "")
    b.two("R22", "10k", (30, 60), "*RS485_DE", "GND")
    b.ic("D5", "SM712", (164, 92), {"1": "RS485_A", "2": "RS485_B", "3": "GND_ISO"})
    b.two("R23", "120", (140, 46), "RS485_A", "term", axis="h", fp=R1206)
    b.ic("J4", "1844236", (180, 62), {"1": "RS485_A", "2": "RS485_B", "3": "term", "4": "GND_ISO"},
         value="A / B / T / G")
    b.flag("GND_ISO", (184, 110))
    s.text((g(30), g(116)), "Termination 120 R: link B and T on the plug, only at the two ends of the segment.")
    return s


# --------------------------------------------------------------------------
# INDICATION
# --------------------------------------------------------------------------

LEDS = [  # top to bottom on the front: reference number, name, colour part, net (None = supply)
    (10, "PWR", "LTST-S220KGKT", None), (11, "RUN", "LTST-S220KGKT", "LED_RUN"),
    (12, "ERR", "LTST-S220KRKT", "LED_ERR"), (13, "COM", "LTST-S220KGKT", "LED_COM"),
    *((20 + ch, f"CH{ch}", "LTST-S220KGKT", f"LED_CH{ch}") for ch in CHANNELS)]


def build_indication() -> Sheet:
    s = Sheet("indication", PROJECT, f"{PROJECT}/indication", pwr_base=500, paper="A4",
              title="Indication: front edge", company=COMPANY,
              comments=("Active low, 4 mA each, 47 mA through the MCU with all of them on",))
    b = Block(s)
    for i, (n, name, mpn, net) in enumerate(LEDS):
        x, y = 30 + 30 * (i % 6), 34 + 52 * (i // 6)
        b.led(f"D{n}", mpn, name, (x, y), f"{name.lower()}_k", "+3V3")
        b.two(f"R{n + 20}", "330", (x, y + 18), f"{name.lower()}_k", f"*{net}" if net else "GND")
    return s


# --------------------------------------------------------------------------
# DI PAIR (instantiated four times)
# --------------------------------------------------------------------------

def build_pair() -> Sheet:
    """Two IEC 61131-2 type 1 / type 3 channels on one ISO1212, network of DS figure 8-2."""
    s = Sheet("di_pair", PROJECT, f"{PROJECT}/di_pair", pwr_base=600, paper="A4",
              title="DI pair (x4): ISO1212", company=COMPANY,
              comments=("IEC 61131-2 types 1 and 3: 562R sets 2.25 mA, 1k MELF the threshold and surge current",
                        "No field supply: the receiver runs from the input current"))
    b = Block(s)
    u = b.ic("U101", "ISO1212DBQR", (120, 60), {
        "11": "sense_a", "10": "in_a", "14 9": "GND_F", "16": "sense_b", "15": "in_b",
        "13 12 6 7": None, "2 3": "+3V3", "1": "GND"}, value="ISO1212")
    for pin, net in (("5", "OUT_A"), ("4", "OUT_B")):       # A on receiver 2: no crossing on the board
        s.stub_label(u, pin, net, length=10.16, kind="hier", shape="output")
    for i, (ch, y) in enumerate((("a", 40), ("b", 84))):
        r, rs, d, c = f"R{101 + 2 * i}", f"R{102 + 2 * i}", f"D{101 + i}", f"C{101 + i}"
        top = s.place_axis("Device:R", r, "1k 1% MELF", at=(g(44), g(y)), axis="h", text_at=base.TEXT_H,
                           **part("MMA02040C1001FB300"))
        s.stub_label(top, "1", f"DI_{ch.upper()}", length=20.32, kind="hier", shape="input")
        b.net(top, "2", f"sense_{ch}")
        b.two(d, "SMAJ33CA", (24, y + 16), f"DI_{ch.upper()}", "GND_F", mpn="SMAJ33CA")
        b.two(rs, "562 1%", (60, y + 16), f"sense_{ch}", f"in_{ch}")
        b.two(c, "10n 100V", (74, y + 16), f"sense_{ch}", "GND_F")
    s.hlabel((g(24), g(120)), "GND_F", "passive", 180)
    s.wire((g(24), g(120)), (g(34), g(120)))
    s.label((g(34), g(120)), "GND_F", 0)
    b.two("C103", "100n", (150, 96), "+3V3", "GND")
    s.text((g(20), g(130)), "OFF below 8.7 V, ON above 10.95 V over temperature. Output high = input energised.")
    s.text((g(20), g(134)), "GND_F is the field common: it must never meet logic GND.")
    return s


def pair_instances(ch: Sheet, root_uuid: str, sheet_uuid: dict) -> dict:
    """One file, four instances: R101 -> R101 on DI12, R201 on DI34, ..."""
    return {c.ref: [(f"/{root_uuid}/{sheet_uuid[f'PAIR{n}']}",
                     f"{c.ref}_{n}" if c.ref.startswith("#") else f"{c.ref[0]}{n}{c.ref[2:]}")
                    for n in range(1, 5)] for c in ch.comps}


# --------------------------------------------------------------------------
# ROOT
# --------------------------------------------------------------------------

TITLE = "DI-8CH DIN rail module"
COMMENTS = ("STM32G0B1 + W5500 + isolated RS-485, 23.6 mm DIN rail module",
            "Three domains: field GND_F, logic GND, bus GND_ISO")
KIDS = {"power": build_power, "mcu": build_mcu, "ethernet": base.build_eth, "rs485": build_rs485,
        "indication": build_indication}


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=700, paper="A3",
              title=TITLE, company=COMPANY, comments=COMMENTS)
    for i, nm in enumerate(KIDS):
        s.subsheet(nm.upper(), f"{nm}.kicad_sch", at=(40 + i * 60, 30), size=(35.56, 20.32),
                   page=str(i + 2), pins=[])
    b = Block(s)
    b.ic("J1", "1844294", (32, 100), {str(ch): f"DI{ch}_IN" for ch in CHANNELS} | {"9 10": "GND_F"},
         value="DI1..DI8, COM, COM", length=7.62)
    b.flag("GND_F", (32, 130))
    for n in range(1, 5):
        c1, c2 = pair(n)
        sh = s.subsheet(f"PAIR{n}", "di_pair.kicad_sch", at=(100 + (n - 1) * 72, 100), size=(30.48, 20.32),
                        page=str(6 + n),
                        pins=[SheetPin("DI_A", "input", side="l", slot=1),
                              SheetPin("DI_B", "input", side="l", slot=3),
                              SheetPin("GND_F", "passive", side="l", slot=5),
                              SheetPin("OUT_A", "output", side="r", slot=1),
                              SheetPin("OUT_B", "output", side="r", slot=3)])
        for name, net in (("DI_A", f"DI{c1}_IN"), ("DI_B", f"DI{c2}_IN"), ("GND_F", "GND_F")):
            px, py = sh.pin_pos(name)
            s.wire((px, py), (px - 5.08, py))
            s.label((px - 5.08, py), net, 180)
        for name, ch in (("OUT_A", c1), ("OUT_B", c2)):
            px, py = sh.pin_pos(name)
            s.wire((px, py), (px + 5.08, py))
            s.glabel((px + 5.08, py), f"DI{ch}", "output", 0)
    return s


def sheets() -> list[Sheet]:
    return [build_root(), build_pair(), *(fn() for fn in KIDS.values())]


def main() -> int:
    root, ch, *rest = sheets()
    kids = dict(zip(KIDS, rest))
    if not base.report([root, ch, *rest]):
        return 1
    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    for name, sh in kids.items():
        sh.write(HERE / f"{name}.kicad_sch", instances=base.ds(sh, root.uuid, su[name.upper()]))
    ch.write(HERE / "di_pair.kicad_sch", instances=pair_instances(ch, root.uuid, su))
    base.write_project(HERE, [[root.uuid, "Root"]] + [[u, n] for n, u in su.items()])
    print(f"wrote {PROJECT}: root + {len(kids)} sheets + di_pair x4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
