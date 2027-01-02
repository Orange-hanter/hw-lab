"""MJCF of the robot, built from params.py."""
import random
import sys
from math import cos, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import params as p  # noqa: E402


def mjcf(mass_scale=1.0, friction=0.8, rough=0.0, tilt_deg=0.0, seed=0, drop=0.0, payload=None):
    """rough: height of random ground slabs, m; tilt_deg: uphill slope along x; drop: the robot starts on a platform of this height and walks off it;
    payload: (kg, its centre of mass in the frame of the body, m) on the module deck."""
    rnd = random.Random(seed)
    can = f'type="cylinder" size="{p.ACT_R} {p.ACT_L / 2}" zaxis="0 1 0"'
    legs, acts = [], []
    for name, (x, y) in zip(p.LEGS, p.LEG_XY):
        side = 1 if y > 0 else -1
        y_hip = side * (p.SPINE[1] + p.ACT_L) / 2
        legs.append(f"""
      <geom {can} pos="{x} {y_hip} 0" mass="{p.M_ACT * mass_scale}"/>
      <body name="{name}_thigh" pos="{x} {y} 0">
        <joint name="{name}_hip" class="hip"/>
        <geom {can} pos="0 {y_hip + side * p.ACT_L - y} 0" mass="{p.M_ACT}"/>
        <geom type="capsule" size="0.009" fromto="0 0 0 0 0 {-p.L1}" mass="{p.M_THIGH_LINK}"/>
        <body name="{name}_shank" pos="0 0 {-p.L1}">
          <joint name="{name}_knee" class="knee"/>
          <geom type="capsule" size="0.007" fromto="0 0 0 0 0 {-p.L2}" mass="{p.M_SHANK - p.M_CAP}"/>
          <body name="{name}_cap" pos="0 0 {-p.L2}">
            <joint name="{name}_cap" class="cap" axis="{sin(p.FOOT_TILT)} 0 {cos(p.FOOT_TILT)}"/>
            <geom name="{name}_foot" class="foot" mass="{p.M_CAP}"/>
          </body>
        </body>
      </body>""")
        acts += [f'<motor name="{name}_{j}" joint="{name}_{j}"/>' for j in ("hip", "knee")]
    slabs = "".join(
        f'<geom class="ground" type="box" size="0.05 0.05 {rough}" pos="{0.35 + 0.1 * i} {-0.45 + 0.1 * k} '
        f'{-rough + rnd.uniform(0, rough):.4f}" rgba=".6 .55 .5 1"/>'
        for i in range(30) for k in range(10)) if rough else ""
    if drop:
        slabs += f'<geom class="ground" type="box" size="1.0 2 {drop / 2}" pos="-0.45 0 {drop / 2}" rgba=".6 .55 .5 1"/>'
    sl, sw, sh = p.SPINE
    sizes = ((sl / 2, sw / 2, sh / 2), (0.053, 0.013, 0.017), (0.045, 0.01, 0.03), (0.03, 0.005, 0.033), (0.02, 0.008, 0.012), (0.09, 0.052, 0.005))
    colors = (".25 .3 .35", ".2 .45 .7", ".1 .4 .25", ".1 .4 .25", ".8 .1 .1", ".9 .45 .15")
    parts = "".join(f'\n      <geom type="box" size="{a} {b} {c}" pos="{x} {y} {z}" mass="{m * mass_scale}" rgba="{rgb} 1"/>'
                    for (m, (x, y, z)), (a, b, c), rgb in zip(p.BODY_PARTS, sizes, colors, strict=True))
    load = ""
    if payload:
        kg, (x, y, h) = payload
        load = f'\n      <geom type="box" size="0.05 0.04 {h - p.DECK_TOP}" pos="{x} {y} {h}" mass="{kg}" rgba=".3 .6 .4 1"/>'
    return f"""<mujoco model="robodog">
  <compiler angle="radian"/>
  <option timestep="0.0005" integrator="implicitfast" cone="elliptic"/>
  <visual><global offwidth="960" offheight="600"/></visual>
  <default>
    <joint type="hinge" axis="0 1 0" armature="{p.ROTOR_J * p.RATIO ** 2}" frictionloss="0.04" damping="0.005"/>
    <geom friction="{friction} 0.01 0.001" contype="1" conaffinity="2" rgba=".85 .45 .15 1"/>
    <default class="hip"><joint range="{p.HIP_RANGE[0]} {p.HIP_RANGE[1]}" limited="true"/></default>
    <default class="knee"><joint range="{p.KNEE_RANGE[0]} {p.KNEE_RANGE[1]}" limited="true"/></default>
    <default class="cap"><joint type="slide" range="0 {p.FOOT_TRAVEL}" limited="true" stiffness="{p.FOOT_K}" springref="{-p.FOOT_PRELOAD / p.FOOT_K}"
      armature="0" damping="1.5" frictionloss="0.3" solreflimit="0.003 1"/></default>
    <default class="ground"><geom contype="2" conaffinity="1"/></default>
    <default class="foot"><geom type="sphere" size="{p.FOOT_R}" solref="0.01 1" condim="4" rgba=".1 .1 .1 1"/></default>
  </default>
  <asset>
    <texture name="g" type="2d" builtin="checker" rgb1=".75 .77 .8" rgb2=".65 .67 .7" width="200" height="200"/>
    <material name="g" texture="g" texrepeat="100 100"/>
  </asset>
  <worldbody>
    <light pos="0 -1 3" dir="0 .3 -1" directional="true"/>
    <body name="ground" euler="0 {-tilt_deg * 3.14159265 / 180} 0">
      <geom class="ground" type="plane" size="10 10 .1" material="g"/>{slabs}
    </body>
    <body name="base" pos="0 0 {p.STAND_H + 0.002 + drop}">
      <freejoint/>
      <camera name="side" pos="0.2 -0.85 0.22" xyaxes="1 .2 0 -.04 .2 1" mode="trackcom"/>{parts}{load}
      <site name="imu"/>{"".join(legs)}
    </body>
  </worldbody>
  <actuator>{"".join(acts)}</actuator>
</mujoco>"""
