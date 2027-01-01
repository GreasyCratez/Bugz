#!/usr/bin/env python3
"""Bugz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

The PEDAL page is the pedal laid out the way the real one sits (reskin 0.1.1, 2026-12-08; docs/DESIGN.md has the
part-by-part comparison with the photo): a landscape box (1.30 : 1) in silver metal-flake with four coloured jack nuts
on its top edge, a rainbow fan of flat ink bands in a left and a right group, four gloss-black fluted knobs across the
top (A B X Y), MODE at the left and MIX at the right of a small black dot-matrix display, two LEDs, a red band across
the bottom with a fat white wordmark and two chrome hex-nut footswitches. Where the real face has tumbling cubes, ours
has only OUR OWN bugs (beetles, ladybirds, ants, flies: shaded insects, never pixel sprites) crawling across the
silver (0.1.3: the record crates are gone, user 2026-12-10). No
maker name, logo, product name or artwork of the real pedal. Things the pedal does not have (a direct mode list, tempo
sync, the step-order trigger) are on an outboard box on the right, marked as ours: its window is the pedal's display,
blown up.

Everything solid (knob, footswitch, LED, the box's edge) is a height map shaded by one lamp at the top left; the knob
is re-lit on every frame of its film strip, so the flutes turn while the highlights stay put.

Four tabs (function keys), the first three are the SAME pedal face in its three pages (the real pedal's MODE-knob press
cycles MAIN / ALT / SEQ):
  PEDAL   MAIN page: A B X Y = SAMP + the mode's three controls; MODE, MIX, the two footswitches.
          Q-Links, COLUMN direction: bank 1 = A B X Y (the top row, read top to bottom = left to right on the face),
          bank 2 = MODE, MIX, CONTROL (Run) footswitch, BYPASS footswitch.
  ALT     A B X Y = PITCH, P.MIX, VOL, TONE; banks as PEDAL.
  SEQ     A B X Y = the four step values; RATE and GLIDE take the MODE and MIX places; outboard column: SPACE, TARGET,
          PATTERN, SYNC and the four TRIG buttons.
  BENT    the circuit-bent board (tools/bent_board.py, shared by the family; tools/bent_spec.py), two Q-Link columns.

One layout table drives both the TUI.json and the preview renders, so the previews show exactly the geometry the MPC
gets (text is approximate: the MPC draws labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>] [--marker-font <path, mock-ups only>]
"""
import argparse
import json
import math
import os
import random
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402
import gc_mark     # noqa: E402  the Greasy.wtf mark

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_HEAVY = os.path.join(HERE, "fonts", "ArchivoBlack-Regular.ttf")     # OFL
FONT_GEO = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")              # OFL, variable weight: the geometric capitals
FONT_THIN = os.path.join(HERE, "fonts", "Jura-VF.ttf")                   # OFL, variable weight: the thin monoline lines

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/bug_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Volume", "Mode", "A Samp", "B Param 1", "X Param 2", "Y Param 3", "Mix", "Pitch", "P.Mix", "Tone", "Engage", "Run",
          "Step A", "Step B", "Step C", "Step D", "Rate", "Glide", "Space", "Trig", "Target", "Pattern", "Sync",
          "Rot", "Stick", "Leak", "Skew", "Fuse", "Fold", "Gen", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
MODES = ["Stretch", "Air", "Ring", "Cube", "Freq", "Wave"]
MODE_CTL = [("SAMP", "PLAY", "SIZE", "FEED"), ("SAMP", "SIZE", "SOFT", "PDLY"), ("SAMP", "FREQ", "RAND", "DPTH"),
            ("SAMP", "DRIV", "FILT", "RESO"), ("SAMP", "SHFT", "FEED", "DLAY"), ("SAMP", "RATE", "DPTH", "FEED")]
CHOICES = {"Mode": MODES, "Trig": ["Step", "One", "Mom", "Togg"],
           "Target": ["Samp", "Param 1", "Param 2", "Param 3", "Pitch", "P.Mix", "Vol", "Tone", "Mix", "Off"],
           "Pattern": ["---", "1", "2", "3", "4", "5", "6", "7", "8"], "Gen": ["Stock", "Shuffle", "Drunk"]}
