# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["build123d>=0.9", "shapely>=2"]
# ///
"""Robodog mechanics from params.py: actuator, leg, spine -> mech/build/*.step, *.stl and assembly.step.

    uv run mech/build.py            build, check fits, export
    uv run mech/build.py --check    checks only

Actuator axis = Z, z = 0 at the plate it is bolted to, output face at z = ACT_L. Units: mm.
Printed parts have the clearances built in (FIT, BACKLASH). Dimensions marked "motor" are the
generic 5010 and must be measured on the delivered motor (docs/open-questions.md).
"""
import sys
from math import acos, cos, degrees, pi, radians, sin, tan
from pathlib import Path

from build123d import (Align, Box, Compound, Cone, Cylinder, Face, Plane, Polyline, Pos, Rot, Sphere, Wire,
                       export_step, export_stl, extrude)
from shapely import affinity
from shapely.geometry import Polygon

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import params as p  # noqa: E402

LOW = (Align.CENTER, Align.CENTER, Align.MIN)
FIT = 0.15                       # radial clearance of printed bearing seats and spigots
BACKLASH = 0.12                  # tooth thinning per gear at the pitch circle
M = p.MODULE_MM
CD = M * (p.Z_SUN + p.Z_PLANET) / 2              # sun-planet centre distance

# ---- actuator stack along z
MOTOR_D, MOTOR_H = 50.0, 26.0                    # motor
MOTOR_HOLES = (19.0, 25.0)                       # motor: M3 on a 19 or 25 mm circle, slots fit both
ROTOR_HOLES = 12.0                               # motor: 4 x M3 on the bell
Z_CAN = 9.0                                      # cover: 3 mm floor + 6 mm for the joint board
Z_MOTOR = Z_CAN + 3.0
Z_SUN = Z_MOTOR + MOTOR_H                        # sun flange, 3 mm, countersunk screws
Z_RING = Z_SUN + 3.5
Z_GEAR = Z_RING + 0.5
Z_CARRIER = Z_GEAR + p.FACE_MM + 0.3
Z_BRG = Z_CARRIER + 1.0
BRG = (45.0, 58.0, 7.0)                          # 6809: bore, outside, width
OD, BOLT_R, N_BOLTS = 70.4, 36.0, 4             # 4 x M3 through all housing parts, in bosses
BOSS = 9.0
PIN_D, PLANET_BRG = 3.0, (3.0, 8.0, 4.0)         # 693ZZ, two per planet
OUT_R = 13.5                                     # 3 x M4 inserts on the output between the planet pins

# ---- leg
CRANK = 25.0                                     # crank and shank lever; rod = thigh length
THIGH_T = 8.0
ROD_T, ROD_BRG = 5.0, (4.0, 13.0, 5.0)           # aluminium rod, 624ZZ in both eyes
ROD_Z = THIGH_T + 1 + 5 + 0.5                    # rod above the crank and the shank
BAY = (184.0, 84.0, 42.0, 1.2)                   # battery bay on one side of the spine: L, H, depth, wall
KNEE_BRG, KNEE_T = (5.0, 16.0, 5.0), 14.0       # 625ZZ, two per knee; depth of the knee boss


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


BOLTS = polar(N_BOLTS, BOLT_R, pi / 4)


# ------------------------------------------------------------------ actuator parts (in place)
def cover():
    """Floor against the spine or the previous output; houses the joint board."""
    c = cyl(OD, Z_CAN) + holes(BOLTS, BOSS, Z_CAN)
    c -= cyl(OD - 5, Z_CAN, z=2.5) - holes(BOLTS, BOSS, Z_CAN)
    c -= holes(BOLTS, 3.4, Z_CAN)
    c -= holes(polar(3, OUT_R), 4.4, 3)                         # hip output -> knee actuator
    c -= holes(polar(3, CD, pi / 3), 6.5, 3)                    # heads of the planet screws
    c -= holes(polar(8, 27), 12, 3)                             # lighter, cable ties
    c -= Pos(OD / 2, 0, 2.5) * Box(20, 16, 12, align=LOW)       # wires
    return c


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
    return c - [cyl(3.4, h, x, y, Z_CAN) for x, y in BOLTS]


