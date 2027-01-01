"""Stresses in the printed parts and the sag they add, by hand formulas from params.py and mech/dims.py.

    python3 mech/strength.py        tables, exit 1 if a part is loaded above its limit

Two cases: "hold" is 200 g at full reach, allowed a quarter of the strength because PETG creeps; "stall" is the servo of the joint at
its stall torque against a stop, allowed a half. The torque of a joint enters the next link through the horn, so through one cheek
only; the cheek with the idler pin carries a force and no torque. Link parts are printed standing along the arm: bending pulls the
layers apart, and that strength counts, not the one of the filament. Left out: notches, impact, heat of the servos, screws at work.
"""
import sys
from math import hypot, pi, radians, sin

from dims import *  # noqa: F403
from dims import p

YIELD, LAYERS = 39.0, 16.0       # MPa, printed bar and across the layers: Prusament PETG V0 data sheet; the lowest ones found, measure your own
E, NU = 1500.0, 0.38             # MPa: tensile modulus of printed Prusament PETG, 1.5-1.6 GPa; 0.38 assumed
HOLD, SHORT = 1 / 4, 1 / 2       # share of the strength allowed, assumption
G_MOD = E / 2 / (1 + NU)
MASSES = ((p.UPPER[0], p.UPPER[1]), (p.FOREARM[0], p.L2 + p.FOREARM[1]), (p.CARRIER[0], p.L2 + p.CARRIER[1]),
          (p.TOOL[0], p.L2 + p.L3 + p.TOOL[1]), (p.GRIP[0], p.L2 + p.L3 + p.GRIP[1]), (p.PAYLOAD_MAX, p.REACH))      # kg, m from the shoulder
STALL = {j: p.SERVOS[p.JOINTS[j].servo].stall * 1000 for j in range(6)}                                            # N*mm


def moment(x):
    """N*mm in the arm stretched out, x mm from the shoulder, of everything beyond."""
    return sum(m * p.G * (1000 * r - x) for m, r in MASSES if 1000 * r > x)


def weight(x):
    return sum(m * p.G for m, r in MASSES if 1000 * r > x)


def inertia(t, h, holes):
    """Of a cheek section t x h about the axis of the joint, without holes (centre, height)."""
    return t * (h ** 3 - sum(d ** 3 + 12 * d * z * z for z, d in holes)) / 12


rows, bad = [], 0


def check(name, hold, stall, strength):
    """Stresses in MPa in both cases."""
    global bad
    margin = min(HOLD * strength / hold, SHORT * strength / stall)
    bad += margin < 1
    rows.append((name, hold, HOLD * strength, stall, SHORT * strength, margin))


SCREWS = tuple((s * HORN["pcd"] / 2 * sin(radians(45)), 3.4) for s in (-1, 1)) + ((0, 6.0),)
JOINT = {1: ("плечо", 0.0, CHEEK, R_CHEEK, WEB2[0], (32, 50, 12.0)),                       # cheek: length, lightening window x0, x1, height
         2: ("предплечье", L2, CHEEK, R_CHEEK, X_EARS4, (32, 45, 10.0)),
         4: ("кисть", L2 + L3, T_CHEEK, 12.0, X_EARS6, None)}
slope = {}                                                                                  # rad the link turns at its far end under the hold load
for j, (name, at, t, r, end, window) in JOINT.items():
    torque, side = moment(at), weight(at) / 2
    k = STALL[j] / torque
    along = lambda x: torque - side * x                                                     # noqa: E731, in the driven cheek
    s = along(5) * r / inertia(t, 2 * r, SCREWS)
    check(f"{name}: щека по отверстиям качалки", s, s * k, LAYERS)
    if window:
        s = along(window[0]) * r / inertia(t, 2 * r, [(0, window[2])])
        check(f"{name}: щека по окну", s, s * k, LAYERS)
    s = torque / (2 * HORN["pcd"] / 2) / (3.0 * t)                                          # two of the four screws touch their holes
    check(f"{name}: смятие под винтами качалки", s, s * k, YIELD)
    n = 200
    slope[j] = sum(along(x) / E / inertia(t, 2 * r, SCREWS if x < 8 else [(0, window[2])] if window and window[0] < x < window[1] else [])
                   for x in (end * (i + 0.5) / n for i in range(n))) * end / n

