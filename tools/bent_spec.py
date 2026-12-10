"""bent_spec.py - Bugz's BENT page: the glitch board after a circuit bender got to it (drawn by tools/bent_board.py,
the family's shared board; this file only says what is on Bugz's board).

The board: a DSP (U1) with its buffer RAM (U3) and clock crystal (Y1), a little microcontroller that runs the knobs and the
sequencer (U2), a codec (U5), an output buffer (U4), a supply trimmer (VGG) and the mode jumpers. The bends:
  ROT      brass body contacts on the RAM data lines          -> a stray finger flips bits in the sample memory
  STICK    hot glue on the buffer RAM's address pins          -> a stuck buffer: now and then a few ms loop on the spot
  LEAK     a trimpot on the supply                            -> a leaky rail: hiss on the wet signal
  SKEW     a pot spliced into the clock crystal's line        -> a drifting clock: a slow random wobble on the wet signal
  FUSE     an alligator lead from the output buffer to the input -> the pedal feeds itself
  FOLD     a diode pair bodged onto the DSP's output          -> a wavefolder
  GEN      three jumpers on the microcontroller's firmware pins -> Stock / Shuffle / Drunk (the sequencer's step order)
  BEND     the toggle that switches all of it in (down = the stock pedal)
Turquoise solder mask, a beetle in the copper, REV GC-46.

Q-Links in COLUMNS (the house direction): left column (bank 1) Rot, Stick, Leak, Skew; right column (bank 2)
Fuse, Fold, Gen, BEND. The two-column layout is registered here at import (the Lost Hertz way), so bent_board.py stays
identical to MoodRing's master. The turquoise mask and the beetle are registered here too.
"""

import math

import bent_board as bb

# ---- Bugz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("turquoise", dict(sub=(6, 52, 56), pour=(20, 130, 134), hi=(32, 156, 158), hi2=(70, 196, 190),
                                      hatch=(60, 186, 180), panel=(4, 30, 34), line=(228, 252, 250),
                                      dim=(190, 232, 228), edge=(4, 36, 40), bevel=(48, 160, 158)))

_mascot_mask = bb.mascot_mask


def _beetle_mask(kind, x, y, s=1.0):
    """A beetle seen from above: head with mandibles, a round pronotum, split wing cases, six legs, two antennae."""
    if kind != "beetle":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    ell(110, 158, 64, 92)                                                  # the wing cases
    ell(110, 76, 46, 32)                                                   # pronotum
    ell(110, 36, 28, 22)                                                   # head
    poly([(88, 22), (70, 0), (80, 26)]); poly([(132, 22), (150, 0), (140, 26)])      # mandibles
    poly([(108, 90), (112, 90), (113, 246), (107, 246)], 0)                # the seam between the wing cases, cut out
    ell(72, 150, 5, 5, 0); ell(148, 150, 5, 5, 0); ell(84, 200, 4, 4, 0); ell(136, 200, 4, 4, 0)   # spots
    ell(96, 36, 5, 5, 0); ell(124, 36, 5, 5, 0)                            # eyes
    for k, (py, side) in enumerate(((70, 1), (130, 1), (190, 1))):         # six legs: thigh out, shin down
        for sg in (-1, 1):
            x0 = 110 + sg * 56
            xe = 110 + sg * (118 + 8 * k)
            ye = py - 24 + 34 * k
            poly([(x0, py - 4), (xe, ye - 4), (xe + sg * 3, ye + 4), (x0, py + 6)])
            poly([(xe, ye - 4), (xe + sg * 14, ye + 28), (xe + sg * 8, ye + 32), (xe - sg * 2, ye + 4)])
    extras.append((bb.bezier(T(98, 18), T(80, -20), T(50, -20), T(36, -4), 30), 2.4))     # antennae
    extras.append((bb.bezier(T(122, 18), T(140, -20), T(170, -20), T(184, -4), 30), 2.4))
    dots.append((T(36, -4)[0], T(36, -4)[1], 3.4 * s)); dots.append((T(184, -4)[0], T(184, -4)[1], 3.4 * s))
    return m, extras, dots


bb.mascot_mask = _beetle_mask

# ---- the two-column layout (registered into the shared board at import) --------------------------------------
COL_X = (40, 962)                 # left / right column of panels
ROW_Y = (44, 186, 328, 470)       # the four panels of a column, top to bottom


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    """The two Q-Link banks as columns, top to bottom (parameter names)."""
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


