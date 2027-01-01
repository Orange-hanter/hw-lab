# /// script
# requires-python = ">=3.11"
# dependencies = ["mujoco>=3.2", "pillow", "numpy"]
# ///
"""Pictures of the CAD for the docs: MUJOCO_GL=egl uv run mech/render.py (after mech/build.py)."""
import sys
from math import cos, radians, sin
from pathlib import Path

import mujoco
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"
sys.path.insert(0, str(HERE.parent))
import params as p  # noqa: E402

BOUGHT = {"servo": ".2 .21 .24 1", "608": ".72 .74 .77 1", "6804": ".72 .74 .77 1", "6809": ".72 .74 .77 1", "horn": ".85 .86 .88 1",
          "pad": ".1 .1 .1 1", "touch": ".12 .42 .23 1", "magnet": ".72 .74 .77 1", "tray": ".25 .28 .32 1", "base": ".25 .28 .32 1"}


def rot(axis, a):
    c, s = cos(a), sin(a)
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]],
                     "p": [[c, 0, -s], [0, 1, 0], [s, 0, c]]}[axis])


def frames(q):
    """Same chain as firmware/components/arm_core/kinematics.cpp: link -> (rotation, origin in m)."""
    q = [radians(v) for v in q]
    out, r, o = {"base": (np.eye(3), np.zeros(3))}, np.eye(3), np.array([0, 0, p.L1])
    for name, axis, a, step in (("turret", "z", q[0], 0), ("upper", "p", q[1], p.L2), ("forearm", "p", q[2], 0), ("carrier", "x", q[3], p.L3),
                                ("tool", "p", q[4], 0), ("grip", "x", q[5], 0)):
        r = r @ rot(axis, a)
        out[name] = (r, o)
        o = o + r @ np.array([step, 0, 0])
    return out


def picture(name, size, q, links=None, **cam):
    files = sorted(f for f in OUT.glob("*.stl") if links is None or f.stem.split("-")[0] in links)
    if not files:
        sys.exit("no STL files, run mech/build.py first")
    f, mesh, geom = frames(q), "", ""
    for s in files:
        link, part = s.stem.split("-", 1)
        r, o = f[link]
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, r.flatten())
        color = next((v for k, v in BOUGHT.items() if part.startswith(k)), ".88 .42 .13 1")
        mesh += f'<mesh name="{s.stem}" file="{s}" scale=".001 .001 .001"/>'
        geom += f'<body pos="{o[0]} {o[1]} {o[2]}" quat="{quat[0]} {quat[1]} {quat[2]} {quat[3]}"><geom type="mesh" mesh="{s.stem}" rgba="{color}"/></body>'
    m = mujoco.MjModel.from_xml_string(f"""<mujoco><visual>
      <global offwidth="{size[0]}" offheight="{size[1]}"/><headlight ambient=".35 .35 .35" diffuse=".5 .5 .5"/></visual>
      <asset>{mesh}<texture type="skybox" builtin="flat" rgb1="1 1 1" rgb2="1 1 1" width="8" height="48"/></asset>
      <worldbody><light pos="1 -1 2" dir="-.4 .4 -1" directional="true"/>{geom}</worldbody></mujoco>""")
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    c = mujoco.MjvCamera()
    c.distance, c.azimuth, c.elevation = cam["distance"], cam["azimuth"], cam["elevation"]
    c.lookat[:] = cam["lookat"]
    with mujoco.Renderer(m, size[1], size[0]) as r:
        r.update_scene(d, c)
        Image.fromarray(r.render()).save(OUT / name)


POSE = (20, 55, -70, 0, -40, 0)
picture("arm.png", (1200, 900), POSE, distance=0.5, azimuth=125, elevation=-18, lookat=(0.035, 0.02, 0.08))
picture("arm-side.png", (1400, 700), (0,) * 6, distance=0.45, azimuth=90, elevation=0, lookat=(0.1, 0, 0.08))
picture("arm-top.png", (1400, 700), (0,) * 6, distance=0.45, azimuth=90, elevation=-89, lookat=(0.1, 0, 0.08))
picture("grip.png", (1000, 800), (0,) * 6, ("tool", "grip"), distance=0.17, azimuth=140, elevation=-25, lookat=(0.29, 0, 0.09))
picture("grip-low.png", (1000, 800), (0,) * 6, ("tool", "grip"), distance=0.17, azimuth=140, elevation=35, lookat=(0.29, 0, 0.09))
