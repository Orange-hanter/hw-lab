#!/usr/bin/env python3
"""Check the netlist of di-8ch-din against design intent: pin map, inputs, isolation, polarity.

ERC proves that the drawing is well formed. This proves that DI3 reaches the pin the firmware
reads, that no part bridges two isolated domains and that no diode is the wrong way round.
Pin numbers of the ICs are written here from the datasheets, not imported from the generator.

    python3 gen_schematic.py && python3 verify.py
"""
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gen = load("din_gen", HERE / "gen_schematic.py")
sys.modules["gen_schematic"] = gen.base             # the shared verifier imports its own generator
shared = load("di_verify", HERE.parent / "di-8ch-stm32" / "verify.py")
SymbolLib, find, find_all = shared.SymbolLib, shared.find, shared.find_all

# Parts allowed to touch two domains: the isolators
BARRIER = {f"U{n}01" for n in range(1, 5)} | {"U4"}
DOMAINS = ("GND_F", "GND", "GND_ISO")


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


def supply(on, same, alone) -> None:
    """24 V input. LMR36510 2 VIN, 3 EN, 5 FB, 6 VCC, 7 BOOT, 8 SW; diodes 1 = K, 2 = A"""
    same("24 V terminal", "J2.1", "F1.1")
    same("fuse to the anode of the reverse-polarity diode", "F1.2", "D1.2")
    same("VIN", "D1.1", "D2.1", "C1.1", "C2.1", "U1.2", "U1.3", "R3.1")
    same("switch node", "U1.8", "L1.1", "C4.2")
    same("feedback", "U1.5", "R1.2", "R2.1")
    same("supply monitor", "R3.2", "R4.1", "C8.1", "U2.11")
    on("GND", "J2.2", "D2.2", "C1.2", "C2.2", "U1.1", "U1.9", "R2.2", "R4.2")
    on("+3V3", "L1.2", "R1.1")


