# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["build123d>=0.9"]
# ///
"""RoboArm mechanics from params.py: base, turret, links, gripper -> mech/build/*.stl and assembly.step.

    uv run mech/build.py            build, check fits, export
    uv run mech/build.py --check    checks only

Dimensions are in dims.py, shared with the SolidCraft model in cad/ that the drawings come from. This is a second,
independent model of the same parts: it fails if something does not fit, if links touch inside the joint limits or if
the masses in params.py are wrong. Small fillets, text and threads are only in cad/.
"""
import json
import sys
from math import acos, cos, degrees, pi, radians, sin, tan
from pathlib import Path

from build123d import (Align, Box, Compound, Cylinder, Face, Plane, Polyline, Pos, Rot, Wire, export_step, export_stl, extrude)

from dims import *  # noqa: F403
from dims import p

HERE = Path(__file__).resolve().parent
LOW = (Align.CENTER, Align.CENTER, Align.MIN)
PETG, STEEL, ALU = 1.27e-6, 7.85e-6, 2.7e-6        # kg/mm3; printed parts are thin walls, counted as solid
Y_UP, X_UP = Rot(-90, 0, 0), Rot(0, 90, 0)         # turn a local Z into world Y or X


def box(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cz(d, z0, z1, x=0.0, y=0.0):
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=LOW)


def cy(d, y0, y1, x=0.0, z=0.0):
    return Pos(x, y0, z) * Y_UP * Cylinder(d / 2, y1 - y0, align=LOW)


def cx(d, x0, x1, y=0.0, z=0.0):
    return Pos(x0, y, z) * X_UP * Cylinder(d / 2, x1 - x0, align=LOW)


def poly(plane, pts, h):
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    return extrude(plane * Face(Wire(Polyline(*(pts if area > 0 else pts[::-1]), close=True).edges())), h)


def side(y):
    """Plane whose sketch is (x, z) and whose extrusion goes to +Y from y."""
    return Plane(origin=(0, y, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))


def slab(pts, y0, y1):
    return poly(side(y1), pts, y1 - y0)


def ring4(r, a0=45.0):
    return [(r * cos(radians(a0 + 90 * i)), r * sin(radians(a0 + 90 * i))) for i in range(4)]


# ------------------------------------------------------------------ bought parts, servo frame
def ears(s):
    """Hole centres of the ears in the servo frame."""
    mid = s["off"] - s["case"][0] / 2
    a, b = s["holes"]
    return [(mid + i * a / 2, j * b / 2) for i in (-1, 1) for j in ((-1, 1) if b else (0,))]


def cross_horn(l):
    """Plastic horn of the MG90S, arms cut to the length l."""
    return cz(CROSS["hub"], MICRO["tower"][1], 0) + box(-l / 2, l / 2, -CROSS["w"] / 2, CROSS["w"] / 2, -CROSS["t"], 0)


def servo(s):
    l, w = s["case"]
    mid = s["off"] - l / 2
    c = Pos(mid, 0, 0) * box(-l / 2, l / 2, -w / 2, w / 2, s["bottom"], s["top"])
    c += Pos(mid, 0, 0) * box(-s["ear_l"] / 2, s["ear_l"] / 2, -w / 2, w / 2, *s["ears"])
    if "tower" in s:
        c += cz(s["tower"][0], s["top"], s["tower"][1])
    c -= [cz(s["hole"], s["ears"][0], s["ears"][1], x, y) for x, y in ears(s)]
    if "tower" in s:
        return c
    return c + cz(HORN["hub"], s["top"], 0) + cz(HORN["d"], -HORN["t"], 0)


def bearing(b):
    return Cylinder(b[1] / 2, b[2], align=LOW) - Cylinder(b[0] / 2, b[2], align=LOW)


AT_Y = Pos(0, Y_HORN, 0) * Y_UP                    # servo of the common node: long side towards -X
AT_4 = Pos(X_HORN4, 0, 0) * X_UP                   # long side towards +Z
AT_6 = Pos(X_HORN6, 0, 0) * X_UP
AT_G = Pos(G_X, 0, G_Y0 + G_FACE - CROSS["t"]) * Rot(0, 0, 90) * Rot(180, 0, 0)          # shaft down, case above