def ring():
    """Ring gear and output bearing seat in one part."""
    h = p.ACT_L * 1000 - 0.5 - Z_RING
    c = cyl(OD, h, z=Z_RING) + [cyl(BOSS, h, x, y, Z_RING) for x, y in BOLTS]
    c -= Pos(0, 0, Z_RING) * prism(tooth_profile(p.Z_RING, internal=True), Z_CARRIER - Z_RING)
    c -= cyl(BRG[1] - 5, h, z=Z_RING)
    c -= cyl(BRG[1] + 2 * FIT, h, z=Z_BRG)
    return c - holes(BOLTS, 3.4, h, Z_RING)


def sun():
    c = cyl(20, 3, z=Z_SUN) + Pos(0, 0, Z_SUN) * prism(tooth_profile(p.Z_SUN), Z_GEAR + p.FACE_MM - Z_SUN)
    c -= cyl(4.1, 20, z=Z_SUN)                                  # motor shaft
    for x, y in polar(4, ROTOR_HOLES / 2, pi / 4):
        c -= cyl(3.2, 3, x, y, Z_SUN) + cyl(6.2, 30, x, y, Z_SUN + 3)
        c -= Pos(x, y, Z_SUN + 1.4) * Cone(1.6, 3.1, 1.6, align=LOW)
    return c


def planet(i=0):
    g = prism(tooth_profile(p.Z_PLANET), p.FACE_MM)
    g -= cyl(PLANET_BRG[1] + 2 * FIT * 0.5, PLANET_BRG[2])
    g -= cyl(PLANET_BRG[1] + 2 * FIT * 0.5, PLANET_BRG[2], z=p.FACE_MM - PLANET_BRG[2])
    g -= cyl(6.5, p.FACE_MM)
    a = 2 * pi * i / p.N_PLANETS + pi / 3
    return Pos(CD * cos(a), CD * sin(a), Z_GEAR) * Rot(0, 0, planet_phase(a)) * g


def planet_phase(a):
    """Rotation (deg) that puts a planet gap on the sun tooth facing it; the sun has a tooth at angle 0."""
    return degrees(a + pi + pi / p.Z_PLANET + p.Z_SUN / p.Z_PLANET * a)


def carrier():
    """Output: runs in the 6809, carries the planet screws, 3 x M4 inserts for the crank or the next cover."""
    top = p.ACT_L * 1000
    c = cyl(BRG[0] - 2 * FIT * 0.5, top - Z_CARRIER, z=Z_CARRIER) + cyl(BRG[0] + 4, 1, z=Z_CARRIER)
    c += holes(polar(3, CD, pi / 3), 5.0, 0.2, Z_CARRIER - 0.2)              # washers against the bearings
    c -= holes(polar(3, CD, pi / 3), PIN_D + 0.2, 30, Z_CARRIER - 1)
    c -= holes(polar(3, CD, pi / 3), 6.2, 3.2, top - 3.2)
    c -= holes(polar(3, OUT_R), 5.6, 7.0, top - 7.0)
    return c - cyl(12.5, 20, z=Z_CARRIER - 1)                                # clears the sun


# ------------------------------------------------------------------ leg, thigh frame: hip axis = Z, knee at -Y
def rod_hole(angle):
    """Lever direction in the thigh plane at which the rod is pulled; 90 deg to the thigh at mid stroke."""
    return CRANK * cos(angle), CRANK * sin(angle)


KNEE_MID = sum(p.KNEE_RANGE) / 2


