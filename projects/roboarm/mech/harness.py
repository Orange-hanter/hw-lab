# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "scipy"]
# ///
"""Cable loops of the six joints over their whole travel.

    uv run mech/harness.py            table per joint and angle, exit 1 if a loop is pulled tight, bent too sharply or cuts into a part
    uv run mech/harness.py --fit      shortest and longest loop that pass, 5 mm steps

A bundle is an elastic rod of fixed length between two tie saddles, one on each side of the joint: bending energy, stiff in tension,
pushed out of the parts of both links. A tie holds a point, not a direction: the direction is fixed 10 mm further on, where the bundle lies on the link. The parts are the ones of mech/build.py, turned into distance fields through cad/kernel.py.
Left out: weight (the widest bundle weighs about 1 g per cm), twist, and the stiffness that a bundle gains when it is tied.
"""
import itertools
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from math import degrees
from pathlib import Path

for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[_v] = "1"          # matrices of 30 x 3: threads only make the run dozens of times slower

import numpy as np  # noqa: E402
from scipy.ndimage import distance_transform_edt, map_coordinates  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "cad"))
import kernel  # noqa: E402

B = kernel.load()
p = B.p
STEP, REACH = 1.0, 60.0           # mm: cell of the distance fields, half side of the cube around a saddle
SEG = 2.0                         # mm, length of a rod segment
TAIL = 5                          # segments beyond each tie, up to where the bundle lies still
FILM = 0.5                        # mm, a bundle is kept this far off the parts, also on its saddles
CUTS = 0.8                        # mm a bundle may sink into a part: one cell of the field
SLACK = 1.01                      # a loop longer than its own length is pulled tight
LINKS = ("base", "turret", "upper", "forearm", "carrier", "tool", "grip")
JOINTS = {                        # joint: saddles (link, number), servos whose leads cross it, length of the loop
    0: (("base", 0), ("turret", 0), 6),
    1: (("turret", 1), ("upper", 0), 5),
    2: (("upper", 1), ("forearm", 0), 4),
    3: (("forearm", 1), ("carrier", 0), 3),
    4: (("carrier", 0), ("tool", 0), 2),
    5: (("tool", 0), ("grip", 0), 1),
}


# ------------------------------------------------------------------ parts as distance fields
def hit(s, q):
    """Which of the points lie in a primitive of cad/kernel.py."""
    m = np.array(s.m)
    x = (q - m[:3, 3]) @ m[:3, :3]
    if s.kind == "box":
        return (np.abs(x) <= np.array(s.data) / 2).all(1)
    if s.kind == "cyl":
        return (x[:, 2] >= 0) & (x[:, 2] <= s.data[1]) & ((x[:, :2] ** 2).sum(1) <= s.data[0] ** 2)
    pts, h = s.data
    ins = np.zeros(len(x), bool)
    for (x0, y0), (x1, y1) in zip(pts, [*pts[1:], pts[0]]):
        if y0 != y1:
            ins ^= ((y0 > x[:, 1]) != (y1 > x[:, 1])) & (x[:, 0] < (x1 - x0) * (x[:, 1] - y0) / (y1 - y0) + x0)
    return ins & (x[:, 2] >= 0) & (x[:, 2] <= h)


def solid(shape, q):
    if not isinstance(shape, kernel.Tree):
        return hit(shape, q)
    out = np.zeros(len(q), bool)
    for op, s in shape.flat():
        todo = np.flatnonzero(out if op == "-" else ~out)
        out[todo[solid(s, q[todo])]] = op == "+"
    return out


def corners(shape):
    """Points that span the shape, generously."""
    for _, s in shape.flat() if isinstance(shape, kernel.Tree) else [("+", shape)]:
        if isinstance(s, kernel.Tree):
            yield from corners(s)
        elif s.kind == "box":
            yield from (s.at(*(i * v / 2 for i, v in zip(k, s.data))) for k in np.ndindex(2, 2, 2) for k in [[2 * v - 1 for v in k]])
        elif s.kind == "cyl":
            yield from (s.at(a * s.data[0], b * s.data[0], z) for a in (-1, 1) for b in (-1, 1) for z in (0, s.data[1]))
        else:
            yield from (s.at(x, y, z) for x, y in s.data[0] for z in (0, s.data[1]))


