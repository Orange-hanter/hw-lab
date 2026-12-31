#!/usr/bin/env python3
"""Generate the power-dist schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && ../../hw check power-dist

Edit this file, never the .kicad_sch: every coordinate comes from library pin
positions and every connection is a named label, so the netlist is exactly what
is written below. Component values carry their source in comments
(docs/calculations.md has the arithmetic, docs/datasheets.md the references).

Sheets:
  root            hierarchy only
  input           VIN 9-30 V: fuse, TVS, TPS26630 eFuse + reverse blocking FET -> VSYS
  battery         4S battery port: fuse, shunt + INA228, TPS26630 path -> VSYS,
                  charger-module port, VIN-priority logic
  reg_channel x2  OUT1, OUT2: LM5176 4-switch buck-boost, 3.3-24 V set by MCU DAC,
                  2 A hardware CC limit, INA228 on the output shunt
  out_channel x2  OUT3, OUT4: TPS26630 eFuse, raw VSYS, IMON / VOUT sense to MCU ADC
  mcu             LMR36510 3V3 buck, STM32G0B1 + 8 MHz HSE, CAN FD (TCAN337G), SWD, LEDs
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kisch"))
from kisch import Sheet, SheetPin, SymbolLib  # noqa: E402

PROJECT = HERE.name
COMPANY = "LianTech"

# ------------------------------------------------------------------ footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
R2512 = "Resistor_SMD:R_2512_6332Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
C1210 = "Capacitor_SMD:C_1210_3225Metric"
CP8 = "Capacitor_SMD:CP_Elec_8x10.5"
CP10 = "Capacitor_SMD:CP_Elec_10x10.5"
LED0603 = "LED_SMD:LED_0603_1608Metric"
D_SMA = "Diode_SMD:D_SMA"
D_SMB = "Diode_SMD:D_SMB"
D_SMC = "Diode_SMD:D_SMC"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
FUSE2920 = "Fuse:Fuse_2920_7451Metric"
FUSE1812 = "Fuse:Fuse_1812_4532Metric"
FUSE_NANO2 = "Fuse:Fuse_Littelfuse-NANO2-451_453"
TB2 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
TB3 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal"
TB4 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal"
HDR5 = "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical"
SJ = "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"
L_BUCK = "Inductor_SMD:L_Bourns_SRN6045TA"
L_BB = "Inductor_SMD:L_12x12mm_H8mm"
FB1206 = "Inductor_SMD:L_1206_3216Metric"
SOIC8 = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
XTAL = "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm"

EFUSE = "Power_Management:TPS26630RGE"
QBLK = "Transistor_FET:CSD19537Q3"   # TPS2663 DS 9.2.2.6: >= 80 V N-FET for Q1
QSIG = "Transistor_FET:BSS138"       # TPS2663 DS 8.3.5: Q2 >= 15 V, Ciss <= 50 pF


def mpn(part: str, mfr: str, lcsc: str = "") -> dict:
    return {"MPN": part, "Manufacturer": mfr, **({"LCSC": lcsc} if lcsc else {})}


# ------------------------------------------------------------------ helpers
G = 2.54


def g(n: float) -> float:
    return round(n * G, 4)


class B:
    """Thin layer over Sheet: place a part and label each pin in one call."""

    def __init__(self, s: Sheet):
        self.s = s

    def two(self, lib, ref, val, at, n1, n2, fp, axis="v", flip=False, fields=None,
            dnp=False):
        c = self.s.place_axis(lib, ref, val, at=at, axis=axis, flip=flip, footprint=fp,
                              fields=fields, dnp=dnp)
        for pin, net in (("1", n1), ("2", n2)):
            self.net(c, pin, net)
        return c

    def net(self, c, pin, net, length=2.54):
        if net is None:
            return
        if net == "NC":
            self.s.nc_pin(c, pin)
        elif net in ("GND", "+3V3"):
            self.s.pin_power(c, pin, net, length=length)
        elif net.startswith("^"):          # hierarchical label
            self.s.stub_label(c, pin, net[1:], length=length, kind="hier")
        elif net.isupper() and not net.startswith("_"):   # global net
            self.s.stub_label(c, pin, net, length=length, kind="global")
        else:                              # sheet-local net
            self.s.stub_label(c, pin, net.lstrip("_"), length=length)

    def ic(self, lib, ref, val, at, nets: dict, fp=None, fields=None, length=5.08, mirror=""):
        # Symbols with a fixed package carry their footprint in the library.
        fp = fp or SymbolLib.prop(lib, "Footprint", "")
        c = self.s.place(lib, ref, val, at=at, fields=fields, footprint=fp, mirror=mirror)
        for pin, net in nets.items():
            self.net(c, pin, net, length=length)
        return c

    def R(self, ref, val, at, n1, n2, fp=R0603, **kw):
        return self.two("Device:R", ref, val, at, n1, n2, fp, **kw)

    def C(self, ref, val, at, n1, n2, fp=C0603, **kw):
        return self.two("Device:C", ref, val, at, n1, n2, fp, **kw)

    def flag(self, net, at):
        f = self.s.power("PWR_FLAG", at)
        self.net(f, "1", net)


# Net naming: UPPERCASE = global (crosses sheets), _lower/Mixed = local,
# ^NAME = hierarchical pin of a repeated sheet.

# ------------------------------------------------------------------ eFuse block
def efuse(b: B, ref: str, at, *, in_sys, in_pin, out, uv_top, r_uv, r_ilim, c_dvdt,
          mode_gnd: bool, shdn, imon, flt, pgth=None, pgood=None, base=0, mode_dnp=False):
    """TPS26630 with its programming network. Pin functions: TPS2663 DS Table 5-1.

    r_uv = (R1, R2, R3) of the IN_SYS-UVLO-OVP-GND string (DS eq. 9/10).
    """
    x, y = at
    n = lambda s: f"_{ref}_{s}"
    nets = {"1": in_pin, "2": in_pin, "5": in_sys, "6": n("uvlo"), "7": n("ovp"),
            "8": "GND", "25": "GND", "9": n("dvdt"), "10": n("ilim"), "11": n("mode"),
            "12": shdn, "13": n("imon"), "14": flt, "15": pgth or "GND",
            "16": pgood or "NC", "17": out, "18": out}
    for p in ("19", "20", "21", "22", "23", "24"):
        nets[p] = "NC"
    if in_sys == in_pin:   # no blocking FET: DS 8.3.5, B_GATE and DRV open
        nets["3"] = "NC"
        nets["4"] = "NC"
    else:
        nets["3"] = n("bgate")
        nets["4"] = n("drv")
    b.ic(EFUSE, ref, "TPS26630", (x, y), nets, fields=mpn("TPS26630RGER", "Texas Instruments"))

    r1, r2, r3 = r_uv
    k = base
    b.R(f"R{k+1}", r1, (x - g(16), y - g(10)), uv_top, n("uvlo"))
    b.R(f"R{k+2}", r2, (x - g(16), y), n("uvlo"), n("ovp"))
    b.R(f"R{k+3}", r3, (x - g(16), y + g(10)), n("ovp"), "GND")
    b.R(f"R{k+4}", r_ilim, (x + g(4), y + g(18)), n("ilim"), "GND")
    if c_dvdt:
        b.C(f"C{k+1}", c_dvdt, (x - g(4), y + g(18)), n("dvdt"), "GND", fp=C0603)
    else:  # DS 8.3.1: dVdT open = fastest slew; footprint kept for tuning
        b.C(f"C{k+1}", "DNP", (x - g(4), y + g(18)), n("dvdt"), "GND", fp=C0603, dnp=True)
    # MODE: open = latch, GND = auto-retry (DS 6.5 MODE_SEL)
    if mode_gnd:
        b.R(f"R{k+5}", "0", (x + g(12), y + g(18)), n("mode"), "GND")
    else:
        b.R(f"R{k+5}", "0", (x + g(12), y + g(18)), n("mode"), "GND", dnp=True)
    # IMON: 27.9 uA/A x 16.9k = 0.47 V/A, 6 A -> 2.83 V (< 3.3 V ADC, < 4 V clamp)
    b.R(f"R{k+6}", "16.9k 1%", (x + g(20), y + g(18)), n("imon"), "GND")
    b.R(f"R{k+7}", "1k", (x + g(28), y + g(10)), n("imon"), imon, axis="h")
    b.C(f"C{k+2}", "10n", (x + g(36), y + g(18)), imon, "GND")
    # FLT is open drain (DS 6.5, 70 ohm pull-down): pull-up to logic rail
    b.R(f"R{k+8}", "10k", (x + g(28), y - g(10)), "+3V3", flt)
    # Local decoupling, DS 6.3: >= 0.1 uF on IN, IN_SYS, OUT
    b.C(f"C{k+3}", "1u 50V", (x - g(26), y - g(10)), in_pin, "GND", fp=C1206)
    b.C(f"C{k+4}", "1u 50V", (x + g(36), y - g(10)), out, "GND", fp=C1206)


def blocking_fets(b: B, qref: str, q2ref: str, at, efuse_ref: str, supply: str, inner: str):
    """Q1 back-to-back with the internal FET; Q2 = fast gate pull-down (DS 8.3.5).
    Q1: S -> IN_SYS (supply side), D -> IN pins, G -> B_GATE.
    Q2: D -> B_GATE, G -> DRV, S -> IN_SYS."""
    x, y = at
    bg, drv = f"_{efuse_ref}_bgate", f"_{efuse_ref}_drv"
    b.ic(QBLK, qref, "CSD19537Q3", (x, y),
         {"1": supply, "2": supply, "3": supply, "4": bg, "5": inner},
         fields=mpn("CSD19537Q3", "Texas Instruments"), length=2.54)
    b.ic(QSIG, q2ref, "BSS138", (x, y + g(10)),
         {"3": bg, "1": drv, "2": supply}, fields=mpn("BSS138LT1G", "onsemi"), length=2.54)


# ------------------------------------------------------------------ sheets
# Input/battery path sizing. power-dist-lv passes a smaller one (its loads need ~3 A).
PATH_6A = {"fuse": ("10A", "TODO-10A-2920", FUSE2920), "r_ilim": "3k 1%",
           "bulk": [("C521", "470u 50V", "TODO-470u-50V-10x10.5", CP10),
                    ("C523", "470u 50V", "TODO-470u-50V-10x10.5", CP10)],
           "note": "ILIM 6 A"}


def build_input(path: dict = PATH_6A) -> Sheet:
    s = Sheet("input", PROJECT, f"{PROJECT}/input", pwr_base=500, paper="A3",
              title="Input 9-30 V: protection, eFuse -> VSYS", company=COMPANY,
              comments=("TPS26630 + CSD19537Q3 reverse blocking (TPS2663 DS 8.3.5, fig. 9-2)",
                        f"UV 8.5 V / OV 33 V, {path['note']}, auto-retry"))
    b = B(s)
    b.ic("Connector_Generic:Conn_01x02", "J501", "VIN 9-30V", (g(10), g(20)),
         {"1": "_vin_raw", "2": "GND"}, fp=TB2,
         fields=mpn("1715721", "Phoenix Contact"), length=5.08, mirror="y")
    fv, fmpn, ffp = path["fuse"]
    b.two("Device:Fuse", "F501", fv, (g(18), g(14)), "_vin_raw", "VIN_SYS", ffp,
          axis="h", fields=mpn(fmpn, "TODO verify" if fmpn.startswith("TODO") else "Littelfuse"))
    # DS 9.2.2.6: SMC TVS, bidirectional (survives reverse polarity)
    b.two("Device:D_TVS", "D501", "SMCJ36CA", (g(26), g(24)), "VIN_SYS", "GND", D_SMC,
          fields=mpn("SMCJ36CA", "Littelfuse"))
    b.C("C510", "1u 50V", (g(32), g(24)), "VIN_SYS", "GND", fp=C1206)
    blocking_fets(b, "Q501", "Q502", (g(40), g(20)), "U501", "VIN_SYS", "VIN_PROT")
    # UV 8.5 V / OV 33 V: R1 806k, R2 97.6k, R3 34k -> 8.55 V / 33.1 V (calculations.md)
    efuse(b, "U501", (g(80), g(30)), in_sys="VIN_SYS", in_pin="VIN_PROT", out="VSYS",
          uv_top="VIN_SYS", r_uv=("806k 1%", "97.6k 1%", "34k 1%"), r_ilim=path["r_ilim"],
          c_dvdt="100n", mode_gnd=True, shdn="NC", imon="VIN_IMON", flt="VIN_FLT",
          pgth="_pgth", pgood="VIN_PG", base=500)
    # PGTH from VIN_PROT (never negative): 365k/56k -> 9.0 V rising, 8.4 V falling
    b.R("R520", "365k 1%", (g(118), g(14)), "VIN_PROT", "_pgth")
    b.R("R521", "56k 1%", (g(118), g(26)), "_pgth", "GND")
    # VIN_PG is pulled up from VIN itself, not from 3V3: with VIN absent the eFuse is
    # unpowered and PGOOD floats, and a 3V3 pull-up (3V3 then comes from the battery)
    # would read "VIN good", cut the battery path and oscillate. Zener clamps the
    # line to 3.3 V for the MCU pin and the Q603 gate.
    b.R("R522", "100k", (g(126), g(14)), "VIN_PROT", "VIN_PG")
    b.two("Device:D_Zener", "D502", "3V3", (g(126), g(26)), "VIN_PG", "GND",
          "Diode_SMD:D_SOD-123", fields=mpn("BZT52C3V3", "TODO verify"))
    # VIN sense for ADC: 100k/10k (x11), 33 V -> 3.0 V
    b.R("R523", "100k 1%", (g(134), g(14)), "VIN_PROT", "VIN_SNS")
    b.R("R524", "10k 1%", (g(134), g(26)), "VIN_SNS", "GND")
    b.C("C520", "100p", (g(140), g(26)), "VIN_SNS", "GND")
    # VSYS bulk: holds the bus during VIN->battery switchover (calculations.md)
    for (cref, cval, cmpn, cfp), x in zip(path["bulk"], (148, 164)):
        mfr = "TODO verify" if cmpn.startswith("TODO") else "Panasonic"
        b.two("Device:C_Polarized", cref, cval, (g(x), g(24)), "VSYS", "GND", cfp,
              fields=mpn(cmpn, mfr))
    b.C("C522", "4.7u 50V", (g(156), g(24)), "VSYS", "GND", fp=C1206)
    b.flag("_vin_raw", (g(8), g(8)))
    b.flag("VIN_SYS", (g(18), g(32)))
    b.flag("VIN_PROT", (g(50), g(40)))
    b.flag("GND", (g(8), g(36)))
    return s


def build_battery(path: dict = PATH_6A) -> Sheet:
    s = Sheet("battery", PROJECT, f"{PROJECT}/battery", pwr_base=600, paper="A3",
              title="Battery port: monitor, path to VSYS, charger port", company=COMPANY,
              comments=("Default pack: 4S LiFePO4 with own BMS (10-14.6 V); path cuts at 10.1 V",
                        "Battery path is OFF while VIN_PG is high (VIN priority)"))
    b = B(s)
    b.ic("Connector_Generic:Conn_01x02", "J601", "BATTERY 4S", (g(10), g(20)),
         {"1": "_bat_raw", "2": "GND"}, fp=TB2,
         fields=mpn("1715721", "Phoenix Contact"), length=5.08, mirror="y")
    fv, fmpn, ffp = path["fuse"]
    b.two("Device:Fuse", "F601", fv, (g(18), g(14)), "_bat_raw", "_bat_f", ffp,
          axis="h", fields=mpn(fmpn, "TODO verify" if fmpn.startswith("TODO") else "Littelfuse"))
    b.two("Device:D_TVS", "D601", "SMBJ20CA", (g(26), g(24)), "_bat_f", "GND", D_SMB,
          fields=mpn("SMBJ20CA-TR", "STMicroelectronics"))
    # Shunt: discharge flows _bat_f -> VBAT (positive), charge VBAT -> _bat_f (negative)
    b.two("Device:R", "R610", "5m 1% 2W", (g(36), g(14)), "_bat_f", "VBAT", R2512, axis="h",
          fields=mpn("PA2512FKM7W0R005E", "Yageo"))
    # INA228: A1=A0=GND -> 0x40 (DS table 7-2); ADCRANGE=1 (+-40.96 mV) -> 8.2 A FS
    b.ic("Sensor_Energy:INA228", "U602", "INA228", (g(44), g(36)),
         {"10": "_bat_f", "9": "VBAT", "8": "VBAT", "6": "+3V3", "7": "GND",
          "4": "I2C_SDA", "5": "I2C_SCL", "3": "BAT_ALERT", "2": "GND", "1": "GND"},
         fields=mpn("INA228AIDGSR", "Texas Instruments"))
    b.C("C610", "100n", (g(30), g(44)), "+3V3", "GND")
    b.flag("_bat_raw", (g(8), g(8)))
    b.flag("_bat_f", (g(18), g(32)))
    b.flag("VBAT", (g(58), g(8)))

    blocking_fets(b, "Q601", "Q602", (g(66), g(20)), "U601", "VBAT", "_bat_int")
    # UV 10.1 V (2.5 V/cell LFP) / OV 18.1 V: 453k / 27k / 34k (calculations.md)
    efuse(b, "U601", (g(104), g(30)), in_sys="VBAT", in_pin="_bat_int", out="VSYS",
          uv_top="VBAT", r_uv=("453k 1%", "27k 1%", "34k 1%"), r_ilim=path["r_ilim"],
          c_dvdt=None, mode_gnd=True, shdn="_bat_shdn", imon="BAT_IMON", flt="BAT_FLT",
          base=600)
    b.flag("_bat_int", (g(76), g(40)))
    # VIN priority: SHDN has an internal pull-up (DS 6.5, 2.7 V open circuit), so the
    # battery path defaults ON when nothing pulls it down -- cold start from battery
    # works with no 3V3. Q603 pulls it low while VIN is good; Q604 lets the MCU cut it.
    b.ic(QSIG, "Q603", "BSS138", (g(140), g(20)),
         {"3": "_bat_shdn", "1": "VIN_PG", "2": "GND"}, fields=mpn("BSS138LT1G", "onsemi"),
         length=2.54)
    b.R("R620", "100k", (g(132), g(28)), "VIN_PG", "GND")
    b.ic(QSIG, "Q604", "BSS138", (g(140), g(36)),
         {"3": "_bat_shdn", "1": "BAT_OFF", "2": "GND"}, fields=mpn("BSS138LT1G", "onsemi"),
         length=2.54)
    b.R("R621", "100k", (g(132), g(44)), "BAT_OFF", "GND")

    # Charger module port (rev A): external CC/CV charger fed from protected VIN.
    # 3 A NANO2 fuse (Littelfuse 451: 125 V, 10 kA @ 75 VDC): no 3 A / >= 33 V PTC was
    # found in a stock KiCad footprint; a blown fuse here only cuts the charger port.
    b.two("Device:Fuse", "F602", "3A", (g(150), g(52)), "VIN_PROT", "_chg_in", FUSE_NANO2,
          axis="h", fields=mpn("0451003.MRL", "Littelfuse"))
    b.ic("Connector_Generic:Conn_01x04", "J602", "CHARGER", (g(164), g(60)),
         {"1": "_chg_in", "2": "GND", "3": "VBAT", "4": "CHG_EN"}, fp=TB4,
         fields=mpn("1715747", "Phoenix Contact"), length=5.08)
    b.flag("_chg_in", (g(150), g(64)))
    return s


def build_channel() -> Sheet:
    s = Sheet("out_channel", PROJECT, f"{PROJECT}/out_channel", pwr_base=100, paper="A3",
              title="Raw VSYS output (x2): eFuse, current/voltage sense", company=COMPANY,
              comments=("TPS26630: ILIM 2 A (9.09k), latch on fault, MCU resets via SHDN",
                        "SHDN pulled low: channel OFF until the MCU enables it"))
    b = B(s)
    efuse(b, "U101", (g(40), g(30)), in_sys="VSYS", in_pin="VSYS", out="_vout",
          uv_top="VSYS", r_uv=("806k 1%", "97.6k 1%", "34k 1%"), r_ilim="9.09k 1%",
          c_dvdt="47n", mode_gnd=False, shdn="^SHDN", imon="^IMON", flt="^FLT", base=100)
    # SHDN source current is internally limited, leakage -10 uA at 0 V (DS 6.5):
    # 33k keeps it at 0.33 V < 0.8 V V(SHUTF) while the MCU pin is Hi-Z.
    b.R("R120", "33k", (g(12), g(44)), "^SHDN", "GND")
    # Output: inductive-load freewheel diode, sense divider, indicator
    b.two("Device:D_Schottky", "D101", "SS36", (g(84), g(26)), "_vout", "GND", D_SMC,
          flip=False, fields=mpn("SS36", "TODO verify"))
    b.R("R121", "100k 1%", (g(92), g(22)), "_vout", "^VSNS")
    b.R("R122", "10k 1%", (g(92), g(34)), "^VSNS", "GND")
    b.C("C120", "100p", (g(98), g(34)), "^VSNS", "GND")
    b.R("R123", "22k", (g(106), g(22)), "_vout", "_led", fp=R0805)
    b.two("Device:LED", "D102", "GREEN", (g(106), g(34)), "GND", "_led", LED0603,
          fields=mpn("KT-0603YG", "Hubei KENTO"))
    b.ic("Connector_Generic:Conn_01x02", "J101", "OUT", (g(124), g(28)),
         {"1": "_vout", "2": "GND"}, fp=TB2, fields=mpn("1715721", "Phoenix Contact"),
         length=5.08)
    return s


def build_reg_channel() -> Sheet:
    """LM5176 4-switch buck-boost, values from docs/calculations.md (LM5176 DS SNVSAI1D)."""
    s = Sheet("reg_channel", PROJECT, f"{PROJECT}/reg_channel", pwr_base=150, paper="A3",
              title="Regulated output (x2): LM5176 buck-boost 3.3-24 V, 2 A, INA228",
              company=COMPANY,
              comments=("VOUT = 19.76 V - 7.18 x (VSET - 0.8 V); VSET 0.2..3.1 V -> 24..3.3 V",
                        "EN pulled low: converter OFF until the MCU sets VSET and drives EN"))
    b = B(s)
    fet = lambda ref, at, d, sw, gate: b.ic(QBLK, ref, "CSD19537Q3", at,
                                            {"1": sw, "2": sw, "3": sw, "4": gate, "5": d},
                                            fields=mpn("CSD19537Q3", "Texas Instruments"),
                                            length=2.54)
    # ---- controller (pin functions: DS table 5-1, HTSSOP-28)
    b.ic("Regulator_Switching:LM5176PWP", "U101", "LM5176", (g(50), g(60)),
         {"1": "_enp", "2": "_vin", "3": "VSYS", "4": "_mode", "5": "_dith", "6": "_rt",
          "7": "_slope", "8": "_ss", "9": "_comp", "10": "GND", "11": "_fb",
          "12": "_vconv", "13": "_isn", "14": "_isp", "15": "_csg", "16": "_cs",
          "17": "^PG", "18": "_sw2", "19": "_hdrv2", "20": "_boot2", "21": "_ldrv2",
          "22": "GND", "23": "_vcc", "24": "_vconv", "25": "_ldrv1", "26": "_boot1",
          "27": "_hdrv1", "28": "_sw1", "29": "GND"},
         fields=mpn("LM5176PWPR", "Texas Instruments"))
    # VIN pin filter (DS fig. 8-1: 10 ohm + 0.1 uF); VISNS straight to the power input
    b.R("R114", "10", (g(14), g(30)), "VSYS", "_vin", axis="h")
    b.C("C115", "100n 50V", (g(22), g(38)), "_vin", "GND")
    # EN: MCU push-pull through 10k, 100k pull-down -> 0.2 V < 0.4 V shutdown while
    # the MCU pin is Hi-Z (reset), so the output can never start at the Hi-Z VSET level.
    b.R("R122", "10k", (g(14), g(46)), "^EN", "_enp", axis="h")
    b.R("R123", "100k", (g(22), g(54)), "_enp", "GND")
    # MODE 93.1k -> CCM + hiccup (DS 5-1); DITH 22n -> ~1.9 kHz spread spectrum (eq. 29)
    b.R("R115", "93.1k 1%", (g(10), g(66)), "_mode", "GND")
    b.C("C125", "22n", (g(16), g(66)), "_dith", "GND")
    b.R("R116", "27.4k 1%", (g(22), g(66)), "_rt", "GND")          # 300 kHz, eq. 5
    b.C("C126", "470p", (g(28), g(66)), "_slope", "GND")           # eq. 26
    b.C("C127", "47n", (g(10), g(80)), "_ss", "GND")               # 7.5 ms, eq. 3
    # Type II compensation, eq. 44-46 (start point, tune in the lab)
    b.R("R117", "11k", (g(16), g(76)), "_comp", "_cz")
    b.C("C128", "47n", (g(16), g(86)), "_cz", "GND")
    b.C("C129", "470p", (g(22), g(80)), "_comp", "GND")
    b.C("C113", "1u 16V", (g(28), g(80)), "_vcc", "GND")           # DS 10.1
    # VIN sits behind R114 and VCC is the internal regulator output: both are typed
    # power input in the symbol, so ERC needs a flag to see them driven.
    b.flag("_vin", (g(22), g(28)))
    b.flag("_vcc", (g(34), g(80)))
    # ---- feedback with DAC injection: R118 top, R119 bottom, R120+R121 from VSET,
    # C130 at the midpoint filters DAC noise and keeps the DAC buffer load resistive.
    b.R("R118", "237k 1%", (g(70), g(76)), "_vconv", "_fb")
    b.R("R119", "10k 1%", (g(70), g(88)), "_fb", "GND")
    b.R("R120", "16.5k 1%", (g(78), g(82)), "_fb", "_dacf", axis="h")
    b.C("C130", "100n", (g(86), g(90)), "_dacf", "GND")
    b.R("R121", "16.5k 1%", (g(94), g(82)), "_dacf", "^VSET", axis="h")
    # PGOOD open drain (DS 5-1)
    b.R("R124", "10k", (g(70), g(58)), "+3V3", "^PG")

    # ---- power stage: QH1/QL1 input half bridge, QH2/QL2 output half bridge
    fet("Q101", (g(76), g(16)), "VSYS", "_sw1", "_hdrv1")
    fet("Q102", (g(76), g(32)), "_sw1", "_csp", "_ldrv1")
    b.two("Device:L", "L101", "15u", (g(90), g(12)), "_sw1", "_sw2", L_BB, axis="h",
          fields=mpn("TODO-15uH-12A-12x12", "TODO verify"))
    fet("Q103", (g(106), g(32)), "_sw2", "_csp", "_ldrv2")
    fet("Q104", (g(106), g(16)), "_vconv", "_sw2", "_hdrv2")
    b.C("C111", "100n", (g(66), g(8)), "_boot1", "_sw1", axis="h")
    b.C("C112", "100n", (g(116), g(8)), "_boot2", "_sw2", axis="h")
    # Low-side sense: 12 mOhm -> boost peak limit 8.3..11.7 A, buck valley 5.5..7.8 A
    b.R("R110", "12m 1% 2W", (g(90), g(44)), "_csp", "GND", fp=R2512,
        fields=mpn("TODO-12mR-2512", "TODO verify"))
    b.R("R112", "100", (g(82), g(52)), "_csp", "_cs", axis="h")  # DS 8.2.2.7 filter
    b.R("R113", "100", (g(98), g(52)), "GND", "_csg", axis="h")
    b.C("C110", "47p", (g(90), g(60)), "_cs", "_csg", axis="h")
    # input ceramics (buck RMS ripple 1 A at D = 0.5, eq. 22)
    for i, x in enumerate((56, 62, 68)):
        b.C(f"C11{6+i}", "4.7u 50V", (g(x), g(28)), "VSYS", "GND", fp=C1210)
    b.C("C119", "100n 50V", (g(56), g(42)), "VSYS", "GND")
    # output: boost RMS ripple 2.4 A at 10 V -> 24 V (eq. 19)
    for i, x in enumerate((118, 124, 130)):
        b.C(f"C12{i}", "10u 50V", (g(x), g(28)), "_vconv", "GND", fp=C1210)
    b.two("Device:C_Polarized", "C124", "100u 35V", (g(118), g(44)), "_vconv", "GND", CP8,
          fields=mpn("TODO-100u-35V-polymer-8x10", "TODO verify"))
    b.C("C114", "100n 50V", (g(124), g(44)), "_vconv", "GND")     # BIAS bypass, DS 10.1

    # ---- output shunt: LM5176 CC loop (50 mV / 20 mOhm = 2.5 A) + INA228
    b.R("R111", "20m 1% 1W", (g(126), g(60)), "_vconv", "_vsh", fp=R2512, axis="h",
        fields=mpn("TODO-20mR-2512", "TODO verify"))
    b.R("R125", "100", (g(118), g(68)), "_vconv", "_isp")         # DS fig. 8-1 filter
    b.R("R126", "100", (g(134), g(68)), "_vsh", "_isn")
    b.C("C131", "1u", (g(126), g(76)), "_isp", "_isn", axis="h")
    # INA228: A1 = GND, A0 from the sheet pin (OUT1 SDA -> 0x42, OUT2 SCL -> 0x43, DS 7-2)
    b.ic("Sensor_Energy:INA228", "U102", "INA228", (g(146), g(90)),
         {"10": "_vconv", "9": "_vsh", "8": "_vsh", "6": "+3V3", "7": "GND",
          "4": "I2C_SDA", "5": "I2C_SCL", "3": "REG_ALERT", "1": "GND", "2": "^ADDR"},
         fields=mpn("INA228AIDGSR", "Texas Instruments"))
    b.C("C132", "100n", (g(134), g(96)), "+3V3", "GND")
    # post filter: ferrite + ceramics take the switching residue off the connector
    b.two("Device:FerriteBead", "FB101", "120R@100MHz 3A", (g(142), g(60)), "_vsh", "_vout",
          FB1206, axis="h", fields=mpn("TODO-FB-1206-3A", "TODO verify"))
    b.C("C133", "10u 50V", (g(150), g(68)), "_vout", "GND", fp=C1210)
    b.C("C134", "100n 50V", (g(156), g(68)), "_vout", "GND")
    b.R("R127", "100k 1%", (g(144), g(30)), "_vout", "^VSNS")
    b.R("R128", "10k 1%", (g(144), g(42)), "^VSNS", "GND")
    b.C("C135", "100p", (g(150), g(42)), "^VSNS", "GND")
    b.R("R129", "22k", (g(156), g(30)), "_vout", "_led", fp=R0805)
    b.two("Device:LED", "D101", "GREEN", (g(156), g(42)), "GND", "_led", LED0603,
          fields=mpn("KT-0603YG", "Hubei KENTO"))
    b.ic("Connector_Generic:Conn_01x02", "J101", "OUT", (g(160), g(80)),
         {"1": "_vout", "2": "GND"}, fp=TB2, fields=mpn("1715721", "Phoenix Contact"),
         length=5.08)
    return s


MCU_PINS = {
    "6": "+3V3", "5": "+3V3", "4": "+3V3", "7": "GND",
    "10": "_nrst", "8": "_osc_in", "9": "_osc_out",
    "11": "CH3_IMON", "12": "CH4_IMON", "13": "CH3_VSNS", "14": "CH4_VSNS",
    "15": "CH1_VSET", "16": "CH2_VSET", "17": "CH1_VSNS", "18": "CH2_VSNS",
    "19": "VIN_IMON", "20": "BAT_IMON", "21": "VIN_SNS", "22": "VSYS_SNS",
    "23": "REG_ALERT",
    "24": "CH1_EN", "25": "CH2_EN", "26": "CH3_SHDN", "27": "CH4_SHDN",
    "30": "CH1_PG", "31": "CH2_PG", "38": "CH3_FLT", "39": "CH4_FLT",
    "40": "VIN_FLT", "41": "BAT_FLT", "42": "VIN_PG", "43": "BAT_ALERT",
    "44": "BAT_OFF", "28": "CHG_EN", "1": "_led_run", "37": "_led_flt",
    "45": "I2C_SCL", "46": "I2C_SDA", "47": "_can_rx", "48": "_can_tx",
    "33": "_can_s", "34": "_can_flt",
    "35": "_swdio", "36": "_swclk",
    "2": "NC", "3": "NC", "29": "NC", "32": "NC",
}


def build_mcu(pins: dict | None = None, reg_alert: bool = True) -> Sheet:
    """Logic sheet. power-dist-lv reuses it with its own pin map (pins=) and
    without the INA228 REG_ALERT line (reg_alert=False)."""
    s = Sheet("mcu", PROJECT, f"{PROJECT}/mcu", pwr_base=700, paper="A3",
              title="Logic: 3V3 buck, STM32G0B1, CAN FD", company=COMPANY,
              comments=("LMR36510ADDA values from DS table 8-1 (3.3 V, 400 kHz)",
                        "STM32 pin map: docs/pinmap.md (AF from the KiCad symbol alternates)"))
    b = B(s)
    # ---- 3V3 buck: VIN, EN tied to VIN (DS pin table), PG unused
    b.ic("Regulator_Switching:LMR36510ADDA", "U701", "LMR36510", (g(20), g(20)),
         {"2": "VSYS", "3": "VSYS", "1": "GND", "9": "GND", "4": "NC", "5": "_fb",
          "6": "_vcc", "7": "_boot", "8": "_sw"},
         fields=mpn("LMR36510ADDAR", "Texas Instruments"))
    b.C("C701", "2.2u 50V", (g(6), g(36)), "VSYS", "GND", fp=C1206)
    b.C("C702", "220n 50V", (g(12), g(36)), "VSYS", "GND", fp=C0805)
    b.C("C703", "1u", (g(20), g(36)), "_vcc", "GND")
    b.C("C704", "100n", (g(36), g(8)), "_boot", "_sw", axis="h")
    b.two("Device:L", "L701", "22u", (g(44), g(14)), "_sw", "+3V3", L_BUCK, axis="h",
          fields=mpn("SRN6045TA-220M", "Bourns"))
    b.R("R701", "100k 1%", (g(40), g(28)), "+3V3", "_fb")
    b.R("R702", "43.2k 1%", (g(40), g(38)), "_fb", "GND")
    for i, x in enumerate((48, 54, 60)):
        b.C(f"C70{5+i}", "22u 10V", (g(x), g(30)), "+3V3", "GND", fp=C1206)
    b.flag("+3V3", (g(66), g(22)))

    # ---- MCU (pin numbers: STM32G0B1C LQFP48 symbol)
    pins = pins or MCU_PINS
    b.ic("MCU_ST_STM32G0:STM32G0B1C_B-C-E_Tx", "U702", "STM32G0B1CBT6", (g(100), g(60)),
         pins, fields=mpn("STM32G0B1CBT6", "STMicroelectronics"))
    for i, (x, v, fp) in enumerate(((72, "100n", C0603), (78, "100n", C0603),
                                    (84, "4.7u", C0805), (90, "1u", C0603))):
        b.C(f"C71{i}", v, (g(x), g(108)), "+3V3", "GND", fp=fp)
    b.C("C714", "100n", (g(60), g(70)), "_nrst", "GND")
    # VSYS sense 100k/10k
    b.R("R710", "100k 1%", (g(60), g(84)), "VSYS", "VSYS_SNS")
    b.R("R711", "10k 1%", (g(60), g(96)), "VSYS_SNS", "GND")
    b.C("C715", "100p", (g(66), g(96)), "VSYS_SNS", "GND")
    # I2C pull-ups, alert pull-up
    b.R("R712", "4.7k", (g(130), g(46)), "+3V3", "I2C_SCL")
    b.R("R713", "4.7k", (g(136), g(46)), "+3V3", "I2C_SDA")
    b.R("R714", "10k", (g(142), g(46)), "+3V3", "BAT_ALERT")
    if reg_alert:
        b.R("R718", "10k", (g(148), g(46)), "+3V3", "REG_ALERT")
    # HSE 8 MHz: FDCAN needs a crystal clock, HSI16 (+-1 %) is outside CAN tolerance.
    # Load caps C = 2 x (CL - 3 pF stray) for a CL = 8 pF crystal.
    b.ic("Device:Crystal_GND24", "Y701", "8MHz", (g(70), g(46)),
         {"1": "_osc_in", "3": "_osc_out", "2": "GND", "4": "GND"}, fp=XTAL,
         fields=mpn("ECS-80-8-33Q-ADS", "ECS Inc"), length=2.54)
    b.C("C716", "10p", (g(62), g(56)), "_osc_in", "GND")
    b.C("C717", "10p", (g(78), g(56)), "_osc_out", "GND")
    # LEDs (active high)
    b.R("R715", "1k", (g(130), g(62)), "_led_run", "_led_run_a")
    b.two("Device:LED", "D701", "GREEN", (g(130), g(72)), "GND", "_led_run_a", LED0603,
          fields=mpn("KT-0603YG", "Hubei KENTO"))
    b.R("R716", "1k", (g(138), g(62)), "_led_flt", "_led_flt_a")
    b.two("Device:LED", "D702", "RED", (g(138), g(72)), "GND", "_led_flt_a", LED0603,
          fields=mpn("KT-0603R", "Hubei KENTO"))
    # CHG_EN default off; BAT_OFF pulled down on the battery sheet
    b.R("R717", "100k", (g(146), g(62)), "CHG_EN", "GND")
    # SWD header: 3V3, SWDIO, SWCLK, NRST, GND
    b.ic("Connector_Generic:Conn_01x05", "J702", "SWD", (g(150), g(88)),
         {"1": "+3V3", "2": "_swdio", "3": "_swclk", "4": "_nrst", "5": "GND"}, fp=HDR5,
         fields=mpn("61300511121", "Wurth Elektronik"), length=5.08)

    # ---- CAN FD: TCAN337G (3.3 V supply, 5 Mbps, FAULT + silent pins; DS table 4-1)
    b.ic("Interface_CAN_LIN:TCAN337G", "U703", "TCAN337G", (g(110), g(20)),
         {"1": "_can_tx", "2": "GND", "3": "+3V3", "4": "_can_rx", "5": "_can_flt",
          "6": "_canl", "7": "_canh", "8": "_can_s"}, fp=SOIC8,
         fields=mpn("TCAN337GDR", "Texas Instruments"))
    b.C("C720", "100n", (g(96), g(32)), "+3V3", "GND")
    b.R("R720", "10k", (g(92), g(12)), "+3V3", "_can_flt")     # FAULT is open drain
    # S has an internal pull-down (normal mode); TXD an internal pull-up (recessive)
    b.ic("Power_Protection:NUP2105L", "D703", "NUP2105L", (g(128), g(32)),
         {"1": "_canh", "2": "_canl", "3": "GND"}, fields=mpn("NUP2105LT1G", "onsemi"),
         length=2.54)
    # Split termination 2 x 60.4 + 4.7 nF, both halves open by default (two jumpers:
    # one jumper would leave 60 ohm + 4.7 nF hanging on CANL).
    b.two("Jumper:SolderJumper_2_Open", "JP701", "TERM", (g(136), g(10)), "_canh", "_th",
          SJ)
    b.R("R722", "60.4 1%", (g(136), g(18)), "_th", "_tmid", fp=R0805)
    b.R("R723", "60.4 1%", (g(136), g(26)), "_tmid", "_tl", fp=R0805)
    b.two("Jumper:SolderJumper_2_Open", "JP702", "TERM", (g(136), g(34)), "_tl", "_canl",
          SJ)
    b.C("C721", "4.7n", (g(142), g(26)), "_tmid", "GND")
    b.ic("Connector_Generic:Conn_01x03", "J701", "CAN", (g(152), g(20)),
         {"1": "_canh", "2": "_canl", "3": "GND"}, fp=TB3,
         fields=mpn("1715734", "Phoenix Contact"), length=5.08)
    return s


# ------------------------------------------------------------------ root
def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=900, paper="A3",
              title="${BOARD} rev ${REV}: 4-channel power distribution with battery backup",
              company=COMPANY,
              comments=("VIN 9-30 V + 4S LiFePO4 -> VSYS -> 2 x buck-boost 3.3-24 V + 2 x eFuse",
                        "Monitoring/control over CAN FD"))
    for i, (nm, fn, page) in enumerate((("INPUT", "input.kicad_sch", "2"),
                                        ("BATTERY", "battery.kicad_sch", "3"),
                                        ("MCU", "mcu.kicad_sch", "4"))):
        s.subsheet(nm, fn, at=(30 + i * 50, 30), size=(38.1, 25.4), page=page, pins=[])

    def hook(sh, ch, name, d, shape, net=None):
        px, py = sh.pin_pos(name)
        q = (round(px + d * 7.62, 4), py)
        s.wire((px, py), q)
        s.glabel(q, net or f"CH{ch}_{name}", shape, 0 if d > 0 else 180)

    for ch in (1, 2):
        sh = s.subsheet(f"OUT{ch}", "reg_channel.kicad_sch", at=(40 + (ch - 1) * 70, 100),
                        size=(38.1, 25.4), page=str(4 + ch),
                        pins=[SheetPin("EN", "input", side="l", slot=1),
                              SheetPin("PG", "output", side="l", slot=3),
                              SheetPin("VSET", "input", side="l", slot=5),
                              SheetPin("ADDR", "input", side="l", slot=7),
                              SheetPin("VSNS", "output", side="r", slot=1)])
        hook(sh, ch, "EN", -1, "input")
        hook(sh, ch, "PG", -1, "output")
        hook(sh, ch, "VSET", -1, "input")
        # INA228 address: OUT1 A0 = SDA (0x42), OUT2 A0 = SCL (0x43)
        hook(sh, ch, "ADDR", -1, "bidirectional", net="I2C_SDA" if ch == 1 else "I2C_SCL")
        hook(sh, ch, "VSNS", 1, "output")
    for ch in (3, 4):
        sh = s.subsheet(f"OUT{ch}", "out_channel.kicad_sch", at=(40 + (ch - 1) * 70, 100),
                        size=(38.1, 25.4), page=str(4 + ch),
                        pins=[SheetPin("SHDN", "input", side="l", slot=1),
                              SheetPin("FLT", "output", side="l", slot=3),
                              SheetPin("IMON", "output", side="r", slot=1),
                              SheetPin("VSNS", "output", side="r", slot=3)])
        for name, d in (("SHDN", -1), ("FLT", -1), ("IMON", 1), ("VSNS", 1)):
            hook(sh, ch, name, d, "input" if name == "SHDN" else "output")
    s.text((30, 150), "Repeated sheets: reg_channel OUT1/OUT2 -> refs x1xx/x2xx, "
                      "out_channel OUT3/OUT4 -> refs x3xx/x4xx.")
    return s


def inst_ref(ref: str, n: int) -> str:
    """R101 -> R<n>01, FB101 -> FB<n>01: the hundreds digit is the instance."""
    m = re.fullmatch(r"([A-Z]+)\d(\d\d)", ref)
    assert m, ref
    return f"{m.group(1)}{n}{m.group(2)}"


def main() -> int:
    root = build_root()
    kids = {"input": build_input(), "battery": build_battery(), "mcu": build_mcu()}
    ch = build_channel()
    reg = build_reg_channel()
    problems = [p for sh in (root, ch, reg, *kids.values()) for p in sh.validate()]
    if problems:
        print("GEOMETRY PROBLEMS:\n  " + "\n  ".join(problems[:40]))
        return 1

    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    for name, sh in kids.items():
        path = f"/{root.uuid}/{su[name.upper()]}"
        sh.write(HERE / f"{name}.kicad_sch",
                 instances={c.ref: [(path, c.ref)] for c in sh.comps})
    for sh, chans in ((reg, (1, 2)), (ch, (3, 4))):
        inst = {}
        for c in sh.comps:
            inst[c.ref] = [(f"/{root.uuid}/{su[f'OUT{n}']}",
                            f"{c.ref}_{n}" if c.ref.startswith("#") else inst_ref(c.ref, n))
                           for n in chans]
        sh.write(HERE / f"{sh.name}.kicad_sch", instances=inst)

    pro = HERE / f"{PROJECT}.kicad_pro"
    d = json.loads(pro.read_text())
    d["sheets"] = [[root.uuid, "Root"]] + [[su[n], n] for n in
                                           ("INPUT", "BATTERY", "MCU", "OUT1", "OUT2", "OUT3", "OUT4")]
    # VSYS is fed by two eFuse OUT pins (VIN path and battery path) on purpose:
    # power-output <-> power-output is a warning here, waived in docs/erc-waivers.md.
    d["erc"]["pin_map"][8][8] = 1
    pro.write_text(json.dumps(d, indent=2) + "\n")
    print(f"wrote {PROJECT}: root + {len(kids)} sheets + reg_channel x2 + out_channel x2, "
          f"{sum(len(k.comps) for k in kids.values()) + 2 * len(ch.comps) + 2 * len(reg.comps)}"
          " symbols")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
