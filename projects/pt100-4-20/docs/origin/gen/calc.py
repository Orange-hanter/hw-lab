#!/usr/bin/env python3
"""Pt100 -> 4-20 mA transmitter on XTR105: all design numbers.
Source of truth for the sheets and the HTML page.  Every number printed in
schematic.html comes from here (JSON in out/calc.json)."""
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "out")
os.makedirs(OUT, exist_ok=True)

# ---------------- IEC 60751 Pt100 resistance ----------------
def rtd(T):
    """Pt100 resistance, IEC 60751 (alpha 3850 ppm/K)."""
    A, B, C = 3.9083e-3, -5.775e-7, -4.183e-12
    if T >= 0:
        return 100.0 * (1 + A * T + B * T * T)
    return 100.0 * (1 + A * T + B * T * T + C * (T - 100.0) * T ** 3)

def T_from_R(R):
    """Inverse, numeric (bisection)."""
    lo, hi = -200.0, 850.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if rtd(mid) < R: lo = mid
        else: hi = mid
    return (lo + hi) / 2

# ---------------- chosen range ----------------
TMIN, TMAX = -50.0, 150.0
TMID = (TMIN + TMAX) / 2
IREF = 0.8e-3          # XTR105 excitation, A
RLIN_INT = 1000.0      # internal linearisation resistor, ohm

RZ   = rtd(TMIN)
R1   = rtd(TMID)
R2   = rtd(TMAX)
dV   = R2 - RZ                     # resistance span
VFS  = IREF * dV                   # differential input at full scale (V)
DELTA = 2 * R1 - R2 - RZ           # twice the midpoint deviation from the chord

# --- 3-wire Pt100 with linearisation (formulas as printed in SBOS061D, Table 7-1 / Fig 6-3) ---
RG_3W    = 2 * (R2 - RZ) * (R1 - RZ) / (R2 - R1)
RLIN1    = RLIN_INT * (R2 - R1) / (2 * DELTA)
RLIN2    = (RLIN_INT + RG_3W) * (R2 - R1) / (2 * DELTA)
# --- 2-wire Pt100 with linearisation (Fig 7-1 notes 2,3) ---
RG_2W    = (2 * R1 * (R2 + RZ) - 4 * R2 * RZ) / (R2 - R1)
RLIN1_2W = RLIN_INT * (R2 - R1) / (2 * DELTA)
# --- no linearisation ---
RG_NOLIN = 2500.0 * VFS            # RG = 2500 * VFS (datasheet 6.3.1)

# ---------------- transfer model of the 3-wire circuit ----------------
# XTR105 internals (Fig 6-1): VLIN = VIN+ + (1k/RG)*VIN ; I_O = 4mA + 40*VIN/RG
def sim3w(R, RG, rl1, rl2, RZv, iref=IREF, rlead=0.0, mismatch=1.0):
    """I_O(R) for a 3-wire RTD.  iref = IR1, mismatch = IR2/IR1.
    rlead = resistance of EACH RTD lead (equal)."""
    a = (RLIN_INT / RG) / rl1              # I_LIN1 = a * VIN
    b = (1 + RLIN_INT / RG) / rl2          # I_LIN2 = b * VIN
    i2 = iref * mismatch
    # VIN = (iref + a VIN)(R+rlead) - (i2 + b VIN)(RZ+rlead)
    num = iref * (R + rlead) - i2 * (RZv + rlead)
    den = 1.0 - a * (R + rlead) + b * (RZv + rlead)
    VIN = num / den
    return 4e-3 + 40.0 * VIN / RG

def sim2w(R, RG, rl1, RZv, iref=IREF):
    a = (RLIN_INT / RG) / rl1              # I_LIN = a VIN into RTD node
    VIN = iref * (R - RZv) / (1.0 - a * R)
    return 4e-3 + 40.0 * VIN / RG

def ideal_I(T):
    return 4e-3 + 16e-3 * (T - TMIN) / (TMAX - TMIN)

