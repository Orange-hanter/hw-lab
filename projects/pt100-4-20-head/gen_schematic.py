#!/usr/bin/env python3
"""Generate pt100-4-20-head.kicad_sch. The circuit lives in ../pt100-4-20/gen_schematic.py
(build(head=True)); edit it there."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pt100-4-20"))
from gen_schematic import build  # noqa: E402

if __name__ == "__main__":
    build(HERE.name, HERE, head=True)
