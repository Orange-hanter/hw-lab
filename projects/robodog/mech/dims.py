"""Mechanical dimensions shared by the two CAD models: mech/build.py (checks) and cad/ (SolidCraft). Units: mm.

Actuator axis = Z, z = 0 at the plate it is bolted to, output face at z = ACT_L. Dimensions marked "motor"
are the generic 5010 and must be measured on the delivered motor (docs/open-questions.md).
"""
import sys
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
BAY = (184.0, 84.0, 42.0, 1.2)                   # battery bay on one side of the spine: L, H, depth, wall
BAY_HOLES = [(x, y) for x in (-86, 0, 86) for y in (-37, 37)]
KNEE_BRG, KNEE_T = (5.0, 16.0, 5.0), 14.0        # 625ZZ, two per knee; depth of the knee boss
KNEE_MID = sum(p.KNEE_RANGE) / 2