# ------------------------------------------------------------------ the common node
def servo_wall(back):
    """Wall under the ears with the window for the case; the corners of the nose are cut so that the next link clears them."""
    l, w = STD["case"]
    x0, x1 = STD["off"] - l - GAP, STD["off"] + GAP
    c = slab([(back, -WALL_Z), (13, -WALL_Z), (NOSE, -NOSE_Z), (NOSE, NOSE_Z), (13, WALL_Z), (back, WALL_Z)], Y_EARS - WALL, Y_EARS)
    c -= box(x0, x1, Y_EARS - WALL, Y_EARS, -w / 2 - GAP, w / 2 + GAP)
    return c


def ear_holes():
    return [cy(INS3[0], Y_EARS - INS3[1], Y_EARS, x, z) for x, z in ears(STD)]


def idler_wall(back, down=R_IDLER):
    return cy(2 * R_IDLER, *Y_BRG) + box(back, 0, *Y_BRG, -down, down)


def idler_seat():
    return cy(B608[1] + 2 * FIT, Y_BRG[0] + 1, Y_BRG[1]) + cy(B608[1] - 4, *Y_BRG)


def cheeks(x1, t, r=R_CHEEK):
    """The two outer cheeks of the driven link: horn at +Y, idler pin at -Y."""
    c = [cy(2 * r, *y) + box(0, x1, *y, -r, r) for y in ((Y_HORN, Y_HORN + t), (-Y_HORN - t, -Y_HORN))]
    c = c[0] + c[1]
    c -= [cy(3.4, Y_HORN, Y_HORN + t, x, z) for x, z in ring4(HORN["pcd"] / 2)] + [cy(6, Y_HORN, Y_HORN + t)]
    c -= cy(PIN["d"] + 0.1, -Y_HORN - t, -Y_HORN)
    return c - [cy(2.5, -Y_HORN - t, -Y_HORN, x, z) for x, z in pin_holes()]


def pin_holes():
    return [(PIN["pcd"] / 2 * cos(2 * pi * i / 3), PIN["pcd"] / 2 * sin(2 * pi * i / 3)) for i in range(3)]


def pin(t):
    y = -Y_HORN - t
    c = cy(PIN["d"], y - PIN["t"], Y_BRG[1] - 0.3) + cy(PIN["flange"], y - PIN["t"], y)
    return c - [cy(3.4, y - PIN["t"], y, x, z) for x, z in pin_holes()]


def clamp(q, normal, turn):
    """Placement of a tie saddle: local X along the cable, local Z away from the face. turn 0: along +X on a -Y or a +Z face, along -Y on a -X face; 90: up."""
    if normal == "+z":
        return Pos(*q) * Rot(0, 0, turn)
    return Pos(*q) * (Rot(0, -turn, 0) * Rot(90, 0, 0) if normal == "-y" else Rot(0, -90, 0) * Rot(0, 0, turn - 90))


def saddles(link):
    """Blocks with a tunnel under the cable: a tie goes through the tunnel and round the bundle."""
    l, w, h = SADDLE
    out = []
    for q, normal, turn in CLAMPS[link]:
        at = clamp(q, normal, turn)
        out.append(at * box(-l / 2, l / 2, -w / 2, w / 2, TIE[1], h))
        out += [at * box(*sorted((s * l / 2, s * TIE[0] / 2)), -w / 2, w / 2, -0.5, TIE[1] + 0.1) for s in (-1, 1)]
    return out


# ------------------------------------------------------------------ printed parts, link frames
def base():
    """World frame. Open from below: the servo goes in from there and hangs on two posts, the electronics tray is behind."""
    s, h, w = BASE
    c = box(-s / 2, s / 2, -s / 2, s / 2, 0, h) - box(-s / 2 + w, s / 2 - w, -s / 2 + w, s / 2 - w, 0, h - 4)
    for x in (-1, 1):
        for y in (-1, 1):
            c += cz(LUG[1], 0, LUG[2], x * LUG[0], y * LUG[0])
            c += box(*sorted((x * 40, x * LUG[0])), *sorted((y * 40, y * LUG[0])), 0, LUG[2])
    c += cz(B6809[1] + 8, Z_BRG1[0] - 2, h)
    top = Z_HORN1 + STD["ears"][1]
    c += box(STD["off"] + GAP + 0.6, s / 2 - 1, -10, 10, top, Z_BRG1[0] - 2.5)                              # the hub turns above this one
    c += box(-44, STD["off"] - STD["case"][0] - GAP - 0.6, -10, 10, top, h - 2)
    c -= cz(B6809[1] + 2 * FIT, Z_BRG1[0], h) + cz(B6809[1] - 5, Z_BRG1[0] - 2, h)
    c -= [cz(INS3[0], top, top + INS3[1], x, y) for x, y in ears(STD)]
    c -= [cz(LUG[3], 0, LUG[2], x * LUG[0], y * LUG[0]) for x in (-1, 1) for y in (-1, 1)]
    c -= box(-s / 2, -s / 2 + w, -12, 12, 8, 20)                             # wires to the board
    c -= [cx(3.4, -s / 2, -s / 2 + w, y, z) for y in (-30, 30) for z in (12, 30)]
    c -= box(s / 2 - w, s / 2, -30, 30, 14, 30)                              # the base servo needs air
    return c + saddles("base")


