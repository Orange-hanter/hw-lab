#!/usr/bin/env python3
"""Generate the di-8ch-stack schematic: ../di-8ch-din without its 24 V supply, on the stack bus.

    python3 gen_schematic.py && python3 verify.py && ../../hw check di-8ch-stack

Inputs, W5500, RS-485 and LEDs are the sheets of ../di-8ch-din/gen_schematic.py. Different here:
  stack    the pass-through socket of ../stack-psu/bus.py and the CAN FD transceiver; 5 V and
           3.3 V come from the supply board, no terminal, fuse or converter on this one
  mcu      pins 2, 3, 11, 12, 22, 23, 38, 39: CAN, I2C and the signals of the supply board

Edit this file, never the .kicad_sch. Pins: docs/pinmap.md. Bus: ../stack-psu/docs/bus.md.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = "di-8ch-stack"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


din = load("din_gen_sch", HERE.parent / "di-8ch-din" / "gen_schematic.py")
sys.path.insert(0, str(HERE.parent / "stack-psu"))
import bus  # noqa: E402

base, Block, Sheet, C0805 = din.base, din.Block, din.Sheet, din.C0805

# --------------------------------------------------------------------------
# Pin map: what differs from di-8ch-din
# --------------------------------------------------------------------------
STACK_SIGNALS = {  # package pin -> (port name, net, alternate function or "" for GPIO)
    "38": ("PD0", "CAN_RX", "FDCAN1_RX"), "39": ("PD1", "CAN_TX", "FDCAN1_TX"),
    "22": ("PB10", "BUS_SCL", "I2C2_SCL"), "23": ("PB11", "BUS_SDA", "I2C2_SDA"),
    "11": ("PA0", "ALERT", ""), "12": ("PA1", "PFAIL", ""), "3": ("PC15", "PG", ""),
    "2": ("PC14", "ETH_RST", ""),               # a static level, as PC14 wants it
}
SIGNALS = {k: v for k, v in din.SIGNALS.items() if v[1] != "VIN_SENSE"} | STACK_SIGNALS
UNUSED = ["21"]                                 # PB2

MODULE_NET = {"SDA": "BUS_SDA", "SCL": "BUS_SCL"}   # SDA and SCL belong to the EEPROM of the module
LOCAL_RAILS = ("GND", "+5V", "+3V3")


FROM_BUS = {"+5V": "5V_BUS", "+3V3": "3V3_BUS"}     # contacts to the input of the current limiters


def bus_net(net: str | None) -> str | None:
    """Net of the module on a contact of the bus; rails are power symbols, signals are global."""
    return net if net is None or net in LOCAL_RAILS else f"*{MODULE_NET.get(net, net)}"


def build_stack() -> Sheet:
    s = Sheet("stack", PROJECT, f"{PROJECT}/stack", pwr_base=100, paper="A3",
              title="Stack bus: current limits, CAN FD", company=din.COMPANY,
              comments=("Contacts: ../stack-psu/docs/bus.md",
                        "No terminator here: the supply board has the only one"))
    b = Block(s)
    b.ic("J2", bus.THROUGH, (50, 60), {str(n): FROM_BUS.get(net) or bus_net(net) for n, net in bus.PINS.items()},
         value="STACK BUS", length=7.62)
    # TJA1051T/3: 1 TXD, 2 GND, 3 VCC, 4 RXD, 5 VIO, 6 CANL, 7 CANH, 8 S. S low: normal mode
    b.ic("U1", "TJA1051T/3/1J", (130, 56),
         {"1": "*CAN_TX", "4": "*CAN_RX", "8": "GND", "3": "+5V", "5": "+3V3", "2": "GND", "7": "*CANH",
          "6": "*CANL"}, value="TJA1051T/3")
    # A short here must not stop the stack: off after 6 ms, back when the stack is powered again.
    # ALERT goes low with it, the pull-up is on the supply board.
    for ref, rlim, r, y, rail in (("U7", "R1", "33k 1%", 150, "+3V3"), ("U8", "R2", "100k 1%", 176, "+5V")):
        raw, ilim = FROM_BUS[rail], f"ilim_{rail[1:].lower()}"
        b.ic(ref, "AP22653AW6-7", (70, y), {"1": raw, "3": raw, "2": "GND", "6": rail, "5": ilim, "4": "*ALERT"},
             value="AP22653A")
        b.two(rlim, r, (120, y), ilim, "GND")
        b.two({"U7": "C4", "U8": "C7"}[ref], "1u", (34, y), raw, "GND")
        b.flag(raw, (150, y))
    for ref, val, x, net, mpn in (("C1", "10u 25V", 104, "+5V", "CL21A106KAYNNNE"), ("C2", "100n", 118, "+5V", ""),
                                  ("C3", "100n", 132, "+3V3", ""), ("C5", "22u 25V", 150, "+3V3", "CL31A226KAHNNNE"),
                                  ("C6", "22u 25V", 164, "+3V3", "CL31A226KAHNNNE")):
        b.two(ref, val, (x, 104), net, "GND", mpn=mpn)
    b.flag("GND", (190, 104))
    return s


# the shared builders read these
din.HERE, din.PROJECT, din.base.PROJECT = HERE, PROJECT, PROJECT
din.SIGNALS, din.UNUSED = SIGNALS, UNUSED
din.BUTTON = "EVQP7C01P"                        # pads of EVQP7A01P plus two holes: takes both
din.GLOBAL = (*din.GLOBAL, "CAN_", "BUS_", "ALERT", "PFAIL", "PG")
din.TITLE = "DI-8CH module for the stack"
din.COMMENTS = ("di-8ch-din on the stack bus: 5 V, 3.3 V and CAN FD from ../stack-psu",
                "Three domains: field GND_F, logic GND, bus GND_ISO")
din.KIDS = {"stack": build_stack} | {k: v for k, v in din.KIDS.items() if k != "power"}

MCU, DI_PINS, LED_PINS, LEDS, sheets, main = din.MCU, din.DI_PINS, din.LED_PINS, din.LEDS, din.sheets, din.main

if __name__ == "__main__":
    raise SystemExit(main())
