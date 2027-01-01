"""MJCF of the arm, built from params.py. Links collide with the table and the things on it, not with each other:
clashes between links over the joint ranges are the job of mech/build.py."""
import sys
from math import atan2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import params as p  # noqa: E402

AXIS = ("0 0 1", "0 -1 0", "0 -1 0", "1 0 0", "0 -1 0", "1 0 0")
ROTOR = {"DS3235": 0.004, "MG996R": 0.003, "MG90S": 0.0002}      # kg*m2 at the horn, assumption

PROUD = 0.0007                                                   # m, the soft island stands this far out of the pad, mech/dims.py: TOUCH
CUBE = f'friction="{p.MU_PAD} 0.002 0.001" condim="4" contype="2" conaffinity="3" rgba=".2 .45 .7 1"'


def inertial(m, x, size=0.03):
    i = m * size ** 2 / 2
    return f'<inertial pos="{x} 0 0" mass="{m}" diaginertia="{i} {i} {i}"/>'


def joint(n):
    j = p.JOINTS[n]
    return (f'<joint name="q{n + 1}" axis="{AXIS[n]}" range="{j.lo - 0.05} {j.hi + 0.05}" limited="true" '
            f'armature="{ROTOR[j.servo]}" frictionloss="{0.02 * p.SERVOS[j.servo].stall}"/>')


