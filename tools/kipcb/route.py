#!/usr/bin/env python3
"""Autoroute a board with Freerouting: export DSN -> freerouting -> import SES.

Run with KiCad's python:  route.py <board.kicad_pcb> [--passes N] [--import-only]
Writes build/<name>.dsn/.ses next to the board, then <board>.kicad_pcb in place
(generated boards only: the generator is the source, rerun it to start over).
"""
from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import pcbnew

JAR = Path(os.environ.get("FREEROUTING_JAR",
                          Path.home() / ".cache/hw-lab/freerouting-2.6.0.jar"))


def parse_pour(spec: str) -> dict[str, list[tuple[float, ...]]]:
    """"GND" = whole board; "COM_F:0-26,GND:33-90" = isolated domains, each net only
    between two heights of the board (mm from its top edge); "GND:0-20/30-56" also limits
    the width (mm from the left edge). Rectangles of a
    net listed twice are joined."""
    out: dict[str, list[tuple[float, ...]]] = {}
    for item in filter(None, spec.split(",")):
        net, _, span = item.partition(":")
        out.setdefault(net, []).append(tuple(float(v) for v in re.split("[-/]", span)) if span else ())
    return out


def pour(b, net: str, spans: list[tuple[float, ...]], inset_mm: float = 0.6):
    """Outer-layer pour of `net` over the board outline (or rectangles of it), solid
    pad connection (reflow assembly; thermal spokes starve on QFN thermal vias), lowest
    priority."""
    ni = b.FindNet(net)
    bb = b.GetBoardEdgesBoundingBox()
    d = pcbnew.FromMM(inset_mm)
    area = pcbnew.SHAPE_POLY_SET()
    for span in spans:
        top, low, left, right = [pcbnew.FromMM(v) for v in (*span, *(0, 1e3, 0, 1e3)[len(span):])]
        x0, x1 = max(bb.GetX() + d, bb.GetX() + left), min(bb.GetRight() - d, bb.GetX() + right)
        y0, y1 = max(bb.GetY() + d, bb.GetY() + top), min(bb.GetBottom() - d, bb.GetY() + low)
        rect = pcbnew.SHAPE_POLY_SET()
        rect.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            rect.Append(x, y)
        area.BooleanAdd(rect)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        z = pcbnew.ZONE(b)
        z.SetLayer(layer)
        z.SetNet(ni)
        z.SetAssignedPriority(0)
        z.SetZoneName(f"{net}_{b.GetLayerName(layer)}")
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetMinThickness(pcbnew.FromMM(0.25))
        z.SetLocalClearance(pcbnew.FromMM(0.3))
        z.Outline().BooleanAdd(area)            # SetOutline would take ownership of `area`
        b.Add(z)


def stitch(b, net: str, pitch_mm: float, d_mm: float = 0.6, drill_mm: float = 0.3) -> int:
    """Vias on a grid wherever the filled F.Cu and B.Cu pours of `net` both cover the via
    with margin, off pads. Ties pour islands cut out by tracks back to the net."""
    fills = [[z.GetFilledPolysList(ly) for z in b.Zones()
              if z.GetNetname() == net and z.IsOnLayer(ly)] for ly in (pcbnew.F_Cu, pcbnew.B_Cu)]
    ni, bb, step = b.FindNet(net), b.GetBoardEdgesBoundingBox(), pcbnew.FromMM(pitch_mm)
    rad = pcbnew.FromMM(d_mm / 2 + 0.1)
    ring = [(int(rad * math.cos(k * math.pi / 4)), int(rad * math.sin(k * math.pi / 4)))
            for k in range(8)] + [(0, 0)]
    pads = [pad.GetBoundingBox() for pad in b.GetPads()]
    for box in pads:
        box.Inflate(rad)
    # hole to hole: keep a via diameter away from the vias already there
    vias = [t.GetPosition() for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    near = pcbnew.FromMM(d_mm)
    n = 0
    for x in range(bb.GetX() + step // 2, bb.GetRight(), step):
        for y in range(bb.GetY() + step // 2, bb.GetBottom(), step):
            pts = [pcbnew.VECTOR2I(x + dx, y + dy) for dx, dy in ring]
            if any(box.Contains(pts[-1]) for box in pads):
                continue
            if any(math.hypot(x - v.x, y - v.y) < near for v in vias):
                continue
            if not all(any(f.Contains(q) for f in layer) for layer in fills for q in pts):
                continue
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pts[-1])
            v.SetWidth(pcbnew.FromMM(d_mm))
            v.SetDrill(pcbnew.FromMM(drill_mm))
            v.SetNet(ni)
            b.Add(v)
            n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pcb", type=Path)
    ap.add_argument("--passes", type=int, default=10)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--import-only", action="store_true")
    ap.add_argument("--resume", action="store_true",
                    help="route on top of the board's existing tracks (after a previous run)")
    ap.add_argument("--pour", default="GND",
                    help="net poured on F.Cu/B.Cu after routing ('' = none); "
                         "NET:y0-y1,NET2:y2-y3 pours bands (isolated domains)")
    ap.add_argument("--stitch", type=float, default=0,
                    help="pitch in mm of vias joining the F.Cu/B.Cu pours (0 = none)")
    a = ap.parse_args()
    pours = parse_pour(a.pour)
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
                if z.GetZoneName() in {f"{n}_{ly}" for n in pours for ly in ("F.Cu", "B.Cu")}:
                    b.Delete(z)             # Remove() leaves the board broken for the second LoadBoard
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
    for net, spans in pours.items():
        pour(b, net, spans)
    filler = pcbnew.ZONE_FILLER(b)
    filler.Fill(b.Zones())
    if pours and a.stitch:
        print(f"stitching vias: {sum(stitch(b, net, a.stitch) for net in pours)}")
        filler.Fill(b.Zones())
    b.Save(str(pcb))
    print(f"routed {pcb.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
