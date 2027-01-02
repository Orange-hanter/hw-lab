"""RoboArm rev A: every dimension, mass and servo constant in one place.

Read by mech/ and cad/ (CAD), sim/ (MJCF, loads) and firmware/gen_params.py (C++ header).
Units: m, kg, s, N, rad, unless the name says otherwise. Where a number comes from: docs/calculations.md.

World: X forward, Y left, Z up, origin on the table under the base axis. In q = 0 the arm is stretched along +X.
The course in course/ keeps its own rounded teaching model (course/assets/robot.json), see course/README.md.
"""
from dataclasses import dataclass
from math import pi, radians

G = 9.81
KGCM = 0.0980665             # N*m in 1 kgf*cm

# ---------------------------------------------------------------- geometry
L1 = 0.090                   # table to the shoulder axis
L2 = 0.105                   # shoulder axis to elbow axis
L3 = 0.115                   # elbow axis to wrist pitch axis: elbow servo, roll servo and pitch servo stand in one line
L4 = 0.105                   # wrist pitch axis to the middle of the finger pads
GRIP_MAX = 0.025             # between the pads


# ---------------------------------------------------------------- servos at 6.0 V
@dataclass(frozen=True)
class Servo:
    stall: float             # N*m
    speed: float             # rad/s, no load
    i_stall: float           # A
    i_idle: float            # A, no load, moving
    mass: float
    price: float             # USD


V_SERVO = 6.0
SERVOS = {                   # DS3235: maker's datasheet. MG996R, MG90S: sellers' datasheets, no-load current is an assumption
    "DS3235": Servo(32 * KGCM, pi / 3 / 0.12, 2.1, 0.20, 0.060, 25.0),
    "MG996R": Servo(11 * KGCM, pi / 3 / 0.14, 2.5, 0.20, 0.055, 4.0),
    "MG90S": Servo(2.2 * KGCM, pi / 3 / 0.08, 0.7, 0.10, 0.0134, 3.0),
}
FULL_ERR = radians(3)        # position error at which the servo gives its full torque, assumption until the bench
PLAY = radians(0.5)          # gear play of a hobby servo at the horn, assumption until the bench
HOLD_CONT = 0.35             # share of the stall torque a servo may hold for minutes, assumption until the bench
HOLD_SHORT = 0.60            # the same for seconds


@dataclass(frozen=True)
class Joint:
    name: str
    servo: str
    channel: int             # of the PCA9685
    lo: float
    hi: float


JOINTS = (
    Joint("база", "MG996R", 0, radians(-90), radians(90)),
    Joint("плечо", "DS3235", 1, radians(-20), radians(90)),
    Joint("локоть", "DS3235", 2, radians(-90), radians(90)),
    Joint("поворот предплечья", "MG996R", 3, radians(-90), radians(90)),
    Joint("наклон кисти", "MG996R", 4, radians(-90), radians(90)),
    Joint("поворот кисти", "MG90S", 5, radians(-90), radians(90)),
)
GRIPPER = Joint("схват", "MG90S", 6, 0.0, GRIP_MAX)

# ---------------------------------------------------------------- moving links: mass, centre of mass from the link's own axis along X
# checked against the CAD volumes by mech/build.py
M_TURRET = 0.143
UPPER = (0.134, 0.080)       # upper arm with the elbow servo
FOREARM = (0.128, 0.048)     # forearm with the roll servo, from the elbow axis
CARRIER = (0.099, 0.103)     # wrist carrier with the pitch servo, from the elbow axis
TOOL = (0.060, 0.038)        # tool housing with the MG90S that rolls the gripper, from the pitch axis
GRIP = (0.053, 0.078)        # gripper with its MG90S, from the pitch axis
PAYLOAD_MAX = 0.200          # for minutes up to 215 mm, for seconds at full reach: docs/calculations.md

# m * x of everything that hangs on the arm, kg*m: gravity torque = G * (A cos q2 + B cos q23 + C cos of the tool)
LEVER_A = UPPER[0] * UPPER[1] + (FOREARM[0] + CARRIER[0] + TOOL[0] + GRIP[0]) * L2
LEVER_B = FOREARM[0] * FOREARM[1] + CARRIER[0] * CARRIER[1] + (TOOL[0] + GRIP[0]) * L3
LEVER_C = TOOL[0] * TOOL[1] + GRIP[0] * GRIP[1]
REACH = L2 + L3 + L4

# ---------------------------------------------------------------- keep-out zones of the firmware
BASE_ZONE = (0.085, 0.110)   # radius and height of the cylinder around the base and the turret; keeps the tool off the electronics too
WRIST_LOW = 0.035            # lowest wrist centre: servo and idler wall around it
TOOL_POINTS = tuple((x, s * y, z, 0.003) for x, y, z in           # corners of the gripper from the pitch axis, gap to the table
                    ((0.117, 0.021, -0.009), (0.117, 0.021, 0.009), (0.092, 0.027, -0.013), (0.081, 0.018, 0.038)) for s in (1, -1))

# ---------------------------------------------------------------- controller board: protection
OVERLOAD_STOP, OVERLOAD_OFF = 1.0, 3.0      # s above the limit until the arm stops and until the servos are released, both from its start


def current(servo: Servo, tau: float) -> float:
    """Supply current of a servo that stands and holds tau. The motor current is proportional to the torque and the bridge
    draws it for the same share of the time, hence the square."""
    return servo.i_idle + (servo.i_stall - servo.i_idle) * min(1.0, abs(tau) / servo.stall) ** 2


# ---------------------------------------------------------------- tactile pads: field of the magnet -> force. Computed by mech/touch.py, first guess until every
# finger is calibrated. x = TRAVEL * (1 - cbrt(B0 / B)), N = STIFF * (x + CUBIC * x^3), T = SHEAR * (Bx / B - at rest)
TOUCH_TRAVEL = 0.0034        # m
TOUCH_STIFF = 2600.0         # N/m
TOUCH_CUBIC = 3.83e6         # 1/m^2, from the shape of the membrane only
TOUCH_SHEAR = 29.5           # N
TOUCH_MAX = 5.2              # N, the island is flush with the rim: more force does not show
TOUCH_CROSS = 3.42e-8         # m^3: the other magnet takes B0 * CROSS / (CROSS_D + gap)^3 off the field
TOUCH_CROSS_D = 0.0078       # m
MU_PAD = 0.6                 # TPU on plastic or wood, assumption
TOUCH_ON = 0.15              # N, a finger touches something
GRIP_FORCE = 1.5             # N per finger of GRIP without a number: holds 90 g with a margin of 2
GRIP_FORCE_MAX = 3.0         # N, below TOUCH_MAX and below the 3.8 N where the current stops the grip

# ---------------------------------------------------------------- control
CTRL_HZ = 50                 # one step per servo pulse
SPEED_MAX, ACCEL_MAX = 1.5, 4.0        # rad/s, rad/s^2 of a joint at SPEED 1
