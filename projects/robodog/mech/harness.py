# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy"]
# ///
"""Cable loops: hip actuator to knee actuator over the stroke of the hip, wires of the foot sensor over the stroke of the knee.

    uv run mech/harness.py          table: length, tightest bend, how far the loop stands out, what it touches

The cable is an elastic rod of fixed length: bending energy, stiff in tension, pushed out of the housings. Frame of the hip actuator:
Z along its axis, 0 deg at the wire side. It leaves the saddle of the hip actuator tilted outwards and ends on the tab of the knee actuator,
which turns by the hip angle. Weight and twist are left out: about 30 g/m against a bending stiffness that is not known.
"""
import os
import sys
from math import cos, degrees, pi, sin

os.environ.setdefault("OMP_NUM_THREADS", "1")          # threads only slow these small vectors down
import numpy as np  # noqa: E402
from scipy.optimize import minimize  # noqa: E402

from dims import (BAG, BOLT_R, C1_BODY, DECK, DECK_TOP, DECK_Z, EAR, LIP, BOSS, CABLE_D, CABLE_L, CABLE_START, CRANK, FIN_R, FIN_W, FLOOR, FOOT_TIES, FOOT_WIRE, FOOT_WIRE_L, FACE, HEAD_PLATE, HEAD_TOP, HEAD_X, HOOK, KNEE_MID, OD, ROD_T, ROD_Z,
                  SADDLE_TILT, STOP_GAP, TAB_R, THIGH_T, Z_CAN, Z_TOP, hip_lugs, p)  # noqa: E402

N = 60
R = CABLE_D / 2
ACT = p.ACT_L * 1000
LENGTH = CABLE_L
BEND_MIN = 10.0                   # allowed radius: 4 x the thickest wire of the bundle (18 AWG silicone, 2.3 mm)
FOOT_BEND = 4.0                   # the same for 30 AWG, 0.8 mm, and a margin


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


def energy(v, a, a1, b1, b, h, push):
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
    dep, n = push(x)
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
    m = minimize(energy, x0[2:-2].ravel(), args=(a, a1, b1, b, h, lambda x: outside(x, q)), jac=True, method="L-BFGS-B", options={"maxiter": 6000, "maxfun": 9000})
    return np.vstack([a, a1, m.x.reshape(-1, 3), b1, b])


def bend(x):
    """Lengths of the pieces, smallest radius."""
    e = np.diff(x, axis=0)
    l = np.linalg.norm(e, axis=1)
    u = e / l[:, None]
    turn = np.arccos(np.clip((u[1:] * u[:-1]).sum(1), -1, 1))
    return l, (l[:-1] / np.maximum(turn, 1e-6)).min()


def under(x, knee):
    """How far the wires of the foot sensor have to rise to clear the rod, its eye with the screw and the knee screw. Left leg, knee axis at the origin."""
    a = knee - KNEE_MID
    ex, ey, r = CRANK * cos(a), CRANK * sin(a), FOOT_WIRE / 2
    on_rod = (np.hypot(x[:, 0] - ex, x[:, 1] - ey) < 9.5 + r) | ((x[:, 1] > ey) & (np.abs(x[:, 0] - ex) < 5 + r))
    top = np.where(on_rod, ROD_Z + ROD_T + 2.2, np.where(np.hypot(x[:, 0], x[:, 1]) < 11 + r, THIGH_T + 9, THIGH_T))
    return np.maximum(top + r - x[:, 2], 0)


