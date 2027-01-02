"""Drawing helpers: every part sheet is written in the part's own coordinates, wherever the part stands in the assembly."""
from math import hypot, pi

from sc import Session, run

CELLS = {"title": "Наименование", "reference": "Обозначение", "document_type": "Вид документа", "created_by": "Разработал",
         "approved_by": "Утвердил", "date_of_issue": "Дата", "language": "Язык", "sheet": "Лист", "material": "Материал",
         "finish": "Покрытие", "mass": "Масса", "scale": "Масштаб", "units": "Размеры в", "legal_owner": "Проект",
         "general_tolerances": "Неуказанные предельные отклонения", "projection": "Проекция", "revision": "Изм.", "status": "Стадия",
         "department": "Раздел", "type": "Тип"}
IDENTITY = [[float(i == j) for j in range(4)] for i in range(4)]
HEAD = {"item": "Поз.", "quantity": "Кол.", "name": "Наименование", "description": "Описание", "part_number": "Обозначение",
        "material": "Материал", "mass": "Масса, г", "ballooned": ""}
PRINTED = "ISO 2768-m обработанные; печатные ±0,2 мм до 50, ±0,3 мм свыше"


def num(v, n=2):
    s = f"{v:.{n}f}"
    return (s.rstrip("0").rstrip(".") if "." in s else s).replace(".", ",").replace("-", "−")


def field(source, key):
    return {"field": {"source": source, "key": key}}


class Model:
    """Placed parts of a design with their edges and faces, so that annotations pick real geometry and not guessed points."""

    def __init__(self, path):
        self.path = str(path)
        self.comps = run([{"command": "component.list", "params": {"compact": True}}], src=path)[0]["components"]
        self.occ, self.id, self.geo = {}, {}, {}
        for c in self.comps:
            for o in c["occurrences"]:
                self.occ[o["id"]] = (c, o)
                self.id[o["name"]] = o["id"]
        self.up = {c["id"]: c for c in self.comps}
        self.bodies, self.mass = {}, {}
        whole = run([{"command": "component.properties", "params": {"component": "root"}}], src=path)[0]
        self.size = [b - a for a, b in zip(whole["total"]["bbox"]["min"], whole["total"]["bbox"]["max"])]
        for b in whole["bodies"]:
            self.bodies.setdefault(b["component"], []).append((b["name"], b["path"]))
            if b["path"] == self.bodies[b["component"]][0][1]:           # one placement
                self.mass[b["component"]] = self.mass.get(b["component"], 0) + (b.get("mass_g") or 0)

    def chain(self, i, inside=None):
        """Occurrence ids from the root and the frame. Of a repeated parent the first placement is taken, or the one named."""
        path, m = [], None
        while True:
            c, o = self.occ[i]
            t = [list(r) for r in zip(*o.get("transform", IDENTITY))]
            path.insert(0, i)
            m = t if m is None else [[sum(t[a][k] * m[k][b] for k in range(4)) for b in range(4)] for a in range(4)]
            up = self.up.get(o["parent"])
            if not up or not up["occurrences"]:
                return path, m
            i = next((o["id"] for o in up["occurrences"] if o["name"] == inside), up["occurrences"][0]["id"])

    def load(self, names):
        """Edges and faces of the bodies of these parts, in part coordinates."""
        todo = []
        for name in names:
            c = self.occ[self.id[name if ":" in name else f"{name}:1"]][0]["id"]
            if c not in self.geo and c in self.bodies:
                self.geo[c] = ([], [])
                todo += [(c, body, path) for body, path in self.bodies[c]]
        res = run([{"command": f"model.{k}", "params": {"body": b}} for _, b, _ in todo for k in ("edges", "faces")], src=self.path) if todo else []
        for n, (c, body, path) in enumerate(todo):
            m = self.chain(path[-1])[1]
            loc = lambda q: [sum(m[k][i] * (q[k] - m[k][3]) for k in range(3)) for i in range(3)]  # noqa: E731, B023
            vec = lambda q: [sum(m[k][i] * q[k] for k in range(3)) for i in range(3)]  # noqa: E731, B023
            for e in res[2 * n]["edges"]:
                self.geo[c][0].append(Edge(body, e["index"], loc(e["start"]), loc(e["mid"]), loc(e["end"]), e["length"]))
            for f in res[2 * n + 1]["faces"]:
                y = f.get("cylinder")
                self.geo[c][1].append({"body": body, "index": f["index"], "c": loc(f["centroid"]), "n": vec(f["plane_normal"]) if f.get("plane_normal") else None,
                                       "cyl": (loc(y["origin"]), vec(y["axis"]), y["radius"]) if y else None})


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def norm(a):
    return dot(a, a) ** 0.5