BOOLS = ["Engage", "Run", "Sync", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (sampled from the photo of the real face) and layout
# ------------------------------------------------------------------------------------------------------------------
# 0.1.2 "easy on the eyes" pass (user 2026-12-09: the face matched the pedal but was hard on the eyes): every print
# colour goes through mute(): pulled towards its own grey and dimmed, so the rainbow reads as dusty, vintage ink rather
# than a screen-bright fill. The flake is a darker satin with fewer glints, and the scene has fewer crates and bugs.
MUTE_SAT, MUTE_VAL = 0.60, 0.86


def mute(c, s=None, v=None):
    s = MUTE_SAT if s is None else s
    v = MUTE_VAL if v is None else v
    g = 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
    return tuple(int(round(max(0.0, min(255.0, (g + (ch - g) * s) * v)))) for ch in c)


SILVER = (198, 198, 201)                          # the flake's mean: a satin grey, not a bright silver
PRINT = (16, 16, 18)                              # black ink
BANDS = [mute(c) for c in ((198, 50, 42), (224, 120, 38), (234, 204, 52), (78, 160, 66), (96, 112, 198))]   # red orange yellow green blue
RED = mute((182, 46, 52), 0.62, 0.82)             # the bottom band
RED_SHADE = mute((112, 22, 30), 0.62, 0.80)       # the wordmark's offset shadow
WHITE = (238, 235, 228)                           # a soft paper white, not pure
LED_ON = (204, 216, 132)
OLED_INK = (208, 214, 210)                        # lit display pixels
OLED_BLACK = (8, 8, 11)
W, HT = 1280, 628
SS = 3                                            # supersampling of every hardware piece
AS = 3                                            # supersampling of the printed art

PED_X, PED_Y, PED_W, PED_H = 8, 42, 752, 580      # landscape, 1.30 : 1 like the real box; the jacks stand above it
PRINT_IN, PRINT_R = 7, 10                         # the print stops this far from the edge of the face (bare flake)
KNOB = 96
TOP_CY = 114                                      # A B X Y knob centres (y): 12.5 % down the face
TOP_CX = (81, 282, 481, 683)                      # 10 / 36 / 63 / 90 % across, as on the photo
MODE_C = (86, 325)                                # MODE knob (left)
MIX_C = (679, 330)                                # MIX knob (right)
TOP_NAME_DY, TOP_PILL_DY = 27, 47                 # A B X Y: letter centre / value slot top below the knob strip
LOW_NAME_DY, LOW_PILL_DY = 14, 29                 # MODE, MIX
VAL_H, VAL_W = 22, 92
OLED = (263, 286, 236, 108)                       # the display: x, y, w, h
LED_L, LED_R, LED = (130, 468), (632, 468), 22
FS_L, FS_R, FS = (131, 562), (632, 562), 106
STRIP_Y, BAND_Y = 483, 494                        # the spectrum rule, the red band
OUT_X, OUT_Y, OUT_W, OUT_H = 776, 14, 496, 606    # the outboard box
DISP = (796, 80, 456, 524)                        # its display window (PEDAL and ALT)
DISP_SEQ = (950, 80, 302, 524)                    # ... beside the knob column on SEQ
CX_D = 864
OB_KNOB = 76
OB_CY = (126, 266, 406)
OB_NAME_DY, OB_PILL_DY = 12, 26
SYNC_BOX = (CX_D - 75, 524, 150, 48)


def font(path, size, wght=None):
    f = ImageFont.truetype(path, int(round(size)))
    if wght is not None:
        f.set_variation_by_axes([wght])
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def mul(c, k):
    return tuple(int(max(0, min(255, round(v * k)))) for v in c)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(*v):
    a = np.array(v, dtype=np.float64)
    return a / np.linalg.norm(a)


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing (previews only). anchor 'mm' = centred on xy."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def to_img(rgb, alpha):
    """float RGB (h, w, 3) 0..255 and float alpha (h, w) 0..1 -> RGBA image."""
    a = np.clip(alpha, 0.0, 1.0)
    out = np.dstack([np.clip(rgb, 0, 255), a * 255.0]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def blur_arr(a, radius):
    """Gaussian blur of a float array 0..1 (through an 8-bit image: enough for shadows)."""
    im = Image.fromarray(np.clip(a * 255.0, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(radius))
    return np.asarray(im, dtype=np.float32) / 255.0


def shifted(a, dx, dy):
    """The array moved by (dx, dy) pixels, zero filled."""
    out = np.zeros_like(a)
    h, w = a.shape
    dx, dy = int(round(dx)), int(round(dy))
    out[max(0, dy):min(h, h + dy), max(0, dx):min(w, w + dx)] = a[max(0, -dy):min(h, h - dy), max(0, -dx):min(w, w - dx)]
    return out


# ------------------------------------------------------------------------------------------------------------------
# Light: one lamp, top left. Everything solid is a height map shaded by it (the method of the family's fs_art.lit).
# ------------------------------------------------------------------------------------------------------------------
_L = unit(-0.50, -0.62, 0.60)                     # image axes: x right, y down, z towards the eye
_HV = unit(_L[0], _L[1], _L[2] + 1.0)
_L2 = unit(0.55, 0.70, 0.45)                      # the bounce from the lower right (rim light on gloss and chrome)
_HV2 = unit(_L2[0], _L2[1], _L2[2] + 1.0)


def normals(Hm):
    gy, gx = np.gradient(Hm.astype(np.float32))
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    return -gx * inv, -gy * inv, inv


def shade(Hm, amb=0.55, gloss=0.12, shin=16):
    """(diffuse factor, specular add) of a height map under the lamp; a flat surface gets (1, 0)."""
    nx, ny, nz = normals(Hm)
    diff = np.clip(nx * _L[0] + ny * _L[1] + nz * _L[2], 0.0, None)
    sh = (amb + (1.0 - amb) * diff) / (amb + (1.0 - amb) * _L[2])
    sp = np.clip(nx * _HV[0] + ny * _HV[1] + nz * _HV[2], 0.0, 1.0) ** shin - _HV[2] ** shin
    return sh.astype(np.float32), (255.0 * gloss * np.clip(sp, 0.0, None)).astype(np.float32)


def quarter(t):
    """A quarter-round edge profile: 0 at the edge, 1 once t reaches 1."""
    t = np.clip(t, 0.0, 1.0)
    return np.sqrt(1.0 - (1.0 - t) ** 2)


def polar(big):
    c = (big - 1) / 2.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - c
    return dx, dy, np.hypot(dx, dy), np.arctan2(dy, dx)


def with_shadow(rgb, alpha, big, off=(0.035, 0.06), soft=0.035, dark=0.50, ao=0.55):
    """Adds the soft contact shadow a solid part throws on the face (down and to the right) under its own pixels."""
    far = blur_arr(shifted(alpha, big * off[0], big * off[1]), big * soft) * dark
    near = blur_arr(alpha, big * 0.014) * ao
    sa = np.maximum(far, near) * (1.0 - alpha)
    oa = alpha + sa
    col = np.array((10, 8, 14), dtype=np.float32)
    out = (rgb * alpha[..., None] + col[None, None, :] * sa[..., None]) / np.maximum(oa, 1e-4)[..., None]
    return to_img(out, oa)


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
_K1 = unit(-0.80, -0.46, 0.38)                    # the big soft light at the left (what the photo's knobs reflect)
_K2 = unit(0.10, 0.88, 0.46)                      # the smaller one below


def knob_frame(size, phi):
    """One frame of the pedal's knob, pointer at angle phi: gloss black, nine flutes, a steep tapered wall, a small
    chamfer, an almost flat top and a thick white pointer bar from near the centre to the rim. The flutes turn with
    the pointer; the reflections stay where the lights are, sliding over the flutes."""
    big = size * SS
    dx, dy, r, th = polar(big)
    R0 = big * 0.385
    lobe = np.cos(9.0 * (th - phi))
    d = R0 * (1.0 + 0.066 * lobe) - r
    wall, cham, h = R0 * 0.085, R0 * 0.075, R0 * 0.55
    top = d > wall
    Hm = (h * 0.80 * np.clip(d / wall, 0.0, 1.0) + h * 0.20 * quarter((d - wall) / cham)
          + R0 * 0.05 * np.clip(1.0 - (r / (R0 * 0.9)) ** 2, 0.0, 1.0) * top)
    alpha = np.clip(d + 0.5, 0.0, 1.0)
    nx, ny, nz = normals(Hm)
    a1 = smooth(0.70, 0.97, nx * _K1[0] + ny * _K1[1] + nz * _K1[2])
    a2 = smooth(0.78, 0.97, nx * _K2[0] + ny * _K2[1] + nz * _K2[2])
    sheen = 0.050 * np.clip(0.5 - (dx * 0.6 + dy * 0.8) / (2.0 * R0), 0.0, 1.0)
    lum = 0.030 + sheen + 0.74 * a1 + 0.36 * a2
    rgb = lum[..., None] * np.array((248.0, 249.0, 255.0), dtype=np.float32)[None, None, :]
    # the pointer: a white bar with a round inner end, in a hairline groove
    cs, sn = math.cos(phi), math.sin(phi)
    u = dx * cs + dy * sn
    v = -dx * sn + dy * cs
    hw, u0, u1 = R0 * 0.082, R0 * 0.20, R0 * 0.985
    dist = np.where(u < u0, np.hypot(u - u0, v), np.abs(v))
    bar = np.clip(hw - dist + 0.5, 0.0, 1.0) * np.clip(u1 - u + 0.5, 0.0, 1.0)
    groove = np.clip(hw + SS * 1.0 - dist + 0.5, 0.0, 1.0) * np.clip(u1 + SS - u + 0.5, 0.0, 1.0)
    rgb = rgb * (1.0 - 0.8 * (groove - bar))[..., None]
    wl = 0.90 + 0.10 * np.clip(0.5 - (dx * 0.6 + dy * 0.8) / (2.0 * R0), 0.0, 1.0) - 0.16 * np.clip((v / hw + 0.2), 0.0, 1.0) * (abs(sn) < 2)
    white = wl[..., None] * np.array((250.0, 250.0, 246.0), dtype=np.float32)[None, None, :]
    rgb = rgb * (1.0 - bar[..., None]) + white * bar[..., None]
    return downsample(with_shadow(rgb, alpha, big), size, size)


def knob_strip(size, frames=127, sweep=300.0):
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        strip.paste(knob_frame(size, math.radians(-90 - sweep / 2 + sweep * v)), (0, fi * size))
    return strip


_CHROME_T = (-1.0, -0.62, -0.34, -0.14, 0.0, 0.14, 0.38, 0.70, 1.0)
_CHROME_V = (0.50, 0.36, 0.13, 0.44, 0.80, 1.00, 1.12, 0.95, 0.80)


def chrome_lum(nx, ny):
    """A studio reflection for polished metal: bright where the surface leans to the lamp, a dark band just past
    level, a grey bounce beyond it."""
    return np.interp(-(nx * 0.55 + ny * 0.83), _CHROME_T, _CHROME_V)


def stomp(size, rot_deg=0.0, pressed=False, seed=3):
    """The footswitch from above: a chrome hex nut (corners left and right) on a round dress washer, the threaded
    bushing in its bore and a round cap with a flat, brushed top."""
    big = size * SS
    dx, dy, r, th0 = polar(big)
    th = th0 - math.radians(rot_deg)
    Rc = big * 0.445
    Ri = Rc * math.cos(math.pi / 6)
    dhex = Ri - r * np.cos(np.mod(th, math.pi / 3) - math.pi / 6)
    Rw = Ri * 1.085
    Rb = big * 0.305
    Rcap = big * (0.258 if pressed else 0.264)
    u = float(SS)
    washer = 2.5 * u * quarter((Rw - r) / (1.4 * u))
    nut = np.where(dhex > 0, 2.5 * u + 6.5 * u * quarter(dhex / (2.6 * u)) * quarter((r - Rb + 1.5 * u) / (2.0 * u) + 0.35), 0.0)
    bush = np.where(r < Rb, 7.0 * u + 0.55 * u * np.sin(r * 2.0 * math.pi / (1.7 * u)), 0.0)
    cap_h = (11.5 if pressed else 15.0) * u
    cap = np.where(r < Rcap, cap_h * quarter((Rcap - r) / (2.4 * u)), 0.0)
    Hm = np.maximum(np.maximum(washer, nut), np.maximum(bush, cap))
    nx, ny, nz = normals(Hm)
    lum = chrome_lum(nx, ny)
    is_cap = r < Rcap - 2.4 * u
    is_bush = (r < Rb) & (r >= Rcap)
    rng = np.random.default_rng(seed)
    # brushed cap top: fine rings and a soft two-lobed spun sheen
    rings = rng.normal(0.0, 1.0, big)[np.clip(r.astype(np.int32), 0, big - 1)]
    spun = 0.90 + 0.034 * rings + 0.12 * np.cos(2.0 * (th0 - 2.2)) + 0.04 * np.cos(4.0 * (th0 - 0.4))
    lum = np.where(is_cap, lum * spun * (0.93 if pressed else 1.0), lum)
    lum = np.where(is_bush, lum * 0.50, lum)
    lean = -(dx * 0.55 + dy * 0.83) / Rc                                          # the flat faces mirror a graded sky
    lum = np.where((dhex > 2.6 * u) & (r > Rb), lum * (1.0 + 0.16 * lean), lum)
    lum = np.where((dhex <= 0) & (r < Rw), lum * 0.84, lum)                       # the washer
    # the cap's shadow on the bushing and the nut; the nut's bore
    capm = (r < Rcap).astype(np.float32)
    sh = blur_arr(shifted(capm, big * 0.030, big * 0.050), big * 0.022) * (1.0 - capm)
    lum = lum * (1.0 - 0.60 * sh)
    lum = lum * (1.0 - 0.55 * np.clip(1.0 - np.abs(r - Rb) / (1.6 * u), 0.0, 1.0) * (1.0 - capm))
    spec = np.clip(nx * _HV[0] + ny * _HV[1] + nz * _HV[2], 0.0, 1.0) ** 60
    rgb = lum[..., None] * np.array((238.0, 236.0, 228.0), dtype=np.float32)[None, None, :] + (150.0 * spec)[..., None]
    alpha = np.clip(np.maximum(Rw - r, dhex) + 0.5, 0.0, 1.0)
    return downsample(with_shadow(rgb, alpha, big, off=(0.03, 0.05), soft=0.03, dark=0.60, ao=0.80), size, size)


def led_strip(size, on_col):
    """A small clear LED dome straight in the face (no bezel): frame 0 dark, frame 1 lit."""
    k = 4
    big = size * k
    dx, dy, r, _ = polar(big)
    R = big * 0.265
    strip = Image.new("RGBA", (size, size * 2), (0, 0, 0, 0))
    Hm = np.where(r < R, np.sqrt(np.clip(R * R - r * r, 0.0, None)) * 0.85, 0.0)
    nx, ny, nz = normals(Hm)
    ndl = np.clip(nx * _L[0] + ny * _L[1] + nz * _L[2], 0.0, 1.0)
    spec = np.clip(nx * _HV[0] + ny * _HV[1] + nz * _HV[2], 0.0, 1.0) ** 40
    dome = np.clip(R - r + 0.5, 0.0, 1.0)
    hole = np.clip(R + 1.3 * k - r + 0.5, 0.0, 1.0)
    for fi, lit in enumerate((False, True)):
        if lit:
            core = np.clip(1.0 - r / R, 0.0, 1.0)
            body = (np.array(on_col, dtype=np.float32)[None, None, :] * (0.82 + 0.25 * ndl)[..., None]
                    + (90.0 * core ** 1.5)[..., None] + (120.0 * spec)[..., None])
            glow = np.exp(-(r / (big * 0.30)) ** 2) * 0.62
        else:
            body = (np.array((212, 220, 176), dtype=np.float32)[None, None, :] * (0.60 + 0.52 * ndl)[..., None]
                    + (150.0 * spec)[..., None])
            glow = np.zeros_like(r)
        ring = np.array((52, 52, 56), dtype=np.float32)
        rgb = body * dome[..., None] + ring[None, None, :] * (1.0 - dome)[..., None]
        a = np.maximum(hole * 0.9, dome)
        if lit:
            gcol = np.array(on_col, dtype=np.float32)
            oa = a + glow * (1.0 - a)
            rgb = (rgb * a[..., None] + gcol[None, None, :] * (glow * (1.0 - a))[..., None]) / np.maximum(oa, 1e-4)[..., None]
            a = oa
        strip.paste(downsample(to_img(rgb, a), size, size), (0, fi * size))
    return strip


def jack(col, w=106, h=46):
    """A jack on the top edge, seen from the side: the coloured plastic hex nut on its flange, the black sleeve on top."""
    k = SS
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx = w * k / 2
    dark = sum(col) < 150
    if dark:
        col = (62, 62, 68)
    # the sleeve: a black cylinder with the socket's mouth on top
    for xx in range(int(cx - 25 * k), int(cx + 25 * k)):
        t = (xx - (cx - 25 * k)) / (50.0 * k)
        v = 26 + int(58 * math.exp(-((t - 0.28) / 0.16) ** 2)) + int(16 * math.exp(-((t - 0.85) / 0.1) ** 2))
        d.line([(xx, 5 * k), (xx, 16 * k)], fill=(v, v, v + 4, 255))
    d.ellipse([cx - 25 * k, 0, cx + 25 * k, 10 * k], fill=(70, 70, 76, 255))
    d.ellipse([cx - 21 * k, 1.5 * k, cx + 21 * k, 8.5 * k], fill=(6, 6, 8, 255))
    d.ellipse([cx - 12 * k, 3 * k, cx + 12 * k, 7 * k], fill=(26, 26, 30, 255))
    # the nut: three facets
    top, bot = 10 * k, 37 * k
    half = 46 * k
    facets = ((-1.0, -0.52, 0.80), (-0.52, 0.50, 1.0), (0.50, 1.0, 0.62))
    for f0, f1, kk in facets:
        x0, x1 = cx + f0 * half, cx + f1 * half
        for yy in range(int(top), int(bot)):
            t = (yy - top) / (bot - top)
            c = mul(mix(col, (255, 255, 255), 0.16 if not dark else 0.10), kk * (1.04 - 0.22 * t))
            d.line([(x0, yy), (x1, yy)], fill=rgba(c))
    hi = mix(col, (255, 255, 255), 0.55 if not dark else 0.30)
    d.line([(cx - half, top), (cx + half, top)], fill=rgba(hi), width=k)
    d.line([(cx - 0.52 * half, top), (cx - 0.52 * half, bot)], fill=rgba(mix(col, (255, 255, 255), 0.40 if not dark else 0.22)), width=k)
    d.line([(cx + 0.50 * half, top), (cx + 0.50 * half, bot)], fill=rgba(mul(col, 0.5)), width=k)
    # round the nut's top corners
    m = Image.new("L", im.size, 0)
    md = ImageDraw.Draw(m)
    md.rectangle([0, 0, w * k, top], fill=255)
    md.rounded_rectangle([cx - half, top, cx + half, bot + 8 * k], radius=4 * k, fill=255)
    md.rectangle([0, bot, w * k, h * k], fill=255)
    im.putalpha(ImageChops.multiply(im.getchannel("A"), m))
    d = ImageDraw.Draw(im)
    # the flange
    d.rounded_rectangle([cx - 52 * k, 35 * k, cx + 52 * k, h * k + 4 * k], radius=3 * k, fill=rgba(mul(col, 0.86)))
    d.line([(cx - 50 * k, 35.5 * k), (cx + 50 * k, 35.5 * k)], fill=rgba(hi), width=k)
    return downsample(im, w, h)


# ------------------------------------------------------------------------------------------------------------------
# The flake finish and the die-cast box
# ------------------------------------------------------------------------------------------------------------------
def flake(w, h, seed, base=SILVER, amp=0.6):
    """Silver metal-flake paint: grain at three scales, bright glints, dark pits and a faint colour scatter under a
    clear coat that is a little lighter towards the lamp. Float RGB (h, w, 3)."""
    rng = np.random.default_rng(seed)

    def soft(rad):
        n = Image.fromarray(np.clip(rng.normal(128, 48, (h, w)), 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(rad))
        a = np.asarray(n, dtype=np.float32)
        return (a - a.mean()) / (a.std() + 1e-6)

    tex = 5.4 * rng.normal(0.0, 1.0, (h, w)).astype(np.float32) + 7.6 * soft(0.85) + 2.6 * soft(2.8)
    u = rng.random((h, w))
    tex += (u > 0.982) * rng.uniform(10, 30, (h, w)) - (u < 0.036) * rng.uniform(10, 32, (h, w))
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grad = 5.0 - 13.0 * ((xx / w) * 0.45 + (yy / h) * 0.55)
    sheen = 6.0 * np.exp(-(((xx / w) - (yy / h) * 0.9 - 0.10) / 0.24) ** 2)
    out = np.array(base, dtype=np.float32)[None, None, :] + (tex * amp + grad + sheen)[..., None]
    out += rng.normal(0.0, 1.7, (h, w, 3)).astype(np.float32) * amp
    return out


def rr_sdf(w, h, r):
    """Distance inside a rounded rectangle of the whole array (positive inside)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    px = np.abs(xx + 0.5 - w / 2.0) - (w / 2.0 - r)
    py = np.abs(yy + 0.5 - h / 2.0) - (h / 2.0 - r)
    out = np.hypot(np.maximum(px, 0.0), np.maximum(py, 0.0)) + np.minimum(np.maximum(px, py), 0.0) - r
    return -out


def metal_box(im, x, y, w, h, r, seed):
    """A die-cast box in flake silver: drop shadow on the page, a rounded, lit edge. Returns its (rgb, sdf) arrays."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x + 4, y + 8, x + w + 4, y + h + 8], radius=r, fill=(0, 0, 0, 170))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(9)))
    body = flake(w, h, seed)
    sdf = rr_sdf(w, h, r)
    s, sp = shade(4.5 * quarter(sdf / 5.0), amb=0.42, gloss=0.55, shin=12)
    body = body * s[..., None] + sp[..., None]
    im.alpha_composite(to_img(body, sdf + 0.5), (x, y))
    return body, sdf


def recess(im, x, y, w, h, r):
    """The cut in the face round a display window: a dark upper-left lip, a light lower-right one."""
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    d.rounded_rectangle([x - 1, y - 1, x + w + 1, y + h + 1], radius=r + 1, fill=(255, 255, 255, 150))
    d.rounded_rectangle([x - 2, y - 2, x + w - 1, y + h - 1], radius=r + 1, fill=(20, 20, 26, 190))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(0.6)))


# ------------------------------------------------------------------------------------------------------------------
# Lettering
# ------------------------------------------------------------------------------------------------------------------
def text_img(text, fnt, fill, track=0.0, stretch=1.0, outline=None, ow=0):
    """A line of text as a tight RGBA image; outline = a mitred (square-cornered) border colour, ow pixels wide,
    the way the real face prints white round its black letters."""
    widths = [fnt.getlength(ch) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    asc, desc = fnt.getmetrics()
    pad = ow + 6
    m = Image.new("L", (int(total) + 2 * pad + 4, asc + desc + 2 * pad), 0)
    d = ImageDraw.Draw(m)
    x = float(pad)
    for ch, w_ in zip(text, widths):
        d.text((x, pad), ch, font=fnt, fill=255)
        x += w_ + track
    if stretch != 1.0:
        m = m.resize((max(1, int(m.width * stretch)), m.height), Image.LANCZOS)
    out = Image.new("RGBA", m.size, (0, 0, 0, 0))
    if outline is not None and ow > 0:
        o = Image.new("RGBA", m.size, rgba(outline))
        o.putalpha(m.filter(ImageFilter.MaxFilter(2 * int(ow) + 1)))
        out.alpha_composite(o)
    f = Image.new("RGBA", m.size, rgba(fill))
    f.putalpha(m)
    out.alpha_composite(f)
    return out.crop(out.getchannel("A").getbbox())


def place(im, img, cx, cy, k=1):
    """Pastes a k-times supersampled RGBA image centred on (cx, cy) of a 1x RGBA page."""
    if k != 1:
        img = img.resize((max(1, round(img.width / k)), max(1, round(img.height / k))), Image.LANCZOS)
    im.alpha_composite(img, (int(round(cx - img.width / 2)), int(round(cy - img.height / 2))))


# ------------------------------------------------------------------------------------------------------------------
# The display's letters: our own 5 x 7 dot matrix
# ------------------------------------------------------------------------------------------------------------------
GLYPHS = {
    "A": ".XXX.|X...X|X...X|XXXXX|X...X|X...X|X...X", "B": "XXXX.|X...X|X...X|XXXX.|X...X|X...X|XXXX.",
    "C": ".XXX.|X...X|X....|X....|X....|X...X|.XXX.", "D": "XXXX.|X...X|X...X|X...X|X...X|X...X|XXXX.",
    "E": "XXXXX|X....|X....|XXXX.|X....|X....|XXXXX", "F": "XXXXX|X....|X....|XXXX.|X....|X....|X....",
    "G": ".XXX.|X...X|X....|X.XXX|X...X|X...X|.XXXX", "H": "X...X|X...X|X...X|XXXXX|X...X|X...X|X...X",
    "I": ".XXX.|..X..|..X..|..X..|..X..|..X..|.XXX.", "J": "..XXX|...X.|...X.|...X.|...X.|X..X.|.XX..",
    "K": "X...X|X..X.|X.X..|XX...|X.X..|X..X.|X...X", "L": "X....|X....|X....|X....|X....|X....|XXXXX",
    "M": "X...X|XX.XX|X.X.X|X.X.X|X...X|X...X|X...X", "N": "X...X|XX..X|X.X.X|X..XX|X...X|X...X|X...X",
    "O": ".XXX.|X...X|X...X|X...X|X...X|X...X|.XXX.", "P": "XXXX.|X...X|X...X|XXXX.|X....|X....|X....",
    "Q": ".XXX.|X...X|X...X|X...X|X.X.X|X..X.|.XX.X", "R": "XXXX.|X...X|X...X|XXXX.|X.X..|X..X.|X...X",
    "S": ".XXXX|X....|X....|.XXX.|....X|....X|XXXX.", "T": "XXXXX|..X..|..X..|..X..|..X..|..X..|..X..",
    "U": "X...X|X...X|X...X|X...X|X...X|X...X|.XXX.", "V": "X...X|X...X|X...X|X...X|X...X|.X.X.|..X..",
    "W": "X...X|X...X|X...X|X.X.X|X.X.X|XX.XX|X...X", "X": "X...X|X...X|.X.X.|..X..|.X.X.|X...X|X...X",
    "Y": "X...X|X...X|.X.X.|..X..|..X..|..X..|..X..", "Z": "XXXXX|....X|...X.|..X..|.X...|X....|XXXXX",
    "0": ".XXX.|X...X|X..XX|X.X.X|XX..X|X...X|.XXX.", "1": "..X..|.XX..|..X..|..X..|..X..|..X..|.XXX.",
    "2": ".XXX.|X...X|....X|...X.|..X..|.X...|XXXXX", "3": "XXXXX|...X.|..X..|...X.|....X|X...X|.XXX.",
    "4": "...X.|..XX.|.X.X.|X..X.|XXXXX|...X.|...X.", "5": "XXXXX|X....|XXXX.|....X|....X|X...X|.XXX.",
    "6": "..XX.|.X...|X....|XXXX.|X...X|X...X|.XXX.", "7": "XXXXX|....X|...X.|..X..|.X...|.X...|.X...",
    "8": ".XXX.|X...X|X...X|.XXX.|X...X|X...X|.XXX.", "9": ".XXX.|X...X|X...X|.XXXX|....X|...X.|.XX..",
    ".": ".....|.....|.....|.....|.....|.XX..|.XX..", ",": ".....|.....|.....|.....|.XX..|..X..|.X...",
    ":": ".....|.XX..|.XX..|.....|.XX..|.XX..|.....", "-": ".....|.....|.....|XXXXX|.....|.....|.....",
    "=": ".....|.....|XXXXX|.....|XXXXX|.....|.....", "(": "...X.|..X..|.X...|.X...|.X...|..X..|...X.",
    ")": ".X...|..X..|...X.|...X.|...X.|..X..|.X...", "/": ".....|....X|...X.|..X..|.X...|X....|.....",
    "+": ".....|..X..|..X..|XXXXX|..X..|..X..|.....", "%": "XX...|XX..X|...X.|..X..|.X...|X..XX|...XX",
    "'": ".XX..|..X..|.X...|.....|.....|.....|.....", ">": ".X...|..X..|...X.|....X|...X.|..X..|.X...",
    "<": "...X.|..X..|.X...|X....|.X...|..X..|...X.", "!": "..X..|..X..|..X..|..X..|.....|..X..|..X..",
    "?": ".XXX.|X...X|....X|...X.|..X..|.....|..X..", " ": ".....|.....|.....|.....|.....|.....|.....",
}


def px_width(text, px):
    return len(text) * 6 * px - px


def px_text(d, x, y, text, px, fill, k=SS, anchor="l"):
    """Dot-matrix text on a k-times supersampled canvas; (x, y) = top-left in 1x pixels (anchor 'm' / 'r' on x)."""
    wd = px_width(text, px)
    x = x - wd / 2 if anchor == "m" else (x - wd if anchor == "r" else x)
    cell = px * k
    for i, ch in enumerate(text.upper()):
        rows = GLYPHS.get(ch, GLYPHS["?"]).split("|")
        ox = x * k + i * 6 * cell
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit == "X":
                    d.rectangle([ox + rx * cell, y * k + ry * cell, ox + (rx + 1) * cell - 2, y * k + (ry + 1) * cell - 2], fill=fill)
    return wd


def glass(w, h, draw, r=9, seed=0):
    """A black display window with lit dot-matrix content: draw(d, k) paints on a k-times canvas of w x h."""
    k = SS
    lit = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    draw(ImageDraw.Draw(lit), k)
    base = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(base)
    d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=r * k, fill=rgba((52, 53, 58)))
    d.rounded_rectangle([1.5 * k, 1.5 * k, w * k - 1 - 1.5 * k, h * k - 1 - 1.5 * k], radius=(r - 1.5) * k, fill=rgba(OLED_BLACK))
    sheen = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(w * k * 0.04, 0), (w * k * 0.40, 0), (w * k * 0.16, h * k), (-w * k * 0.20, h * k)], fill=(255, 255, 255, 9))
    sheen.putalpha(ImageChops.multiply(sheen.getchannel("A"), base.getchannel("A")))
    base.alpha_composite(sheen)
    bloom = lit.filter(ImageFilter.GaussianBlur(1.6 * k))
    bloom.putalpha(bloom.getchannel("A").point(lambda v: int(v * 0.55)))
    base.alpha_composite(bloom)
    base.alpha_composite(lit)
    return downsample(base, w, h)


