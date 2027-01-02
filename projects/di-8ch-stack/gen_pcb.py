#!/usr/bin/env python3
"""Generate di-8ch-stack.kicad_pcb: the layout of ../di-8ch-din with the stack bus in place of 24 V.

    ../../hw pcb di-8ch-stack && ../../hw route di-8ch-stack --stitch 4 --passes 16 \
        --pour '/GND_F:63.3-85,/RS485/GND_ISO:0-18.8/0-17,GND:0-22.2/20.5-56.5,GND:22.2-59.7'

Inputs, RS-485, Ethernet, MCU and LEDs stand where ../di-8ch-din/gen_pcb.py puts them, so the
domains and the front are the same. Contacts and holes: ../stack-psu/bus.py.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("din_pcb", HERE.parent / "di-8ch-din" / "gen_pcb.py")
din = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(din)

sys.path.insert(0, str(HERE.parent / "stack-psu"))
import bus  # noqa: E402

di, pcbnew, Board, Rect = din.di, din.pcbnew, din.Board, din.Rect
W, H = bus.W, bus.H
din.SWD = (16.9, 54.4)                  # clear of the pins that go down to the next board
din.U4_X = 8.7                          # clear of the second hole
MARK, NAME = (27.6, 30.6), (27.0, 38.7)


def stack(b: Board) -> None:
    b.put("J2", *bus.PIN1, 0)
    (mx, my), (nx, ny) = MARK, NAME
    for r in ((2.5, 28.4, 7, 50), (mx - 4.4, my - 4.4, mx + 4.4, my + 4.4), (nx - 9.5, ny - 1, nx + 9.5, ny + 1),
              (15.5, 51.4, 28.5, 52.8)):        # labels, mark, name
        b.reserve(Rect(*r))
    for n in bus.PINS:
        got, want = b.pad("J2", str(n)), bus.contact(n)
        assert max(abs(got[0] - want[0]), abs(got[1] - want[1])) < 0.01, (n, got, want)
    b.put("U1", 18.2, 43.6, 180)        # CANH and CANL to the socket
    b.put("U7", 15.0, 36.6, 0)          # 3.3 V limiter: inputs to the socket
    b.put("U8", 15.0, 30.6, 0)          # 5 V limiter
    b.put("C5", 19.2, 34.9, 90)
    b.put("C6", 21.8, 34.9, 90)
    for net, ref, hi, lo in (("/STACK/3V3_BUS", "U7", 7, 8), ("/STACK/5V_BUS", "U8", 3, 4)):
        p, q, i, en = bus.contact(hi), bus.contact(lo), b.pad(ref, "1"), b.pad(ref, "3")
        x = i[0] - 1.25
        b.track(net, [q, p], 0.8)
        b.track(net, [p, (x, p[1]), (x, i[1]), i], 0.4)
        b.track(net, [(x, p[1]), (x, en[1]), en], 0.4)
    out, c5, c6 = b.pad("U7", "6"), b.pad("C5", "1"), b.pad("C6", "1")
    b.track("+3V3", [out, (c5[0], out[1]), c5], 0.8)
    b.track("+3V3", [c5, c6], 1.0)
    for d in (-0.45, 0.45):             # into the plane
        b.via("+3V3", (c5[0] + c6[0]) / 2 + d, c5[1])


def stack_small(b: Board) -> None:
    """After bus(): the supply capacitors of U4 have the first choice."""
    di.near(b, {"R1": ("U7", "5"), "R2": ("U8", "5"), "C1": ("U8", "6"), "C4": ("U7", "1"), "C7": ("U8", "1"),
                "C2": ("U1", "3"), "C3": ("U1", "5")}, Rect(12.6, 23, 24, 48.5), max_d=12)


def labels(b: Board) -> None:
    for s, n in (("5V", 3), ("3V3", 7), ("CAN", 11), ("I2C", 15)):
        b.text(s, 5.2, bus.contact(n)[1], 0.8)


def main() -> int:
    pro = HERE / f"{HERE.name}.kicad_pro"
    di.netclasses(pro, [
        ("Default", 0.2, 0.2, []),
        ("Supply", 0.25, 0.2, ["+3V3", "+5V", "/STACK/?V*_BUS", "/ETHERNET/3V3A"]),
        ("Power", 0.5, 0.2, ["/ETHERNET/CHASSIS"]),
        ("Field", 0.3, 0.2, ["/GND_F", "/DI*_IN", "/PAIR?/*_a", "/PAIR?/*_b", "*SUB?-Pad*"]),
        ("Bus", 0.25, 0.2, ["/RS485/GND_ISO", "/RS485/VISO", "/RS485/RS485_*", "/RS485/term", "*U4-NC*"])])
    data = json.loads(pro.read_text())
    data["board"]["design_settings"]["rule_severities"]["silk_edge_clearance"] = "ignore"
    pro.write_text(json.dumps(data, indent=2) + "\n")
    din.dru(HERE / f"{HERE.name}.kicad_pcb")
    b = Board(HERE, HERE.name)
    b.setup(layers=4)
    for ly in (din.IN1, din.IN2):
        b.b.SetLayerType(ly, pcbnew.LT_POWER)
    b.outline(W, H)
    for i, (x, y) in enumerate(bus.HOLES, 1):
        b.hole(x, y, f"H{i}", "MountingHole:MountingHole_2.7mm_M2.5", "M2.5", clear=2.9)
    din.inputs(b)
    stack(b)
    din.bus(b)
    stack_small(b)
    labels(b)
    din.ethernet(b)
    din.logic(b)
    for bad in b.overlaps():
        print("OVERLAP:", bad)
    left = b.auto_all([r for r in b.fps if r not in b.placed and r[0] != "H"], lambda r: din.LOGIC)
    if left:
        print("NOT PLACED:", " ".join(sorted(left)))
    di.silk(b, hide=("U1", "U6", "U7", "U8", "J1", "J2", "J3", "J4", "J5"))
    m, lx, ly, f0, f1 = 0.6, din.LOG_X, din.LOG_Y, din.FIELD0 - 0.05, din.FIELD1 + 0.05
    logic_area = [(lx, m), (W - m, m), (W - m, f0), (m, f0), (m, ly), (lx, ly)]
    b.zone("GND", din.IN1, logic_area, name="GND_In1")
    b.rect_zone("/GND_F", din.IN1, Rect(m, f1, W - m, H - m), name="GND_F_In1")
    b.zone("+3V3", din.IN2, logic_area, name="3V3_In2")
    b.rect_zone("/ETHERNET/3V3A", din.IN2, Rect(35.4, 19.8, 49.0, 31.4), name="3V3A_In2", priority=5)
    b.text("DI-8CH STACK rev A", *NAME, 1.0)
    di.mark(b, *MARK)
    b.fill_and_save()
    print(f"wrote {b.path.name}: {len(b.fps)} footprints")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