# ---------------- residual error of the ideal (exact) design ----------------
Ts = [TMIN + i * 0.25 for i in range(int((TMAX - TMIN) / 0.25) + 1)]
err_lin = max(abs((sim3w(rtd(T), RG_3W, RLIN1, RLIN2, RZ) - ideal_I(T)) / 16e-3) * 100 for T in Ts)
# no linearisation: best-fit gain, zero at TMIN
rg_nl = RG_NOLIN
err_nolin = []
for T in Ts:
    i = sim3w(rtd(T), rg_nl, 1e12, 1e12, RZ)   # rlin open -> no linearisation current
    err_nolin.append((T, (i - ideal_I(T)) / 16e-3 * 100))
worst_nolin = max(err_nolin, key=lambda p: abs(p[1]))

# ---------------- resistors rounded to E96 0.1 % + 10 ohm trim ----------------
E96 = [1.00, 1.02, 1.05, 1.07, 1.10, 1.13, 1.15, 1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.37,
       1.40, 1.43, 1.47, 1.50, 1.54, 1.58, 1.62, 1.65, 1.69, 1.74, 1.78, 1.82, 1.87, 1.91,
       1.96, 2.00, 2.05, 2.10, 2.15, 2.21, 2.26, 2.32, 2.37, 2.43, 2.49, 2.55, 2.61, 2.67,
       2.74, 2.80, 2.87, 2.94, 3.01, 3.09, 3.16, 3.24, 3.32, 3.40, 3.48, 3.57, 3.65, 3.74,
       3.83, 3.92, 4.02, 4.12, 4.22, 4.32, 4.42, 4.53, 4.64, 4.75, 4.87, 4.99, 5.11, 5.23,
       5.36, 5.49, 5.62, 5.76, 5.90, 6.04, 6.19, 6.34, 6.49, 6.65, 6.81, 6.98, 7.15, 7.32,
       7.50, 7.68, 7.87, 8.06, 8.25, 8.45, 8.66, 8.87, 9.09, 9.31, 9.53, 9.76]
def e96(x, lo=1.0):
    """nearest E96 value (decade-scaled)."""
    if x <= 0: return None
    dec = 10 ** math.floor(math.log10(x))
    while True:
        cands = [d * dec for d in E96] + [100 * dec]
        v = min(cands, key=lambda c: abs(c - x))
        if v >= x / 20: return v
        dec /= 10

RZ_FIXED = e96(RZ)                 # nearest E96 below? check both
RZ_FIXED_LO = e96(RZ - 1.7)
RG_FIX = 158.0                     # E96 158 ohm (see report)
RG_FIX_CHOICE = e96(RG_3W - 0.5)
RLIN1_STD = e96(RLIN1)
RLIN2_STD = e96(RLIN2)

# 3-wire with standard parts and trims set exactly (trim absorbs the rest)
def trim_solution():
    # TR1 (zero) trims RZ to exact RZ; TR2 trims RG to exact RG. Residue: RLIN1/2 rounding only.
    e = max(abs((sim3w(rtd(T), RG_3W, RLIN1_STD, RLIN2_STD, RZ) - ideal_I(T)) / 16e-3) * 100 for T in Ts)
    return e
err_after_round = trim_solution()

# worst case rounding only (no trim, RG 158, RZ 80.6, RLIN 1 %)
err_notrim = max(abs((sim3w(rtd(T), RG_FIX, RLIN1_STD, RLIN2_STD, e96(RZ + 0.2)) - ideal_I(T)) / 16e-3) * 100 for T in Ts)

# ---------------- error budget, ppm of 16 mA span ----------------
# datasheet max values (XTR105P/U, SBOS061D 5.4), referred to full scale VFS
ppm = lambda v: v / VFS * 1e6
budget = []
def add(name, unadj, adj, drift20=None, drift125=None):
    budget.append(dict(name=name, unadj=unadj, adj=adj, drift20=drift20 or 0.0, drift125=drift125 or 0.0))