def value_slot(w=VAL_W, h=VAL_H):
    """The little black display a live value is written in (the MPC draws the text)."""
    return glass(w, h, lambda d, k: None, r=5)


def oled_img(top, mid, left, right):
    """The pedal's display: four control names with a value bar each, a double-size name, mode + page, MIX."""
    w, h = OLED[2], OLED[3]
    ink = rgba(OLED_INK)

    def draw(d, k):
        cw = (w - 20) / 4.0
        for i, t in enumerate(top):
            cx = 10 + cw * (i + 0.5)
            px_text(d, cx, 9, t, 2, ink, k, "m")
            x0 = cx - 23
            d.rectangle([x0 * k, 28 * k, (x0 + 17) * k, 33 * k], fill=ink)
            d.rectangle([(x0 + 17) * k, 30 * k, (x0 + 46) * k, 31 * k - 1], fill=ink)
        px_text(d, w / 2, 43, mid, 4, ink, k, "m")
        px_text(d, 12, 85, left, 2, ink, k)
        rw = px_width(right, 2)
        px_text(d, w - 12, 85, right, 2, ink, k, "r")
        x0 = w - 12 - rw / 2 - 23
        d.rectangle([x0 * k, 75 * k, (x0 + 17) * k, 80 * k], fill=ink)
        d.rectangle([(x0 + 17) * k, 77 * k, (x0 + 46) * k, 78 * k - 1], fill=ink)

    return glass(w, h, draw)


