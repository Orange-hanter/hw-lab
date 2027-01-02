#!/usr/bin/env python3
"""Self-check of the schematic netlist: E-stop chain, off state of the switches, Pico pin map.

    python3 check_netlist.py            # needs kicad-cli, run after gen_schematic.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "tools"), str(HERE.parents[1] / "tools" / "kisch")]
from hw import run_cli  # noqa: E402
from kisch import find, find_all, parse_sexp  # noqa: E402

out = HERE / "build" / "check.net"
out.parent.mkdir(exist_ok=True)
run_cli("sch", "export", "netlist", "-o", str(out), str(HERE / f"{HERE.name}.kicad_sch"), check=True)
tree = parse_sexp(out.read_text())[0]
nets = {str(find(n, "name")[1]).lstrip("/"): {f"{find(x, 'ref')[1]}.{find(x, 'pin')[1]}"
                                             for x in find_all(n, "node")}
        for n in find_all(find(tree, "nets"), "net")}


def net_of(pin):
    return next(n for n, pins in nets.items() if pin in pins)


# E-stop: contact A is the only feed of the relay coil, contact B the only path to the bridge enable
assert net_of("J5.1") == "+24V_F"
assert nets["ESTOP_24V"] == {"J5.2", "J6.1", "D4.1", "R6.1", "TP5.1"}, nets["ESTOP_24V"]
assert nets["EN_BUF"] == {"U3.8", "J5.3"}, nets["EN_BUF"]
assert nets["BR_EN"] == {"J5.4", "J3.3", "J3.4", "R5.1", "TP4.1"}, nets["BR_EN"]
assert net_of("R5.2") == "GND"
# reset state of the Pico = everything off: pull-downs on the buffer inputs and on the gates
for pin, res in (("U3.2", "R2"), ("U3.5", "R3"), ("U3.9", "R4")):
    assert f"{res}.1" in nets[net_of(pin)] and net_of(f"{res}.2") == "GND", (pin, res)
for q, res in (("Q1", "R11"), ("Q2", "R13"), ("Q3", "R15"), ("Q4", "R17"), ("Q5", "R19")):
    assert f"{res}.1" in nets[net_of(f"{q}.1")] and net_of(f"{res}.2") == "GND", (q, res)
# flyback: cathode on the supply side
assert net_of("D4.2") == net_of("J6.2") == net_of("Q1.3")
assert net_of("D5.1") == "+24V_F" and net_of("D5.2") == net_of("Q2.3")
assert net_of("D1.1") == "+24V_F" and net_of("D2.1") == "VSYS" and net_of("D2.2") == "+5V"
# J1 matches the plug of the GST280A24: 1-3 = +Vo, 4-6 = -Vo
assert [net_of(f"J1.{i}") for i in range(1, 7)] == ["+24V"] * 3 + ["GND"] * 3
# Pico: module pin -> net, as the firmware expects (GP0..GP22, GP26..GP28)
PICO = {1: "DBG_TX", 2: "DBG_RX", 4: "RPWM_3V3", 5: "LPWM_3V3", 6: "I2C_SDA", 7: "I2C_SCL",
        9: "EN_REQ", 10: "K1_REQ", 11: "HALL", 12: "ENC_A", 14: "ENC_B", 15: "ENC_SW",
        16: "BTN_START", 17: "BTN_STOP", 19: "PEDAL", 20: "GUARD", 21: "ADC_MISO", 22: "ADC_CS_N",
        24: "ADC_SCK", 25: "ADC_MOSI", 26: "ESTOP_OK", 27: "FAN_ON", 29: "LIGHT_ON",
        31: "BUZZER", 32: "LED_START", 34: "GP28", 36: "+3V3", 39: "VSYS"}
for pin, net in PICO.items():
    assert net_of(f"U1.{pin}") == net, (pin, net_of(f"U1.{pin}"), net)
print("netlist check: ok")
