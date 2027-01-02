"""Robodog rev A: every dimension, mass and motor constant in one place.

Read by sim/ (MJCF, loads), mech/ (CAD) and gen_params.py (C header for the firmware).
Units: m, kg, s, N, rad, ohm, unless the name says otherwise. Where a number comes from: docs/calculations.md.
"""
from math import acos, pi, sqrt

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

# ---------------------------------------------------------------- foot: a cap on a spring, an optical sensor sees its travel
FOOT_TILT = acos((STAND_H - FOOT_R) / (L1 + L2))       # cap slides along this line, vertical when the robot stands; to the shank
FOOT_TRAVEL = 0.002      # then a hard stop takes the load
FOOT_K = 3900.0          # N/m, mech/foot.py
FOOT_PRELOAD = 2.0       # N
# TCPT1300X01 datasheet, figure 13: share of the light against the depth of the shutter below the optical axis, mm
OPTO_CURVE = ((-0.50, 1.0), (-0.40, 0.997), (-0.35, 0.994), (-0.30, 0.981), (-0.25, 0.961), (-0.20, 0.931), (-0.15, 0.875),
              (-0.10, 0.770), (-0.05, 0.631), (0.00, 0.490), (0.05, 0.349), (0.10, 0.244), (0.15, 0.158), (0.20, 0.110),
              (0.25, 0.081), (0.30, 0.060), (0.35, 0.045), (0.40, 0.032), (0.50, 0.016), (0.60, 0.006), (1.00, 0.004))
SHUTTER_SLOPE = 0.25     # mm of depth per mm of travel: the edge of the shutter is slanted


def light(travel_mm, offset_mm=0.0):
    """Share of the full light; the board is set so that half the light passes at half the travel."""
    s = SHUTTER_SLOPE * (travel_mm - FOOT_TRAVEL * 500) + offset_mm
    for (a, u), (b, v) in zip(OPTO_CURVE, OPTO_CURVE[1:]):
        if s <= b:
            return u + (v - u) * max(0.0, s - a) / (b - a)
    return OPTO_CURVE[-1][1]


FOOT_ON, FOOT_OFF = 0.5, 0.3                           # mm of travel: contact begins, ends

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
R_BATTERY = 0.030                                      # pack with wires and connector, assumption until the bench
R_SHUNT = 0.005                                        # R2 of robodog-power
I_PEAK = 18.0            # A, q-axis, firmware limit
I_CONT = 7.0             # A, q-axis, assumption until the thermal test
I_SHORT = 12.0           # A, q-axis rms below a minute: turning on the spot, climbing
TAU_PEAK = I_PEAK * KT * RATIO * GEAR_EFF
TAU_CONT = I_CONT * KT * RATIO * GEAR_EFF

# ---------------------------------------------------------------- masses
# checked against the CAD volumes by mech/build.py
M_ACT = 0.275                      # motor, gearbox, bearings, screws, joint board
M_THIGH_LINK = 0.088               # thigh, crank, rod
M_SHANK = 0.030                    # shank, foot, sensor board
M_CAP = 0.011                      # part of it: slides on the spring
M_BATTERY = 0.190
M_FRAME = 0.257                    # spine, battery bay, screws, bumpers of the hips
M_ELEC = 0.120                     # brain, wiring, connectors
M_POWER = 0.040                    # power board 32 g, standoffs and screws 8 g
M_SWITCH = 0.025                   # emergency stop and main switch
M_DECK = 0.190                     # module deck with rails, tray, inserts
# centres of mass, m: X forward, Y left, Z up from the middle of the hip axes. FRAME_AT and DECK_AT are checked by mech/build.py
BATTERY_AT = (0.028, -0.0175, 0.0) # the bay is on the right of the spine; as far ahead and as close to the spine as it goes: saves 0.5 A rms
FRAME_AT = (0.0, -0.005, 0.0)
ELEC_AT = (0.005, 0.002, 0.0)      # brain plate 24 g at X 26 mm, wiring taken in the middle
POWER_AT = (-0.062, 0.013, -0.002)
SWITCH_AT = (-0.012, 0.064, 0.049)
DECK_AT = (0.003, 0.003, 0.048)
DECK_TOP = 0.054                   # seat of a module
PAYLOAD_X, PAYLOAD_Y = (0.020, 0.070), 0.0125          # the centre of mass of a module stays in this rectangle of the deck: marked on the tray
PAYLOAD = (0.5, (sum(PAYLOAD_X) / 2, 0.0, 0.090))      # the heaviest module, kg, and its centre of mass; sim/ also runs the corners
# what can be added to the robot, each (kg, centre of mass): not part of M_BODY, sim/ walks with these sets
HEAD = (0.040, (0.137, 0.0, 0.059))                    # neck 24 g, mask, screws, inserts, wires; checked by mech/build.py
LIDARS = {"LD19": (0.047, (0.132, 0.0, 0.086)), "C1": (0.110, (0.132, 0.0, 0.088))}     # datasheets: STL-19P 45 g, RPLIDAR C1 110 g
POUCH = (0.048, (0.045, 0.078, 0.014))                 # empty, the left one; the right one is at -Y
CARGO_AT = (0.045, 0.083, -0.005)                      # middle of the pouch
CARGO_MAX, CARGO_DIFF, CARGO_LEFT = 0.150, 0.050, 0.100          # kg: in one pouch; how much heavier the right one may be (the battery is there); alone in the left one
HEAD_PAYLOAD = 0.35                                    # kg, module on the tray when the head is on


def kit(lidar=None, left=None, right=None, module=None):
    """Point loads of a set: lidar on the head, cargo in the pouches (None = no pouches), module (kg, x, y)."""
    out = [HEAD, LIDARS[lidar]] if lidar else []
    if left is not None:
        for s, kg in ((1, left), (-1, right)):
            out += [(m, (x, s * y, z)) for m, (x, y, z) in (POUCH, (kg, CARGO_AT)) if m]
    return tuple(out + ([(module[0], (*module[1:], PAYLOAD[1][2]))] if module else []))


KITS = {"head": kit("LD19"), "head C1, cargo 150+150 g": kit("C1", CARGO_MAX, CARGO_MAX), "head, cargo 100+150 g": kit("LD19", CARGO_MAX - CARGO_DIFF, CARGO_MAX),
        "head, cargo 100+0 g": kit("LD19", CARGO_LEFT, 0), "pouches, cargo 150+150 g": kit(None, CARGO_MAX, CARGO_MAX),
        "head C1, module 0.35 kg": kit("C1", module=(HEAD_PAYLOAD, PAYLOAD_X[1], -PAYLOAD_Y)), "head, module 0.35 kg": kit("LD19", module=(HEAD_PAYLOAD, PAYLOAD_X[0], -PAYLOAD_Y))}
BODY_PARTS = ((M_FRAME, FRAME_AT), (M_BATTERY, BATTERY_AT), (M_ELEC, ELEC_AT), (M_POWER, POWER_AT), (M_SWITCH, SWITCH_AT), (M_DECK, DECK_AT))
M_BODY = 4 * M_ACT + sum(m for m, _ in BODY_PARTS)
M_TOTAL = M_BODY + 4 * (M_ACT + M_THIGH_LINK + M_SHANK)

# ---------------------------------------------------------------- control
CTRL_HZ = 250            # brain loop = CAN command rate
LEGS = ("FL", "FR", "RL", "RR")
LEG_XY = ((HIP_X, HIP_Y), (HIP_X, -HIP_Y), (-HIP_X, HIP_Y), (-HIP_X, -HIP_Y))
