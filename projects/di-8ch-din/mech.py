"""Dimensions shared by the board (gen_pcb.py) and the enclosure (cad/build.py), mm.

Board frame: x from the DIN rail to the front, y from the top edge down, as in KiCad.
"""
W, H = 56.5, 85.0                   # board
OVER = 2.5                          # connector faces past the board edge: wall + gap of the housing

LED_X, LED_Y0, LED_PITCH = 55.6, 5.8, 4.0
LEDS = ["PWR", "RUN", "ERR", "COM", "1", "2", "3", "4", "5", "6", "7", "8"]     # top to bottom
SW_Y = 55.4                         # DEFAULTS button
HOLE = (3.4, 54.6)                  # M2.5
J4_X, J2_X, J5_X, J1_X = 13.8, 29.8, 49.3, 12.55      # pin 1 of the edge connectors
