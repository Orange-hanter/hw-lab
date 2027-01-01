"""Mechanical dimensions shared by the two CAD models: mech/build.py (checks) and cad/ (SolidCraft). Units: mm.

Every link has its own frame: its joint axis at the origin, X along the arm, Y left, Z up when q = 0. The shoulder, the
elbow and the wrist pitch are one and the same node: the servo sits in the inner link, its horn drives the +Y cheek of the
next link, a 608 behind the servo carries the other cheek. Dimensions marked "servo" are from datasheet drawings and
must be measured on the delivered parts (docs/open-questions.md).
"""
import sys
from math import cos, radians, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import params as p  # noqa: E402

L1, L2, L3, L4 = (v * 1000 for v in (p.L1, p.L2, p.L3, p.L4))
FIT = 0.1                        # radial clearance of printed bearing seats

# ---- servo frame: shaft = Z, outer face of the horn at z = 0, case towards -Z, its long side towards -X
STD = dict(case=(40.7, 20.0), off=10.2, bottom=-45.5, top=-5.1, ears=(-17.8, -15.3), ear_l=54.5, holes=(49.5, 10.0), hole=4.4)      # servo
MICRO = dict(case=(22.8, 12.2), off=5.9, bottom=-35.5, top=-12.5, ears=(-17.0, -14.5), ear_l=32.5, holes=(27.8, 0.0), hole=2.0,      # servo
             tower=(11.8, -6.5))                                          # tower around the shaft: diameter, top
HORN = dict(d=20.0, t=2.5, hub=9.0, pcd=14.0)       # servo: aluminium disc horn 25T, 4 x M3 threads
CROSS = dict(l=32.0, w=6.0, t=2.0, hub=8.0)         # servo: plastic double arm horn of the MG90S
GAP = 0.25                       # case to the edge of its window, per side

# ---- bearings: bore, outside, width
B608, B6804, B6809 = (8.0, 22.0, 7.0), (20.0, 32.0, 7.0), (45.0, 58.0, 7.0)

# ---- the common joint node, along Y
Y_HORN = 27.5                    # horn face = inner face of the driven cheek
CHEEK = 4.0
Y_EARS = Y_HORN + STD["ears"][0]                  # ears rest on the servo wall from the +Y side
WALL = 5.0                       # servo wall under the ears
Y_BRG = (-26.5, -18.5)           # idler wall with the 608, 1 mm lip on the outside
R_CHEEK, R_IDLER = 13.0, 14.0
NOSE, NOSE_Z = 18.6, 8.0         # front end of the servo wall and where its corners are cut: stays inside R_CLEAR
WALL_Z = 13.0                    # half height of the servo wall
R_CLEAR = 21.5                   # nothing of the next link comes closer to the axis between the cheeks
INS3 = (4.0, 6.5)                # hole for an M3 insert
PIN = dict(d=8.0, flange=22.0, t=3.0, pcd=15.0)      # printed idler pin, 3 x M3

# ---- base and turret, along Z
Z_HORN1 = 48.5                   # base servo stands on the table side of the base, 3 mm above the table
Z_BRG1 = (46.0, 53.0)
BASE = (100.0, 53.0, 3.0)        # side, height, wall
LUG = (54.0, 18.0, 5.0, 5.5)     # table lugs: position, diameter, thickness, hole
TURRET = (53.5, 58.0, -42.0, 24.0, -33.0, 26.0)      # floor of the turret: z0, z1, x0, x1, y0, y1
BOARD = (110.0, 80.0)            # controller board envelope, the layout has to fit it
BOARD_HOLES = (102.0, 72.0)

# ---- upper arm
WEB2 = (59.0, 73.5)              # web between the outer cheeks and the elbow node

# ---- forearm: roll servo along X
X_HORN4 = 68.5                   # its bottom is at 23 mm, just outside R_CLEAR
X_EARS4 = X_HORN4 + STD["ears"][1]                # the plate is in front of the ears, the servo goes in from behind
PLATE4 = 5.5
WING4 = 64.0                     # the plate goes on to here beside the servo: it is twisted by the driven cheek, mech/strength.py
X_BRG4 = (X_HORN4, X_HORN4 + 7.0)
HOUSE4 = 38.0

# ---- wrist carrier
X_BACK = (76.0, 83.0)            # back plate behind the pitch servo

# ---- tool housing: roll servo of the gripper along X
T_CHEEK = 3.0
X_HORN6 = 57.5
X_EARS6 = X_HORN6 + MICRO["ears"][1]
X_BRG6 = (47.0, 54.0)

# ---- gripper, frame of the tool
PALM = (54.5, 58.5)
G_M, G_Z, G_FACE = 1.0, 20, 8.0  # rack and pinion
G_X = 74.5                       # pinion axis
RACK_BACK = 3.0                  # rack body behind the root line
G_Y0 = -4.0                      # lower face of racks and pinion; the servo is above
FLOOR_G = 3.0
JAW_T, JAW_W, PAD_T = 4.0, 14.0, 2.8
RAIL = (89.2, 92.2)              # front guide of the front rack
FINGER = (93.0, 117.0)
PAD_C = L4                       # middle of the pads

