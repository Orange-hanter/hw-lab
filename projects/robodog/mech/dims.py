"""Mechanical dimensions shared by the two CAD models: mech/build.py (checks) and cad/ (SolidCraft). Units: mm.

Actuator axis = Z, z = 0 at the plate it is bolted to, output face at z = ACT_L. Dimensions marked "motor"
are the generic 5010 and must be measured on the delivered motor (docs/open-questions.md).
"""
import sys
from math import asin, cos, pi, radians, sin, tan
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import params as p  # noqa: E402

FIT = 0.15                       # radial clearance of printed bearing seats and spigots
BACKLASH = 0.12                  # tooth thinning per gear at the pitch circle
M = p.MODULE_MM
CD = M * (p.Z_SUN + p.Z_PLANET) / 2              # sun-planet centre distance

# ---- actuator stack along z
MOTOR_D, MOTOR_H = 50.0, 26.0                    # motor
MOTOR_HOLES = (19.0, 25.0)                       # motor: M3 on a 19 or 25 mm circle, slots fit both
ROTOR_HOLES = 12.0                               # motor: 4 x M3 on the bell
SHAFT_D = 4.0                                    # motor
FLOOR = 3.0                                      # cover floor
Z_CAN = FLOOR + 6.0                              # 6 mm for the joint board
Z_MOTOR = Z_CAN + 3.0
Z_HUB = Z_MOTOR + MOTOR_H                        # hub on the bell, countersunk screws below the teeth
HUB_D, HUB_T = 22.0, 3.0
Z_SUN = Z_HUB + HUB_T                            # sun sits on the hub, its cross key goes into it
KEY_L, KEY_W, KEY_H = 18.0, 1.7, 2.7             # cross key: tip to tip, width, depth
Z_RING = Z_SUN + 0.5
Z_GEAR = Z_RING + 0.5
Z_CARRIER = Z_GEAR + p.FACE_MM + 0.3
Z_BRG = Z_CARRIER + 1.0
Z_TOP = p.ACT_L * 1000 - 0.5                     # housing ends 0.5 below the output face
BRG = (45.0, 58.0, 7.0)                          # 6809: bore, outside, width
assert Z_BRG + BRG[2] <= Z_TOP, f"the bearing stands {Z_BRG + BRG[2] - Z_TOP:.1f} mm out of the ring: raise ACT_L in params.py"
OD, BOLT_R, N_BOLTS = 70.4, 36.0, 4              # 4 x M3 through ring and can into inserts in the cover
BOSS = 9.0
HEAD_D, HEAD_H = 6.2, 3.5                        # sunk M3 heads: the next actuator turns 0.5 mm away
INS_D, INS_H = 4.0, 7.5                          # M3 inserts in the cover, from its top face
FLOOR_R, FLOOR_A = 27.0, 22.5                    # 4 x M3 floor screws into the spine; the opposite side is at -A
PCB_A, PCB_Z = 67.5, 5.4                         # board posts on the same radius, board underside
PIN_D, PIN_L, PLANET_BRG = 3.0, 18.0, (3.0, 8.0, 4.0)   # dowel ISO 8734, two POM bushings per planet
OUT_R = 13.5                                     # 3 x M4 inserts on the output between the planet pins

# ---- leg
CRANK = 25.0                                     # crank and shank lever; rod = thigh length
THIGH_T = 8.0
ROD_T, ROD_BRG = 5.0, (4.0, 13.0, 5.0)           # aluminium rod, 624ZZ in both eyes
ROD_Z = THIGH_T + 1 + 5 + 0.5                    # rod above the crank and the shank
BAY = (184.0, 84.0, 32.0, 1.2)                   # battery bay on one side of the spine: L, H, depth, wall
BATTERY = (106.0, 34.0, 26.0)                    # TODO verify on the delivered pack; its place is BATTERY_AT of params.py, leads to the rear
BAY_HOLES = [(x, y) for x in (-86, 0, 86) for y in (-37, 37)]
KNEE_BRG, KNEE_T = (5.0, 16.0, 5.0), 14.0        # 625ZZ, two per knee; depth of the knee boss
KNEE_MID = sum(p.KNEE_RANGE) / 2

