#!/usr/bin/env python3
"""Check the exported netlist of di-8ch-nano against design intent (ERC cannot).

    python3 gen_schematic.py && python3 verify.py

Channel -> Nano pin as the firmware reads it, polarity of every channel, field/logic isolation,
the PTC in series with the 5 V rail. Exits 1 on any mismatch.
"""
import importlib.util
from pathlib import Path

import gen_schematic as gen     # first: it puts tools/kisch on the path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("di_verify", HERE.parent / "di-8ch-stm32" / "verify.py")
assert _spec and _spec.loader
v = importlib.util.module_from_spec(_spec)

# firmware/di_modbus.asm, sample_inputs: bit 0..7 = PD2..PD7, PB0, PB1 = Nano D2..D9
FIRMWARE = {1: "D2", 2: "D3", 3: "D4", 4: "D5", 5: "D6", 6: "D7", 7: "D8", 8: "D9"}


def main() -> int:
    import sys
    sys.modules["gen_schematic_nano"] = sys.modules.pop("gen_schematic")
    _spec.loader.exec_module(v)     # imports its own gen_schematic
    from kisch import SymbolLib

    nets = v.netlist(HERE / "di-8ch-nano.kicad_sch")
    fails: list[str] = []
    names = {p.number: p.name for p in SymbolLib.pins(gen.NANO)}
    for ch, port in FIRMWARE.items():
        pin = gen.DI_TO_NANO[ch]
        if port not in names[pin].split("/"):
            fails.append(f"DI{ch}: Nano pin {pin} is {names[pin]!r}, firmware reads {port}")
        for node in (("A1", pin), (f"R{ch}04", "2")):
            if node not in nets.get(f"DI{ch}", set()):
                fails.append(f"DI{ch}: {node[0]}.{node[1]} not on the net")
    v.check_channels(nets, fails)
    fails += v.shorted_parts(nets)
    fails += v.crossed_pins([gen.build_root(), gen.di.build_channel(rail="+5V", project=gen.PROJECT)])
    if nets["GND"] & nets["COM_F"]:
        fails.append("ISOLATION BROKEN: COM_F shares nodes with GND")
    if nets.get("+5V_NANO") != {("A1", gen.NANO_5V), ("F1", "1")} or ("F1", "2") not in nets["+5V"]:
        fails.append("PTC F1 is not in series between the Nano 5V pin and +5V")
    if ("D1", "1") not in nets["+5V"] or ("D1", "2") not in nets["GND"]:
        fails.append("D1 is unidirectional: cathode (1) to +5V, anode (2) to GND")
    if not any({("R1", "2"), ("D2", "2")} <= n for n in nets.values()) or ("D2", "1") not in nets["GND"]:
        fails.append("ACT LED: R1 to the anode, cathode to GND")
    for f in fails:
        print("  -", f)
    print(f"di-8ch-nano: {len(nets)} nets, {len(fails)} problem(s)")
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
