"""Validate the pin-coordinate transform against KiCad itself.

The transform is the one thing in kisch.py that cannot be reasoned about safely
-- library space is Y-up, schematic space is Y-down, and rotation/mirror order
is a convention. So we assert it the only way that counts: emit a schematic in
every orientation, let kicad-cli build the netlist, and check the nets came out
as intended.
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from kisch import Sheet, find, find_all, parse_sexp  # noqa: E402

KICAD_CLI = os.environ.get(
    "KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/kisch-test")


def build() -> Path:
    sch = Sheet("xform-test", project="xform-test", uuid_seed="xform-test",
                paper="A4", title="kisch transform validation")

    # One resistor per orientation. Each is wired power -> R -> named net, so a
    # correct transform yields exactly one net per resistor, with both the power
    # symbol and the label on it.
    cases = [
        ("R1", 0, ""), ("R2", 90, ""), ("R3", 180, ""), ("R4", 270, ""),
        ("R5", 0, "y"), ("R6", 90, "y"), ("R7", 0, "x"), ("R8", 270, "x"),
    ]
    for i, (ref, rot, mir) in enumerate(cases):
        x = 30.0 + i * 20.0
        r = sch.place("Device:R", ref, "1k", at=(x, 60), rot=rot, mirror=mir)
        sch.pin_power(r, "1", "+3V3", length=5.08)
        sch.stub_label(r, "2", f"OUT{i + 1}", length=5.08)

    # A two-pin part whose pins are not vertically symmetric, to catch a
    # transform that only happens to work on symmetric symbols.
    d = sch.place("Device:D", "D1", "1N4148", at=(30, 110), rot=90)
    sch.pin_power(d, "1", "GND", length=5.08)
    sch.stub_label(d, "2", "DOUT", length=5.08)

    # A multi-pin IC: verifies pin lookup by number on a rectangular body.
    u = sch.place("Isolator:PC817", "U1", "PC817", at=(90, 110))
    sch.stub_label(u, "1", "OPTO_A", length=5.08)
    sch.stub_label(u, "2", "OPTO_K", length=5.08)
    sch.stub_label(u, "4", "OPTO_C", length=5.08)
    sch.pin_power(u, "3", "GND", length=5.08)

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "xform-test.kicad_sch"
    sch.write(path, root_page="1")
    (OUT / "xform-test.kicad_pro").write_text('{"meta":{"filename":"xform-test.kicad_pro","version":3}}\n')
    return path


def run(*args: str) -> str:
    p = subprocess.run([KICAD_CLI, *args], capture_output=True, text=True)
    return p.stdout + p.stderr


def main() -> int:
    path = build()

    erc = run("sch", "erc", "--exit-code-violations", "-o", str(OUT / "erc.rpt"), str(path))
    if "Failed to load" in erc:
        print("FAIL: schematic does not load\n" + erc)
        return 1

    report = (OUT / "erc.rpt").read_text()
    net = run("sch", "export", "netlist", "-o", str(OUT / "test.net"), str(path))
    if "Error" in net or not (OUT / "test.net").exists():
        print("FAIL: netlist export\n" + net)
        return 1

    # Parse the netlist into {net name: {(ref, pin), ...}} rather than matching
    # substrings -- the point is to check *which pin* landed on which net, which
    # is exactly what a bad transform gets wrong.
    tree = parse_sexp((OUT / "test.net").read_text())[0]
    nets: dict[str, set[tuple[str, str]]] = {}
    nets_node = find(tree, "nets") or []
    for n in find_all(nets_node, "net"):
        # KiCad prefixes a local label with its sheet path ("/OUT1" on the root
        # sheet); power nets are global and keep their bare name.
        name = str((find(n, "name") or ["", ""])[1]).rsplit("/", 1)[-1]
        nodes = set()
        for nd in find_all(n, "node"):
            nodes.add((str((find(nd, "ref") or ["", ""])[1]),
                       str((find(nd, "pin") or ["", ""])[1])))
        nets[name] = nodes

    failures = []

    # Pin 1 of every resistor must be on +3V3 and pin 2 on its own OUTn net.
    # If rotation or mirroring is composed wrongly the two swap, which is the
    # failure mode this whole test exists to catch.
    for i in range(1, 9):
        want = (f"R{i}", "2")
        if nets.get(f"OUT{i}") != {want}:
            failures.append(f"OUT{i} = {sorted(nets.get(f'OUT{i}', []))}, expected [{want}]")
    if nets.get("+3V3") != {(f"R{i}", "1") for i in range(1, 9)}:
        got = sorted(nets.get("+3V3", []))
        failures.append(f"+3V3 = {got}, expected pin 1 of R1..R8")

    # Asymmetric two-pin part, and a 4-pin IC by pin number.
    if nets.get("DOUT") != {("D1", "2")}:
        failures.append(f"DOUT = {sorted(nets.get('DOUT', []))}, expected [('D1','2')]")
    for label, want in (("OPTO_A", ("U1", "1")), ("OPTO_K", ("U1", "2")),
                        ("OPTO_C", ("U1", "4"))):
        if nets.get(label) != {want}:
            failures.append(f"{label} = {sorted(nets.get(label, []))}, expected [{want}]")
    if nets.get("GND") != {("D1", "1"), ("U1", "3")}:
        failures.append(f"GND = {sorted(nets.get('GND', []))}, expected D1.1 and U1.3")

    # The geometry-bug classes this generator exists to prevent.
    for bad in ("unconnected_wire_endpoint", "wire_dangling", "endpoint_off_grid",
                "lib_symbol_mismatch", "pin_not_connected"):
        if bad in report:
            failures.append(f"ERC reports {bad}")

    if failures:
        print("TRANSFORM VALIDATION FAILED")
        for f in failures:
            print("  -", f)
        print("\n--- ERC ---\n" + report[:2000])
        return 1

    print("transform validated: all orientations connect, ERC clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
