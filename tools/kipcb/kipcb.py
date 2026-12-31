"""kipcb: build a .kicad_pcb from the schematic netlist with scripted placement.

Runs under KiCad's bundled python (it imports pcbnew):
    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3

The board is a generated artifact like the generated schematics: footprints, nets and
symbol links (KIID paths) come from `kicad-cli sch export netlist`, so "Update PCB from
Schematic" in KiCad finds nothing to change. Placement is explicit for the parts that
shape a layout (ICs, magnetics, connectors, bulk caps) and greedy for the rest: each
small part goes next to the pad it connects to, outward from its IC, without overlapping
courtyards, inside the rectangle of its block.
"""
from __future__ import annotations

import math
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "kisch"))
from kisch import parse_sexp  # noqa: E402

KICAD = Path("/Applications/KiCad/KiCad.app/Contents")
KICAD_CLI = KICAD / "MacOS" / "kicad-cli"
FP_DIR = KICAD / "SharedSupport" / "footprints"
LOCAL_LIBS = {"hw-lab": ROOT / "lib" / "hw-lab.pretty"}

MM = 1_000_000
POWER_NETS_DEFAULT = ("GND", "+3V3")


def mm(v: float) -> int:
    return int(round(v * MM))


def V(x: float, y: float) -> pcbnew.VECTOR2I:
    return pcbnew.VECTOR2I(mm(x), mm(y))


# ---------------------------------------------------------------- netlist
def _kids(n, k):
    return [c for c in n if isinstance(c, list) and c and c[0] == k]


def _one(n, k, default=None):
    r = _kids(n, k)
    return r[0] if r else default


@dataclass
class Comp:
    ref: str
    value: str
    footprint: str
    path: str                      # KIID path "/sheet/.../symbol"
    sheet: str                     # "/OUT1/"
    fields: dict = field(default_factory=dict)
    dnp: bool = False
    datasheet: str = ""


def read_netlist(sch: Path, out: Path) -> tuple[dict[str, Comp], dict[str, list[tuple[str, str]]]]:
    subprocess.run([str(KICAD_CLI), "sch", "export", "netlist", "-o", str(out), str(sch)],
                   check=True, capture_output=True)
    tree = parse_sexp(out.read_text())
    if tree and not isinstance(tree[0], str):
        tree = tree[0]
    comps: dict[str, Comp] = {}
    for c in _kids(_one(tree, "components"), "comp"):
        ref = _one(c, "ref")[1]
        sp = _one(c, "sheetpath")
        tst = _one(sp, "tstamps")[1]
        fields = {}
        for f in _kids(_one(c, "fields", []), "field"):
            if len(f) > 2:
                fields[_one(f, "name")[1]] = f[2]
        props = {(_one(p, "name") or [0, ""])[1]: (_one(p, "value") or [0, ""])[1]
                 for p in _kids(c, "property")}
        comps[ref] = Comp(ref=ref, value=_one(c, "value")[1], footprint=_one(c, "footprint")[1],
                          path=tst + _one(c, "tstamps")[1], sheet=_one(sp, "names")[1],
                          fields=fields, dnp="dnp" in props,
                          datasheet=(_one(c, "datasheet") or [0, ""])[1])
    nets: dict[str, list[tuple[str, str]]] = {}
    for n in _kids(_one(tree, "nets"), "net"):
        nets[_one(n, "name")[1]] = [(_one(x, "ref")[1], _one(x, "pin")[1])
                                     for x in _kids(n, "node")]
    return comps, nets


# ---------------------------------------------------------------- geometry
@dataclass
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    def inflate(self, d: float) -> "Rect":
        return Rect(self.x0 - d, self.y0 - d, self.x1 + d, self.y1 + d)

    def hits(self, o: "Rect") -> bool:
        return not (self.x1 <= o.x0 or o.x1 <= self.x0 or self.y1 <= o.y0 or o.y1 <= self.y0)

    def inside(self, o: "Rect") -> bool:
        return self.x0 >= o.x0 and self.y0 >= o.y0 and self.x1 <= o.x1 and self.y1 <= o.y1

    @property
    def cx(self) -> float:
        return (self.x0 + self.x1) / 2

    @property
    def cy(self) -> float:
        return (self.y0 + self.y1) / 2


