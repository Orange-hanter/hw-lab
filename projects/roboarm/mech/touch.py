# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy"]
# ///
"""Tactile pad: an island on a thin TPU membrane with a magnet under it, a 3-axis Hall sensor below.

    uv run mech/touch.py        tables, exit 1 if the pad or the field is out of its limits

Force -> travel: round plate clamped at the rim with a rigid island in the middle, bending and stretching (von Karman), by the Ritz method.
Shear -> tilt of the island: the same plate, bending only. Travel and tilt -> field: disc magnet as two charged faces.
Left out: hysteresis and creep of TPU, the glue, the edge of the clamp, steel near the finger. So the numbers size the pad and give the
first guess of params.py; every finger is calibrated with a weight (docs/bench.md).
"""
import sys
from math import log, pi

import numpy as np
from scipy.optimize import minimize

from dims import *  # noqa: F403
from dims import p

E_TPU, NU_TPU = 62.6, 0.45       # MPa: flexural modulus of UltiMaker TPU 95A printed flat, TDS V2.01; 0.45 assumed
E_SPREAD = (26.0, 67.0)          # MPa: the lowest and the highest number of the same maker
BR = {"N35": 1.21, "N48": 1.40}  # T: 1.21 typical of Radial Magnets 8321, 1.40 assumed
SENSOR = dict(noise=0.022, noise_z=0.011, offset=1.0, drift=0.010, range=80.0)       # mT, mT/K: TMAG5273x1 at 32 averages, limits
TC = -0.0012                     # 1/K, NdFeB; the chip corrects it with its own temperature
A, B_IN, T = TOUCH["cavity"] / 2, TOUCH["island"] / 2, TOUCH["skin"]
LEVER = TOUCH["proud"] + TOUCH["moat"] + T / 2          # face of the island to the middle of the membrane


# ------------------------------------------------------------------ plate
def plate(e, deltas, a=A, b=B_IN, t=T, terms=4):
    """Force in N that moves the island by every one of deltas, mm."""
    d, c = e * t ** 3 / 12 / (1 - NU_TPU ** 2), e * t / (1 - NU_TPU ** 2)
    x, wt = np.polynomial.legendre.leggauss(24)
    s, wt, h = (x + 1) / 2, wt / 2, a - b
    r = b + h * s
    w0 = np.array([1 - 3 * s ** 2 + 2 * s ** 3, (-6 * s + 6 * s ** 2) / h, (-6 + 12 * s) / h ** 2])
    f = lambda n: np.array([s ** (n + 2) * (1 - s) ** 2, np.polyval(np.polyder(np.poly1d([1]) * np.poly1d([1, -2, 1] + [0] * (n + 2))), s) / h,  # noqa: E731
                            np.polyval(np.polyder(np.poly1d([1, -2, 1] + [0] * (n + 2)), 2), s) / h ** 2])
    g = lambda n: np.array([s ** (n + 1) * (1 - s), np.polyval(np.polyder(np.poly1d([-1, 1] + [0] * (n + 1))), s) / h])  # noqa: E731
    wb, ub = [f(n) for n in range(terms)], [g(n) for n in range(terms)]

    def energy(q, delta):
        w = delta * w0 + sum(k * v for k, v in zip(q[:terms], wb))
        u = sum(k * v for k, v in zip(q[terms:], ub))
        kr, kt = w[2], w[1] / r
        er, et = u[1] + w[1] ** 2 / 2, u[0] / r
        return pi * h * ((d * (kr ** 2 + kt ** 2 + 2 * NU_TPU * kr * kt) + c * (er ** 2 + et ** 2 + 2 * NU_TPU * er * et)) * r * wt).sum()

    best = lambda x: minimize(energy, np.zeros(2 * terms), args=(x,), method="BFGS", options=dict(gtol=1e-9)).fun  # noqa: E731
    return [(best(x + 0.01) - best(x - 0.01)) / 0.02 if x else 0.0 for x in deltas]


def linear(e, a=A, b=B_IN, t=T):
    """Closed formula for small travel, N/mm: the check of plate()."""
    d, q = e * t ** 3 / 12 / (1 - NU_TPU ** 2), b / a
    return 16 * pi * d / a ** 2 / (1 - q * q - 4 * q * q * log(q) ** 2 / (1 - q * q))


