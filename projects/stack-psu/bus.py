"""Stack bus rev B: the one definition of the connector between boards of a stack.

Imported by the generators of every board on the bus. Description: docs/bus.md.
Positions are in the board frame of ../di-8ch-din/mech.py: x from the DIN rail to the front,
y from the top edge down, seen from the component side.
"""
W, H = 56.5, 85.0                       # board outline shared by the stack

PINS = {  # contact -> net; modules are built against this table. None = spare, not connected
    1: "GND", 2: "GND",
    3: "+5V", 4: "+5V",
    5: "GND", 6: "GND",
    7: "+3V3", 8: "+3V3",
    9: "GND", 10: "GND",
    11: "CANH", 12: "CANL",             # data between modules, terminated on the supply board
    13: "GND", 14: "GND",
    15: "SDA", 16: "SCL",               # supply monitor, 3.3 V, pull-ups on the supply board
    17: "ALERT", 18: "PG",              # open drain: low = limit exceeded / high = rails in tolerance
    19: "PFAIL", 20: None,              # open collector: low = input fault, or below the limit set in U4
}

PIN1 = (10.77, 28.47)                   # contact 1; 2 is at x - 2.54, 3 at y + 2.54
PITCH = 2.54
HOLES = ((3.4, 54.6), (3.4, 25.2))      # M2.5
GAP = 15.24                             # board to board, PC/104 spacing

BASE = "ESQ-110-12-G-D"                 # supply board, the lowest one: short tails
THROUGH = "ESQ-110-14-G-D"              # every module: socket on top, 12.2 mm pins below


def contact(n: int) -> tuple[float, float]:
    """Position of contact n."""
    return PIN1[0] - PITCH * (n % 2 == 0), PIN1[1] + PITCH * ((n - 1) // 2)
