# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["build123d>=0.9", "shapely>=2"]
# ///
"""Robodog mechanics from params.py: actuator, leg, spine -> mech/build/*.step, *.stl and assembly.step.

    uv run mech/build.py            build, check fits, export
    uv run mech/build.py --check    checks only

Dimensions are in dims.py, shared with the SolidCraft model in cad/ that the drawings come from. This is a second,
independent model of the same parts: it checks what has to fit, fails the build if it does not, and writes the
files for the printer. Threads, inserts and small fillets are only in cad/.
"""
import sys
from math import acos, asin, atan2, cos, degrees, hypot, pi, radians, sin, tan
from pathlib import Path

from build123d import (Align, Axis, Box, CenterOf, Compound, Cylinder, Face, Plane, Polyline, Pos, Rot, Sphere, Wire,
                       export_step, export_stl, extrude, fillet)
from shapely import affinity
from shapely.geometry import Point, Polygon

from dims import *  # noqa: F403
from dims import p

HERE = Path(__file__).resolve().parent
LOW = (Align.CENTER, Align.CENTER, Align.MIN)


# ------------------------------------------------------------------ gears
def inv(a):
    return tan(a) - a


def tooth_profile(z, internal=False, thin=BACKLASH):
    """Closed involute outline as a list of points. For a ring gear: the outline of the hole."""
    pa = radians(p.PRESSURE_DEG)
    r, rb = M * z / 2, M * z / 2 * cos(pa)
    ra, rf = (r + 1.2 * M, r - M) if internal else (r + M, r - 1.2 * M)
    # the hole of a ring gear is an external tooth shape that is wider, a normal one is narrower
    half = pi / (2 * z) + (thin if internal else -thin) / (2 * r)
    pts = []
    n = 6
    r0 = max(rf, rb)
    for i in range(z):
        c = 2 * pi * i / z
        flank = []
        for k in range(n + 1):
            rr = r0 + (ra - r0) * k / n
            flank.append((rr, half + inv(pa) - inv(acos(min(1.0, rb / rr)))))
        left = [(rf, flank[0][1])] if rf < rb else []
        left += flank
        pts += [(rr, c - a) for rr, a in left] + [(rr, c + a) for rr, a in reversed(left)]
    return [(rr * cos(a), rr * sin(a)) for rr, a in pts]


def prism(pts, h):
    return extrude(Face(Wire(Polyline(*pts, close=True).edges())), h)


def polar(n, r, phase=0.0):
    return [(r * cos(2 * pi * i / n + phase), r * sin(2 * pi * i / n + phase)) for i in range(n)]


def cyl(d, h, x=0.0, y=0.0, z=0.0):
    return Pos(x, y, z) * Cylinder(d / 2, h, align=LOW)


def holes(pts, d, h, z=0.0):
    return [cyl(d, h, x, y, z) for x, y in pts]


def deg_polar(n, r, a):
    return polar(n, r, radians(a))


def flat(*pts):
    """Outline in the XY plane, facing up whatever way round the points go."""
    if sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1])) < 0:
        pts = pts[::-1]
    return Face(Wire(Polyline(*pts, close=True).edges()))


def hexagon(af, h, x, y, z=0.0):
    return Pos(x, y, z) * prism(polar(6, af / 3 ** 0.5), h)


BOLTS = polar(N_BOLTS, BOLT_R, pi / 4)


# ------------------------------------------------------------------ actuator parts (in place)
def cover(side=0):
    """Floor against the spine or the previous output; houses the joint board, holds the inserts of the long screws.
    The knee actuators (side = 1 left, -1 right) have two lugs that stop the hip at the ends of its stroke."""
    c = cyl(OD, Z_CAN) + holes(BOLTS, BOSS, Z_CAN)
    c -= cyl(OD - 5, Z_CAN, z=FLOOR) - holes(BOLTS, BOSS, Z_CAN)
    posts = deg_polar(4, FLOOR_R, PCB_A)
    c += holes(posts, 6, PCB_Z - FLOOR, FLOOR)
    c -= holes(posts, 1.7, 4, PCB_Z - 4)                        # M2 into plastic
    c -= holes(BOLTS, INS_D, INS_H, Z_CAN - INS_H)
    c -= holes(polar(3, OUT_R), 4.4, FLOOR)                     # hip output -> knee actuator
    c -= holes(deg_polar(4, FLOOR_R, FLOOR_A), 3.4, FLOOR)      # spine -> hip actuator
    c -= holes(polar(8, FLOOR_R), 12, FLOOR)                    # lighter, cable ties
    c -= Pos(OD / 2, 0, FLOOR) * Box(20, 16, 17, align=LOW)             # wires
    c += Pos((34 + TAB_R) / 2, 0, 0) * Box(TAB_R - 34, TAB_W, FLOOR, align=LOW)
    c -= [Pos(39.5, y, 0) * Box(3.2, 1.8, FLOOR, align=LOW) for y in (-5.2, 5.2)]
    c -= Pos(39.5, 0, 0) * Box(3.2, 11, 1.2, align=LOW)
    return c + [extrude(flat(*q), Z_CAN) for q in hip_lugs(side)] if side else c


