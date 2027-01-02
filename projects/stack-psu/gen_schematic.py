#!/usr/bin/env python3
"""Generate the stack-psu schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && python3 verify.py && ../../hw check stack-psu

Isolated supply board at the bottom of a stack of DIN rail modules: 10-30 V in, 5 V and 3.3 V
out to the stack bus, input and both rails measured over I2C. No firmware.

Domains: GND_P = input side, GND = stack logic, FE = functional earth of the terminal.

Sheets:
  root       bus socket (bus.py), CAN termination, hierarchy
  input      terminal, fuse, TVS, TPS26600 eFuse -> shunt -> V24, hold-up capacitors
  isolation  isolated DC-DC -> shunt -> +5V, I2C isolator, optocoupler, input side monitor
  rails      LMR33630: +5V -> +3V3
  monitor    INA226 of 5 V and 3.3 V, EEPROM with a unique number, ALERT, PG, LEDs

Block comes from ../di-8ch-stm32/gen_schematic.py. Edit this file, never the .kicad_sch.
Values: docs/calculations.md. Bus: docs/bus.md.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = "stack-psu"

_spec = importlib.util.spec_from_file_location(
    "di_base", HERE.parent / "di-8ch-stm32" / "gen_schematic.py")
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
from kisch import Sheet  # noqa: E402  (path set up by the shared module)

sys.path.insert(0, str(HERE))
import bus  # noqa: E402

Block, g, COMPANY = base.Block, base.g, base.COMPANY
R1206, C0805, C1206 = base.R1206, base.C0805, "Capacitor_SMD:C_1206_3216Metric"
SHUNT = dict(mpn="RLM12FTCMR020", axis="h")         # 20 mR

LOCAL_RAILS = ("GND", "+5V", "+3V3")                # power symbols, everything else on the bus is global


def gl(net: str | None) -> str | None:
    return net if net is None or net in LOCAL_RAILS else f"*{net}"


# --------------------------------------------------------------------------
# INPUT
# --------------------------------------------------------------------------

def build_input() -> Sheet:
    s = Sheet("input", PROJECT, f"{PROJECT}/input", pwr_base=100, paper="A3",
              title="Input 10-30 V: eFuse, hold-up", company=COMPANY,
              comments=("TPS26600: reverse polarity, UV 9.5 V, OV 33 V, 1.5 A breaker with auto-retry",
                        "RTN is the reference of U1 and must stay apart from GND_P (DS 11)"))
    b = Block(s)
    b.ic("J1", "1757255", (28, 40), {"1": "vin_raw", "2": "*GND_P", "3": "FE"}, value="24V DC, FE", mirror="y")
    b.two("F1", "3A", (46, 32), "vin_raw", "vin", mpn="0451003.MRL", axis="h")
    b.two("D1", "SMCJ36CA", (52, 54), "vin", "*GND_P", mpn="SMCJ36CA")
    b.two("C1", "1u 100V", (66, 54), "vin", "*GND_P", fp=C1206)
    for ref, val, y, hi, lo in (("R1", "806k 1%", 44, "vin", "uvlo"), ("R2", "82.5k 1%", 60, "uvlo", "ovp"),
                                ("R3", "33.2k 1%", 76, "ovp", "rtn")):
        b.two(ref, val, (82, y), hi, lo)
    b.ic("U1", "TPS26600PWPR", (112, 50),
         {"1 2": "vin", "3": "uvlo", "5": "ovp", "4 13 6 7 10": None, "8 17": "rtn", "9": "*GND_P",
          "11": "ilim", "12": "dvdt", "14": "*FAULT_P", "15 16": "*VSYS"}, value="TPS26600")
    b.two("R4", "8.06k 1%", (134, 84), "ilim", "rtn")
    b.two("C2", "22n", (148, 84), "dvdt", "rtn")
    b.two("R5", "20m 1%", (152, 36), "*VSYS", "*V24", **SHUNT)
    b.two("C3", "47u 50V", (168, 54), "*V24", "*GND_P", mpn="RVT1H470M0607")
    b.two("C4", "10u 50V", (182, 54), "*V24", "*GND_P", mpn="GRM32ER71H106KA12L")
    # hold-up: charged through R6, discharged through D6, so the eFuse ramps into C3 + C4 only
    b.two("R6", "47 1W", (200, 36), "*V24", "hold", mpn="25121WJ0470T4E", axis="h")
    b.two("D6", "SS16", (200, 48), "*V24", "hold", mpn="SS16", axis="h")
    for ref, x in (("C5", 216), ("C6", 230)):
        b.two(ref, "220u 50V", (x, 54), "hold", "*GND_P", mpn="RVT1H221M1010")
    # functional earth: surge and ESD path, no galvanic tie
    b.two("C7", "1n 2kV", (42, 84), "*GND_P", "FE", mpn="1206B102K202NT")
    b.two("R7", "1M", (56, 84), "*GND_P", "FE", fp=R1206)
    for net, x in (("vin", 34), ("*V24", 48), ("*GND_P", 62)):
        b.flag(net, (x, 110))
    s.text((g(24), g(124)), "MODE open: breaker, 4 ms, retry after 0.54 s. SHDN open: on. IMON unused, R5 + U4 measure.")
    return s


# --------------------------------------------------------------------------
# ISOLATION
# --------------------------------------------------------------------------

def build_isolation() -> Sheet:
    s = Sheet("isolation", PROJECT, f"{PROJECT}/isolation", pwr_base=400, paper="A3",
              title="Isolation: DC-DC, I2C, power fail", company=COMPANY,
              comments=("U7, U8, U9 and C10 are the only parts across the barrier: 1500 VDC (U7)",
                        "Side A of U8 drives 0.65-0.8 V low and wants less than 0.45 V: U4 only"))
    b = Block(s)
    b.ic("U7", "URB2405YMD-10WR3", (60, 40),
         {"2": "*V24", "1": "*GND_P", "6": None, "3": "*VO_5V", "5": "GND", "4": None}, value="URB2405YMD-10WR3")
    b.two("C9", "10u 50V", (32, 60), "*V24", "*GND_P", mpn="GRM32ER71H106KA12L")
    b.two("C10", "1n 3kV", (60, 62), "*GND_P", "GND", mpn="1808B102K302NT", axis="h")
    b.two("C11", "220u 16V", (88, 56), "*VO_5V", "GND", mpn="RVT1C221M0607")
    b.two("C12", "22u 25V", (102, 56), "*VO_5V", "GND", mpn="CL31A226KAHNNNE")
    b.two("R13", "20m 1%", (122, 36), "*VO_5V", "+5V", **SHUNT)
    b.two("D7", "SMBJ5.0A", (138, 56), "+5V", "GND", mpn="SMBJ5.0A", flip=True)
    b.two("C13", "22u 25V", (152, 56), "+5V", "GND", mpn="CL31A226KAHNNNE")
    b.flag("+5V", (168, 40))

    b.ic("U10", "MST5433BTS", (44, 96), {"2": "*V24", "1": "*GND_P", "3": "*3V3_P"}, value="MST5433")
    b.two("C14", "1u 100V", (26, 110), "*V24", "*GND_P", fp=C1206)
    b.two("C15", "10u 25V", (66, 110), "*3V3_P", "*GND_P", mpn="CL21A106KAYNNNE")
    b.ic("U4", "INA226AIDGSR", (100, 100),
         {"10": "*VSYS", "9 8": "*V24", "6": "*3V3_P", "7": "*GND_P", "4": "SDA_P", "5": "SCL_P",
          "3": "*FAULT_P", "2": "*GND_P", "1": "*GND_P"}, value="INA226")
    b.two("C31", "100n", (122, 118), "*3V3_P", "*GND_P")
    for ref, val, x, net in (("R8", "2.2k", 136, "SDA_P"), ("R9", "2.2k", 148, "SCL_P")):
        b.two(ref, val, (x, 100), "*3V3_P", net)
    b.ic("U8", "CA-IS3020S", (176, 100),
         {"1": "*3V3_P", "2": "SDA_P", "3": "SCL_P", "4": "*GND_P", "8": "+3V3", "7": "*SDA", "6": "*SCL",
          "5": "GND"}, value="CA-IS3020S")
    b.two("C16", "100n", (162, 124), "*3V3_P", "*GND_P")
    b.two("C17", "100n", (192, 124), "+3V3", "GND")
    b.two("R10", "1k", (216, 84), "*3V3_P", "opto_a")
    b.ic("U9", "LTV-817S-TA1-C", (236, 100), {"1": "opto_a", "2": "*FAULT_P", "4": "*PFAIL", "3": "GND"},
         value="LTV-817S")
    b.two("R14", "10k", (262, 90), "+3V3", "*PFAIL")
    s.text((g(24), g(140)), "FAULT_P low: input outside 9.5-33 V, overload, or a limit set in U4. It lights U9 and pulls PFAIL low.")
    return s


# --------------------------------------------------------------------------
# RAILS
# --------------------------------------------------------------------------

def build_rails() -> Sheet:
    s = Sheet("rails", PROJECT, f"{PROJECT}/rails", pwr_base=200, paper="A3",
              title="Rails: 3.3 V from 5 V", company=COMPANY,
              comments=("LMR33630A, values of DS table 9-2 for 3.3 V",
                        "Feedback is taken after the shunt: its drop is regulated out"))
    b = Block(s)
    y = 40
    b.two("C21", "10u 50V", (30, y + 10), "+5V", "GND", mpn="GRM32ER71H106KA12L")
    b.two("C22", "220n 50V", (44, y + 10), "+5V", "GND", fp=C0805)
    b.ic("U3", "LMR33630ADDAR", (76, y),
         {"2": "+5V", "3": "en", "1 9": "GND", "4": "*PG", "5": "fb", "6": "vcc", "7": "boot", "8": "sw"},
         value="LMR33630A")
    b.two("C23", "1u", (64, y + 24), "vcc", "GND")
    b.two("C24", "100n", (104, y - 12), "boot", "sw", axis="h")
    b.two("L2", "6.8u", (122, y - 4), "sw", "*L_3V3", mpn="SRN6045TA-6R8M", axis="h")
    for j in range(4):
        b.two(f"C{25 + j}", "22u 25V", (140 + 14 * j, y + 16), "*L_3V3", "GND", mpn="CL31A226KAHNNNE")
    b.two("R23", "20m 1%", (206, y - 4), "*L_3V3", "+3V3", **SHUNT)
    b.two("R21", "100k 1%", (226, y + 8), "+3V3", "fb")
    b.two("R22", "43.2k 1%", (226, y + 26), "fb", "GND")
    b.flag("+3V3", (246, y))
    # starts at 4.3 V, stops at 4.0 V: the 5 V rail is up before the 3.3 V load appears
    b.two("R24", "249k 1%", (30, 90), "+5V", "en")
    b.two("R25", "100k 1%", (30, 106), "en", "GND")
    return s


# --------------------------------------------------------------------------
# MONITOR
# --------------------------------------------------------------------------

MONITORS = [  # ref, shunt, high side net, rail, ground, (A1, A0), address
    ("U4", "R5", "VSYS", "V24", "GND_P", ("GND_P", "GND_P"), 0x40),
    ("U5", "R13", "VO_5V", "+5V", "GND", ("GND", "+3V3"), 0x41),
    ("U6", "R23", "L_3V3", "+3V3", "GND", ("+3V3", "GND"), 0x44),
]
LEDS = [  # reference, name, colour part, anode, cathode side, resistor; D2 is on the input side
    (2, "24V", "LTST-S220KGKT", "V24", "GND_P", "5.6k"),
    (3, "5V", "LTST-S220KGKT", "+5V", "GND", "750"),
    (4, "3V3", "LTST-S220KGKT", "+3V3", "GND", "330"),
    (5, "ALERT", "LTST-S220KRKT", "+3V3", "ALERT", "680"),
]


def build_monitor() -> Sheet:
    s = Sheet("monitor", PROJECT, f"{PROJECT}/monitor", pwr_base=300, paper="A3",
              title="Monitor: 5 V, 3.3 V, EEPROM, LEDs", company=COMPANY,
              comments=("Addresses 0x41 5 V, 0x44 3.3 V, 0x40 input behind U8; U11 answers at 0x50..0x57",))
    b = Block(s)
    for i, (ref, _, hi, rail, _, (a1, a0), _) in enumerate(MONITORS[1:]):
        x = 50 + 70 * i
        b.ic(ref, "INA226AIDGSR", (x, 46),
             {"10": f"*{hi}", "9 8": rail, "6": "+3V3", "7": "GND", "4": "*SDA", "5": "*SCL",
              "3": "*ALERT", "2": a0, "1": a1}, value="INA226")
        b.two(f"C3{i + 2}", "100n", (x + 28, 68), "+3V3", "GND")
    b.ic("U11", "24AA02E48T-I/OT", (50, 104), {"1": "*SCL", "3": "*SDA", "4": "+3V3", "2": "GND"},
         value="24AA02E48")
    b.two("C34", "100n", (76, 104), "+3V3", "GND")
    for ref, val, x, net in (("R31", "2.2k", 100, "SDA"), ("R32", "2.2k", 114, "SCL"),
                             ("R33", "10k", 128, "ALERT"), ("R34", "10k", 142, "PG")):
        b.two(ref, val, (x, 100), "+3V3", f"*{net}")
    for i, (n, name, mpn, anode, cathode, r) in enumerate(LEDS):
        x = 170 + 22 * i
        b.led(f"D{n}", mpn, name, (x, 92), f"k{n}", gl(anode))
        b.two(f"R4{n}", r, (x, 110), f"k{n}", gl(cathode), fp=R1206 if anode == "V24" else "")
    return s


# --------------------------------------------------------------------------
# ROOT
# --------------------------------------------------------------------------

KIDS = {"input": build_input, "isolation": build_isolation, "rails": build_rails, "monitor": build_monitor}


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=700, paper="A4",
              title="Isolated stack supply: 5 V, 3.3 V", company=COMPANY,
              comments=("Bottom board of a stack of DIN rail modules",
                        "Bus rev B: docs/bus.md. The stack is isolated from the 24 V input"))
    for i, nm in enumerate(KIDS):
        s.subsheet(nm.upper(), f"{nm}.kicad_sch", at=(30 + i * 52, 30), size=(35.56, 20.32),
                   page=str(i + 2), pins=[])
    b = Block(s)
    b.ic("J2", bus.BASE, (60, 90), {str(n): gl(net) for n, net in bus.PINS.items()}, value="STACK BUS",
         length=7.62)
    # the only termination of the bus: 60 R on a line shorter than 0.2 m, split for common mode
    b.two("R35", "30.1 1%", (120, 80), "*CANH", "can_mid")
    b.two("R36", "30.1 1%", (120, 98), "can_mid", "*CANL")
    b.two("C35", "4.7n", (138, 98), "can_mid", "GND")
    return s


def sheets() -> list[Sheet]:
    return [build_root(), *(fn() for fn in KIDS.values())]


def main() -> int:
    root, *rest = sheets()
    kids = dict(zip(KIDS, rest))
    if not base.report([root, *rest]):
        return 1
    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    for name, sh in kids.items():
        sh.write(HERE / f"{name}.kicad_sch", instances=base.ds(sh, root.uuid, su[name.upper()]))
    base.write_project(HERE, [[root.uuid, "Root"]] + [[u, n] for n, u in su.items()])
    print(f"wrote {PROJECT}: root + {len(kids)} sheets")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