# ---- the parts -------------------------------------------------------------------------------------------------
U3 = (470, 100)          # buffer RAM
U1 = (700, 100)          # the DSP
U4 = (870, 232)          # output buffer
Y1 = (470, 214)          # clock crystal
RV1 = (420, 318)         # SKEW pot spliced into the crystal's line
U2 = (600, 330)          # the microcontroller
CAPS = ((730, 330), (790, 330))      # decoupling caps
CONTACTS = ((730, 292), (790, 292))  # ROT body contacts on the data lines
VGG = (850, 100)         # LEAK trimpot on the supply
D1 = (640, 462)          # FOLD diode pair
U5 = (800, 460)          # codec
JMP = (460, 450)         # firmware jumpers (GEN)


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U3[0], U3[1], 8, 96, 44, ["SRAM", "256K"], print_size=13)
    bb.silk_text(d, (U3[0] - 70, U3[1] - 40), "U3", 14)
    bb.dip(d, U1[0], U1[1], 16, 176, 56, ["DSP  FXCORE", "6 MODES"], print_size=14)
    bb.silk_text(d, (U1[0] - 110, U1[1] + 38), "U1", 14)
    bb.crystal(d, Y1[0], Y1[1], "12.288")
    bb.silk_text(d, (Y1[0] - 10, Y1[1] - 32), "Y1", 13)
    bb.ceramic(d, Y1[0] + 54, Y1[1] - 6, 9, "22p")
    bb.trimpot(d, RV1[0], RV1[1], 28, 60)
    bb.silk_text(d, (RV1[0] - 12, RV1[1] + 22), "RV1", 13)
    bb.dip(d, U2[0], U2[1], 8, 96, 44, ["MCU", "KNOBS+SEQ"], print_size=13)
    bb.silk_text(d, (U2[0] - 74, U2[1] - 40), "U2", 14)
    for k, c in enumerate(CAPS):
        bb.film_box(d, c[0], c[1], 40, 22, "100n" if k == 0 else "47n")
        bb.silk_text(d, (c[0] - 12, c[1] + 18), "C%d" % (4 + k), 12)
    for c in CONTACTS:
        bb.body_contact(d, c[0], c[1])
    bb.trimpot(d, VGG[0], VGG[1], 26, 120)
    bb.silk_text(d, (VGG[0] - 14, VGG[1] + 20), "VGG", 12)
    bb.dip(d, U4[0], U4[1], 8, 90, 38, ["OUT", "NE5532"], print_size=13)
    bb.silk_text(d, (U4[0] + 54, U4[1] - 6), "U4", 14)
    bb.glass_diode(d, D1[0], D1[1] - 10, (222, 150, 70), (30, 30, 30))
    bb.glass_diode(d, D1[0], D1[1] + 12, (222, 150, 70), (30, 30, 30))
    bb.silk_text(d, (D1[0] - 34, D1[1] + 28), "D1 D2  FOLD", 12)
    bb.dip(d, U5[0], U5[1], 8, 90, 38, ["CODEC", "AD/DA"], print_size=13)
    bb.silk_text(d, (U5[0] + 54, U5[1] - 6), "U5", 14)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 30 + k * 34 - 12, JMP[1] - 10, JMP[0] - 30 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 44, JMP[1] + 16), "JP1  STOCK SHUF DRUNK", 12)
    bb.film_box(d, 560, 540, 34, 18, "100n")
    bb.silk_text(d, (556, 564), "C7", 12)
    bb.resistor(d, 380, 450, 540)
    bb.silk_text(d, (410, 516), "R9", 13)
    bb.resistor(d, 700, 770, 540)