# initial errors (max)
add("Vos входа 250 мкВ", ppm(250e-6), 0, ppm(1.5e-6 * 20), ppm(1.5e-6 * 125))
add("Ток смещения 25 нА (RZ 80 Ом)", 25e-9 * RZ / VFS * 1e6, 0, 20e-12 * 20 * RZ / VFS * 1e6, 20e-12 * 125 * RZ / VFS * 1e6)
add("Точность источника 0.4 %", 4000, 0, 75e-6 * 20 * 1e6, 75e-6 * 125 * 1e6)
add("Рассогласование IR1/IR2 0.2 % x RZ/dR", 0.002 * RZ / dV * 1e6, 0, 30e-6 / 1.0 * 20 * RZ / dV * 1e6, 30e-6 * 125 * RZ / dV * 1e6)
add("Начальная ошибка крутизны 0.4 %", 4000, 0, 25e-6 * 20 * 1e6, 25e-6 * 125 * 1e6)
add("Смещение нуля 50 мкА", 50e-6 / 16e-3 * 1e6, 0, 0.5e-6 * 20 / 16e-3 * 1e6, 0.5e-6 * 125 / 16e-3 * 1e6)
add("Нелинейность 0.01 %", 100, 100, 0, 0)
add("RZ / RG 0.1 % (после подстройки)", 0, 0, 0, 0)
b_unadj = sum(b["unadj"] for b in budget)
b_adj   = sum(b["adj"] for b in budget)
b_d20   = sum(b["drift20"] for b in budget)
b_d125  = sum(b["drift125"] for b in budget)

# typical drift (datasheet typ: 0.4 uV/C, 15 ppm/C ref, 3 ppm/C matching, 3 ppm/C span, 0.07 uA/C zero)
typ125 = (0.4e-6 * 125 / VFS * 1e6 + 15e-6 * 125 * 1e6 + 3e-6 * 125 * RZ / dV * 1e6 + 3e-6 * 125 * 1e6
          + 0.07e-6 * 125 / 16e-3 * 1e6 + 25e-6 * 125 * 1e6)

# ---------------- loop / compliance ----------------
def loop_table(VPS=24.0, Vprot=1.4, Vmin=7.5, I_max=0.020):
    rows = []
    for RL in (100, 250, 500):
        Vmin_supply = Vmin + Vprot + I_max * RL
        avail = VPS - I_max * RL - Vprot
        return rows

comp = []
for RL in (100, 250, 500):
    V_min = 7.5 + 1.4 + 0.020 * RL
    max_cable = (24.0 - V_min) / 0.020 - 0        # total loop resistance budget at 24 V
    length_km = max_cable / 72.0                   # 2 x 36 ohm/km (0.5 mm2 Cu, out+return)
    comp.append(dict(RL=RL, Vmin=V_min, Rcable=max_cable, km=length_km,
                     Pq1_24=(24.0 - 0.020 * RL - 7.5) * 0.020,
                     Pq1_36=(36.0 - 0.020 * RL - 7.5) * 0.020))

# ---------------- self-heating ----------------
P_rtd = (IREF ** 2) * R2            # W at TMAX
# ---------------- check table: ideal output current vs T ----------------
check = []
for T in (-50, -25, 0, 25, 50, 75, 100, 125, 150):
    I = sim3w(rtd(T), RG_3W, RLIN1_STD, RLIN2_STD, RZ)
    check.append(dict(T=T, R=rtd(T), I_mA=I * 1e3, I_ideal_mA=ideal_I(T) * 1e3,
                      err_C=(T_from_R(RZ) + 0)))  # placeholder overwritten below
for c in check:
    c["err_C"] = 0.0

# error in degC from the rounded RLIN values (after RZ/RG trims)
errC_round = max(abs(T_from_R(RZ) + 0) for _ in [0])   # dummy
def I_to_T(I):
    return TMIN + (I - 4e-3) / 16e-3 * (TMAX - TMIN)
errC_round = max(abs(I_to_T(sim3w(rtd(T), RG_3W, RLIN1_STD, RLIN2_STD, RZ)) - T) for T in Ts)

