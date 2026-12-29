#!/usr/bin/env python3
"""Check the schematic as drawn (exported netlist + real values) against the firmware.

    ../../hw ai-pack pt100-4-20-mcu && python3 verify.py      # needs a fresh build/*.net

1. firmware/port/board.h pins sit on the nets they are named after (package pins from the library).
2. Sensor network: IDACs into U2.6/U2.7, node voltages -> code -> ohms the way app.c does it.
3. PWM filter: gain equals the default in core/nv.c, ripple.
4. Polarised parts, clamps, U1 pins. Exits 1 on any mismatch.
"""
import importlib.util
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kisch"))
import kisch  # noqa: E402

spec = importlib.util.spec_from_file_location("rect", HERE.parent / "pt100-4-20" / "verify.py")
rect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rect)
ohms, rtd = rect.ohms, rect.rtd

AVDD, IDAC, VREF, F_PWM = 5.0, 250e-6, 2.5, 8e6 / 1024
val, dnp, pin = rect.load(HERE)
bad = []


def check(what, ok, got=""):
    if not ok:
        bad.append(f"FAIL {what} {got}")


def ends(ref):
    return {pin[(ref, "1")], pin[(ref, "2")]}


def solve(edges, sources, fixed):
    """Node voltages. edges: (a, b, siemens); sources: {node: amps}; fixed: {node: volts}."""
    nodes = sorted({n for a, b, _ in edges for n in (a, b)} - set(fixed))
    ix = {n: i for i, n in enumerate(nodes)}
    m = [[0j] * len(nodes) for _ in nodes]
    rhs = [complex(sources.get(n, 0)) for n in nodes]
    for a, b, g in edges:
        for s, o in ((a, b), (b, a)):
            if s in ix:
                m[ix[s]][ix[s]] += g
                if o in ix:
                    m[ix[s]][ix[o]] -= g
                else:
                    rhs[ix[s]] += g * fixed[o]
    return {**dict(zip(nodes, rect.solve(m, rhs))), **fixed}


def edges(refs, freq=0.0):
    out = []
    for r in refs:
        if r[0] == "R":
            g = 1 / ohms(val[r])
        else:
            v = re.match(r"([\d.]+)([un])F", val[r])
            g = 2j * math.pi * freq * float(v[1]) * {"u": 1e-6, "n": 1e-9}[v[2]]
        out.append((pin[(r, "1")], pin[(r, "2")], g))
    return out


# 1. pin map
lib = next(c for c in vars(kisch).values() if isinstance(c, type) and hasattr(c, "pins"))
pkg = {p.name.split("/")[0]: p.number for p in lib.pins("MCU_Puya:PY32F002AF15P")}
table = re.findall(r"#define PIN_(\w+)\s+GPIO([A-F]), (\d+)",
                   (HERE / "firmware/port/board.h").read_text())
check("pin table", len(table) == 8, len(table))
for name, port, n in table:
    net = pin[("U3", pkg[f"P{port}{n}"])]
    check(f"PIN_{name} = P{port}{n}", net == f"/{name}", net)
for a, b in (("SCLK", "1"), ("CS", "2"), ("DIN", "16"), ("DOUT", "15"), ("DRDY", "14")):
    check(f"U2.{b}", pin[("U2", b)] == f"/{a}", pin[("U2", b)])

# 2. sensor network
u2 = {k: pin[("U2", str(n))]
      for k, n in dict(ain0=11, ain1=10, ain2=7, ain3=6, refp=9, refn=8).items()}
sense = [r for r in val if r[0] == "R" and not ends(r).isdisjoint({"/RTD1", "/RTD2", "/RTD3"})]
worst = 0.0
for lead in (0.01, 5.0):
    for t in range(-50, 151, 10):
        e = edges(sense) + [
            (pin[("J2", "2")], "top", 1 / lead), ("top", "bot", 1 / rtd(t)),
            (pin[("J2", "1")], "bot", 1 / lead), (pin[("J2", "3")], "bot", 1 / lead)]
        v = {k: complex(x).real
             for k, x in solve(e, {u2["ain2"]: IDAC, u2["ain3"]: IDAC}, {"/IRET": 0.0}).items()}
        d, ref = v[u2["ain0"]] - v[u2["ain1"]], v[u2["refp"]] - v[u2["refn"]]
        worst = max(worst, abs(d * 16 / ref * 412.5 - rtd(t)))
        cm = (v[u2["ain0"]] + v[u2["ain1"]]) / 2
        top = max(v[u2["ain2"]], v[u2["ain3"]])
        check("IDAC compliance", top <= AVDD - 0.9, top)
        check("PGA common mode", max(AVDD / 4, 0.2 + 8 * d) <= cm <= AVDD - 0.2 - 8 * d, cm)
check("resistance", worst < 0.001, worst)
print(f"sensor: max error {worst * 1000:.3f} mohm, Vref {ref:.3f} V, common mode {cm:.3f} V, "
      f"IDAC pins up to {top:.2f} V")

# 3. PWM -> IIN (virtual ground)
src, iin = pin[("U4", "4")], pin[("U1", "2")]
chain = [r for r in val if r[0] in "RC" and not ends(r).isdisjoint({src, "/FILT1", "/FILT2", iin})]
last = next(r for r in chain if iin in ends(r))
before = (ends(last) - {iin}).pop()


def i_in(freq, amp):
    v = solve(edges(chain, freq), {}, {src: amp, iin: 0.0, "/IRET": 0.0})
    return abs(v[before]) / ohms(val[last])


full = 100e3 * i_in(0, VREF)                                    # mA at duty 1
nominal = float(re.search(r"\.i_k = ([\d.]+)f", (HERE / "firmware/core/nv.c").read_text())[1])
check("output gain vs nv.c", abs(full - nominal) < 0.001, full)
check("buffer supply", pin[("U4", "5")] == pin[("U1", "1")] == "/VREF")
ripple = 2 * 100e6 * i_in(F_PWM, 2 * VREF / math.pi)            # uA p-p, fundamental, 50 % duty
print(f"output: {full:.4f} mA at duty 1, PWM ripple {ripple:.2f} uA p-p at {F_PWM / 1e3:.1f} kHz")
check("ripple", ripple < 5, ripple)

# 4. polarity
for d in ("D4", "D5", "D6"):                                    # BAV199: 1 = A, 2 = K, 3 = common
    check(f"{d} clamp", (pin[(d, "1")], pin[(d, "2")]) == ("/IRET", "/+5V"))
check("sensor lines clamped",
      {pin[(d, "3")] for d in ("D4", "D5", "D6")} == {"/RTD1", "/RTD2", "/RTD3"})
check("D3", (pin[("D3", "1")], pin[("D3", "2")]) == ("/V+", "/IO"))     # 1 = K
check("D2", (pin[("D2", "3")], pin[("D2", "4")]) == ("/V_BR", "/IO"))   # 3 = +, 4 = -
check("U1", [pin[("U1", str(n))] for n in range(1, 9)] ==
      ["/VREF", "/IIN", "/IRET", "/IO", "/Q1_E", "/Q1_B", "/V+", "/VREG"])

print("\n".join(bad) if bad else "ok")
sys.exit(bool(bad))