def thigh():
    """Bolted to the front of the knee actuator (its bearing is locked by this plate)."""
    L = p.L1 * 1000
    c = cyl(OD, THIGH_T) + holes(BOLTS, BOSS, THIGH_T)
    c += Pos(0, -L / 2, 0) * Box(26, L, THIGH_T, align=LOW)
    c -= Pos(0, -L / 2 - 14, 0) * Box(14, L - 78, THIGH_T, align=LOW)
    c += cyl(26, KNEE_T, 0, -L, THIGH_T - KNEE_T)               # both knee bearings sit in the thigh
    c -= cyl(BRG[1] - 5, THIGH_T)
    c -= holes(BOLTS, 3.4, THIGH_T) + holes(BOLTS, 6.2, 4, THIGH_T - 4)
    for z in (THIGH_T - KNEE_T, THIGH_T - KNEE_BRG[2]):
        c -= cyl(KNEE_BRG[1] + 2 * FIT * 0.5, KNEE_BRG[2], 0, -L, z)
    return c - cyl(11, KNEE_T, 0, -L, THIGH_T - KNEE_T)


def crank():
    """On the output of the knee actuator, inside and above the thigh plate."""
    x, y = rod_hole(0.0)
    top = THIGH_T + 1
    c = cyl(38, top + 5) + cyl(12, 5, x, y, top) + Pos(x / 2, 0, top) * Box(x, 12, 5, align=LOW)
    c -= holes(polar(3, OUT_R), 4.4, 20) + holes(polar(3, OUT_R), 8.5, 10, 6)
    return c - cyl(17, 20) - cyl(4.0, 20, x, y)


def shank():
    """Left leg; the right one is its mirror image. Knee axis at the origin, foot at -Y when the leg is straight.

    The lever trails behind the leg and stands at 90 deg to the thigh when the knee is at mid stroke."""
    L = p.L2 * 1000
    a = -KNEE_MID                                               # crank and lever turn together with the knee
    x, y = rod_hole(a)
    c = cyl(22, 5) + Pos(0, -L / 2, 0) * Box(16, L, 5, align=LOW) + cyl(16, 5, x, y)
    c += Rot(0, 0, degrees(a)) * Pos(CRANK / 2, 0, 0) * Box(CRANK, 16, 5, align=LOW)
    c += Pos(0, -L / 2 - 8, 0) * Box(5, L - 24, 12, align=LOW)                # rib against sideways bending
    c -= cyl(KNEE_BRG[0] + 0.1, 5) + cyl(4.0, 5, x, y)
    return c - cyl(8.0, 14, 0, -L, -1)


def rod():
    """5 mm aluminium; eyes at the origin (crank) and at -Y (shank lever)."""
    L = p.L1 * 1000
    c = cyl(19, ROD_T) + cyl(19, ROD_T, 0, -L) + Pos(0, -L / 2, 0) * Box(10, L, ROD_T, align=LOW)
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


def foot():
    """TPU 95A, pressed over the end of the shank."""
    r = p.FOOT_R * 1000
    b = Sphere(r) - Pos(0, r / 2, 0) * Box(16.2, r, 5.1) - Box(5.2, 2 * r, 5.1)
    return b + Cylinder(3.9, 5.0)


BAY_HOLES = [(x, y) for x in (-86, 0, 86) for y in (-37, 37)]


def spine():
    """One flat plate, 3 mm aluminium. Hip axes at +-HIP_X."""
    l, t, h = (v * 1000 for v in p.SPINE)
    c = Box(l, h, t)
    for sx in (-1, 1):
        hx = sx * p.HIP_X * 1000
        c -= [Pos(hx + x, y, 0) * Cylinder(1.7, t) for x, y in BOLTS]
        c -= Pos(hx, 0, 0) * Cylinder(23, t)
        c -= [Pos(sx * 60, y, 0) * Box(34, 20, t) for y in (-19, 19)]
    c -= [Pos(x, y, 0) * Cylinder(1.7, t) for x, y in BAY_HOLES]
    c -= [Pos(0, y, 0) * Box(60, 18, t) for y in (-18, 18)]
    c -= [Pos(x, 0, 0) * Cylinder(1.6, t) for x in (-36, 36)]                            # brain carrier
    return c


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