def page_oled(page, mode=0):
    if page == "PEDAL":
        return oled_img(MODE_CTL[mode], "BUGZ", MODES[mode].upper() + " MAIN", "MIX")
    if page == "ALT":
        return oled_img(("PTCH", "PMIX", "VOL", "TONE"), "BUGZ", "ALT PAGE", "MIX")
    return oled_img(("ST A", "ST B", "ST C", "ST D"), "SEQ", "RATE", "GLIDE")


# ------------------------------------------------------------------------------------------------------------------
# The printed art: one canvas at AS times, with a coverage mask, laid over the flake afterwards (flat opaque ink)
# ------------------------------------------------------------------------------------------------------------------
class Art:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.im = Image.new("RGB", (w * AS, h * AS), SILVER)
        self.mask = Image.new("L", (w * AS, h * AS), 0)
        self.d = ImageDraw.Draw(self.im)
        self.m = ImageDraw.Draw(self.mask)

    def copy(self):
        a = Art.__new__(Art)
        a.w, a.h = self.w, self.h
        a.im, a.mask = self.im.copy(), self.mask.copy()
        a.d, a.m = ImageDraw.Draw(a.im), ImageDraw.Draw(a.mask)
        return a

    def poly(self, pts, fill):
        p = [(x * AS, y * AS) for x, y in pts]
        self.d.polygon(p, fill=fill)
        self.m.polygon(p, fill=255)

    def line(self, pts, fill, width):
        p = [(x * AS, y * AS) for x, y in pts]
        ww = max(1, int(round(width * AS)))
        self.d.line(p, fill=fill, width=ww, joint="curve")
        self.m.line(p, fill=255, width=ww, joint="curve")
        rr = ww / 2.0
        for x, y in (p[0], p[-1]):
            self.d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=fill)
            self.m.ellipse([x - rr, y - rr, x + rr, y + rr], fill=255)

    def disc(self, x, y, r, fill):
        b = [(x - r) * AS, (y - r) * AS, (x + r) * AS, (y + r) * AS]
        self.d.ellipse(b, fill=fill)
        self.m.ellipse(b, fill=255)

    def stamp(self, img, cx, cy):
        """An RGBA image already at AS scale, centred on (cx, cy) in 1x coordinates."""
        x, y = int(round(cx * AS - img.width / 2)), int(round(cy * AS - img.height / 2))
        self.im.paste(img.convert("RGB"), (x, y), img.getchannel("A"))
        box = (x, y, x + img.width, y + img.height)
        self.mask.paste(ImageChops.lighter(self.mask.crop(box), img.getchannel("A")), (x, y))

    def result(self, clip):
        """(RGB, L) at 1x; clip = an L mask at 1x multiplied into the coverage."""
        rgb = self.im.resize((self.w, self.h), Image.LANCZOS)
        m = self.mask.resize((self.w, self.h), Image.LANCZOS)
        return rgb, ImageChops.multiply(m, clip)


def tones(col):
    """The three flat tones a solid is printed in: lit, plain, shaded."""
    return (mix(col, (255, 255, 255), 0.40), tuple(col), (int(col[0] * 0.70), int(col[1] * 0.64), int(col[2] * 0.62)))


# the rainbow: one fan of rays that meet far to the right (measured on the photo), cut into a left and a right group
FAN_V = (2.94 * PED_W, -0.016 * PED_H)


def ray_y(k, x):
    yl = PED_H * (0.0025 + 0.1136 * k)
    return yl - (yl - FAN_V[1]) * x / FAN_V[0]


LEFT_END = (0.415, 0.352, 0.318, 0.270, 0.222)       # where each band of the left group stops (fraction of the width)
RIGHT_START = (0.640, 0.676, 0.712, 0.660, 0.738)    # where each band of the right group starts


def draw_bands(art):
    x0, x1 = 0.0, float(PED_W)
    for k, col in enumerate(BANDS):
        for a, b in ((x0, PED_W * LEFT_END[k]), (PED_W * RIGHT_START[k], x1)):
            art.poly([(a, ray_y(k, a)), (b, ray_y(k, b)), (b, ray_y(k + 1, b) + 0.4), (a, ray_y(k + 1, a) + 0.4)], col)
    # 0.1.3: the two loose blocks went with the crates (they read as leftovers on the open silver)


# ---- our bugs: beetles, ladybirds, ants and flies, drawn as shaded insects (never pixel sprites) ----------------------
INK = (20, 18, 22)
BUG_PAL = {
    "lady": tones(mute((214, 44, 40))), "lady_o": tones(mute((236, 132, 40))), "lady_y": tones(mute((238, 204, 56))),
    "teal": tones(mute((26, 128, 122))), "violet": tones(mute((104, 70, 168))), "moss": tones(mute((92, 140, 40))),
    "navy": tones(mute((52, 70, 150))),
    "black": ((120, 122, 134), (44, 42, 50), (16, 15, 19)), "rust": tones((176, 70, 36)),
    "fly": ((132, 142, 164), (60, 66, 88), (24, 26, 36)), "white": ((246, 244, 238), (236, 233, 226), (210, 200, 198)),
}