def check(sch: Path, gen, supply) -> int:
    """gen: the schematic generator of the board; supply(on, same, alone): checks of its supply sheet."""
    nets = shared.netlist(sch)
    of = {f"{ref}.{pin}": name for name, nodes in nets.items() for ref, pin in nodes}
    fails: list[str] = []

    def same(why: str, *nodes: str) -> None:
        names = {of.get(n) for n in nodes}
        if len(names) != 1 or None in names:
            fails.append(f"{why}: " + ", ".join(f"{n} on {of.get(n)}" for n in nodes))

    def alone(why: str, *nodes: str) -> None:
        """These nodes and nothing else are one net."""
        net = {f"{ref}.{pin}" for ref, pin in nets.get(of.get(nodes[0]), ())}
        if net != set(nodes):
            fails.append(f"{why}: {sorted(net)}, expected {sorted(nodes)}")

    def on(net: str, *nodes: str) -> None:
        for n in nodes:
            if of.get(n) != net:
                fails.append(f"{n} is on {of.get(n)}, not on {net}")

    # 1. Pin map against the KiCad symbol: port name and alternate function of each package pin
    pins = {p.number: p.name.split("/") for p in SymbolLib.pins(gen.MCU)}
    alternates = {str(find(p, "number")[1]): {str(a[1]).split(" ")[0] for a in find_all(p, "alternate")}
                  for sub in find_all(SymbolLib.raw(gen.MCU), "symbol") for p in find_all(sub, "pin")}
    claimed = [p for _, p in (*gen.DI_PINS.values(), *gen.LED_PINS.values())]
    claimed += [*gen.SIGNALS, *gen.UNUSED, "4", "5", "6", "7", "8", "9", "10"]
    if sorted(claimed, key=int) != [str(i) for i in range(1, 49)]:
        fails.append("pin map: a package pin is missing or used twice")
    ports = [(f"DI{k}", *v, "") for k, v in gen.DI_PINS.items()]
    ports += [(f"LED {k}", *v, "") for k, v in gen.LED_PINS.items()]
    ports += [(net, port, pin, af) for pin, (port, net, af) in gen.SIGNALS.items()]
    for what, port, pin, af in ports:
        if port not in pins[pin]:
            fails.append(f"{what}: pin {pin} is {'/'.join(pins[pin])}, not {port}")
        if af and af not in alternates[pin]:
            fails.append(f"{what}: {port} has no {af}")

    # 2. Inputs: terminal -> TVS, MELF -> SENSE, 562R to IN, output -> MCU.
    #    ISO1212: 16 SENSE1, 15 IN1, 14 FGND1, 11 SENSE2, 10 IN2, 9 FGND2, 4 OUT1, 5 OUT2, 3 EN.
    for ch in range(1, 9):
        n, second = (ch + 1) // 2, ch % 2 == 0
        r, rs, d, c = ((f"R{n}03", f"R{n}04", f"D{n}02", f"C{n}02") if second else
                       (f"R{n}01", f"R{n}02", f"D{n}01", f"C{n}01"))
        sense, inp, out = (16, 15, 4) if second else (11, 10, 5)
        same(f"DI{ch} terminal", f"J1.{ch}", f"{r}.1", f"{d}.1")
        same(f"DI{ch} SENSE", f"{r}.2", f"{rs}.1", f"{c}.1", f"U{n}01.{sense}")
        same(f"DI{ch} IN", f"{rs}.2", f"U{n}01.{inp}")
        same(f"DI{ch} output", f"U{n}01.{out}", f"U2.{gen.DI_PINS[ch][1]}")
        on("GND_F", f"{d}.2", f"{c}.2")
    for n in range(1, 5):
        on("GND_F", f"U{n}01.14", f"U{n}01.9")
        on("GND", f"U{n}01.1", f"U{n}01.8", f"C{n}03.2")
        on("+3V3", f"U{n}01.2", f"U{n}01.3", f"C{n}03.1")
    on("GND_F", "J1.9", "J1.10")

    # 3. Supply
    supply(on, same, alone)
    same("defaults button", "SW1.1", "R5.2", "U2.1")
    on("GND", "U2.7", "U6.2", "SW1.2")
    on("+3V3", "R5.1", "U2.4", "U2.5", "U2.6", "U6.4", "U3.28", "FB1.1", "U4.6", "U4.7")

    # 4. SPI to the W5500 and its line network; HR911105A 1/2 TD, 3/6 RD, 4/5 centre taps
    mcu = {net: f"U2.{pin}" for pin, (_, net, _) in gen.SIGNALS.items()}
    for net, pin in (("ETH_CS", 32), ("ETH_SCK", 33), ("ETH_MISO", 34), ("ETH_MOSI", 35),
                     ("ETH_INT", 36), ("ETH_RST", 37)):
        same(net, f"U3.{pin}", mcu[net])
    for why, *nodes in (("TXP", "U3.2", "J5.1", "R14.2"), ("TXN", "U3.1", "J5.2", "R15.2"),
                        ("TX centre tap", "J5.4", "R16.2", "C43.1"), ("RXP", "U3.6", "C44.1", "R17.1"),
                        ("RXN", "U3.5", "C45.1", "R18.1"), ("RD+", "C44.2", "J5.3"), ("RD-", "C45.2", "J5.6"),
                        ("RX centre tap", "J5.5", "R17.2", "R18.2", "C46.1"),
                        ("EEPROM SCL", "U6.1", "R6.2", mcu["SCL"]), ("EEPROM SDA", "U6.3", "R7.2", mcu["SDA"])):
        same(why, *nodes)

    # 5. RS-485. CA-IS2092A: 1 RO, 2 /RE, 3 DE, 4 DI, 10 VISOIN, 11 VISOOUT, 13 SEL, 14 A, 15 B
    same("RO", "U4.1", mcu["RS485_RX"])
    same("DI", "U4.4", mcu["RS485_TX"])
    same("DE with /RE", "U4.2", "U4.3", mcu["RS485_DE"], "R22.1")
    same("isolated supply", "U4.10", "U4.11", "C53.1", "C54.1", "C55.1")
    same("A", "U4.14", "D5.1", "J4.1", "R23.1")
    same("B", "U4.15", "D5.2", "J4.2")
    same("termination pin", "R23.2", "J4.3")
    on("GND_ISO", "U4.9", "U4.12", "U4.13", "D5.3", "J4.4")

    # 6. LEDs: anode to the supply, cathode through a resistor to the MCU
    for n, name, _, net in gen.LEDS:
        if net:
            same(f"LED {name}", f"R{n + 20}.2", f"U2.{gen.LED_PINS[name][1]}")
        else:
            on("GND", f"R{n + 20}.2")
        same(f"LED {name} cathode", f"D{n}.1", f"R{n + 20}.1")
        on("+3V3", f"D{n}.2")

    # 7. Isolation: walk every part except the isolators; the three domains must stay apart
    parts: dict[str, set[str]] = {}
    for node, net in of.items():
        ref = node.split(".")[0]
        if ref not in BARRIER:
            parts.setdefault(ref, set()).add(net)
    zone = {d: reach(d, parts) for d in DOMAINS}
    for a, b in ((0, 1), (0, 2), (1, 2)):
        common = zone[DOMAINS[a]].intersection(zone[DOMAINS[b]])
        if common:
            fails.append(f"ISOLATION: {DOMAINS[a]} and {DOMAINS[b]} meet through {sorted(common)[:4]}")

    fails += shared.shorted_parts(nets)
    fails += shared.crossed_pins(gen.sheets())
    fails += [f"single-node net {n}" for n, nodes in nets.items()
              if len(nodes) == 1 and not n.startswith("unconnected")]
    for f in fails:
        print("  -", f)
    print(f"{sch.stem}: {len(nets)} nets, {len(fails)} problem(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(check(HERE / "di-8ch-din.kicad_sch", gen, supply))