def tilt(e, a=A, b=B_IN, t=T):
    """Stiffness of the island against tilting, N*mm/rad: w = (A r + B r^3 + C/r + E r ln r) cos."""
    d = e * t ** 3 / 12 / (1 - NU_TPU ** 2)
    row = lambda r: [r, r ** 3, 1 / r, r * log(r)]  # noqa: E731
    der = lambda r: [1, 3 * r * r, -1 / r ** 2, log(r) + 1]  # noqa: E731
    k = np.linalg.solve([row(b), der(b), row(a), der(a)], [b, 1, 0, 0])
    return abs(4 * pi * d * k[3])


# ------------------------------------------------------------------ magnet
def field(x, y, z, br, d=TOUCH["magnet"][0], h=TOUCH["magnet"][1]):
    """mT at (x, y, z) mm from the centre of the face that looks at the sensor, Z away from the magnet, this face is north."""
    rr, wr = np.polynomial.legendre.leggauss(8)
    rr, wr = (rr + 1) * d / 4, wr * d / 4
    ph = np.arange(24) * 2 * pi / 24
    px, py = rr[:, None] * np.cos(ph), rr[:, None] * np.sin(ph)
    da = (wr * rr)[:, None] * 2 * pi / 24
    out = np.zeros(3)
    for s, z0 in ((1, 0.0), (-1, -h)):
        v = np.array([x - px, y - py, np.full_like(px, z - z0)])
        out += s * (v * da / (v ** 2).sum(0) ** 1.5).sum((1, 2))
    return 1000 * br / 4 / pi * out


def sensed(travel, angle, br=BR["N35"], z0=TOUCH_Z0):
    """Field along the shear and along the normal, the island pressed in by travel and tilted by angle about the middle of the membrane."""
    arm = PAD_T - LEVER                         # from the membrane to the face of the magnet
    c, s = np.cos(angle), np.sin(angle)
    r = np.array([[c, s], [-s, c]])
    x, z = r.T @ (np.array([0, arm + z0 - travel]) - r @ [0, arm])
    return r @ field(x, 0, z, br)[[0, 2]]


def other(gap, br=BR["N35"]):
    """What the magnet of the other finger takes off the normal field, mT. Both magnets look at their own sensor with the same pole."""
    return field(0, 0, -(TOUCH["magnet"][1] + 2 * (PAD_T - TOUCH["magnet"][1]) + TOUCH["magnet"][1] + TOUCH_Z0 + gap), br)[2]


