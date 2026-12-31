"""Stand-in for build123d that records what mech/build.py does instead of computing it.

The part functions of mech/build.py use a handful of build123d names. Imported through this module they return the list of
boxes, cylinders and extrusions a part is made of; emit() replays the list as SolidCraft features. So a part is described
once and built by two geometry kernels, and cad/build.py compares the volumes.
"""
import importlib.util
import sys
import types
from math import cos, pi, radians, sin
from pathlib import Path

MECH = Path(__file__).resolve().parent.parent / "mech"
EPS = 1e-9


def mat(r, o):
    return [[*r[i], o[i]] for i in range(3)] + [[0, 0, 0, 1]]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


class Place:
    def __init__(self, m):
        self.m = m

    @property
    def position(self):
        return types.SimpleNamespace(X=self.m[0][3], Y=self.m[1][3], Z=self.m[2][3])

    def __mul__(self, other):
        return Place(mul(self.m, other.m)) if isinstance(other, Place) else other.moved(self.m)


def Pos(x=0.0, y=0.0, z=0.0):  # noqa: N802
    return Place(mat([[1, 0, 0], [0, 1, 0], [0, 0, 1]], [x, y, z]))


def Rot(x=0.0, y=0.0, z=0.0):  # noqa: N802
    (a, b), (c, d), (e, f) = ((cos(radians(v)), sin(radians(v))) for v in (x, y, z))
    rx = mat([[1, 0, 0], [0, a, -b], [0, b, a]], [0, 0, 0])
    ry = mat([[c, 0, d], [0, 1, 0], [-d, 0, c]], [0, 0, 0])
    rz = mat([[e, -f, 0], [f, e, 0], [0, 0, 1]], [0, 0, 0])
    return Place(mul(rx, mul(ry, rz)))


class Shape:
    def _with(self, op, other):
        out = [("+", self)] if isinstance(self, Solid) else list(self.ops)
        return Tree(out + [(op, s) for s in (other if isinstance(other, (list, tuple)) else [other])])

    def __add__(self, other):
        return self._with("+", other)

    def __sub__(self, other):
        return self._with("-", other)


class Solid(Shape):
    """box: size; cyl: radius and height, axis through the bottom centre; ext: polygon and height."""

    def __init__(self, kind, data, m):
        self.kind, self.data, self.m = kind, data, m

    def moved(self, m):
        return Solid(self.kind, self.data, mul(m, self.m))

    def dir(self, *v):
        return [sum(self.m[i][k] * v[k] for k in range(3)) for i in range(3)]

    def at(self, *q):
        return [a + self.m[i][3] for i, a in enumerate(self.dir(*q))]


class Tree(Shape):
    def __init__(self, ops):
        self.ops = ops

    def moved(self, m):
        return Tree([(op, s.moved(m)) for op, s in self.ops])

    def flat(self):
        """The same shape with nested sums written out; only a sum that contains a cut has to stay a body of its own."""
        out = []
        for op, s in self.ops:
            if isinstance(s, Tree) and all(o == "+" for o, _ in s.flat()):
                out += [(op, q) for _, q in s.flat()]
            else:
                out.append((op, s))
        return out


def Box(x, y, z):  # noqa: N802
    return Solid("box", (x, y, z), Pos().m)


def Cylinder(r, h, align=None):  # noqa: N802
    return Solid("cyl", (r, h), Pos(0, 0, 0 if align else -h / 2).m)


class Plane:
    def __init__(self, origin=(0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, 0, 1)):
        x, z = x_dir, z_dir
        y = (z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0])
        self.m = mat([[x[i], y[i], z[i]] for i in range(3)], origin)

    def __mul__(self, pts):
        return self, pts


Plane.XY = Plane()


def load():
    """mech/build.py on top of the names above."""
    fake = types.ModuleType("build123d")
    line = lambda *pts, close: types.SimpleNamespace(edges=lambda: pts)  # noqa: E731
    fake.__dict__.update(Align=types.SimpleNamespace(CENTER=0, MIN=1), Box=Box, Cylinder=Cylinder, Plane=Plane, Pos=Pos, Rot=Rot, Polyline=line,
                         Wire=lambda e: e, Face=lambda w: w, extrude=lambda f, h: Solid("ext", (f[1], h), f[0].m), Compound=None, export_step=None, export_stl=None)
    sys.path.insert(0, str(MECH))
    real = sys.modules.get("build123d")
    sys.modules["build123d"] = fake
    spec = importlib.util.spec_from_file_location("mech_build", MECH / "build.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    if real:
        sys.modules["build123d"] = real
    else:
        del sys.modules["build123d"]
    return m


def r(v):
    return [round(q, 6) + 0.0 for q in v]


def emit(s, body, shape, label=None):
    """Features of one body. s: sc.Script."""
    label = label or body
    ops = shape.flat() if isinstance(shape, Tree) else [("+", shape)]
    for n, (op, q) in enumerate(ops):
        name = f"{label}: {n + 1}"
        if isinstance(q, Tree):
            if op == "-":
                raise ValueError(f"{name}: a cut by a body with cuts is not needed so far")
            tmp = f"{body}~{n}"
            if n == 0:
                emit(s, body, q, name)
                continue
            emit(s, tmp, q, name)
            s("solid.combine", target=body, tools=[tmp], operation="join", name=f"{name} сложение")
            s.body = body
            continue
        kw = dict(operation="new", body_name=body) if n == 0 else dict(operation="join" if op == "+" else "cut", targets=[body])
        if q.kind == "box" and any(EPS < abs(v) < 1 - EPS for row in q.m[:3] for v in row[:3]):          # turned: solid.box is only square to the axes
            x, y, z = q.data
            m = mul(q.m, Pos(0, 0, -z / 2).m)
            q = Solid("ext", ([(-x / 2, -y / 2), (x / 2, -y / 2), (x / 2, y / 2), (-x / 2, y / 2)], z), m)
        if q.kind == "box":
            a, b = q.at(*(-v / 2 for v in q.data)), q.at(*(v / 2 for v in q.data))
            lo, hi = [min(v) for v in zip(a, b)], [max(v) for v in zip(a, b)]
            s("solid.box", length=round(hi[0] - lo[0], 6), width=round(hi[1] - lo[1], 6), height=round(hi[2] - lo[2], 6), corner=r(lo),
              name=f"{name} {'коробка' if op == '+' else 'вырез'}", **kw)
        elif q.kind == "cyl":
            s("solid.cylinder", diameter=round(2 * q.data[0], 6), height=round(q.data[1], 6), base=r(q.at(0, 0, 0)), axis=r(q.dir(0, 0, 1)),
              name=f"{name} {'цилиндр' if op == '+' else 'отверстие'}", **kw)
        else:
            pts, h = q.data
            s("sketch.create", plane={"origin": r(q.at(0, 0, 0)), "x_dir": r(q.dir(1, 0, 0)), "y_dir": r(q.dir(0, 1, 0))}, name=f"{name} эскиз")
            s("sketch.line", points=[r(v) for v in pts], closed=True)
            if len(pts) < 20:
                s("sketch.auto_constrain")
            s("sketch.finish")
            s("solid.extrude", sketch=f"{name} эскиз", distance=round(h, 6), name=f"{name} профиль", **kw)
    s.body = body


def volume(shape):
    """Only for bought parts, whose pieces do not overlap much: density of the substitute material."""
    size = {"box": lambda v: v[0] * v[1] * v[2], "cyl": lambda v: pi * v[0] ** 2 * v[1]}
    return sum((1 if op == "+" else -1) * size[q.kind](q.data) for op, q in shape.flat())
