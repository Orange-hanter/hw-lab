#!/usr/bin/env python3
"""Transfer function of the schematic as drawn: exported netlist + real values -> I_loop(T).

    ../../hw ai-pack BOARD && python3 verify.py [BOARD_DIR]     # needs a fresh build/*.net

Nodal analysis of the resistor network read from the netlist, with the XTR105 modelled by
SBOS061D fig. 6-1: two 0.8 mA sources, VLIN = VIN+ + (1k/RG)*VIN, I = 4 mA + 40*VIN/RG.
Catches swapped pins and wrong values, which ERC does not. Exits 1 above LIMIT_C.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kisch"))
from kisch import find, find_all, parse_sexp  # noqa: E402

LIMIT_C = 0.05
TLO, THI = -50.0, 150.0


def rtd(t):
    r = 1 + 3.9083e-3 * t - 5.775e-7 * t * t
    return 100 * (r if t >= 0 else r - 4.183e-12 * (t - 100) * t ** 3)


def ohms(v):
    m = re.match(r"([\d.]+)([kR]?)", v)
    return float(m[1]) * (1000 if m[2] == "k" else 1)


def load(board: Path):
    tree = parse_sexp((board / "build" / f"{board.name}.net").read_text())[0]
    val, dnp = {}, set()
    for c in find_all(find(tree, "components"), "comp"):
        ref = str(find(c, "ref")[1])
        val[ref] = str(find(c, "value")[1])
        if any(str(find(p, "name")[1]) == "dnp" for p in find_all(c, "property")):
            dnp.add(ref)
    pin = {}
    for n in find_all(find(tree, "nets"), "net"):
        for x in find_all(n, "node"):
            pin[(str(find(x, "ref")[1]), str(find(x, "pin")[1]))] = str(find(n, "name")[1])
    return val, dnp, pin


def solve(a, b):
    n = len(b)
    for i in range(n):
        p = max(range(i, n), key=lambda k: abs(a[k][i]))
        a[i], a[p], b[i], b[p] = a[p], a[i], b[p], b[i]
        for k in range(i + 1, n):
            f = a[k][i] / a[i][i]
            for j in range(i, n):
                a[k][j] -= f * a[i][j]
            b[k] -= f * b[i]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (b[i] - sum(a[i][j] * x[j] for j in range(i + 1, n))) / a[i][i]
    return x


def loop_current(t, lead, val, dnp, pin):
    u = {k: pin[("U1", str(n))] for k, n in dict(ir1=1, vn=2, rgb=3, rga=4, ret=6, vlin=12,
                                               vp=13, ir2=14).items()}
    res = [(pin[(r, "1")], pin[(r, "2")], ohms(val[r])) for r in val
           if re.match(r"R\d", r) and r not in dnp]
    rg = 1 / sum(1 / r for a, b, r in res if {a, b} == {u["rga"], u["rgb"]})
    res = [x for x in res if {x[0], x[1]} != {u["rga"], u["rgb"]}]
    # three-wire sensor on J2: element between the leads 2 and (1, 3)
    res += [(pin[("J2", "2")], "top", lead), ("top", "bot", rtd(t)),
            (pin[("J2", "1")], "bot", lead), (pin[("J2", "3")], "bot", lead)]
    live = {u["ret"]}                              # drop resistors outside the sensor network
    while grown := {n for r in res if live & set(r[:2]) for n in r[:2]} - live:
        live |= grown
    res = [r for r in res if r[0] in live]
    nodes = sorted(live - {u["ret"]})
    ix = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    a, b = [[0.0] * (n + 1) for _ in range(n + 1)], [0.0] * (n + 1)
    for p, q, r in res:
        for s, o in ((p, q), (q, p)):
            if s in ix:
                a[ix[s]][ix[s]] += 1 / r
                if o in ix:
                    a[ix[s]][ix[o]] -= 1 / r
    b[ix[u["ir1"]]] += 0.8e-3
    b[ix[u["ir2"]]] += 0.8e-3
    k = 1000 / rg                                  # row n: VLIN - (1+k)*VP + k*VN = 0
    a[ix[u["vlin"]]][n] = 1.0                      # unknown n: current of the VLIN source
    a[n][ix[u["vlin"]]] = 1.0
    a[n][ix[u["vp"]]] -= 1 + k
    a[n][ix[u["vn"]]] += k
    x = solve(a, b)
    return 4e-3 + 40 * (x[ix[u["vp"]]] - x[ix[u["vn"]]]) / rg


def main():
    val, dnp, pin = load(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else HERE)
    worst = 0.0
    for lead in (0.01, 5.0):
        err = [((loop_current(t, lead, val, dnp, pin) - 4e-3) / 16e-3 * (THI - TLO) + TLO - t, t)
               for t in range(int(TLO), int(THI) + 1, 5)]
        e, t = max(err, key=lambda q: abs(q[0]))
        worst = max(worst, abs(e))
        ends = ", ".join(f"{t:+d} C: {loop_current(t, lead, val, dnp, pin) * 1e3:.4f} mA" for t in (-50, 50, 150))
        print(f"lead {lead:4.2f} ohm: {ends}; max error {e:+.3f} C at {t:+d} C")
    return 0 if worst <= LIMIT_C else 1


if __name__ == "__main__":
    raise SystemExit(main())