def tray():
    """Electronics behind the base: board on four posts, screwed to the back wall of the base."""
    x1 = -BASE[0] / 2
    w, d = BOARD
    xc = x1 - 14 - 4 - BOARD_HOLES[1] / 2                                    # the front posts stand behind the lugs of the base
    x0 = xc - d / 2 - 4
    c = box(x0, x1 - 14, -w / 2 - 4, w / 2 + 4, 0, 3) + box(x1 - 15, x1, -39, 39, 0, 3) + box(x1 - 4, x1, -40, 40, 0, 36)
    posts = [(xc + i * BOARD_HOLES[1] / 2, j * BOARD_HOLES[0] / 2) for i in (-1, 1) for j in (-1, 1)]
    c += [cz(8, 0, 10, x, y) for x, y in posts]
    c -= [cz(INS3[0], 10 - INS3[1], 10, x, y) for x, y in posts]
    c -= [cx(INS3[0], x1 - 4, x1, y, z) for y in (-30, 30) for z in (12, 30)]
    return c - box(x1 - 4, x1, -12, 12, 8, 20)


def turret():
    """World frame shifted to the shoulder axis. Its hub runs in the 6809 and is screwed to the horn of the base servo."""
    z0, z1, x0, x1, y0, y1 = TURRET
    dz = -L1
    c = box(x0, x1, y0, y1, z0 + dz, z1 + dz) + cz(B6809[0] - 0.1, Z_BRG1[0] + dz, z0 + dz) + cz(B6809[0] + 4, Z_BRG1[1] + dz, z0 + dz)
    c += servo_wall(-42) + box(-42, NOSE, Y_EARS - WALL, Y_EARS, z1 + dz, -WALL_Z)
    c += cy(2 * R_IDLER, *Y_BRG) + box(-R_IDLER, R_IDLER, *Y_BRG, z1 + dz, 0)
    c += box(-42, -38.5, Y_BRG[0], Y_EARS, z1 + dz, -WALL_Z)                 # stiffens both walls against side loads
    c += slab([(-38.5, z1 + dz), (-R_IDLER, z1 + dz), (-R_IDLER, -8), (-38.5, -WALL_Z)], Y_BRG[0], Y_BRG[0] + 4)
    c -= idler_seat()
    c -= ear_holes()
    c -= cz(HORN["d"] + 1, Z_BRG1[0] + dz, Z_HORN1 + dz)
    c -= [cz(3.4, Z_HORN1 + dz, z1 + dz, x, y) for x, y in ring4(HORN["pcd"] / 2)]
    c -= [cz(6.2, z1 - 3.5 + dz, z1 + dz, x, y) for x, y in ring4(HORN["pcd"] / 2)]
    return c - cz(6, Z_HORN1 + dz, z1 + dz) + saddles("turret")


def upper_arm():
    c = cheeks(WEB2[1], CHEEK)
    y = Y_HORN + CHEEK
    c += box(*WEB2, -y, y, -WALL_Z, WALL_Z)
    c += Pos(L2, 0, 0) * (servo_wall(WEB2[1] - L2 - 1) + idler_wall(WEB2[1] - L2 - 1, 11))
    c -= box(L2 + STD["off"] - STD["case"][0] / 2 - STD["ear_l"] / 2 - 0.3, WEB2[1], Y_EARS, y, -10.3, 10.3)      # the rear ear goes in through the cheek
    c -= Pos(L2, 0, 0) * idler_seat()
    c -= [Pos(L2, 0, 0) * h for h in ear_holes()]
    c -= box(32, 50, -y, y, -6, 6)                                           # lighter; leads of the elbow servo
    return c - box(*WEB2, -14, 1, -8, 8) + saddles("upper")                  # lead of the elbow servo


