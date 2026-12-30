"""Builds everything in this folder: python3 cad/build.py   (needs the SolidCraft app, macOS; about two minutes)

actuator.sc, robot.sc   models with their drawings inside, opened in SolidCraft
drawings/*.pdf          the same drawings for the workshop
img/                    pictures and the trot
"""
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import actuator
import draw_actuator
import draw_robot
import robot
from sc import CLI, run

HERE = Path(__file__).resolve().parent


def findings(name, r):
    for f in r["findings"]:
        if f["kind"] not in ("empty_field", "overridden"):
            print(f"{name}: {f['kind']} {f['object']['kind']} {f['why'][:160]}")


def main():
    act, rob, pdf, img = HERE / "actuator.sc", HERE / "robot.sc", HERE / "drawings", HERE / "img"
    for q in (pdf, img):
        q.mkdir(exist_ok=True)
    run(actuator.build(), save=act)
    findings("actuator", draw_actuator.main(act, pdf / "RD-01-actuator.pdf"))
    run(robot.build(act), save=rob)
    comps = run([{"command": "component.list", "params": {"compact": True}}], src=rob)[0]["components"]
    run(robot.joints(comps), src=rob, save=rob)

    def shot(src, out, *args):
        subprocess.run([CLI, "snapshot", str(src), "--out", str(img / out), "--no-grid", "--no-axes", *args], check=True, capture_output=True, timeout=120)

    size = ("--width", "1400", "--height", "1000")
    with ThreadPoolExecutor(3) as pool:                       # the drawings are written into the file, so they go on a copy
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "robot.sc"
            shutil.copy(rob, copy)
            jobs = [pool.submit(shot, rob, "robot.png", "--view", "iso", *size), pool.submit(shot, act, "actuator-section.png", "--view", "front", "--section", "y=0,flip", *size),
                    pool.submit(run, [{"command": "motion.export_animation", "params": {"study": robot.STUDIES[0], "path": str(img / "trot.gif"), "samples": 23, "grid": False, "axes": False}}], src=copy)]
            for j in jobs:
                j.result()
    findings("robot", draw_robot.main(rob, pdf / "RD-00-robot.pdf"))
    for q in (act, rob):
        q.with_name(q.name + ".bak").unlink(missing_ok=True)   # left by the command line tool


if __name__ == "__main__":
    sys.exit(main())
