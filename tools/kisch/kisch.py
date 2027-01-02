"""Minimal KiCad 10 schematic writer.

Why this exists: the DI-8CH schematic was originally hand-written as raw
s-expressions, which produced 194 ERC violations -- wire ends that missed pins,
endpoints off grid, stale symbol caches. Those are all *geometry* bugs, and
geometry is exactly what a program does better than a person.

The core idea: never type a coordinate. Symbols are placed on a grid, every pin
position is derived from the real library definition, and wires are only ever
drawn between coordinates that came out of `Comp.pin()`. A wire therefore
*cannot* miss a pin.

Symbol definitions are copied verbatim out of the installed KiCad libraries into
the schematic's `lib_symbols` cache, so the cache can never drift from the
library (the `lib_symbol_mismatch` class of warnings).
"""

from __future__ import annotations

import math
import os
import re
import uuid as _uuid
from dataclasses import dataclass, field
from pathlib import Path

# Overridable: hardcoding the macOS bundle path meant neither generator could
# run on Linux or in CI, so "194 ERC violations -> 0" was a claim nobody could
# re-check independently (B-115).
SYM_DIR = Path(
    os.environ.get(
        "KICAD_SYMBOL_DIR",
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols",
    )
)
# hw-lab's own symbols (lib/README.md: stock libraries first, then hw-lab).
LOCAL_LIBS = {"hw-lab": Path(__file__).resolve().parents[2] / "lib" / "hw-lab.kicad_sym"}
GRID = 1.27  # mm; KiCad's default schematic grid ("50 mil")
NS = _uuid.UUID("6ba7b812-9dad-11d1-80b4-00c04fd430c8")

SCH_VERSION = "20260306"
GENERATOR_VERSION = "10.0"


def uid(*parts: object) -> str:
    """Deterministic UUID -- same input always yields the same file bytes."""
    return str(_uuid.uuid5(NS, "/".join(str(p) for p in parts)))


def on_grid(v: float) -> float:
    return round(round(v / GRID) * GRID, 4)


def fmt(v: float) -> str:
    """KiCad writes coordinates with no trailing zero noise."""
    v = round(v + 0.0, 4)
    if v == int(v):
        return str(int(v))
    return f"{v:.4f}".rstrip("0").rstrip(".")


# --------------------------------------------------------------------------
# s-expression parsing (only what is needed to read .kicad_sym)
# --------------------------------------------------------------------------

