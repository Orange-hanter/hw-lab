#!/usr/bin/env python3
"""Generate the di-8ch-nano schematic (hierarchical, KiCad 10) with tools/kisch.

    python3 gen_schematic.py && python3 verify.py && ../../hw check di-8ch-nano

Arduino Nano v3 with 5 V logic from USB, eight isolated field inputs on D2..D9, activity
LED on D13. The channel sheet, the field terminal and the helpers come from
../di-8ch-stm32/gen_schematic.py. Edit this file, never the .kicad_sch.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location(
    "di_gen", HERE.parent / "di-8ch-stm32" / "gen_schematic.py")
assert _spec and _spec.loader
di = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(di)

from kisch import Sheet  # noqa: E402  (path set up by di)

PROJECT = "di-8ch-nano"

# Nano v3 package pins. DI1..DI8 land on D2..D9, matching the AVR firmware's
# PD2..PD7 + PB0..PB1 read order.
NANO = "MCU_Module:Arduino_Nano_v3.x"
DI_TO_NANO = {1: "5", 2: "6", 3: "7", 4: "8", 5: "9", 6: "10", 7: "11", 8: "12"}
NANO_D13 = "16"
NANO_5V, NANO_GND = "27", ("4", "29")
NANO_NC = "1 2 3 13 14 15 17 18 19 20 21 22 23 24 25 26 28 30"


def build_root() -> Sheet:
    s = Sheet("root", PROJECT, PROJECT, pwr_base=700, paper="A3",
              title="DI-8CH Nano: 8 x isolated 24 V DI, Modbus RTU over USB", company=di.COMPANY,
              comments=("Arduino Nano v3 (ATmega328P), 5 V logic from USB",
                        "Field side isolated by one optocoupler per channel"))
    b = di.Block(s)
    b.ic("A1", "A000005", (60, 56),
         {pin: f"*DI{ch}" for ch, pin in DI_TO_NANO.items()}
         | {NANO_D13: "ACT", NANO_5V: "+5V_NANO", " ".join(NANO_GND): "GND", NANO_NC: None},
         value="Arduino Nano v3")

    # USB 5 V leaves the Nano through the PTC; everything on the board hangs off +5V.
    b.two("F1", "200mA 30V", (104, 36), "+5V_NANO", "+5V", mpn="0ZCJ0020FF2E", axis="h")
    b.two("D1", "SMAJ5.0A", (104, 56), "+5V", "GND", mpn="SMAJ5.0A", flip=True)     # pin 1 = K
    b.two("C1", "100n", (118, 56), "+5V", "GND")
    b.two("C2", "10u 25V", (132, 56), "+5V", "GND", mpn="CL21A106KAYNNNE")
    # Nano GND pins are power inputs and +5V sits behind a passive part: state the sources
    b.flag("GND", (104, 74))
    b.flag("+5V", (118, 74))

    b.two("R1", "330", (160, 40), "ACT", "act_a")
    b.led("D2", "KT-0603YG", "ACT green", (160, 58), "GND", "act_a")

    di.field_terminal(s, (28, 120))
    di.place_channels(s, (100, 130), (70, 45), 1)
    s.text((di.g(20), di.g(180)), "COM_F is a floating field common: never bond it to USB GND.")
    return s


def main() -> int:
    root, ch = build_root(), di.build_channel(rail="+5V", project=PROJECT)
    if not di.report([root, ch]):
        return 1
    root.write(HERE / f"{PROJECT}.kicad_sch", root_page="1")
    su = {x.name: x.uuid for x in root.sheets}
    ch.write(HERE / "di_channel.kicad_sch", instances=di.channel_instances(ch, root.uuid, su))
    di.write_project(HERE, [[root.uuid, "Root"]] + [[u, n] for n, u in su.items()])
    print(f"wrote {PROJECT}: root + di_channel x8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
