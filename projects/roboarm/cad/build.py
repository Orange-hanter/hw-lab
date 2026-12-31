"""Builds everything in this folder: python3 cad/build.py [--fast]   (needs the SolidCraft app, macOS; about two minutes)

arm.sc             model with its drawings inside, opened in SolidCraft
drawings/*.pdf     the same drawings for the workshop
img/               pictures and the pick and place; build/card.png for docs/card.jpg

--fast: model and checks only. The checks: volumes against mech/build/volumes.json (the same parts built by OpenCascade, run
mech/build.py first), one body per part, placement of every link against the kinematics of the firmware.
"""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from math import cos, radians, sin
from pathlib import Path

import arm
from arm import HERE, JOINT, LINKS, NAMES, STUDY, VOLUMES
from sc import CLI, run

POSE = (20, 55, -70, 0, -40, 0)
CHECK = (30, 40, -60, 50, -35, 70)


def quiet(script, **kw):
    """Pieces that are joined by a later feature are normal here: every part is checked for being one body afterwards."""
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        res = run(script, **kw)
    print("\n".join(q for q in text.getvalue().splitlines() if "separate pieces" not in q), end="")
    return res


def drive(pose):
    return [{"command": "joint.drive", "params": {"joint": n, "value": v, "quiet": True}} for n, v in zip(JOINT, pose)]


def frame(q, link):
    """Rotation and origin of a link, mm: firmware/components/arm_core/kinematics.cpp."""
    def rot(k, a):
        c, s = cos(radians(a)), sin(radians(a))
        return {"z": [[c, -s, 0], [s, c, 0], [0, 0, 1]], "y": [[c, 0, -s], [0, 1, 0], [s, 0, c]], "x": [[1, 0, 0], [0, c, -s], [0, s, c]]}[k]
    m, o = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, arm.B.L1]
    step = {"upper": arm.B.L2, "carrier": arm.B.L3}
    for name, k, a in zip(list(LINKS)[1:], arm.AXES, q):
        r = rot(k, a)
        m = [[sum(m[i][n] * r[n][j] for n in range(3)) for j in range(3)] for i in range(3)]
        if name == link:
            return m, o
        o = [o[i] + m[i][0] * step.get(name, 0) for i in range(3)]


def checks(out):
    bad = []
    root = run([{"command": "component.properties", "params": {"component": "root"}}], src=out)[0]
    bodies = {}
    for b in root["bodies"]:
        bodies.setdefault(b["name"], []).append(b)
    want = json.loads(VOLUMES.read_text()) if VOLUMES.exists() else {}
    if not want:
        print("no mech/build/volumes.json: the volumes are not compared")
    worst = 0.0
    for (link, key), (name, *_) in NAMES.items():
        b = bodies.pop(name, [])
        if len(b) != 1:
            bad.append(f"{name}: {len(b)} bodies")
            continue
        if v := want.get(f"{link}/{key}"):
            d = abs(b[0]["volume_mm3"] / v - 1)
            worst = max(worst, d)
            if d > 0.001:
                bad.append(f"{name}: {b[0]['volume_mm3']:.0f} mm3, OpenCascade says {v:.0f}")
    bad += [f"body without a part: {n}" for n in bodies]
    res = run([*drive(CHECK), {"command": "component.list", "params": {"compact": True}}], src=out)[-1]["components"]
    occ = {o["name"]: o for c in res for o in c["occurrences"]}
    for link in list(LINKS)[1:]:
        t = [list(q) for q in zip(*occ[f"{LINKS[link][0]}:1"]["transform"])]
        m, o = frame(CHECK, link)
        off = max(abs(t[i][j] - ([*m[i], o[i]][j])) for i in range(3) for j in range(4))
        if off > 1e-3:
            bad.append(f"{LINKS[link][0]}: {off:.3f} away from the kinematics of the firmware")
    print(f"mass {root['total']['mass_g']:.0f} g, volumes differ by up to {worst:.4%}")
    return bad


def main():
    out, pdf, img = HERE / "arm.sc", HERE / "drawings", HERE / "img"
    if (HERE / ".~arm.sc.lock").exists() and "--force" not in sys.argv:
        print("arm.sc is open in SolidCraft. Close it, or pass --force: unsaved changes there would collide with the new file")
        return 1
    quiet(arm.build(), save=out)
    comps = run([{"command": "component.list", "params": {"compact": True}}], src=out)[0]["components"]
    quiet(arm.joints(comps), src=out, save=out)
    bad = checks(out)
    print("\n".join(bad) or "model: ok")
    if bad or "--fast" in sys.argv:
        return bool(bad)
    import draw
    for q in (pdf, img, HERE.parent / "build"):
        q.mkdir(exist_ok=True)

    def shot(src, name, *args):
        subprocess.run([CLI, "snapshot", str(src), "--out", str(img / name), "--no-grid", "--no-axes", "--width", "1400", "--height", "1000", *args],
                       check=True, capture_output=True, timeout=120)

    with ThreadPoolExecutor(4) as pool, tempfile.TemporaryDirectory() as tmp:
        still, moved = Path(tmp) / "still.sc", Path(tmp) / "moved.sc"            # the drawings are written into the file meanwhile
        shutil.copy(out, still)
        run(drive(POSE), src=still, save=moved)
        jobs = [pool.submit(shot, moved, "arm.png", "--view", "iso"), pool.submit(shot, moved, "../../build/card.png", "--view", "iso", "--transparent"),
                pool.submit(shot, still, "section.png", "--view", "front", "--section", "y=0,flip"),
                pool.submit(run, [{"command": "motion.export_animation", "params": {"study": STUDY, "path": str(img / "pick.gif"), "samples": 43, "grid": False, "axes": False}}],
                            src=still)]
        for f in draw.main(out, pdf / "RA-00-arm.pdf")["findings"]:
            if f["kind"] not in ("empty_field", "overridden"):
                print(f"drawing: {f['kind']} {f['object']['kind']} {f['why'][:160]}")
        for j in jobs:
            j.result()
    out.with_name("arm.sc.bak").unlink(missing_ok=True)                        # left by the command line tool
    return 0


if __name__ == "__main__":
    sys.exit(main())