# ---------------- digital variant ----------------
IDAC = 0.25e-3
RREF = 6650.0
PGA = 64
Vref_adc = IDAC * RREF
v_adc_fs = VFS * PGA
adc_lsb_C = (Vref_adc / 2 ** 24) * PGA / (PGA * IREF * dV / (TMAX - TMIN)) if False else None
lsb_V = Vref_adc / 2 ** 24
sens = IREF * dV / (TMAX - TMIN)              # V per K at input (before PGA)
adc_lsb_C = lsb_V / (PGA * sens)
dac_lsb_A = 16e-3 / 4096
dac_lsb_C = dac_lsb_A / 16e-3 * (TMAX - TMIN)
# power: XTR116 IQ + ADC + MCU + LDO
Iq_loop = 0.300e-3 + 0.280e-3 + 0.5e-3 + 0.010e-3 + 2 * IDAC + 0.200e-3

# ---------------- rescale table for other spans ----------------
def design(Tlo, Thi, wires=3):
    rz, r1, r2 = rtd(Tlo), rtd((Tlo + Thi) / 2), rtd(Thi)
    d = 2 * r1 - r2 - rz
    out = dict(Tlo=Tlo, Thi=Thi, RZ=rz, R1=r1, R2=r2, delta=d)
    if wires == 3:
        if d <= 0: return None
        rg = 2 * (r2 - rz) * (r1 - rz) / (r2 - r1)
        out.update(RG=rg, RLIN1=RLIN_INT * (r2 - r1) / (2 * d), RLIN2=(RLIN_INT + rg) * (r2 - r1) / (2 * d))
    else:
        if d <= 0: return None
        out.update(RG=(2 * r1 * (r2 + rz) - 4 * r2 * rz) / (r2 - r1), RLIN1=RLIN_INT * (r2 - r1) / (2 * d))
    return out

spans = []
for lo, hi in [(-50, 150), (0, 100), (0, 150), (0, 200), (-100, 200), (-50, 250), (-200, 600)]:
    d3 = design(lo, hi, 3)
    if d3:
        d3["RLIN1_std"] = e96(d3["RLIN1"]); d3["RLIN2_std"] = e96(d3["RLIN2"])
        d3["RG_std"] = e96(d3["RG"]); d3["RZ_std"] = e96(d3["RZ"] + 0.2)
        spans.append(d3)

# ---------------- digital interface numbers ----------------
V_DAC_LO = 0.66           # V -> 40 uA -> 4 mA
V_DAC_FS = 3.3            # V -> 200 uA -> 20 mA
R_IN = 16.5e3
I_IN_LO, I_IN_FS = V_DAC_LO / R_IN, V_DAC_FS / R_IN
DAC_BITS = 12
dac_step_V = V_DAC_FS / 2 ** DAC_BITS
dac_step_A = dac_step_V / R_IN * 100
dac_step_C = dac_step_A / 16e-3 * (TMAX - TMIN)
dac_range_V = V_DAC_FS - V_DAC_LO
v_in_fs_adc = IDAC * dV * PGA

res = dict(
    spans=spans,
    digital2=dict(R_IN=R_IN, V_DAC_LO=V_DAC_LO, V_DAC_FS=V_DAC_FS, I_IN_LO_mA=I_IN_LO * 1e3,
                  I_IN_FS_mA=I_IN_FS * 1e3, dac_step_mV=dac_step_V * 1e3, dac_step_uA=dac_step_A * 1e6,
                  dac_step_C=dac_step_C, v_in_fs_adc=v_in_fs_adc, share=v_in_fs_adc / Vref_adc),
    range=dict(TMIN=TMIN, TMAX=TMAX, TMID=TMID),
    R=dict(RZ=RZ, R1=R1, R2=R2, dV=dV, VFS_mV=VFS * 1e3, DELTA=DELTA),
    R_good=dict(RG_3W=RG_3W, RLIN1=RLIN1, RLIN2=RLIN2),
    R_2w=dict(RG_2W=RG_2W, RLIN1_2W=RLIN1_2W),
    RG_NOLIN=RG_NOLIN,
    std=dict(RZ=e96(RZ + 0.2), RG=RG_FIX, RLIN1=RLIN1_STD, RLIN2=RLIN2_STD,
             RZ_exact=RZ, RG_exact=RG_3W),
    err_lin_ppm=err_lin * 1e4, err_nolin_ppm=worst_nolin[1] * 1e4, worst_nolin_T=worst_nolin[0],
    err_after_round_ppm=err_after_round * 1e4, err_notrim_ppm=err_notrim * 1e4,
    errC_round=errC_round,
    budget=budget, b_unadj=b_unadj, b_adj=b_adj, b_d20=b_d20, b_d125=b_d125, typ125=typ125,
    comp=comp, P_rtd_uW=P_rtd * 1e6,
    check=check,
    digital=dict(IDAC=IDAC, RREF=RREF, PGA=PGA, Vref_adc=Vref_adc, adc_lsb_C=adc_lsb_C,
                 dac_lsb_C=dac_lsb_C, Iq_loop_ma=Iq_loop * 1e3),
)