def load_fp(lib_id: str) -> pcbnew.FOOTPRINT:
    lib, name = lib_id.split(":", 1)
    path = LOCAL_LIBS.get(lib, FP_DIR / f"{lib}.pretty")
    fp = pcbnew.FootprintLoad(str(path), name)
    if fp is None:
        raise SystemExit(f"footprint not found: {lib_id}")
    return fp


def crtyd(fp: pcbnew.FOOTPRINT) -> Rect:
    fp.BuildCourtyardCaches()
    layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    poly = fp.GetCourtyard(layer)
    bb = poly.BBox() if poly.OutlineCount() else fp.GetBoundingBox(False)
    return Rect(bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM)


def pad_xy(fp: pcbnew.FOOTPRINT, num: str) -> tuple[float, float]:
    for p in fp.Pads():
        if p.GetNumber() == num:
            q = p.GetPosition()
            return q.x / MM, q.y / MM
    raise KeyError(f"{fp.GetReference()} pad {num}")


# ---------------------------------------------------------------- board builder
class Board:
    def __init__(self, project_dir: Path, name: str, origin=(50.0, 50.0)):
        self.dir = project_dir
        self.name = name
        self.ox, self.oy = origin
        self.path = project_dir / f"{name}.kicad_pcb"
        self.comps, self.nets = read_netlist(project_dir / f"{name}.kicad_sch",
                                             project_dir / "build" / f"{name}.net")
        if self.path.exists():
            self.path.unlink()
        self.b = pcbnew.NewBoard(str(self.path))
        self.fps: dict[str, pcbnew.FOOTPRINT] = {}
        self.placed: dict[str, Rect] = {}
        self.keepouts: list[Rect] = []
        self.reserved: list[Rect] = []
        self.netinfo: dict[str, pcbnew.NETINFO_ITEM] = {}
        self.pin_net: dict[tuple[str, str], str] = {}
        for net, nodes in self.nets.items():
            for ref, pin in nodes:
                self.pin_net[(ref, pin)] = net

    # -- coordinates: everything the caller gives is board-local mm
    def P(self, x: float, y: float) -> pcbnew.VECTOR2I:
        return V(self.ox + x, self.oy + y)

    def local(self, x: float, y: float) -> tuple[float, float]:
        return x - self.ox, y - self.oy

    def setup(self, layers: int = 4):
        self.b.SetCopperLayerCount(layers)
        for name, nodes in self.nets.items():
            ni = pcbnew.NETINFO_ITEM(self.b, name)
            self.b.Add(ni)
            self.netinfo[name] = ni
        for ref, c in sorted(self.comps.items()):
            fp = load_fp(c.footprint)
            fp.SetReference(ref)
            fp.SetValue(c.value)
            fp.SetPath(pcbnew.KIID_PATH(c.path))
            fp.SetFPIDAsString(c.footprint) if hasattr(fp, "SetFPIDAsString") else None
            fp.SetExcludedFromBOM(False)        # schematic owns BOM membership (DNP stays listed)
            if c.dnp:
                fp.SetDNP(True)
                fp.SetExcludedFromPosFiles(True)
            if c.datasheet and c.datasheet != "~":
                fp.SetField("Datasheet", c.datasheet)
                fp.GetField("Datasheet").SetVisible(False)
            for k, v in c.fields.items():
                if k in ("MPN", "Manufacturer", "LCSC"):
                    fp.SetField(k, v)
                    fld = fp.GetField(k)
                    fld.SetVisible(False)
                    fld.SetLayer(pcbnew.F_Fab)
            self.b.Add(fp)
            for p in fp.Pads():
                net = self.pin_net.get((ref, p.GetNumber()))
                if net:
                    p.SetNet(self.netinfo[net])
            fp.SetPosition(self.P(-30, -30))      # parked until placed
            self.fps[ref] = fp

    # -- placement
    def put(self, ref: str, x: float, y: float, rot: float = 0, bottom: bool = False):
        fp = self.fps[ref]
        if bottom and not fp.IsFlipped():
            fp.Flip(fp.GetPosition(), pcbnew.FLIP_DIRECTION_TOP_BOTTOM
                    if hasattr(pcbnew, "FLIP_DIRECTION_TOP_BOTTOM") else False)
        fp.SetOrientationDegrees(rot)
        fp.SetPosition(self.P(x, y))
        r = crtyd(fp)
        self.placed[ref] = Rect(r.x0 - self.ox, r.y0 - self.oy, r.x1 - self.ox, r.y1 - self.oy)

    def put_edge(self, ref: str, rot: float, edge: str, along: float, board: Rect,
                 overhang: float = 0.0):
        """Place so the courtyard touches a board edge ('l','r','t','b')."""
        self.put(ref, 0, 0, rot)
        r = self.placed[ref]
        if edge == "r":
            dx, dy = board.x1 + overhang - r.x1, along - r.cy
        elif edge == "l":
            dx, dy = board.x0 - overhang - r.x0, along - r.cy
        elif edge == "t":
            dx, dy = along - r.cx, board.y0 - overhang - r.y0
        else:
            dx, dy = along - r.cx, board.y1 + overhang - r.y1
        self.put(ref, dx, dy, rot)

    def pad(self, ref: str, num: str) -> tuple[float, float]:
        x, y = pad_xy(self.fps[ref], num)
        return self.local(x, y)

    def center(self, ref: str) -> tuple[float, float]:
        q = self.fps[ref].GetPosition()
        return self.local(q.x / MM, q.y / MM)

    def free(self, ref: str, r: Rect, region: Rect, gap: float) -> bool:
        if not r.inside(region):
            return False
        g = r.inflate(gap)
        for o_ref, o in self.placed.items():
            if o_ref != ref and g.hits(o):
                return False
        return not any(g.hits(k) for k in self.keepouts + self.reserved)

    def overlaps(self, gap: float = 0.0) -> list[str]:
        """Explicitly placed parts that overlap each other, a keepout or the board."""
        out = []
        items = list(self.placed.items())
        for i, (ra, a) in enumerate(items):
            for rb, bb in items[i + 1:]:
                if a.inflate(gap).hits(bb):
                    out.append(f"{ra}/{rb}")
            for k in self.keepouts:
                if a.hits(k):
                    out.append(f"{ra}/hole")
        return out

    def auto(self, ref: str, region: Rect, *, skip_nets=POWER_NETS_DEFAULT, gap=0.25,
             max_d=14.0, prefer: str | None = None,
             anchor: tuple[str, str] | None = None) -> bool:
        """Greedy: put `ref` next to the placed pad it connects to (or to `anchor`,
        an (ic, pin) pair: decoupling caps go to their own supply pin)."""
        fp = self.fps[ref]
        if anchor:
            net = self.pin_net.get(anchor)
            pin = next(p.GetNumber() for p in fp.Pads()
                       if self.pin_net.get((ref, p.GetNumber())) == net)
            ax, ay = self.pad(*anchor)
            cx, cy = self.center(anchor[0])
            L = math.hypot(ax - cx, ay - cy) or 1.0
            return self._search(ref, region, gap, max_d,
                                [(0, (ax, ay), ((ax - cx) / L, (ay - cy) / L), pin)])
        my = {p.GetNumber(): self.pin_net.get((ref, p.GetNumber())) for p in fp.Pads()}
        anchors = []          # (priority, anchor_xy, out_dir, my_pin)
        for pin, net in my.items():
            if not net:
                continue
            for oref, opin in self.nets[net]:
                if oref == ref or oref not in self.placed:
                    continue
                pr = 0 if oref[0] in "UQLYJ" else 1
                if net in skip_nets:
                    pr += 2
                if prefer and oref == prefer:
                    pr -= 3
                if oref in self.comps and self.comps[oref].sheet != self.comps[ref].sheet:
                    pr += 5          # anchor inside the own block first
                ax, ay = self.pad(oref, opin)
                cx, cy = self.center(oref)
                dx, dy = ax - cx, ay - cy
                L = math.hypot(dx, dy) or 1.0
                anchors.append((pr, len(self.nets[net]), (ax, ay), (dx / L, dy / L), pin))
        if not anchors:
            return False
        # specific nets (few pins) before busy ones: a FB divider follows FB, not VOUT
        anchors.sort(key=lambda a: (a[0], a[1]))
        anchors = [(a[0], a[2], a[3], a[4]) for a in anchors]
        return self._search(ref, region, gap, max_d, anchors[:3])

    def _search(self, ref, region, gap, max_d, anchors) -> bool:
        best = None
        rots = (0, 90, 180, 270)
        for pr, (ax, ay), (ux, uy), pin in anchors:
            # candidate centres on a 0.5 mm grid, nearest first; slight preference for
            # the side the pad faces (outward from its IC)
            cands = []
            R = int(max_d / 0.5)
            for i in range(-R, R + 1):
                for j in range(-R, R + 1):
                    ox, oy = i * 0.5, j * 0.5
                    d = math.hypot(ox, oy)
                    if d > max_d:
                        continue
                    back = -(ox * ux + oy * uy)
                    cands.append((d + 0.3 * max(back, 0.0), ox, oy))
            cands.sort()
            found = None
            for key, ox, oy in cands:
                if found and key > found[4] + 1.0:
                    break
                for rot in rots:
                    self.put(ref, ax + ox, ay + oy, rot)
                    r = self.placed[ref]
                    if not self.free(ref, r, region, gap):
                        continue
                    mx, my_ = self.pad(ref, pin)
                    score = key + math.hypot(mx - ax, my_ - ay) + pr * 3
                    if found is None or score < found[0]:
                        found = (score, ax + ox, ay + oy, rot, key)
            if found and (best is None or found[0] < best[0]):
                best = found[:4]
        if best is None:
            del self.placed[ref]
            self.fps[ref].SetPosition(self.P(-30, -30))
            return False
        _, x, y, rot = best
        self.put(ref, x, y, rot)
        return True

    def auto_all(self, refs: list[str], region_of, **kw) -> list[str]:
        """Repeat greedy passes until nothing more can be placed."""
        todo = [r for r in refs if r not in self.placed]
        for _ in range(6):
            left = []
            # parts with more placed neighbours first
            def score(r):
                n = 0
                for p in self.fps[r].Pads():
                    net = self.pin_net.get((r, p.GetNumber()))
                    if net and net not in POWER_NETS_DEFAULT:
                        n += sum(1 for o, _ in self.nets[net] if o in self.placed and o != r)
                return -n
            for r in sorted(todo, key=score):
                if not self.auto(r, region_of(r), **kw):
                    left.append(r)
            if len(left) == len(todo):
                break
            todo = left
        return todo

    # -- copper, outline
    def outline(self, w: float, h: float, r: float = 1.0, edge: float = 0.55):
        pts = [(0, 0), (w, 0), (w, h), (0, h)]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
            s = pcbnew.PCB_SHAPE(self.b)
            s.SetShape(pcbnew.SHAPE_T_SEGMENT)
            s.SetStart(self.P(x0, y0))
            s.SetEnd(self.P(x1, y1))
            s.SetLayer(pcbnew.Edge_Cuts)
            s.SetWidth(mm(0.1))
            self.b.Add(s)
        # Freerouting only knows the default clearance to the outline: keep tracks and
        # vias out of an `edge` strip (board copper-to-edge rule) with rule areas.
        e = edge
        for i, (x0, y0, x1, y1) in enumerate(((0, 0, w, e), (0, h - e, w, h),
                                              (0, 0, e, h), (w - e, 0, w, h))):
            self.keepout([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], f"edge_{i}", fills=False)

    def keepout(self, pts, name: str, *, fills=True, tracks=True, layers=None):
        """Rule area; `layers` = list of copper layers, all by default."""
        k = pcbnew.ZONE(self.b)
        k.SetIsRuleArea(True)
        k.SetDoNotAllowZoneFills(fills)
        k.SetDoNotAllowTracks(tracks)
        k.SetDoNotAllowVias(tracks)
        k.SetDoNotAllowPads(False)
        k.SetDoNotAllowFootprints(False)
        ls = pcbnew.LSET.AllCuMask()
        if layers is not None:
            ls = pcbnew.LSET()
            for ly in layers:
                ls.AddLayer(ly)
        k.SetLayerSet(ls)
        k.SetZoneName(name)
        ol = k.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(mm(self.ox + x), mm(self.oy + y))
        self.b.Add(k)

    def outline_circle(self, x: float, y: float, r: float, *, hole=False, edge: float = 0.55):
        """Circular board edge (or a round cut-out) with a copper-free ring inside (outside) it."""
        s = pcbnew.PCB_SHAPE(self.b)
        s.SetShape(pcbnew.SHAPE_T_CIRCLE)
        s.SetCenter(self.P(x, y))
        s.SetEnd(self.P(x + r, y))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        self.b.Add(s)
        r0, r1 = (r, r + edge) if hole else (r - edge, r)
        n = 36
        for i in range(n):
            a, c = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            self.keepout([(x + q * math.cos(t), y + q * math.sin(t))
                          for q, t in ((r0, a), (r1, a), (r1, c), (r0, c))],
                         f"edge_r{r:g}_{i}", fills=False)

    def hole(self, x: float, y: float, ref: str, lib_id="MountingHole:MountingHole_3.2mm_M3",
             value: str = "M3", clear: float = 3.6):
        fp = load_fp(lib_id)
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.SetBoardOnly(True)
        fp.SetExcludedFromBOM(True)
        fp.SetExcludedFromPosFiles(True)
        fp.SetPosition(self.P(x, y))
        self.b.Add(fp)
        self.fps[ref] = fp
        r = crtyd(fp)
        self.keepouts.append(Rect(r.x0 - self.ox, r.y0 - self.oy, r.x1 - self.ox, r.y1 - self.oy))
        # copper keepout under the screw head (`clear` = washer radius; M3 washer 7 mm): no pour, track or via
        self.keepout([(x + clear * math.cos(2 * math.pi * i / 24), y + clear * math.sin(2 * math.pi * i / 24))
                      for i in range(24)], f"keepout_{ref}")

    def zone(self, net: str, layer, pts, *, priority=0, solid=True, min_w=0.25,
             clearance=0.25, name=""):
        z = pcbnew.ZONE(self.b)
        z.SetLayer(layer)
        z.SetNet(self.netinfo[net])
        z.SetAssignedPriority(priority)
        z.SetMinThickness(mm(min_w))
        z.SetLocalClearance(mm(clearance))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if solid
                           else pcbnew.ZONE_CONNECTION_THERMAL)
        if name:
            z.SetZoneName(name)
        ol = z.Outline()
        ol.NewOutline()
        for x, y in pts:
            ol.Append(mm(self.ox + x), mm(self.oy + y))
        self.b.Add(z)
        return z

    def rect_zone(self, net, layer, r: Rect, **kw):
        return self.zone(net, layer, [(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1)], **kw)

    def track(self, net: str, pts, width: float, layer=pcbnew.F_Cu):
        """Fixed track along local-mm points (locked: Freerouting keeps it)."""
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(self.b)
            t.SetStart(self.P(x0, y0))
            t.SetEnd(self.P(x1, y1))
            t.SetWidth(mm(width))
            t.SetLayer(layer)
            t.SetNet(self.netinfo[net])
            t.SetLocked(True)
            self.b.Add(t)

    def via(self, net: str, x: float, y: float, d: float = 0.6, drill: float = 0.3):
        v = pcbnew.PCB_VIA(self.b)
        v.SetPosition(self.P(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetNet(self.netinfo[net])
        v.SetLocked(True)
        self.b.Add(v)

    def reserve(self, r: Rect):
        """Keep auto-placed parts out of a copper strap or corridor."""
        self.reserved.append(r)

    def text(self, s: str, x: float, y: float, size=1.2, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(self.b)
        t.SetText(s)
        t.SetPosition(self.P(x, y))
        t.SetLayer(layer)
        t.SetTextSize(V(size, size))
        t.SetTextThickness(mm(size * 0.15))
        self.b.Add(t)

    def fill_and_save(self):
        pcbnew.ZONE_FILLER(self.b).Fill(self.b.Zones())
        self.b.Save(str(self.path))