class Field:
    """Signed distance to the parts of a link, mm, outside positive, in a cube around one saddle."""

    def __init__(self, parts, centre):
        self.lo = np.round(centre) - REACH
        n = (round(2 * REACH / STEP) + 1,) * 3
        full = np.zeros(n, bool)
        for s in parts:
            k = (np.array(list(corners(s))) - self.lo) / STEP
            a, b = np.clip(np.floor(k.min(0)), 0, n).astype(int), np.clip(np.ceil(k.max(0)) + 1, 0, n).astype(int)
            if (b <= a).any():
                continue
            cells = np.stack(np.meshgrid(*(self.lo[i] + STEP * np.arange(a[i], b[i]) for i in range(3)), indexing="ij"), -1)
            full[a[0]:b[0], a[1]:b[1], a[2]:b[2]] |= solid(s, cells.reshape(-1, 3)).reshape(cells.shape[:3])
        self.d = (distance_transform_edt(~full) - distance_transform_edt(full) + np.where(full, 0.5, -0.5)) * STEP
        self.g = np.stack(np.gradient(self.d, STEP), -1)

    def __call__(self, x):
        u = np.clip((x - self.lo) / STEP, 0, self.d.shape[0] - 1.001)
        g = self.g[tuple(np.round(u).astype(int).T)]
        return map_coordinates(self.d, u.T, order=1), g


def field(link, n):
    """Parts of a link around its saddle n; the gripper with its jaws at once closed, half open and open."""
    parts = B.links()[link]
    shapes = list(parts.values()) if link != "grip" else [s for gap in (0.0, 12.5, 25.0) for k, s in B.grip_at(parts, gap).items() if k != "pinion"]
    return Field(shapes, np.array(B.CLAMPS[link][n][0]))


def strangers(job):
    """Loop n against the links next to its own two and against the next loop: smallest gap in mm and its pose."""
    n, loops, other = job
    i, r = LINKS.index(JOINTS[n][0][0]), loops[n][1]
    flds = [] if other is None else [field(other, 0)]
    near = (1e9, None)
    span = range(min(i, LINKS.index(other)) if other else i, max(i + 1, LINKS.index(other)) if other else i + 2)
    ang = {k: [round(float(v), 1) for v in sorted(loops[k][0])] for k in span if k < 6}
    for pose in itertools.product(*(ang[k][::3] for k in ang)):
        q = [0.0] * 6
        for k, v in zip(ang, pose):
            q[k] = np.radians(v)
        f = B.frames(q)
        x = loops[n][0][dict(zip(ang, pose))[n]][TAIL:-TAIL]
        w = np.array(f[LINKS[i]].m)
        x = x @ w[:3, :3].T + w[:3, 3]
        if other is None:
            m = np.array(f[JOINTS[n + 1][0][0]].m)
            y = loops[n + 1][0][dict(zip(ang, pose))[n + 1]][TAIL:-TAIL] @ m[:3, :3].T + m[:3, 3]
            skip = 8                                           # the two share a link: they run side by side near its ties
            gap = np.linalg.norm(x[:-skip, None] - y[None, skip:], axis=2).min() - r - loops[n + 1][1]
        else:
            m = np.array(f[other].m)
            u = (x - m[:3, 3]) @ m[:3, :3]
            u = u[(np.abs(u - flds[0].lo - REACH) < REACH).all(1)]    # further away than the cube: no contact
            gap = flds[0](u)[0].min() - r if len(u) else REACH / 2
        if gap < near[0]:
            near = (gap, pose)
    return n, other or f"loop of θ{n + 2}", near


# ------------------------------------------------------------------ the rod
def saddle(link, n, r):
    """Centre of the bundle on a saddle and its direction towards the gripper, link frame."""
    q, normal, turn = B.CLAMPS[link][n]
    m = np.array(B.clamp(q, normal, turn).m)
    return m[:3, 3] + m[:3, 2] * (B.SADDLE[2] + r + FILM), m[:3, 0]