def leg_at(leg, knee, side=1):
    """Thigh frame, left leg (side = 1): the joint angles turn about +Z. The right leg is the mirror image."""
    a = degrees(knee - KNEE_MID)
    x, y = rod_hole(knee - KNEE_MID)
    zs, L1, L2 = THIGH_T + 1, p.L1 * 1000, p.L2 * 1000
    sh = Pos(0, -L1, zs) * Rot(0, 0, degrees(knee))
    parts = {"thigh": leg["thigh"], "crank": Rot(0, 0, a) * leg["crank"], "shank": sh * leg["shank"],
             "foot": sh * Pos(0, -L2, 2.5) * leg["foot"], "rod": Pos(x, y, ROD_Z) * leg["rod"],
             "knee screw": cyl(9, 4, 0, -L1, zs + 5)}
    return parts if side > 0 else {k: v.mirror(Plane.YZ) for k, v in parts.items()}


def leg_check(leg):
    bad = []
    for k in range(7):
        knee = p.KNEE_RANGE[0] + (p.KNEE_RANGE[1] - p.KNEE_RANGE[0]) * k / 6
        parts = leg_at(leg, knee)
        foot = parts.pop("foot")                                # sits on the shank by design
        bad += [f"knee {knee:.2f}: {m}" for m in clash(parts)]
        bad += [f"knee {knee:.2f}: foot, {m}" for m in clash({"foot": foot, "thigh": parts["thigh"],
                                                              "crank": parts["crank"], "rod": parts["rod"]})]
    return bad