def forearm():
    """Fork of the elbow and housing of the roll bearing in one part; the roll servo goes in from behind, between the cheeks."""
    x0, x1 = X_EARS4, X_EARS4 + PLATE4
    y = Y_HORN + CHEEK
    l, w = STD["case"]
    a, b = -STD["off"], l - STD["off"]                                       # the case along Z
    top = X_HORN4 + STD["top"]
    c = cheeks(x1, CHEEK) + box(x0, x1, -y, y, -R_CHEEK, R_CHEEK) + box(x0, x1, -13, 13, -19, 40)
    c += box(x0, top + 2.6, -w / 2 - 3, w / 2 + 3, a - 3, b + 3)
    c += box(x1 - 0.1, WING4, 12, y, -R_CHEEK, R_CHEEK)                        # stiffens the plate against the twist of the driven cheek
    c += cx(HOUSE4, top - 1, X_BRG4[1])
    c -= box(x0, top + 0.5, -w / 2 - GAP, w / 2 + GAP, a - GAP, b + GAP)
    c -= cx(HORN["d"] + 1.5, x0, X_BRG4[0]) + cx(B6804[1] + 2 * FIT, *X_BRG4)
    c -= [cx(INS3[0], x0, x0 + PLATE4 - 0.5, py, -pz) for pz, py in ears(STD)]
    return c - box(32, 45, -y, y, -5, 5) + saddles("forearm")


def carrier():
    """Elbow frame. Boss in the 6804, screwed to the horn of the roll servo; pitch servo node in front."""
    c = cx(B6804[0] - 0.1, X_HORN4, X_BACK[0]) + cx(B6804[0] + 4, X_BRG4[1], X_BACK[0])
    c += box(*X_BACK, Y_BRG[0], Y_EARS, -WALL_Z, WALL_Z)
    c += Pos(L3, 0, 0) * (servo_wall(X_BACK[1] - L3 - 1) + idler_wall(X_BACK[1] - L3 - 1, 11))
    c -= Pos(L3, 0, 0) * idler_seat()
    c -= [Pos(L3, 0, 0) * h for h in ear_holes()]
    c -= [cx(3.4, X_HORN4, X_BACK[1], y, z) + cx(6.2, X_BACK[1] - 4, X_BACK[1], y, z) for y, z in ring4(HORN["pcd"] / 2)]
    return c - cx(6, X_HORN4, X_BACK[1]) + saddles("carrier")


def tool():
    """Pitch frame. Fork, MG90S that rolls the gripper and its 6804."""
    x0, x1 = X_EARS6, X_BRG6[0]
    y = Y_HORN + T_CHEEK
    l, w = MICRO["case"]
    a, b = -MICRO["off"], l - MICRO["off"]
    c = cheeks(x1, T_CHEEK, 12) + box(x0, x1, -y, y, -12, 12) + box(x0, x1, -9, 9, -14, 25) + cx(HOUSE4, x0, X_BRG6[1])
    c -= box(x0, x1, -w / 2 - GAP, w / 2 + GAP, a - GAP, b + GAP)
    c -= cx(B6804[1] + 2 * FIT, *X_BRG6) + cx(21, x0 + 2, x1)
    c -= [cx(1.6, x0, x1 - 0.8, 0, -pz) for pz, _ in ears(MICRO)]
    return c - box(16, x0 - 6, 0, y, -5, 5) + saddles("tool")                # lighter; the other cheek carries the tie


def involute(z, m):
    pa = radians(20)
    r, rb = m * z / 2, m * z / 2 * cos(pa)
    ra, rf = r + m, r - 1.25 * m
    inv = lambda a: tan(a) - a  # noqa: E731
    half, pts, n = pi / (2 * z) - 0.1 / (2 * r), [], 6
    r0 = max(rf, rb)
    for i in range(z):
        c = 2 * pi * i / z
        flank = [(r0 + (ra - r0) * k / n, 0) for k in range(n + 1)]
        flank = [(q, half + inv(pa) - inv(acos(min(1.0, rb / q)))) for q, _ in flank]
        left = ([(rf, flank[0][1])] if rf < rb else []) + flank
        pts += [(q, c - g) for q, g in left] + [(q, c + g) for q, g in reversed(left)]
    return [(q * cos(g), q * sin(g)) for q, g in pts]


