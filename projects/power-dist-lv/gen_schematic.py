#!/usr/bin/env python3
"""Generate the power-dist-lv schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && ../../hw check power-dist-lv

Low-voltage sibling of power-dist: same input, battery and logic sheets (imported
from ../power-dist/gen_schematic.py, so a fix there lands here on regeneration),
four 3.3/5 V 1 A outputs instead of the buck-boost / raw channels.

Sheets:
  root            hierarchy only
  input           = power-dist input (VIN 9-30 V, TPS26630 eFuse -> VSYS)
  battery         = power-dist battery (4S LiFePO4, INA228, TPS26630 path, charger port)
  mcu             = power-dist logic sheet with the pin map of docs/pinmap.md
  lv_channel x4   LMR33620 buck 3.3/5 V (FB divider switched by the MCU) ->
                  TPS259621 eFuse: 1.2 A limit, output clamp 3.8/5.7 V, ILM current
                  monitor and VOUT sense to the MCU ADC

Edit this file, never the .kicad_sch. Values: docs/calculations.md.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.name

_spec = importlib.util.spec_from_file_location(
    "pd_gen", HERE.parent / "power-dist" / "gen_schematic.py")
assert _spec and _spec.loader
pd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pd)
pd.PROJECT = PROJECT            # shared builders read the module global at call time

from kisch import Sheet, SheetPin  # noqa: E402  (path set up by pd)

B, g, mpn = pd.B, pd.g, pd.mpn
COMPANY = pd.COMPANY
C0603, C0805, C1206, C1210 = pd.C0603, pd.C0805, pd.C1206, pd.C1210
R0805, LED0603, QSIG = pd.R0805, pd.LED0603, pd.QSIG
L_BUCK = pd.L_BUCK

BUCK = "Regulator_Switching:LMR33620ADDA"
EFUSE_LV = "Power_Management:TPS2596xx"

N_CH = 4

# Input/battery path for ~3.1 A worst case (calculations.md, "Входной путь"):
# ILIM = 18 / 4.53k = 3.97 A, 5 A fuse in a NANO2 body, 440 uF bulk.
# Bulk: 2 x 220 uF 50 V in 10 x 10.2 (470 uF / 50 V exists only as 16 x 16.5 mm V-chip).
PATH_4A = {"fuse": ("5A", "0451005.MRL", "Fuse:Fuse_Littelfuse-NANO2-451_453"),
           "r_ilim": "4.53k 1%",
           "bulk": [("C521", "220u 50V", "EEE-FK1H221P", "Capacitor_SMD:CP_Elec_10x10"),
                    ("C523", "220u 50V", "EEE-FK1H221P", "Capacitor_SMD:CP_Elec_10x10")],
           "note": "ILIM 4 A"}
JST_XH2 = "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"

# STM32G0B1CBT6 LQFP48. Port/AF per pin: docs/pinmap.md.
MCU_PINS = {
    "6": "+3V3", "5": "+3V3", "4": "+3V3", "7": "GND",
    "10": "_nrst", "8": "_osc_in", "9": "_osc_out",
    "11": "CH1_IMON", "12": "CH2_IMON", "13": "CH3_IMON", "14": "CH4_IMON",
    "15": "CH1_VSNS", "16": "CH2_VSNS", "17": "CH3_VSNS", "18": "CH4_VSNS",
    "19": "VIN_IMON", "20": "BAT_IMON", "21": "VIN_SNS", "22": "VSYS_SNS",
    "24": "CH1_EN", "25": "CH2_EN", "26": "CH3_EN", "27": "CH4_EN",
    "30": "CH1_SEL5", "31": "CH2_SEL5", "38": "CH3_SEL5", "39": "CH4_SEL5",
    "23": "CH1_FLT", "29": "CH2_FLT", "32": "CH3_FLT", "2": "CH4_FLT",
    "40": "VIN_FLT", "41": "BAT_FLT", "42": "VIN_PG", "43": "BAT_ALERT",
    "44": "BAT_OFF", "28": "CHG_EN", "1": "_led_run", "37": "_led_flt",
    "45": "I2C_SCL", "46": "I2C_SDA", "47": "_can_rx", "48": "_can_tx",
    "33": "_can_s", "34": "_can_flt",
    "35": "_swdio", "36": "_swclk",
    "3": "NC",
}


def build_lv_channel() -> Sheet:
    s = Sheet("lv_channel", PROJECT, f"{PROJECT}/lv_channel", pwr_base=150, paper="A3",
              title="LV output (x4): LMR33620 buck 3.3/5 V -> TPS259621 eFuse 1.2 A",
              company=COMPANY,
              comments=("SEL5 low (default) = 3.3 V + 3.8 V clamp; SEL5 high = 5 V + 5.7 V clamp",
                        "EN pulled low: output OFF until the MCU drives it; buck runs from VSYS"))
    b = B(s)

    # ---- buck: LMR33620A (400 kHz), values from DS SNVSAW1E table 9-2 (3.3 V and 5 V
    # rows: L 10 uH, COUT 4 x 22 uF, CIN 10 uF + 220 nF, CBOOT 100 nF, CVCC 1 uF, CFF open).
    # EN tied to VIN (DS pin table: "can be connected directly to VIN"); PG unused (open).
    b.ic(BUCK, "U101", "LMR33620A", (g(30), g(40)),
         {"2": "VSYS", "3": "VSYS", "1": "GND", "9": "GND", "4": "NC", "5": "_fb",
          "6": "_vcc", "7": "_boot", "8": "_sw"},
         fields=mpn("LMR33620ADDAR", "Texas Instruments"))
    b.C("C101", "10u 50V", (g(8), g(42)), "VSYS", "GND", fp=C1210)
    b.C("C102", "220n 50V", (g(14), g(42)), "VSYS", "GND", fp=C0805)
    b.C("C103", "1u", (g(20), g(56)), "_vcc", "GND")
    b.C("C104", "100n", (g(46), g(24)), "_boot", "_sw", axis="h")
    # Peak IL = 1.2 A (eFuse limit) + 1.04 A / 2 ripple (30 V -> 5 V) = 1.72 A
    b.two("Device:L", "L101", "10u", (g(56), g(36)), "_sw", "_vbuck", L_BUCK, axis="h",
          fields=mpn("SRN6045TA-100M", "Bourns"))
    for i, x in enumerate((66, 72, 78, 84)):
        b.C(f"C10{5 + i}", "22u 10V", (g(x), g(46)), "_vbuck", "GND", fp=C1206)
    # SW is an "output" pin in the symbol, so the buck output needs a flag for ERC
    b.flag("_vbuck", (g(66), g(30)))

    # ---- output select: VFB 1.0 V. 3.3 V: 100k/43.2k -> 3.31 V.
    # 5 V: 43.2k || 59k = 24.94k -> 5.01 V (DS table: 24.9k). Q101 on = 5 V.
    b.R("R101", "100k 1%", (g(94), g(34)), "_vbuck", "_fb")
    b.R("R102", "43.2k 1%", (g(94), g(46)), "_fb", "GND")
    b.R("R103", "59k 1%", (g(102), g(46)), "_fb", "_fbsw")
    b.ic(QSIG, "Q101", "BSS138", (g(100), g(60)),
         {"3": "_fbsw", "1": "^SEL5", "2": "GND"}, fields=mpn("BSS138LT1G", "onsemi"),
         length=2.54)
    b.R("R104", "100k", (g(86), g(64)), "^SEL5", "GND")
    # OVCSEL (TPS2596 DS 7.5): GND -> 3.83 V clamp, 400k -> 5.69 V. Q102 shorts it
    # while SEL5 is low; Q103 inverts SEL5. 3V3 present, MCU in reset -> 3.8 V clamp.
    b.R("R105", "402k 1%", (g(74), g(78)), "_ovc", "GND")
    b.ic(QSIG, "Q102", "BSS138", (g(64), g(80)),
         {"3": "_ovc", "1": "_ovsn", "2": "GND"}, fields=mpn("BSS138LT1G", "onsemi"),
         length=2.54)
    b.R("R106", "100k", (g(52), g(70)), "+3V3", "_ovsn")
    b.ic(QSIG, "Q103", "BSS138", (g(48), g(86)),
         {"3": "_ovsn", "1": "^SEL5", "2": "GND"}, fields=mpn("BSS138LT1G", "onsemi"),
         length=2.54)

    # ---- eFuse: TPS259621 (OV clamp, auto-retry). Pins: TPS2596 DS 6.
    b.ic(EFUSE_LV, "U102", "TPS259621", (g(124), g(40)),
         {"4": "_vbuck", "3": "^EN", "2": "_dvdt", "1": "GND", "9": "GND",
          "8": "_ovc", "5": "_vout", "6": "^FLT", "7": "_ilm"},
         fields=mpn("TPS259621DDAR", "Texas Instruments"))
    b.C("C109", "100n", (g(110), g(30)), "_vbuck", "GND")
    # EN/UVLO: UVLO(R) 1.2 V, MCU drives 3.3 V (< 6 V max); 100k holds it off in reset
    b.R("R107", "100k", (g(108), g(50)), "^EN", "GND")
    # dVdt: 42000 / 47000 pF = 0.89 mV/us -> 5 V in 5.6 ms, 89 mA into 100 uF (DS eq. 3/4)
    b.C("C110", "47n", (g(114), g(60)), "_dvdt", "GND")
    # ILM: RILM = 903 / (ILIM - 0.0112); 750R -> 1.215 A (DS eq. 5)
    b.R("R108", "750 1%", (g(140), g(60)), "_ilm", "GND")
    # IMON: V = IOUT x 657 uA/A x 750R = 0.49 V/A; 10k + 10n to the ADC pin
    b.R("R109", "10k", (g(148), g(54)), "_ilm", "^IMON", axis="h")
    b.C("C111", "10n", (g(156), g(60)), "^IMON", "GND")
    b.R("R110", "10k", (g(140), g(26)), "+3V3", "^FLT")      # FLT is open drain

    # ---- freewheel Schottky: OUT abs min -0.3 V; DS 10.1/11.1 recommend a Schottky
    # across OUT for negative spikes from inductive loads / cable inductance.
    # Small loads only (relays, buzzers); motors and solenoids go to power-dist OUT3/OUT4.
    b.two("Device:D_Schottky", "D102", "SS14", (g(146), g(70)), "_vout", "GND", pd.D_SMA,
          fields=mpn("SS14-E3/61T", "Vishay"))
    # ---- output: bulk, sense divider (5.83 V max -> 2.92 V), indicator, connector
    b.C("C112", "10u 10V", (g(140), g(84)), "_vout", "GND", fp=C1206)
    b.C("C113", "100n", (g(146), g(84)), "_vout", "GND")
    b.R("R111", "100k 1%", (g(122), g(78)), "_vout", "^VSNS")
    b.R("R112", "100k 1%", (g(122), g(90)), "^VSNS", "GND")
    b.C("C114", "10n", (g(128), g(90)), "^VSNS", "GND")
    b.R("R113", "1.5k", (g(134), g(78)), "_vout", "_led", fp=R0805)
    b.two("Device:LED", "D101", "GREEN", (g(134), g(90)), "GND", "_led", LED0603,
          fields=mpn("KT-0603YG", "Hubei KENTO"))
    b.ic("Connector_Generic:Conn_01x02", "J101", "OUT", (g(154), g(80)),
         {"1": "_vout", "2": "GND"}, fp=JST_XH2, fields=mpn("B2B-XH-A(LF)(SN)", "JST"),
         length=5.08)
    return s


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=900, paper="A3",
              title="${BOARD} rev ${REV}: 4 x 3.3/5 V 1 A outputs with battery backup",
              company=COMPANY,
              comments=("VIN 9-30 V + 4S LiFePO4 -> VSYS -> 4 x (buck 3.3/5 V + eFuse 1.2 A)",
                        "Monitoring/control over CAN FD"))
    for i, (nm, fn, page) in enumerate((("INPUT", "input.kicad_sch", "2"),
                                        ("BATTERY", "battery.kicad_sch", "3"),
                                        ("MCU", "mcu.kicad_sch", "4"))):
        s.subsheet(nm, fn, at=(30 + i * 50, 30), size=(38.1, 25.4), page=page, pins=[])

    def hook(sh, ch, name, d, shape):
        px, py = sh.pin_pos(name)
        q = (round(px + d * 7.62, 4), py)
        s.wire((px, py), q)
        s.glabel(q, f"CH{ch}_{name}", shape, 0 if d > 0 else 180)

    for ch in range(1, N_CH + 1):
        sh = s.subsheet(f"OUT{ch}", "lv_channel.kicad_sch", at=(40 + (ch - 1) * 70, 100),
                        size=(38.1, 25.4), page=str(4 + ch),
                        pins=[SheetPin("EN", "input", side="l", slot=1),
                              SheetPin("SEL5", "input", side="l", slot=3),
                              SheetPin("FLT", "output", side="l", slot=5),
                              SheetPin("IMON", "output", side="r", slot=1),
                              SheetPin("VSNS", "output", side="r", slot=3)])
        for name, d, shape in (("EN", -1, "input"), ("SEL5", -1, "input"),
                               ("FLT", -1, "output"), ("IMON", 1, "output"),
                               ("VSNS", 1, "output")):
            hook(sh, ch, name, d, shape)
    s.text((30, 150), "Repeated sheet lv_channel OUT1..OUT4 -> refs x1xx..x4xx. "
                      "input/battery/mcu are generated by ../power-dist/gen_schematic.py.")
    return s


def main() -> int:
    root = build_root()
    kids = {"input": pd.build_input(PATH_4A), "battery": pd.build_battery(PATH_4A),
            "mcu": pd.build_mcu(pins=MCU_PINS, reg_alert=False)}
    ch = build_lv_channel()
    problems = [p for sh in (root, ch, *kids.values()) for p in sh.validate()]
    if problems:
        print("GEOMETRY PROBLEMS:\n  " + "\n  ".join(problems[:40]))
        return 1

    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    for name, sh in kids.items():
        path = f"/{root.uuid}/{su[name.upper()]}"
        sh.write(HERE / f"{name}.kicad_sch",
                 instances={c.ref: [(path, c.ref)] for c in sh.comps})
    chans = range(1, N_CH + 1)
    inst = {c.ref: [(f"/{root.uuid}/{su[f'OUT{n}']}",
                     f"{c.ref}_{n}" if c.ref.startswith("#") else pd.inst_ref(c.ref, n))
                    for n in chans] for c in ch.comps}
    ch.write(HERE / f"{ch.name}.kicad_sch", instances=inst)

    pro = HERE / f"{PROJECT}.kicad_pro"
    d = json.loads(pro.read_text())
    d["sheets"] = [[root.uuid, "Root"]] + [[su[n], n] for n in
                                           ("INPUT", "BATTERY", "MCU",
                                            *(f"OUT{n}" for n in chans))]
    # VSYS fed by two eFuse OUT pins on purpose: same waiver as power-dist.
    d["erc"]["pin_map"][8][8] = 1
    pro.write_text(json.dumps(d, indent=2) + "\n")
    print(f"wrote {PROJECT}: root + {len(kids)} sheets + lv_channel x{N_CH}, "
          f"{sum(len(k.comps) for k in kids.values()) + N_CH * len(ch.comps)} symbols")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