def main():
    bad = mesh_check()
    act = {"cover": cover(), "can": can(), "ring": ring(), "sun": sun(), "carrier": carrier(),
           **{f"planet{i}": planet(i) for i in range(3)}}
    motor = cyl(MOTOR_D, MOTOR_H, z=Z_MOTOR)
    bearing = cyl(BRG[1], BRG[2], z=Z_BRG) - cyl(BRG[0], BRG[2], z=Z_BRG)
    bad += clash({**act, "motor": motor, "bearing": bearing})
    if abs(Z_BRG + BRG[2] - (p.ACT_L * 1000 - 0.5)) > 0.3:
        bad.append(f"bearing ends at {Z_BRG + BRG[2]:.1f}, housing at {p.ACT_L * 1000 - 0.5:.1f}")
    want_y = (p.SPINE[1] / 2 + 2 * p.ACT_L) * 1000 + THIGH_T + 1 + 2.5
    if abs(want_y - p.HIP_Y * 1000) > 1:
        bad.append(f"leg plane is at {want_y:.1f} mm, params.HIP_Y says {p.HIP_Y * 1000:.1f}")

    L1 = p.L1 * 1000
    leg = {"thigh": thigh(), "crank": crank(), "shank": shank(), "foot": foot(), "rod": rod(), "spine": spine(),
           "bay": bay()}
    bad += leg_check(leg)
    printed = {**{k: v for k, v in act.items() if k not in ("planet1", "planet2")}, **leg}
    rho = {"foot": 1.21e-3, "spine": 2.70e-3, "rod": 2.70e-3}
    print("| part | per robot | mass, g (solid) | size, mm |\n|---|---|---|---|")
    count = {"planet0": 24, "thigh": 4, "crank": 4, "shank": 4, "foot": 4, "rod": 4, "spine": 1, "bay": 1}
    total = 0.0
    for k, v in printed.items():
        if not v.is_valid:
            bad.append(f"{k}: invalid solid")
        if len(v.solids()) != 1:
            bad.append(f"{k}: {len(v.solids())} separate bodies")
        b, g = v.bounding_box().size, v.volume * rho.get(k, 1.27e-3)
        total += g * count.get(k, 8)
        print(f"| {k.rstrip('0')} | {count.get(k, 8)} | {g:.0f} | {b.X:.0f} x {b.Y:.0f} x {b.Z:.0f} |")
    one = sum(v.volume for v in act.values()) * 1.27e-3
    leg_g = [leg[k].volume * 1.27e-3 for k in ("thigh", "crank", "shank", "foot")]
    # bought parts on the thigh: 2 x 624, 2 x 625, screws 18 g; in the actuator: 6809 40 g, 6 x 693 4 g, 4 x M3x60 13 g, small screws and inserts 8 g, board 12 g
    for what, got, lim in (("actuator", one + 40 + 4 + 13 + 8 + 12 + p.MOTOR_M * 1000, p.M_ACT * 1000),
                           ("thigh with crank and rod", leg_g[0] + leg_g[1] + leg["rod"].volume * 2.7e-3 + 18, p.M_THIGH_LINK * 1000),
                           ("shank", leg_g[2] + leg_g[3], p.M_SHANK * 1000),
                           ("spine with bay and screws", leg["spine"].volume * 2.7e-3 + leg["bay"].volume * 1.27e-3 + 20, p.M_FRAME * 1000)):
        print(f"mass of {what}: {got:.0f} g, params.py has {lim:.0f} g")
        if got > lim * 1.03:
            bad.append(f"{what} is heavier than in params.py")
    print(f"\nprinted parts of one actuator {one:.0f} g, all made parts of the robot {total:.0f} g")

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
    shells = Compound(children=[act["cover"], act["can"], act["ring"]])
    core = Compound(children=[v for k, v in act.items() if k not in ("cover", "can", "ring")])
    plate = Rot(90, 0, 0)
    groups = {"metal": [plate * leg["spine"]], "bay": [plate * Pos(0, 0, p.SPINE[1] * 500) * leg["bay"]],
              "shell": [], "gear": [], "motor": [], "link": [], "foot": []}
    a = p.ACT_L * 1000
    for x, y in p.LEG_XY:
        side = 1 if y > 0 else -1
        base = Pos(x * 1000, side * p.SPINE[1] * 500, 0) * Rot(-90 * side, 0, 0) * Rot(0, 0, 180 if side > 0 else 0)
        turn = base * Rot(0, 0, degrees(hip) * side)
        for at in (base, turn * Pos(0, 0, a)):
            groups["shell"].append(at * shells)
            groups["gear"].append(at * core)
            groups["motor"].append(at * motor)
            groups["metal"].append(at * bearing)
        parts = {k: turn * Pos(0, 0, 2 * a) * v for k, v in leg_at(leg, knee, side).items()}
        groups["foot"].append(parts["foot"])
        got = parts["foot"].bounding_box().center()
        if abs(got.X - x * 1000) > 1 or abs(got.Z + (p.STAND_H - p.FOOT_R) * 1000) > 1 or abs(got.Y - y * 1000) > 1:
            print(f"FAIL foot of the assembly is at {got}, not under the hip")
            return 1
        groups["metal"] += [parts["rod"], parts["knee screw"]]
        groups["link"] += [parts["thigh"], parts["crank"], parts["shank"]]
    for k, v in groups.items():
        export_stl(Compound(children=v), str(out / f"asm-{k}.stl"), tolerance=0.1, angular_tolerance=0.4)
    export_step(Compound(children=[Compound(children=v, label=k) for k, v in groups.items()]), str(out / "assembly.step"))
    exploded = {"cover": -30, "can": -10, "motor": 25, "sun": 40, "ring": 95, "planet0": 65, "planet1": 65,
                "planet2": 65, "carrier": 135}
    for k, dz in exploded.items():
        export_stl(Pos(0, 0, dz) * {**act, "motor": motor}[k], str(out / f"exp-{k}.stl"), tolerance=0.05, angular_tolerance=0.3)
    export_stl(Pos(0, 0, 118) * bearing, str(out / "exp-bearing.stl"), tolerance=0.05, angular_tolerance=0.3)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