def pinion():
    """Tool frame, gap in the middle of the stroke. Pressed on the cut arms of the plastic horn, held by its screw."""
    c = Pos(G_X, 0, G_Y0) * poly(Plane.XY, involute(G_Z, G_M), G_FACE)
    top = G_Y0 + G_FACE
    c -= Pos(G_X, 0, 0) * box(-7.2, 7.2, -CROSS["w"] / 2 - 0.05, CROSS["w"] / 2 + 0.05, top - CROSS["t"] - 0.05, top)
    return c - cz(3, G_Y0, top, G_X, 0) - cz(CROSS["hub"] + 0.2, top - CROSS["t"] - 0.05, top, G_X, 0)


def palm():
    """Boss around the tower of the roll servo, floor with the gripper servo above and guides for both racks."""
    r = B6804[0] / 2 - 0.05
    top = G_Y0 + G_FACE
    c = cx(2 * r, X_BRG6[0] + 0.3, PALM[0]) + cx(2 * r + 4, X_BRG6[1], PALM[0]) + box(*PALM, -22, 22, -13, 16)
    c -= cx(14.6, X_BRG6[0], 51.4) + cx(CROSS["hub"] + 0.4, 51, PALM[1])
    c -= box(X_HORN6 - CROSS["t"], PALM[1], -CROSS["w"] / 2 - 0.1, CROSS["w"] / 2 + 0.1, -13, 16)           # horn from the front
    c += box(PALM[1] - 1, RAIL[1], -22, 22, top + 0.3, top + 0.3 + FLOOR_G)                                 # floor, above the racks
    c += box(*RAIL, -22, 22, G_Y0 + 0.5, top + 1)
    c += box(PALM[1], 59.8, -22, 22, G_Y0 + 0.5, top + 1) - cx(9, PALM[1], 60)
    for x0, x1 in ((58.3, 60.2), (RAIL[0] - 0.2, RAIL[0] + 1.6)):                                           # grooves of the rails
        c -= box(x0, x1, -22, 22, -1.7, 1.7)
    ear = AT_G.position.Z - MICRO["ears"][1]
    for _, y in [(0, q[0]) for q in ears(MICRO)]:
        c += box(G_X - 6, G_X + 6, y - 2.4, y + 3.2 if y > 0 else y + 2.0, top + 1, ear) if y > 0 else box(G_X - 6, G_X + 6, y - 3.2, y + 2.4, top + 1, ear)
    c -= cz(MICRO["tower"][0] + 0.8, top, ear, G_X, 0)
    c -= [cz(1.6, ear - 7, ear, G_X, y) for y, _ in ears(MICRO)]
    return c - box(G_X - 6.4, G_X + 6.4, -MICRO["case"][0] + MICRO["off"] - GAP, MICRO["off"] + GAP, AT_G.position.Z - MICRO["top"] - 0.4, ear) + saddles("grip")


