"""Drill press head rev A: every dimension, rating and constant in one place.

Read by check.py (calculations), cad/ (SolidCraft) and firmware/gen_params.py (C header). Units: mm, N, N*m, s, V, A, ohm,
unless the name says otherwise. Where a number comes from: docs/calculations.md.

MEASURE = depends on the donor drill or on the stand you have. Measure it (docs/measure.md), change it here, rebuild.
Z of the head: 0 is the lower face of the body, up along the spindle.
"""
from math import pi

G = 9.81

# ---------------------------------------------------------------- the stand you have (MEASURE)
NECK_D = 43.0            # Euro neck, the collar of every common drill stand
COLLAR_H = 30.0          # height of the collar of the stand
THROAT = 125.0           # spindle axis to column axis
COLUMN_D = 25.0
COLUMN_TOP = 223.0       # top of the column above the lower face of the body, head raised
STROKE = 60.0
TABLE_GAP = 305.0        # table to the lower face of the body, head raised
BASE = (220.0, 160.0, 18.0)

# ---------------------------------------------------------------- donor drill (MEASURE)
DONOR_CLUTCH = (50.0, 24.0)       # torque ring: diameter, length from the spindle shoulder
DONOR_BOX = (45.0, 46.0)          # gearbox case: diameter, length
DONOR_MOTOR = (37.5, 57.0)        # RS-550: diameter, length
DONOR_TAIL = 10.0                 # terminals and shaft end behind the motor
DONOR_STUB = 17.0                 # length of the 1/2-20 UNF thread of its spindle
DONOR_LUG = (8.0, 3.0)            # ribs on the gearbox case that stop it from turning: width, height
CHUCK = (43.0, 68.0)              # donor chuck: diameter, length with the jaws in
RPM_LOW, RPM_HIGH = 400.0, 1450.0           # no-load speed on the nameplate, gear 1 and 2
V_NAMEPLATE = 18.0

# motor constants: Johnson Electric curve sheet of an 18 V brushed drill motor; for yours see docs/measure.md
R_M = 0.192              # ohm
I0 = 1.853               # A, no load
W0 = 23744 * 2 * pi / 60 # rad/s, no load at 18 V
KE = (18.0 - R_M * I0) / W0      # V*s/rad from the no-load speed, 7.1e-3. The sheet also prints 8.298e-3 N*m/A from the extrapolated stall
                                 # torque; that would give out more power than the back EMF takes in, so the torque is counted with the lower one
J_ROTOR = 6.0e-6         # kg*m2, estimate: 90 g armature, r = 11.5 mm
L_M = 1.0e-4             # H, estimate
GEAR_EFF = 0.80          # planetary, two or three stages, assumption
RATIO = (W0 * 30 / pi / RPM_LOW, W0 * 30 / pi / RPM_HIGH)     # motor to spindle, gear 1 and 2

# ---------------------------------------------------------------- electrics
V_BUS = 24.0             # GST280A24: 24 V +-3 %, 11.67 A, hiccup at 105..135 % of 280 W
P_PSU = 280.0
P_IN_MAX = 250.0         # firmware limit of the power taken from the supply
V_MOTOR_MAX = 20.0       # average motor voltage: a full 5S battery gives 21
V_BUS_MAX = 27.0         # BTS7960 locks out from 27.5
I_PEAK = 25.0            # A, firmware current limit
I_CONT = 12.0            # A, thermal limit
TAU_THERMAL = 60.0       # s, first-order filter of i^2
R_BRAKE = 1.0            # ohm, 50 W, across the motor through the idle contact of K1
PWM_HZ, CTRL_HZ = 20000, 1000
HALL_PPR = 8             # magnets in the ring
DEPTH_SPAN = 75.5        # KTR-75 electrical stroke
T_MOTOR_WARN, T_MOTOR_MAX, T_BRIDGE_MAX = 75.0, 90.0, 85.0
RPM_MIN = 60.0
RPM_MAX = 1500.0         # 93 % of the no-load speed at V_MOTOR_MAX, so that it holds under load
TORQUE_REV_MAX = 6.0     # N*m, reverse, so that the chuck stays on its thread

# ---------------------------------------------------------------- body DP-01, D16T, turned
Z_BRG_LO = 2.0           # lower face of the lower bearing
BRG_LO = (20.0, 37.0, 9.0, 6370.0, 3650.0)       # 6904-2RS (61904): d, D, B, C, C0
BRG_UP = (20.0, 42.0, 12.0, 9950.0, 5000.0)      # 6004-2RS
NECK_TOP = 58.0          # the flange rests on the collar of the stand here
FLANGE = (78.0, 20.0)    # diameter, thickness
Z_BODY = NECK_TOP + FLANGE[1]
BORE = 32.0              # through the neck, shoulder of both outer rings
Z_SEAT_UP = 64.0         # floor of the upper seat
WAVE = (41.5, 36.0, 0.5, 1.5)     # wave washer in the upper seat: D, d, t, working height
Z_BRG_UP = Z_SEAT_UP + WAVE[3]
ROD_PCD, ROD_N = 66.0, 4 # M5 tie rods: body, coupling housing, gearbox clamp

