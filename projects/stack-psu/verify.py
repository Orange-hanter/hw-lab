#!/usr/bin/env python3
"""Check the netlist of stack-psu against design intent: bus pinout, power path, isolation, polarity.

IC pin numbers are written here from the datasheets, not imported from the generator. The bus
table is compared with docs/bus.md: the document and the board must not drift apart.

    python3 gen_schematic.py && python3 verify.py
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gen = load("psu_gen", HERE / "gen_schematic.py")
sys.modules["gen_schematic"] = gen.base             # the shared verifier imports its own generator
shared = load("di_verify", HERE.parent / "di-8ch-stm32" / "verify.py")


def reach(start: str, parts: dict[str, set[str]]) -> set[str]:
    """Nets connected to `start` through any part that is not an isolator."""
    seen, todo = {start}, [start]
    while todo:
        net = todo.pop()
        for nets in parts.values():
            if net in nets:
                todo += nets - seen
                seen |= nets
    return seen


# Parts allowed to touch both the input side and the stack
BARRIER = {"U7", "U8", "U9", "C10"}


def main() -> int:
    nets = shared.netlist(HERE / "stack-psu.kicad_sch")
    of = {f"{ref}.{pin}": name.split("/")[-1] for name, nodes in nets.items() for ref, pin in nodes}
    fails: list[str] = []

    def on(net: str, *nodes: str) -> None:
        for n in nodes:
            if of.get(n) != net:
                fails.append(f"{n} is on {of.get(n)}, not on {net}")

    # 1. Bus: socket against bus.py, bus.py against the table in docs/bus.md
    for n, net in gen.bus.PINS.items():
        if net:
            on(net, f"J2.{n}")
        elif not of.get(f"J2.{n}", "unconnected").startswith("unconnected"):
            fails.append(f"J2.{n} is a spare contact but sits on {of[f'J2.{n}']}")
    doc = dict(re.findall(r"^\| (\d+) \| `([^`]+)`", (HERE / "docs" / "bus.md").read_text(), re.M))
    if doc != {str(n): net or "-" for n, net in gen.bus.PINS.items()}:
        fails.append("docs/bus.md: the contact table differs from bus.py")

    # 2. Input. TPS26600 PWP: 1 2 IN, 3 UVLO, 5 OVP, 8 17 RTN, 9 GND, 11 ILIM, 12 dVdT, 14 FLT, 15 16 OUT
    on("vin_raw", "J1.1", "F1.1")
    on("vin", "F1.2", "D1.1", "C1.1", "R1.1", "U1.1", "U1.2")
    on("uvlo", "R1.2", "R2.1", "U1.3")
    on("ovp", "R2.2", "R3.1", "U1.5")
    on("rtn", "R3.2", "R4.2", "C2.2", "U1.8", "U1.17")
    on("ilim", "R4.1", "U1.11")
    on("dvdt", "C2.1", "U1.12")
    on("VSYS", "U1.15", "U1.16", "R5.1")
    on("FE", "J1.3", "C7.2", "R7.2")
    on("GND_P", "J1.2", "D1.2", "C1.2", "C3.2", "C4.2", "C5.2", "C6.2", "C7.1", "R7.1", "U1.9")
    if {"GND_P", "GND"} & {of.get(n) for n in ("U1.8", "U1.17")}:
        fails.append("RTN is tied to ground: no reverse polarity protection")
    # hold-up: R6 charges, D6 (1 = K) discharges into V24
    on("V24", "R5.2", "C3.1", "C4.1", "R6.1", "D6.1")
    on("hold", "R6.2", "D6.2", "C5.1", "C6.1")

    # 3. Isolated converter URB24xxYMD: 1 -VIN, 2 +VIN, 3 +VO, 5 -VO, 6 CTRL open = on
    on("V24", "U7.2", "C9.1")
    on("GND_P", "U7.1", "C9.2", "C10.1")
    on("VO_5V", "U7.3", "C11.1", "C12.1", "R13.1")
    on("GND", "U7.5", "C10.2", "C11.2", "C12.2", "C13.2", "D7.2")
    on("+5V", "R13.2", "D7.1", "C13.1")
    if not of.get("U7.6", "").startswith("unconnected"):
        fails.append("U7.6 CTRL must stay open")
    # LDO SOT-89: 1 GND, 2 VIN, 3 VOUT; CA-IS3020S: 1 VDDA, 2 SDAA, 3 SCLA, 4 GNDA, 5 GNDB, 6 SCLB, 7 SDAB, 8 VDDB
    on("V24", "U10.2", "C14.1")
    on("3V3_P", "U10.3", "C15.1", "U4.6", "U8.1", "R8.1", "R9.1", "R10.1", "C31.1", "C16.1")
    on("GND_P", "U10.1", "U8.4", "U4.7", "C14.2", "C15.2", "C31.2", "C16.2")
    on("SDA_P", "U4.4", "U8.2", "R8.2")
    on("SCL_P", "U4.5", "U8.3", "R9.2")
    on("SDA", "U8.7")
    on("SCL", "U8.6")
    on("+3V3", "U8.8", "C17.1", "R14.1")
    on("GND", "U8.5", "C17.2")
    # LTV-817S: 1 A, 2 K, 3 E, 4 C
    on("FAULT_P", "U1.14", "U4.3", "U9.2")
    on("opto_a", "R10.2", "U9.1")
    on("PFAIL", "U9.4", "R14.2")
    on("GND", "U9.3")

    # 4. 3.3 V. LMR33630 DDA: 1 9 GND, 2 VIN, 3 EN, 4 PG, 5 FB, 6 VCC, 7 BOOT, 8 SW
    on("+5V", "U3.2", "C21.1", "C22.1", "R24.1")
    on("en", "U3.3", "R24.2", "R25.1")
    on("GND", "U3.1", "U3.9", "C21.2", "C22.2", "C23.2", "R22.2", "R25.2", *(f"C{j}.2" for j in range(25, 29)))
    on("PG", "U3.4", "R34.2")
    on("fb", "U3.5", "R21.2", "R22.1")
    on("vcc", "U3.6", "C23.1")
    on("boot", "U3.7", "C24.1")
    on("sw", "U3.8", "C24.2", "L2.1")
    on("L_3V3", "L2.2", "R23.1", *(f"C{j}.1" for j in range(25, 29)))
    on("+3V3", "R23.2", "R21.1")

    # Monitors. INA226 DGS: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+
    seen = set()
    for ref, shunt, hi, rail, gnd, _, addr in gen.MONITORS:
        level = {gnd: 0, "+3V3": 1, "3V3_P": 1}
        on(hi, f"{ref}.10", f"{shunt}.1")
        on(rail, f"{ref}.8", f"{ref}.9", f"{shunt}.2")
        on(gnd, f"{ref}.7")
        if gnd == "GND":
            on("+3V3", f"{ref}.6")
            on("SDA", f"{ref}.4")
            on("SCL", f"{ref}.5")
            on("ALERT", f"{ref}.3")
        got = 0x40 + 4 * level[of[f"{ref}.1"]] + level[of[f"{ref}.2"]]      # DS table 6-2
        if got != addr or got in seen:
            fails.append(f"{ref}: address {got:#x}, expected {addr:#x}, used {[hex(a) for a in seen]}")
        seen.add(got)
    on("SCL", "U11.1", "R32.2")                         # 24AA02E48 SOT-23-5: 1 SCL, 2 VSS, 3 SDA, 4 VCC
    on("SDA", "U11.3", "R31.2")
    on("GND", "U11.2")
    on("+3V3", "U11.4", "R31.1", "R32.1", "R33.1", "R34.1")
    on("ALERT", "R33.2")
    on("CANH", "R35.1")
    on("CANL", "R36.2")
    on("can_mid", "R35.2", "R36.1", "C35.1")

    # 5. LEDs: 1 = cathode
    for n, _, _, anode, cathode, _ in gen.LEDS:
        on(anode, f"D{n}.2")
        on(f"k{n}", f"D{n}.1", f"R4{n}.1")
        on(cathode, f"R4{n}.2")

    # 6. Isolation: walk every part except the isolators, the input side must not reach the stack
    parts: dict[str, set[str]] = {}
    for node, net in of.items():
        ref = node.split(".")[0]
        if ref not in BARRIER:
            parts.setdefault(ref, set()).add(net)
    common = reach("GND_P", parts) & reach("GND", parts)
    if common:
        fails.append(f"ISOLATION: input and stack meet through {sorted(common)[:4]}")
    for ref in BARRIER:                                 # each side of an isolator stays on its side
        sides = [{n in reach(d, parts) for n in {net for node, net in of.items() if node.split(".")[0] == ref}}
                 for d in ("GND_P", "GND")]
        if sides != [{True, False}, {True, False}] and ref != "U7":
            fails.append(f"{ref} does not separate the two sides")

    fails += shared.shorted_parts(nets)
    fails += shared.crossed_pins(gen.sheets())
    fails += [f"single-node net {n}" for n, nodes in nets.items()
              if len(nodes) == 1 and not n.startswith("unconnected")]
    for f in fails:
        print("  -", f)
    print(f"stack-psu: {len(nets)} nets, {len(fails)} problem(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