def main():
    bad = []

    def need(ok, text):
        if not ok:
            bad.append(text)

    stop, lever = TOUCH["proud"], LEVER                          # travel until the rim touches too
    xs = np.linspace(0, stop, 7)
    print(f"membrane: cavity {2 * A:.0f}, island {2 * B_IN:.0f}, {T} mm thick, travel {stop} mm; magnet to sensor {TOUCH_Z0:.2f} mm\n")
    print("| TPU, MPa | N/mm at the start | N at " + " | ".join(f"{v:.1f} mm" for v in xs[1:]) + " | tilt, mrad/N |\n|---|---|" + "---|" * 7)
    force = {}
    for e in (E_SPREAD[0], E_TPU, E_SPREAD[1]):
        force[e] = np.array(plate(e, xs))
        print(f"| {e:.0f} | {linear(e):.1f} | " + " | ".join(f"{v:.2f}" for v in force[e][1:]) + f" | {1000 * lever / tilt(e):.0f} |")
    need(abs(plate(E_TPU, (0.01,))[0] / 0.01 / linear(E_TPU) - 1) < 0.03, "the Ritz plate and the closed formula disagree")
    need(force[E_SPREAD[0]][-1] > NEED, f"the softest pad bottoms out at {force[E_SPREAD[0]][-1]:.1f} N, {NEED:.1f} N are needed to hold the load")

    # ---- what the firmware does with the field: params.py
    b = np.array([sensed(x, 0) for x in xs])
    u = 1 - (b[0, 1] / b[:, 1]) ** (1 / 3)
    zeff = (u @ xs) / (u @ u)
    got = zeff * u
    f = force[E_TPU]
    k, cubic = np.linalg.lstsq(np.array([xs, xs ** 3]).T, f, rcond=None)[0]
    cubic /= k
    mine = k * (got + cubic * got ** 3)
    per_n = lever / tilt(E_TPU)                                   # rad of tilt per newton of shear
    ratio = lambda t, x: np.divide(*sensed(x, t * per_n))         # noqa: E731
    shear = 1 / abs(ratio(1.0, stop / 2))
    gaps = np.array([0.0, 2, 5, 10, 25])
    c0 = np.array([other(g) for g in gaps])
    d = np.linalg.lstsq(np.array([np.ones(5), gaps]).T, c0 ** (-1 / 3), rcond=None)[0]
    cross, cross_d = (1 / d[1]) ** 3 / b[0, 1], d[0] / d[1]
    print("\n| travel, mm | field, mT | force, N | the firmware reads, N |\n|---|---|---|---|")
    for row in zip(xs, b[:, 1], f, mine):
        print("| {:.1f} | {:.1f} | {:.2f} | {:.2f} |".format(*row))
    need(np.abs(mine - f).max() < 0.15, f"the formula of the firmware is off by {np.abs(mine - f).max():.2f} N")
    for name, have, want in (("TRAVEL", p.TOUCH_TRAVEL * 1000, zeff), ("STIFF", p.TOUCH_STIFF / 1000, k), ("CUBIC", p.TOUCH_CUBIC / 1e6, cubic),
                             ("SHEAR", p.TOUCH_SHEAR, shear), ("MAX", p.TOUCH_MAX, f[-1]), ("CROSS", p.TOUCH_CROSS * 1e9, cross), ("CROSS_D", p.TOUCH_CROSS_D * 1000, cross_d)):
        print(f"TOUCH_{name}: params.py {have:.3g}, here {want:.3g}")
        need(abs(have / want - 1) < 0.03, f"params.py: TOUCH_{name}")

    # ---- errors in newtons
    db = lambda x: np.interp(x, xs, np.gradient(f, xs) / np.gradient(b[:, 1], xs))              # noqa: E731, N per mT
    first, side = db(0), shear / b[0, 1]
    print("\n| error | normal, N | shear, N |\n|---|---|---|")
    err = {"noise of one reading": (SENSOR["noise_z"] * first, SENSOR["noise"] * side), "offset drift, 5 K after the zero": (5 * SENSOR["drift"] * first, 5 * SENSOR["drift"] * side),
           "magnet, 5 K, not corrected": (5 * -TC * b[0, 1] * first, 0), "earth field, arm turned over": (0.1 * first, 0.1 * side)}
    err["magnet of the other finger, closed, not corrected"] = (c0[0] * first, 0)
    err["the same, corrected with 1 mm error of the gap"] = (abs(other(0) - other(1)) * first, 0)
    err["the same at 20 mm"] = (other(20) * first, 0)
    for name, (n, t) in err.items():
        print(f"| {name} | {n:.3f} | {t:.3f} |")
    need(p.TOUCH_ON > 2 * max(v[0] for k, v in err.items() if "not corrected" not in k), "the threshold of touch is inside the errors")

    top = max(np.abs(field(0, 0, BOARD_Y - CHIP[0] + CHIP[2] - PAD_T - stop, v)).max() for v in BR.values())
    gap = BOARD_Y - CHIP[0] - PAD_T - stop
    print(f"\nstrongest field {top:.0f} mT of {SENSOR['range']:.0f} (N48, tallest chip, pressed in); magnet stays {gap:.2f} mm off the chip")
    need(top < 0.8 * SENSOR["range"], "the sensor runs out of its range")
    need(gap > 0.3, "the magnet can hit the chip")
    print("\n".join(bad) or "touch: ok")
    return 1 if bad else 0


NEED = p.PAYLOAD_MAX * p.G / 2 / p.MU_PAD                        # N per finger at the moment of slipping


if __name__ == "__main__":
    sys.exit(main())