# plate behind the ears of the roll servo: twisted by the driven cheek up to the housing in the middle
span, height = Y_HORN - 13.0, 2 * R_CHEEK
thick = WING4 - X_EARS4
torque = moment(L2) - weight(L2) / 2 * X_EARS4
s = 3 * torque / (height * thick ** 2)
check("предплечье: плита серво θ4, кручение", s, s * STALL[2] / moment(L2), YIELD * 0.58)
slope["plate"] = torque * span / (G_MOD * height * thick ** 3 / 3 * (1 - 0.63 * thick / height))

# boss of the wrist carrier inside the 6804: tube with four screw holes
d, x = B6804[0] - 0.1, L2 + X_BRG4[1]
i = pi / 64 * (d ** 4 - 6 ** 4) - 4 * (pi / 64 * 3.4 ** 4 + pi / 4 * 3.4 ** 2 * (HORN["pcd"] / 2 * sin(radians(45))) ** 2)
s = moment(x) * d / 2 / i
check("водило кисти: шип в 6804", s, s * STALL[2] / moment(L2), LAYERS)

# servo held by the two screws of its rear ear only: the strips beside its case are too thin to count
for j, name in ((1, "турель"), (2, "плечо"), (4, "водило кисти")):
    at = {1: 0.0, 2: L2, 4: L2 + L3}[j]
    s = moment(at) / STD["holes"][1] / (INS3[0] * 5.0)
    check(f"{name}: втулки заднего уха серво θ{j + 1}", s, s * STALL[j] / moment(at), YIELD)

# idler pins: a cantilever from the cheek to the middle of the 608, printed standing
arm = Y_HORN + (Y_BRG[0] + 1 + Y_BRG[1]) / 2
width = Y_HORN - (Y_BRG[0] + 1 + Y_BRG[1]) / 2                                              # between the two supports of a link
for j, name in ((1, "θ2"), (2, "θ3"), (4, "θ5")):
    at = {1: 0.0, 2: L2, 4: L2 + L3}[j]
    twist = p.PAYLOAD_MAX * p.G * (L4 if j < 4 else 0) / width                              # the wrist turned aside, load out of the plane
    f = weight(at) / 2 + twist
    hit = hypot(f, STALL[0] * (1 - at / (1000 * p.REACH)) / width)                          # the base drives the gripper into a wall sideways
    w = pi * PIN["d"] ** 3 / 32
    check(f"ось опоры {name}", f * arm / w, hit * arm / w, LAYERS)

# the arm tilts the turret: as if the 6809 did not help, the four screws of the base horn hold alone
f = moment(0) / (4 * HORN["pcd"] / 2 * sin(radians(45)))
head = pi / 4 * (5.5 ** 2 - 3.4 ** 2)
check("турель: пол под головками винтов качалки θ1", f / head, f / head * STALL[1] / moment(0), YIELD)

# finger at the pocket of the touch board: bent by a force in the middle of the pad, the servo stalls on an object; printed lying, so the filament counts
f = p.SERVOS[p.GRIPPER.servo].stall * 1000 / (G_M * G_Z / 2)
bits = ((9.6, 5.2, 2.6), (14.4, 1.3, 0.65))                                                 # two sides and the back of the pocket: width, height, centre
area = sum(b * h for b, h, _ in bits)
mid = sum(b * h * z for b, h, z in bits) / area
i = sum(b * h ** 3 / 12 + b * h * (z - mid) ** 2 for b, h, z in bits)
w = i / max(mid, 5.2 - mid)
check("губка: сечение у кармана датчика", p.GRIP_FORCE_MAX * 5.2 / w, f * 5.2 / w, YIELD)

if __name__ == "__main__":
    print("| деталь | 200 г, МПа | допустимо | упор серво, МПа | допустимо | запас |\n|---|---|---|---|---|---|")
    for name, hold, a, stall, b, margin in rows:
        print(f"| {name} | {hold:.1f} | {a:.1f} | {stall:.1f} | {b:.1f} | {margin:.1f} |" + (" FAIL" if margin < 1 else ""))
    reach = 1000 * p.REACH
    parts = {"щека плеча": slope[1] * (reach - WEB2[0] / 2), "щека предплечья": slope[2] * (reach - L2 - X_EARS4 / 2),
             "плита серво θ4": slope["plate"] * (reach - L2 - X_EARS4), "щека кисти": slope[4] * (L4 - X_EARS6 / 2)}
    print("\nПросадка схвата от гибкости деталей, 200 г на полном вылете, мм: " + ", ".join(f"{k} {v:.1f}" for k, v in parts.items())
          + f"; всего {sum(parts.values()):.1f}")
    sys.exit(1 if bad else 0)
