"""Builds everything in this folder: python3 cad/build.py   (needs the SolidCraft app, macOS; about six minutes)

actuator.sc, robot.sc, bench.sc   models with their drawings inside, opened in SolidCraft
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
import bench
import draw_actuator
import draw_bench
import draw_robot
import robot
from sc import CLI, run

HERE = Path(__file__).resolve().parent


def findings(name, r):
    for f in r["findings"]:
        if f["kind"] not in ("empty_field", "overridden"):
            print(f"{name}: {f['kind']} {f['object']['kind']} {f['why'][:160]}")


def assembly(module, act, out):
    """Parts and placements first, joints after: they need the ids of the first pass."""
    run(module.build(act), save=out)
    comps = run([{"command": "component.list", "params": {"compact": True}}], src=out)[0]["components"]
    run(module.joints(comps), src=out, save=out)


def main():
    act, rob, ben, pdf, img = HERE / "actuator.sc", HERE / "robot.sc", HERE / "bench.sc", HERE / "drawings", HERE / "img"
    busy = [q.name for q in (act, rob, ben) if (HERE / f".~{q.name.removesuffix('.sc')}.sc.lock").exists()]
    if busy and "--force" not in sys.argv:
        print(f"open in SolidCraft: {', '.join(busy)}. Close them, or pass --force: unsaved changes there would collide with the new files")
        return 1
    for q in (pdf, img):
        q.mkdir(exist_ok=True)
    run(actuator.build(), save=act)
    findings("actuator", draw_actuator.main(act, pdf / "RD-01-actuator.pdf"))

    def shot(src, out, *args):
        subprocess.run([CLI, "snapshot", str(src), "--out", str(img / out), "--no-grid", "--no-axes", *args], check=True, capture_output=True, timeout=240)

    def photo(src, tmp, name, *args):
        """The same as a JPEG: the hatching or many small parts make a PNG of 1.4 MB."""
        png = Path(tmp) / f"{name}.png"
        shot(src, png, *args)
        subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85", png, "--out", img / f"{name}.jpg"], check=True, capture_output=True)

    size = ("--width", "1400", "--height", "1000")

    def the_bench():
        assembly(bench, act, ben)
        shot(ben, "bench.png", "--view", "iso", *size)
        findings("bench", draw_bench.main(ben, pdf / "RD-09-bench.pdf"))

    def the_feet(tmp):
        pair = Path(tmp) / "feet.sc"
        run(robot.foot_pair(), save=pair)
        photo(pair, tmp, "foot", "--section", "x=0", "--camera", '{"target": [0, -22.5, 2], "yaw": -1.5708, "pitch": 0, "distance": 62}', "--width", "1400", "--height", "900")

    with ThreadPoolExecutor(4) as pool, tempfile.TemporaryDirectory() as tmp:
        side, feet = pool.submit(the_bench), pool.submit(the_feet, tmp)
        assembly(robot, act, rob)
        copy = Path(tmp) / "robot.sc"                         # the drawings are written into the file, so they go on while a copy is filmed
        shutil.copy(rob, copy)
        shutil.copy(act, Path(tmp) / "actuator.sc")
        jobs = [side, feet, pool.submit(shot, copy, "robot.png", "--view", "iso", *size), pool.submit(photo, copy, tmp, "deck", "--camera", '{"target": [0, 10, 40], "yaw": 0.9, "pitch": 0.75, "distance": 420}', "--width", "1400", "--height", "900"),
                pool.submit(photo, copy, tmp, "head", "--camera", '{"target": [80, 0, 30], "yaw": -0.7, "pitch": 0.45, "distance": 480}', "--width", "1400", "--height", "900"),
                pool.submit(shot, act, "actuator-section.png", "--view", "front", "--section", "y=0,flip", *size),
                pool.submit(run, [{"command": "motion.export_animation", "params": {"study": robot.STUDIES[0], "path": str(img / "trot.gif"), "samples": 23, "grid": False, "axes": False}}], src=copy)]
        findings("robot", draw_robot.main(rob, pdf / "RD-00-robot.pdf"))
        for j in jobs:
            j.result()
    for q in (act, rob, ben):
        q.with_name(q.name + ".bak").unlink(missing_ok=True)   # left by the command line tool
    return 0


if __name__ == "__main__":
    sys.exit(main())