# ---- tactile pads: a round island on a thin membrane, a magnet under it, a Hall sensor on a board behind: mech/touch.py
TOUCH = dict(island=6.0, cavity=14.0, skin=0.4, proud=0.7, moat=0.5,      # diameters; membrane; the island stands out of the rim by its
             # whole travel; depth of the membrane under the face of the rim, in the middle of the pad: more tilt under shear
             magnet=(2.0, 1.0), board=(14.0, 10.0, 0.8), fit=0.2)           # axial NdFeB disc; board along X, along Z, thickness
CHIP = (1.45, 1.20, 0.73)        # TMAG5273, SOT-23-6: tallest, usual height over the board, Hall element under its top
BOARD_Y = 5.9                    # front face of the board
TOUCH_Z0 = BOARD_Y - CHIP[1] + CHIP[2] - PAD_T                  # magnet to the Hall element, pad at rest

# ---- wiring: one bundle outside the idler side (-Y), every servo keeps its own three wires
WIRE_D = 1.3                     # wire of a servo lead, 22 AWG, assumption: measure
SADDLE = (6.0, 10.0, 3.5)        # tie saddle: along the cable, across it, height; the tie is up to 3 mm wide
TIE = (3.2, 1.8)                 # tunnel for the tie


TOUCH_WIRE = (4, 0.8)            # of the tactile fingers: number, diameter; 30 AWG in silicone, assumption: measure


def bundle(servos):
    """Diameter of the round bundle of so many servo leads and the cable of the tactile fingers; 0: this cable alone."""
    return 1.15 * (3 * servos * WIRE_D ** 2 + TOUCH_WIRE[0] * TOUCH_WIRE[1] ** 2) ** 0.5


# saddles: link -> [(point on the face, normal, direction of the cable towards the gripper)], link frames
SHOULDER_DIR = 35.0              # middle of the shoulder travel: the cable comes to the axis from the opposite side
CLAMPS = {
    "base": [((-BASE[0] / 2, 0, 45.0), "-x", 135.0)],
    "turret": [((-42.0, 0, -22.0), "-x", -90.0), ((-29 * cos(radians(SHOULDER_DIR)), Y_BRG[0], -29 * sin(radians(SHOULDER_DIR))), "-y", SHOULDER_DIR)],
    "upper": [((27.0, -Y_HORN - CHEEK, 0), "-y", 0.0), ((55.0, -Y_HORN - CHEEK, 0), "-y", 0.0)],
    "forearm": [((27.0, -Y_HORN - CHEEK, 0), "-y", 0.0), ((50.0, -Y_HORN - CHEEK, 0), "-y", 0.0)],
    "carrier": [((91.0, Y_BRG[0], 0), "-y", 0.0)],
    "tool": [((27.0, -Y_HORN - T_CHEEK, 0), "-y", 0.0)],
    "grip": [((57.5, -22.0, 10.5), "-y", 90.0), ((86.5, 16.0, G_Y0 + G_FACE + 0.3 + FLOOR_G), "+z", 0.0), ((86.5, -16.0, G_Y0 + G_FACE + 0.3 + FLOOR_G), "+z", 0.0)],
}
BEND_MIN = 8.0                   # bend of a loop that moves: 6 x the wire
LOOPS = (110.0, 70.0, 85.0, 80.0, 70.0, 85.0)        # between the ties of every joint, along the cable: mech/harness.py
JAW_LOOP, JAW_BEND = 45.0, 5.0   # cable of a finger: from its tie on the palm to the top of the finger; 6 x its wire
FINGER_IN = (PAD_C, 4.4, 9.0)    # where it goes in, left finger, closed
LOOP_TOL = 5.0                   # by hand, with a ruler
LEAD_ENDS = (120.0, 80.0)        # of every lead: board to the tie on the base, last tie to the servo with its plug; assumption


def lead(k):
    """Length of the lead of servo k, 1 the shoulder ... 6 the gripper: along the arm from the tie on the base to its last tie, and to cut."""
    runs = sum(abs(a - b) for link in ("turret", "upper", "forearm")[:k - 1]
               for a, b in zip(CLAMPS[link][0][0], CLAMPS[link][1][0]))
    way = sum(LOOPS[:k]) + runs
    return way, 10 * -int(-(way + sum(LEAD_ENDS)) // 10)


TOUCH_LEAD = 10 * -int(-(lead(6)[0] + LEAD_ENDS[0]) // 10)                          # cable of the fingers: board to the last tie of the arm,
JAW_LEADS = tuple(10 * -int(-(way + JAW_LOOP + 15) // 10) for way in (75, 110))     # from there over the palm into the left and the right finger
