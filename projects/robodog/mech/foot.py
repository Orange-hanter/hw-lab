"""Foot with a spring and an optical sensor: spring, light, electronics, guide, strength.

    python3 mech/foot.py          tables for docs/calculations.md, exit 1 if a limit is broken
"""
import sys
from math import cos, pi, radians, sin

from dims import ADJUST, BLADE_T, BLADE_W, CAP_TOP, ROOT, SHUTTER_SLOPE, SPRING, SPRING_V, TRAVEL, p

G_STEEL = 81500.0                 # MPa
RM_06 = 2000.0                    # MPa, spring wire 0.6 mm, class SM: low end, textbook value
LEG = p.M_TOTAL * p.G
STAND, TROT, PEAK = LEG / 4, LEG / 2, 1.2 * LEG      # N on one foot; 1.2 mg is the limit of gait.c
MU_FLOOR, MU_GUIDE = 0.8, 0.25    # rubber on the floor; greased PETG on PETG, assumption
BALL = p.FOOT_R * 1000
# light: TCPT1300X01 at 9.4 mA, figure 7 and the table of basic characteristics (min 0.5 x typical, max not given, 2 x assumed)
R_LED, R_LOAD, VCC = 200.0, 3300.0, 3.3
I_LED = (VCC - 1.17 - 0.25) / R_LED
I_TYP = 0.6e-3 * (I_LED / 15e-3) ** 1.15              # slope of figure 7 between 5 and 15 mA
ADC = VCC / 4096


def spring(wire, outside, free, n):
    dm = outside - wire
    k = G_STEEL * wire**4 / (8 * dm**3 * n)
    w = dm / wire
    return k, (n + 2) * wire, lambda f: 8 * f * dm / (pi * wire**3) * (w + 0.5) / (w - 0.75)      # N/mm, solid length, stress


def main():
    bad = []

    def need(ok, text):
        if not ok:
            bad.append(text)

    k, solid, tau = spring(*SPRING)
    l0 = -SPRING_V                                     # installed length, no load
    f0, f1 = k * (SPRING[2] - l0), k * (SPRING[2] - l0 + TRAVEL)
    print("| Spring | |\n|---|---|")
    print(f"| rate | {k:.2f} N/mm |\n| no load, pressed to the stop | {f0:.1f} N, {f1:.1f} N |")
    print(f"| length: free, installed, pressed, solid | {SPRING[2]}, {l0}, {l0 - TRAVEL}, {solid:.1f} mm |\n| stress at the stop | {tau(f1):.0f} MPa |")
    need(abs(k * 1000 / p.FOOT_K - 1) < 0.05 and abs(f0 - p.FOOT_PRELOAD) < 0.15, f"params.py has {p.FOOT_K} N/m and {p.FOOT_PRELOAD} N, the spring gives {k * 1000:.0f} and {f0:.2f}")
    need(l0 - TRAVEL > solid + 0.5, "the spring goes solid before the stop")
    need(tau(f1) < 0.45 * RM_06, "spring is overstressed")
    need(f0 + k * p.FOOT_ON < 0.6 * STAND, "a standing robot does not press the foot past the contact threshold")
    need(f1 < 0.8 * TROT, "the stop is not reached on two legs")

    print(f"\n| Load, N | travel, mm | light, % | output, V: weak, typical, strong sensor |\n|---|---|---|---|")
    for name, f in (("no load", 0.0), ("contact", f0 + k * p.FOOT_ON), ("standing", STAND), ("trot", TROT)):
        s = min(TRAVEL, max(0.0, (f - f0) / k))
        v = [min(VCC - 0.4, p.light(s) * I_TYP * x * R_LOAD) for x in (0.5, 1, 2)]
        print(f"| {f:.1f}, {name} | {s:.2f} | {100 * p.light(s):.0f} | {v[0]:.2f}, {v[1]:.2f}, {v[2]:.2f} |")
    need(I_TYP * 2 * R_LOAD < VCC - 0.4, "a strong sensor saturates at full light")
    steps = (p.light(p.FOOT_OFF) - p.light(p.FOOT_ON)) * I_TYP * 0.5 * R_LOAD / ADC
    print(f"\nLED {I_LED * 1000:.1f} mA, sensor {I_TYP * 1000:.2f} mA typical; the hysteresis of the contact is {steps:.0f} ADC steps with the weakest sensor")
    need(steps > 20, "hysteresis is lost in the noise of the ADC")
    need(p.light(TRAVEL) > 0.05, "no light left at the stop: a broken wire cannot be told from a pressed foot")

    tol = 0.2 + 0.1 + 0.15                             # axis of the sensor, board and solder, print
    print(f"\nHeight tolerance of the optical axis +-{tol:.2f} mm, the board moved by +-{ADJUST} mm corrects +-{ADJUST * SHUTTER_SLOPE:.2f} mm.")
    print("| Error left after the adjustment, mm | light at no load, % | contact at, N |\n|---|---|---|")
    on = p.light(p.FOOT_ON) / p.light(0.0)             # threshold in the firmware: share of the light at no load
    left = tol - ADJUST * SHUTTER_SLOPE
    for e in (-left, -0.05, 0.0, 0.05, left):
        s = next((i / 100 for i in range(int(TRAVEL * 100) + 1) if p.light(i / 100, e) < on * p.light(0.0, e)), None)
        print(f"| {e:+.2f} | {100 * p.light(0.0, e):.0f} | {'never' if s is None else f'{f0 + k * s:.1f}'} |")
        need(s is not None and f0 + k * s < 0.9 * STAND, f"sensor {e:+.2f} mm off: a standing robot is not felt")

    arm = BALL - TRAVEL                                # ground to the lower edge of the guide at V = 0
    guide = CAP_TOP
    print(f"\n| Force to the guide, deg | side / along | friction in the guide / along |\n|---|---|---|")
    for a in (0, 15, 25, 39):
        side = sin(radians(a)) / cos(radians(a))
        jam = side * MU_GUIDE * (1 + 2 * arm / guide)
        print(f"| {a} | {side:.2f} | {jam:.2f} |")
        need(jam < 0.7, f"the cap jams at {a} deg")
    q = MU_FLOOR * PEAK
    m = q * (ROOT + BALL) / 1000
    across, along = m * 1000 / (BLADE_W * BLADE_T**2 / 6), m * 1000 / (BLADE_T * BLADE_W**2 / 6)
    print(f"\nblade: {q:.0f} N at the ground give {m:.2f} N*m at its root, {across:.0f} MPa sideways, {along:.0f} MPa in the plane of the leg")
    need(across < 45 / 2, "blade is too thin")
    print("\n".join("FAIL " + b for b in bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
