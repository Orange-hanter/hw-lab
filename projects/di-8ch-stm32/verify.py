#!/usr/bin/env python3
"""Check the generated board against design intent, not just against ERC.

A clean ERC only proves the drawing is well formed -- every wire ends on a pin
and nothing dangles. It says nothing about whether DI3 reaches the pin the
firmware reads, or whether the optocoupler is the right way round. This asserts
the netlist actually matches the pin map and the channel topology.

Note on what the netlist half can and cannot prove. It imports DI_PINS/LED_PINS
from the generator -- the same dicts the generator drew from -- so on its own it
is circular for the pin *map*: swap two channels' package pins and the drawing,
the netlist and the assertion all move together, ERC stays clean, and the board
ships with crossed channels. check_pin_map() closes that loop by validating the
dicts against the KiCad symbol itself, which is an independent source: it is the
only place asserting that package pin 45 really is PB8. Keep both -- the netlist
half checks wiring, this half checks the map the wiring is built from.

Run:  python3 gen_schematic.py && python3 verify.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT / "tools" / "kisch")]
import gen_schematic as gen  # noqa: E402
from gen_schematic import DI_PINS, LED_PINS, MCU, SIGNALS, SWD_PINS  # noqa: E402
from hw import kicad_cli  # noqa: E402
from kisch import SymbolLib, find, find_all, parse_sexp  # noqa: E402

SCH = HERE / "di-8ch-stm32.kicad_sch"


def crossed_pins(sheets) -> list[str]:
    """Pins that lie inside a wire segment instead of at its end.

    kicad-cli does not connect such a pin, ERC says nothing, and the drawing shows
    a part bridged by a wire. It is the trace of a two-pin part placed the wrong
    way round: the wire to pin 1 runs over pin 2.
    """
    out = []
    for sh in sheets:
        for c in sh.comps:
            for p in SymbolLib.pins(c.lib_id):
                if p.unit not in (0, c.unit):
                    continue
                x, y = c.pin(p.number)
                for (ax, ay), (bx, by) in sh.wires:
                    inside = (ax == bx == x and min(ay, by) < y < max(ay, by)
                              or ay == by == y and min(ax, bx) < x < max(ax, bx))
                    if inside and (x, y) not in sh.juncs:
                        out.append(f"{sh.name}: a wire runs over {c.ref}.{p.number}")
    return out


def check_channels(nets: dict[str, set[tuple[str, str]]], fails: list[str]) -> None:
    """Polarity and topology of the eight field channels. Shared with di-8ch-nano."""
    def same(why: str, *nodes: tuple[str, str]) -> None:
        if not any(set(nodes) <= n for n in nets.values()):
            fails.append(f"{why}: {', '.join('.'.join(n) for n in nodes)} not on one net")

    for ch in range(1, 9):
        r2, dz, d2, rs, u = (f"R{ch}02", f"D{ch}02", f"D{ch}03", f"R{ch}05", f"U{ch}01")
        # Library pins: diodes 1 = K, 2 = A; LTV-817 1 = LED anode, 2 = LED cathode.
        same(f"channel {ch} zener cathode to the dropper", (r2, "2"), (dz, "1"))
        same(f"channel {ch} LED anode node", (dz, "2"), (d2, "1"), (rs, "1"), (u, "1"),
             (f"C{ch}01", "1"))
        same(f"channel {ch} field return", (u, "2"), (d2, "2"), (rs, "2"), (f"D{ch}01", "2"),
             (f"C{ch}01", "2"), ("J1", "9"), ("J1", "10"))
        same(f"channel {ch} TVS on the input", (f"D{ch}01", "1"), (f"R{ch}01", "1"), ("J1", str(ch)))
        same(f"channel {ch} pull-up on the collector", (u, "4"), (f"R{ch}03", "2"))


def shorted_parts(nets: dict[str, set[tuple[str, str]]]) -> list[str]:
    """Two-pin parts with both pins on one net."""
    return [f"{ref} is shorted: both pins on {net!r}" for net, nodes in nets.items()
            for ref, pin in sorted(nodes)
            if pin == "1" and ref[0] in "RCDLF" and (ref, "2") in nodes]


def netlist(sch: Path = SCH) -> dict[str, set[tuple[str, str]]]:
    # Fresh temp dir per run, and the export's exit status is checked. Both
    # matter: the previous version wrote to a fixed /tmp path and ignored the
    # return code, so a failed export -- the documented "a whole sheet vanishes
    # from the netlist" failure among them -- left the *previous* run's file in
    # place and the test happily verified a stale artifact, printing "design
    # intent verified" about a board it had not looked at.
    if not sch.exists():
        raise SystemExit(f"schematic not found: {sch}")
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "nets.net"
        proc = subprocess.run(
            [kicad_cli(), "sch", "export", "netlist", "-o", str(tmp), str(sch)],
            capture_output=True, text=True)
        if proc.returncode != 0:
            raise SystemExit(
                f"kicad-cli netlist export failed (exit {proc.returncode})\n"
                f"{proc.stdout}\n{proc.stderr}")
        if not tmp.exists():
            raise SystemExit("kicad-cli reported success but wrote no netlist")
        text = tmp.read_text()
    tree = parse_sexp(text)[0]
    nets: dict[str, set[tuple[str, str]]] = {}
    for n in find_all(find(tree, "nets") or [], "net"):
        name = str((find(n, "name") or ["", ""])[1])
        # /DI1/f_z .. /DI8/f_z share a short name: only the first may take it
        short = name.rsplit("/", 1)[-1]
        nets[name if short in nets else short] = {
            (str((find(x, "ref") or ["", ""])[1]), str((find(x, "pin") or ["", ""])[1]))
            for x in find_all(n, "node")
        }
    return nets


def check_pin_map(fails: list[str]) -> None:
    """Validate the pin dicts against the KiCad symbol, not against themselves.

    This is the half the netlist assertions cannot do. They import DI_PINS from
    the generator, so swapping two channels' package pins moves the drawing, the
    netlist and the assertion together: green test, clean ERC, crossed channels
    on the physical board. The symbol library is an independent source -- it is
    where "package pin 45 is named PB8" actually comes from -- so checking the
    dicts against it is what makes a swap fail.

    Note this also closes a gap the netlist half never covered at all: the port
    element of each tuple ("PB8") was previously read by nothing, in the
    generator or in this test. It existed only as a comment that happened to be
    typed as code.
    """
    by_number = {p.number: p for p in SymbolLib.pins(MCU)}

    def expect(pin: str, port: str, why: str) -> None:
        got = by_number.get(pin)
        if got is None:
            fails.append(f"{why}: {MCU} has no package pin {pin}")
        elif port not in got.name.split("/"):
            # KiCad names multi-function pins "PB8/TIM4_CH3/I2C1_SCL"; the port
            # is one alternative among several, so match on the segments.
            fails.append(f"{why}: package pin {pin} is {got.name!r}, not {port}")

    for ch, (port, pin) in DI_PINS.items():
        expect(pin, port, f"DI{ch} pin map")
    for ch, (port, pin) in LED_PINS.items():
        expect(pin, port, f"LED{ch} pin map")

    # Every package pin is claimed at most once. A duplicate would silently tie
    # two functions to one physical pin, which no net assertion can see because
    # the netlist would be internally consistent.
    claimed: dict[str, str] = {}
    for label, mapping in (("DI", DI_PINS), ("LED", LED_PINS)):
        for ch, (_, pin) in mapping.items():
            owner = f"{label}{ch}"
            if pin in claimed:
                fails.append(f"package pin {pin} claimed by both {claimed[pin]} and {owner}")
            claimed[pin] = owner
    for pin, net in SIGNALS.items():
        if pin in claimed:
            fails.append(f"package pin {pin} claimed by both {claimed[pin]} and {net}")
        claimed[pin] = net
    for pin, net in SWD_PINS.items():
        if pin in claimed:
            fails.append(f"package pin {pin} claimed by both {claimed[pin]} and {net}")
        claimed[pin] = net


def main() -> int:
    nets = netlist()
    fails: list[str] = []

    # 0. The pin map itself, against the symbol library (see check_pin_map).
    check_pin_map(fails)

    def want(net: str, node: tuple[str, str], why: str) -> None:
        if node not in nets.get(net, set()):
            fails.append(f"{why}: {node[0]}.{node[1]} not on net {net!r} "
                         f"(net has {sorted(nets.get(net, []))})")

    # 1. Each channel's output reaches the MCU pin the firmware will read.
    for ch, (port, pin) in DI_PINS.items():
        want(f"DI{ch}", ("U2", pin), f"channel {ch} -> MCU {port}")
        want(f"DI{ch}", (f"R{ch}04", "2"), f"channel {ch} series resistor -> DI{ch}")

    # 2. Channel LEDs land on their own MCU pins, one per channel.
    for ch, (port, pin) in LED_PINS.items():
        want(f"LED_CH{ch}", ("U2", pin), f"LED {ch} -> MCU {port}")
        want(f"LED_CH{ch}", (f"D{10 + ch}", "1"), f"LED {ch} cathode (active low)")

    # 3. SPI and control lines actually bridge MCU and W5500.
    for pin, net in SIGNALS.items():
        want(net, ("U2", pin), f"MCU signal {net}")
    for net, w5500_pin in (("ETH_CS", "32"), ("ETH_SCK", "33"), ("ETH_MISO", "34"),
                           ("ETH_MOSI", "35"), ("ETH_INT", "36"), ("ETH_RST", "37")):
        want(net, ("U3", w5500_pin), f"W5500 {net}")

    # 4. RS485 half-duplex: DE and ~RE must move together on one MCU pin.
    want("RS485_DE", ("U4", "2"), "transceiver ~RE")
    want("RS485_DE", ("U4", "3"), "transceiver DE")
    want("RS485_DE", ("U2", "29"), "MCU drives DE/~RE")

    # 5. Field isolation: COM_F must never appear on the logic ground net.
    gnd = nets.get("GND", set())
    com = nets.get("COM_F", set())
    if not com:
        fails.append("COM_F net missing entirely")
    if gnd & com:
        fails.append(f"ISOLATION BROKEN: COM_F shares nodes with GND: {sorted(gnd & com)}")
    for ch in range(1, 9):
        # the optocoupler LED cathode side belongs to the field common
        want("COM_F", (f"U{ch}01", "2"), f"channel {ch} opto cathode -> COM_F")
        want("GND", (f"U{ch}01", "3"), f"channel {ch} opto emitter -> logic GND")

    # 6. Each channel's field input arrives from its own terminal.
    for ch in range(1, 9):
        want(f"DI{ch}_IN", ("J1", str(ch)), f"terminal {ch} -> channel {ch}")
        want(f"DI{ch}_IN", (f"R{ch}01", "1"), f"channel {ch} first dropper resistor")

    # 7. Supplies reach every supply pin.
    for ref, pins in (("U2", "1 9 24 36 48"), ("U3", "28"), ("U4", "8"), ("L1", "2")):
        for pin in pins.split():
            want("+3V3", (ref, pin), f"{ref} supply")
    for pin in "4 8 11 15 17 21".split():
        want("3V3A", ("U3", pin), "W5500 analog supply")

    # 8. Polarity and topology of the supply. LMR36510: 2 VIN, 3 EN, 5 FB, 7 BOOT, 8 SW.
    def same(why: str, *nodes: tuple[str, str]) -> None:
        if not any(set(nodes) <= n for n in nets.values()):
            fails.append(f"{why}: {', '.join('.'.join(n) for n in nodes)} not on one net")

    same("fuse feeds the anode of the reverse-polarity diode", ("F1", "2"), ("D1", "2"))
    same("VIN rail", ("D1", "1"), ("D2", "1"), ("C1", "1"), ("U1", "2"), ("U1", "3"))
    same("switch node", ("U1", "8"), ("L1", "1"), ("C4", "2"))
    same("feedback divider", ("U1", "5"), ("R1", "2"), ("R2", "1"))
    for node in (("D2", "2"), ("C1", "2"), ("U1", "1"), ("U1", "9"), ("R2", "2"), ("J2", "2")):
        want("GND", node, "power sheet return")

    # 9. Ethernet line network, HR911105A pin functions from its datasheet:
    #    1/2 TD+/-, 4 TX centre tap, 3/6 RD+/-, 5 RX centre tap, LEDs 9-10 green, 12-11 yellow.
    same("TXP", ("U3", "2"), ("J5", "1"), ("R14", "2"))
    same("TXN", ("U3", "1"), ("J5", "2"), ("R15", "2"))
    same("TX centre tap", ("J5", "4"), ("R16", "2"), ("C43", "1"))
    same("RXP to its capacitor", ("U3", "6"), ("C44", "1"), ("R17", "1"))
    same("RXN to its capacitor", ("U3", "5"), ("C45", "1"), ("R18", "1"))
    same("RD+", ("C44", "2"), ("J5", "3"))
    same("RD-", ("C45", "2"), ("J5", "6"))
    same("RX centre tap", ("J5", "5"), ("R17", "2"), ("R18", "2"), ("C46", "1"))
    same("LINK LED cathode", ("U3", "25"), ("J5", "10"))
    same("ACT LED cathode", ("U3", "27"), ("J5", "11"))
    same("RS-485 A", ("U4", "6"), ("J4", "1"), ("D5", "1"), ("R23", "1"))
    same("RS-485 B", ("U4", "7"), ("J4", "2"), ("D5", "2"), ("J6", "2"))
    if nets.get("CHASSIS", set()) & gnd:
        fails.append("CHASSIS is tied to GND")

    check_channels(nets, fails)
    fails += shorted_parts(nets)
    fails += crossed_pins([gen.build_root(), gen.build_power(), gen.build_mcu(), gen.build_eth(),
                           gen.build_rs485(), gen.build_indication(), gen.build_channel()])

    # 10. No net should be left with a single node -- that is a wire to nowhere.
    singles = [n for n, nodes in nets.items() if len(nodes) == 1 and not n.startswith("unconnected")]
    if singles:
        fails.append(f"single-node nets: {sorted(singles)}")

    if fails:
        print(f"DESIGN INTENT: {len(fails)} problem(s)")
        for f in fails:
            print("  -", f)
        return 1
    print(f"design intent verified: {len(nets)} nets, channel/MCU/Ethernet/RS485 "
          f"mapping correct, field common isolated from logic ground")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