_TOK = re.compile(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+')


class Quoted(str):
    """A token that was quoted in the source and must stay quoted on the way out.

    KiCad distinguishes bare atoms (`yes`, `1.27`, `hide`) from strings
    (`"Device:R"`, `"Reference"`), and rejects a file that confuses the two.
    Plain `str` would erase that, so quoted tokens are tagged as they are read.
    """

    __slots__ = ()


def parse_sexp(text: str):
    stack: list[list] = [[]]
    for tok in _TOK.findall(text):
        if tok == "(":
            new: list = []
            stack[-1].append(new)
            stack.append(new)
        elif tok == ")":
            stack.pop()
        elif tok.startswith('"'):
            stack[-1].append(
                Quoted(tok[1:-1].replace('\\"', '"').replace("\\\\", "\\"))
            )
        else:
            stack[-1].append(tok)
    return stack[0]


def _atom(v) -> str:
    if isinstance(v, Quoted):
        return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'
    return str(v)


def sexp_str(node, indent: int = 0) -> str:
    """Re-emit a parsed node. Only used for verbatim library symbol bodies."""
    pad = "\t" * indent
    if not isinstance(node, list):
        return pad + _atom(node)
    if not node:
        return pad + "()"
    if all(not isinstance(c, list) for c in node):
        return pad + "(" + " ".join(_atom(c) for c in node) + ")"
    out = [pad + "(" + _atom(node[0])]
    for child in node[1:]:
        out.append(sexp_str(child, indent + 1))
    out.append(pad + ")")
    return "\n".join(out)


def find(node, key: str):
    for c in node:
        if isinstance(c, list) and c and c[0] == key:
            return c
    return None


def find_all(node, key: str):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


# --------------------------------------------------------------------------
# library access
# --------------------------------------------------------------------------


@dataclass
class LibPin:
    number: str
    name: str
    etype: str
    x: float
    y: float
    angle: float
    length: float
    unit: int
    hide: bool


class SymbolLib:
    _cache: dict[str, list] = {}
    _pins: dict[str, list[LibPin]] = {}

    @classmethod
    def _lib(cls, libname: str) -> list:
        if libname not in cls._cache:
            path = LOCAL_LIBS.get(libname, SYM_DIR / f"{libname}.kicad_sym")
            if not path.exists():
                raise FileNotFoundError(f"symbol library not found: {path}")
            cls._cache[libname] = parse_sexp(path.read_text())[0]
        return cls._cache[libname]

    @classmethod
    def raw(cls, lib_id: str) -> list:
        libname, symname = lib_id.split(":", 1)
        for sym in find_all(cls._lib(libname), "symbol"):
            if sym[1] == symname:
                return sym
        raise KeyError(f"symbol {lib_id!r} not found in {libname}.kicad_sym")

    @classmethod
    def extends_resolved(cls, lib_id: str) -> list:
        """Flatten a derived symbol (`extends`) into a standalone definition.

        A derived symbol carries no graphics or pins of its own -- MAX3485
        extends LTC2850xS8, LM2596S-5 extends LM2596S-12. The inherited unit
        bodies must be *renamed* to the derived symbol, because KiCad matches
        them by the "<symbol>_<unit>_<style>" naming convention. Leaving the
        base's name behind gives a symbol with no body, which KiCad drops
        silently -- taking the annotation of its whole sheet with it.
        """
        sym = cls.raw(lib_id)
        ext = find(sym, "extends")
        if not ext:
            return sym
        libname = lib_id.split(":", 1)[0]
        base = cls.extends_resolved(f"{libname}:{ext[1]}")
        name = str(sym[1])
        merged = [sym[0], sym[1]]
        merged += [c for c in sym[2:] if not (isinstance(c, list) and c[0] == "extends")]
        # Symbol-level attributes (in_bom, on_board, pin_names, ...) live only on
        # the base, and must come along too.
        present = {c[0] for c in merged[2:] if isinstance(c, list)}
        merged += [c for c in base[2:]
                   if isinstance(c, list) and c[0] not in present
                   and c[0] not in ("symbol", "extends", "property")]
        for sub in find_all(base, "symbol"):
            unit, style = str(sub[1]).rsplit("_", 2)[-2:]
            merged.append([sub[0], Quoted(f"{name}_{unit}_{style}")] + list(sub[2:]))
        return merged

    @classmethod
    def pins(cls, lib_id: str) -> list[LibPin]:
        if lib_id in cls._pins:
            return cls._pins[lib_id]
        sym = cls.extends_resolved(lib_id)
        out: list[LibPin] = []
        for sub in find_all(sym, "symbol"):
            m = re.match(r".*_(\d+)_(\d+)$", str(sub[1]))
            unit = int(m.group(1)) if m else 0
            for p in find_all(sub, "pin"):
                at = find(p, "at")
                if at is None:
                    continue
                num = find(p, "number")
                nam = find(p, "name")
                ln = find(p, "length")
                out.append(
                    LibPin(
                        number=str(num[1]) if num else "?",
                        name=str(nam[1]) if nam else "~",
                        etype=str(p[1]),
                        x=float(at[1]),
                        y=float(at[2]),
                        angle=float(at[3]) if len(at) > 3 else 0.0,
                        length=float(ln[1]) if ln else 2.54,
                        unit=unit,
                        hide=bool(find(p, "hide")),
                    )
                )
        cls._pins[lib_id] = out
        return out

    @classmethod
    def prop(cls, lib_id: str, name: str, default: str = "") -> str:
        for p in find_all(cls.extends_resolved(lib_id), "property"):
            if p[1] == name:
                return str(p[2])
        return default


# --------------------------------------------------------------------------
# placed component
# --------------------------------------------------------------------------


@dataclass
class Comp:
    lib_id: str
    ref: str
    value: str
    x: float
    y: float
    rot: int = 0
    mirror: str = ""  # "" | "x" | "y"
    unit: int = 1
    footprint: str = ""
    datasheet: str = ""
    fields: dict = field(default_factory=dict)
    in_bom: bool = True
    on_board: bool = True
    dnp: bool = False
    uuid: str = ""
    # field name -> (x, y, angle) in library coords, left-justified; replaces the
    # library position when the text would land on the body (long R/C values)
    text_at: dict = field(default_factory=dict)

    def _xform(self, px: float, py: float) -> tuple[float, float]:
        """Library coords -> schematic coords.

        Library space is Y-up, schematic space is Y-down, hence the final
        negation. Order matters: KiCad rotates first and mirrors the *result*
        -- doing it the other way puts pin 1 where pin 2 belongs on any symbol
        that is both rotated and mirrored (see test_kisch.py).
        """
        a = math.radians(self.rot)
        ca, sa = math.cos(a), math.sin(a)
        rx = px * ca - py * sa
        ry = px * sa + py * ca
        if self.mirror == "y":  # flip horizontally, about the vertical axis
            rx = -rx
        elif self.mirror == "x":  # flip vertically, about the horizontal axis
            ry = -ry
        return (round(self.x + rx, 4), round(self.y - ry, 4))

    def pin(self, number: str) -> tuple[float, float]:
        for p in SymbolLib.pins(self.lib_id):
            if p.number == str(number) and p.unit in (0, self.unit):
                return self._xform(p.x, p.y)
        raise KeyError(f"{self.lib_id} ({self.ref}) has no pin {number!r}")

    def pin_by_name(self, name: str) -> tuple[float, float]:
        hits = [
            p
            for p in SymbolLib.pins(self.lib_id)
            if p.name == name and p.unit in (0, self.unit)
        ]
        if not hits:
            raise KeyError(f"{self.lib_id} ({self.ref}) has no pin named {name!r}")
        if len(hits) > 1:
            raise KeyError(f"{self.lib_id} pin name {name!r} is ambiguous")
        return self._xform(hits[0].x, hits[0].y)

    def pin_dir(self, number: str) -> tuple[float, float]:
        """Unit vector pointing away from the symbol body at this pin."""
        for p in SymbolLib.pins(self.lib_id):
            if p.number == str(number) and p.unit in (0, self.unit):
                tip = self._xform(p.x, p.y)
                a = math.radians(p.angle)
                root = self._xform(p.x + p.length * math.cos(a),
                                   p.y + p.length * math.sin(a))
                dx, dy = tip[0] - root[0], tip[1] - root[1]
                n = math.hypot(dx, dy) or 1.0
                return (round(dx / n), round(dy / n))
        raise KeyError(number)

    def pin_numbers(self) -> list[str]:
        return [
            p.number
            for p in SymbolLib.pins(self.lib_id)
            if p.unit in (0, self.unit) and not p.hide
        ]


# --------------------------------------------------------------------------
# sheet emission
# --------------------------------------------------------------------------

E_FONT = "(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t)"


@dataclass
class SheetPin:
    """A pin on a hierarchical sheet symbol.

    Position is given as a side ("l"/"r") and a slot index, never as raw
    coordinates: the sheet rectangle gets snapped to the grid when it is placed,
    and a caller-computed coordinate would silently drift off the border by the
    snap delta -- which reads as an off-grid, unconnected wire end.
    """

    name: str
    shape: str
    side: str = "l"
    slot: int = 0
    x: float = 0.0
    y: float = 0.0
    angle: int = 180


@dataclass
class SubSheet:
    name: str
    filename: str
    x: float
    y: float
    w: float
    h: float
    uuid: str
    page: str
    pins: list[SheetPin] = field(default_factory=list)

    def pin_pos(self, name: str) -> tuple[float, float]:
        for p in self.pins:
            if p.name == name:
                return (p.x, p.y)
        raise KeyError(f"sheet {self.name} has no pin {name!r}")


class Sheet:
    """One .kicad_sch file."""

    def __init__(self, name: str, project: str, uuid_seed: str,
                 paper: str = "A4", title: str = "", company: str = "",
                 comments: tuple[str, ...] = (), pwr_base: int = 0):
        # Power-symbol references are numbered per sheet, so each sheet needs its
        # own block of numbers -- references are global to the project, and a
        # duplicate #PWR blocks annotation for the whole design.
        self.pwr_base = pwr_base
        self.name = name
        self.project = project
        self.uuid = uid(uuid_seed)
        self.paper = paper
        self.title = title
        self.company = company
        self.comments = comments
        self.comps: list[Comp] = []
        self.wires: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self.buses: list[tuple[tuple[float, float], tuple[float, float]]] = []
        self.labels: list[tuple[float, float, int, str, str]] = []  # x,y,rot,text,justify
        self.hlabels: list[tuple[float, float, int, str, str]] = []
        self.glabels: list[tuple[float, float, int, str, str]] = []
        self.juncs: list[tuple[float, float]] = []
        self.ncs: list[tuple[float, float]] = []
        self.texts: list[tuple[float, float, str, float]] = []
        self.sheets: list[SubSheet] = []
        self._pwr_n = 0
        self._seq = 0

    # -- placement ---------------------------------------------------------

    def place(self, lib_id: str, ref: str, value: str = "", *, at: tuple[float, float],
              rot: int = 0, mirror: str = "", unit: int = 1, footprint: str = "",
              fields: dict | None = None, in_bom: bool = True,
              on_board: bool = True, dnp: bool = False,
              text_at: dict | None = None) -> Comp:
        x, y = on_grid(at[0]), on_grid(at[1])
        c = Comp(lib_id=lib_id, ref=ref, value=value or SymbolLib.prop(lib_id, "Value", ref),
                 x=x, y=y, rot=rot, mirror=mirror, unit=unit, footprint=footprint,
                 datasheet=SymbolLib.prop(lib_id, "Datasheet", "~"),
                 fields=fields or {}, in_bom=in_bom, on_board=on_board, dnp=dnp,
                 uuid=uid(self.name, "sym", ref, lib_id), text_at=text_at or {})
        self.comps.append(c)
        return c

    def place_axis(self, lib_id: str, ref: str, value: str = "", *,
                   at: tuple[float, float], axis: str = "v", flip: bool = False,
                   **kw) -> Comp:
        """Place a two-pin part with its pins lying along `axis` ("h" or "v").

        Rotation alone is ambiguous: KiCad draws passives vertically (pins at
        y = +-3.81) but diodes and LEDs horizontally, so the same `rot` yields
        different orientations and quietly produces diagonal wires. Asking for
        an axis removes the trap. `flip` swaps the end pin 1 sits on, which for
        a diode means its polarity.
        """
        pins = [p for p in SymbolLib.pins(lib_id) if p.unit in (0, 1)]
        if len(pins) != 2:
            raise ValueError(f"{lib_id} has {len(pins)} pins, expected 2")
        lib_horizontal = abs(pins[0].x - pins[1].x) > abs(pins[0].y - pins[1].y)
        rot = 0 if (axis == "h") == lib_horizontal else 90
        if flip:
            rot = (rot + 180) % 360
        return self.place(lib_id, ref, value, at=at, rot=rot, **kw)

    def power(self, kind: str, at: tuple[float, float], rot: int = 0) -> Comp:
        """Place a power/ground flag. `kind` is e.g. '+3V3', 'GND', 'PWR_FLAG'."""
        self._pwr_n += 1
        n = self.pwr_base + self._pwr_n
        ref = f"#PWR{n:04d}" if kind != "PWR_FLAG" else f"#FLG{n:04d}"
        return self.place(f"power:{kind}", ref, kind, at=at, rot=rot,
                          in_bom=False, on_board=False)

    # -- connectivity ------------------------------------------------------

    def wire(self, a: tuple[float, float], b: tuple[float, float]) -> None:
        if a == b:
            return
        self.wires.append((a, b))

    def route(self, *pts: tuple[float, float]) -> None:
        for a, b in zip(pts, pts[1:]):
            self.wire(a, b)

    def elbow(self, a: tuple[float, float], b: tuple[float, float],
              first: str = "h") -> None:
        """L-shaped route; corner stays on grid because both ends are pin coords."""
        mid = (b[0], a[1]) if first == "h" else (a[0], b[1])
        self.route(a, mid, b)

    def label(self, at: tuple[float, float], text: str, rot: int = 0,
              justify: str = "left") -> None:
        self.labels.append((at[0], at[1], rot, text, justify))

    def hlabel(self, at: tuple[float, float], text: str, shape: str = "input",
               rot: int = 0) -> None:
        self.hlabels.append((at[0], at[1], rot, text, shape))

    def junction(self, at: tuple[float, float]) -> None:
        self.juncs.append(at)

    def nc(self, at: tuple[float, float]) -> None:
        self.ncs.append(at)

    def text(self, at: tuple[float, float], body: str, size: float = 1.27) -> None:
        self.texts.append((at[0], at[1], body, size))

    def subsheet(self, name: str, filename: str, at: tuple[float, float],
                 size: tuple[float, float], page: str,
                 pins: list[SheetPin]) -> SubSheet:
        sx, sy = on_grid(at[0]), on_grid(at[1])
        w, h = on_grid(size[0]), on_grid(size[1])
        for p in pins:
            p.x = sx if p.side == "l" else round(sx + w, 4)
            p.y = round(sy + 2.54 * (p.slot + 1), 4)
            p.angle = 180 if p.side == "l" else 0
            if p.y > sy + h:
                raise ValueError(f"sheet {name}: pin {p.name} slot {p.slot} falls "
                                 f"outside the {h} mm tall body")
        s = SubSheet(name=name, filename=filename, x=sx, y=sy, w=w, h=h,
                     uuid=uid(self.name, "sheet", name), page=page, pins=pins)
        self.sheets.append(s)
        return s

    def nc_pin(self, comp: Comp, pin: str) -> None:
        """Flag a pin as intentionally unconnected.

        The flag goes directly on the pin. Putting it at the end of a stub wire
        instead makes KiCad see both a connected no-connect pin and a dangling
        flag -- two violations for one mistake.
        """
        self.ncs.append(comp.pin(pin))

    # -- helpers -----------------------------------------------------------

    def glabel(self, at: tuple[float, float], text: str,
               shape: str = "bidirectional", rot: int = 0) -> None:
        self.glabels.append((at[0], at[1], rot, text, shape))

    def stub_label(self, comp: Comp, pin: str, text: str, length: float = 2.54,
                   kind: str = "local", shape: str = "bidirectional") -> tuple[float, float]:
        """Attach a short wire to a pin and label its far end.

        This is the workhorse. The stub starts exactly on the pin and runs
        outward along the pin's own direction, so it is on-grid and connected by
        construction -- no dangling ends, no off-grid endpoints.

        `kind` picks the label scope: "local" stays on the sheet, "global"
        crosses sheets by name, "hier" becomes a sheet pin on the parent.
        """
        p = comp.pin(pin)
        dx, dy = comp.pin_dir(pin)
        q = (round(p[0] + dx * length, 4), round(p[1] + dy * length, 4))
        self.wire(p, q)
        rot = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}.get((int(dx), int(dy)), 0)
        if kind == "hier":
            self.hlabels.append((q[0], q[1], rot, text, shape))
        elif kind == "global":
            self.glabels.append((q[0], q[1], rot, text, shape))
        else:
            self.labels.append((q[0], q[1], rot, text, "left"))
        return q

    def pin_power(self, comp: Comp, pin: str, kind: str, length: float = 2.54) -> None:
        """Run a stub off a pin and cap it with a power symbol."""
        p = comp.pin(pin)
        dx, dy = comp.pin_dir(pin)
        q = (round(p[0] + dx * length, 4), round(p[1] + dy * length, 4))
        self.wire(p, q)
        rot = 0 if dy < 0 else (180 if dy > 0 else (270 if dx < 0 else 90))
        if kind.startswith("GND"):      # drawn hanging down, supplies point up
            rot = (rot + 180) % 360
        self.power(kind, q, rot)

    def validate(self) -> list[str]:
        """Catch the geometry mistakes KiCad would only report as ERC noise.

        Pin-derived coordinates are on-grid by construction; a hand-written
        constant that is not a multiple of 1.27 mm is what puts a wire end just
        off a pin, or bends it diagonally. Both are silent in the file and loud
        in ERC, so they are worth failing the build over.
        """
        bad: list[str] = []

        def chk(tag: str, x: float, y: float) -> None:
            for axis, v in (("x", x), ("y", y)):
                if abs(v / GRID - round(v / GRID)) > 1e-6:
                    bad.append(f"{self.name}: {tag} {axis}={v} is off the 1.27 mm grid")

        for a, b in self.wires:
            chk("wire end", *a)
            chk("wire end", *b)
            if a[0] != b[0] and a[1] != b[1]:
                bad.append(f"{self.name}: diagonal wire {a} -> {b}")
        for coll, tag in ((self.labels, "label"), (self.hlabels, "hier label"),
                          (self.glabels, "global label")):
            for item in coll:
                chk(tag + f" {item[3]!r}", item[0], item[1])
        for x, y in self.juncs:
            chk("junction", x, y)
        for x, y in self.ncs:
            chk("no_connect", x, y)
        return bad

    # -- rendering ---------------------------------------------------------

    def _lib_symbols(self) -> str:
        out = []
        for lib_id in sorted({c.lib_id for c in self.comps}):
            sym = SymbolLib.extends_resolved(lib_id)
            body = [sym[0], Quoted(lib_id)] + list(sym[2:])
            out.append(sexp_str(body, 2))
        return "\n".join(out)

    def _properties(self, c: Comp) -> str:
        lib = SymbolLib.extends_resolved(c.lib_id)
        known = {}
        just = {}
        for p in find_all(lib, "property"):
            at = find(p, "at")
            j = find(find(p, "effects") or [], "justify")
            if j and not c.rot and not c.mirror:
                just[p[1]] = " ".join(str(x) for x in j[1:])
            known[p[1]] = (float(at[1]), float(at[2]),
                           float(at[3]) if at and len(at) > 3 else 0.0) if at else (0.0, 0.0, 0.0)
        # "#PWR012" is bookkeeping: KiCad hides it, a drawn one covers the net name
        vals = [("Reference", c.ref, c.ref.startswith("#")), ("Value", c.value, False),
                ("Footprint", c.footprint, True), ("Datasheet", c.datasheet, True)]
        vals += [(k, v, True) for k, v in c.fields.items()]
        out = []
        for name, val, hidden in vals:
            px, py, pang = c.text_at.get(name) or known.get(name, (0.0, 0.0, 0.0))
            jst = "left" if name in c.text_at else just.get(name, "")
            jst = f"\n\t\t\t\t(justify {jst})" if jst else ""
            ax, ay = c._xform(px, py)
            ang = int((pang + c.rot) % 180)
            hide = "\n\t\t\t\t(hide yes)" if hidden else ""
            out.append(
                f'\t\t(property "{name}" "{val}"\n'
                f"\t\t\t(at {fmt(ax)} {fmt(ay)} {ang})\n"
                f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)"
                f"{jst}{hide}\n\t\t\t)\n\t\t)"
            )
        return "\n".join(out)

    def render(self, instances: dict[str, list[tuple[str, str]]] | None = None,
               root_page: str | None = None) -> str:
        """`instances` maps component ref -> [(sheet path, instance reference)]."""
        L = []
        L.append("(kicad_sch")
        L.append(f"\t(version {SCH_VERSION})")
        L.append('\t(generator "eeschema")')
        L.append(f'\t(generator_version "{GENERATOR_VERSION}")')
        L.append(f'\t(uuid "{self.uuid}")')
        L.append(f'\t(paper "{self.paper}")')
        L.append("\t(title_block")
        if self.title:
            L.append(f'\t\t(title "{self.title}")')
        if self.company:
            L.append(f'\t\t(company "{self.company}")')
        for i, cm in enumerate(self.comments, 1):
            L.append(f'\t\t(comment {i} "{cm}")')
        L.append("\t)")
        L.append("\t(lib_symbols")
        if self.comps:
            L.append(self._lib_symbols())
        L.append("\t)")

        for (a, b) in self.wires:
            L.append("\t(wire")
            L.append(f"\t\t(pts\n\t\t\t(xy {fmt(a[0])} {fmt(a[1])}) (xy {fmt(b[0])} {fmt(b[1])})\n\t\t)")
            L.append("\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type default)\n\t\t)")
            L.append(f'\t\t(uuid "{uid(self.name, "w", a, b)}")')
            L.append("\t)")

        for (x, y) in self.juncs:
            L.append("\t(junction")
            L.append(f"\t\t(at {fmt(x)} {fmt(y)})")
            L.append("\t\t(diameter 0)")
            L.append("\t\t(color 0 0 0 0)")
            L.append(f'\t\t(uuid "{uid(self.name, "j", x, y)}")')
            L.append("\t)")

        for (x, y) in self.ncs:
            L.append("\t(no_connect")
            L.append(f"\t\t(at {fmt(x)} {fmt(y)})")
            L.append(f'\t\t(uuid "{uid(self.name, "nc", x, y)}")')
            L.append("\t)")

        for (x, y, rot, txt, just) in self.labels:
            j = "right" if rot in (180, 270) else "left"
            L.append(f'\t(label "{txt}"')
            L.append(f"\t\t(at {fmt(x)} {fmt(y)} {rot})")
            L.append("\t\t(fields_autoplaced yes)")
            L.append(f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {j} bottom)\n\t\t)")
            L.append(f'\t\t(uuid "{uid(self.name, "lbl", txt, x, y)}")')
            L.append("\t)")

        for (x, y, rot, txt, shape) in self.hlabels:
            j = "right" if rot in (180, 270) else "left"
            L.append(f'\t(hierarchical_label "{txt}"')
            L.append(f"\t\t(shape {shape})")
            L.append(f"\t\t(at {fmt(x)} {fmt(y)} {rot})")
            L.append("\t\t(fields_autoplaced yes)")
            L.append(f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {j})\n\t\t)")
            L.append(f'\t\t(uuid "{uid(self.name, "hlbl", txt, x, y)}")')
            L.append("\t)")

        for (x, y, rot, txt, shape) in self.glabels:
            j = "right" if rot in (180, 270) else "left"
            L.append(f'\t(global_label "{txt}"')
            L.append(f"\t\t(shape {shape})")
            L.append(f"\t\t(at {fmt(x)} {fmt(y)} {rot})")
            L.append("\t\t(fields_autoplaced yes)")
            L.append(f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size 1.27 1.27)\n\t\t\t)\n\t\t\t(justify {j})\n\t\t)")
            L.append(f'\t\t(uuid "{uid(self.name, "glbl", txt, x, y)}")')
            L.append('\t\t(property "Intersheetrefs" "${INTERSHEET_REFS}"')
            L.append(f"\t\t\t(at {fmt(x)} {fmt(y)} 0)")
            L.append("\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(hide yes)\n\t\t\t)")
            L.append("\t\t)")
            L.append("\t)")

        for (x, y, body, size) in self.texts:
            L.append(f'\t(text "{body}"')
            L.append(f"\t\t(exclude_from_sim no)")
            L.append(f"\t\t(at {fmt(x)} {fmt(y)} 0)")
            L.append(f"\t\t(effects\n\t\t\t(font\n\t\t\t\t(size {fmt(size)} {fmt(size)})\n\t\t\t)\n\t\t\t(justify left bottom)\n\t\t)")
            L.append(f'\t\t(uuid "{uid(self.name, "txt", body, x, y)}")')
            L.append("\t)")

        for c in self.comps:
            mir = f"\n\t\t(mirror {c.mirror})" if c.mirror else ""
            L.append("\t(symbol")
            L.append(f'\t\t(lib_id "{c.lib_id}")')
            L.append(f"\t\t(at {fmt(c.x)} {fmt(c.y)} {c.rot}){mir}")
            L.append(f"\t\t(unit {c.unit})")
            L.append("\t\t(exclude_from_sim no)")
            L.append(f"\t\t(in_bom {'yes' if c.in_bom else 'no'})")
            L.append(f"\t\t(on_board {'yes' if c.on_board else 'no'})")
            L.append(f"\t\t(dnp {'yes' if c.dnp else 'no'})")
            L.append(f'\t\t(uuid "{c.uuid}")')
            L.append(self._properties(c))
            for pn in [p.number for p in SymbolLib.pins(c.lib_id) if p.unit in (0, c.unit)]:
                L.append(f'\t\t(pin "{pn}"\n\t\t\t(uuid "{uid(self.name, "pin", c.ref, pn)}")\n\t\t)')
            paths = (instances or {}).get(c.ref) or [(f"/{self.uuid}", c.ref)]
            L.append("\t\t(instances")
            L.append(f'\t\t\t(project "{self.project}"')
            for path, ref in paths:
                L.append(f'\t\t\t\t(path "{path}"')
                L.append(f'\t\t\t\t\t(reference "{ref}")')
                L.append(f"\t\t\t\t\t(unit {c.unit})")
                L.append("\t\t\t\t)")
            L.append("\t\t\t)")
            L.append("\t\t)")
            L.append("\t)")

        for s in self.sheets:
            L.append("\t(sheet")
            L.append(f"\t\t(at {fmt(s.x)} {fmt(s.y)})")
            L.append(f"\t\t(size {fmt(s.w)} {fmt(s.h)})")
            L.append("\t\t(exclude_from_sim no)")
            L.append("\t\t(in_bom yes)")
            L.append("\t\t(on_board yes)")
            L.append("\t\t(dnp no)")
            L.append("\t\t(stroke\n\t\t\t(width 0.1524)\n\t\t\t(type solid)\n\t\t)")
            L.append("\t\t(fill\n\t\t\t(color 0 0 0 0)\n\t\t)")
            L.append(f'\t\t(uuid "{s.uuid}")')
            L.append(f'\t\t(property "Sheetname" "{s.name}"')
            L.append(f"\t\t\t(at {fmt(s.x)} {fmt(s.y - 0.7116)} 0)")
            L.append("\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left bottom)\n\t\t\t)")
            L.append("\t\t)")
            L.append(f'\t\t(property "Sheetfile" "{s.filename}"')
            L.append(f"\t\t\t(at {fmt(s.x)} {fmt(s.y + s.h + 1.4231)} 0)")
            L.append("\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify left top)\n\t\t\t)")
            L.append("\t\t)")
            for sp in s.pins:
                j = "right" if sp.angle == 180 else "left"
                L.append(f'\t\t(pin "{sp.name}" {sp.shape}')
                L.append(f"\t\t\t(at {fmt(sp.x)} {fmt(sp.y)} {sp.angle})")
                L.append(f"\t\t\t(effects\n\t\t\t\t(font\n\t\t\t\t\t(size 1.27 1.27)\n\t\t\t\t)\n\t\t\t\t(justify {j})\n\t\t\t)")
                L.append(f'\t\t\t(uuid "{uid(self.name, "spin", s.name, sp.name)}")')
                L.append("\t\t)")
            L.append("\t\t(instances")
            L.append(f'\t\t\t(project "{self.project}"')
            L.append(f'\t\t\t\t(path "/{self.uuid}"')
            L.append(f'\t\t\t\t\t(page "{s.page}")')
            L.append("\t\t\t\t)")
            L.append("\t\t\t)")
            L.append("\t\t)")
            L.append("\t)")

        if root_page is not None:
            L.append("\t(sheet_instances")
            L.append(f'\t\t(path "/"\n\t\t\t(page "{root_page}")\n\t\t)')
            L.append("\t)")

        L.append("\t(embedded_fonts no)")
        L.append(")")
        return "\n".join(L) + "\n"

    def write(self, path: Path, **kw) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(self.render(**kw))