def jaw(s):
    """s = 1: the +Y jaw on the front rack, -1: the -Y jaw on the rear rack. Closed; both open along their own side.
    Not mirror images: the racks are on different sides of the pinion."""
    pitch = pi * G_M
    x_pitch = G_X + s * G_M * G_Z / 2
    back = x_pitch + s * (1.25 * G_M + RACK_BACK)
    root = x_pitch + s * 1.25 * G_M
    top = G_Y0 + G_FACE
    c = box(*sorted((root, back)), *sorted((-s * 18, s * JAW_W)), G_Y0, top)
    # a tooth of the pinion points at +X (angle 0): the rack has a gap there at the middle of the stroke
    mid = -s * p.GRIP_MAX * 1000 / 4
    k0 = int((-18 - mid) // pitch) - 6
    for k in range(k0, k0 + 24):
        y = mid + (k + 0.5) * pitch
        if not (-17.0 < s * y < 6.0):
            continue
        w0, w1 = pitch / 4 - 0.05 + 1.25 * G_M * tan(radians(20)), pitch / 4 - 0.05 - G_M * tan(radians(20))
        c += Pos(0, 0, G_Y0) * poly(Plane.XY, [(root, y - w0), (x_pitch - s * G_M, y - w1), (x_pitch - s * G_M, y + w1), (root, y + w0)], G_FACE)
    c += box(*sorted((back - s * 0.2, back + s * 1.5)), *sorted((-s * 18, s * JAW_W)), -1.5, 1.5)              # tongue in the rail
    y0, y1 = sorted((s * 0.05, s * JAW_W))
    x0 = min(root, back)
    c += box(x0, FINGER[1], y0, y1, G_Y0 - 0.3 - JAW_T, G_Y0 - 0.3) + box(root if s > 0 else back, back if s > 0 else root, y0, y1, G_Y0 - 0.4, G_Y0)
    f0, f1 = sorted((s * PAD_T, s * 8.0))
    c += box(FINGER[0], FINGER[1], f0, f1, G_Y0 - 0.4, 9)
    c -= box(FINGER[0], FINGER[1] + 1, *sorted((0, s * PAD_T)), G_Y0 - 5, 10)
    l, w, t = TOUCH["board"]
    l, w = l / 2 + TOUCH["fit"], w / 2 + TOUCH["fit"]                        # pocket of the sensor board and the way of its wires up
    return c - box(PAD_C - l, PAD_C + l, *sorted((s * (PAD_T - 1), s * (BOARD_Y + t))), -w, w) - box(PAD_C - 2.5, PAD_C + 2.5, *sorted((s * (PAD_T - 1), s * 6.0)), w - 1, 10)


def pad(s):
    """Rim, glued to the finger, and an island on a membrane with the magnet under it. Loads and field: touch.py."""
    y = lambda a, b: sorted((s * a, s * b))  # noqa: E731
    rim, skin = TOUCH["proud"], TOUCH["proud"] + TOUCH["moat"]
    c = box(FINGER[0], FINGER[1], *y(rim, PAD_T), G_Y0 - 0.3 - JAW_T, 9)
    c -= [cy(TOUCH["cavity"], *y(rim, skin), PAD_C), cy(TOUCH["cavity"], *y(skin + TOUCH["skin"], PAD_T), PAD_C)]
    c += cy(TOUCH["island"], *y(0.02, PAD_T), PAD_C)
    return c - cy(TOUCH["magnet"][0] + 0.05, *y(PAD_T - TOUCH["magnet"][1], PAD_T), PAD_C)


def touch_board(s):
    """Board with the TMAG5273, its chip to the pad."""
    l, w, t = TOUCH["board"]
    return box(PAD_C - l / 2, PAD_C + l / 2, *sorted((s * BOARD_Y, s * (BOARD_Y + t))), -w / 2, w / 2) + box(
        PAD_C - 1.45, PAD_C + 1.45, *sorted((s * (BOARD_Y - CHIP[0]), s * BOARD_Y)), -1.4, 1.4)


def magnet(s):
    return cy(TOUCH["magnet"][0], *sorted((s * (PAD_T - TOUCH["magnet"][1]), s * PAD_T)), PAD_C)


# ------------------------------------------------------------------ links: printed and bought parts in the frame of the link
def links():
    std, mic = servo(STD), servo(MICRO)
    idler = Pos(0, Y_BRG[0] + 1, 0) * Y_UP * bearing(B608)
    out = {
        "base": {"base": base(), "tray": tray(), "servo1": Pos(0, 0, Z_HORN1) * std, "6809": Pos(0, 0, Z_BRG1[0]) * bearing(B6809)},
        "turret": {"turret": turret(), "servo2": AT_Y * std, "608": idler},
        "upper": {"upper_arm": upper_arm(), "pin": pin(CHEEK), "servo3": Pos(L2, 0, 0) * AT_Y * std, "608": Pos(L2, 0, 0) * idler},
        "forearm": {"forearm": forearm(), "pin": pin(CHEEK), "servo4": AT_4 * std, "6804": Pos(X_BRG4[0], 0, 0) * X_UP * bearing(B6804)},
        "carrier": {"carrier": carrier(), "servo5": Pos(L3, 0, 0) * AT_Y * std, "608": Pos(L3, 0, 0) * idler},
        "tool": {"tool": tool(), "pin": pin(T_CHEEK), "servo6": AT_6 * mic, "6804": Pos(X_BRG6[0], 0, 0) * X_UP * bearing(B6804)},
        "grip": {"palm": palm(), "servo7": AT_G * mic, "horn6": AT_6 * cross_horn(CROSS["l"]), "horn7": AT_G * Rot(0, 0, 90) * cross_horn(14), "pinion": pinion(), "jaw_l": jaw(1), "jaw_r": jaw(-1), "pad_l": pad(1), "pad_r": pad(-1),
                 "touch_l": touch_board(1), "touch_r": touch_board(-1), "magnet_l": magnet(1), "magnet_r": magnet(-1)},
    }
    return out


def grip_at(parts, gap):
    """Jaws opened to the gap, mm; the pinion turns with them."""
    turn = degrees((gap / 2 - p.GRIP_MAX * 1000 / 4) / (G_M * G_Z / 2))
    out = dict(parts)
    for n, s in (("l", 1), ("r", -1)):
        for k in ("jaw", "pad", "touch", "magnet"):
            out[f"{k}_{n}"] = Pos(0, s * gap / 2, 0) * parts[f"{k}_{n}"]
    about = Pos(G_X, 0, 0) * Rot(0, 0, turn) * Pos(-G_X, 0, 0)
    return {**out, "pinion": about * parts["pinion"], "horn7": about * parts["horn7"]}


def frames(q):
    """World placement of every link: the kinematics of firmware/components/arm_core/kinematics.cpp."""
    d = [degrees(v) for v in q]
    f = {"base": Pos(0, 0, 0)}
    f["turret"] = Rot(0, 0, d[0]) * Pos(0, 0, L1)
    f["upper"] = f["turret"] * Rot(0, -d[1], 0)
    f["forearm"] = f["upper"] * Pos(L2, 0, 0) * Rot(0, -d[2], 0)
    f["carrier"] = f["forearm"] * Rot(d[3], 0, 0)
    f["tool"] = f["carrier"] * Pos(L3, 0, 0) * Rot(0, -d[4], 0)
    f["grip"] = f["tool"] * Rot(d[5], 0, 0)
    return f


# ------------------------------------------------------------------ checks
MASS = {"servo1": p.SERVOS["MG996R"].mass, "servo2": p.SERVOS["DS3235"].mass, "servo3": p.SERVOS["DS3235"].mass, "servo4": p.SERVOS["MG996R"].mass,
        "servo5": p.SERVOS["MG996R"].mass, "servo6": p.SERVOS["MG90S"].mass, "servo7": p.SERVOS["MG90S"].mass,
        "608": 0.012, "6804": 0.018, "6809": 0.040, "horn6": 0.001, "horn7": 0.001, "touch_l": 0.0004, "touch_r": 0.0004, "magnet_l": 0.00003, "magnet_r": 0.00003}
SCREWS = {"turret": 0.010, "upper": 0.013, "forearm": 0.012, "carrier": 0.013, "tool": 0.008, "grip": 0.005}      # screws, inserts, horns, cable


def volume(s):
    return sum(q.volume for q in s.solids()) if s else 0.0


def overlap(a, b):
    ba, bb = a.bounding_box(), b.bounding_box()
    if any(getattr(ba.min, k) > getattr(bb.max, k) or getattr(bb.min, k) > getattr(ba.max, k) for k in "XYZ"):
        return 0.0
    return volume(a & b)


# parts that are meant to share volume: the plastic horn sits in its recess, screws are not modelled
def inside(parts, limit=1.0):
    n = list(parts)
    return [f"{a} and {b} overlap by {v:.1f} mm3" for i, a in enumerate(n) for b in n[i + 1:] if (v := overlap(parts[a], parts[b])) > limit]


def mass(link, parts):
    """Mass and centre along X; X of the turret is not used."""
    m = mx = 0.0
    for n, s in parts.items():
        w = MASS.get(n) or volume(s) * PETG
        m, mx = m + w, mx + w * s.center().X
    extra = SCREWS.get(link, 0)
    return m + extra, mx / m


def neighbours(ln):
    """(pose, link, link): every joint over its stroke, then the links next but one in folded poses."""
    order, jobs = list(ln), []
    for i, j in enumerate(p.JOINTS):
        for k in range(5):
            q = [0.0] * 6
            q[i] = j.lo + (j.hi - j.lo) * k / 4
            jobs.append((q, order[i], order[i + 1]))
    r = radians
    jobs += [([0, 0, r(a), 0, 0, 0], "turret", "forearm") for a in (-90, -45, 45, 90)]
    jobs += [([0, 0, r(a), r(b), 0, 0], "upper", "carrier") for a in (-90, 90) for b in (0, 90)]
    jobs += [([0, 0, 0, r(b), r(a), 0], "forearm", link) for a in (-90, -45, 45, 90) for b in (0, 90) for link in ("tool", "grip")]
    return jobs


def clash(job):
    """Overlaps inside one link (its name), inside the gripper at a gap (a float) or between two links in a pose."""
    if isinstance(job, float):
        return [f"grip {job}: {t}" for t in inside(grip_at(LINKS["grip"], job))]
    if isinstance(job, str):
        return [f"{job}: {t}" for t in inside(LINKS[job])]
    q, a, b = job
    f = frames(q)
    rel = f[a].inverse() * f[b]
    pa, pb = (grip_at(LINKS[n], 25.0) if n == "grip" else LINKS[n] for n in (a, b))
    moved = {n: rel * s for n, s in pb.items()}
    tag = " ".join(f"{degrees(v):.0f}" for v in q)
    return [f"q = {tag}: {a}/{na} and {b}/{nb} overlap by {v:.1f} mm3" for na, sa in pa.items() for nb, sb in moved.items() if (v := overlap(sa, sb)) > 1.0]


# way out of every servo from its own link, before the next link and the screws are there
WAY_OUT = {"servo1": (0, 0, -1), "servo2": (0, 1, 0), "servo3": (0, 1, 0), "servo4": (-1, 0, 0), "servo5": (0, 1, 0), "servo6": (-1, 0, 0), "servo7": (0, 0, 1)}


def stuck(parts):
    """A servo has to come out along its shaft or back, and so do the screws of its ears."""
    out = []
    for n, way in WAY_OUT.items():
        if n in parts:
            for step in range(3, 54, 3):                                   # shorter than an ear and the thinnest wall together
                moved = Pos(*(step * v for v in way)) * parts[n]
                out += [f"{n} hits {k} on its way out, {step} mm: {v:.0f} mm3" for k, s in parts.items()
                        if k not in MASS and k not in ("pinion", "tray") and (v := overlap(s, moved)) > 1.0]
    return out


LINKS = {}


def main():
    bad = []
    LINKS.update(links())
    ln = LINKS
    for name, parts in ln.items():
        for k, s in parts.items():
            if len(s.solids()) != 1:
                bad.append(f"{name}/{k} is in {len(s.solids())} pieces: {[round(q.volume) for q in s.solids()]}")
        bad += stuck(parts)
    jobs = [n for n in ln if n != "grip"] + [0.0, 6.0, 12.5, 20.0, 25.0] + neighbours(ln)
    for job in jobs:                                     # one process: a forked worker hangs in the threads of OCCT
        bad += clash(job)

    want = {"turret": (p.M_TURRET, None), "upper": p.UPPER, "forearm": p.FOREARM, "carrier": p.CARRIER, "tool": p.TOOL, "grip": p.GRIP}
    print("| link | mass, g | centre along X, mm | params.py |\n|---|---|---|---|")
    for n, (m0, x0) in want.items():
        m, x = mass(n, ln[n])
        print(f"| {n} | {m * 1000:.0f} | {x:.0f} | {m0 * 1000:.0f} / {'-' if x0 is None else round(x0 * 1000)} |")
        if abs(m - m0) > max(0.05 * m0, 0.004) or x0 is not None and abs(x - x0 * 1000) > 3:
            bad.append(f"params.py: {n} is {m:.3f} kg at {x / 1000:.3f} m")
    m, _ = mass("base", ln["base"])
    printed = sum(volume(s) * PETG for q in ln.values() for n, s in q.items() if n not in MASS)
    print(f"\nbase with tray and servo {m * 1000:.0f} g, all printed parts {printed * 1000:.0f} g of PETG")

    print("\n".join(bad) or "fits: ok")
    if "--check" not in sys.argv:
        out = HERE / "build"
        out.mkdir(exist_ok=True)
        for n, q in ln.items():
            for k, s in q.items():
                export_stl(s, str(out / f"{n}-{k}.stl"))
        (out / "volumes.json").write_text(json.dumps({f"{n}/{k}": round(s.volume, 2) for n, q in ln.items() for k, s in q.items()}, indent=1))
        f = frames([0.0] * 6)
        export_step(Compound(children=[f[n] * s for n, c in ln.items() for s in (grip_at(c, 25.0) if n == "grip" else c).values()]), str(out / "assembly.step"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
