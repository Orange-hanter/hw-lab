#!/usr/bin/env python3
"""Generate the stack-psu schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && python3 verify.py && ../../hw check stack-psu

Supply board at the bottom of a stack of DIN rail modules: 9-30 V in, protected input supply,
5 V and 3.3 V out to the stack bus, every rail measured over I2C. No firmware.

Sheets:
  root       bus socket (bus.py), CAN termination, hierarchy
  input      terminal, fuse, TVS, TPS26600 eFuse -> shunt -> V24
  rails      2 x LMR33630: V24 -> shunt -> +5V, V24 -> shunt -> +3V3
  monitor    3 x INA226, EEPROM with a unique number, ALERT and PG, LEDs on the front edge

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

GLOBAL = {"V24", "SDA", "SCL", "ALERT", "PG", "CANH", "CANL"}


def gl(net: str) -> str:
    return f"*{net}" if net in GLOBAL else net


# --------------------------------------------------------------------------
# INPUT
# --------------------------------------------------------------------------

def build_input() -> Sheet:
    s = Sheet("input", PROJECT, f"{PROJECT}/input", pwr_base=100, paper="A4",
              title="Input 9-30 V: eFuse", company=COMPANY,
              comments=("TPS26600: reverse polarity, UV 8.5 V, OV 32.8 V, 2 A breaker with auto-retry",
                        "RTN is the reference of U1 and must stay apart from GND (DS 11)"))
    b = Block(s)
    b.ic("J1", "1757242", (28, 40), {"1": "vin_raw", "2": "GND"}, value="24V DC", mirror="y")
    b.two("F1", "3A", (46, 32), "vin_raw", "vin", mpn="0451003.MRL", axis="h")
    b.two("D1", "SMCJ36CA", (52, 54), "vin", "GND", mpn="SMCJ36CA")
    b.two("C1", "1u 100V", (66, 54), "vin", "GND", fp=C1206)
    for ref, val, y, hi, lo in (("R1", "806k 1%", 44, "vin", "uvlo"), ("R2", "97.6k 1%", 60, "uvlo", "ovp"),
                                ("R3", "34k 1%", 76, "ovp", "rtn")):
        b.two(ref, val, (82, y), hi, lo)
    b.ic("U1", "TPS26600PWPR", (112, 50),
         {"1 2": "vin", "3": "uvlo", "5": "ovp", "4 13 6 7 10": None, "8 17": "rtn", "9": "GND",
          "11": "ilim", "12": "dvdt", "14": "*ALERT", "15 16": "*VSYS"}, value="TPS26600")
    b.two("R4", "6.04k 1%", (134, 84), "ilim", "rtn")
    b.two("C2", "22n", (148, 84), "dvdt", "rtn")
    b.two("R5", "20m 1%", (152, 36), "*VSYS", "*V24", **SHUNT)
    b.two("C3", "47u 50V", (168, 54), "*V24", "GND", mpn="RVT1H470M0607")
    b.two("C4", "1u 100V", (182, 54), "*V24", "GND", fp=C1206)
    for net, x in (("vin", 34), ("*V24", 48), ("GND", 62)):
        b.flag(net, (x, 90))
    s.text((g(24), g(106)), "MODE open: breaker, 4 ms, retry after 0.54 s. SHDN open: on. IMON unused, R5 + U4 measure.")
    return s


# --------------------------------------------------------------------------
# RAILS
# --------------------------------------------------------------------------

RAILS = [  # first digit of the references, IC, inductor, rail, lower feedback resistor
    (1, "U2", "L1", "+5V", "24.9k 1%"),
    (2, "U3", "L2", "+3V3", "43.2k 1%"),
]


def build_rails() -> Sheet:
    s = Sheet("rails", PROJECT, f"{PROJECT}/rails", pwr_base=200, paper="A3",
              title="Rails: 5 V and 3.3 V", company=COMPANY,
              comments=("LMR33630A, values of DS table 9-2, L 10 uH for 2 A",
                        "Feedback is taken after the shunt: its drop is regulated out"))
    b = Block(s)
    for i, (n, u, ind, rail, rfb) in enumerate(RAILS):
        y, k = 40 + 90 * i, rail[1:].lower()
        b.two(f"C{n}1", "10u 50V", (30, y + 10), "*V24", "GND", mpn="GRM32ER71H106KA12L")
        b.two(f"C{n}2", "220n 50V", (44, y + 10), "*V24", "GND", fp=C0805)
        b.ic(u, "LMR33630ADDAR", (76, y),
             {"2": "*V24", "3": "en", "1 9": "GND", "4": "*PG", "5": f"fb_{k}", "6": f"vcc_{k}", "7": f"boot_{k}",
              "8": f"sw_{k}"}, value="LMR33630A")
        b.two(f"C{n}3", "1u", (64, y + 24), f"vcc_{k}", "GND")
        b.two(f"C{n}4", "100n", (104, y - 12), f"boot_{k}", f"sw_{k}", axis="h")
        b.two(ind, "10u", (122, y - 4), f"sw_{k}", f"*L_{rail[1:]}", mpn="SRN6045TA-100M", axis="h")
        for j in range(4):
            b.two(f"C{n}{5 + j}", "22u 25V", (140 + 14 * j, y + 16), f"*L_{rail[1:]}", "GND", mpn="CL31A226KAHNNNE")
        b.two(f"R{n}3", "20m 1%", (206, y - 4), f"*L_{rail[1:]}", rail, **SHUNT)
        b.two(f"R{n}1", "100k 1%", (226, y + 8), rail, f"fb_{k}")
        b.two(f"R{n}2", rfb, (226, y + 26), f"fb_{k}", "GND")
        b.flag(rail, (246, y))
    # both converters wait for 7.5 V: the eFuse ramps into capacitors, not into a 10 W load
    b.two("R14", "511k 1%", (30, 90), "*V24", "en")
    b.two("R15", "100k 1%", (30, 106), "en", "GND")
    return s


# --------------------------------------------------------------------------
# MONITOR
# --------------------------------------------------------------------------

MONITORS = [  # ref, shunt, high side net, rail, (A1, A0), address
    ("U4", "R5", "*VSYS", "V24", ("GND", "GND"), 0x40),
    ("U5", "R13", "*L_5V", "+5V", ("GND", "+3V3"), 0x41),
    ("U6", "R23", "*L_3V3", "+3V3", ("+3V3", "GND"), 0x44),
]
LEDS = [  # top to bottom on the front: reference, name, colour part, anode, cathode side, resistor
    (2, "24V", "LTST-S220KGKT", "V24", "GND", "5.6k"),
    (3, "5V", "LTST-S220KGKT", "+5V", "GND", "750"),
    (4, "3V3", "LTST-S220KGKT", "+3V3", "GND", "330"),
    (5, "ALERT", "LTST-S220KRKT", "+3V3", "ALERT", "680"),
]


def build_monitor() -> Sheet:
    s = Sheet("monitor", PROJECT, f"{PROJECT}/monitor", pwr_base=300, paper="A3",
              title="Monitor: INA226 x3, EEPROM, LEDs", company=COMPANY,
              comments=("Addresses 0x40 V24, 0x41 5 V, 0x44 3.3 V; U7 answers at 0x50..0x57",
                        "ALERT is shared by the three monitors and the eFuse"))
    b = Block(s)
    for i, (ref, _, hi, rail, (a1, a0), _) in enumerate(MONITORS):
        x = 50 + 70 * i
        b.ic(ref, "INA226AIDGSR", (x, 46),
             {"10": hi, "9 8": gl(rail), "6": "+3V3", "7": "GND", "4": "*SDA", "5": "*SCL",
              "3": "*ALERT", "2": a0, "1": a1}, value="INA226")
        b.two(f"C3{i + 1}", "100n", (x + 28, 68), "+3V3", "GND")
    b.ic("U7", "24AA02E48T-I/OT", (50, 104), {"1": "*SCL", "3": "*SDA", "4": "+3V3", "2": "GND"},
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

KIDS = {"input": build_input, "rails": build_rails, "monitor": build_monitor}


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=700, paper="A4",
              title="Stack supply: 24 V, 5 V, 3.3 V", company=COMPANY,
              comments=("Bottom board of a stack of DIN rail modules",
                        "Bus rev A: docs/bus.md. Logic supply is not isolated from the input"))
    for i, nm in enumerate(KIDS):
        s.subsheet(nm.upper(), f"{nm}.kicad_sch", at=(40 + i * 60, 30), size=(35.56, 20.32),
                   page=str(i + 2), pins=[])
    b = Block(s)
    b.ic("J2", bus.SOCKET, (60, 90), {str(n): gl(net) for n, net in bus.PINS.items()}, value="STACK BUS",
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