# ---------------------------------------------------------------- spindle DP-02, steel 40X, turned
SHAFT_D = 20.0
NOSE_L = 17.0            # 1/2-20 UNF
Z_FLANGE = -8.0          # the chuck seats here
SP_FLANGE_D = 32.0
SP_LAND_D = 25.0         # touches the inner ring only
Z_SHAFT = 130.0
UNF = (12.7, 11.33, 25.4 / 20)    # 1/2-20: major, minor of the nut, pitch
NOSE_BORE = 5.0          # drill for M6-LH, the chuck screw of the donor

SPACER = (26.0, 4.0)     # DP-04 between the upper bearing and the clamp collar
COLLAR = (40.0, 13.0)    # split clamp collar, bore 20
MAGNETS = (48.0, 9.0)    # DP-05 ring with 8 magnets: diameter, height
MAGNET = (5.0, 3.0)
COUPLING = (40.0, 66.0, 25.0)     # GS19 size jaw coupling: diameter, length, hub
T_COUPLING = 17.0        # N*m, rated, 98 Sh A spider, the lower of the values found
Z_COLLAR = Z_BRG_UP + BRG_UP[2] + SPACER[1]
Z_RING = Z_COLLAR + COLLAR[1] + 0.5
Z_COUPLING = Z_SHAFT - COUPLING[2]
Z_HUB2 = Z_COUPLING + COUPLING[1] - COUPLING[2]

# adapter DP-03: donor thread to a 20 mm journal
ADAPTER_L, ADAPTER_WEB = 30.0, 8.0
Z_DONOR = Z_HUB2 + ADAPTER_L      # spindle shoulder of the donor

# ---------------------------------------------------------------- printed parts, PETG (ASA for the clamp and the cover)
HOUSING_D, HOUSING_ID = 84.0, 54.0
Z_CLAMP = Z_DONOR + DONOR_CLUTCH[1]          # gearbox clamp DP-07 starts where the torque ring ends
CLAMP_H = 44.0
LINER = 1.0              # rubber between the gearbox and the clamp
CLAMP_GAP = 2.0
Z_COVER = Z_CLAMP + CLAMP_H
COVER_T = 2.4
Z_TAIL = Z_DONOR + DONOR_CLUTCH[1] + DONOR_BOX[1] + DONOR_MOTOR[1] + DONOR_TAIL
Z_TOP = Z_TAIL + 8.0 + 3.0
FAN = (40.0, 10.0, 32.0) # size, thickness, hole pitch

# depth sensor KTR-75, rod up, pressed against an arm on the column
KTR = (18.0, 119.0, 79.5)         # section, body, mechanical stroke
KTR_X = -55.5
Z_KTR = 79.0
GUARD_Z, GUARD_H = 14.5, 12.5     # clamp ring of the chuck guard on the neck, between the bearing and the collar
GUARD_R = 56.0
GUARD_LOW = -92.0        # lower edge of the guard

# ---------------------------------------------------------------- control box
BOX = (190.0, 130.0, 80.0)
PCB = (110.0, 90.0, 4.0)          # drill-press-ctl: size, hole inset

# ---------------------------------------------------------------- cutting, for the speed tables
#            name      m/min  feed mm/rev per mm of diameter, specific cutting force N/mm2, largest drill with this head
MATERIALS = (("СТАЛЬ", 20.0, 0.010, 2200.0, 10.0), ("НЕРЖ", 9.0, 0.010, 2800.0, 7.0), ("ЧУГУН", 20.0, 0.014, 1400.0, 10.0),
             ("АЛЮМ", 60.0, 0.015, 800.0, 13.0), ("ЛАТУНЬ", 45.0, 0.015, 900.0, 12.0), ("ПЛАСТ", 35.0, 0.015, 150.0, 13.0),
             ("ДЕРЕВО", 90.0, 0.030, 60.0, 13.0))
DRILL_D = (1.0, 13.0)
#       thread, pitch, tapping torque in steel N*m (firmware limit), rpm
TAPS = ((3, 0.5, 1.0, 250), (4, 0.7, 1.8, 200), (5, 0.8, 2.8, 160), (6, 1.0, 4.0, 130), (8, 1.25, 7.0, 100))
THRUST_MAX = 1000.0      # N along the spindle, what a hand feed gives


def cutting_torque(kc, feed, d):
    """N*m of a twist drill: cutting force kc*f*d/2 at a quarter of the diameter on two lips."""
    return kc * feed * d**3 / 8000


def motor_torque(i):
    return KE * (i - I0)


def spindle_torque(i, gear):
    return motor_torque(i) * RATIO[gear] * GEAR_EFF


def spindle_rpm(v, i, gear):
    return max(0.0, v - R_M * i) / KE / RATIO[gear] * 30 / pi
