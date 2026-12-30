# /// script
# requires-python = ">=3.11"
# dependencies = ["mujoco>=3.2", "pillow"]
# ///
"""Pictures of the CAD for the docs: MUJOCO_GL=egl uv run mech/render.py (after mech/build.py)."""
import sys
from pathlib import Path

import mujoco
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "build"
COLOR = {"metal": ".72 .74 .77 1", "bay": ".16 .34 .55 1", "shell": ".17 .19 .22 1", "gear": ".9 .75 .3 1",
         "motor": ".45 .47 .5 1", "link": ".88 .42 .13 1", "foot": ".08 .08 .08 1", "bearing": ".72 .74 .77 1",
         "sun": ".85 .3 .25 1", "carrier": ".88 .42 .13 1", "ring": ".3 .5 .65 1", "cover": ".25 .28 .32 1",
         "can": ".25 .28 .32 1", "hub": ".72 .74 .77 1"}


def picture(prefix, name, size, **cam):
    files = sorted(OUT.glob(f"{prefix}-*.stl"))
    if not files:
        sys.exit("no STL files, run mech/build.py first")
    mesh = "".join(f'<mesh name="{f.stem}" file="{f}" scale=".001 .001 .001"/>' for f in files)
    geom = "".join(f'<geom type="mesh" mesh="{f.stem}" rgba="{COLOR.get(f.stem.split("-")[1], COLOR["gear"])}"/>'
                   for f in files)
    m = mujoco.MjModel.from_xml_string(f"""<mujoco><compiler inertiafromgeom="false"/><visual>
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


picture("asm", "robot.png", (1200, 800), distance=0.75, azimuth=130, elevation=-20, lookat=(0, 0, -0.06))
picture("asm", "robot-side.png", (1200, 800), distance=0.75, azimuth=90, elevation=0, lookat=(0, 0, -0.06))
picture("exp", "actuator.png", (700, 1200), distance=0.42, azimuth=130, elevation=-15, lookat=(0, 0, 0.088))