def mjcf(payload=0.0, cube=None, wall=None, soft=0.0, post=None):
    """payload: kg fixed between the pads; cube: (x, y, kg) of a loose 20 mm cube on the table, turned to the base; wall: y of a rigid wall;
    soft: N/m, the cube is two halves with a spring between them; post: (x, y) of a rigid bar 10 mm thick."""
    arm = 'class="arm"'
    jaws = "".join(f"""
              <body name="jaw{n}" pos="{p.L4} {s * 0.0002} 0">
                <inertial pos="0 {s * 0.004} 0" mass="0.004" diaginertia="1e-6 1e-6 1e-6"/>
                <joint name="jaw{n}" type="slide" axis="0 {s} 0" range="0 {p.GRIP_MAX / 2 + 0.0005}" limited="true" armature="0.05" damping="2"/>
                <geom class="pad" type="box" size="0.012 0.004 0.0085" pos="0 {s * (PROUD + 0.004)} 0"/>
                <body name="island{n}">
                  <inertial pos="0 {s * 0.001} 0" mass="0.0001" diaginertia="1e-9 1e-9 1e-9"/>
                  <joint name="island{n}" type="slide" axis="0 {s} 0" range="0 {PROUD + 0.0005}" limited="true" armature="0.02" damping="6"/>
                  <geom name="island{n}" class="pad" type="box" size="0.00265 0.0015 0.00265" pos="0 {s * 0.0015} 0" rgba=".8 .3 .1 1"/>
                </body>
              </body>""" for n, s in (("L", 1), ("R", -1)))
    load = f'<body pos="{p.L4} 0 0"><geom type="sphere" size="0.012" mass="{payload}" contype="0" conaffinity="0" rgba=".2 .45 .7 1"/></body>' if payload else ""
    half = .005 if soft else .01
    other = (f'<body name="half"><inertial pos="0 -.005 0" mass="{cube[2] / 2}" diaginertia="1e-6 1e-6 1e-6"/><joint name="half" type="slide" axis="0 1 0" range="0 .008" limited="true" '
             f'stiffness="{soft}" damping="1" armature=".005"/><geom type="box" size=".01 .005 .01" pos="0 -.005 0" {CUBE}/></body>') if soft else ""
    thing = (f'<body name="cube" pos="{cube[0]} {cube[1]} 0.0101" euler="0 0 {atan2(cube[1], cube[0])}"><freejoint/><geom name="cube" type="box" size=".01 {half} .01" pos="0 {.01 - half} 0" '
             f'mass="{cube[2] / 2 if soft else cube[2]}" {CUBE}/>{other}</body>') if cube else ""
    block = f'<geom type="box" size=".12 .01 .1" pos=".25 {wall + 0.01} .1" contype="2" conaffinity="1" rgba=".6 .6 .6 .4"/>' if wall else ""
    if post:
        block += f'<geom type="box" size=".015 .005 .015" pos="{post[0]} {post[1]} .015" contype="2" conaffinity="1" rgba=".2 .45 .7 1"/>'
    ax, bx, cx = p.UPPER, p.FOREARM, p.CARRIER
    return f"""<mujoco model="roboarm">
  <compiler angle="radian"/>
  <option timestep="0.0005" integrator="implicitfast" cone="elliptic" impratio="10"/>
  <visual><global offwidth="960" offheight="600"/></visual>
  <default>
    <default class="arm"><geom contype="1" conaffinity="2" mass="0" rgba=".85 .45 .15 1"/></default>
    <default class="pad"><geom contype="1" conaffinity="2" mass="0" friction="{p.MU_PAD} 0.002 0.001" condim="4" priority="1" solref="0.004 1" solimp="0.99 0.995 0.0001" rgba=".1 .1 .1 1"/></default>
  </default>
  <asset><texture type="skybox" builtin="flat" rgb1="1 1 1" rgb2="1 1 1" width="8" height="48"/><texture name="g" type="2d" builtin="checker" rgb1=".75 .77 .8" rgb2=".65 .67 .7" width="200" height="200"/>
    <material name="g" texture="g" texrepeat="20 20"/></asset>
  <worldbody>
    <light pos="0 -1 2" dir="0 .4 -1" directional="true"/>
    <camera name="side" fovy="26" pos="0.55 -0.62 0.42" xyaxes=".75 .66 0 -.3 .34 .89"/>
    <geom type="plane" size="1 1 .1" material="g" contype="2" conaffinity="1"/>{block}{thing}
    <geom type="box" size=".05 .05 .0265" pos="0 0 .0265" contype="0" conaffinity="0" rgba=".25 .3 .35 1"/>
    <geom type="box" size=".045 .059 .015" pos="-.104 0 .015" contype="0" conaffinity="0" rgba=".2 .45 .7 1"/>
    <body name="turret" pos="0 0 {p.L1}">{inertial(p.M_TURRET, 0)}{joint(0)}
      <geom type="box" size=".031 .032 .012" pos="-.01 0 -.02" contype="0" conaffinity="0" rgba=".25 .3 .35 1"/>
      <body name="upper">{inertial(*ax)}{joint(1)}
        <geom {arm} type="box" size="{p.L2 / 2} .0315 .013" pos="{p.L2 / 2} 0 0"/>
        <body name="forearm" pos="{p.L2} 0 0">{inertial(*bx)}{joint(2)}
          <geom {arm} type="box" size=".038 .0315 .013" pos=".038 0 0" rgba=".9 .6 .3 1"/>
          <body name="carrier">{inertial(*cx)}{joint(3)}
            <geom {arm} type="box" size=".022 .026 .013" pos=".1 0 0"/>
            <body name="tool" pos="{p.L3} 0 0">{inertial(*p.TOOL, 0.02)}{joint(4)}
              <geom {arm} type="box" size=".024 .019 .019" pos=".03 0 0" rgba=".9 .6 .3 1"/>
              <body name="grip">{inertial(p.GRIP[0] - 0.008, p.GRIP[1], 0.02)}{joint(5)}
                <geom {arm} type="box" size=".016 .022 .008" pos=".075 0 .004"/>
                <geom {arm} type="box" size=".006 .011 .016" pos=".075 -.005 .021" rgba=".2 .2 .22 1"/>
                <site name="tcp" pos="{p.L4} 0 0"/>{load}{jaws}
              </body>
            </body>
          </body>
        </body>
      </body>
    </body>
  </worldbody>
  <equality><joint joint1="jawL" joint2="jawR" polycoef="0 1 0 0 0" solref="0.002 1"/></equality>
  <actuator>{"".join(f'<motor joint="q{i}"/>' for i in range(1, 7))}<motor joint="jawL"/></actuator>
</mujoco>"""