class Pen:
    """Draws in a bug's own coordinates (head towards -y, about 2 units long) through an affine map onto the art,
    so a bug can sit flat on the silver at any angle and size."""

    def __init__(self, art, M, o):
        self.art, self.M, self.o = art, np.asarray(M, dtype=np.float64), np.asarray(o, dtype=np.float64)
        self.k = math.sqrt(abs(float(np.linalg.det(self.M))))
        ll = np.linalg.solve(self.M, np.array((-0.6, -0.8)))
        self.ll = ll / (np.linalg.norm(ll) + 1e-9)            # where the lamp is, in the bug's coordinates

    def pt(self, x, y):
        q = self.M @ np.array((x, y)) + self.o
        return (float(q[0]), float(q[1]))

    def ell_pts(self, cx, cy, rx, ry, rot=0.0, a0=0.0, a1=360.0, n=36):
        cr, sr = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        out = []
        for a in np.linspace(math.radians(a0), math.radians(a1), n):
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            out.append(self.pt(cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        return out

    def ell(self, cx, cy, rx, ry, fill, rot=0.0, a0=0.0, a1=360.0):
        self.art.poly(self.ell_pts(cx, cy, rx, ry, rot, a0, a1), fill)

    def poly(self, pts, fill):
        self.art.poly([self.pt(*p) for p in pts], fill)

    def line(self, pts, fill, w):
        self.art.line([self.pt(*p) for p in pts], fill, max(0.85, w * self.k))

    def cel(self, cx, cy, rx, ry, tn, rot=0.0, hi=0.40):
        """A rounded body in three flat tones: shaded rim, plain, a lit patch towards the lamp."""
        m = min(rx, ry)
        self.ell(cx, cy, rx, ry, tn[2], rot)
        self.ell(cx + self.ll[0] * 0.11 * m, cy + self.ll[1] * 0.11 * m, rx * 0.86, ry * 0.86, tn[1], rot)
        self.ell(cx + self.ll[0] * 0.40 * m, cy + self.ll[1] * 0.40 * m, rx * hi, ry * hi, tn[0], rot)

    def wings(self, cx, cy, rx, ry, tn):
        """Wing cases split down the seam: the half towards the lamp lit, the other plain, a shaded rim round both."""
        self.ell(cx, cy, rx, ry, tn[2])
        sx, sy = self.ll[0] * 0.06 * rx, self.ll[1] * 0.06 * ry
        lit_right = self.ll[0] > 0
        self.ell(cx + sx, cy + sy, rx * 0.91, ry * 0.93, tn[0] if lit_right else tn[1], a0=-90, a1=90)
        self.ell(cx + sx, cy + sy, rx * 0.91, ry * 0.93, tn[1] if lit_right else tn[0], a0=90, a1=270)


def _legs(pen, sets, w, ink=INK):
    for pts in sets:
        for sg in (-1, 1):
            pen.line([(sg * x, y) for x, y in pts], ink, w)


def draw_bug(art, kind, M, o, pal):
    pen = Pen(art, M, o)
    tn = BUG_PAL[pal]
    ink = INK if pal != "white" else RED
    if kind == "ladybird":
        _legs(pen, ([(0.45, -0.35), (0.92, -0.62), (1.02, -0.86)], [(0.6, 0.1), (1.04, 0.12), (1.2, 0.34)], [(0.5, 0.55), (0.9, 0.82), (0.96, 1.08)]), 0.085, ink)
        _legs(pen, ([(0.10, -0.92), (0.22, -1.16), (0.40, -1.24)],), 0.06, ink)
        pen.ell(0, -0.86, 0.30, 0.20, ink)
        pen.ell(0, -0.58, 0.54, 0.32, ink)
        for sg in (-1, 1):
            pen.ell(sg * 0.33, -0.66, 0.12, 0.10, (246, 246, 240) if pal != "white" else (250, 250, 248))
        pen.wings(0, 0.16, 0.80, 0.86, tn)
        pen.line([(0, -0.62), (0, 0.98)], ink, 0.055)
        for sg in (-1, 1):
            pen.ell(sg * 0.36, -0.22, 0.14, 0.15, ink)
            pen.ell(sg * 0.50, 0.30, 0.15, 0.16, ink)
            pen.ell(sg * 0.27, 0.68, 0.11, 0.12, ink)
    elif kind == "beetle":
        _legs(pen, ([(0.36, -0.42), (0.80, -0.66), (0.88, -1.02)], [(0.5, 0.05), (0.98, 0.08), (1.16, 0.40)], [(0.45, 0.50), (0.86, 0.80), (0.84, 1.22)]), 0.10, ink)
        for sg in (-1, 1):                                  # the stag's jaws
            pen.line([(sg * 0.14, -0.98), (sg * 0.40, -1.24), (sg * 0.36, -1.50), (sg * 0.14, -1.60)], ink, 0.11)
            pen.line([(sg * 0.37, -1.36), (sg * 0.22, -1.34)], ink, 0.08)
        pen.cel(0, -0.90, 0.31, 0.21, tn)
        pen.cel(0, -0.52, 0.52, 0.30, tn, hi=0.34)
        pen.wings(0, 0.34, 0.58, 0.78, tn)
        pen.line([(0, -0.26), (0, 1.10)], tn[2], 0.05)
        for sg in (-1, 1):
            pen.line([(sg * 0.24, -0.20), (sg * 0.27, 0.40), (sg * 0.18, 0.92)], tn[2], 0.035)
    elif kind == "ant":
        _legs(pen, ([(0.10, -0.32), (0.56, -0.66), (0.86, -0.40)], [(0.12, -0.14), (0.68, -0.08), (0.96, 0.30)], [(0.10, 0.04), (0.58, 0.48), (0.80, 1.02)]), 0.065, ink)
        _legs(pen, ([(0.12, -0.84), (0.42, -1.08), (0.64, -0.86)],), 0.05, ink)
        pen.line([(0, -0.5), (0, 0.2)], tn[2], 0.10)
        pen.cel(0, 0.52, 0.31, 0.44, tn)
        pen.cel(0, -0.16, 0.17, 0.30, tn)
        pen.cel(0, -0.70, 0.25, 0.23, tn)
    elif kind == "fly":
        _legs(pen, ([(0.2, -0.40), (0.62, -0.62), (0.74, -0.86)], [(0.24, -0.12), (0.72, -0.16), (0.92, 0.04)], [(0.2, 0.10), (0.56, 0.46), (0.60, 0.80)]), 0.055, ink)
        pen.cel(0, 0.42, 0.27, 0.46, tn)
        for z in (0.30, 0.52, 0.72):
            pen.line([(-0.2, z), (0.2, z)], tn[2], 0.045)
        lit_right = pen.ll[0] > 0
        for sg in (-1, 1):                                  # two clear wings swept back
            wing = (244, 247, 252) if (sg > 0) == lit_right else (214, 222, 236)
            pen.ell(sg * 0.50, 0.34, 0.27, 0.66, (150, 160, 182), rot=sg * -24)
            pen.ell(sg * 0.50, 0.34, 0.22, 0.60, wing, rot=sg * -24)
            pen.line([(sg * 0.22, -0.16), (sg * 0.62, 0.74)], (150, 160, 182), 0.035)
            pen.line([(sg * 0.24, -0.14), (sg * 0.40, 0.84)], (150, 160, 182), 0.03)
        pen.cel(0, -0.22, 0.32, 0.35, tn)
        pen.ell(0, -0.72, 0.28, 0.20, tn[2])
        for sg in (-1, 1):
            pen.ell(sg * 0.19, -0.76, 0.16, 0.17, (176, 44, 38))
            pen.ell(sg * 0.19 + pen.ll[0] * 0.05, -0.76 + pen.ll[1] * 0.05, 0.07, 0.07, (232, 120, 100))


def free_bug(art, kind, x, y, size, ang, pal):
    """A bug flat on the face: size = pixels per bug unit (a bug is about two units long), ang 0 = head up."""
    a = math.radians(ang)
    M = size * np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    draw_bug(art, kind, M, (x, y), pal)


# The scene (pedal coordinates): ours, composed for this face; the real one's cubes are not traced.
# 0.1.3 (user 2026-12-10): bugs only, no record crates or records; the bugs sit where the crates were, a little larger.
# free bugs: (kind, x, y, pixels per unit, angle, palette, layer) ; layer 0 = under the red band's print, 1 = over it
FREE_BUGS = [
    ("beetle", 180, 96, 19, 32, "teal", 0), ("ladybird", 382, 100, 22, -14, "lady", 0),
    ("beetle", 584, 100, 18, 150, "navy", 0), ("ladybird", 726, 156, 10, 60, "lady_y", 0),
    ("ant", 548, 154, 8.5, -110, "black", 0), ("fly", 164, 244, 16, 58, "fly", 0),
    ("ladybird", 252, 420, 15, 22, "lady_o", 0), ("beetle", 562, 334, 18, 104, "moss", 0),
    ("ant", 596, 424, 10, -70, "black", 0), ("ant", 622, 416, 10, -66, "black", 0),
    ("beetle", 132, 398, 13, 20, "violet", 0), ("ladybird", 548, 492, 12.5, 24, "white", 1),
]


def draw_scene(art):
    for kind, x, y, size, ang, pal, layer in FREE_BUGS:
        if layer == 0:
            free_bug(art, kind, x, y, size, ang, pal)


SPECTRUM = [mute(c) for c in ((150, 212, 84), (232, 214, 60), (232, 150, 48), (204, 60, 50), (150, 60, 120), (70, 76, 170), (70, 140, 150),
            (110, 190, 96), (226, 226, 66))]


def draw_band(art, page):
    """The spectrum rule, the red band, the wordmark with its offset shadow, the tag line and the footswitch names."""
    y0, y1 = STRIP_Y - PED_Y, BAND_Y - PED_Y
    n = len(SPECTRUM) - 1
    for x in range(PED_W * AS):
        t = x / (PED_W * AS - 1.0) * n
        i = min(n - 1, int(t))
        col = mix(SPECTRUM[i], SPECTRUM[i + 1], t - i)
        art.d.line([(x, y0 * AS), (x, y1 * AS)], fill=col)
    art.m.rectangle([0, y0 * AS, PED_W * AS, y1 * AS], fill=255)
    art.poly([(0, y1), (PED_W, y1), (PED_W, PED_H), (0, PED_H)], RED)
    cxm = (FS_L[0] + FS_R[0]) / 2.0 - PED_X
    wm = font(FONT_GEO, 98 * AS, 800)
    word = text_img("BUGZ", wm, WHITE, track=5 * AS)
    shadow = text_img("BUGZ", wm, RED_SHADE, track=5 * AS)
    wy = y1 + 46
    art.stamp(shadow, cxm + 4, wy + 4.5)
    art.stamp(word, cxm, wy)
    thin = font(FONT_THIN, 19 * AS, 640)
    art.stamp(text_img("bug eating audio machine", thin, WHITE, track=3.6 * AS), cxm, y1 + 103)
    small = font(FONT_THIN, 16 * AS, 680)
    fy = FS_L[1] - PED_Y
    art.stamp(text_img("control" if page != "SEQ" else "run", small, WHITE, track=0.3 * AS), 36 if page != "SEQ" else 40, fy - 3)
    rx = PED_W - 39
    art.stamp(text_img("bypass", small, WHITE, track=0.3 * AS), rx, fy - 14)
    art.line([(rx - 26, fy - 1), (rx + 26, fy - 1)], WHITE, 1.5)
    art.stamp(text_img("on / off", small, WHITE, track=0.2 * AS), rx, fy + 11)
    for kind, x, y, size, ang, pal, layer in FREE_BUGS:
        if layer == 1:
            free_bug(art, kind, x, y, size, ang, pal)


def draw_labels(art, page):
    """The printed names: black with a white mitred outline, straight on the art; our mark above the display."""
    big = font(FONT_GEO, 45 * AS, 900)
    for cx, t in zip(TOP_CX, ("A", "B", "X", "Y")):
        art.stamp(text_img(t, big, PRINT, outline=WHITE, ow=3 * AS), cx - PED_X, TOP_CY + KNOB // 2 + TOP_NAME_DY - PED_Y)
    wide = font(FONT_HEAVY, 27 * AS)
    names = ("MODE", "MIX") if page != "SEQ" else ("RATE", "GLIDE")
    for (cx, cy), t in zip((MODE_C, MIX_C), names):
        art.stamp(text_img(t, wide, PRINT, track=0.5 * AS, stretch=1.08, outline=WHITE, ow=int(2.5 * AS)), cx - PED_X, cy + KNOB // 2 + LOW_NAME_DY - PED_Y)
    mx = OLED[0] + OLED[2] / 2.0 - PED_X
    my = OLED[1] - PED_Y
    # the Greasy.wtf mark (0.2.0, replaces the GREASY / CRATEZ lettering), black ink with the same mitred white outline
    mw = 172
    m = gc_mark.mask(mw * AS)
    ow = int(2.4 * AS)
    pad = ow + 2
    big = Image.new("L", (m.width + 2 * pad, m.height + 2 * pad), 0)
    big.paste(m, (pad, pad))
    logo = Image.new("RGBA", big.size, rgba(WHITE))
    logo.putalpha(big.filter(ImageFilter.MaxFilter(2 * ow + 1)))
    ink = Image.new("RGBA", big.size, rgba(PRINT))
    ink.putalpha(big)
    logo.alpha_composite(ink)
    art.stamp(logo, mx, my + OLED[3] + 47)


_ART = {}


def face_art(page):
    """(RGB, mask) of everything printed on the face, at 1x in pedal coordinates."""
    if page not in _ART:
        if "scene" not in _ART:
            a = Art(PED_W, PED_H)
            draw_bands(a)
            draw_scene(a)
            _ART["scene"] = a
        a = _ART["scene"].copy()
        draw_band(a, page)
        draw_labels(a, page)
        clip = Image.new("L", (PED_W * 2, PED_H * 2), 0)
        ImageDraw.Draw(clip).rounded_rectangle([PRINT_IN * 2, PRINT_IN * 2, (PED_W - PRINT_IN) * 2 - 1, (PED_H - PRINT_IN) * 2 - 1],
                                               radius=PRINT_R * 2, fill=255)
        _ART[page] = a.result(clip.resize((PED_W, PED_H), Image.LANCZOS))
    return _ART[page]


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
JACKS = ((0.188, mute((196, 30, 28), 0.6, 0.9)), (0.530, (214, 214, 216)), (0.689, mute((44, 88, 192), 0.6, 0.9)), (0.838, (24, 24, 26)))


def chassis(name):
    """A baked picture from tools/chassis/ (render3d.py + pack_chassis.py), or None to fall back to the flat drawing."""
    p = os.path.join(HERE, "chassis", name)
    return Image.open(p).convert("RGBA") if os.path.isfile(p) else None


def draw_face(im, page, mode=0):
    for fx, col in JACKS:
        j = jack(col)
        im.alpha_composite(j, (int(PED_X + PED_W * fx - j.width / 2), PED_Y - j.height + 6))
    plate = chassis("plate_%s.png" % page.lower())
    if plate is not None:                       # 0.2.0: both boxes, their print and rolled edges, path-traced (render3d.py)
        im.alpha_composite(plate)
        recess(im, OLED[0], OLED[1], OLED[2], OLED[3], 9)
        im.alpha_composite(page_oled(page, mode), (OLED[0], OLED[1]))
        return
    metal_box(im, PED_X, PED_Y, PED_W, PED_H, 15, seed=7)
    rgb, mask = face_art(page)
    # flat ink with the faintest tooth, so it does not look like a screen fill
    a = np.asarray(rgb, dtype=np.float32) + np.random.default_rng(5).normal(0.0, 1.3, (PED_H, PED_W, 1)).astype(np.float32)
    ink = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    ink.putalpha(mask)
    im.alpha_composite(ink, (PED_X, PED_Y))
    # a whisper of clear-coat sheen over print and flake alike
    sheen = Image.new("RGBA", (PED_W, PED_H), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(PED_W * 0.02, 0), (PED_W * 0.30, 0), (PED_W * 0.06, PED_H), (-PED_W * 0.22, PED_H)], fill=(255, 255, 255, 16))
    sheen = sheen.filter(ImageFilter.GaussianBlur(40))
    cm = Image.new("L", (PED_W, PED_H), 0)
    ImageDraw.Draw(cm).rounded_rectangle([2, 2, PED_W - 3, PED_H - 3], radius=13, fill=255)
    sheen.putalpha(ImageChops.multiply(sheen.getchannel("A"), cm))
    im.alpha_composite(sheen, (PED_X, PED_Y))
    recess(im, OLED[0], OLED[1], OLED[2], OLED[3], 9)
    im.alpha_composite(page_oled(page, mode), (OLED[0], OLED[1]))


def out_label(im, text, cx, cy, size=22):
    place(im, text_img(text, font(FONT_HEAVY, size * SS), PRINT, track=0.4 * SS, stretch=1.06, outline=WHITE, ow=2 * SS), cx, cy, SS)


ALT_LINES = ["ON THE PEDAL A PRESS OF THE MODE", "KNOB FLIPS A B X Y TO THESE FOUR.", "HERE THEY HAVE A TAB OF THEIR OWN.", "",
             "PITCH  -1 TO +1 OCTAVE, SEMITONES", "P.MIX  DRY TO FULLY SHIFTED", "VOL    EFFECT VOLUME, UNITY AT 50%",
             "TONE   FLAT IN THE MIDDLE,", "       DARKER / BRIGHTER", "",
             "MODE AND MIX STAY ON THE FACE.", "CONTROL RUNS THE SEQUENCER,", "BYPASS ENGAGES OR BYPASSES."]
PEDAL_LINES = ["A = SAMP, THE CRUSHER, EVERY MODE", "B X Y = THE MODE'S OWN THREE", "ALT TAB: PITCH  P.MIX  VOL  TONE",
               "SEQ TAB: FOUR STEPS DRIVE ONE KNOB"]
SEQ_LINES = ["STEP TAP = NEXT STEP", "ONE  RUNS ONCE", "MOM  RUNS WHILE DOWN", "TOGG TAP ON, TAP OFF", None,
             "SPACE  MUTES BETWEEN", "  STEPS: 0 CHOPPY,", "  24 = NO MUTING", "TARGET  THE KNOB THE", "  STEPS DRIVE",
             "PATTERN  --- = YOUR", "  FOUR STEPS, 1 TO 8", "  = BUILT-IN ONES", "SYNC  RATE FOLLOWS", "  THE MPC TEMPO"]


def draw_outboard(im, page):
    """Ours: a slimmer flake box bolted on at the right. Its window is the pedal's display, blown up."""
    if chassis("plate_pedal.png") is None:
        metal_box(im, OUT_X, OUT_Y, OUT_W, OUT_H, 15, seed=23)
    # the header: the pedal's red band and spectrum rule, small
    k = SS
    hw, hh = OUT_W - 2 * PRINT_IN, 46
    hd = Image.new("RGBA", (hw * k, hh * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(hd)
    d.rounded_rectangle([0, 0, hw * k - 1, (hh + 20) * k], radius=PRINT_R * k, fill=rgba(RED))
    n = len(SPECTRUM) - 1
    for x in range(hw * k):
        t = x / (hw * k - 1.0) * n
        i = min(n - 1, int(t))
        d.line([(x, (hh - 6) * k), (x, hh * k)], fill=rgba(mix(SPECTRUM[i], SPECTRUM[i + 1], t - i)))
    hd = downsample(hd, hw, hh)
    im.alpha_composite(hd, (OUT_X + PRINT_IN, OUT_Y + PRINT_IN))
    hy = OUT_Y + PRINT_IN + 20
    f1 = font(FONT_GEO, 23 * k, 800)
    left = text_img("OURS", f1, WHITE, track=2.0 * k)
    lsh = text_img("OURS", f1, RED_SHADE, track=2.0 * k)
    place(im, lsh, OUT_X + 64 + 1.5, hy + 2, k)
    place(im, left, OUT_X + 64, hy, k)
    place(im, text_img("outside the box", font(FONT_THIN, 19 * k, 640), WHITE, track=3.0 * k), OUT_X + 210, hy + 1, k)
    place(im, text_img("greasycratez", font(FONT_THIN, 17 * k, 660), WHITE, track=1.6 * k), OUT_X + OUT_W - 86, hy + 1, k)
    ink = rgba(OLED_INK)
    dim = rgba(mix(OLED_INK, OLED_BLACK, 0.38))
    if page in ("PEDAL", "ALT"):
        x, y, w, h = DISP

        def draw(d, k):
            if page == "PEDAL":
                px_text(d, 16, 13, "MODE", 2, ink, k)
                px_text(d, w - 16, 13, "TAP ONE, OR TURN THE MODE KNOB", 2, dim, k, "r")
                d.rectangle([14 * k, 33 * k, (w - 14) * k, 34 * k - 1], fill=dim)
                d.rectangle([14 * k, 412 * k, (w - 14) * k, 413 * k - 1], fill=dim)
                for j, t in enumerate(PEDAL_LINES):
                    px_text(d, 16, 426 + j * 23, t, 2, ink if j < 2 else dim, k)
            else:
                px_text(d, 16, 16, "THE ALT PAGE", 3, ink, k)
                d.rectangle([14 * k, 46 * k, (w - 14) * k, 47 * k - 1], fill=dim)
                for j, (a, b) in enumerate((("A", "PITCH"), ("B", "P.MIX"), ("X", "VOL"), ("Y", "TONE"))):
                    yy = 62 + j * 32
                    px_text(d, 28, yy, a, 3, ink, k)
                    px_text(d, 62, yy + 4, ">", 2, dim, k)
                    px_text(d, 92, yy, b, 3, ink, k)
                d.rectangle([14 * k, 196 * k, (w - 14) * k, 197 * k - 1], fill=dim)
                for j, t in enumerate(ALT_LINES):
                    px_text(d, 16, 212 + j * 23, t, 2, ink if 4 <= j <= 8 else dim, k)

        recess(im, x, y, w, h, 10)
        im.alpha_composite(glass(w, h, draw, r=10), (x, y))
    else:
        x, y, w, h = DISP_SEQ

        def draw(d, k):
            px_text(d, 14, 13, "TRIG", 2, ink, k)
            px_text(d, w - 14, 13, "= CONTROL KEY", 2, dim, k, "r")
            d.rectangle([12 * k, 33 * k, (w - 12) * k, 34 * k - 1], fill=dim)
            d.rectangle([12 * k, 162 * k, (w - 12) * k, 163 * k - 1], fill=dim)
            yy = 176
            for t in SEQ_LINES:
                if t is None:
                    d.rectangle([12 * k, (yy + 4) * k, (w - 12) * k, (yy + 5) * k - 1], fill=dim)
                    yy += 15
                    continue
                px_text(d, 14, yy, t, 2, dim if t.startswith(" ") else ink, k)
                yy += 22

        recess(im, x, y, w, h, 10)
        im.alpha_composite(glass(w, h, draw, r=10), (x, y))
        for cy, nm in zip(OB_CY, ("SPACE", "TARGET", "PATTERN")):
            out_label(im, nm, CX_D, cy + OB_KNOB // 2 + OB_NAME_DY, 19)


def desk_bg():
    """Behind everything: the butcher-block desk, lit like the pedal (render_pedal.py --desk)."""
    im = Image.open(os.path.join(HERE, "chassis", "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        raise ValueError("tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def lay_panel(im, pan, x, y):
    """The deck lying on the desk: a tight contact shadow and a wider soft one, thrown right and down like the
    pedal's (the key light is up and to the left)."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def deck_panel(w, h, seed=9):
    """The control deck: a graphite plate with a faint grain, a silver double frame and four screws."""
    rng = np.random.default_rng(seed)
    v = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    lum = 1.0 - 0.22 * v + rng.normal(0.0, 0.012, (h, w)).astype(np.float32)
    col = np.array((30, 31, 35), np.float32)[None, None, :] * lum[..., None]
    im = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    im.putalpha(m)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=15, outline=(70, 72, 76, 255), width=2)
    d.rounded_rectangle([9, 9, w - 10, h - 10], radius=11, outline=(150, 152, 158, 255), width=2)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=8, outline=(150, 152, 158, 110), width=1)
    for sx, sy in ((21, 21), (w - 22, 21), (21, h - 22), (w - 22, h - 22)):
        d.ellipse([sx - 5, sy - 5, sx + 5, sy + 5], fill=(158, 160, 166, 255), outline=(40, 40, 44, 255))
        d.line([(sx - 3, sy + 2), (sx + 3, sy - 2)], fill=(40, 40, 44, 255), width=2)
    return im


ALT_DECK = ["PITCH  -12..+12 ST", "P.MIX  DRY..SHIFTED", "VOL    UNITY AT 50%", "TONE   FLAT AT 50%", None,
            "MODE KNOB ON THE", "PEDAL FLIPS A B X Y", "TO THESE FOUR."]
PEDAL_DECK = ["A = SAMP, CRUSHER", "B X Y = MODE'S OWN 3"]


def draw_deck(im, page):
    x0, y0, w, h = DECK
    lay_panel(im, deck_panel(w, h), x0, y0)
    k = SS
    names = deck_names(page)
    for col, ttl in zip(("A", "B", "D"), deck_titles(page)):
        place(im, text_img(ttl, font(FONT_SEMI, 15 * k), mix(RED, WHITE, 0.25), track=1.4 * k), D_COLX[col], MARGIN + 30, k)
    # names under the knobs and footswitches
    for wd in page_widgets(page):
        col = wd.get("col")
        if col not in names:
            continue
        if wd["kind"] == "knob":
            r = (wd["cy"] - D_KNOB // 2 - D_ROWS[0]) // D_PITCH
            nm = names[col][r]
            cy = wd["cy"] + D_KNOB // 2 + D_NAME_DY
        elif wd["kind"] == "stomp":
            r = 2 if wd["param"] == "Run" else 3
            nm = names[col][r]
            cy = wd["cy"] + D_STOMP // 2 + 13
        else:
            continue
        place(im, text_img(nm, font(FONT_HEAVY, 17 * k), WHITE, track=0.7 * k), wd["cx"], cy, k)
    ink = rgba(OLED_INK)
    dim = rgba(mix(OLED_INK, OLED_BLACK, 0.38))
    if page == "PEDAL":
        recess(im, THIRD_X + 11, 64, OLED[2], OLED[3], 9)
        im.alpha_composite(page_oled("PEDAL", 0), (THIRD_X + 11, 64))
        n = len(PEDAL_DECK)

        def txt(d, kk):
            for j, t in enumerate(PEDAL_DECK):
                px_text(d, 14, 12 + j * 24, t, 2, ink if j == 0 else dim, kk)
        recess(im, THIRD_X, 498, 258, 70, 9)
        im.alpha_composite(glass(258, 70, txt, r=9), (THIRD_X, 498))
        place(im, text_img("MODE: TAP ONE, OR TURN THE KNOB", font(FONT_SEMI, 14 * k), mix(RED, WHITE, 0.25), track=0.8 * k),
              THIRD_X + 129, 183, k)
    elif page == "ALT":
        def draw(d, kk):
            px_text(d, 14, 14, "THE ALT PAGE", 3, ink, kk)
            d.rectangle([12 * kk, 46 * kk, 246 * kk, 47 * kk - 1], fill=dim)
            for j, (a, b) in enumerate((("A", "PITCH"), ("B", "P.MIX"), ("X", "VOL"), ("Y", "TONE"))):
                yy = 58 + j * 30
                px_text(d, 22, yy, a, 3, ink, kk)
                px_text(d, 54, yy + 4, ">", 2, dim, kk)
                px_text(d, 82, yy, b, 3, ink, kk)
            d.rectangle([12 * kk, 184 * kk, 246 * kk, 185 * kk - 1], fill=dim)
            yy = 198
            for t in ALT_DECK:
                if t is None:
                    yy += 10
                    continue
                px_text(d, 14, yy, t, 2, ink if yy < 280 else dim, kk)
                yy += 23
        recess(im, THIRD_X, 64, 258, 420, 10)
        im.alpha_composite(glass(258, 420, draw, r=10), (THIRD_X, 64))
    else:
        place(im, text_img("TRIG", font(FONT_SEMI, 15 * k), mix(RED, WHITE, 0.25), track=1.4 * k), TRIG_X + TRIG_W // 2, MARGIN + 30, k)
        place(im, text_img("= CONTROL KEY", font(FONT_SEMI, 12 * k), mix(OLED_INK, OLED_BLACK, 0.3), track=0.6 * k), TRIG_X + TRIG_W // 2, 356, k)


def draw_page(page, mode=0):
    im = desk_bg()
    plate = chassis("plate_%s.png" % page.lower())
    im.alpha_composite(plate)
    draw_deck(im, page)
    slot_cache = {}
    for wd in page_widgets(page):
        if wd["kind"] == "knob":                # the value windows are printed into the background
            pw = wd["pw"]
            if pw not in slot_cache:
                slot_cache[pw] = value_slot(pw, VAL_H)
            sx, sy = wd["cx"] - pw // 2, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]
            recess(im, sx, sy, pw, VAL_H, 5)
            im.alpha_composite(slot_cache[pw], (sx, sy))
        elif wd["kind"] == "pill" and wd.get("solid"):
            recess(im, wd["x"], wd["y"], wd["w"], wd["h"], 8)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Touch keys: rows of a display menu (the lit one inverted)
# ------------------------------------------------------------------------------------------------------------------
def menu_row(w, h, on, draw, solid=False, r=7):
    k = SS
    im = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if solid:
        d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=(r + 1) * k, fill=rgba((52, 53, 58)))
        d.rounded_rectangle([1.5 * k, 1.5 * k, w * k - 1 - 1.5 * k, h * k - 1 - 1.5 * k], radius=r * k, fill=rgba(OLED_BLACK))
    if on:
        glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).rounded_rectangle([3 * k, 3 * k, w * k - 1 - 3 * k, h * k - 1 - 3 * k], radius=r * k, fill=rgba(OLED_INK, 120))
        im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(1.4 * k)))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([4 * k, 4 * k, w * k - 1 - 4 * k, h * k - 1 - 4 * k], radius=(r - 2) * k, fill=rgba(OLED_INK))
    else:
        d.rounded_rectangle([4 * k, 4 * k, w * k - 1 - 4 * k, h * k - 1 - 4 * k], radius=(r - 2) * k, outline=rgba((74, 76, 82)), width=max(1, int(k * 0.7)))
    draw(d, k, rgba(OLED_BLACK) if on else rgba(OLED_INK), rgba((60, 62, 66)) if on else rgba(mix(OLED_INK, OLED_BLACK, 0.38)))
    return downsample(im, w, h)


def mode_pill(kk, on, w, h):
    def draw(d, k, fg, soft):
        px_text(d, 18, (h - 21) / 2.0, "%d" % (kk + 1), 3, soft, k)
        px_text(d, 50, (h - 21) / 2.0, MODES[kk].upper(), 3, fg, k)
        if w >= 340:
            px_text(d, w - 18, (h - 14) / 2.0, " ".join(MODE_CTL[kk][1:]), 2, soft, k, "r")
    return menu_row(w, h, on, draw)


def pill_button(text, on, w, h, solid=False):
    def draw(d, k, fg, soft):
        px = 3 if px_width(text, 3) <= w - 22 else 2
        px_text(d, w / 2.0, (h - 7 * px) / 2.0, text, px, fg, k, "m")
    return menu_row(w, h, on, draw, solid=solid)


FONT_NAME = "Titillium Web"


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", text=None, handle="Data"):
    pairs = [("version", 1),
             ("textStyle", obj(("version", 1),
                               ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                               ("colour", colour), ("justification", just), ("case", "Original"))),
             ("type", kind), ("handleName", handle)]
    if text is not None:
        pairs.append(("text", text))
    return Obj(pairs)


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True, double_click=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    if double_click:
        a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_cell_def(strip, size, vcol, pill_dy, pw):
    """Knob + value readout. The cell is the knob plus a strip below it (the printed name is in the background)."""
    w = max(size + 40, 150)
    h = size + pill_dy + VAL_H
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(strip, 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(vcol), 20.0), "%d %d %d %d" % ((w - pw) // 2, size + pill_dy - 1, pw, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(acts("knob overlay"), children, "00000000"), w, h


cell_defs_size = {}


def cell_name(wd):
    return "knob_%s_%d_%d_%d" % (wd["strip"].split(".")[0], wd["size"], wd["pill"], wd["pw"])


# ------------------------------------------------------------------------------------------------------------------
# Layout tables: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
TOP_PARAMS = {"PEDAL": ("A Samp", "B Param 1", "X Param 2", "Y Param 3"), "ALT": ("Pitch", "P.Mix", "Volume", "Tone"),
              "SEQ": ("Step A", "Step B", "Step C", "Step D")}


# 0.2.0: the pedal is a path-traced plate on the left (tools/render_pedal.py, anchors in tools/chassis/anchors.json) and the
# Q-Link columns live on a control deck on the right, the way Howlz and Junkz are built.
with open(os.path.join(HERE, "chassis", "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
FACE_S = 80                                       # a pedal knob's film strip cell (pointer only)
# 0.2.1: the pedal and the deck lie on a butcher-block desk (tools/desk_wood.py, chassis/desk.png; handbook
# desk-and-margins.md): draw order desk, pedal plate, deck with its shadows and print.
MARGIN, GAP = 26, 22                              # wood round the deck; wood between pedal and deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen, read off the plate."""
    a = np.asarray(Image.open(os.path.join(HERE, "chassis", "plate_pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


DECK_X = _pedal_right() + GAP
DECK = (DECK_X, MARGIN, W - MARGIN - DECK_X, HT - 2 * MARGIN)     # x, y, w, h
D_KNOB = 68
D_PITCH = 126
D_ROWS = tuple(MARGIN + 50 + D_PITCH * i for i in range(4))     # top of each deck row
D_COLX = {"A": DECK_X + 113, "B": DECK_X + 279, "D": DECK_X + 445}          # centre x of each Q-Link column (cells 150 wide)
D_NAME_DY, D_PILL_DY = 15, 26
D_STOMP = 92
D_STOMP_BOX = 112                                 # a stomp cell: the switch and its name
THIRD_X = DECK_X + 370                            # the area right of the Q-Link columns
TRIG_X, TRIG_W = DECK_X + 532, 96                 # the TRIG keys, right of the third column on SEQ


def face_origin(name):
    c = ANCH["knobs"][name]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_S / 2.0 + 6))


POINTER = (0.12, 0.86, 1.55)                      # the pointer's span on the cap (share of the anchor radius), and how far down the side


def face_pointer_strip(name, frames=127, sweep=300.0):
    """The white line on a rendered knob: along its top, then down its side where that side faces the camera. The
    knob's plane comes from projected points, so the line turns in the plate's own perspective."""
    a_ = ANCH["knobs"][name]
    c = np.array(a_["c"])
    ex, ey, ez = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c, np.array(a_["ez"]) - c
    ox, oy = face_origin(name)
    r0, r1, drop = POINTER
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    white = (248, 248, 246, 255)

    def px(rho, ang, down=0.0):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang)) + ez * down
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    wd = 3.1 * SS
    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * SS, FACE_S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        top = [px(r0, ang), px(r1, ang)]
        d.line(top, fill=white, width=int(wd))
        for q in top:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=white)
        facing = -math.cos(ang)
        if facing > 0.02:
            al = int(255 * min(1.0, facing / 0.30))
            side = [px(1.0, ang, 0.06), px(1.02, ang, drop * 0.4), px(1.02, ang, drop)]
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).line(side, fill=(206, 206, 204, al), width=int(wd * 0.85), joint="curve")
            im.alpha_composite(lay)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


def fs_box(p):
    f = ANCH["footswitch"][p]
    x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
    y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
    return x0, y0, x1 - x0, y1 - y0


def deck_names(page):
    lo = ("MODE", "MIX") if page != "SEQ" else ("RATE", "GLIDE")
    top = {"PEDAL": ("A", "B", "X", "Y"), "ALT": ("PITCH", "P.MIX", "VOL", "TONE"), "SEQ": ("STEP A", "STEP B", "STEP C", "STEP D")}[page]
    return {"A": top, "B": lo + ("CONTROL" if page != "SEQ" else "RUN", "BYPASS"), "D": ("SPACE", "TARGET", "PATTERN", "")}


def deck_titles(page):
    return {"PEDAL": ("THE FOUR KNOBS", "MODE + SWITCHES"), "ALT": ("THE ALT KNOBS", "MODE + SWITCHES"),
            "SEQ": ("THE FOUR STEPS", "RATE + SWITCHES", "SPACE + TARGET")}[page]


def page_widgets(page):
    wg = []
    lo = ("Mode", "Mix") if page != "SEQ" else ("Rate", "Glide")
    # the pedal itself: live pointers on the rendered knobs, the two LEDs, a touch area over each footswitch
    for name, p in list(zip(("A", "B", "X", "Y"), TOP_PARAMS[page])) + list(zip(("Mode", "Mix"), lo)):
        x, y = face_origin(name)
        wg.append(dict(kind="face", param=p, x=x, y=y, w=FACE_S, h=FACE_S, strip="face_%s.png" % name.lower(), col=""))
    for p in ("Run", "Engage"):
        c = ANCH["leds"][p]["c"]
        wg.append(dict(kind="led", param=p, cx=int(round(c[0])), cy=int(round(c[1])), size=LED, strip="led_lime.png", frames=2, col=""))
    for p in ("Run", "Engage"):
        x, y, w, h = fs_box(p)
        wg.append(dict(kind="pill", param=p, idx=1, n=1, x=x, y=y, w=w, h=h, img="clear_%s" % p.lower(), text="", col=""))
    # the deck: Q-Link columns A (four knobs), B (two knobs, two footswitches) and, on SEQ, D
    for r, p in enumerate(TOP_PARAMS[page]):
        wg.append(dict(kind="knob", param=p, cx=D_COLX["A"], cy=D_ROWS[r] + D_KNOB // 2, size=D_KNOB, strip="knob_deck.png", pill=D_PILL_DY,
                       pw=VAL_W, vcol=OLED_INK, col="A"))
    for r, p in enumerate(lo):
        wg.append(dict(kind="knob", param=p, cx=D_COLX["B"], cy=D_ROWS[r] + D_KNOB // 2, size=D_KNOB, strip="knob_deck.png", pill=D_PILL_DY,
                       pw=VAL_W, vcol=OLED_INK, col="B"))
    for r, (p, img) in zip((2, 3), (("Run", "stomp_l"), ("Engage", "stomp_r"))):
        wg.append(dict(kind="stomp", param=p, cx=D_COLX["B"], cy=D_ROWS[r] + D_STOMP // 2, size=D_STOMP, boxh=D_STOMP_BOX, img=img, col="B"))
    if page == "PEDAL":
        wg.append(dict(kind="oled", param="Mode", x=THIRD_X + 11, y=64, w=OLED[2], h=OLED[3], strip="oled_pedal.png", frames=6, col=""))
        for k in range(6):
            wg.append(dict(kind="pill", param="Mode", idx=k, n=6, x=THIRD_X, y=196 + k * 48, w=258, h=42, img="pill_mode_%d" % k,
                           text=MODES[k], col=""))
    if page == "SEQ":
        for r, p in enumerate(("Space", "Target", "Pattern")):
            wg.append(dict(kind="knob", param=p, cx=D_COLX["D"], cy=D_ROWS[r] + D_KNOB // 2, size=D_KNOB, strip="knob_deck.png", pill=D_PILL_DY,
                           pw=VAL_W, vcol=OLED_INK, col="D"))
        wg.append(dict(kind="pill", param="Sync", idx=1, n=1, x=D_COLX["D"] - 70, y=D_ROWS[3] + 30, w=140, h=48, img="pill_sync",
                       text="SYNC MPC", solid=True, col="D"))
        for k, t in enumerate(("STEP", "ONE", "MOM", "TOGG")):
            wg.append(dict(kind="pill", param="Trig", idx=k, n=4, x=TRIG_X, y=106 + k * 60, w=TRIG_W, h=52, img="pill_trig_%d" % k, text=t, col=""))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def build_tui(pages, cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff141416"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))

    def children_for(widgets):
        ch = []
        for wd in widgets:
            p = wd["param"]
            remap = [("Data", H(p))]
            k = wd["kind"]
            if k == "knob":
                name = cell_name(wd)
                cw, chh = cell_defs_size[name]
                ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
            elif k == "face":
                ch.append(entry(p + " pedal", "face_" + wd["strip"].split(".")[0], obj(("version", 1), ("handleName", "Data")),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "Yes", "Hide", "Always", remap=remap))
            elif k == "pill":
                bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
                ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                                "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
            elif k == "stomp":
                s = wd["size"]
                ch.append(entry(p + " switch", "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                                "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, wd.get("boxh", s)), "No", "Hide", "Always", remap=remap))
            elif k in ("led", "oled"):
                strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                            ("numFrames", wd["frames"]), ("handleName", "Data"))
                if k == "led":
                    s = wd["size"]
                    b = "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s)
                else:
                    b = "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"])
                ch.append(entry(p + " " + k, "Image", strip, b, "No", "Hide", "Always", remap=remap))
        return ch

    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs = []
    for i, pg in enumerate(("PEDAL", "ALT", "SEQ")):
        tabs.append(obj(("version", 1), ("tabName", pg), ("fnKeyIndex", i), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(page_widgets(pg)), "ff5e4330", bg_image="bg_%s.png" % pg.lower())),
                        ("qlinkBoundsData", page_qrects(pg))))
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 3), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, "ff141416", bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = []
    for n, c in CHOICES.items():
        replacements.append(obj(("key", H(n)), ("value", list(c))))
    for n in BOOLS:
        replacements.append(obj(("key", H(n)), ("value", ["Off", "On"])))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def widget_box(wd):
    k = wd["kind"]
    if k == "knob":
        cw = max(wd["size"] + 40, 150)
        return wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, wd["size"] + wd["pill"] + VAL_H
    if k in ("stomp", "led"):
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, wd.get("boxh", s)
    return wd["x"], wd["y"], wd["w"], wd["h"]


def column_qrect(page, col, gap=8):
    boxes = [widget_box(wd) for wd in page_widgets(page) if wd.get("col") == col]
    l = max(2, min(b[0] for b in boxes) - gap)
    t = min(b[1] for b in boxes) - gap
    r = min(W - 2, max(b[0] + b[2] for b in boxes) + gap)
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def page_qrects(page):
    return [column_qrect(page, c) for c in ("A", "B", "D") if any(wd.get("col") == c for wd in page_widgets(page))]


def build_qlinks():
    def qmap(groups):
        m = {}
        for c, params in enumerate(groups):
            for r, p in enumerate(params):
                if p:
                    m[13 + c - 4 * r] = P[p]
        return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))

    def face(top, lo):
        return [list(top), [lo[0], lo[1], "Run", "Engage"]]

    pages = {"PEDAL": face(TOP_PARAMS["PEDAL"], ("Mode", "Mix")), "ALT": face(TOP_PARAMS["ALT"], ("Mode", "Mix")),
             "SEQ": face(TOP_PARAMS["SEQ"], ("Rate", "Glide")) + [["Space", "Target", "Pattern", "Sync"]]}
    entries = []
    for i, pg in enumerate(("PEDAL", "ALT", "SEQ")):
        entries.append(obj(("Tab", i + 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(pages[pg]))))
    entries.append(obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "Column"),
                       ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC)))))
    prog = qmap([["A Samp", "B Param 1", "X Param 2", "Y Param 3"], ["Mode", "Mix", "Run", "Engage"],
                 ["Pitch", "P.Mix", "Volume", "Tone"], ["Rate", "Glide", "Space", "Sync"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Volume": 64, "Mode": 5, "A Samp": 0, "B Param 1": 30, "X Param 2": 64, "Y Param 3": 40, "Mix": 76, "Pitch": 64, "P.Mix": 0,
        "Tone": 64, "Engage": 1, "Run": 0, "Step A": 0, "Step B": 43, "Step C": 85, "Step D": 127, "Rate": 60, "Glide": 55, "Space": 127,
        "Trig": 3, "Target": 4, "Pattern": 0, "Sync": 0}
DEMO_TEXT = {"Volume": "+0.0 dB", "Mode": "Wave", "A Samp": "Off", "B Param 1": "0.17 Hz", "X Param 2": "50 %", "Y Param 3": "31 %", "Mix": "60 %",
             "Pitch": "0 st", "P.Mix": "0 %", "Tone": "Flat", "Rate": "511", "Glide": "3", "Space": "24", "Target": "Pitch", "Pattern": "---",
             "Step A": "0", "Step B": "43", "Step C": "85", "Step D": "127", "Glide ": "3"}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    return v / 127.0


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.copy()
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2 - 1), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "face":
            im.alpha_composite(frame(assets[wd["strip"]], int(round(norm_of(p) * 126)), 127), (wd["x"], wd["y"]))
        elif k == "pill":
            if wd["n"] > 1:
                on = int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]
            else:
                on = norm_of(p) >= 0.5
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            im.alpha_composite(assets[wd["img"] + ("_on.png" if norm_of(p) >= 0.5 else "_off.png")], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "oled":
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), (wd["x"], wd["y"]))
    for q in (qrects or []):
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_deck.png", chassis("knob_deck.png"))
    for nm in ("A", "B", "X", "Y", "Mode", "Mix"):
        save("face_%s.png" % nm.lower(), face_pointer_strip(nm))
    for nm, rot_deg in (("stomp_l", -5.0), ("stomp_r", 8.0)):       # the two nuts sit at their own angles, as tightened
        for st in ("off", "on"):                                    # padded below: the switch's name is printed in the cell
            pad = Image.new("RGBA", (D_STOMP, D_STOMP_BOX), (0, 0, 0, 0))
            pad.alpha_composite(chassis("%s_%s.png" % (nm, st)))
            save("%s_%s.png" % (nm, st), pad)
    save("led_lime.png", led_strip(LED, LED_ON))
    strip = Image.new("RGBA", (OLED[2], OLED[3] * 6), (0, 0, 0, 0))
    for k in range(6):
        strip.paste(page_oled("PEDAL", k), (0, k * OLED[3]))
    save("oled_pedal.png", strip)
    seen = set()
    for pg in ("PEDAL", "SEQ"):
        for wd in page_widgets(pg):
            if wd["kind"] != "pill" or wd["img"] in seen:
                continue
            seen.add(wd["img"])
            if wd["img"].startswith("clear_"):
                for st in ("_on.png", "_off.png"):
                    save(wd["img"] + st, Image.new("RGBA", (wd["w"], wd["h"]), (0, 0, 0, 0)))
            elif wd["img"].startswith("pill_mode_"):
                k = int(wd["img"].split("_")[-1])
                save(wd["img"] + "_on.png", mode_pill(k, True, wd["w"], wd["h"]))
                save(wd["img"] + "_off.png", mode_pill(k, False, wd["w"], wd["h"]))
            else:
                save(wd["img"] + "_on.png", pill_button(wd["text"], True, wd["w"], wd["h"], solid=wd.get("solid", False)))
                save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], solid=wd.get("solid", False)))

    bgs = {}
    for pg in ("PEDAL", "ALT", "SEQ"):
        bgs[pg] = draw_page(pg, 0)
        bgs[pg].convert("RGB").save(os.path.join(a.out, "bg_%s.png" % pg.lower()), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for pg in ("PEDAL", "ALT", "SEQ"):
        for wd in page_widgets(pg):
            if wd["kind"] == "knob":
                name = cell_name(wd)
                if name not in cell_defs:
                    cd, cw, chh = knob_cell_def(wd["strip"], wd["size"], wd["vcol"], wd["pill"], wd["pw"])
                    cell_defs[name] = cd
                    cell_defs_size[name] = (cw, chh)
            elif wd["kind"] == "face":
                name = "face_" + wd["strip"].split(".")[0]
                if name not in cell_defs:
                    fch = [focus_child(FACE_S, FACE_S),
                           entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "0 0 %d %d" % (FACE_S, FACE_S), "No", "Show", "Always")]
                    cell_defs[name] = component_definition(acts("knob overlay"), fch, "00000000")
    tui = build_tui(None, cell_defs)
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(tui) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for pg in ("PEDAL", "ALT", "SEQ"):
            bgm = bgs[pg]
            wg = page_widgets(pg)
            render_preview(bgm, wg, assets, page_qrects(pg)).convert("RGB").save(os.path.join(a.preview, "Bugz - %s.png" % pg))
            render_preview(bgm, wg, assets, None).convert("RGB").save(os.path.join(a.preview, "Bugz - %s (clean).png" % pg))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Bugz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