SPEC = dict(
    mask="turquoise",
    title="BUGZ",
    rev="REV GC-46",
    mascot=("beetle", 520, 230, 0.84),
    seed=46,
    top=[
        dict(kind="knob", param="Rot", name="Rot", pad_dx=LPAD, to=(CONTACTS[0][0], CONTACTS[0][1] - 12),
             path=bb.route_hv(lpad(0), (CONTACTS[0][0], CONTACTS[0][1] - 12))),
        dict(kind="knob", param="Stick", name="Stick", pad_dx=LPAD, to=(U3[0] - 40, U3[1] + 10),
             path=bb.route_hv(lpad(1), (U3[0] - 40, U3[1] + 10))),
        dict(kind="knob", param="Leak", name="Leak", pad_dx=LPAD, to=(VGG[0] - 14, VGG[1] + 10),
             path=bb.route_hv(lpad(2), (VGG[0] - 14, VGG[1] + 10))),
        dict(kind="knob", param="Skew", name="Skew", pad_dx=LPAD, to=(RV1[0] - 14, RV1[1] + 10),
             path=bb.route_hv(lpad(3), (RV1[0] - 14, RV1[1] + 10))),
    ],
    bottom=[
        dict(kind="knob", param="Fuse", name="Fuse", pad_dx=RPAD, to=(U4[0] + 40, U4[1] + 10),
             path=bb.route_hv(rpad(0), (U4[0] + 40, U4[1] + 10))),
        dict(kind="knob", param="Fold", name="Fold", pad_dx=RPAD, to=(D1[0] + 26, D1[1]),
             path=bb.route_hv(rpad(1), (D1[0] + 26, D1[1]))),
        dict(kind="seg", param="Gen", name="Gen", options=["Stock", "Shuffle", "Drunk"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(U3[0] + 48, U3[1]), (U1[0] - 100, U1[1])],                                  # RAM <-> DSP
        [(U1[0] + 88, U1[1] + 12), (U4[0] - 46, U4[1] - 10)],                         # DSP -> out buffer
        [(Y1[0] + 30, Y1[1]), (U3[0], U3[1] + 36)],                                   # crystal -> RAM / clock
        [(U2[0] + 48, U2[1]), (CAPS[0][0] - 22, CAPS[0][1])],                         # MCU -> caps
        [(CAPS[1][0] + 22, CAPS[1][1]), (880, 330), (U1[0] + 40, 190), (U1[0] + 40, U1[1] + 40)],   # caps -> DSP
        [(U5[0] - 48, U5[1]), (D1[0] + 20, D1[1])],                                   # codec -> diodes
        [(D1[0], D1[1] - 20), (U2[0], U2[1] + 40)],                                   # diodes -> MCU
    ],
    parts=parts,
    tape=[(520, 395, 70, 20, -8, 46)],
    wires=[
        ((CONTACTS[1][0] + 10, CONTACTS[1][1] - 12), (780, 250), (790, 200), (U1[0] + 50, U1[1] + 40), (240, 200, 40)),   # ROT: data line
        ((D1[0] + 20, D1[1] - 16), (700, 420), (760, 300), (U1[0] + 80, U1[1] + 30), (60, 160, 236)),                  # FOLD: diodes -> DSP out
        ((RV1[0] + 12, RV1[1] - 10), (440, 270), (456, 250), (Y1[0] - 20, Y1[1] + 8), (226, 60, 60)),                  # SKEW pot -> crystal
    ],
    leads=[((U4[0] + 40, U4[1] + 10), (U1[0] - 90, U1[1] + 26), 20, 160, (220, 40, 40), 50)],                        # FUSE: out -> in
    glue=[(U3[0] - 10, U3[1] + 6, 44, 30)],
    kapton=[(JMP[0] + 6, JMP[1] - 30, 56, 14, 8, 21)],
    sticker=(1190, 396),
    notes=[
        (360, 360, "tickle the clock", 19, -3),
        (740, 256, "touch the bus", 19, 3),
        (560, 40, "glue the ram", 19, -3),
        (910, 150, "let it leak", 19, 4),
        (700, 410, "fold it", 19, -4),
        (884, 408, "loop it", 19, 3),
        (440, 490, "pick a firmware", 19, 4),
        (1130, 548, "flip it", 20, -5),
    ],
    arrows=[[(900, 560), (920, 552), (944, 540)]],
    skulls=[(1150, 120, 10)],
    stars=[(360, 250), (944, 500)],
    tag=(840, 395),
    legend=(360, 570),
)

PRODUCT = "Bugz"
TABS = ["PEDAL", "ALT", "SEQ", "BENT"]
ACTIVE = 3
DEMO = {"Rot": (0.4, "40 %"), "Stick": (0.25, "25 %"), "Leak": (0.0, "Off"), "Skew": (0.35, "35 %"),
        "Fuse": (0.5, "50 %"), "Fold": (0.15, "15 %"), "Gen": (1, ""), "Bend": (1, "")}
