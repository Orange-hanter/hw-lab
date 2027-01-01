#!/usr/bin/env python3
"""Check the netlist of stack-psu against design intent: bus pinout, power path, monitors, polarity.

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
        on(net, f"J2.{n}")
    doc = dict(re.findall(r"^\| (\d+) \| `([^`]+)`", (HERE / "docs" / "bus.md").read_text(), re.M))
    if doc != {str(n): net for n, net in gen.bus.PINS.items()}:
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
    on("V24", "R5.2", "C3.1", "C4.1")
    on("GND", "J1.2", "D1.2", "C1.2", "C3.2", "C4.2", "U1.9")
    if "GND" in {of.get(n) for n in ("U1.8", "U1.17")}:
        fails.append("RTN is tied to GND: no reverse polarity protection")

    # 3. Rails. LMR33630 DDA: 1 9 GND, 2 VIN, 3 EN, 4 PG, 5 FB, 6 VCC, 7 BOOT, 8 SW
    for n, u, ind, rail, _ in gen.RAILS:
        k = rail[1:].lower()
        on("en", f"{u}.3", "R14.2", "R15.1")
        on("V24", f"{u}.2", "R14.1", f"C{n}1.1", f"C{n}2.1")
        on("GND", f"{u}.1", f"{u}.9", f"C{n}1.2", f"C{n}2.2", f"C{n}3.2", f"R{n}2.2",
           *(f"C{n}{j}.2" for j in range(5, 9)))
        on("PG", f"{u}.4")
        on(f"fb_{k}", f"{u}.5", f"R{n}1.2", f"R{n}2.1")
        on(f"vcc_{k}", f"{u}.6", f"C{n}3.1")
        on(f"boot_{k}", f"{u}.7", f"C{n}4.1")
        on(f"sw_{k}", f"{u}.8", f"C{n}4.2", f"{ind}.1")
        on(f"L_{rail[1:]}", f"{ind}.2", f"R{n}3.1", *(f"C{n}{j}.1" for j in range(5, 9)))
        on(rail, f"R{n}3.2", f"R{n}1.1")

    # 4. Monitors. INA226 DGS: 1 A1, 2 A0, 3 ALERT, 4 SDA, 5 SCL, 6 VS, 7 GND, 8 VBUS, 9 IN-, 10 IN+
    level = {"GND": 0, "+3V3": 1}
    seen = set()
    for ref, shunt, hi, rail, _, addr in gen.MONITORS:
        on(hi.lstrip("*"), f"{ref}.10", f"{shunt}.1")
        on(rail, f"{ref}.8", f"{ref}.9", f"{shunt}.2")
        on("+3V3", f"{ref}.6")
        on("GND", f"{ref}.7")
        on("SDA", f"{ref}.4")
        on("SCL", f"{ref}.5")
        on("ALERT", f"{ref}.3")
        got = 0x40 + 4 * level[of[f"{ref}.1"]] + level[of[f"{ref}.2"]]      # DS table 6-2
        if got != addr or got in seen:
            fails.append(f"{ref}: address {got:#x}, expected {addr:#x}, used {[hex(a) for a in seen]}")
        seen.add(got)
    on("SCL", "U7.1", "R32.2")                          # 24AA02E48 SOT-23-5: 1 SCL, 2 VSS, 3 SDA, 4 VCC
    on("SDA", "U7.3", "R31.2")
    on("GND", "U7.2")
    on("+3V3", "U7.4", "R31.1", "R32.1", "R33.1", "R34.1")
    on("ALERT", "U1.14", "R33.2")
    on("PG", "R34.2")
    on("CANH", "R35.1")
    on("CANL", "R36.2")
    on("can_mid", "R35.2", "R36.1", "C35.1")

    # 5. LEDs: 1 = cathode
    for n, _, _, anode, cathode, _ in gen.LEDS:
        on(anode, f"D{n}.2")
        on(f"k{n}", f"D{n}.1", f"R4{n}.1")
        on(cathode, f"R4{n}.2")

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