class Edge:
    """Line or arc rebuilt from its start, middle and end."""

    def __init__(self, body, index, a, m, b, length):
        self.body, self.index, self.length = body, index, length
        chord = norm(sub(b, a))
        self.curved = length > chord * 1.00001 + 1e-6
        self.whole = chord < 1e-6
        if not self.curved:
            self.pts = [[x + (y - x) * k / 40 for x, y in zip(a, b)] for k in range(1, 40)]
        elif self.whole:                          # full circle
            self.c = [(x + y) / 2 for x, y in zip(a, m)]
            self.r = norm(sub(a, m)) / 2
            flat = [k for k in (2, 0, 1) if abs(a[k] - m[k]) < 1e-6]
            self.flat = flat[0] if flat else None  # the axis the circle is square to; round features here run along x, y or z
            self.seam = a
            self.pts = [m]
        else:
            u, v = sub(m, a), sub(b, a)
            w = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
            ww = dot(w, w) or 1e-12
            k1, k2 = dot(v, v) * dot(u, sub(u, v)) / (2 * ww), -dot(u, u) * dot(v, sub(u, v)) / (2 * ww)
            self.c = [a[i] + k1 * u[i] * -1 * -1 + k2 * v[i] for i in range(3)]
            self.r = norm(sub(a, self.c))
            self.pts = [m, *[self._mid(a, m, t) for t in (0.3, 0.6)], *[self._mid(m, b, t) for t in (0.4, 0.7)]]

    def _mid(self, a, b, t):
        q = [x + (y - x) * t for x, y in zip(a, b)]
        w = sub(q, self.c)
        n = norm(w) or 1.0
        return [c + self.r * x / n for c, x in zip(self.c, w)]

    def near(self, q):
        """Distance to q and the point of the edge closest to it."""
        if self.whole:
            w = sub(q, self.c)
            if self.flat is not None:
                w[self.flat] = 0.0
            n = norm(w)
            s = [c + self.r * x / n for c, x in zip(self.c, w)] if n > 1e-9 else self.pts[0]
            if norm(sub(s, self.seam)) < 0.02 * self.r:       # not on the seam, where the edge of the wall ends too
                s = self.near([x + 0.06 * self.r * (k != self.flat) for k, x in enumerate(s)])[1]
            return norm(sub(q, s)), s
        s = min(self.pts, key=lambda x: norm(sub(q, x)))
        return norm(sub(q, s)), s


class Part:
    """A placed part. Hints are points in part coordinates; the nearest edge or face of the right kind is taken."""

    def __init__(self, model, name, nth=1, inside=None):
        self.name, self.model = name, model
        self.placed = f"{name}:{nth}"
        i = model.id[self.placed]
        self.component = model.occ[i][0]["id"]
        self.path, self.m = model.chain(i, inside)

    def at(self, q, w=1):
        return [sum(self.m[i][k] * v for k, v in enumerate((*q, w))) for i in range(3)]

    def _edge(self, q, curved=None, reach=1.5):
        self.model.load([self.placed])
        d, s, e = min(((*e.near(q), e) for e in self.model.geo[self.component][0] if curved is None or e.curved == curved), key=lambda x: x[0])
        if d > reach:
            print(f"far pick: {self.name} {[round(v, 2) for v in q]} -> {d:.2f} mm to edge {e.index}")
        return e, s

    def pick(self, *q, curved=None):
        e, _ = self._edge(q, curved)
        return {"body": e.body, "index": e.index, "path": self.path}

    def spot(self, *q, reach=6.0):
        """A point on an edge, for arrows."""
        _, s = self._edge(q, None, reach)
        return {"point": self.at(s), "path": self.path}

    def face(self, *q):
        self.model.load([self.placed])

        def miss(f):
            if f["n"]:
                return abs(dot(sub(q, f["c"]), f["n"])), norm(sub(q, f["c"]))
            if f["cyl"]:
                o, a, r = f["cyl"]
                w = sub(q, o)
                k = dot(w, a)
                return abs(norm([x - k * y for x, y in zip(w, a)]) - r), abs(dot(sub(q, f["c"]), a))
            return 1e9, 1e9
        f = min(self.model.geo[self.component][1], key=lambda f: (round(miss(f)[0], 2), miss(f)[1]))
        if miss(f)[0] > 0.3:
            print(f"far face: {self.name} {[round(v, 2) for v in q]} -> {miss(f)[0]:.2f} mm")
        return {"body": f["body"], "index": f["index"], "path": self.path}


