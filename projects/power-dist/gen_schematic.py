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
  out_channel x4  TPS26630 eFuse per output, IMON / VOUT sense to MCU ADC
  mcu             LMR36510 3V3 buck, STM32G0B1, RS-485 (Modbus RTU), SWD, LEDs
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "kisch"))
from kisch import Sheet, SheetPin, SymbolLib  # noqa: E402

PROJECT = HERE.name
COMPANY = "hw-lab"

# ------------------------------------------------------------------ footprints
R0603 = "Resistor_SMD:R_0603_1608Metric"
R0805 = "Resistor_SMD:R_0805_2012Metric"
R2512 = "Resistor_SMD:R_2512_6332Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"
C1206 = "Capacitor_SMD:C_1206_3216Metric"
CP10 = "Capacitor_SMD:CP_Elec_10x10.5"
LED0603 = "LED_SMD:LED_0603_1608Metric"
D_SMA = "Diode_SMD:D_SMA"
D_SMB = "Diode_SMD:D_SMB"
D_SMC = "Diode_SMD:D_SMC"
SOT23 = "Package_TO_SOT_SMD:SOT-23"
FUSE2920 = "Fuse:Fuse_2920_7451Metric"
FUSE1812 = "Fuse:Fuse_1812_4532Metric"
TB2 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal"
TB3 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-3-5.08_1x03_P5.08mm_Horizontal"
TB4 = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-4-5.08_1x04_P5.08mm_Horizontal"
HDR5 = "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical"
SJ = "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm"
L_BUCK = "Inductor_SMD:L_Bourns_SRN6045TA"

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
         {"3": bg, "1": drv, "2": supply}, fields=mpn("BSS138", "onsemi"), length=2.54)


