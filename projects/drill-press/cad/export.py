"""STL for the printer, STEP for the workshop and pictures, side by side. Called by build.py; every part is rebuilt alone, in its own coordinates."""
import subprocess
from concurrent.futures import ThreadPoolExecutor
from math import cos, radians, sin

import press
from press import H_COVER, R_H, p
from sc import CLI, Script, run

# part -> a point on the face that lies on the bed
PRINT = {press.magnet_ring: (15, 3, 0), press.housing: (-32, 0, 0), press.window_cover: (R_H + 1.4, 0, 0), press.hall_holder: (5, 5, 3), press.strap: (-p.KTR[0] - 2, 0, 0),
         press.clamp: (30, 0, 0), press.cover: (30 * cos(radians(20)), 30 * sin(radians(20)), H_COVER), press.guard_ring: (0, 28, p.GUARD_H),
         press.guard_frame: (54 * cos(radians(30)), 54 * sin(radians(30)), 27), press.column_arm: (50, 0, 0), press.control_box: (95, 65, 0), press.control_panel: (95, 65, 0)}
TURNED = (press.body, press.spindle, press.adapter, press.spacer)


def alone(make):
    s = Script()
    for name, rho in press.RHO.items():
        s("material.create", name=name, density_g_cm3=rho)
    make(s)
    return s


def stl(make, out):
    s = alone(make)
    s("body.print_face", body=s.body, point=list(PRINT[make]))
    path = out / "print" / f"{make.__name__}.stl"
    s("file.export_stl", path=str(path), bodies=[s.body], lay_on_print_faces=True)
    run(s)
    return path


def step(make, out):
    s = alone(make)
    path = out / "step" / f"{make.__name__}.step"
    s("file.export_step", path=str(path))
    run(s)
    return path


def shot(src, out, *args):
    subprocess.run([CLI, "snapshot", str(src), "--out", str(out), "--no-grid", "--no-axes", *args], check=True, capture_output=True, timeout=240)
    return out


def main(src, out, img):
    opened = out / "guard-open.sc"
    run([{"command": "joint.drive", "params": {"joint": "Щиток", "value": 95, "quiet": True}}, {"command": "joint.drive", "params": {"joint": "Подача", "value": 30, "quiet": True}}], src=src, save=opened)
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(stl, m, out) for m in PRINT] + [pool.submit(step, m, out) for m in TURNED]
        jobs += [pool.submit(shot, src, img / "press.png", "--view", "iso", "--width", "1100", "--height", "1200"),
                 pool.submit(shot, src, img / "section.png", "--view", "front", "--section", "y=0,flip", "--width", "900", "--height", "1300"),
                 pool.submit(shot, opened, img / "guard-open.png", "--view", "iso", "--width", "1100", "--height", "1200")]
        for j in jobs:
            j.result()
