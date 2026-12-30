# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy"]
# ///
"""Cable loop from the hip actuator to the knee actuator over the whole stroke of the hip.

    uv run mech/harness.py          table: length, tightest bend, how far the loop stands out, what it touches

The cable is an elastic rod of fixed length: bending energy, stiff in tension, pushed out of the housings. Frame of the hip actuator:
Z along its axis, 0 deg at the wire side. It leaves the saddle of the hip actuator tilted outwards and ends on the tab of the knee actuator,
which turns by the hip angle. Weight and twist are left out: about 30 g/m against a bending stiffness that is not known.
"""
import sys
from math import cos, degrees, pi, sin

import numpy as np
from scipy.optimize import minimize

from dims import ACT_TURN, BOLT_R, BOSS, CABLE_D, CABLE_L, CABLE_START, FIN_R, FIN_W, FLOOR, OD, SADDLE_TILT, STOP_GAP, TAB_R, Z_CAN, Z_TOP, hip_lugs, p

N = 60
R = CABLE_D / 2
ACT = p.ACT_L * 1000
LENGTH = CABLE_L
BEND_MIN = 10.0                   # allowed radius: 4 x the thickest wire of the bundle (18 AWG silicone, 2.3 mm)


def ends(q):
    """Two fixed points at each end: they hold the direction."""
    h = LENGTH / (N - 1)
    a = np.array([CABLE_START[0], 0, CABLE_START[1]])
    c, s = cos(q), sin(q)
    b = np.array([(TAB_R - 3) * c, (TAB_R - 3) * s, ACT + FLOOR + R])
    return a, a + h * np.array([sin(SADDLE_TILT), 0, cos(SADDLE_TILT)]), b + np.array([c, s, 0]) * h, b


def outside(x, q):
    """Depth of every point inside the housings and its push direction (radial)."""
    r, a = np.hypot(x[:, 0], x[:, 1]), np.arctan2(x[:, 1], x[:, 0])
    need = np.zeros(len(x))
    hip, knee = x[:, 2] < Z_TOP + R, (x[:, 2] > ACT - R)
    for mask, turn in ((hip, 0.0), (knee, q)):
        t = (a - turn + pi / 4) % (pi / 2) - pi / 4             # to the nearest quarter, bosses are at 45 deg
        boss = np.abs(np.abs(t) - pi / 4) * BOLT_R < BOSS / 2 + R
        lim = np.where(boss, BOLT_R + BOSS / 2, OD / 2) + R
        tab = (np.abs(a - turn) * r < 9) & (x[:, 2] < ACT + FLOOR + R + 0.1) & (turn != 0)
        need = np.maximum(need, np.where(mask & ~tab, lim, 0))
    return np.maximum(need - r, 0), np.stack([x[:, 0] / r, x[:, 1] / r, 0 * r], 1)


def energy(v, a, a1, b1, b, h, q):
    x = np.vstack([a, a1, v.reshape(-1, 3), b1, b])
    g = np.zeros_like(x)
    e = np.diff(x, axis=0)
    l = np.linalg.norm(e, axis=1)
    k = 200.0 * (l - h)
    f = (k * (l - h)).sum() / 2
    t = (k / l)[:, None] * e
    g[1:] += t
    g[:-1] -= t
    c = x[2:] - 2 * x[1:-1] + x[:-2]
    f += 5 * (c**2).sum()
    g[2:] += 10 * c
    g[1:-1] -= 20 * c
    g[:-2] += 10 * c
    dep, n = outside(x, q)
    f += 25 * (dep**2).sum()
    g -= 50 * dep[:, None] * n
    return f, g[2:-2].ravel()


def loop(q, x0=None):
    a, a1, b1, b = ends(q)
    h = LENGTH / (N - 1)
    if x0 is None:                                              # start from an arc that stands out
        s = np.linspace(0, 1, N)
        an, r = q * s, OD / 2 + 8 + 45 * np.sin(pi * s)
        x0 = np.stack([r * np.cos(an), r * np.sin(an), a[2] + (b[2] - a[2]) * s], 1)
    m = minimize(energy, x0[2:-2].ravel(), args=(a, a1, b1, b, h, q), jac=True, method="L-BFGS-B", options={"maxiter": 6000, "maxfun": 9000})
    return np.vstack([a, a1, m.x.reshape(-1, 3), b1, b])


def report(x, q):
    e = np.diff(x, axis=0)
    l = np.linalg.norm(e, axis=1)
    u = e / l[:, None]
    turn = np.arccos(np.clip((u[1:] * u[:-1]).sum(1), -1, 1))
    rad = (l[:-1] / np.maximum(turn, 1e-6)).min()
    r = np.hypot(x[:, 0], x[:, 1])
    near = 1e9                                                  # to the lugs of the knee cover and to the finger
    for poly in hip_lugs(1):
        for px, py in poly:
            w = np.array([px * cos(q) - py * sin(q), px * sin(q) + py * cos(q)])
            z = np.clip(x[:, 2], ACT, ACT + Z_CAN)
            near = min(near, np.sqrt(((x[:, :2] - w)**2).sum(1) + (x[:, 2] - z)**2).min() - R)
    fin = np.array([[-u_, v] for u_ in FIN_R for v in (-FIN_W / 2 - 4, FIN_W / 2 + 4)])
    near = min(near, min(np.linalg.norm(x[:, :2] - w, axis=1).min() for w in fin) - R)
    return l.sum(), rad, r.max(), outside(x, q)[0].max(), near


def main():
    bad = 0
    lo, hi = p.HIP_RANGE[0] - 2 * STOP_GAP, p.HIP_RANGE[1] + 2 * STOP_GAP
    print("| hip, deg | length, mm | bend radius, mm | stands out to r, mm | to the stops, mm |\n|---|---|---|---|---|")
    for q in np.linspace(lo, hi, 12):
        l, rad, far, dep, near = report(loop(q), q)
        ok = rad >= BEND_MIN and l < LENGTH * 1.01 and dep < 0.6 and near > 2
        bad += not ok
        print(f"| {degrees(q):.0f} | {l:.1f} | {rad:.0f} | {far:.0f} | {near:.0f} |{'' if ok else f' FAIL (inside the housing by {dep:.1f})'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