def can():
    """Holds the motor by its base, open on the sides: the bell turns in free air. The magnet on the shaft
    looks at the encoder through the centre hole."""
    h = Z_RING - Z_CAN
    c = cyl(MOTOR_D - 4, 3, z=Z_CAN)
    for i in range(N_BOLTS):
        c += Rot(0, 0, 45 + 90 * i) * Pos(BOLT_R / 2 + 4, 0, Z_CAN) * Box(BOLT_R - 8, 14, 3, align=LOW)
    c += cyl(OD, 2.5, z=Z_RING - 2.5) - cyl(MOTOR_D + 8, 2.5, z=Z_RING - 2.5)
    c += [cyl(BOSS, h, x, y, Z_CAN) for x, y in BOLTS]
    c -= cyl(MOTOR_D + 2, h, z=Z_MOTOR)
    c -= cyl(12, 3, z=Z_CAN)
    r0, r1 = MOTOR_HOLES[0] / 2, MOTOR_HOLES[1] / 2
    for i in range(4):
        slot = cyl(3.4, 3, r0, 0, Z_CAN) + cyl(3.4, 3, r1, 0, Z_CAN)
        slot += Pos((r0 + r1) / 2, 0, Z_CAN) * Box(r1 - r0, 3.4, 3, align=LOW)
        c -= Rot(0, 0, 45 + 90 * i) * slot
    c -= Pos(19, 0, Z_CAN) * Box(12, 12, 3, align=LOW)          # phase wires to the board
    side = Plane(origin=(0, SADDLE_W / 2, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
    x, z = on_saddle(-2.6)
    c += extrude(side * flat(*SADDLE), SADDLE_W)                # bends the knee cable outwards
    c -= Pos(x, 0, z) * Rot(0, degrees(SADDLE_TILT), 0) * Box(1.8, SADDLE_W + 2, 3.2)     # cable tie
    return c - [cyl(3.4, h, x, y, Z_CAN) for x, y in BOLTS]


def ring(finger=False):
    """Ring gear and output bearing seat in one part. The hip actuator has the finger that stops the hip."""
    h = Z_TOP - Z_RING
    c = cyl(OD, h, z=Z_RING) + holes(BOLTS, BOSS, h, Z_RING)
    if finger:
        c += Pos(-(FIN_R[1] + 34) / 2, 0, Z_RING) * Box(FIN_R[1] - 34, FIN_W, h, align=LOW)
        c += Pos(-sum(FIN_R) / 2, 0, Z_TOP) * Box(FIN_R[1] - FIN_R[0], FIN_W, FIN_H, align=LOW)
    c -= Pos(0, 0, Z_RING) * prism(tooth_profile(p.Z_RING, internal=True), Z_CARRIER - Z_RING)
    c -= cyl(BRG[1] - 5, h, z=Z_RING)
    c -= cyl(BRG[1] + 2 * FIT, h, z=Z_BRG)
    c -= holes(BOLTS, HEAD_D, HEAD_H, Z_TOP - HEAD_H)           # the next actuator turns 0.5 mm above
    return c - holes(BOLTS, 3.4, h, Z_RING)


def hip_pad():
    """TPU bumper on the finger: the skins bend into the gaps, then the stop is solid. In place on the hip actuator."""
    r0, r1 = FIN_R
    x, z0, z1 = -(r0 + r1) / 2, Z_TOP + 1.6, Z_TOP + FIN_H
    c = Pos(x, 0, z0) * Box(r1 - r0 + 2.4, 2 * HIP_PAD, z1 + 1 - z0, align=LOW)
    c -= Pos(x, 0, z0) * Box(r1 - r0 + 0.1, FIN_W + 0.1, z1 - z0, align=LOW)
    y = FIN_W / 2 + PAD_BASE + PAD_GAP / 2
    return c - [Pos(x, s * y, z0) * Box(r1 - r0, PAD_GAP, z1 - z0, align=LOW) for s in (-1, 1)]


def cross(w, tip, h, z):
    c = Pos(0, 0, z) * Box(2 * tip - w, w, h, align=LOW) + Pos(0, 0, z) * Box(w, 2 * tip - w, h, align=LOW)
    return c + holes(polar(4, tip - w / 2), w, h, z)


def hub():
    """Aluminium disc screwed to the bell. The heads are below the teeth: a 12-tooth sun has no room for them."""
    c = cyl(HUB_D, HUB_T, z=Z_HUB) - cross(KEY_W + 0.1, KEY_L / 2 + 0.05, HUB_T, Z_HUB) - cyl(SHAFT_D + 0.1, HUB_T, z=Z_HUB)
    screws = polar(4, ROTOR_HOLES / 2, pi / 4)
    return c - holes(screws, 3.2, HUB_T, Z_HUB) - holes(screws, 6, 1.7, Z_HUB + HUB_T - 1.7)


def sun():
    h = Z_GEAR + p.FACE_MM - Z_SUN
    c = Pos(0, 0, Z_SUN) * prism(tooth_profile(p.Z_SUN), h) + cross(KEY_W, KEY_L / 2, KEY_H, Z_SUN - KEY_H)
    return c - cyl(SHAFT_D + 0.1, h + KEY_H, z=Z_SUN - KEY_H)


def planet(i=0):
    g = prism(tooth_profile(p.Z_PLANET), p.FACE_MM)
    g -= cyl(PLANET_BRG[1] + 2 * FIT * 0.5, PLANET_BRG[2])
    g -= cyl(PLANET_BRG[1] + 2 * FIT * 0.5, PLANET_BRG[2], z=p.FACE_MM - PLANET_BRG[2])
    g -= cyl(6.5, p.FACE_MM)
    g -= holes(polar(5, 8.6), 4.6, p.FACE_MM)
    a = 2 * pi * i / p.N_PLANETS + pi / 3
    return Pos(CD * cos(a), CD * sin(a), Z_GEAR) * Rot(0, 0, planet_phase(a)) * g


PLANET0 = Pos(CD * cos(pi / 3), CD * sin(pi / 3), 0)


def planet_phase(a):
    """Rotation (deg) that puts a planet gap on the sun tooth facing it; the sun has a tooth at angle 0."""
    return degrees(a + pi + pi / p.Z_PLANET + p.Z_SUN / p.Z_PLANET * a)


def carrier():
    """Output: runs in the 6809, carries the planet dowels, 3 x M4 inserts for the crank or the next cover."""
    top, pins = p.ACT_L * 1000, polar(3, CD, pi / 3)
    c = cyl(BRG[0] - 2 * FIT * 0.5, top - Z_CARRIER, z=Z_CARRIER) + cyl(BRG[0] + 4, 1, z=Z_CARRIER)
    c += holes(pins, 5.0, 0.2, Z_CARRIER - 0.2)                 # washers against the bushings
    c -= holes(pins, PIN_D, Z_GEAR + PIN_L - Z_CARRIER + 0.2, Z_CARRIER - 0.2)
    c -= holes(polar(3, OUT_R), 5.6, 7.0, top - 7.0)
    return c - cyl(12.5, 20, z=Z_CARRIER - 1)                   # clears the sun


# ------------------------------------------------------------------ leg, thigh frame: hip axis = Z, knee at -Y
def rod_hole(angle):
    """Lever direction in the thigh plane at which the rod is pulled; 90 deg to the thigh at mid stroke."""
    return CRANK * cos(angle), CRANK * sin(angle)



def thigh():
    """Bolted to the front of the knee actuator; a 0.2 mm land on the flange clamps its bearing."""
    L = p.L1 * 1000
    c = cyl(OD, THIGH_T + 0.5, z=-0.5) + holes(BOLTS, BOSS, THIGH_T + 0.5, -0.5)
    c += extrude(flat((-19, -24), (19, -24), (13, -L), (-13, -L)), THIGH_T)
    c -= extrude(flat((-10.5, -47), (10.5, -47), (8.6, 20 - L), (-8.6, 20 - L)), THIGH_T)
    c += cyl(26, KNEE_T, 0, -L, THIGH_T - KNEE_T)               # both knee bearings sit in the thigh
    c += cyl(BRG[1] - 0.4, 0.2, z=-0.7)
    c -= cyl(BRG[1] - 5, THIGH_T + 1, z=-1)
    c -= holes(BOLTS, 3.4, THIGH_T + 1, -1) + holes(BOLTS, HEAD_D, 4, THIGH_T - 4)
    for z in (THIGH_T - KNEE_T, THIGH_T - KNEE_BRG[2]):
        c -= cyl(KNEE_BRG[1] + FIT, KNEE_BRG[2], 0, -L, z)
    c += [Pos(0, 0, 1) * extrude(flat(*q), THIGH_T - 1) for q in knee_ears()]            # stops of the knee
    return c - cyl(11, KNEE_T, 0, -L, THIGH_T - KNEE_T)


def crank():
    """On the output of the knee actuator, inside and above the thigh plate."""
    x, y = rod_hole(0.0)
    top = THIGH_T + 1
    c = cyl(38, top + 5) + cyl(12, 5, x, y, top) + Pos(0, 0, top) * extrude(flat((8, -11), (x, -6), (x, 6), (8, 11)), 5)
    c += cyl(6, 0.5, x, y, top + 5)
    c -= holes(polar(3, OUT_R), 4.4, 20) + holes(polar(3, OUT_R), 8.5, 10, top - 3)
    c += Pos(-(LUG_R + HUB_R - 1.5) / 2, 0, 0) * Box(LUG_R - HUB_R + 1.5, LUG_W, LUG_H, align=LOW)
    return c - cyl(17, 20) - cyl(4.1, 20, x, y) - hexagon(7.2, 2.4, x, y, top)


def knee_pad():
    """TPU bumper on the lug of the crank."""
    h, ro = LUG_H - 0.3, LUG_R + 1.1
    c = cyl(2 * ro, h, z=0.3) - cyl(2 * HUB_R + 0.3, h, z=0.3)
    a, b = asin(KNEE_PAD / ro), asin(KNEE_PAD / (HUB_R + 0.15))
    c &= Pos(0, 0, 0.3) * extrude(flat((-40 * cos(a), 40 * sin(a)), (-ro * cos(a), ro * sin(a)), (-(HUB_R + 0.15) * cos(b), KNEE_PAD), (-10, KNEE_PAD),
                                       (-10, -KNEE_PAD), (-(HUB_R + 0.15) * cos(b), -KNEE_PAD), (-ro * cos(a), -ro * sin(a)), (-40 * cos(a), -40 * sin(a))), h)
    c -= Pos(-(LUG_R + HUB_R - 2) / 2, 0, 0.3) * Box(LUG_R - HUB_R + 2.1, LUG_W + 0.1, h, align=LOW)
    y = LUG_W / 2 + PAD_BASE + KNEE_GAP / 2
    return c - [Pos(-21.7, s * y, 0.3) * Box(3.8, KNEE_GAP, h, align=LOW) for s in (-1, 1)]


def shank():
    """Left leg; the right one is its mirror image. Knee axis at the origin, foot at -Y when the leg is straight.

    The lever trails behind the leg and stands at 90 deg to the thigh when the knee is at mid stroke. The lower end is a
    flat blade that stands vertically when the robot stands: the cap of the foot slides on it."""
    a = -KNEE_MID                                               # crank and lever turn together with the knee
    x, y = rod_hole(a)
    ax, ay = ANKLE
    lean, L = degrees(atan2(ax, -ay)), hypot(ax, ay)            # beam to the ankle
    beam = cyl(16, 5, 0, -L) + extrude(flat((-9.5, 0), (9.5, 0), (7, -L), (-7, -L)), 5)
    rib = Plane(origin=(-2.5, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))        # rib against sideways bending
    beam += extrude(rib * flat((-14, 0), (-28, 12), (26 - L, 12), (2 - L, 6), (2 - L, 0)), 5)
    beam = Rot(0, 0, lean) * beam
    beam -= FOOT * Pos(0, ROOT - 30, -1) * Box(60, 60, 30, align=LOW)
    c = cyl(22, 5) + cyl(16, 5, x, y) + beam
    c += Rot(0, 0, degrees(a)) * extrude(flat((0, -8), (CRANK, -6.5), (CRANK, 6.5), (0, 8)), 5)
    c += FOOT * Pos(0, (ROOT + 2) / 2, 0) * Box(BLADE_W, ROOT + 2, BLADE_T, align=LOW)
    c += cyl(8, 1, z=-1) + cyl(6, 0.5, x, y, 5)                 # lands against the inner rings
    c -= cyl(KNEE_BRG[0] + 0.1, 7, z=-1) + cyl(4.1, 6, x, y) + hexagon(7.2, 2.4, x, y)
    w, h = KEEPER_SLOT
    c -= FOOT * (box(w, KEEPER_V - 0.05, KEEPER_V + TRAVEL + 0.3, 0, h) + cyl(w, h, 0, KEEPER_V - 0.05) + cyl(w, h, 0, KEEPER_V + TRAVEL + 0.3))
    return c - FOOT * cyl(3.2, 4, 0, CLAMP_SCREW_V, BLADE_T - 4)            # M2 insert


def rod():
    """5 mm aluminium; eyes at the origin (crank) and at -Y (shank lever)."""
    L = p.L1 * 1000
    c = cyl(19, ROD_T) + cyl(19, ROD_T, 0, -L) + Pos(0, -L / 2, 0) * Box(10, L, ROD_T, align=LOW)
    c -= Pos(0, -L / 2, 0) * Box(4, L - 44, ROD_T, align=LOW) + cyl(4, ROD_T, 0, -22) + cyl(4, ROD_T, 0, 22 - L)
    return c - cyl(ROD_BRG[1], ROD_T) - cyl(ROD_BRG[1], ROD_T, 0, -L)


def bay():
    """Battery bay between the hip actuators, open to the spine. Closes the flat plate to a box: without it
    a diagonal pair of legs twists the plate by degrees (docs/calculations.md)."""
    l, h, d, w = BAY
    c = Box(l, h, d, align=LOW) - Pos(0, 0, 0) * Box(l - 2 * w, h - 2 * w, d - w, align=LOW)
    for x, y in BAY_HOLES:
        c += cyl(9, 8, x, y) & Box(l, h, d, align=LOW)
        c -= cyl(4.0, 7, x, y)                                  # M3 inserts
    c -= Pos(l / 2, 0, 14) * Box(6, 24, 12, align=LOW)          # battery lead
    return c - [Pos(x, y, d - w) * Box(16, 5, w, align=LOW) for x in (-60, -20, 20, 60) for y in (-22, 0, 22)]


# ------------------------------------------------------------------ foot, frame of dims.py: V = Y, sensor side +Z, no load
FOOT = Pos(0, -p.L2 * 1000, 0) * Rot(0, 0, degrees(TILT))        # foot frame -> shank


def bullet(r, top):
    """Half ball with a cylinder up to V = top."""
    return Pos(0, 0, BALL_Z) * (Sphere(r) - Pos(0, 2 * r, 0) * Box(4 * r, 4 * r, 4 * r) + Rot(-90, 0, 0) * Cylinder(r, top, align=LOW))


def ring_v(r, v0, v1):
    return Pos(0, v0, BALL_Z) * Rot(-90, 0, 0) * Cylinder(r, v1 - v0, align=LOW)


def box(w, v0, v1, z0, z1):
    return Pos(0, (v0 + v1) / 2, z0) * Box(w, v1 - v0, z1 - z0, align=LOW)


def sole():
    """TPU 95A, pulled over the cap; the bead holds it."""
    return bullet(p.FOOT_R * 1000, SOLE_TOP) - bullet(CAP_R, 30) - ring_v(BEAD_R, *BEAD_V)


def cap():
    """Slides on the blade of the shank, carries the shutter. Same part for both sides of the robot."""
    c = bullet(CAP_R, CAP_TOP) + ring_v(BEAD_R, *BEAD_V) + ring_v(COLLAR_R, SOLE_TOP + 0.2, CAP_TOP)
    c -= box(BLADE_W + 2 * GUIDE, -TRAVEL, 30, -GUIDE, BLADE_T + GUIDE)
    c -= ring_v(SPRING_HOLE / 2, SPRING_V, 0)
    w, h, w1, h1 = ROOM
    c -= box(w, PCB_V0 - ADJUST - TRAVEL - 0.3, 30, 0, h) + box(w1, SENSOR_V - SENSOR[1] / 2 - ADJUST - TRAVEL - 0.3, 30, 0, h1)
    v0, v1 = SHUTTER_V - SHUTTER_L / 2, SHUTTER_V + SHUTTER_L / 2
    edge = [(v, LIGHT_Z + SHUTTER_SLOPE * (v - SHUTTER_V)) for v in (v0, v1)]
    side = Plane(origin=(-SHUTTER_T / 2, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
    c += extrude(side * flat(*edge, (v1, h1 + 0.5), (v0, h1 + 0.5)), SHUTTER_T)
    c -= cyl(1.7, 9, 0, KEEPER_V, -9)                           # M2 into plastic, head under the sole
    return c - cyl(4.2, 10, 0, KEEPER_V, KEEPER_Z - 10)


def clamp():
    """Presses the board and its wires on the blade, closes the room of the sensor."""
    top = BLADE_T + FOOT_PCB[2]
    c = box(ROOM[0] - 0.8, *CLAMP_V, top, ROOM[1] - 0.3) + box(ROOM[2] - 0.6, *CLAMP_V, top, ROOM[3] - 0.4)
    c -= [Pos(x, 14, top) * Box(0.9, 8, 0.7, align=LOW) for x in CLAMP_WIRES]                      # 30 AWG
    return c - cyl(2.3, 9, 0, CLAMP_SCREW_V, top) - cyl(4.2, 9, 0, CLAMP_SCREW_V, ROOM[3] - 2.4)


def foot_bought():
    """Board, sensor, spring, screws: envelopes."""
    w, l, h = FOOT_PCB
    pcb = box(w, PCB_V0, PCB_V0 + l, BLADE_T, BLADE_T + h) - box(PCB_SLOT[0], PCB_SLOT[1], 30, 0, 9)
    a, b, hs, gap, deep = SENSOR
    eye = box(a + 0.4, SENSOR_V - b / 2, SENSOR_V + b / 2, BLADE_T + h, BLADE_T + h + hs) - box(gap, 0, 9, BLADE_T + h + hs - deep, 20)
    spring = ring_v(SPRING[1] / 2, SPRING_V, 0) - ring_v(SPRING[1] / 2 - SPRING[0], SPRING_V, 0)
    keeper = cyl(2, 6, 0, KEEPER_V, KEEPER_Z) + cyl(3.8, 2, 0, KEEPER_V, KEEPER_Z - 2)
    screw = cyl(2, 6, 0, CLAMP_SCREW_V, ROOM[3] - 2.4 - 6) + cyl(3.8, 2, 0, CLAMP_SCREW_V, ROOM[3] - 2.4)
    return {"board": pcb, "sensor": eye, "spring": spring, "keeper": keeper, "clamp screw": screw}


def foot_check(leg):
    """The cap over its whole travel, with the board at both ends of its adjustment."""
    bad, got = [], foot_bought()
    blade = leg["shank"] & (FOOT * Pos(0, 8, 0) * Box(60, 60, 60))
    for s in (0.0, TRAVEL / 2, TRAVEL):
        up = FOOT * Pos(0, s, 0)
        moving = {"cap": up * leg["cap"], "sole": up * leg["sole"], "keeper": up * got["keeper"]}
        for adj in (-ADJUST, 0.0, ADJUST):
            fixed = {"shank": blade, "clamp": FOOT * leg["clamp"], "board": FOOT * Pos(0, adj, 0) * got["board"],
                     "sensor": FOOT * Pos(0, adj, 0) * got["sensor"]}
            for m in clash({**fixed, **moving}):
                if m.startswith("cap and keeper"):              # the thread
                    continue
                bad.append(f"foot pressed {s:.1f}, board at {adj:+.1f}: {m}")
    for s, want in ((-0.3, True), (0.0, False), (TRAVEL - 0.02, False), (TRAVEL + 0.1, True)):           # keeper below, shoulder above
        up = FOOT * Pos(0, s, 0)
        r = (up * Compound(children=[leg["cap"], got["keeper"]])) & blade
        if (sum(x.volume for x in r.solids()) > 0.05 if r else False) != want:
            bad.append(f"foot pressed {s:.2f}: the stop {'does not hold' if want else 'holds too early'}")
    return bad


def brain_plate():
    """Carries the ESP32-S3, the IMU and the CAN transceiver on the bare side of the spine."""
    c = cyl(8, 8.4, -36) + cyl(8, 8.4, 36)
    c += Pos(0, 0, 6) * (Box(88, 42, 2.4, align=LOW) + Box(78, 52, 2.4, align=LOW)) + holes([(x, y) for x in (-39, 39) for y in (-21, 21)], 10, 2.4, 6)
    return c - cyl(3.4, 9, -36) - cyl(3.4, 9, 36)


def spine():
    """One flat plate, 3 mm aluminium. Hip axes at +-HIP_X."""
    l, t, h = (v * 1000 for v in p.SPINE)
    c = Box(l, h, t)
    for sx in (-1, 1):
        hx = sx * p.HIP_X * 1000
        c -= [Pos(hx + x, y, 0) * Cylinder(1.25, t) for x, y in polar(8, FLOOR_R, radians(FLOOR_A))]       # M3, both sides
        c -= Pos(hx, 0, 0) * Cylinder(23, t)
        c -= [Pos(sx * 60, y, 0) * Box(34, 20, t) for y in (-19, 19)]
    c -= [Pos(x, y, 0) * Cylinder(1.7, t) for x, y in BAY_HOLES]
    c -= [Pos(0, y, 0) * Box(60, 18, t) for y in (-18, 18)]
    c -= [Pos(x, z, 0) * Cylinder(1.7, t) for x, z in HEAD_HOLES]                        # M3, head
    c -= [Pos(BRAIN_X + x, 0, 0) * Cylinder(1.25, t) for x in (-36, 36)]                 # M3, brain carrier
    c -= [Pos(*on_power(x, y), 0) * Cylinder(1.25, t) for x, y in POWER_HOLES]           # M3, power board
    return c


# ------------------------------------------------------------------ module deck, world frame
def block(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=LOW)


def deck():
    """Carries modules above the spine. Hangs on the three upper screws of the bay, rests on the spine and on the bay. Printed upside down."""
    l, w, t = DECK
    y0 = p.SPINE[1] * 500
    c = Pos(0, 0, DECK_Z) * Box(l, w, t, align=LOW) + block(EAR[0], EAR[1], w / 2 - 1, EAR[2], DECK_Z, DECK_TOP)
    c += [block(SIDE[0], SIDE[1], *sorted((s * (w / 2 - 1), s * SIDE[2])), DECK_Z, DECK_TOP) for s in (-1, 1)]
    c += [block(SIDE[0], SIDE[1], *sorted((s * (HOOK[0] + HOOK[1] + HOOK_SLOT), s * SIDE[2])), SIDE[3], DECK_Z) for s in (-1, 1)]
    c += block(-l / 2, l / 2, y0, y0 + FLANGE[0], FLANGE[1], DECK_Z)
    for x in RIBS:
        y1 = EAR[2] - 2 if EAR[0] < x < EAR[1] else w / 2 - 4
        side = Plane.YZ.offset(x - RIB_T / 2) * flat((y0, DECK_Z + 1), (y0, FLANGE[1]), (y0 + FLANGE[0] + 2, FLANGE[1]), (y1, DECK_Z - 3), (y1, DECK_Z + 1))
        c += extrude(side, RIB_T)
    c += block(-BAY_REST[2], BAY_REST[2], *BAY_REST[:2], BAY[1] / 2, DECK_Z)
    c += block(-RIDGE[3], RIDGE[3], -y0 - RIDGE[0] - RIDGE[1], -y0 - RIDGE[0], RIDGE[2], DECK_Z)
    locks = [(BAG_LOCK[0], s * BAG_LOCK[1]) for s in (-1, 1)]
    inserts = GRID + [(x, s * (RAIL[2] + RAIL[3]) / 2) for x in RAIL_SCREWS for s in (-1, 1)]
    c += holes(inserts, GRID_BOSS[0], GRID_BOSS[1], DECK_TOP - GRID_BOSS[1])
    c += holes(locks, 7.0, GRID_BOSS[1], DECK_TOP - GRID_BOSS[1])
    c -= holes(inserts + locks, 4.0, 10, DECK_TOP - 8)
    c -= [block(a - HOOK_SLOT, b + HOOK_SLOT, *sorted((s * (HOOK[0] - 0.1), s * (HOOK[0] + HOOK[1] + HOOK_SLOT))), 0, DECK_TOP) for a, b in HOOKS for s in (-1, 1)]
    c -= holes(RELIEF, 13, t, DECK_Z)
    c -= block(*OPENING, 0, DECK_TOP)
    c -= cyl(ESTOP[2], t, *ESTOP[:2], DECK_Z)
    c -= Pos(ROCKER[0], ROCKER[1], DECK_Z) * Box(*ROCKER[2:], t, align=LOW)
    return c - [Pos(x, y0, BAY_HOLES[1][1]) * Rot(-90, 0, 0) * cyl(3.4, FLANGE[0]) for x in (-86, 0, 86)]


def rail(side=1):
    """Guide of the tray with two lips and the stop at the back. Three M3 x 10."""
    x0, x1, y0, y1 = RAIL
    top = LIP_Z + LIP[2]
    c = block(x0, x1, y0, y1, DECK_TOP, top)
    for x in LIPS:
        c += block(x - LIP[0] / 2, x + LIP[0] / 2, y0 - LIP[1], y0, LIP_Z, top)
    c += block(x0, TRAY[0] - 0.3, y0 - LIP[1], y0, DECK_TOP, top)
    for x in RAIL_SCREWS:
        c -= cyl(3.4, 20, x, (y0 + y1) / 2, DECK_TOP)
    return c if side > 0 else c.mirror(Plane.XZ)


def tray(shift=0.0):
    """Carrier of a module: the same grid, comes off with one thumb screw."""
    x0, x1, w, t, r = TRAY
    c = block(x0, x1, -w, w, TRAY_Z, TRAY_Z + t)
    for s in (-1, 1):
        c += block(x0, x1, *sorted((s * w, s * (w - RUNNER))), DECK_TOP, TRAY_Z)
    c += cyl(9, r, *TRAY_LOCK, DECK_TOP)
    c -= [block(x - TRAY_SHIFT - LIP[0] / 2 - 0.75, x - TRAY_SHIFT + LIP[0] / 2 + 0.75, *sorted((s * w, s * (w - LIP[1] - 0.6))), 0, 99) for x in LIPS for s in (-1, 1)]
    c -= holes([q for q in GRID if q != TRAY_LOCK], 3.4, t, TRAY_Z) + [cyl(3.4, 9, *TRAY_LOCK, DECK_TOP)]
    c -= [cyl(13, t, x, y, TRAY_Z) for x, y in RELIEF] + [block(*TRAY_WINDOW, 0, 99)] + [block(*q, TRAY_Z + t - MARK[1], 99) for q in mark()]
    return Pos(shift, 0, 0) * c


def neck():
    """Head: clip on the upper edge of the spine, plate for the lidar, wall for the mask. Printed upside down."""
    x0, x1 = HEAD_X
    half, z, t = HEAD_PLATE
    y0 = p.SPINE[1] * 500 + CHEEK[0]
    c = block(x0, x1 + FACE[1], -half, half, z, HEAD_TOP)
    c += [block(x0, x1 + FACE[1], *sorted((s * y0, s * (y0 + CHEEK[1]))), SPINE_TOP + 0.1, z) + block(x0, x1 - 4, *sorted((s * y0, s * (y0 + CHEEK[1]))), CHEEK[2], SPINE_TOP + 0.2) for s in (-1, 1)]
    c += block(x0, x1, -y0 - 0.5, y0 + 0.5, SPINE_TOP, SPINE_TOP + 3)                                       # sits on the edge
    c += block(x1, x1 + FACE[1], -FACE[2], FACE[2], FACE[3], z + 1)
    for x in HEAD_BRACES:
        for s in (-1, 1):
            c += extrude(Plane.YZ.offset(x - BRACE_T / 2) * flat((s * y0, z + 1), (s * y0, SPINE_TOP + 3), (s * (half - 3), z - 2), (s * (half - 3), z + 1)), BRACE_T)
    c -= [Pos(x, 0, h) * Rot(90, 0, 0) * Cylinder(1.7, 30) for x, h in HEAD_HOLES]
    c -= holes([(LIDAR_X + x, y) for x, y in (*LD19, *C1)], LIDAR_HOLE, t, z) + [cyl(WIRE_HOLE[1], t, WIRE_HOLE[0], s * 12, z) for s in (-1, 1)]
    c -= [cyl(16, t, 143, s * 14, z) for s in (-1, 1)]                                                       # lighter, wires of the camera
    w, a, b = FACE_WINDOW
    c -= block(x1 - 3, x1 + 9, -w, w, a, b)
    c -= [Pos(x1 - 1, y, h) * Rot(0, 90, 0) * cyl(1.7, 9) for y, h in MASK_SCREWS]
    c -= block(*CHEEK_GAP, -30, 30, 0, SPINE_TOP)
    return c - block(118, 146, -30, 30, SPINE_TOP + 5, z - 5)                                                # window for the wires


def mask():
    """Front plate for a camera or a range sensor: the part to print again for another sensor."""
    w, z0, z1, t = MASK
    x = FACE[0] + FACE[1]
    c = block(x, x + t, -w, w, z0, z1)
    e, a, b = MASK_EYE
    c -= block(x, x + t, -e, e, a, b)
    c -= [Pos(x - 1, y, h) * Rot(0, 90, 0) * cyl(2.4, 9) for y, h in MASK_SCREWS]
    y0, y1, d, rows = MASK_SLOTS
    return c - [block(x, x + t, *sorted((s * y0, s * y1)), h - d / 2, h + d / 2) for h in rows for s in (-1, 1)]


def lidar(body):
    """Envelope of a lidar on the head."""
    a, d, h, top, _ = body
    c = Pos(LIDAR_X, 0, HEAD_TOP) * Box(a, a, h, align=LOW) + cyl(d, top, LIDAR_X, 0, HEAD_TOP)
    return c + (Pos(LIDAR_X - 8.53, 0, HEAD_TOP) * Box(7.2, 54, 2, align=LOW) if body is LD19_BODY else [])


def bag(side=1, room=False):
    """Cheek pouch: hooks into the deck, opens upwards. Printed with the mouth down. room: the space inside."""
    x0, x1, y0, y1, z0, z1, w = BAG
    s, r = BAG_SLOPE, BAG_ROUND

    def shell(g, top):
        outer = extrude(flat((x0 + g, y0 + g), (x1 - g, y0 + g), (x1 - g, y1 - g), (x0 + g, y1 - g)), z1 - z0 + 20)
        outer = Pos(0, 0, z0 + g) * fillet([e for e in outer.edges().filter_by(Axis.Z) if e.center().Y > (y0 + y1) / 2], r - g)
        keep = Plane.YZ.offset(x0) * flat((y0 - 1, z0 - 1), (y1 - s - g * 0.414, z0 - 1), (y1 - s - g * 0.414, z0 + g), (y1 - g, z0 + s + g * 0.414), (y1 + 1, z0 + s + g * 0.414), (y1 + 1, top), (y0 - 1, top))
        return outer & extrude(keep, x1 - x0)
    c = shell(0, z1)
    inside = shell(w, z1 + 1)
    if room:
        return inside & block(x0, x1, y0, y1, z0, z1)
    c -= inside
    c += block(HOOKS[0][0] - 2, HOOKS[1][1] + 2, y0, y0 + BAG_BACK[0], BAG_BACK[1], z1)
    c += [cyl(6, 9, x, y, z1 - 9) + block(*sorted((x, x0 + 0.2 if x < 45 else x1 - 0.2)), y - 1.5, y + 1.5, z1 - 9, z1) for x, y in LIP_POSTS]
    c &= shell(0, z1)
    c -= [cyl(1.7, 8, x, y, z1 - 8) for x, y in LIP_POSTS]
    c += block(HOOKS[0][0], HOOKS[1][1], HOOK[0], y0 + 1, z1 - BRIDGE, z1)
    c += [block(a, b, HOOK[0], HOOK[0] + HOOK[1], HOOK[2], z1 - BRIDGE + 0.1) for a, b in HOOKS]
    c -= cyl(3.4, 9, *BAG_LOCK, z1 - 5)
    c -= [block(x - STRAP[3] / 2, x + STRAP[3] / 2, y0 - 1, y0 + 4, z - STRAP[2] / 2, z + STRAP[2] / 2) for x in STRAP[:2] for z in STRAP[4]]
    return c if side > 0 else c.mirror(Plane.XZ)


def lips(side=1):
    """Elastic mouth of the pouch: two rows of flaps that close behind the hand. TPU."""
    x0, x1, y0, y1, _, z1, _ = BAG
    c = extrude(Plane.XY.offset(z1) * flat((x0, y0), (x1, y0), (x1, y1), (x0, y1)), LIP_T)
    c = fillet([e for e in c.edges().filter_by(Axis.Z) if e.center().Y > 80], BAG_ROUND)
    m, mid, a, b, w = LIP_CUT
    c -= block(x0 + m, x1 - m, mid - w / 2, mid + w / 2, 0, 99)
    c -= [block(x - w / 2, x + w / 2, a, b, 0, 99) for x in cuts()]
    c -= holes(LIP_POSTS, 2.3, 9, z1 - 1)
    return c if side > 0 else c.mirror(Plane.XZ)


def kit_check(leg):
    """Head and pouches against the robot, the swept legs and the way in and out."""
    plate, y = Rot(90, 0, 0), p.SPINE[1] * 500
    fixed = {"spine": plate * leg["spine"], "bay": plate * Pos(0, 0, y) * leg["bay"], "plate": plate * Pos(BRAIN_X, 0, -y) * Rot(180, 0, 0) * leg["plate"], "power board": power_board(),
             "deck": leg["deck"], "rail": rail(1), "rail right": rail(-1), "tray": leg["tray"], "STOP button": cyl(28, 9, *ESTOP[:2], DECK_TOP + 11) + cyl(16, 35, *ESTOP[:2], DECK_Z - 24)}
    kit = {"neck": leg["neck"], "mask": leg["mask"], "pouch": bag(1), "pouch right": bag(-1), "mouth": lips(1), "mouth right": lips(-1)}
    bad = [m for m in clash({**fixed, **kit}) if any(k in m for k in kit)]
    if abs((got := bag(room=True).volume / 1e6) - POUCH_L) > 0.01:
        bad.append(f"a pouch holds {got:.3f} l, dims.py says {POUCH_L}")
    a, both = p.ACT_L * 1000, {**kit, "lidar LD19": lidar(LD19_BODY), "lidar C1": lidar(C1_BODY)}
    for sx in (-1, 1):                                          # actuators with everything that turns on them, both sides
        for s in (-1, 1):
            hip = Pos(sx * p.HIP_X * 1000, s * y, 0) * Rot(-90 * s, 0, 0)
            for what, v in (("hip actuator", hip * (cyl(OD + 0.6, a) + holes(polar(4, BOLT_R, pi / 4), BOSS, a) + Rot(0, 0, -90 * s) * Pos(21, 0, SADDLE[0][1]) * Box(42, SADDLE_W, 20, align=LOW) + Rot(0, 0, -90 * s) * Pos(TAB_R / 2, 0, 0) * Box(TAB_R, TAB_W, FLOOR, align=LOW))), ("knee actuator", hip * cyl(2 * KNEE_SWEEP, a, z=a)), ("thigh", hip * cyl(290, 30, z=2 * a - 6))):
                for k, q in both.items():
                    if (got := v & q) and sum(i.volume for i in got.solids()) > 0.5:
                        bad.append(f"{k} is in the way of the {what}")
    for k, v in (("lidar LD19", lidar(LD19_BODY)), ("lidar C1", lidar(C1_BODY))):
        if (got := v & (leg["neck"] + tray(TRAY_SHIFT))) and sum(i.volume for i in got.solids()) > 0.5:
            bad.append(f"{k} touches the neck or the tray on its way out")
    if (got := (leg["neck"] + leg["mask"]) & tray(TRAY_SHIFT)) and sum(i.volume for i in got.solids()) > 0.5:
        bad.append("the tray cannot come out past the head")
    for h in (5, 20, 40, 60, 90):                               # the pouch goes in from above
        for k in ("deck", "rail", "spine", "STOP button"):
            if (got := (Pos(0, 0, h) * bag(1)) & fixed[k]) and sum(i.volume for i in got.solids()) > 0.5:
                bad.append(f"pouch {h} mm above its place meets the {k}")
    return bad


def power_board():
    """Outline of the board with the plug of a module in it, world frame."""
    (x1, z1), y = POWER_AT, p.SPINE[1] * 500 + POWER_Y
    c = block(x1 - POWER_PCB[0], x1, y, y + POWER_PCB[2], z1 - POWER_PCB[1], z1)
    x = x1 - PLUG[0]
    return c + block(x - PLUG[1] / 2, x + PLUG[1] / 2, y + POWER_PCB[2] - 0.1, y + POWER_PCB[2] + PLUG[2], z1 - 12, DECK_TOP)


def deck_check(leg):
    """Nothing touches, the tray goes in and is held, the deck carries its load."""
    plate = Rot(90, 0, 0)
    y = p.SPINE[1] * 500
    fixed = {"spine": plate * leg["spine"], "bay": plate * Pos(0, 0, y) * leg["bay"], "plate": plate * Pos(BRAIN_X, 0, -y) * Rot(180, 0, 0) * leg["plate"],
             "power board": power_board(), "battery": Pos(*(1000 * v for v in p.BATTERY_AT)) * Box(BATTERY[0], BATTERY[2], BATTERY[1]), "deck": leg["deck"], "rail": rail(1), "rail right": rail(-1), "tray": leg["tray"]}
    bad = clash(fixed)
    rails = Compound(children=[rail(1), rail(-1)])
    for i in range(5):
        v = (rails & tray(TRAY_SHIFT * i / 4))
        if v and sum(s.volume for s in v.solids()) > 1:
            bad.append(f"tray meets the rails {TRAY_SHIFT * i / 4:.0f} mm from its place")
    lift = lambda dx: sum(s.volume for s in (rails & (Pos(0, 0, 2) * tray(dx))).solids())  # noqa: E731
    if lift(TRAY_SHIFT) > 1 or lift(0) < 50:
        bad.append("the tray has to lift out when it is ahead and has to be held when it is in place")
    return bad


def gusset():
    """Holds the plate of the test bench, two pieces; the rest of the bench is not printed."""
    c = Pos(0, -22, 0) * Box(30, 44, 6, align=LOW) + Pos(0, -4, 0) * Box(30, 8, 42, align=LOW)
    c += extrude(Plane(origin=(-3.5, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * flat((-8, 6), (-42, 6), (-8, 40)), 7)
    c -= [Pos(0, 0, z) * Rot(90, 0, 0) * Cylinder(2.8, 7, align=LOW) for z in GUSSET_Z]                  # M4 inserts
    return c - holes([(-9, -28), (9, -28)], 4.5, 6)


# ------------------------------------------------------------------ checks and export
def mesh_check():
    """2D: gears must not overlap in any phase, and the play must stay small."""
    bad = []
    s, pl, rg = (Polygon(tooth_profile(z, i)) for z, i in ((p.Z_SUN, False), (p.Z_PLANET, False), (p.Z_RING, True)))
    if (p.Z_SUN + p.Z_RING) % p.N_PLANETS:
        bad.append("planets cannot be spaced evenly")
    if 2 * CD * sin(pi / p.N_PLANETS) < M * (p.Z_PLANET + 2) + 0.5:
        bad.append("neighbouring planets touch")
    for step in range(24):
        psi = radians(step * 1.3)                               # carrier angle
        th_s = psi * p.RATIO                                    # sun
        for i in range(p.N_PLANETS):
            a = 2 * pi * i / p.N_PLANETS + pi / 3
            rot = degrees(psi - (th_s - psi) * p.Z_SUN / p.Z_PLANET) + planet_phase(a)
            g = affinity.translate(affinity.rotate(pl, rot, origin=(0, 0)), CD * cos(a + psi), CD * sin(a + psi))
            o_s = g.intersection(affinity.rotate(s, degrees(th_s), origin=(0, 0))).area
            o_r = g.difference(rg).area
            if o_s > 0.02 or o_r > 0.02:
                bad.append(f"planet {i} step {step}: overlap sun {o_s:.3f}, ring {o_r:.3f} mm2")
    return bad


def teeth_check(act):
    """3D: every gear must have all of its teeth over the whole mesh width, whatever was cut into it."""
    bad = []
    for name, z, internal, at in (("sun", p.Z_SUN, False, Pos()), ("planet0", p.Z_PLANET, False, PLANET0), ("ring", p.Z_RING, True, Pos())):
        r, poly_ = M * z / 2, Polygon(tooth_profile(z, internal))
        edge = Point(0, 0).buffer(r + 1.2 * M if internal else r - 1.2 * M, 256)
        want = edge.difference(poly_).area if internal else poly_.difference(edge).area
        for k in range(4):
            z0 = Z_GEAR + p.FACE_MM * (k + 0.5) / 4
            tool = cyl(2 * r + 2.4 * M, 0.1, z=z0) if internal else cyl(2 * r + 9, 0.1, z=z0) - cyl(2 * r - 2.4 * M, 0.1, z=z0)
            r_ = act[name] & (at * tool)
            got = sum(s.volume for s in r_.solids()) / 0.1 if r_ else 0.0
            if abs(got - want) > 0.02 * want:
                bad.append(f"{name}: teeth at z = {z0:.1f} have {got:.1f} mm2 of {want:.1f}")
    return bad


def clash(parts):
    out = []
    names = list(parts)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            r = parts[a] & parts[b]
            v = sum(s.volume for s in r.solids()) if r else 0.0
            if v > 1.0:
                out.append(f"{a} and {b} overlap by {v:.1f} mm3")
    return out


FOOT_PARTS = ("sole", "cap", "clamp")


def leg_at(leg, knee, side=1):
    """Thigh frame, left leg (side = 1): the joint angles turn about +Z. The right leg is the mirror image."""
    a = degrees(knee - KNEE_MID)
    x, y = rod_hole(knee - KNEE_MID)
    zs, L1 = THIGH_T + 1, p.L1 * 1000
    sh = Pos(0, -L1, zs) * Rot(0, 0, degrees(knee))
    parts = {"thigh": leg["thigh"], "crank": Rot(0, 0, a) * leg["crank"], "knee_pad": Rot(0, 0, a) * leg["knee_pad"], "shank": sh * leg["shank"],
             **{k: sh * FOOT * leg[k] for k in FOOT_PARTS}, "rod": Pos(x, y, ROD_Z) * leg["rod"],
             "knee screw": cyl(9, 4, 0, -L1, zs + 5)}
    return parts if side > 0 else {k: v.mirror(Plane.YZ) for k, v in parts.items()}


def ball(knee, side):
    """Middle of the foot, thigh frame."""
    a = knee * side
    return Pos(side * p.L2 * 1000 * sin(knee), -p.L1 * 1000 - p.L2 * 1000 * cos(a), THIGH_T + 1 + BALL_Z)


def leg_check(leg):
    bad = []
    for k in range(7):
        knee = p.KNEE_RANGE[0] + (p.KNEE_RANGE[1] - p.KNEE_RANGE[0]) * k / 6
        parts = leg_at(leg, knee)
        foot = {k: parts.pop(k) for k in FOOT_PARTS}
        bad += [f"knee {knee:.2f}: {m}" for m in clash(parts)]
        bad += [f"knee {knee:.2f}: foot, {m}" for m in clash({"sole": foot["sole"], "cap": foot["cap"], "thigh": parts["thigh"],
                                                              "crank": parts["crank"], "rod": parts["rod"]})]
    return bad + foot_check(leg)


def stop_check(act, leg):
    """The bumpers must touch at the soft limit + STOP_GAP and nowhere before. 0.3 deg to both sides of it."""
    bad = []
    e = radians(0.3)

    def volume(a, b):
        r = a & b
        return sum(s.volume for s in r.solids()) if r else 0.0

    def ends(rng):
        for q, s in ((rng[0], -1), (rng[1], 1)):
            yield from ((q, False), (q + s * (STOP_GAP - e), False), (q + s * (STOP_GAP + e), True))
        yield (rng[0] + rng[1]) / 2, False

    for q, want in ends(p.HIP_RANGE):
        for side, name in ((1, "cover_left"), (-1, "cover_right")):
            c = Rot(0, 0, degrees(q) * side) * Pos(0, 0, p.ACT_L * 1000) * act[name]
            if volume(c, act["ring_hip"]) > 0.01:
                bad.append(f"hip {degrees(q):.1f}: {name} hits the finger itself")
            if (volume(c, act["hip_pad"]) > 0.01) != want:
                bad.append(f"hip {degrees(q):.1f}: {name} {'misses' if want else 'touches'} the bumper")
    for q, want in ends(p.KNEE_RANGE):
        a = degrees(q - KNEE_MID)
        if volume(Rot(0, 0, a) * leg["crank"], leg["thigh"]) > 0.01:
            bad.append(f"knee {degrees(q):.1f}: the crank hits the thigh itself")
        if (volume(Rot(0, 0, a) * leg["knee_pad"], leg["thigh"]) > 0.01) != want:
            bad.append(f"knee {degrees(q):.1f}: the bumper {'misses' if want else 'touches'} the ear of the thigh")
    return bad


def main():
    bad = mesh_check()
    act = {"cover": cover(), "can": can(), "ring": ring(), "hub": hub(), "sun": sun(), "carrier": carrier(),
           **{f"planet{i}": planet(i) for i in range(3)}}
    motor = cyl(MOTOR_D, MOTOR_H, z=Z_MOTOR)
    bearing = cyl(BRG[1], BRG[2], z=Z_BRG) - cyl(BRG[0], BRG[2], z=Z_BRG)
    bad += clash({**act, "motor": motor, "bearing": bearing})
    bad += teeth_check(act)
    stops = {"cover_left": cover(1), "cover_right": cover(-1), "ring_hip": ring(True), "hip_pad": hip_pad()}
    bad += clash({"ring_hip": stops["ring_hip"], "hip_pad": stops["hip_pad"], "can": act["can"], "bearing": bearing})
    if abs(Z_BRG + BRG[2] - Z_TOP + 0.2) > 0.05:
        bad.append(f"bearing ends at {Z_BRG + BRG[2]:.2f}, housing at {Z_TOP:.2f}: the 0.2 mm land of the thigh does not clamp it")
    want_y = (p.SPINE[1] / 2 + 2 * p.ACT_L) * 1000 + THIGH_T + 1 + 2.5
    if abs(want_y - p.HIP_Y * 1000) > 1:
        bad.append(f"leg plane is at {want_y:.1f} mm, params.HIP_Y says {p.HIP_Y * 1000:.1f}")

    L1 = p.L1 * 1000
    leg = {"thigh": thigh(), "crank": crank(), "shank": shank(), "sole": sole(), "cap": cap(), "clamp": clamp(), "rod": rod(), "spine": spine(),
           "bay": bay(), "plate": brain_plate(), "knee_pad": knee_pad(), "bench_gusset": gusset()}
    leg |= {"deck": deck(), "rail": rail(), "tray": tray(), "neck": neck(), "mask": mask(), "bag": bag(), "lips": lips()}
    bad += deck_check(leg)
    bad += kit_check(leg)
    bad += leg_check(leg)
    bad += stop_check(stops, leg)
    printed = {**{k: v for k, v in act.items() if k not in ("planet1", "planet2")}, **stops, **leg}
    rho = {"lips": 1.21e-3, "sole": 1.21e-3, "hip_pad": 1.21e-3, "knee_pad": 1.21e-3, "spine": 2.78e-3, "rod": 2.78e-3, "hub": 2.78e-3}
    print("| part | per robot | mass, g (solid) | size, mm |\n|---|---|---|---|")
    count = {"planet0": 24, "thigh": 4, "crank": 4, "shank": 4, "sole": 4, "cap": 4, "clamp": 4, "rod": 4, "spine": 1, "bay": 1, "plate": 1,
             "cover": 4, "cover_left": 2, "cover_right": 2, "ring": 4, "ring_hip": 4, "hip_pad": 4, "knee_pad": 4, "deck": 1, "rail": 2, "tray": 1, "neck": 1, "mask": 1, "bag": 2, "lips": 2, "bench_gusset": 0}
    total = 0.0
    for k, v in printed.items():
        if not v.is_valid:
            bad.append(f"{k}: invalid solid")
        if len(v.solids()) != 1:
            bad.append(f"{k}: {len(v.solids())} separate bodies")
        b, g = v.bounding_box().size, v.volume * rho.get(k, 1.27e-3)
        total += g * count.get(k, 8)
        print(f"| {k.rstrip('0')} | {count.get(k, 8)} | {g:.0f} | {b.X:.0f} x {b.Y:.0f} x {b.Z:.0f} |")
    one = sum(v.volume * rho.get(k, 1.27e-3) for k, v in act.items()) + stops["ring_hip"].volume * 1.27e-3 - act["ring"].volume * 1.27e-3
    leg_g = [leg[k].volume * 1.27e-3 for k in ("thigh", "crank", "shank", "sole", "cap", "clamp")]
    # bought parts on the thigh: 2 x 624, 2 x 625, screws 18 g; in the actuator: 6809 40 g, bushings and dowels 5 g, 4 x M3x60 13 g, small screws and inserts 8 g, board 12 g
    for what, got, lim in (("actuator", one + 40 + 5 + 13 + 8 + 12 + p.MOTOR_M * 1000, p.M_ACT * 1000),
                           ("thigh with crank and rod", leg_g[0] + leg_g[1] + leg["rod"].volume * 2.78e-3 + 18, p.M_THIGH_LINK * 1000),
                           ("shank", sum(leg_g[2:]) + 2.0, p.M_SHANK * 1000),                                     # board, spring, screws 2 g
                           ("cap with its sole", leg_g[3] + leg_g[4] + 0.5, p.M_CAP * 1000),
                           ("spine with bay and screws", leg["spine"].volume * 2.78e-3 + leg["bay"].volume * 1.27e-3 + 20, p.M_FRAME * 1000),
                           ("neck and mask with screws, inserts and wires", (leg["neck"].volume + leg["mask"].volume) * 1.27e-3 + 12, p.HEAD[0] * 1000),
                           ("pouch with its mouth and screws", leg["bag"].volume * 1.27e-3 + leg["lips"].volume * 1.21e-3 + 3, p.POUCH[0] * 1000),
                           ("deck with rails, tray, 18 inserts, screws", (leg["deck"].volume + 2 * leg["rail"].volume + leg["tray"].volume) * 1.27e-3 + 16, p.M_DECK * 1000)):
        print(f"mass of {what}: {got:.0f} g, params.py has {lim:.0f} g")
        if got > lim * 1.03:
            bad.append(f"{what} is heavier than in params.py")
    world = Rot(90, 0, 0)
    for what, got, at in (("spine with bay", [(world * leg["spine"], 2.78), (world * Pos(0, 0, p.SPINE[1] * 500) * leg["bay"], 1.27)], p.FRAME_AT),
                          ("deck with rails and tray", [(v, 1.27) for v in (leg["deck"], rail(1), rail(-1), leg["tray"])], p.DECK_AT),
                          ("neck and mask", [(leg["neck"], 1.27), (leg["mask"], 1.27)], p.HEAD[1]), ("pouch", [(leg["bag"], 1.27), (leg["lips"], 1.21)], p.POUCH[1])):
        m = sum(v.volume * r for v, r in got)
        c = [sum(v.volume * r * tuple(v.center(CenterOf.MASS))[k] for v, r in got) / m for k in range(3)]
        print(f"centre of mass of {what}: " + "; ".join(f"{v:.1f}" for v in c) + " mm, params.py has " + "; ".join(f"{1000 * v:.1f}" for v in at))
        if max(abs(v - 1000 * w) for v, w in zip(c, at)) > 2:
            bad.append(f"the centre of mass of the {what} is not where params.py has it")
    print(f"\nmade parts of one actuator {one:.0f} g, all made parts of the robot {total:.0f} g")

    if bad:
        print("\n".join("FAIL " + b for b in bad))
        return 1
    if "--check" in sys.argv:
        return 0
    out = HERE / "build"
    out.mkdir(exist_ok=True)
    for k, v in printed.items():
        k = k.rstrip("0")
        export_step(v, str(out / f"{k}.step"))
        export_stl(v, str(out / f"{k}.stl"), tolerance=0.02, angular_tolerance=0.2)
    export_stl(leg["shank"].mirror(Plane.YZ), str(out / "shank_right.stl"), tolerance=0.02, angular_tolerance=0.2)
    # whole robot, standing: X forward, Y left, Z up; one STL per colour for render.py
    knee = -2 * acos((p.STAND_H - p.FOOT_R) / (p.L1 + p.L2))
    hip = -knee / 2
    shells = {"hip": Compound(children=[act["cover"], act["can"], stops["ring_hip"]]),
              **{s: Compound(children=[stops[k], act["can"], act["ring"]]) for s, k in ((1, "cover_left"), (-1, "cover_right"))}}
    core = Compound(children=[v for k, v in act.items() if k not in ("cover", "can", "ring")])
    plate = Rot(90, 0, 0)
    groups = {"metal": [plate * leg["spine"]], "bay": [plate * Pos(0, 0, p.SPINE[1] * 500) * leg["bay"]], "deck": [leg["deck"], rail(1), rail(-1), leg["tray"]],
              "shell": [], "gear": [], "motor": [], "link": [], "foot": []}
    a = p.ACT_L * 1000
    for x, y in p.LEG_XY:
        side = 1 if y > 0 else -1
        base = Pos(x * 1000, side * p.SPINE[1] * 500, 0) * Rot(-90 * side, 0, 0) * Rot(0, 0, 180 if side > 0 else 0)
        turn = base * Rot(0, 0, degrees(hip) * side)
        wires_up = Rot(0, 0, degrees(ACT_TURN))
        groups["foot"].append(base * wires_up * stops["hip_pad"])
        for key, at in (("hip", base * wires_up), (side, turn * Pos(0, 0, a) * wires_up)):
            groups["shell"].append(at * shells[key])
            groups["gear"].append(at * core)
            groups["motor"].append(at * motor)
            groups["metal"].append(at * bearing)
        parts = {k: turn * Pos(0, 0, 2 * a) * v for k, v in leg_at(leg, knee, side).items()}
        groups["foot"] += [parts["sole"], parts["knee_pad"]]
        got = (turn * Pos(0, 0, 2 * a) * ball(knee, side)).position
        if abs(got.X - x * 1000) > 1 or abs(got.Z + (p.STAND_H - p.FOOT_R) * 1000) > 1 or abs(got.Y - y * 1000) > 1:
            print(f"FAIL foot of the assembly is at {got}, not under the hip")
            return 1
        groups["metal"] += [parts["rod"], parts["knee screw"]]
        groups["link"] += [parts["thigh"], parts["crank"], parts["shank"]]
        groups["shell"] += [parts["cap"], parts["clamp"]]
    for k, v in groups.items():
        export_stl(Compound(children=v), str(out / f"asm-{k}.stl"), tolerance=0.1, angular_tolerance=0.4)
    export_step(Compound(children=[Compound(children=v, label=k) for k, v in groups.items()]), str(out / "assembly.step"))
    exploded = {"cover": -30, "can": -10, "motor": 25, "hub": 38, "sun": 52, "ring": 95, "planet0": 65, "planet1": 65,
                "planet2": 65, "carrier": 135}
    for k, dz in exploded.items():
        export_stl(Pos(0, 0, dz) * {**act, "motor": motor}[k], str(out / f"exp-{k}.stl"), tolerance=0.05, angular_tolerance=0.3)
    export_stl(Pos(0, 0, 118) * bearing, str(out / "exp-bearing.stl"), tolerance=0.05, angular_tolerance=0.3)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