# ---- foot, in its own frame: origin in the middle of the ball, V up along the guide, U across in the plane of the leg, z as in the shank
TILT = p.FOOT_TILT                               # V to the axis of the shank
TRAVEL = p.FOOT_TRAVEL * 1000
BALL_Z = 2.5                                     # middle of the 5 mm shank plate
BLADE_W, BLADE_T, ROOT = 12.0, 5.0, 17.5         # end of the shank: a flat blade from V = 0 up to V = ROOT
GUIDE = 0.15                                     # clearance of the blade in the cap on every side
CAP_R, CAP_TOP = 9.5, 14.0                       # printed cap under the TPU sole
SOLE_TOP = 9.8                                   # sole from the ground to here, the collar of the cap begins at 10
COLLAR_R, BEAD_R, BEAD_V = 11.0, 10.2, (5.5, 7.5)        # bead that holds the sole
SPRING = (0.6, 5.0, 8.0, 4.0)                    # wire, outside, free length, active coils. TODO verify: no stock part found
SPRING_V, SPRING_HOLE = -7.5, 5.7                # seat, hole
SENSOR = (5.5, 4.0, 4.0, 3.0, 2.8)               # TCPT1300X01: across the gap, along it, height, gap, depth of the gap
AXIS_H = 3.0                                     # its optical axis above the board
FOOT_PCB = (10.0, 15.0, 0.8)                     # U, V, thickness
PCB_V0 = 1.0                                     # lower edge of the board
SENSOR_V = 5.0                                   # slit of the sensor
ADJUST = 1.0                                     # the board moves +-ADJUST along V to set the light at no load
LIGHT_Z = BLADE_T + FOOT_PCB[2] + AXIS_H
SHUTTER_T, SHUTTER_SLOPE, SHUTTER_L = 1.2, p.SHUTTER_SLOPE, 6.0     # shutter in the gap: thickness, slant of its edge, length
SHUTTER_V = SENSOR_V - TRAVEL / 2                # here the edge is on the optical axis: half the light at half travel
ROOM = (10.4, 7.0, 6.6, 10.3)                    # sensor room in the cap: width of the board part and its top, of the sensor part and its top
CLAMP_WIRES = (-3.9, -2.1, 2.1, 3.9)            # grooves for the wires, U; three are used
CLAMP_V = (11.6, 16.6)                           # clamp of the board: holds the wires and closes the room
CLAMP_SCREW_V, KEEPER_V = 13.5, 4.0              # M2 into an insert in the blade; M2 in the cap, runs in a slot of the blade
PCB_SLOT = (2.3, CLAMP_SCREW_V - ADJUST - 1.15)  # open slot of the board for that screw: width, lower end
KEEPER_SLOT = (2.2, 3.0)                         # width, depth from the side without the sensor
KEEPER_Z = -3.6                                  # seat of its head; screw M2x6


FOOT_WIRE, FOOT_WIRE_L = 1.8, 76.0               # 3 x 30 AWG silicone, twisted; free length between the ties at the knee
FOOT_TIES = ((-10.8, 35.0, THIGH_T + 1.1), (0.0, -30.0, THIGH_T + 1 + 12 + 1.1))   # knee axis at the origin: rail of the thigh; top of the rib, straight leg


def from_foot(u, v):
    """Foot frame -> shank frame of a left leg."""
    c, s = cos(TILT), sin(TILT)
    return c * u - s * v, -p.L2 * 1000 + s * u + c * v


ANKLE = from_foot(0.0, 20.0)                     # the beam of the shank ends here

# ---- mechanical stops: a TPU bumper takes the load STOP_GAP after the soft limit
STOP_GAP = radians(2.0)
PAD_BASE, PAD_GAP, PAD_SKIN = 1.0, 2.0, 1.0      # hollow bumper: its skin bends into the gap, then the stop is solid
FIN_R, FIN_W, FIN_H = (42.8, 48.8), 10.0, 8.5    # finger on the hip ring: radii, width, height above the ring
HIP_PAD = FIN_W / 2 + PAD_BASE + PAD_GAP + PAD_SKIN      # contact face to the axis plane of the finger
LUG_R, LUG_W, LUG_H = 24.8, 8.0, 7.5             # lug on the crank hub, inside the hole of the thigh
HUB_R, BORE_R = 19.0, 26.5                       # crank hub, hole of the thigh
KNEE_GAP, KNEE_SKIN = 1.8, 0.8
KNEE_PAD = LUG_W / 2 + PAD_BASE + KNEE_GAP + KNEE_SKIN
EAR_R = (20.6, 28.0)                             # ears of the thigh: tip and root (inside the ring of the flange)

