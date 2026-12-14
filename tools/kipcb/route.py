#!/usr/bin/env python3
"""Autoroute a board with Freerouting: export DSN -> freerouting -> import SES.

Run with KiCad's python:  route.py <board.kicad_pcb> [--passes N] [--import-only]
Writes build/<name>.dsn/.ses next to the board, then <board>.kicad_pcb in place
(generated boards only: the generator is the source, rerun it to start over).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

import pcbnew

JAR = Path(os.environ.get("FREEROUTING_JAR",
                          Path.home() / ".cache/hw-lab/freerouting-2.6.0.jar"))


def pour(b, net: str, inset_mm: float = 0.6):
    """Outer-layer pour of `net` over the board outline, solid pad connection (reflow
    assembly; thermal spokes starve on QFN thermal vias), lowest priority."""
    ni = b.FindNet(net)
    bb = b.GetBoardEdgesBoundingBox()
    d = pcbnew.FromMM(inset_mm)
    x0, y0, x1, y1 = bb.GetX() + d, bb.GetY() + d, bb.GetRight() - d, bb.GetBottom() - d
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(ni)
        z.SetAssignedPriority(0)
        z.SetZoneName(f"{net}_{b.GetLayerName(layer)}")
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        ol = z.Outline()
        ol.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(x, y)
        b.Add(z)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pcb", type=Path)
    ap.add_argument("--passes", type=int, default=10)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--import-only", action="store_true")
    ap.add_argument("--resume", action="store_true",
                    help="route on top of the board's existing tracks (after a previous run)")
    ap.add_argument("--pour", default="GND",
                    help="net poured on F.Cu/B.Cu after routing ('' = none)")
    a = ap.parse_args()
    pcb = a.pcb.resolve()
    build = pcb.parent / "build"
    build.mkdir(exist_ok=True)
    dsn, ses = build / f"{pcb.stem}.dsn", build / f"{pcb.stem}.ses"
    if not a.import_only:
        b = pcbnew.LoadBoard(str(pcb))
        if a.resume:
            # start from the routed board: drop the outer pours (they would export as
            # planes) and let Freerouting finish the remaining connections
            for z in list(b.Zones()):
                if z.GetZoneName() in (f"{a.pour}_F.Cu", f"{a.pour}_B.Cu"):
                    b.Remove(z)
            b.Save(str(pcb))
        if not pcbnew.ExportSpecctraDSN(b, str(dsn)):
            print("DSN export failed", file=sys.stderr)
            return 1
        ses.unlink(missing_ok=True)
        r = subprocess.run(["java", "-jar", str(JAR), "-de", str(dsn), "-do", str(ses),
                            "-mp", str(a.passes), "-mt", str(a.threads),
                            "--gui.enabled=false"])
        if not ses.exists():
            print(f"freerouting exit {r.returncode}, no SES", file=sys.stderr)
            return 1
    b = pcbnew.LoadBoard(str(pcb))
    if not pcbnew.ImportSpecctraSES(b, str(ses)):
        print("SES import failed", file=sys.stderr)
        return 1
    if a.pour:
        pour(b, a.pour)
    filler = pcbnew.ZONE_FILLER(b)
    filler.Fill(b.Zones())
    b.Save(str(pcb))
    print(f"routed {pcb.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