def residuals(x, ties, h, r, fields):
    """The energy of the rod is half the sum of their squares. Returns them with the Jacobian over all coordinates."""
    n = len(x)
    e = np.diff(x, axis=0)
    l = np.linalg.norm(e, axis=1)
    k = 200.0 ** 0.5
    res, jac = [k * (l - h)], [np.zeros((n - 1, n, 3))]                # tension
    i = np.arange(n - 1)
    u = k * e / l[:, None]
    jac[0][i, i], jac[0][i, i + 1] = -u, u
    b, i = 10.0 ** 0.5, np.arange(n - 2)                               # bending
    for a in range(3):
        m = np.zeros((n - 2, n, 3))
        m[i, i, a], m[i, i + 1, a], m[i, i + 2, a] = b, -2 * b, b
        res.append(b * (x[2:, a] - 2 * x[1:-1, a] + x[:-2, a]))
        jac.append(m)
    for i, q in ((TAIL, ties[0]), (n - 1 - TAIL, ties[1])):            # ties
        m = np.zeros((3, n, 3))
        m[range(3), i, range(3)] = k
        res.append(k * (x[i] - q))
        jac.append(m)
    for fld, t in fields:                                              # parts
        d, g = fld((x - t[:3, 3]) @ t[:3, :3])
        dep = np.maximum(r + FILM - d, 0)
        m, i = np.zeros((n, n, 3)), np.flatnonzero(dep)
        m[i, i] = -(50.0 ** 0.5) * (g @ t[:3, :3].T)[i]
        res.append(50.0 ** 0.5 * dep)
        jac.append(m)
    return np.concatenate(res), np.concatenate(jac)[:, 2:-2].reshape(-1, 3 * (n - 4))


def relax(x, ends, *args):
    """Levenberg-Marquardt down to rest. Gradient descent of any kind stops early here: the rod is far stiffer along than across."""
    x = np.vstack([ends[0], ends[1], x[2:-2], ends[2], ends[3]])
    res, jac = residuals(x, *args)
    f, lam, still = res @ res, 1.0, 0
    for _ in range(600):
        a = jac.T @ jac
        a[np.diag_indices_from(a)] += lam
        dx = np.linalg.solve(a, -jac.T @ res).reshape(-1, 3)
        dx *= min(1.0, 3.0 / np.abs(dx).max())                         # no jumps through a wall
        y = x.copy()
        y[2:-2] += dx
        r2, j2 = residuals(y, *args)
        f2 = r2 @ r2
        if f2 < f:
            still = still + 1 if np.abs(dx).max() < 2e-3 or f - f2 < 1e-7 * f else 0
            x, res, jac, f, lam = y, r2, j2, f2, max(lam / 4, 1e-6)
        else:
            lam *= 5
        if still > 4 or lam > 1e9:
            break
    else:
        raise RuntimeError("the rod did not come to rest")
    return x


def report(x, r, fields):
    e = np.diff(x, axis=0)
    l = np.linalg.norm(e, axis=1)
    u = e / l[:, None]
    turn = np.arccos(np.clip((u[1:] * u[:-1]).sum(1), -1, 1))
    bend = (l[:-1] / np.maximum(turn, 1e-6)).min()
    deep = max((r - fld((x - m[:3, 3]) @ m[:3, :3])[0]).max() for fld, m in fields)
    return l[TAIL:-TAIL].sum(), bend, deep