# ------------------------------------------------------------------ sheets
def build_input() -> Sheet:
    s = Sheet("input", PROJECT, f"{PROJECT}/input", pwr_base=500, paper="A3",
              title="Input 9-30 V: protection, eFuse -> VSYS", company=COMPANY,
              comments=("TPS26630 + CSD19537Q3 reverse blocking (TPS2663 DS 8.3.5, fig. 9-2)",
                        "UV 8.5 V / OV 33 V, ILIM 6 A, auto-retry"))
    b = B(s)
    b.ic("Connector_Generic:Conn_01x02", "J501", "VIN 9-30V", (g(10), g(20)),
         {"1": "_vin_raw", "2": "GND"}, fp=TB2,
         fields=mpn("1715721", "Phoenix Contact"), length=5.08, mirror="y")
    b.two("Device:Fuse", "F501", "10A", (g(18), g(14)), "_vin_raw", "VIN_SYS", FUSE2920,
          axis="h", fields=mpn("TODO-10A-2920", "TODO verify"))
    # DS 9.2.2.6: SMC TVS, bidirectional (survives reverse polarity)
    b.two("Device:D_TVS", "D501", "SMCJ36CA", (g(26), g(24)), "VIN_SYS", "GND", D_SMC,
          fields=mpn("SMCJ36CA", "Littelfuse"))
    b.C("C510", "1u 50V", (g(32), g(24)), "VIN_SYS", "GND", fp=C1206)
    blocking_fets(b, "Q501", "Q502", (g(40), g(20)), "U501", "VIN_SYS", "VIN_PROT")
    # UV 8.5 V / OV 33 V: R1 806k, R2 97.6k, R3 34k -> 8.55 V / 33.1 V (calculations.md)
    efuse(b, "U501", (g(80), g(30)), in_sys="VIN_SYS", in_pin="VIN_PROT", out="VSYS",
          uv_top="VIN_SYS", r_uv=("806k 1%", "97.6k 1%", "34k 1%"), r_ilim="3k 1%",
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
    b.two("Device:C_Polarized", "C521", "470u 50V", (g(148), g(24)), "VSYS", "GND", CP10,
          fields=mpn("TODO-470u-50V-10x10.5", "TODO verify"))
    b.two("Device:C_Polarized", "C523", "470u 50V", (g(164), g(24)), "VSYS", "GND", CP10,
          fields=mpn("TODO-470u-50V-10x10.5", "TODO verify"))
    b.C("C522", "4.7u 50V", (g(156), g(24)), "VSYS", "GND", fp=C1206)
    b.flag("_vin_raw", (g(8), g(8)))
    b.flag("VIN_SYS", (g(18), g(32)))
    b.flag("VIN_PROT", (g(50), g(40)))
    b.flag("GND", (g(8), g(36)))
    return s


def build_battery() -> Sheet:
    s = Sheet("battery", PROJECT, f"{PROJECT}/battery", pwr_base=600, paper="A3",
              title="Battery port: monitor, path to VSYS, charger port", company=COMPANY,
              comments=("Default pack: 4S LiFePO4 with own BMS (10-14.6 V); path cuts at 10.1 V",
                        "Battery path is OFF while VIN_PG is high (VIN priority)"))
    b = B(s)
    b.ic("Connector_Generic:Conn_01x02", "J601", "BATTERY 4S", (g(10), g(20)),
         {"1": "_bat_raw", "2": "GND"}, fp=TB2,
         fields=mpn("1715721", "Phoenix Contact"), length=5.08, mirror="y")
    b.two("Device:Fuse", "F601", "10A", (g(18), g(14)), "_bat_raw", "_bat_f", FUSE2920,
          axis="h", fields=mpn("TODO-10A-2920", "TODO verify"))
    b.two("Device:D_TVS", "D601", "SMBJ20CA", (g(26), g(24)), "_bat_f", "GND", D_SMB,
          fields=mpn("SMBJ20CA", "Littelfuse"))
    # Shunt: discharge flows _bat_f -> VBAT (positive), charge VBAT -> _bat_f (negative)
    b.two("Device:R", "R610", "5m 1% 2W", (g(36), g(14)), "_bat_f", "VBAT", R2512, axis="h",
          fields=mpn("TODO-5mR-2512", "TODO verify"))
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
          uv_top="VBAT", r_uv=("453k 1%", "27k 1%", "34k 1%"), r_ilim="3k 1%",
          c_dvdt=None, mode_gnd=True, shdn="_bat_shdn", imon="BAT_IMON", flt="BAT_FLT",
          base=600)
    b.flag("_bat_int", (g(76), g(40)))
    # VIN priority: SHDN has an internal pull-up (DS 6.5, 2.7 V open circuit), so the
    # battery path defaults ON when nothing pulls it down -- cold start from battery
    # works with no 3V3. Q603 pulls it low while VIN is good; Q604 lets the MCU cut it.
    b.ic(QSIG, "Q603", "BSS138", (g(140), g(20)),
         {"3": "_bat_shdn", "1": "VIN_PG", "2": "GND"}, fields=mpn("BSS138", "onsemi"),
         length=2.54)
    b.R("R620", "100k", (g(132), g(28)), "VIN_PG", "GND")
    b.ic(QSIG, "Q604", "BSS138", (g(140), g(36)),
         {"3": "_bat_shdn", "1": "BAT_OFF", "2": "GND"}, fields=mpn("BSS138", "onsemi"),
         length=2.54)
    b.R("R621", "100k", (g(132), g(44)), "BAT_OFF", "GND")

    # Charger module port (rev A): external CC/CV charger fed from protected VIN.
    b.two("Device:Polyfuse", "F602", "3A", (g(150), g(52)), "VIN_PROT", "_chg_in", FUSE1812,
          axis="h", fields=mpn("TODO-PTC-3A-33V-1812", "TODO verify"))
    b.ic("Connector_Generic:Conn_01x04", "J602", "CHARGER", (g(164), g(60)),
         {"1": "_chg_in", "2": "GND", "3": "VBAT", "4": "CHG_EN"}, fp=TB4,
         fields=mpn("1715747", "Phoenix Contact"), length=5.08)
    b.flag("_chg_in", (g(150), g(64)))
    return s


def build_channel() -> Sheet:
    s = Sheet("out_channel", PROJECT, f"{PROJECT}/out_channel", pwr_base=100, paper="A3",
              title="Output channel (x4): eFuse, current/voltage sense", company=COMPANY,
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
          fields=mpn("KT-0603G", "Hubei KENTO"))
    b.ic("Connector_Generic:Conn_01x02", "J101", "OUT", (g(124), g(28)),
         {"1": "_vout", "2": "GND"}, fp=TB2, fields=mpn("1715721", "Phoenix Contact"),
         length=5.08)
    return s


