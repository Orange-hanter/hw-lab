#!/usr/bin/env python3
"""Generate di-8ch-nano.kicad_pcb with tools/kipcb: 2 layers, field side shared with di-8ch-stm32.

    ../../hw pcb di-8ch-nano && ../../hw route di-8ch-nano \\
        --pour /COM_F:0-27.6,GND:35-68 --stitch 4

The Nano lies below the isolation gap with D2..D9 towards the optocouplers and its USB at the
left edge.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("di_pcb", HERE.parent / "di-8ch-stm32" / "gen_pcb.py")
assert _spec and _spec.loader
di = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(di)

from kipcb import Board, Rect  # noqa: E402  (path set up by di)

W, H = 92.0, 68.0


def main() -> int:
    di.netclasses(HERE / f"{HERE.name}.kicad_pro", [
        ("Default", 0.25, 0.2, []),
        ("Supply", 0.4, 0.2, ["+5V", "/+5V_NANO"]),
        ("Field", 0.4, 0.3, di.FIELD)])
    di.isolation_rule(HERE / f"{HERE.name}.kicad_pcb", 7.0)
    b = Board(HERE, HERE.name)
    b.setup(layers=2)
    b.outline(W, H)
    for i, (x, y) in enumerate(((3.5, 3.5), (W - 3.5, 3.5), (3.5, H - 3.5), (W - 3.5, H - 3.5))):
        b.hole(x, y, f"H{i + 1}")
    di.field_side(b, W)
    b.put_edge("A1", 270, "l", 51.0, Rect(0, 0, W, H), overhang=-0.3)
    v5 = b.pad("A1", "27")
    b.put("F1", v5[0], 65.2, 0)
    b.put("D1", 52.0, 58.0, 270)
    b.put("C2", 56.0, 58.0, 270)
    b.put("C1", 59.0, 58.0, 270)
    b.put("R1", 52.0, 65.0, 0)
    b.put("D2", 56.0, 65.0, 180)
    for bad in b.overlaps():
        print("OVERLAP:", bad)
    left = [r for r in b.fps if r not in b.placed and r[0] != "H"]
    if left:
        print("NOT PLACED:", *left)
    di.silk(b, show=("U", "J", "A"))
    b.text("ACT", 59.6, 65.0, 0.8)
    b.text("DI-8CH Nano  LianTech  rev A", 72.0, 52.0, 1.0)
    di.mark(b, 73.0, 59.0)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