def foot_loop(knee, x0):
    """Wires of the foot sensor from the rail of the thigh over the rod to the top of the rib."""
    h = FOOT_WIRE_L / (N - 1)
    c, s = cos(knee), sin(knee)
    (ax, ay, az), (bx, by, bz) = FOOT_TIES
    a, b = np.array([ax, ay, az]), np.array([c * bx - s * by, s * bx + c * by, bz])
    a1, b1 = a + np.array([0, -h, 0]), b + h * np.array([-s, c, 0])
    if x0 is None:                                              # straight leg: a shallow arc on the side away from the rod
        t = np.linspace(0, 1, N)[:, None]
        x0 = a + (b - a) * t + np.array([-15, 0, 8]) * np.sin(pi * t)
    up = np.array([[0, 0, 1.0]])
    best, rnd = None, np.random.default_rng(1)
    for k in range(6):                                          # the edge of the rod stops the search early: shake and start again
        v = (x0[2:-2].ravel() if best is None else best.x) + rnd.normal(0, (0.4, 0.15, 1.0)[k % 3], 3 * N - 12) * (k > 0)
        m = minimize(energy, v, args=(a, a1, b1, b, h, lambda x: (under(x, knee), up)), jac=True, method="L-BFGS-B", options={"maxiter": 3000})
        best = m if best is None or m.fun < best.fun else best
    return best.fun, np.vstack([a, a1, best.x.reshape(-1, 3), b1, b])


def deck_gap(x):
    """Least distance from a loop of any leg to the deck with the rails, its place for the controls, a pouch and the head with the widest lidar.
    World: X = +-HIP_X + y, |Y|, Z = x."""
    rails = (0, DECK_Z, DECK_TOP + 9 + LIP[2])
    boxes = ((-DECK[0] / 2, DECK[0] / 2, DECK[1] / 2, *rails), (EAR[0], EAR[1], EAR[2], *rails), (BAG[0], BAG[1], BAG[3], HOOK[0], BAG[4], BAG[5] + 3),
             (HEAD_X[0], FACE[0] + FACE[1] + 2, HEAD_PLATE[0], 0, HEAD_PLATE[1] - 21, HEAD_TOP + C1_BODY[3]))
    y, z, gap = p.SPINE[1] * 500 + x[:, 2], x[:, 0], 1e9
    for hip in (-1000 * p.HIP_X, 1000 * p.HIP_X):
        for x0, x1, y1, y0, z0, z1 in boxes:
            w = hip + x[:, 1]
            out = [np.maximum(np.maximum(lo - v, v - hi), 0) for v, lo, hi in ((w, x0, x1), (y, y0, y1), (z, z0, z1))]
            gap = min(gap, np.sqrt(sum(o**2 for o in out)).min() - R)
    return gap


def report(x, q):
    l, rad = bend(x)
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
    print("| hip, deg | length, mm | bend radius, mm | stands out to r, mm | to the stops, mm | to the deck, head, pouch, mm |\n|---|---|---|---|---|---|")
    for q in np.linspace(lo, hi, 12):
        x = loop(q)
        l, rad, far, dep, near = report(x, q)
        gap = deck_gap(x)
        ok = gap > 2 and rad >= BEND_MIN and l < LENGTH * 1.01 and dep < 0.6 and near > 2
        bad += not ok
        print(f"| {degrees(q):.0f} | {l:.1f} | {rad:.0f} | {far:.0f} | {near:.0f} | {gap:.0f} |{'' if ok else f' FAIL (inside the housing by {dep:.1f})'}")
    print("\n| knee, deg | length, mm | bend radius, mm | from the knee axis, mm | above the thigh, mm | dips into the rod, mm |\n|---|---|---|---|---|---|")
    knees, found, x = np.linspace(p.KNEE_RANGE[1] + 2 * STOP_GAP, p.KNEE_RANGE[0] - 2 * STOP_GAP, 12), {}, None
    for q in [*knees, *knees[-2::-1]]:                          # there and back: each angle starts from both neighbours, the lower energy stays
        found[q] = min([foot_loop(q, x), *([found[q]] if q in found else [])], key=lambda r: r[0])
        x = found[q][1]
    for q in knees:
        x = found[q][1]
        l, rad = bend(x)
        ok = rad >= FOOT_BEND and l.sum() < FOOT_WIRE_L * 1.02 and under(x, q)[3:-3].max() < 0.7
        bad += not ok
        print(f"| {degrees(q):.0f} | {l.sum():.1f} | {rad:.0f} | {np.hypot(x[:, 0], x[:, 1]).max():.0f} | {x[:, 2].max() - THIGH_T:.0f} | {under(x, q)[3:-3].max():.1f} |{'' if ok else ' FAIL'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
