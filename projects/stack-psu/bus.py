"""Stack bus rev A: the one definition of the connector between boards of a stack.

Imported by the generators of every board on the bus. Description: docs/bus.md.
Positions are in the board frame of ../di-8ch-din/mech.py: x from the DIN rail to the front,
y from the top edge down, seen from the component side.
"""
W, H = 56.5, 85.0                       # board outline shared by the stack

PINS = {  # contact -> net; None of them may be renumbered: modules are built against this table
    1: "V24", 2: "V24",                 # protected input supply, 9-30 V
    3: "GND", 4: "GND",
    5: "+5V", 6: "+5V",
    7: "+5V", 8: "GND",
    9: "+3V3", 10: "+3V3",
    11: "GND", 12: "GND",
    13: "CANH", 14: "CANL",             # data between modules, terminated on the supply board
    15: "GND", 16: "GND",
    17: "SDA", 18: "SCL",               # supply monitor, 3.3 V, pull-ups on the supply board
    19: "ALERT", 20: "PG",              # open drain, active low / high = both rails in tolerance
}

PIN1 = (10.77, 28.47)                   # contact 1; 2 is at x - 2.54, 3 at y + 2.54
PITCH = 2.54
HOLES = ((3.4, 54.6), (3.4, 25.2))      # M2.5, spacers 11 mm
GAP = 11.0                              # board to board: socket 8.5 + header body 2.5

SOCKET = "DS1023-2*10SF11"              # top side of the lower board
HEADER = "PZ254V-12-20P"                # bottom side of the upper board, KiCad PinHeader_2x10 on B.Cu


def contact(n: int) -> tuple[float, float]:
    """Position of contact n."""
    return PIN1[0] - PITCH * (n % 2 == 0), PIN1[1] + PITCH * ((n - 1) // 2)
