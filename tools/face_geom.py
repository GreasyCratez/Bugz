"""Bugz face geometry, shared by the print (export_print.py) and the 3D bake (render_pedal.py). No dependencies.

Face units = pixels of the flat print: 752 wide x 580 tall, origin top left (the same numbers make_skin.py prints with).
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 752, 580
PED_W = 4.80                         # inches across
PED_L = PED_W * FH / FW              # 3.70 deep
PED_H = 1.10                         # box height
UNIT = PED_W / FW                    # inches per face unit

KNOBS = {"A": (73, 72), "B": (274, 72), "X": (473, 72), "Y": (675, 72), "Mode": (78, 283), "Mix": (671, 288)}
KNOB_R = 37                          # face units (the cap's widest radius)
LEDS = {"Run": (122, 426), "Engage": (624, 426)}
FS = {"Run": (123, 520), "Engage": (624, 520)}
FS_ROT = {"Run": -5.0, "Engage": 8.0}
OLED = (255, 244, 236, 108)          # the printed display window: x, y, w, h
JACKS = ((0.188, (196, 30, 28)), (0.530, (214, 214, 216)), (0.689, (44, 88, 192)), (0.838, (24, 24, 26)))


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