# ---- cable to the knee: tie tab on the cover, saddle on the can, both at 0 deg of the actuator
CABLE_D = 6.0                                    # 2 x 18 AWG silicone + CAN, tied
TAB_R, TAB_W = 44.0, 18.0
CABLE_L = 115.0                                  # free length between the two ties
SADDLE_TILT = radians(40)                        # the saddle bends the cable outwards, so the loop never rubs on the ring
SADDLE = [(32.2, 27.0), (35.2, 30.0), (42.0, 30.0 + 6.8 / tan(SADDLE_TILT)), (42.0, Z_RING), (32.2, Z_RING)]      # radius, height
SADDLE_W = 16.0


def on_saddle(h):
    """Point at the height h above the middle of the ramp."""
    (x0, z0), (x1, z1) = SADDLE[1:3]
    return (x0 + x1) / 2 + h * cos(SADDLE_TILT), (z0 + z1) / 2 - h * sin(SADDLE_TILT)


CABLE_START = on_saddle(CABLE_D / 2 + 0.2)
ACT_TURN = pi / 2                                # the wire side of every actuator points away from the ground


def turned_by(a, pts):
    c, s = cos(a), sin(a)
    return [(c * x - s * y, s * x + c * y) for x, y in pts]


def hip_lugs(side):
    """Outlines of the two lugs on the knee actuator's cover, in its frame. The finger is at 180 deg of the hip actuator;
    side = 1 for the left legs. Each lug face lies flat on the bumper at its end of the stroke."""
    out = []
    for q, v in ((p.HIP_RANGE[1] + STOP_GAP, -1), (p.HIP_RANGE[0] - STOP_GAP, 1)):
        f = HIP_PAD
        face = [(32.3, f), (FIN_R[1], f), (FIN_R[1], f + 6), (27.3, f + 11)]                   # radial, tangential
        out.append(turned_by(pi - side * q, [(u, side * v * w) for u, w in face]))
    return out


def knee_ears():
    """Outlines of the two ears in the hole of the thigh. The lug of a left crank swings about 180 deg, of a right one about 0."""
    a = (p.KNEE_RANGE[1] - p.KNEE_RANGE[0]) / 2 + STOP_GAP
    tip, root = (pi - a - asin(KNEE_PAD / r) - pi / 2 for r in EAR_R)
    one = [(r * cos(pi / 2 + q), r * sin(pi / 2 + q)) for r, q in ((EAR_R[0], -tip), (EAR_R[1], -root), (EAR_R[1], root), (EAR_R[0], tip))]
    return [one, [(-x, -y) for x, y in one]]

# ---- test bench for one actuator: the lever presses on a kitchen scale
BENCH_H = 75.0                                   # axis above the base
LEVER, LEVER_T, NOSE = 100.0, 5.0, 8.0           # axis to the centre of the round nose, thickness, radius of the nose
PLATE = (80.0, 115.0, 3.0)                       # width, height, thickness; its lower edge stands on the base
BASE = (-70.0, 230.0, -75.0, 165.0, 15.0)        # x0, x1, y0, y1, thickness
SCALE = (160.0, 200.0, 25.0)                     # TODO verify: envelope of the scale that is bought, along the lever, across, height
GUSSET_X, GUSSET_Z = 26.0, (14.0, 32.0)          # gussets: distance from the middle, screws above the base