def build_mcu() -> Sheet:
    s = Sheet("mcu", PROJECT, f"{PROJECT}/mcu", pwr_base=700, paper="A3",
              title="Logic: 3V3 buck, STM32G0B1, RS-485 Modbus RTU", company=COMPANY,
              comments=("LMR36510ADDA values from DS table 8-1 (3.3 V, 400 kHz)",
                        "STM32 pin map: docs/pinmap.md (ADC/AF to verify in CubeMX)"))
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
    pins = {
        "6": "+3V3", "5": "+3V3", "4": "+3V3", "7": "GND",
        "10": "_nrst",
        "11": "CH1_IMON", "12": "CH2_IMON", "13": "CH3_IMON", "14": "CH4_IMON",
        "15": "CH1_VSNS", "16": "CH2_VSNS", "17": "CH3_VSNS", "18": "CH4_VSNS",
        "19": "VIN_IMON", "20": "BAT_IMON", "21": "VIN_SNS", "22": "VSYS_SNS",
        "24": "CH1_SHDN", "25": "CH2_SHDN", "26": "CH3_SHDN", "27": "CH4_SHDN",
        "30": "CH1_FLT", "31": "CH2_FLT", "38": "CH3_FLT", "39": "CH4_FLT",
        "40": "VIN_FLT", "41": "BAT_FLT", "42": "VIN_PG", "43": "BAT_ALERT",
        "44": "BAT_OFF", "28": "CHG_EN", "1": "_led_run", "37": "_led_flt",
        "45": "_rs_tx", "46": "_rs_rx", "34": "_rs_de",
        "47": "I2C_SCL", "48": "I2C_SDA",
        "35": "_swdio", "36": "_swclk",
        "2": "NC", "3": "NC", "8": "NC", "9": "NC", "23": "NC", "29": "NC",
        "32": "NC", "33": "NC",
    }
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
    b.R("R712", "4.7k", (g(140), g(84)), "+3V3", "I2C_SCL")
    b.R("R713", "4.7k", (g(146), g(84)), "+3V3", "I2C_SDA")
    b.R("R714", "10k", (g(152), g(84)), "+3V3", "BAT_ALERT")
    # LEDs (active high)
    b.R("R715", "1k", (g(140), g(100)), "_led_run", "_led_run_a")
    b.two("Device:LED", "D701", "GREEN", (g(140), g(112)), "GND", "_led_run_a", LED0603,
          fields=mpn("KT-0603G", "Hubei KENTO"))
    b.R("R716", "1k", (g(148), g(100)), "_led_flt", "_led_flt_a")
    b.two("Device:LED", "D702", "RED", (g(148), g(112)), "GND", "_led_flt_a", LED0603,
          fields=mpn("KT-0603R", "Hubei KENTO"))
    # CHG_EN default off; BAT_OFF pulled down on the battery sheet
    b.R("R717", "100k", (g(156), g(100)), "CHG_EN", "GND")
    # SWD header: 3V3, SWDIO, SWCLK, NRST, GND
    b.ic("Connector_Generic:Conn_01x05", "J702", "SWD", (g(176), g(30)),
         {"1": "+3V3", "2": "_swdio", "3": "_swclk", "4": "_nrst", "5": "GND"}, fp=HDR5,
         fields=mpn("TODO-HDR-1x05-2.54", "TODO verify"), length=5.08)

    # ---- RS-485 (THVD1450: 3.3 V supply, DE and /RE tied)
    b.ic("Interface_UART:THVD1450D", "U703", "THVD1450", (g(176), g(60)),
         {"8": "+3V3", "5": "GND", "1": "_rs_rx", "2": "_rs_de", "3": "_rs_de",
          "4": "_rs_tx", "6": "_rs_a", "7": "_rs_b"},
         fp="Package_SO:SOIC-8_3.9x4.9mm_P1.27mm",
         fields=mpn("THVD1450DR", "Texas Instruments"))
    b.C("C720", "100n", (g(164), g(76)), "+3V3", "GND")
    b.R("R720", "10k", (g(156), g(52)), "+3V3", "_rs_rx")
    b.R("R721", "10k", (g(156), g(68)), "_rs_de", "GND")
    b.ic("Diode:SM712_SOT23", "D703", "SM712", (g(196), g(76)),
         {"1": "_rs_a", "2": "_rs_b", "3": "GND"}, fields=mpn("SM712.TCT", "Semtech"),
         length=2.54)
    b.R("R722", "120", (g(204), g(56)), "_rs_a", "_rs_term", fp=R0805)
    b.two("Jumper:SolderJumper_2_Open", "JP701", "TERM", (g(204), g(68)), "_rs_term",
          "_rs_b", SJ)
    b.ic("Connector_Generic:Conn_01x03", "J701", "RS-485", (g(220), g(60)),
         {"1": "_rs_a", "2": "_rs_b", "3": "GND"}, fp=TB3,
         fields=mpn("1715734", "Phoenix Contact"), length=5.08)
    return s


