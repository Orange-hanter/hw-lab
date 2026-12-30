"""Robodog rev A: every dimension, mass and motor constant in one place.

Read by sim/ (MJCF, loads), mech/ (CAD) and gen_params.py (C header for the firmware).
Units: m, kg, s, N, rad, ohm, unless the name says otherwise. Where a number comes from: docs/calculations.md.
"""
from math import pi, sqrt

G = 9.81

# ---------------------------------------------------------------- geometry
HIP_X = 0.130            # hip axis to body centre, along
HIP_Y = 0.1350           # foot to body centre, across = half spine + 2 actuators + thigh + half shank (mech/)
L1 = 0.120               # thigh: hip axis to knee axis
L2 = 0.120               # shank: knee axis to foot centre
FOOT_R = 0.012
ACT_L, ACT_R = 0.061, 0.036       # actuator: length, outer radius
SPINE = (0.330, 0.003, 0.090)     # one flat plate, hip actuators bolted to both sides
STAND_H = 0.204          # hip axis above ground when standing
# joint limits: hip 0 = thigh straight down, + = knee backwards; knee 0 = straight leg
HIP_RANGE = (-0.6, 1.7)
KNEE_RANGE = (-2.55, -0.45)

# ---------------------------------------------------------------- motor: generic 5010 360KV 12N14P
KV = 360.0               # rpm/V
POLE_PAIRS = 7
R_LL = 0.13              # line-to-line; RCTimer listing 127 mohm, measure on the first motor
MOTOR_M = 0.092
ROTOR_J = 2.3e-5         # 45 g ring at r = 22.5 mm
FLUX = 60 / (sqrt(3) * 2 * pi * KV * POLE_PAIRS)       # Wb, phase amplitude
KT = 1.5 * POLE_PAIRS * FLUX                           # N*m per A of q-axis (phase peak) current
R_PH = R_LL / 2

# ---------------------------------------------------------------- gearbox: one planetary stage, printed
Z_SUN, Z_PLANET, Z_RING, N_PLANETS = 12, 33, 78, 3
MODULE_MM = 0.8
PRESSURE_DEG = 25.0      # 12-tooth sun without undercut
FACE_MM = 10.0
RATIO = 1 + Z_RING / Z_SUN                             # ring fixed, carrier out
GEAR_EFF = 0.85          # assumption for printed spur gears, measure on the bench

# ---------------------------------------------------------------- drive limits
VBAT_NOM, VBAT_MIN, VBAT_MAX = 11.1, 9.9, 12.6         # 3S: the gate driver runs straight from the battery
BAT_WH = 11.1 * 2.2
I_PEAK = 18.0            # A, q-axis, firmware limit
I_CONT = 7.0             # A, q-axis, assumption until the thermal test
I_SHORT = 12.0           # A, q-axis rms below a minute: turning on the spot, climbing
TAU_PEAK = I_PEAK * KT * RATIO * GEAR_EFF
TAU_CONT = I_CONT * KT * RATIO * GEAR_EFF

# ---------------------------------------------------------------- masses
# checked against the CAD volumes by mech/build.py
M_ACT = 0.275                      # motor, gearbox, bearings, screws, joint board
M_THIGH_LINK = 0.088               # thigh, crank, rod
M_SHANK = 0.032                    # shank, foot
M_BATTERY = 0.190
M_FRAME = 0.257                    # spine, battery bay, screws, bumpers of the hips
M_ELEC = 0.120                     # brain, wiring, switch, connectors
M_BODY = 4 * M_ACT + M_BATTERY + M_FRAME + M_ELEC
M_TOTAL = M_BODY + 4 * (M_ACT + M_THIGH_LINK + M_SHANK)

# ---------------------------------------------------------------- control
CTRL_HZ = 250            # brain loop = CAN command rate
LEGS = ("FL", "FR", "RL", "RR")
LEG_XY = ((HIP_X, HIP_Y), (HIP_X, -HIP_Y), (-HIP_X, HIP_Y), (-HIP_X, -HIP_Y))