with open(os.path.join(OUT, "calc.json"), "w") as f:
    json.dump(res, f, indent=1)

if __name__ == "__main__":
    def p(k, v): print(f"{k:<34} {v}")
    print("=== Pt100, range", TMIN, "..", TMAX, "C ===")
    for T in (TMIN, TMID, TMAX): print(f"  R({T:+.0f}) = {rtd(T):.3f} ohm")
    p("dV (span)", f"{dV:.3f} ohm")
    p("VFS = 0.8mA*dV", f"{VFS*1e3:.2f} mV")
    p("DELTA=2R1-R2-RZ", f"{DELTA:.4f} ohm")
    p("RG 3-wire", f"{RG_3W:.3f} ohm")
    p("RLIN1", f"{RLIN1:.1f} ohm")
    p("RLIN2", f"{RLIN2:.1f} ohm")
    p("RG 2-wire (+lin)", f"{RG_2W:.3f} ohm")
    p("RLIN1 2-wire", f"{RLIN1_2W:.1f} ohm")
    p("RG no-lin (2500*VFS)", f"{RG_NOLIN:.3f} ohm")
    p("E96 nearest", f"RZ {e96(RZ+0.2)}, RG {RG_FIX}, RLIN1 {RLIN1_STD}, RLIN2 {RLIN2_STD}")
    p("nonlinearity error at T=mid, ppm FS", f"{err_lin*1e4:.1f}")
    p("no-lin worst error, ppm FS", f"{worst_nolin[1]*1e4:.0f} at {worst_nolin[0]:.1f} C")
    p("error after rounding RLIN, ppm FS", f"{err_after_round*1e4:.1f}  ({errC_round:.3f} C)")
    p("error no trim, ppm FS", f"{err_notrim*1e4:.0f}")
    print("--- budget ppm ---")
    for b in budget:
        print(f"  {b['name']:<40}{b['unadj']:>8.0f}{b['adj']:>8.0f}{b['drift20']:>8.0f}{b['drift125']:>8.0f}")
    p("TOTAL unadj", f"{b_unadj:.0f} ppm = {b_unadj/1e4:.2f} %")
    p("TOTAL adj (initial)", f"{b_adj:.0f} ppm = {b_adj/1e4:.2f} %")
    p("DRIFT 20 K max", f"{b_d20:.0f} ppm = {b_d20/1e4:.2f} %")
    p("DRIFT 125 K max", f"{b_d125:.0f} ppm = {b_d125/1e4:.2f} %")
    p("DRIFT 125 K typ", f"{typ125:.0f} ppm = {typ125/1e4:.2f} %")
    print("--- loop ---")
    for c in comp: print("  ", c)
    p("P_rtd at 150C, uW", f"{P_rtd*1e6:.1f}")
    print("--- check table ---")
    for c in check: print(f"  T={c['T']:>4}  R={c['R']:8.3f}  I={c['I_mA']:.4f} mA (ideal {c['I_ideal_mA']:.4f})")
    print("--- digital ---")
    p("Vref", f"{Vref_adc} V"); p("ADC LSB, C", f"{adc_lsb_C:.4f}"); p("DAC LSB, C", f"{dac_lsb_C:.4f}")
    p("Iq_loop, mA", f"{Iq_loop*1e3:.3f}")