# ---- power board and module deck. World frame: X forward, Y left, Z up, hip axes at Z = 0. The bay is at Y < 0, the boards are at Y > 0
BRAIN_X = 25.0                                   # middle of the brain plate
POWER_PCB = (60.0, 66.0, 1.6)                    # W, H, thickness
POWER_AT = (-33.0, 31.0)                         # X, Z of its upper left corner, seen from outside: board x runs to -X, board y down
POWER_HOLES = [(x, y) for y in (3.5, 62.5) for x in (3.5, 56.5)]                # board frame
POWER_Y = 8.0                                    # standoffs
PLUG = (33.6, 17.4, 8.0)                         # module connector: middle along the board, width and height of the plug


def on_power(x, y):
    """Point of the board -> X, Z of the robot."""
    return POWER_AT[0] - x, POWER_AT[1] - y


DECK = (180.0, 104.0, 3.0)                       # X, Y, thickness; it stands on the edge of the spine
DECK_Z = p.SPINE[2] * 500                        # its underside
DECK_TOP = DECK_Z + DECK[2]
FLANGE = (4.0, 32.0)                             # thickness, lower edge: under the three upper screws of the bay
RIBS = (78.0, 43.0, 7.0, -46.0, -79.0)           # ribs between flange and deck, X
RIB_T = 3.0
OPENING = (-77.0, -56.0, 9.0, 24.0)              # cable of the module: X0, X1, Y0, Y1
GRID = [(x, y) for x in range(-80, 81, 20) for y in (-30, -10, 10, 30) if not (x in (-60, -80) and y == 10)]     # M3 inserts
GRID_BOSS = (8.0, 5.5)                           # diameter, height from the top of the deck; insert M3 x 4
RELIEF = [(x, y) for x in range(-70, 71, 20) for y in (-20, 20) if y < 0 or all(abs(x - r) > 8.5 for r in RIBS) and not -87 < x < -46]
BAY_REST = (-29.5, -27.0, 80.0)                  # rib that stands on the bay: Y0, Y1, half length
RIDGE = (0.2, 3.0, 42.5, 80.0)                   # holds the other face of the spine above the bay: gap, thickness, lower edge, half length
EAR = (-47.5, 8.5, 76.0)                         # place of the controls: X0, X1, outer Y
ESTOP, ROCKER = (-8.0, 64.0, 16.2), (-34.0, 64.0, 13.5, 8.8)                    # X, Y, hole. TODO verify on the delivered switches
RAIL = (-82.0, 82.0, 45.4, 50.0)                 # X0, X1, Y inside, Y outside
RAIL_SCREWS = (-72.0, 0.0, 72.0)
TRAY = (-78.0, 86.0, 45.0, 3.0, 3.0)             # X0, X1, half width, thickness of the sheet, height of the runners
TRAY_Z = DECK_TOP + TRAY[4]                      # underside of the sheet: room for the heads of M3 screws
RUNNER = 5.0
LIPS, LIP = (-50.0, 50.0), (14.0, 4.4, 2.7)      # X of the lips; length, overhang, thickness
LIP_Z = TRAY_Z + TRAY[3] + 0.3
TRAY_SHIFT = 16.0                                # the tray goes down this much ahead and slides back under the lips
TRAY_LOCK = (80.0, 10.0)                         # thumb screw M3 into an insert of the grid
MARK = (0.8, 0.4)                                # groove around the place for the centre of mass of a module: width, depth
TRAY_WINDOW = (-77.0, -52.0, 7.0, 26.0)