# ------------------------------------------------------------------ root
def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=900, paper="A3",
              title="${BOARD} rev ${REV}: 4-channel power distribution with battery backup",
              company=COMPANY,
              comments=("VIN 9-30 V + 4S battery -> VSYS -> 4 x eFuse outputs",
                        "Monitoring/control over RS-485 Modbus RTU"))
    for i, (nm, fn, page) in enumerate((("INPUT", "input.kicad_sch", "2"),
                                        ("BATTERY", "battery.kicad_sch", "3"),
                                        ("MCU", "mcu.kicad_sch", "4"))):
        s.subsheet(nm, fn, at=(30 + i * 50, 30), size=(38.1, 25.4), page=page, pins=[])
    for ch in range(1, 5):
        sh = s.subsheet(f"OUT{ch}", "out_channel.kicad_sch", at=(40 + (ch - 1) * 70, 100),
                        size=(38.1, 25.4), page=str(4 + ch),
                        pins=[SheetPin("SHDN", "input", side="l", slot=1),
                              SheetPin("FLT", "output", side="l", slot=3),
                              SheetPin("IMON", "output", side="r", slot=1),
                              SheetPin("VSNS", "output", side="r", slot=3)])
        for name, d in (("SHDN", -1), ("FLT", -1), ("IMON", 1), ("VSNS", 1)):
            px, py = sh.pin_pos(name)
            q = (round(px + d * 7.62, 4), py)
            s.wire((px, py), q)
            shape = "input" if name == "SHDN" else "output"
            s.glabel(q, f"CH{ch}_{name}", shape, 0 if d > 0 else 180)
    s.text((30, 150), "Repeated sheet out_channel: refs R1xx..R4xx = OUT1..OUT4.")
    return s


def main() -> int:
    root = build_root()
    kids = {"input": build_input(), "battery": build_battery(), "mcu": build_mcu()}
    ch = build_channel()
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
    inst = {}
    for c in ch.comps:
        entries = []
        for n in range(1, 5):
            path = f"/{root.uuid}/{su[f'OUT{n}']}"
            ref = c.ref[0] + str(n) + c.ref[2:] if not c.ref.startswith("#") else f"{c.ref}_{n}"
            entries.append((path, ref))
        inst[c.ref] = entries
    ch.write(HERE / "out_channel.kicad_sch", instances=inst)

    pro = HERE / f"{PROJECT}.kicad_pro"
    d = json.loads(pro.read_text())
    d["sheets"] = [[root.uuid, "Root"]] + [[su[n], n] for n in
                                           ("INPUT", "BATTERY", "MCU", "OUT1", "OUT2", "OUT3", "OUT4")]
    # VSYS is fed by two eFuse OUT pins (VIN path and battery path) on purpose:
    # power-output <-> power-output is a warning here, waived in docs/erc-waivers.md.
    d["erc"]["pin_map"][8][8] = 1
    pro.write_text(json.dumps(d, indent=2) + "\n")
    print(f"wrote {PROJECT}: root + {len(kids)} sheets + out_channel x4, "
          f"{sum(len(k.comps) for k in kids.values()) + 4 * len(ch.comps)} symbols")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