def travel(job):
    """One joint over its travel, starting from the middle both ways: every pose starts from the loop of the one before."""
    n, length = job
    a, b, servos = JOINTS[n]
    r = B.bundle(servos) / 2
    fa, fb = field(*a), field(*b)
    h = length / round(length / SEG)
    j, rows = p.JOINTS[n], {}
    lo, hi = degrees(j.lo), degrees(j.hi)
    mid = (lo + hi) / 2
    for end in (lo, hi):
        x = None
        for q in np.linspace(mid, end, 7):
            pose = [0.0] * 6
            pose[n] = np.radians(q)
            f = B.frames(pose)
            inv = np.linalg.inv(np.array(f[a[0]].m))
            m = inv @ np.array(f[b[0]].m)
            (s0, t0), (s1, t1) = saddle(*a, r), saddle(*b, r)
            s1, t1 = m[:3, :3] @ s1 + m[:3, 3], m[:3, :3] @ t1
            ends = (s0 - TAIL * h * t0, s0 - (TAIL - 1) * h * t0, s1 + (TAIL - 1) * h * t1, s1 + TAIL * h * t1)
            fields = ((fa, np.eye(4)), (fb, m))
            if x is None:                                # a bow that stands out on the cable side of the arm
                s = np.linspace(0, 1, round(length / h) + 1)[:, None]
                out = np.array([-1.0, 0, 0.3]) if n == 0 else np.array([0, -1.0, 0])
                x = s0 + (s1 - s0) * s + out * np.sin(np.pi * s) * max(0.0, length ** 2 - ((s1 - s0) ** 2).sum()) ** 0.5 * 0.55
                k = h * np.arange(TAIL, 0, -1)[:, None]
                x = np.vstack([s0 - k * t0, x, s1 + k[::-1] * t1])
            try:
                x = relax(x, ends, (s0, s1), h, r, fields)
            except RuntimeError:
                return n, length, {}
            l, bend, deep = report(x, r, fields)
            g = (np.linalg.inv(m)[:3, :3] @ x.T).T + np.linalg.inv(m)[:3, 3]
            rows[round(q, 1)] = (l / length, bend, deep, -min(x[:, 1].min(), g[:, 1].min()), x, r)
    return n, length, dict(sorted(rows.items()))


def passes(row):
    return row[0] <= SLACK and row[1] >= B.BEND_MIN and row[2] <= CUTS


def jobs():
    return int(os.environ.get("PYTEST_XDIST_AUTO_NUM_WORKERS", 4))


def main():
    fit = "--fit" in sys.argv
    only = [int(v) - 1 for v in sys.argv[1:] if v.isdigit()] or list(JOINTS)
    todo = [(n, B.LOOPS[n] + d) for n in only for d in (0, -B.LOOP_TOL, B.LOOP_TOL)] if not fit else [(n, float(v)) for n in only for v in range(50, 131, 5)]
    bad, loops = 0, {}
    if not fit:
        print("| joint | leads | bundle, mm | loop, mm | tightest bend, mm | at, deg | deepest in a part, mm | stands out to, mm |\n|---|---|---|---|---|---|---|---|")
    with ProcessPoolExecutor(jobs()) as pool:
        for n, length, rows in pool.map(travel, todo):
            if not rows:
                bad += 1
                print(f"| θ{n + 1} {p.JOINTS[n].name} | {length:.0f} mm: FAIL, the rod did not come to rest")
                continue
            ok = all(map(passes, rows.values()))
            at = min(rows, key=lambda q: rows[q][1])
            line = (f"| θ{n + 1} {p.JOINTS[n].name} | {JOINTS[n][2]} | {2 * rows[at][5]:.1f} | {length:.0f} | {rows[at][1]:.0f} | {at:.0f} | "
                    f"{max(v[2] for v in rows.values()):.1f} | {max(v[3] for v in rows.values()):.0f} |")
            bad += not ok
            if not fit and length != B.LOOPS[n]:
                if not ok:
                    print(line, "FAIL within the tolerance of the length")
                continue
            loops[n] = ({q: v[4] for q, v in rows.items()}, rows[at][5])
            print(line, "" if ok else "FAIL " + ", ".join(f"{q:.0f} deg: x{v[0]:.3f} bend {v[1]:.0f} in {v[2]:.1f}" for q, v in rows.items() if not passes(v))[:150])
        if fit or len(loops) < 6:
            return 1 if bad and not fit else 0
        near = [(n, loops, LINKS[k]) for n in loops for k in (n - 1, n + 2) if 0 <= k < 7] + [(n, loops, None) for n in range(5)]
        print("\n| loop | other part | smallest gap, mm | joints, deg |\n|---|---|---|---|")
        for n, name, (gap, pose) in pool.map(strangers, near):
            bad += gap < 0
            print(f"| θ{n + 1} | {name} | {gap:.0f} | {pose} |", "" if gap >= 0 else "FAIL")
    print("\n| lead | loops crossed | along the arm, mm | cut to, mm |\n|---|---|---|---|")
    for k, name in enumerate(("θ2", "θ3", "θ4", "θ5", "θ6", "gripper"), 1):
        way, cut = B.lead(k)
        print(f"| {name} | {k} | {way:.0f} | {cut:.0f} |")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