# ---- head for a lidar and a camera, on the upper edge of the spine ahead of the tray; world frame
SPINE_TOP = p.SPINE[2] * 500
HEAD_X = (105.0, 160.0)                          # the tray comes out 16 mm ahead, to X 102
HEAD_HOLES = ((112.0, 41.0), (150.0, 41.0))      # M3 through the spine: X, Z
CHEEK = (0.15, 3.0, 37.0)                        # two cheeks on the spine: gap, thickness, lower edge
CHEEK_GAP = (1000 * p.HIP_X - TAB_W / 2 - 1.2, 1000 * p.HIP_X + TAB_W / 2 + 1.2)       # X without cheeks: the tie tabs of the hip covers stand there up to TAB_R
HEAD_PLATE = (28.0, 67.0, 3.0)                   # half width between the cable loops of the front legs, underside, thickness
HEAD_TOP = HEAD_PLATE[1] + HEAD_PLATE[2]         # the lidars look over the loops: their windows begin 23 mm above
HEAD_BRACES, BRACE_T = (109.0, 134.0), 2.4       # ribs across, X
LIDAR_X = 132.0                                  # axis of the lidar
LD19 = ((-8.53, 23.4), (-8.53, -23.4), (23.39, 0.0))     # STL-19P / LD19 / D500: 3 screws M2.5, from the axis; the connector looks back
LD19_BODY = (38.6, 35.29, 22.2, 35.0, 27.2)      # square base, turret, height of the base, height, beam
C1 = [(x, y) for x in (-21.5, 21.5) for y in (-21.5, 21.5)]      # RPLIDAR C1: 4 x M2.5, at most 4 mm deep
C1_BODY = (55.6, 50.0, 23.1, 41.3, 29.8)         # the turret is scaled from the drawing
LIDAR_HOLE, WIRE_HOLE = 2.8, (114.0, 12.0)       # slot for the plug of the lidar: X, diameter
FACE = (160.0, 3.0, 24.0, 46.0)                  # front wall: X, thickness, half width, lower edge
FACE_WINDOW = (15.0, 50.0, 64.0)                 # half width, Z0, Z1
MASK_SCREWS = [(y, z) for y in (-20.0, 20.0) for z in (50.0, 64.0)]      # M2 into the wall
MASK = (24.0, 46.0, 69.5, 2.0)                   # half width, Z0, Z1, thickness
MASK_EYE = (6.0, 52.5, 61.5)                     # window of the camera: half width, Z0, Z1
MASK_SLOTS = (5.0, 14.0, 2.3, (50.75, 63.25))    # slots for M2 on both sides: Y0, Y1, width, rows 12.5 mm apart

# ---- cheek pouches: a bag on each side, hangs in two slots of the deck. Left one, world frame; the right one is its mirror image
SIDE = (12.0, 78.0, 57.0, 37.0)                  # the deck is wider here: X0, X1, outer Y; lower edge of its rim: the tongues and the back of the bag hold it from both sides
BAG = (12.0, 78.0, 57.3, 108.0, -40.0, 51.2, 1.2)        # X0, X1, Y0, Y1, Z0, Z1, wall. Ahead of the STOP button, behind the front actuators, inside the thighs
BAG_ROUND, BAG_SLOPE = 12.0, 24.0                # outer corners, chamfer of the bottom
HOOKS = ((16.0, 30.0), (52.0, 66.0))             # X of the two tongues
HOOK = (50.3, 3.2, 36.0)                         # inner face: against the rail; thickness, lower end
HOOK_SLOT = 0.3                                  # clearance in the deck
BRIDGE = 3.0                                     # lies on the deck, its top is the top of the bag
BAG_BACK = (2.4, 24.0)                           # thicker wall behind the bridge, its lower edge
BAG_LOCK = (41.0, 53.2)                          # M3 x 8 into an insert in the deck
LIP_T = 1.4                                      # elastic mouth, TPU
LIP_POSTS = ((17.5, 62.5), (72.5, 62.5), (21.5, 98.5), (68.5, 98.5))     # M2 x 6 into the posts
LIP_CUT = (6.0, 84.0, 64.5, 103.0, 0.6)          # mouth: margin in X, the long slit, ends of the cross cuts, width
STRAP = (22.0, 68.0, 12.0, 3.0, (-14.0, 14.0))   # slots for the band that pulls the load to the robot: X, X, height, width, Z
POUCH_L = 0.25                                   # litres inside, checked by mech/build.py
KNEE_SWEEP = 49.0                                # everything that turns with the knee actuator stays inside this radius


def mark():
    """Grooves on top of the tray: X0, X1, Y0, Y1."""
    (x0, x1), y, w = [1000 * v for v in p.PAYLOAD_X], 1000 * p.PAYLOAD_Y, MARK[0] / 2
    return [(x0 - w, x1 + w, s * y - w, s * y + w) for s in (-1, 1)] + [(x - w, x + w, -y, y) for x in (x0, x1)]


def cuts():
    """X of the cross cuts of the mouth."""
    return [BAG[0] + LIP_CUT[0] + 9.0 * i for i in range(1, 6)]
