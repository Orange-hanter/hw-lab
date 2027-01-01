#!/usr/bin/env python3
"""Check the netlist of di-8ch-stack: everything ../di-8ch-din/verify.py checks, plus the stack bus.

    python3 gen_schematic.py && python3 verify.py
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


din = load("din_verify", HERE.parent / "di-8ch-din" / "verify.py")
gen = load("stack_gen", HERE / "gen_schematic.py")


def supply(on, same, alone) -> None:
    """Contacts as ../stack-psu/docs/bus.md lists them, written here by hand."""
    on("GND", *(f"J2.{n}" for n in (1, 2, 5, 6, 9, 10, 13, 14)))
    # AP22653A: 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT. Nothing else hangs on the contacts
    alone("3.3 V of the bus", "J2.7", "J2.8", "U7.1", "U7.3", "C4.1")
    alone("5 V of the bus", "J2.3", "J2.4", "U8.1", "U8.3", "C7.1")
    on("+3V3", "U7.6", "U1.5", "C3.1", "C5.1", "C6.1")
    on("+5V", "U8.6", "U1.3", "C1.1", "C2.1")
    on("GND", "U7.2", "U8.2", "R1.2", "R2.2", "C4.2", "C7.2")
    same("3.3 V limit", "U7.5", "R1.1")
    same("5 V limit", "U8.5", "R2.1")
    same("module off lowers ALERT", "J2.17", "U7.4", "U8.4")
    # TJA1051T/3: 1 TXD, 2 GND, 3 VCC, 4 RXD, 5 VIO, 6 CANL, 7 CANH, 8 S
    on("GND", "U1.2", "U1.8")
    same("CANH", "J2.11", "U1.7")
    same("CANL", "J2.12", "U1.6")
    same("CAN TX", "U1.1", "U2.39")
    same("CAN RX", "U1.4", "U2.38")
    same("bus SDA", "J2.15", "U2.23")
    same("bus SCL", "J2.16", "U2.22")
    same("ALERT", "J2.17", "U2.11")
    same("PG", "J2.18", "U2.3")
    same("PFAIL", "J2.19", "U2.12")


if __name__ == "__main__":
    raise SystemExit(din.check(HERE / "di-8ch-stack.kicad_sch", gen, supply))