class Ink:
    def __init__(self):
        self.p = []

    def line(self, *pts, kind="visible"):
        segs = [{"type": "line", "a": list(a), "b": list(b)} for a, b in zip(pts, pts[1:])]
        self.p.append({"stroke": {"path": segs, "closed": False, "line": kind}})

    def circle(self, x, y, r, kind="visible"):
        self.p.append({"stroke": {"path": [{"type": "arc", "center": [x, y], "radius": r, "start": 0, "sweep": 2 * pi}], "closed": True, "line": kind}})

    def arc(self, x, y, r, a, b, kind="thin"):
        self.p.append({"stroke": {"path": [{"type": "arc", "center": [x, y], "radius": r, "start": a, "sweep": b - a}], "closed": False, "line": kind}})

    def text(self, x, y, s, cap=3.0, align="left"):
        self.p.append({"text": {"at": [x, y], "content": [{"text": s}], "cap_mm": cap, "align": align}})

    def pivot(self, x, y, r=1.8):
        self.circle(x, y, r)

    def ground(self, x0, x1, y, up=1):
        self.line((x0, y), (x1, y))
        n = int((x1 - x0) / 3)
        for i in range(n):
            q = x0 + 3 * i + 1.5
            self.line((q, y), (q + 2, y + 3 * up), kind="thin")


S = 0.5 ** 0.5
LOOK = {"top": ((0, 0, -1), (0, 1, 0)), "bottom": ((0, 0, 1), (0, 1, 0)), "front": ((0, 1, 0), (0, 0, 1)), "top45": ((0, 0, -1), (-S, S, 0)), "bottom45": ((0, 0, 1), (-S, S, 0)),
        "right": ((-1, 0, 0), (0, 0, 1)),
        "left": ((1, 0, 0), (0, 0, 1)), "iso": ((-1, 1, -0.9), (0, 0, 1)), "iso_left": ((-1, -1, -0.9), (0, 0, 1)), "iso_low": ((-1, 1, 0.9), (0, 0, 1))}


class Drawing:
    project = "robodog"

    def __init__(self, path, name, skip=False):
        self.q = Session(path)
        self.q.skip = skip
        self.name, self.first, self.sheets, self.letters, self.right, self.pos = name, True, [], {}, {}, {}
        self.model = Model(path)

    def part(self, name, nth=1, inside=None):
        return Part(self.model, name, nth, inside)

    def sheet(self, name, size, part=None, portrait=False, scale=None, kind="Чертёж детали", title=None, number=None, tolerances=PRINTED):
        orient = "portrait" if portrait else "landscape"
        if self.first:
            self.q("drawing.create", ref="id", name=self.name, template=f"iso-{size}-assembly", language="ru", projection="first", units="mm",
                   reply="short", first_sheet_name=name, first_sheet_paper={"size": {"standard": size}, "orientation": orient})
            self.q.flush()
            self.q.prelude = [{"command": "drawing.open", "params": {"drawing": self.name, "reply": "short"}}]
            for k, v in (("organization", self.project),):
                self.q("drawing.properties.set", key=k, value=v)
            now = self.q.ask("drawing.inspect")
            block, profile = now["sheets"][0]["title_block"], now["profile"]
            profile.update(id="robodog", name="ISO, decimal comma")
            profile["number"].update(marker="comma", trailing_zeros=False)
            self.q("drawing.set", profile=profile)
            for c in block["cells"]:
                if c.get("label") and c["name"] in CELLS:
                    c["label"]["text"] = CELLS[c["name"]]
                if c["name"] == "reference":
                    c["kind"]["text"]["content"] = [field("component", "part_number")]
            self.block, self.first = block, False
        else:
            self.q("drawing.sheet.add", name=name, size={"standard": size}, orientation=orient)
        over = {"document_type": kind, "general_tolerances": tolerances}
        over["title"] = title or part.name
        if number:
            over["reference"] = number
        if not part:
            over["material"] = "см. спецификацию"
        else:
            over["mass"] = f"{self.model.mass[part.component]:.1f} г".replace(".", ",")
        self.q("drawing.sheet.set", sheet=name, title_block=self.block, title_block_overrides=over, scale=scale)
        if part:
            self.q("drawing.sheet.set", sheet=name, documents={"source": self.source(), "component": part.component})
        self.cur, self.on = name, part
        self.sheets.append(name)

    def source(self):
        if not hasattr(self, "_src"):
            self._src = self.q.ask("drawing.inspect")["sheets"][0]["documents"]["source"]
        return self._src

    # ---- views
    def view(self, look, x, y, part=None, **kw):
        p = part or self.on
        a, b = LOOK[look] if isinstance(look, str) else look
        if p:
            view = {"direction": p.at(a, 0), "up": p.at(b, 0), "origin": p.at((0, 0, 0))}
            kw.setdefault("source", {"occurrences": [p.path]})
        else:
            view = look if look in ("top", "bottom", "front", "right", "left", "iso") else {"direction": list(a), "up": list(b)}
        v = self.q("drawing.view.base", ref="view", sheet=self.cur, view=view, position_mm=[x, y], **kw)
        self.pos[v.step] = (x, y)
        self.right[v.step] = ([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], b)
        return v

    def out(self, view, q, reach):
        """Paper position on the ray from the view's centre through q, at this distance from the centre."""
        x, y = (dot(q, e) for e in self.right[view.step])
        return [reach * x / hypot(x, y), reach * y / hypot(x, y)]

    def to(self, view, at):
        x, y = self.pos[view.step]
        return [x + at[0], y + at[1]]

    def section(self, parent, pts, x, y, arrows="left", **kw):
        kind = "full" if len(pts) == 2 else "offset"
        v = self.q("drawing.view.section", ref="view", parent=parent, line={"kind": kind, "points": [list(q) for q in pts], "arrows": arrows},
                   place={"at": [x, y]}, **kw)
        self.pos[v.step] = (x, y)
        return v

    def detail(self, parent, x, y, r, px, py, scale):
        v = self.q("drawing.view.detail", ref="view", parent=parent, boundary={"circle": {"centre": [x, y], "radius": r}}, scale=scale, place={"at": [px, py]})
        self.pos[v.step] = (px, py)
        return v

    def marks(self, view, **kinds):
        self.q("drawing.auto_center_mark.set", view=view, enabled=True, **({"kinds": kinds} if kinds else {}))

    # ---- dimensions: points in part coordinates
    def _dim(self, view, kind, fit=None, tol=None, **kw):
        if fit:
            kw["tolerance"] = {"fit": fit}
        if tol:
            kw["tolerance"] = {"plus": tol[0], "minus": -tol[1]} if isinstance(tol, tuple) else {"plus": tol, "minus": tol}
        return self.q("drawing.dimension.add", ref="dimension", view=view, kind=kind, **kw)

    def dia(self, view, q, at, n=None, note="", part=None, **kw):
        """Diameter of a whole circle seen face on; n holes and a remark go into the text."""
        if n or note:
            kw["override_text"] = (f"{n}× " if n else "") + "{value}" + note
        return self._dim(view, {"radial": {"edge": (part or self.on).pick(*q, curved=True), "diameter": True}}, text_to_mm=self.to(view, self.out(view, q, at) if isinstance(at, (int, float)) else at), **kw)

    def rad(self, view, q, at, n=None, note="", **kw):
        if n or note:
            kw["override_text"] = (f"{n}× " if n else "") + "{value}" + note
        return self._dim(view, {"radial": {"edge": self.on.pick(*q, curved=True), "diameter": False}}, text_to_mm=self.to(view, self.out(view, q, at) if isinstance(at, (int, float)) else at), **kw)

    def cyl(self, view, q, off, note="", **kw):
        """Diameter of a cylinder seen from the side."""
        if note:
            kw["override_text"] = "{value}" + note
        return self._dim(view, {"cylinder": {"face": self.on.face(*q)}}, offset_mm=off, **kw)

    def faces(self, view, a, b, off, direction="vertical", part=None, **kw):
        p = part or self.on
        return self._dim(view, {"faces": {"a": p.face(*a), "b": p.face(*b), "direction": direction}}, offset_mm=off, **kw)

    def between(self, view, a, b, off, direction="horizontal", centre=True, part=None, **kw):
        """Distance of two hole centres (points on their rims) or of two corners."""
        p = part or self.on
        c = []
        for q in (a, b):
            e = p.pick(*q, curved=True if centre else None)
            c.append({"centre": {"body": e["body"], "index": e["index"]}, "path": e["path"]} if centre else e)
        return self._dim(view, {"linear": {"a": c[0], "b": c[1], "direction": direction}}, offset_mm=off, **kw)

    def pcd(self, view, rims, at, note="", part=None, **kw):
        p = part or self.on
        ring = self.q("drawing.center_marks.from_holes", ref="circles.0", view=view, holes=[p.pick(*q, curved=True) for q in rims], overshoot_mm=2)
        return self._dim(view, {"pitch": {"circle": ring}}, text_to_mm=self.to(view, at), override_text="{value}" + note, **kw)

    # ---- words
    def note(self, text, x, y, cap=3.0, **kw):
        return self.q("drawing.note.add", ref="note", anchor={"sheet": self.cur}, at=[x, y], content=text, cap_mm=cap, **kw)

    def call(self, view, q, at, text, cap=3.0, part=None, **kw):
        return self.q("drawing.note.add", ref="note", anchor={"edge": {"view": view, "edge": (part or self.on).spot(*q)}}, at=list(at), content=text, cap_mm=cap,
                      at_edge="picked", **kw)

    def datum(self, view, letter, at, dim=None, edge=None, face=None):
        self.letters[self.cur, letter] = self.q("drawing.gdt.datum.add", ref="datum", view=view, controls=self._controls(dim, edge, face), at=list(at), letters=letter)

    def frame(self, view, what, tol, at, dim=None, edge=None, face=None, datums="", diameter=False):
        self.q("drawing.gdt.frame.add", view=view, controls=self._controls(dim, edge, face), at=list(at), characteristic=what, tolerance_mm=tol, diameter=diameter,
               after=[self.letters[self.cur, x] for x in datums],
               datums=[{"letters": x} for x in datums])

    def _controls(self, dim, edge, face):
        return {"dimension": dim} if dim else {"edge": self.on.pick(*edge, curved=True)} if edge else {"face": {"face": self.on.face(*face)}}

    def parts_list(self, columns=("item", "quantity", "part_number", "name", "material", "mass"), levels="flat", row=6.5):
        t = self.q("drawing.table.add", ref="table", sheet=self.cur, kind="parts_list")
        num = {"item", "quantity"}
        self.q("drawing.table.edit", table=t, set={
            "list": {"levels": levels, "mass": {"unit": "g", "decimals": 1}}, "row_height_mm": row, "cap_mm": 2.8,
            "columns": [{"name": k, "heading": HEAD[k], "content": [field("row", k)], "align": "centre" if k in num else "right" if k == "mass" else "start",
                         "width_mm": None} for k in columns]})
        return t

    def balloon(self, view, part, q, at, table=None, world=False):
        if world:                                 # assembly coordinates to part coordinates
            q = [sum(part.m[k][i] * (q[k] - part.m[k][3]) for k in range(3)) for i in range(3)]
        edge = part.spot(*q)
        self.q("drawing.balloon.add", view=view, edge=edge, at=list(at), at_edge="picked", **({"parts_list": table} if table else {}))

    def finish(self, pdf):
        self.q.flush()
        self.q("drawing.export", format="pdf", path=str(pdf), sheets=self.sheets, stamp=False)
        self.q.flush()
        return self.q.ask("drawing.check")
